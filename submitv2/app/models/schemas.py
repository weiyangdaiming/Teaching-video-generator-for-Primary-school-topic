"""核心数据模型 — Pydantic v2 schemas。"""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


# ── 请求 ──────────────────────────────────────────────

class GenerationRequest(BaseModel):
    """用户提交的生成请求。"""
    grade: str = "小学三年级"
    subject: str = "数学"
    topic: str
    knowledge_points: list[str] = Field(default_factory=list)
    num_slides: int = Field(default=12, ge=6, le=20)
    style: str = "活泼、易懂、适合视频讲解"
    voice_style: str = "温柔、自然、普通话"
    generate_exercises: bool = True
    generate_homework: bool = True
    language: str = "zh-CN"


# ── 知识点搜索 ──────────────────────────────────────────

class KnowledgePoint(BaseModel):
    """单个知识点。"""
    name: str
    description: str
    examples: list[str] = Field(default_factory=list)
    difficulty: str = "基础"


class KnowledgeSearchResult(BaseModel):
    """知识点搜索结果。"""
    topic: str
    grade: str
    subject: str
    knowledge_points: list[KnowledgePoint]
    related_topics: list[str] = Field(default_factory=list)
    teaching_suggestions: list[str] = Field(default_factory=list)


# ── 教案 ──────────────────────────────────────────────

class TeachingPhase(BaseModel):
    phase_name: str
    duration_minutes: int = 0
    content: str
    activities: list[str] = Field(default_factory=list)


class LessonPlan(BaseModel):
    """教案结构。"""
    topic: str
    grade: str
    subject: str
    teaching_objectives: list[str]
    key_points: list[str]
    difficult_points: list[str]
    teaching_aids: list[str] = Field(default_factory=list)
    teaching_phases: list[TeachingPhase]
    exercises: list[str] = Field(default_factory=list)
    homework: list[str] = Field(default_factory=list)
    summary: str = ""


# ── PPT 页面规格 ──────────────────────────────────────

class SlideType(str, Enum):
    COVER = "cover"
    INTRO = "intro"
    KNOWLEDGE = "knowledge"
    EXAMPLE = "example"
    EXERCISE = "exercise"
    SUMMARY = "summary"
    HOMEWORK = "homework"


class ClockVisual(BaseModel):
    """Parameters for a programmatically drawn analog clock."""

    model_config = ConfigDict(extra="forbid")

    hour: int = Field(ge=0, le=23)
    minute: int = Field(ge=0, le=59)
    second: int = Field(default=0, ge=0, le=59)
    highlight_hand: Literal["", "hour", "minute", "second"] = ""
    show_second_hand: bool = True
    show_digital_time: bool = True


class TimelineVisual(BaseModel):
    """Parameters for a fixed-layout time axis."""

    model_config = ConfigDict(extra="forbid")

    unit: Literal["hour", "minute", "second"]
    start_value: int
    end_value: int
    tick_interval: int = Field(gt=0)
    highlight_value: int | None = None

    @model_validator(mode="after")
    def validate_scale(self):
        if self.end_value <= self.start_value:
            raise ValueError("end_value must be greater than start_value")
        if (self.end_value - self.start_value) // self.tick_interval > 20:
            raise ValueError("timeline supports at most 20 intervals")
        if self.highlight_value is not None:
            if not self.start_value <= self.highlight_value <= self.end_value:
                raise ValueError("highlight_value must be inside the timeline range")
            if (self.highlight_value - self.start_value) % self.tick_interval:
                raise ValueError("highlight_value must fall on a timeline tick")
        return self


class VisualSpec(BaseModel):
    """Restricted visual DSL produced by the text-only LLM."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["clock", "timeline"]
    clock: ClockVisual | None = None
    timeline: TimelineVisual | None = None

    @model_validator(mode="after")
    def validate_component(self):
        if self.kind == "clock" and (self.clock is None or self.timeline is not None):
            raise ValueError("clock visual requires clock only")
        if self.kind == "timeline" and (self.timeline is None or self.clock is not None):
            raise ValueError("timeline visual requires timeline only")
        return self


class TeachingBeat(BaseModel):
    """One visible teaching state with exactly one narration segment."""

    model_config = ConfigDict(extra="forbid")

    beat_id: str = Field(min_length=1, max_length=80)
    title: str = ""
    body_bullets: list[str] = Field(default_factory=list, max_length=5)
    visual: VisualSpec | None = None
    narration_text: str = Field(min_length=1, max_length=600)
    estimated_duration_sec: int = Field(default=15, ge=10, le=60)
    pause_after_sec: float = Field(default=0.5, ge=0, le=10)


class SlideSpec(BaseModel):
    """统一的页面中间结构，供 PPTX 和 PNG 渲染共用。"""
    slide_number: int
    slide_type: SlideType = SlideType.KNOWLEDGE
    title: str
    learning_goal: str = ""
    body_bullets: list[str] = Field(default_factory=list)
    example: str = ""
    teacher_note: str = ""
    narration_text: str = ""
    visual_hint: str = ""
    estimated_duration_sec: int = Field(default=30, ge=10, le=90)
    visual: VisualSpec | None = None
    beats: list[TeachingBeat] = Field(default_factory=list, max_length=6)
    beat_id: str = ""
    source_slide_number: int = Field(default=0, ge=0)
    pause_after_sec: float = Field(default=0.5, ge=0, le=10)


class SlideDeck(BaseModel):
    """整套 PPT 页面集合。"""
    topic: str
    slides: list[SlideSpec]


# ── 讲解词 ──────────────────────────────────────────────

class PageNarration(BaseModel):
    slide_number: int
    narration_text: str
    estimated_duration_sec: int = 30
    pause_after_sec: float = 1.0
    beat_id: str = ""
    source_slide_number: int = 0


class NarrationScript(BaseModel):
    """全课讲解词。"""
    topic: str
    pages: list[PageNarration]


# ── 产物清单 ──────────────────────────────────────────────

class ArtifactManifest(BaseModel):
    """一次任务的所有产物路径。"""
    job_id: str
    output_dir: str
    knowledge_json: str = ""
    lesson_plan_json: str = ""
    lesson_plan_md: str = ""
    slides_json: str = ""
    playback_slides_json: str = ""
    latex_path: str = ""
    pdf_path: str = ""
    narration_json: str = ""
    pptx_path: str = ""
    subtitle_path: str = ""
    audio_files: list[str] = Field(default_factory=list)
    frame_files: list[str] = Field(default_factory=list)
    video_path: str = ""


# ── 任务 ──────────────────────────────────────────────

class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class JobStep(str, Enum):
    SEARCH_KNOWLEDGE = "search_knowledge"
    PLAN_LESSON = "plan_lesson"
    GENERATE_LATEX = "generate_latex"
    COMPILE_PDF = "compile_pdf"
    PDF_TO_FRAMES = "pdf_to_frames"
    GENERATE_NARRATION = "generate_narration"
    SYNTHESIZE_AUDIO = "synthesize_audio"
    COMPOSE_VIDEO = "compose_video"


ALL_STEPS = list(JobStep)


class AudioArtifact(BaseModel):
    """单页音频产物。"""
    slide_number: int
    file_path: str
    duration_sec: float = 0.0
    beat_id: str = ""
    pause_after_sec: float = Field(default=0.5, ge=0, le=10)
