"""Mock Provider — 无需 API Key 即可跑通全流程。"""

import struct
import wave
import logging
from pathlib import Path

from app.providers.base import LLMProvider, TTSProvider
from app.models.schemas import (
    GenerationRequest, LessonPlan, SlideDeck, SlideSpec, SlideType,
    NarrationScript, PageNarration, AudioArtifact, TeachingPhase,
    KnowledgeSearchResult, KnowledgePoint,
)

logger = logging.getLogger(__name__)

def _mock_latex(topic: str, frame_titles: list[str]) -> str:
    lines = [
        "\\documentclass[aspectratio=169,10pt]{beamer}",
        "\\usepackage{ctex}",
        "\\usepackage{amsmath}",
        "\\usetheme{Madrid}",
        "\\usecolortheme{seahorse}",
        "\\setbeamertemplate{navigation symbols}{}",
        "",
        "\\title{" + topic + "}",
        "\\author{AI课件生成器}",
        "\\date{\\today}",
        "",
        "\\begin{document}",
        "",
        "\\begin{frame}",
        "\\titlepage",
        "\\end{frame}",
        "",
    ]
    for title in frame_titles:
        lines.append("\\begin{frame}{" + title + "}")
        lines.append("  这是" + title + "的内容")
        lines.append("\\end{frame}")
        lines.append("")
    lines.append("\\end{document}")
    lines.append("")
    return "\n".join(lines)

MOCK_FRAME = (
    r"\begin{frame}{" + "{title}" + "}" "\n"
    "{body}" "\n"
    r"\end{frame}" "\n"
)


class MockLLMProvider(LLMProvider):
    """返回固定结构化数据，用于测试和演示。"""

    async def search_knowledge(
        self, request: GenerationRequest
    ) -> KnowledgeSearchResult:
        logger.info("[MockLLM] 搜索知识点: %s", request.topic)
        return KnowledgeSearchResult(
            topic=request.topic,
            grade=request.grade,
            subject=request.subject,
            knowledge_points=[
                KnowledgePoint(
                    name=f"{request.topic}的基本概念",
                    description=f"理解{request.topic}的含义和基本性质",
                    examples=[f"生活中的{request.topic}例子"],
                    difficulty="基础",
                ),
                KnowledgePoint(
                    name=f"{request.topic}的计算方法",
                    description=f"掌握{request.topic}的计算技巧",
                    examples=[f"{request.topic}计算练习"],
                    difficulty="中等",
                ),
            ],
            related_topics=["相关知识点1", "相关知识点2"],
            teaching_suggestions=["从生活实例引入", "多做练习巩固"],
        )

    async def generate_lesson_plan(self, request: GenerationRequest) -> LessonPlan:
        logger.info("[MockLLM] 生成教案: %s", request.topic)
        return LessonPlan(
            topic=request.topic,
            grade=request.grade,
            subject=request.subject,
            teaching_objectives=[
                f"理解{request.topic}的基本概念",
                f"掌握{request.topic}的基本运算",
                f"能够解决与{request.topic}相关的简单问题",
            ],
            key_points=[f"{request.topic}的认识与理解"],
            difficult_points=[f"{request.topic}的灵活运用"],
            teaching_aids=["多媒体课件", "钟表模型"],
            teaching_phases=[
                TeachingPhase(phase_name="导入", duration_minutes=2,
                              content=f"通过生活中的例子引入{request.topic}",
                              activities=["观看动画", "讨论生活场景"]),
                TeachingPhase(phase_name="新授", duration_minutes=5,
                              content=f"讲解{request.topic}的基本知识",
                              activities=["观察", "动手操作"]),
                TeachingPhase(phase_name="巩固练习", duration_minutes=3,
                              content="完成课堂练习",
                              activities=["独立完成", "同桌互查"]),
            ],
            exercises=["1 + 2 = ?", "3 × 4 = ?", "10 - 7 = ?"],
            homework=["完成课本第 X 页练习", f"用{request.topic}知识解决一个生活问题"],
            summary=f"今天我们学习了{request.topic}，大家要多练习哦！",
        )

    async def generate_latex(
        self, lesson_plan: LessonPlan, request: GenerationRequest
    ) -> str:
        logger.info("[MockLLM] 生成 Beamer LaTeX: %s", request.topic)
        frame_titles = ["导入", "知识点1", "例题讲解", "练习1", "知识点2", "课堂总结"]
        return _mock_latex(request.topic, frame_titles)

    async def generate_slide_deck(
        self, lesson_plan: LessonPlan, request: GenerationRequest
    ) -> SlideDeck:
        logger.info("[MockLLM] generate structured slide deck: %s", request.topic)
        slides: list[SlideSpec] = [
            SlideSpec(
                slide_number=1,
                slide_type=SlideType.COVER,
                title=request.topic,
                body_bullets=[
                    f"{request.grade} {request.subject}",
                    "今天我们用生活中的例子一起学习",
                ],
                narration_text=f"同学们好，今天我们学习{request.topic}。",
            )
        ]

        content_slots = max(0, request.num_slides - 2)
        source_items = (
            lesson_plan.key_points
            + lesson_plan.difficult_points
            + [phase.content for phase in lesson_plan.teaching_phases]
        )
        if not source_items:
            source_items = [f"{request.topic}的基本概念", f"{request.topic}的应用方法"]

        for idx in range(content_slots):
            number = idx + 2
            if idx == 0:
                slide_type = SlideType.INTRO
                title = "情境导入"
                bullets = [f"生活中哪里会用到{request.topic}?", "先观察，再提出问题"]
            elif idx % 4 == 2:
                slide_type = SlideType.EXAMPLE
                title = "例题讲解"
                bullets = [
                    f"题目: 用{request.topic}解决一个简单问题",
                    "先找已知条件，再写出解题步骤",
                    "最后检查答案是否合理",
                ]
            elif idx % 4 == 3 and request.generate_exercises:
                slide_type = SlideType.EXERCISE
                title = "课堂练习"
                bullets = lesson_plan.exercises[:3] or [
                    "完成一道基础题",
                    "和同桌说一说你的方法",
                ]
            else:
                slide_type = SlideType.KNOWLEDGE
                title = f"知识点 {idx + 1}"
                item = source_items[idx % len(source_items)]
                bullets = [item, "把新知识和生活经验联系起来", "用自己的话说一遍"]

            slides.append(
                SlideSpec(
                    slide_number=number,
                    slide_type=slide_type,
                    title=title,
                    body_bullets=bullets,
                    example=(
                        f"例如: {request.topic}可以帮助我们解决日常问题"
                        if slide_type == SlideType.EXAMPLE
                        else ""
                    ),
                    narration_text=f"我们来看第{number}页，重点是{title}。",
                    estimated_duration_sec=30,
                )
            )

        slides.append(
            SlideSpec(
                slide_number=request.num_slides,
                slide_type=SlideType.SUMMARY,
                title="课堂总结",
                body_bullets=[
                    lesson_plan.summary or f"今天我们学习了{request.topic}",
                    "记住关键方法，并能解释给同伴听",
                ],
                narration_text=f"最后我们总结一下{request.topic}的学习要点。",
            )
        )
        return SlideDeck(topic=request.topic, slides=slides[: request.num_slides])

    async def generate_narration(
        self, slide_deck: SlideDeck, request: GenerationRequest
    ) -> NarrationScript:
        logger.info("[MockLLM] 生成讲解词: %s", request.topic)
        pages = []
        for s in slide_deck.slides:
            pages.append(PageNarration(
                slide_number=s.slide_number,
                narration_text=s.narration_text or f"这是第{s.slide_number}页的讲解。",
                estimated_duration_sec=s.estimated_duration_sec,
                pause_after_sec=1.0,
            ))
        return NarrationScript(topic=request.topic, pages=pages)


class MockTTSProvider(TTSProvider):
    """生成静音 WAV 占位音频，无需联网。"""

    async def synthesize(
        self, text: str, output_path: str, voice: str = ""
    ) -> AudioArtifact:
        duration_sec = max(3.0, len(text) * 0.15)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        sample_rate = 16000
        n_samples = int(sample_rate * duration_sec)
        with wave.open(output_path, "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(struct.pack(f"<{n_samples}h", *([0] * n_samples)))

        logger.info("[MockTTS] 生成占位音频: %s (%.1fs)", output_path, duration_sec)
        return AudioArtifact(
            slide_number=0, file_path=output_path, duration_sec=duration_sec
        )
