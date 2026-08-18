"""Provider 抽象接口。"""

from abc import ABC, abstractmethod
from app.models.schemas import (
    GenerationRequest,
    LessonPlan,
    SlideDeck,
    NarrationScript,
    AudioArtifact,
    KnowledgeSearchResult,
)


class LLMProvider(ABC):
    """LLM 抽象接口。"""

    @abstractmethod
    async def search_knowledge(
        self, request: GenerationRequest
    ) -> KnowledgeSearchResult:
        """搜索知识点。"""
        ...

    @abstractmethod
    async def generate_lesson_plan(self, request: GenerationRequest) -> LessonPlan:
        """生成教案。"""
        ...

    @abstractmethod
    async def generate_latex(
        self, lesson_plan: LessonPlan, request: GenerationRequest
    ) -> str:
        """生成 Beamer LaTeX 代码，返回 .tex 文件内容。"""
        ...

    @abstractmethod
    async def generate_slide_deck(
        self, lesson_plan: LessonPlan, request: GenerationRequest
    ) -> SlideDeck:
        """Generate structured slide content for PPTX/PNG rendering."""
        ...

    @abstractmethod
    async def generate_narration(
        self, slide_deck: SlideDeck, request: GenerationRequest
    ) -> NarrationScript:
        """生成逐页讲解词（含章节停顿标记）。"""
        ...


class TTSProvider(ABC):
    """TTS 抽象接口。"""

    @abstractmethod
    async def synthesize(
        self, text: str, output_path: str, voice: str = ""
    ) -> AudioArtifact:
        """将文本合成为音频文件，返回音频产物信息。"""
        ...
