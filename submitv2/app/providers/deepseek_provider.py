"""DeepSeek Provider — 通过 DeepSeek API 生成知识点、教案、LaTeX、讲稿。"""

import json
import logging

from openai import AsyncOpenAI

from app.core.config import get_settings
from app.providers.base import LLMProvider
from app.models.schemas import (
    GenerationRequest, LessonPlan, SlideDeck,
    NarrationScript, KnowledgeSearchResult,
)
from app.utils.prompts import (
    build_knowledge_search_prompt,
    build_lesson_plan_prompt,
    build_latex_prompt,
    build_narration_prompt,
    build_slide_deck_prompt,
)

logger = logging.getLogger(__name__)


class DeepSeekLLMProvider(LLMProvider):
    """通过 DeepSeek Chat API 生成结构化内容。"""

    def __init__(self):
        settings = get_settings()
        self.client = AsyncOpenAI(
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
        )
        self.model = settings.deepseek_model

    async def _chat_json(self, system: str, user: str, retries: int = 2) -> dict:
        """调用 LLM 获取 JSON，失败自动重试。"""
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
            except json.JSONDecodeError as e:
                logger.warning("[DeepSeek] JSON 解析失败 (attempt %d): %s", attempt + 1, e)
                if attempt == retries:
                    raise
            except Exception as e:
                logger.warning("[DeepSeek] 调用失败 (attempt %d): %s", attempt + 1, e)
                if attempt == retries:
                    raise
        return {}

    async def _chat_text(self, system: str, user: str, retries: int = 2) -> str:
        """调用 LLM 获取纯文本（用于 LaTeX 生成）。"""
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
                text = resp.choices[0].message.content or ""
                return text
            except Exception as e:
                logger.warning("[DeepSeek] 调用失败 (attempt %d): %s", attempt + 1, e)
                if attempt == retries:
                    raise
        return ""

    async def search_knowledge(
        self, request: GenerationRequest
    ) -> KnowledgeSearchResult:
        logger.info("[DeepSeek] 搜索知识点: %s", request.topic)
        system, user = build_knowledge_search_prompt(request)
        data = await self._chat_json(system, user)
        return KnowledgeSearchResult.model_validate(data)

    async def generate_lesson_plan(self, request: GenerationRequest) -> LessonPlan:
        logger.info("[DeepSeek] 生成教案: %s", request.topic)
        system, user = build_lesson_plan_prompt(request)
        data = await self._chat_json(system, user)
        return LessonPlan.model_validate(data)

    async def generate_latex(
        self, lesson_plan: LessonPlan, request: GenerationRequest
    ) -> str:
        logger.info("[DeepSeek] 生成 Beamer LaTeX: %s", request.topic)
        system, user = build_latex_prompt(lesson_plan, request)
        tex_code = await self._chat_text(system, user)

        tex_code = tex_code.strip()
        if tex_code.startswith("```latex"):
            tex_code = tex_code[len("```latex"):]
        elif tex_code.startswith("```"):
            tex_code = tex_code[len("```"):]
        if tex_code.endswith("```"):
            tex_code = tex_code[:-len("```")]
        tex_code = tex_code.strip()

        if "\\documentclass" not in tex_code:
            raise ValueError("DeepSeek 返回的内容不是有效的 LaTeX Beamer 代码")

        return tex_code

    async def generate_slide_deck(
        self, lesson_plan: LessonPlan, request: GenerationRequest
    ) -> SlideDeck:
        logger.info("[DeepSeek] 生成结构化 PPT: %s", request.topic)
        system, user = build_slide_deck_prompt(lesson_plan, request)
        data = await self._chat_json(system, user)
        return SlideDeck.model_validate(data)

    async def generate_narration(
        self, slide_deck: SlideDeck, request: GenerationRequest
    ) -> NarrationScript:
        logger.info("[DeepSeek] 生成讲解词: %s", request.topic)
        system, user = build_narration_prompt(slide_deck, request)
        data = await self._chat_json(system, user)
        return NarrationScript.model_validate(data)
