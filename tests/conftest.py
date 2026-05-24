"""测试配置与公共 fixtures。"""

import os
import pytest
import tempfile
from pathlib import Path

# 在测试环境下使用临时目录
os.environ["OUTPUT_DIR"] = str(Path(tempfile.mkdtemp()) / "test_outputs")
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["TTS_PROVIDER"] = "mock"

from app.core.config import get_settings, Settings
from app.db.engine import init_db
from app.models.schemas import GenerationRequest, SlideDeck, SlideSpec, SlideType, NarrationScript, PageNarration
from app.providers.mock_provider import MockLLMProvider, MockTTSProvider


@pytest.fixture(autouse=True)
def _setup_db():
    """每个测试前初始化数据库。"""
    # Clear lru_cache
    get_settings.cache_clear()
    init_db()


@pytest.fixture
def sample_request():
    return GenerationRequest(
        topic="时分秒",
        knowledge_points=["认识秒", "时间单位换算"],
        num_slides=6,
    )


@pytest.fixture
def sample_deck():
    slides = []
    for i in range(1, 7):
        slides.append(SlideSpec(
            slide_number=i,
            slide_type=SlideType.KNOWLEDGE,
            title=f"测试页{i}",
            body_bullets=["要点A", "要点B"],
            narration_text=f"这是第{i}页的测试讲解词，同学们好。",
            estimated_duration_sec=20,
        ))
    slides[0].slide_type = SlideType.COVER
    slides[-1].slide_type = SlideType.SUMMARY
    return SlideDeck(topic="测试", slides=slides)


@pytest.fixture
def sample_narration(sample_deck):
    pages = []
    for s in sample_deck.slides:
        pages.append(PageNarration(
            slide_number=s.slide_number,
            narration_text=s.narration_text,
            estimated_duration_sec=s.estimated_duration_sec,
        ))
    return NarrationScript(topic="测试", pages=pages)


@pytest.fixture
def mock_llm():
    return MockLLMProvider()


@pytest.fixture
def mock_tts():
    return MockTTSProvider()

