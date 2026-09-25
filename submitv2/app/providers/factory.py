"""Provider 工厂 — 根据配置创建对应的 Provider 实例。"""

import logging
from app.core.config import get_settings
from app.providers.base import LLMProvider, TTSProvider

logger = logging.getLogger(__name__)


def create_llm_provider() -> LLMProvider:
    settings = get_settings()
    name = settings.llm_provider.lower()
    if name == "deepseek":
        if not settings.deepseek_api_key or settings.deepseek_api_key == "sk-your-key-here":
            raise RuntimeError("DEEPSEEK_API_KEY 未配置，无法使用 DeepSeek 真实接口")
        from app.providers.deepseek_provider import DeepSeekLLMProvider
        return DeepSeekLLMProvider()
    elif name == "openai":
        if not settings.openai_api_key or settings.openai_api_key == "sk-your-key-here":
            raise RuntimeError("OPENAI_API_KEY 未配置，无法使用 OpenAI 真实接口")
        from app.providers.openai_provider import OpenAILLMProvider
        return OpenAILLMProvider()
    else:
        raise ValueError(f"不支持的 LLM_PROVIDER: {settings.llm_provider}")


def create_tts_provider() -> TTSProvider:
    settings = get_settings()
    name = settings.tts_provider.lower()
    if name == "vocu":
        if not settings.vocu_api_key or settings.vocu_api_key == "sk-your-key-here":
            raise RuntimeError("VOCU_API_KEY 未配置，无法使用 vocu.ai 真实接口")
        from app.providers.vocu_provider import VocuTTSProvider
        return VocuTTSProvider()
    elif name == "openai":
        if not settings.openai_api_key or settings.openai_api_key == "sk-your-key-here":
            raise RuntimeError("OPENAI_API_KEY 未配置，无法使用 OpenAI TTS 真实接口")
        from app.providers.openai_provider import OpenAITTSProvider
        return OpenAITTSProvider()
    else:
        raise ValueError(f"不支持的 TTS_PROVIDER: {settings.tts_provider}")
