"""OpenAI Provider — 真实 LLM 和 TTS 实现。"""

import json
import logging
from pathlib import Path

from openai import AsyncOpenAI

from app.core.config import get_settings
from app.providers.base import LLMProvider, TTSProvider
from app.models.schemas import (
    GenerationRequest, LessonPlan, SlideDeck,
    NarrationScript, AudioArtifact, KnowledgeSearchResult,
)
from app.utils.prompts import (
    build_knowledge_search_prompt,
    build_lesson_plan_prompt,
    build_latex_prompt,
    build_narration_prompt,
    build_slide_deck_prompt,
)

logger = logging.getLogger(__name__)


class OpenAILLMProvider(LLMProvider):
    """通过 OpenAI Chat API 生成结构化内容。"""

    def __init__(self):
        settings = get_settings()
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_text_model

    async def _chat_json(self, system: str, user: str, retries: int = 2) -> dict:
        for attempt in range(retries + 1):
            try:
                resp = await self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.7,
                )
                text = resp.choices[0].message.content or "{}"
                return json.loads(text)
            except (json.JSONDecodeError, Exception) as e:
                logger.warning("LLM 调用失败 (attempt %d): %s", attempt + 1, e)
                if attempt == retries:
                    raise
        return {}

    async def _chat_text(self, system: str, user: str, retries: int = 2) -> str:
        for attempt in range(retries + 1):
            try:
                resp = await self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    temperature=0.7,
                )
                return resp.choices[0].message.content or ""
            except Exception as e:
                logger.warning("LLM 调用失败 (attempt %d): %s", attempt + 1, e)
                if attempt == retries:
                    raise
        return ""

    async def search_knowledge(
        self, request: GenerationRequest
    ) -> KnowledgeSearchResult:
        logger.info("[OpenAI] 搜索知识点: %s", request.topic)
        system, user = build_knowledge_search_prompt(request)
        data = await self._chat_json(system, user)
        return KnowledgeSearchResult.model_validate(data)

    async def generate_lesson_plan(self, request: GenerationRequest) -> LessonPlan:
        logger.info("[OpenAI] 生成教案: %s", request.topic)
        system, user = build_lesson_plan_prompt(request)
        data = await self._chat_json(system, user)
        return LessonPlan.model_validate(data)

    async def generate_latex(
        self, lesson_plan: LessonPlan, request: GenerationRequest
    ) -> str:
        logger.info("[OpenAI] 生成 Beamer LaTeX: %s", request.topic)
        system, user = build_latex_prompt(lesson_plan, request)
        tex_code = await self._chat_text(system, user)
        tex_code = tex_code.strip()
        if tex_code.startswith("```latex"):
            tex_code = tex_code[len("```latex"):]
        elif tex_code.startswith("```"):
            tex_code = tex_code[len("```"):]
        if tex_code.endswith("```"):
            tex_code = tex_code[:-len("```")]
        return tex_code.strip()

    async def generate_slide_deck(
        self, lesson_plan: LessonPlan, request: GenerationRequest
    ) -> SlideDeck:
        logger.info("[OpenAI] 生成结构化 PPT: %s", request.topic)
        system, user = build_slide_deck_prompt(lesson_plan, request)
        data = await self._chat_json(system, user)
        return SlideDeck.model_validate(data)

    async def generate_narration(
        self, slide_deck: SlideDeck, request: GenerationRequest
    ) -> NarrationScript:
        logger.info("[OpenAI] 生成讲解词: %s", request.topic)
        system, user = build_narration_prompt(slide_deck, request)
        data = await self._chat_json(system, user)
        return NarrationScript.model_validate(data)


class OpenAITTSProvider(TTSProvider):
    """通过 OpenAI TTS API 合成音频。"""

    def __init__(self):
        settings = get_settings()
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_tts_model
        self.default_voice = settings.openai_tts_voice

    async def synthesize(
        self, text: str, output_path: str, voice: str = ""
    ) -> AudioArtifact:
        voice = voice or self.default_voice
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        resp = await self.client.audio.speech.create(
            model=self.model,
            voice=voice,
            input=text,
            response_format="mp3",
        )
        resp.stream_to_file(output_path)

        duration_sec = max(3.0, len(text) * 0.15)
        logger.info("[OpenAI TTS] 生成音频: %s", output_path)
        return AudioArtifact(
            slide_number=0, file_path=output_path, duration_sec=duration_sec
        )
