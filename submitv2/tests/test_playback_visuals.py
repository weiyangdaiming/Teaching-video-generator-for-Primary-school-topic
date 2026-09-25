from pathlib import Path

import pytest
from pydantic import ValidationError
from pptx import Presentation
from sqlmodel import Session

from app.models.schemas import (
    AudioArtifact,
    ArtifactManifest,
    ClockVisual,
    NarrationScript,
    PageNarration,
    SlideDeck,
    SlideSpec,
    SlideType,
    TeachingBeat,
    TimelineVisual,
    VisualSpec,
)
from app.renderers.frame_renderer import render_all_frames
from app.renderers.pptx_renderer import render_pptx
from app.services.playback import expand_deck_to_playback, narration_from_playback
from app.services.pipeline import Pipeline
from app.services.subtitle_service import generate_srt
from app.db.engine import get_engine
from app.db.models import JobRecord
from app.providers.mock_provider import MockLLMProvider, MockTTSProvider


def _deck_with_visual_beats() -> SlideDeck:
    return SlideDeck(
        topic="Time",
        slides=[
            SlideSpec(
                slide_number=1,
                slide_type=SlideType.COVER,
                title="Time",
                narration_text="Welcome to the lesson.",
            ),
            SlideSpec(
                slide_number=2,
                slide_type=SlideType.KNOWLEDGE,
                title="Read a clock",
                body_bullets=["Look at the hands"],
                beats=[
                    TeachingBeat(
                        beat_id="clock-eight",
                        title="Eight o'clock",
                        body_bullets=["Hour hand at 8", "Minute hand at 12"],
                        visual=VisualSpec(
                            kind="clock",
                            clock=ClockVisual(hour=8, minute=0, highlight_hand="hour"),
                        ),
                        narration_text="The hour hand points to eight, so it is eight o'clock.",
                    ),
                    TeachingBeat(
                        beat_id="minutes-axis",
                        title="Count minutes",
                        body_bullets=["Five minutes each tick"],
                        visual=VisualSpec(
                            kind="timeline",
                            timeline=TimelineVisual(
                                unit="minute",
                                start_value=0,
                                end_value=60,
                                tick_interval=5,
                                highlight_value=30,
                            ),
                        ),
                        narration_text="The highlighted tick is thirty minutes.",
                    ),
                ],
            ),
        ],
    )


def test_visual_specs_reject_invalid_component_and_timeline():
    with pytest.raises(ValidationError):
        VisualSpec(kind="clock")

    with pytest.raises(ValidationError):
        TimelineVisual(unit="minute", start_value=0, end_value=60, tick_interval=5, highlight_value=31)


def test_playback_expands_beats_and_keeps_narration_aligned():
    playback = expand_deck_to_playback(_deck_with_visual_beats())

    assert [slide.beat_id for slide in playback.slides] == [
        "slide-1-beat-1",
        "clock-eight",
        "minutes-axis",
    ]
    assert playback.slides[1].source_slide_number == 2
    assert playback.slides[1].visual.kind == "clock"

    narration = narration_from_playback(playback)
    assert [page.beat_id for page in narration.pages] == [slide.beat_id for slide in playback.slides]
    assert narration.pages[2].narration_text == playback.slides[2].narration_text


def test_visual_beats_render_to_pptx_and_frames(tmp_path):
    playback = expand_deck_to_playback(_deck_with_visual_beats())
    pptx_path = tmp_path / "deck.pptx"
    render_pptx(playback, str(pptx_path))

    assert pptx_path.exists()
    assert len(Presentation(str(pptx_path)).slides) == 3

    frames = render_all_frames(playback, str(tmp_path / "frames"), width=640, height=360)
    assert len(frames) == 3
    assert all(Path(frame).stat().st_size > 0 for frame in frames)


def test_subtitles_reserve_each_beat_pause(tmp_path):
    narration = NarrationScript(
        topic="Time",
        pages=[
            PageNarration(slide_number=1, narration_text="First beat.", pause_after_sec=2.0),
            PageNarration(slide_number=2, narration_text="Second beat.", pause_after_sec=0.5),
        ],
    )
    artifacts = [
        AudioArtifact(slide_number=1, file_path="one.mp3", duration_sec=10.0),
        AudioArtifact(slide_number=2, file_path="two.mp3", duration_sec=10.0),
    ]

    srt_path = tmp_path / "subtitles.srt"
    generate_srt(narration, artifacts, str(srt_path))
    assert "00:00:12,000 --> 00:00:22,000" in srt_path.read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_pipeline_uses_playback_states_for_visual_beats(sample_request):
    class VisualBeatLLM(MockLLMProvider):
        async def generate_slide_deck(self, lesson_plan, request):
            deck = _deck_with_visual_beats()
            for number in range(3, request.num_slides + 1):
                deck.slides.append(
                    SlideSpec(
                        slide_number=number,
                        slide_type=SlideType.KNOWLEDGE,
                        title=f"Static {number}",
                        narration_text=f"This is static playback state {number}.",
                    )
                )
            return deck

    pipeline = Pipeline(llm=VisualBeatLLM(), tts=MockTTSProvider())
    job_id = pipeline.create_job(sample_request)
    with Session(get_engine()) as session:
        record = session.get(JobRecord, job_id)

    assert record is not None
    manifest = ArtifactManifest.model_validate_json(record.artifacts_json)
    output_dir = Path(record.output_dir)
    manifest = await pipeline._step_search(sample_request, manifest, output_dir)
    manifest = await pipeline._step_plan(sample_request, manifest, output_dir)
    manifest = await pipeline._step_latex(sample_request, manifest, output_dir)
    manifest = await pipeline._step_frames(sample_request, manifest, output_dir)
    manifest = await pipeline._step_narration(sample_request, manifest, output_dir)
    manifest = await pipeline._step_audio(manifest, output_dir)

    playback = SlideDeck.model_validate_json(Path(manifest.playback_slides_json).read_text(encoding="utf-8"))
    narration = NarrationScript.model_validate_json(Path(manifest.narration_json).read_text(encoding="utf-8"))
    assert len(playback.slides) == sample_request.num_slides + 1
    assert [page.beat_id for page in narration.pages] == [slide.beat_id for slide in playback.slides]
    assert len(manifest.frame_files) == len(manifest.audio_files) == len(playback.slides)
