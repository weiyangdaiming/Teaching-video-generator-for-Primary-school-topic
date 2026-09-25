"""端到端集成测试 — 使用 MockProvider 全流程跑通。"""

import pytest
import shutil
from pathlib import Path

import httpx

from app.models.schemas import ArtifactManifest, GenerationRequest, NarrationScript, PageNarration
from app.services.pipeline import Pipeline
from app.providers.mock_provider import MockLLMProvider, MockTTSProvider
from app.core.config import get_settings


def _has_ffmpeg() -> bool:
    settings = get_settings()
    return settings.check_ffmpeg()


def _has_xelatex() -> bool:
    return shutil.which("xelatex") is not None


@pytest.mark.skipif(
    not _has_ffmpeg(),
    reason="ffmpeg not installed"
)
@pytest.mark.asyncio
async def test_full_pipeline():
    """完整端到端测试：从请求到 final_video.mp4。"""
    request = GenerationRequest(
        topic="加减法",
        knowledge_points=["两位数加法", "两位数减法"],
        num_slides=6,
    )

    pipeline = Pipeline(
        llm=MockLLMProvider(),
        tts=MockTTSProvider(),
    )

    job_id = pipeline.create_job(request)
    assert job_id

    manifest = await pipeline.run_job(job_id)

    assert Path(manifest.knowledge_json).exists()
    assert Path(manifest.lesson_plan_json).exists()
    assert Path(manifest.lesson_plan_md).exists()
    assert Path(manifest.slides_json).exists()
    assert Path(manifest.pptx_path).exists()
    assert Path(manifest.narration_json).exists()
    assert Path(manifest.subtitle_path).exists()

    assert len(manifest.audio_files) >= 1
    for af in manifest.audio_files:
        assert Path(af).exists()

    assert len(manifest.frame_files) >= 1
    for ff in manifest.frame_files:
        assert Path(ff).exists()

    assert Path(manifest.video_path).exists()
    assert Path(manifest.video_path).stat().st_size > 0

    manifest_file = Path(manifest.output_dir) / "manifest.json"
    assert manifest_file.exists()


@pytest.mark.asyncio
async def test_pipeline_steps_before_video():
    """测试不含视频合成的前面步骤。"""
    request = GenerationRequest(
        topic="乘法",
        knowledge_points=["乘法口诀"],
        num_slides=6,
    )

    pipeline = Pipeline(
        llm=MockLLMProvider(),
        tts=MockTTSProvider(),
    )

    job_id = pipeline.create_job(request)

    from sqlmodel import Session
    from app.db.engine import get_engine
    from app.db.models import JobRecord

    engine = get_engine()
    with Session(engine) as session:
        record = session.get(JobRecord, job_id)
    from app.models.schemas import ArtifactManifest
    manifest = ArtifactManifest.model_validate_json(record.artifacts_json)
    output_dir = Path(record.output_dir)

    pipeline._update_status(job_id, "running")
    manifest = await pipeline._step_search(request, manifest, output_dir)
    assert Path(manifest.knowledge_json).exists()

    manifest = await pipeline._step_plan(request, manifest, output_dir)
    assert Path(manifest.lesson_plan_json).exists()

    manifest = await pipeline._step_latex(request, manifest, output_dir)
    assert Path(manifest.slides_json).exists()
    assert Path(manifest.pptx_path).exists()

    manifest = await pipeline._step_compile(manifest, output_dir)
    assert manifest.pdf_path == ""

    manifest = await pipeline._step_frames(request, manifest, output_dir)
    assert len(manifest.frame_files) >= 1

    manifest = await pipeline._step_narration(request, manifest, output_dir)
    assert Path(manifest.narration_json).exists()

    manifest = await pipeline._step_audio(manifest, output_dir)
    assert len(manifest.audio_files) >= 1


@pytest.mark.asyncio
async def test_pipeline_frames_without_latex():
    request = GenerationRequest(
        topic="时间单位",
        knowledge_points=["时分秒"],
        num_slides=6,
    )

    pipeline = Pipeline(
        llm=MockLLMProvider(),
        tts=MockTTSProvider(),
    )

    job_id = pipeline.create_job(request)

    from app.models.schemas import ArtifactManifest
    from sqlmodel import Session
    from app.db.engine import get_engine
    from app.db.models import JobRecord

    engine = get_engine()
    with Session(engine) as session:
        record = session.get(JobRecord, job_id)

    manifest = ArtifactManifest.model_validate_json(record.artifacts_json)
    output_dir = Path(record.output_dir)

    manifest = await pipeline._step_search(request, manifest, output_dir)
    manifest = await pipeline._step_plan(request, manifest, output_dir)
    manifest = await pipeline._step_latex(request, manifest, output_dir)

    manifest = await pipeline._step_compile(manifest, output_dir)
    assert manifest.pdf_path == ""

    manifest = await pipeline._step_frames(request, manifest, output_dir)
    assert Path(manifest.slides_json).exists()
    assert Path(manifest.pptx_path).exists()
    assert len(manifest.frame_files) >= 1
    for frame in manifest.frame_files:
        assert Path(frame).exists()


@pytest.mark.asyncio
async def test_pipeline_audio_raises_when_tts_network_fails(tmp_path):
    class FailingTTSProvider:
        async def synthesize(self, text: str, output_path: str, voice: str = ""):
            raise httpx.ConnectError("All connection attempts failed")

    pipeline = Pipeline(
        llm=MockLLMProvider(),
        tts=FailingTTSProvider(),
    )

    narration = NarrationScript(
        topic="时分秒",
        pages=[PageNarration(slide_number=1, narration_text="测试讲解")],
    )
    narration_path = tmp_path / "narration.json"
    narration_path.write_text(narration.model_dump_json(), encoding="utf-8")

    manifest = ArtifactManifest(
        job_id="fallback",
        output_dir=str(tmp_path),
        narration_json=str(narration_path),
    )

    with pytest.raises(RuntimeError, match="TTS"):
        await pipeline._step_audio(manifest, tmp_path)


@pytest.mark.skipif(
    not _has_ffmpeg(),
    reason="ffmpeg not installed"
)
@pytest.mark.asyncio
async def test_pipeline_resume():
    """测试断点续跑功能。"""
    request = GenerationRequest(
        topic="除法",
        knowledge_points=["简单除法"],
        num_slides=6,
    )

    pipeline = Pipeline(
        llm=MockLLMProvider(),
        tts=MockTTSProvider(),
    )

    job_id = pipeline.create_job(request)
    await pipeline.run_job(job_id)

    manifest2 = await pipeline.run_job(job_id, from_step="generate_narration")
    assert Path(manifest2.narration_json).exists()
