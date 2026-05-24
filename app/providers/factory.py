"""Provider 工厂 — 根据配置创建对应的 Provider 实例。"""

import logging
from app.core.config import get_settings
from app.providers.base import LLMProvider, TTSProvider

logger = logging.getLogger(__name__)


def create_llm_provider() -> LLMProvider:
    settings = get_settings()
    name = settings.llm_provider.lower()
    if name == "deepseek":
        if not settings.deepseek_api_key:
            logger.warning("未设置 DEEPSEEK_API_KEY，自动回退到 MockLLMProvider")
            from app.providers.mock_provider import MockLLMProvider
            return MockLLMProvider()
        from app.providers.deepseek_provider import DeepSeekLLMProvider
        return DeepSeekLLMProvider()
    elif name == "openai":
        if not settings.openai_api_key:
            logger.warning("未设置 OPENAI_API_KEY，自动回退到 MockLLMProvider")
            from app.providers.mock_provider import MockLLMProvider
            return MockLLMProvider()
        from app.providers.openai_provider import OpenAILLMProvider
        return OpenAILLMProvider()
    else:
        from app.providers.mock_provider import MockLLMProvider
        return MockLLMProvider()


def create_tts_provider() -> TTSProvider:
    settings = get_settings()
    name = settings.tts_provider.lower()
    if name == "vocu":
        if not settings.vocu_api_key:
            logger.warning("未设置 VOCU_API_KEY，自动回退到 MockTTSProvider")
            from app.providers.mock_provider import MockTTSProvider
            return MockTTSProvider()
        from app.providers.vocu_provider import VocuTTSProvider
        return VocuTTSProvider()
    elif name == "openai":
        if not settings.openai_api_key:
            logger.warning("未设置 OPENAI_API_KEY，自动回退到 MockTTSProvider")
            from app.providers.mock_provider import MockTTSProvider
            return MockTTSProvider()
        from app.providers.openai_provider import OpenAITTSProvider
        return OpenAITTSProvider()
    else:
        from app.providers.mock_provider import MockTTSProvider
        return MockTTSProvider()
