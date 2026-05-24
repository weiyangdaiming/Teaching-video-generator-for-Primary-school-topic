"""Provider 测试。"""

import pytest
import tempfile
from pathlib import Path

from app.models.schemas import GenerationRequest
from app.providers.mock_provider import MockLLMProvider, MockTTSProvider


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
    assert tex_code.count("\\begin{frame}") == sample_request.num_slides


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
