"""Provider 测试。"""

import pytest
import tempfile
from pathlib import Path

import httpx

from app.providers.vocu_provider import VocuTTSProvider


@pytest.mark.asyncio
async def test_mock_llm_knowledge_search(sample_request, mock_llm):
    result = await mock_llm.search_knowledge(sample_request)
    assert result.topic == "时分秒"
    assert len(result.knowledge_points) >= 1


@pytest.mark.asyncio
async def test_mock_llm_lesson_plan(sample_request, mock_llm):
    plan = await mock_llm.generate_lesson_plan(sample_request)
    assert plan.topic == "时分秒"
    assert len(plan.teaching_objectives) >= 1
    assert len(plan.teaching_phases) >= 1


@pytest.mark.asyncio
async def test_mock_llm_latex(sample_request, mock_llm):
    plan = await mock_llm.generate_lesson_plan(sample_request)
    tex_code = await mock_llm.generate_latex(plan, sample_request)
    assert "\\documentclass" in tex_code
    assert "\\begin{document}" in tex_code


@pytest.mark.asyncio
async def test_mock_llm_slide_deck(sample_request, mock_llm):
    plan = await mock_llm.generate_lesson_plan(sample_request)
    deck = await mock_llm.generate_slide_deck(plan, sample_request)
    assert deck.topic == sample_request.topic
    assert len(deck.slides) == sample_request.num_slides
    assert deck.slides[0].slide_number == 1


@pytest.mark.asyncio
async def test_mock_llm_narration(sample_request, mock_llm):
    from app.models.schemas import SlideDeck, SlideSpec, SlideType
    deck = SlideDeck(
        topic=sample_request.topic,
        slides=[
            SlideSpec(slide_number=1, slide_type=SlideType.COVER, title="封面"),
            SlideSpec(slide_number=2, slide_type=SlideType.KNOWLEDGE, title="知识点"),
        ]
    )
    narration = await mock_llm.generate_narration(deck, sample_request)
    assert len(narration.pages) == 2


@pytest.mark.asyncio
async def test_mock_tts_synthesize(mock_tts):
    with tempfile.TemporaryDirectory() as tmp:
        output_path = str(Path(tmp) / "test.wav")
        artifact = await mock_tts.synthesize("你好同学们", output_path)
        assert Path(output_path).exists()
        assert artifact.duration_sec > 0
        assert Path(output_path).stat().st_size > 0


@pytest.mark.asyncio
async def test_vocu_download_audio_retries_timeout(tmp_path):
    class TimeoutStream:
        async def __aenter__(self):
            raise httpx.ReadTimeout("timeout")

        async def __aexit__(self, exc_type, exc, tb):
            return False

    class SuccessStream:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        def raise_for_status(self):
            return None

        async def aiter_bytes(self):
            yield b"audio"
            yield b"-bytes"

    class RetryClient:
        is_closed = False

        def __init__(self):
            self.attempts = 0

        def stream(self, method, url):
            self.attempts += 1
            if self.attempts == 1:
                return TimeoutStream()
            return SuccessStream()

    provider = VocuTTSProvider()
    client = RetryClient()
    provider._client = client

    output_path = tmp_path / "voice.mp3"
    await provider._download_audio("https://example.invalid/voice.mp3", str(output_path))

    assert client.attempts == 2
    assert output_path.read_bytes() == b"audio-bytes"
    assert not output_path.with_name(output_path.name + ".download").exists()
