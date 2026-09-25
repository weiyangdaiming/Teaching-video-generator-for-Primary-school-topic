"""端到端 Pipeline — 编排所有步骤，支持断点续跑。"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlmodel import Session

from app.core.config import get_settings
from app.db.engine import get_engine
from app.db.models import JobRecord
from app.models.schemas import (
    GenerationRequest, LessonPlan, SlideDeck, SlideSpec, SlideType, NarrationScript,
    ArtifactManifest, AudioArtifact, JobStep, ALL_STEPS,
    KnowledgeSearchResult,
)
from app.providers.base import LLMProvider, TTSProvider
from app.providers.factory import create_llm_provider, create_tts_provider
from app.renderers.frame_renderer import render_all_frames
from app.renderers.pptx_renderer import render_pptx
from app.services.latex_compiler import compile_latex, pdf_to_frames
from app.services.playback import expand_deck_to_playback, narration_from_playback
from app.services.subtitle_service import generate_srt
from app.services.video_composer import compose_video
from app.utils.latex_parser import parse_latex_to_deck
from app.utils.math_validator import validate_content

logger = logging.getLogger(__name__)


class Pipeline:
    """端到端视频生成 Pipeline。"""

    def __init__(
        self,
        llm: LLMProvider | None = None,
        tts: TTSProvider | None = None,
    ):
        self.llm = llm or create_llm_provider()
        self.tts = tts or create_tts_provider()
        self.settings = get_settings()

    def create_job(self, request: GenerationRequest) -> str:
        job_id = uuid.uuid4().hex[:12]
        output_dir = str(self.settings.output_path / job_id)
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        record = JobRecord(
            job_id=job_id,
            status="pending",
            input_payload=request.model_dump_json(),
            output_dir=output_dir,
            artifacts_json=ArtifactManifest(
                job_id=job_id, output_dir=output_dir
            ).model_dump_json(),
        )
        engine = get_engine()
        with Session(engine) as session:
            session.add(record)
            session.commit()
        logger.info("任务已创建: %s", job_id)
        return job_id

    async def run_job(self, job_id: str, from_step: str | None = None) -> ArtifactManifest:
        engine = get_engine()
        with Session(engine) as session:
            record = session.get(JobRecord, job_id)
            if not record:
                raise ValueError(f"任务不存在: {job_id}")

        request = GenerationRequest.model_validate_json(record.input_payload)
        manifest = ArtifactManifest.model_validate_json(record.artifacts_json)
        output_dir = Path(record.output_dir)

        steps = ALL_STEPS
        if from_step:
            start_idx = next(
                (i for i, s in enumerate(steps) if s.value == from_step), 0
            )
            steps = steps[start_idx:]

        self._update_status(job_id, "running")

        try:
            for step in steps:
                self._update_step(job_id, step.value)
                logger.info("[%s] 执行步骤: %s", job_id, step.value)

                if step == JobStep.SEARCH_KNOWLEDGE:
                    manifest = await self._step_search(request, manifest, output_dir)
                elif step == JobStep.PLAN_LESSON:
                    manifest = await self._step_plan(request, manifest, output_dir)
                elif step == JobStep.GENERATE_LATEX:
                    manifest = await self._step_latex(request, manifest, output_dir)
                elif step == JobStep.COMPILE_PDF:
                    manifest = await self._step_compile(manifest, output_dir)
                elif step == JobStep.PDF_TO_FRAMES:
                    manifest = await self._step_frames(request, manifest, output_dir)
                elif step == JobStep.GENERATE_NARRATION:
                    manifest = await self._step_narration(request, manifest, output_dir)
                elif step == JobStep.SYNTHESIZE_AUDIO:
                    manifest = await self._step_audio(manifest, output_dir)
                elif step == JobStep.COMPOSE_VIDEO:
                    manifest = await self._step_video(manifest, output_dir)

                self._save_manifest(job_id, manifest)

            self._update_status(job_id, "completed")
            self._save_final_manifest(manifest, output_dir)
            logger.info("[%s] 任务完成！", job_id)

        except Exception as e:
            logger.exception("[%s] 任务失败: %s", job_id, e)
            self._update_status(job_id, "failed", str(e))
            raise

        return manifest

    async def _step_search(self, req, manifest, out_dir):
        knowledge = await self.llm.search_knowledge(req)

        if not req.knowledge_points:
            req.knowledge_points = [kp.name for kp in knowledge.knowledge_points]

        knowledge_json = str(out_dir / "knowledge.json")
        Path(knowledge_json).write_text(
            knowledge.model_dump_json(indent=2), encoding="utf-8"
        )
        manifest.knowledge_json = knowledge_json

        md_path = str(out_dir / "knowledge.md")
        Path(md_path).write_text(
            self._knowledge_to_md(knowledge), encoding="utf-8"
        )
        return manifest

    async def _step_plan(self, req, manifest, out_dir):
        plan = await self.llm.generate_lesson_plan(req)

        full_text = plan.model_dump_json()
        ok, results = validate_content(full_text)
        if not ok:
            logger.warning("教案中发现数学错误: %s", results)

        plan_json = str(out_dir / "lesson_plan.json")
        plan_md = str(out_dir / "lesson_plan.md")
        Path(plan_json).write_text(plan.model_dump_json(indent=2), encoding="utf-8")
        Path(plan_md).write_text(self._plan_to_md(plan), encoding="utf-8")
        manifest.lesson_plan_json = plan_json
        manifest.lesson_plan_md = plan_md
        return manifest

    async def _step_latex(self, req, manifest, out_dir):
        plan_path = manifest.lesson_plan_json
        if not plan_path or not Path(plan_path).exists():
            raise FileNotFoundError("教案文件不存在，请先执行 plan_lesson 步骤")
        plan = LessonPlan.model_validate_json(Path(plan_path).read_text(encoding="utf-8"))

        deck = await self.llm.generate_slide_deck(plan, req)
        deck = self._normalize_deck(deck, req)

        slides_json = str(out_dir / "slides.json")
        Path(slides_json).write_text(deck.model_dump_json(indent=2), encoding="utf-8")

        playback_deck = expand_deck_to_playback(deck)
        playback_json = str(out_dir / "playback_slides.json")
        Path(playback_json).write_text(
            playback_deck.model_dump_json(indent=2), encoding="utf-8"
        )

        pptx_path = str(out_dir / "deck.pptx")
        render_pptx(playback_deck, pptx_path)

        manifest.slides_json = slides_json
        manifest.playback_slides_json = playback_json
        manifest.pptx_path = pptx_path
        manifest.latex_path = ""
        manifest.pdf_path = ""
        manifest.frame_files = []
        return manifest

    async def _step_compile(self, manifest, out_dir):
        tex_path = manifest.latex_path
        if not tex_path or not Path(tex_path).exists():
            logger.info("未生成 LaTeX 源文件，跳过 PDF 编译，使用 PPTX/PNG 渲染链路")
            manifest.pdf_path = ""
            return manifest

        try:
            pdf_path = compile_latex(tex_path, str(out_dir))
            manifest.pdf_path = pdf_path
        except RuntimeError as exc:
            logger.warning(
                "LaTeX 编译不可用或失败，将使用内置 PNG 渲染器继续生成视频: %s",
                exc,
            )
            manifest.pdf_path = ""
        return manifest

    async def _step_frames(self, req, manifest, out_dir):
        pdf_path = manifest.pdf_path
        if not pdf_path or not Path(pdf_path).exists():
            deck = self._load_playback_deck(manifest, req.topic, out_dir)
            pptx_path = str(out_dir / "deck.pptx")
            if not manifest.pptx_path or not Path(manifest.pptx_path).exists():
                render_pptx(deck, pptx_path)
                manifest.pptx_path = pptx_path
            frames_dir = str(out_dir / "frames")
            paths = render_all_frames(
                deck,
                frames_dir,
                self.settings.video_width,
                self.settings.video_height,
            )
            if not paths:
                raise RuntimeError("内置 PNG 渲染器没有生成任何视频帧")
            manifest.frame_files = paths
            return manifest
        if not pdf_path or not Path(pdf_path).exists():
            raise FileNotFoundError("PDF 文件不存在，请先执行 compile_pdf 步骤")

        frames_dir = str(out_dir / "frames")
        paths = pdf_to_frames(
            pdf_path, frames_dir,
            self.settings.video_width, self.settings.video_height,
        )
        if not paths:
            raise RuntimeError(
                "PDF→帧渲染结果为空。PDF 文件可能为空页（0 页），"
                "请检查 LaTeX 源码是否有编译错误。"
            )
        manifest.frame_files = paths
        return manifest

    async def _step_narration(self, req, manifest, out_dir):
        deck = self._load_playback_deck(manifest, req.topic, out_dir)

        logger.info("解析出 %d 页 PPT 内容，开始生成讲稿", len(deck.slides))

        narration = narration_from_playback(deck)

        narr_json = str(out_dir / "narration.json")
        Path(narr_json).write_text(narration.model_dump_json(indent=2), encoding="utf-8")
        manifest.narration_json = narr_json
        return manifest

    async def _step_audio(self, manifest, out_dir):
        narration = self._load_narration(manifest)
        audio_dir = out_dir / "audio"
        audio_dir.mkdir(exist_ok=True)

        audio_files = []
        audio_artifacts = []
        tts = self.tts
        for page in narration.pages:
            audio_path = str(audio_dir / f"page_{page.slide_number:02d}.mp3")
            try:
                art = await tts.synthesize(page.narration_text, audio_path)
            except (
                httpx.ConnectError,
                httpx.ConnectTimeout,
                httpx.ReadTimeout,
                httpx.RemoteProtocolError,
            ) as exc:
                raise RuntimeError(f"TTS 真实接口连接失败，已停止生成: {exc}") from exc
            art.slide_number = page.slide_number
            art.beat_id = page.beat_id
            art.pause_after_sec = page.pause_after_sec
            audio_files.append(audio_path)
            audio_artifacts.append(art)

        manifest.audio_files = audio_files

        srt_path = str(out_dir / "subtitles.srt")
        generate_srt(narration, audio_artifacts, srt_path)
        manifest.subtitle_path = srt_path

        audio_info_path = out_dir / "audio_artifacts.json"
        audio_info_path.write_text(
            json.dumps([a.model_dump() for a in audio_artifacts], indent=2, ensure_ascii=False),
            encoding="utf-8"
        )
        return manifest

    async def _step_video(self, manifest, out_dir):
        audio_info_path = out_dir / "audio_artifacts.json"
        if audio_info_path.exists():
            data = json.loads(audio_info_path.read_text(encoding="utf-8"))
            audio_artifacts = [AudioArtifact.model_validate(d) for d in data]
        else:
            audio_artifacts = []

        video_path = str(out_dir / "final_video.mp4")
        compose_video(
            manifest.frame_files,
            audio_artifacts,
            manifest.subtitle_path,
            video_path,
            self.settings.video_width,
            self.settings.video_height,
        )
        manifest.video_path = video_path
        return manifest

    def _normalize_deck(self, deck: SlideDeck, req: GenerationRequest) -> SlideDeck:
        def clip(text: str, max_len: int) -> str:
            text = " ".join((text or "").split())
            if len(text) <= max_len:
                return text
            return text[: max_len - 1].rstrip() + "…"

        slides = list(deck.slides)
        if not slides:
            slides = [
                SlideSpec(
                    slide_number=1,
                    slide_type=SlideType.COVER,
                    title=req.topic,
                    body_bullets=[f"{req.grade} {req.subject}"],
                )
            ]

        normalized: list[SlideSpec] = []
        for idx, slide in enumerate(slides[: req.num_slides], 1):
            data = slide.model_dump()
            data["slide_number"] = idx
            data["title"] = clip(slide.title or f"{req.topic} 第{idx}页", 28)
            data["body_bullets"] = [
                clip(bullet, 46)
                for bullet in slide.body_bullets
                if isinstance(bullet, str) and bullet.strip()
            ][:6]
            data["learning_goal"] = clip(slide.learning_goal, 50)
            data["example"] = clip(slide.example, 70)
            data["teacher_note"] = clip(slide.teacher_note, 120)
            data["narration_text"] = clip(slide.narration_text, 220)
            data["visual_hint"] = clip(slide.visual_hint, 80)
            normalized.append(SlideSpec.model_validate(data))

        while len(normalized) < req.num_slides:
            number = len(normalized) + 1
            normalized.append(
                SlideSpec(
                    slide_number=number,
                    slide_type=SlideType.KNOWLEDGE,
                    title=f"{req.topic} 要点 {number}",
                    body_bullets=["观察问题", "说出方法", "完成练习"],
                )
            )

        normalized[0].slide_type = SlideType.COVER
        normalized[0].title = normalized[0].title or req.topic
        normalized[-1].slide_type = SlideType.SUMMARY
        if not normalized[-1].title:
            normalized[-1].title = "课堂总结"

        return SlideDeck(topic=deck.topic or req.topic, slides=normalized)

    def _load_or_parse_deck(self, manifest, topic: str, out_dir: Path) -> SlideDeck:
        if manifest.slides_json and Path(manifest.slides_json).exists():
            return self._load_deck(manifest)

        tex_path = manifest.latex_path
        if not tex_path or not Path(tex_path).exists():
            raise FileNotFoundError("LaTeX 文件不存在，无法解析 PPT 内容")

        deck = parse_latex_to_deck(tex_path, topic)
        manifest.slides_json = str(out_dir / "slides.json")
        Path(manifest.slides_json).write_text(deck.model_dump_json(indent=2), encoding="utf-8")
        return deck

    def _load_deck(self, manifest) -> SlideDeck:
        p = manifest.slides_json
        if not p or not Path(p).exists():
            raise FileNotFoundError("slides.json 不存在")
        return SlideDeck.model_validate_json(Path(p).read_text(encoding="utf-8"))

    def _load_playback_deck(self, manifest, topic: str, out_dir: Path) -> SlideDeck:
        path = manifest.playback_slides_json
        if path and Path(path).exists():
            return SlideDeck.model_validate_json(Path(path).read_text(encoding="utf-8"))

        deck = self._load_or_parse_deck(manifest, topic, out_dir)
        playback = expand_deck_to_playback(deck)
        manifest.playback_slides_json = str(out_dir / "playback_slides.json")
        Path(manifest.playback_slides_json).write_text(
            playback.model_dump_json(indent=2), encoding="utf-8"
        )
        return playback

    def _load_narration(self, manifest) -> NarrationScript:
        p = manifest.narration_json
        if not p or not Path(p).exists():
            raise FileNotFoundError("narration.json 不存在")
        return NarrationScript.model_validate_json(Path(p).read_text(encoding="utf-8"))

    def _update_status(self, job_id: str, status: str, error: str = ""):
        engine = get_engine()
        with Session(engine) as session:
            record = session.get(JobRecord, job_id)
            if record:
                record.status = status
                record.error_message = error
                record.updated_at = datetime.now(timezone.utc)
                session.add(record)
                session.commit()

    def _update_step(self, job_id: str, step: str):
        engine = get_engine()
        with Session(engine) as session:
            record = session.get(JobRecord, job_id)
            if record:
                record.current_step = step
                record.updated_at = datetime.now(timezone.utc)
                session.add(record)
                session.commit()

    def _save_manifest(self, job_id: str, manifest: ArtifactManifest):
        engine = get_engine()
        with Session(engine) as session:
            record = session.get(JobRecord, job_id)
            if record:
                record.artifacts_json = manifest.model_dump_json()
                record.updated_at = datetime.now(timezone.utc)
                session.add(record)
                session.commit()

    def _save_final_manifest(self, manifest: ArtifactManifest, out_dir: Path):
        manifest_path = out_dir / "manifest.json"
        manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

    @staticmethod
    def _plan_to_md(plan: LessonPlan) -> str:
        lines = [
            f"# {plan.topic}",
            f"\n## 基本信息\n- 年级：{plan.grade}\n- 学科：{plan.subject}",
            "\n## 教学目标",
            *[f"- {o}" for o in plan.teaching_objectives],
            "\n## 教学重点",
            *[f"- {k}" for k in plan.key_points],
            "\n## 教学难点",
            *[f"- {d}" for d in plan.difficult_points],
            "\n## 教学准备",
            *[f"- {a}" for a in plan.teaching_aids],
            "\n## 教学过程",
        ]
        for phase in plan.teaching_phases:
            lines.append(f"\n### {phase.phase_name}（{phase.duration_minutes}分钟）")
            lines.append(phase.content)
            for act in phase.activities:
                lines.append(f"- {act}")
        if plan.exercises:
            lines.append("\n## 练习题")
            for ex in plan.exercises:
                lines.append(f"- {ex}")
        if plan.homework:
            lines.append("\n## 作业设计")
            for hw in plan.homework:
                lines.append(f"- {hw}")
        if plan.summary:
            lines.append(f"\n## 课堂总结\n{plan.summary}")
        return "\n".join(lines)

    @staticmethod
    def _knowledge_to_md(knowledge: KnowledgeSearchResult) -> str:
        lines = [
            f"# {knowledge.topic} — 知识点整理",
            f"\n年级：{knowledge.grade}  学科：{knowledge.subject}",
            "\n## 知识点",
        ]
        for kp in knowledge.knowledge_points:
            lines.append(f"\n### {kp.name}（{kp.difficulty}）")
            lines.append(kp.description)
            if kp.examples:
                lines.append("\n示例：")
                for ex in kp.examples:
                    lines.append(f"- {ex}")
        if knowledge.related_topics:
            lines.append("\n## 相关知识点")
            for rt in knowledge.related_topics:
                lines.append(f"- {rt}")
        if knowledge.teaching_suggestions:
            lines.append("\n## 教学建议")
            for ts in knowledge.teaching_suggestions:
                lines.append(f"- {ts}")
        return "\n".join(lines)
