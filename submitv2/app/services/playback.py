"""Convert conceptual teaching slides into deterministic playback states."""

from __future__ import annotations

from app.models.schemas import NarrationScript, PageNarration, SlideDeck, SlideSpec


def expand_deck_to_playback(deck: SlideDeck) -> SlideDeck:
    """Expand optional teaching beats while preserving legacy decks unchanged."""
    playback: list[SlideSpec] = []

    for source in deck.slides:
        if not source.beats:
            state = source.model_copy(deep=True)
            state.slide_number = len(playback) + 1
            state.source_slide_number = source.slide_number
            state.beat_id = source.beat_id or f"slide-{source.slide_number}-beat-1"
            playback.append(state)
            continue

        for beat in source.beats:
            state = source.model_copy(deep=True)
            state.slide_number = len(playback) + 1
            state.source_slide_number = source.slide_number
            state.beat_id = beat.beat_id
            state.title = beat.title or source.title
            state.body_bullets = beat.body_bullets or source.body_bullets
            state.narration_text = beat.narration_text
            state.estimated_duration_sec = beat.estimated_duration_sec
            state.pause_after_sec = beat.pause_after_sec
            state.visual = beat.visual
            state.beats = []
            playback.append(state)

    beat_ids = [state.beat_id for state in playback]
    if len(beat_ids) != len(set(beat_ids)):
        raise ValueError("Teaching beat IDs must be unique across the deck")
    if not playback:
        raise ValueError("Slide deck must contain at least one playback state")
    return SlideDeck(topic=deck.topic, slides=playback)


def narration_from_playback(deck: SlideDeck) -> NarrationScript:
    """Use narration authored with each visual state, never a second LLM pass."""
    pages: list[PageNarration] = []
    for state in deck.slides:
        narration = state.narration_text.strip()
        if not narration:
            raise ValueError(f"Playback beat {state.beat_id} has no narration_text")
        pages.append(
            PageNarration(
                slide_number=state.slide_number,
                source_slide_number=state.source_slide_number or state.slide_number,
                beat_id=state.beat_id,
                narration_text=narration,
                estimated_duration_sec=state.estimated_duration_sec,
                pause_after_sec=state.pause_after_sec,
            )
        )
    return NarrationScript(topic=deck.topic, pages=pages)
