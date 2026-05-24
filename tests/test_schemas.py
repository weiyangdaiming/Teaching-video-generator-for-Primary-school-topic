"""Schema 校验测试。"""

import pytest
from pydantic import ValidationError
from app.models.schemas import (
    GenerationRequest, LessonPlan, SlideSpec, SlideDeck,
    SlideType, NarrationScript, PageNarration, ArtifactManifest,
    TeachingPhase,
)


def test_generation_request_defaults():
    req = GenerationRequest(topic="加减法")
    assert req.grade == "小学三年级"
    assert req.num_slides == 12
    assert req.generate_exercises is True


def test_generation_request_validation():
    with pytest.raises(ValidationError):
        GenerationRequest(topic="x", num_slides=1)  # < 6

    with pytest.raises(ValidationError):
        GenerationRequest(topic="x", num_slides=30)  # > 20


def test_slide_spec():
    spec = SlideSpec(
        slide_number=1, title="封面", slide_type=SlideType.COVER,
        body_bullets=["a", "b"],
        narration_text="同学们好",
        estimated_duration_sec=25,
    )
    assert spec.slide_type == SlideType.COVER
    assert len(spec.body_bullets) == 2


def test_slide_spec_duration_validation():
    with pytest.raises(ValidationError):
        SlideSpec(slide_number=1, title="x", estimated_duration_sec=5)  # < 10


def test_lesson_plan():
    plan = LessonPlan(
        topic="测试", grade="三年级", subject="数学",
        teaching_objectives=["目标1"],
        key_points=["重点1"],
        difficult_points=["难点1"],
        teaching_phases=[
            TeachingPhase(phase_name="导入", content="引入")
        ],
    )
    assert plan.topic == "测试"


def test_slide_deck_serialization(sample_deck):
    json_str = sample_deck.model_dump_json()
    restored = SlideDeck.model_validate_json(json_str)
    assert len(restored.slides) == len(sample_deck.slides)
    assert restored.topic == sample_deck.topic


def test_narration_script(sample_narration):
    assert len(sample_narration.pages) == 6
    assert sample_narration.pages[0].slide_number == 1


def test_artifact_manifest():
    m = ArtifactManifest(job_id="test123", output_dir="/tmp/test")
    assert m.audio_files == []
    assert m.video_path == ""

