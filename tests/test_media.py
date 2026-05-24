"""媒体服务测试（字幕、视频合成）。"""

import pytest
import shutil
import tempfile
from pathlib import Path

from app.models.schemas import (
    NarrationScript, PageNarration, AudioArtifact,
    SlideDeck, SlideSpec, SlideType,
)
from app.services.subtitle_service import generate_srt
from app.providers.mock_provider import MockTTSProvider


def test_generate_srt(sample_narration):
    """测试 SRT 字幕生成。"""
    audio_artifacts = [
        AudioArtifact(slide_number=i, file_path=f"/tmp/p{i}.wav", duration_sec=20.0)
        for i in range(1, 7)
    ]
    with tempfile.TemporaryDirectory() as tmp:
        srt_path = str(Path(tmp) / "test.srt")
        result = generate_srt(sample_narration, audio_artifacts, srt_path)
        assert Path(result).exists()
        content = Path(result).read_text(encoding="utf-8")
        assert "-->" in content
        assert "1\n" in content


@pytest.mark.asyncio
async def test_mock_tts_multiple_pages():
    """测试多页音频生成。"""
    tts = MockTTSProvider()
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(1, 4):
            path = str(Path(tmp) / f"page_{i:02d}.wav")
            art = await tts.synthesize(f"这是第{i}页的讲解词", path)
            assert Path(path).exists()
            assert art.duration_sec > 0


def _has_ffmpeg() -> bool:
    from app.core.config import get_settings
    return get_settings().check_ffmpeg()


@pytest.mark.skipif(
    not _has_ffmpeg(),
    reason="ffmpeg not installed"
)
def test_video_compose_smoke():
    """视频合成冒烟测试（需要 ffmpeg）。"""
    from app.services.video_composer import compose_video
    from app.renderers.frame_renderer import render_frame

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # 生成 2 个帧
        frames = []
        for i in range(1, 3):
            spec = SlideSpec(
                slide_number=i, title=f"测试{i}",
                body_bullets=["A"], narration_text="测试",
            )
            fp = str(tmp / f"slide_{i:02d}.png")
            render_frame(spec, fp, 640, 360)
            frames.append(fp)

        # 生成音频
        import asyncio
        tts = MockTTSProvider()
        artifacts = []
        for i in range(1, 3):
            ap = str(tmp / f"audio_{i:02d}.wav")
            art = asyncio.run(tts.synthesize("测试文本内容", ap))
            art.slide_number = i
            artifacts.append(art)

        # 合成视频
        video_path = str(tmp / "test_video.mp4")
        result = compose_video(frames, artifacts, "", video_path, 640, 360)
        assert Path(result).exists()
        assert Path(result).stat().st_size > 0

