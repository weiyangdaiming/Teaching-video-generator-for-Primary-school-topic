"""应用配置模块，从 .env 读取所有配置项。"""

import os
import shutil
from pathlib import Path
from functools import lru_cache

from pydantic_settings import BaseSettings
from dotenv import load_dotenv

from app.runtime import ensure_runtime_layout

PROJECT_ROOT = ensure_runtime_layout()
load_dotenv(PROJECT_ROOT / ".env")

def _resolve_runtime_path(value: str) -> Path:
    path = Path(os.path.expandvars(os.path.expanduser(value)))
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path


class Settings(BaseSettings):
    """全局配置，所有项均可通过环境变量覆盖。"""

    app_env: str = "development"
    output_dir: str = str(PROJECT_ROOT / "outputs")
    database_url: str = f"sqlite:///{PROJECT_ROOT / 'data' / 'mathvideo.db'}"

    # DeepSeek
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-v4-flash"

    # OpenAI（保留向后兼容）
    openai_api_key: str = ""
    openai_text_model: str = "gpt-4o"
    openai_tts_model: str = "tts-1"
    openai_tts_voice: str = "alloy"

    # vocu.ai TTS
    vocu_api_key: str = ""
    vocu_base_url: str = "https://v1.vocu.ai"
    vocu_voice_id: str = ""
    vocu_speech_rate: float = 0.9
    vocu_preset: str = "stable"

    # Provider 选择
    llm_provider: str = "deepseek"
    tts_provider: str = "vocu"

    # 字体
    default_font_path: str = ""

    # ffmpeg
    ffmpeg_binary: str = "ffmpeg"

    # 视频
    video_width: int = 1280
    video_height: int = 720

    # LaTeX 编译
    latex_compiler: str = "xelatex"

    # 默认参数
    default_ppt_pages: int = 12
    default_language: str = "zh-CN"

    model_config = {
        "env_file": str(PROJECT_ROOT / ".env"),
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @property
    def output_path(self) -> Path:
        p = _resolve_runtime_path(self.output_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def resolved_database_url(self) -> str:
        prefix = "sqlite:///"
        if not self.database_url.startswith(prefix):
            return self.database_url

        raw_path = self.database_url[len(prefix):]
        if raw_path == ":memory:":
            return self.database_url

        path = _resolve_runtime_path(raw_path)
        return f"{prefix}{path.as_posix()}"

    @property
    def db_path(self) -> Path:
        url = self.resolved_database_url.replace("sqlite:///", "")
        p = Path(url)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def resolve_font_path(self) -> str:
        if self.default_font_path and Path(self.default_font_path).exists():
            return self.default_font_path
        candidates = [
            "/System/Library/Fonts/STHeiti Medium.ttc",
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/Supplemental/Songti.ttc",
            "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
            "/Library/Fonts/Arial Unicode.ttf",
            "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
            "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/simsun.ttc",
            "C:/Windows/Fonts/simhei.ttf",
        ]
        for c in candidates:
            if Path(c).exists():
                return c
        raise FileNotFoundError(
            "未找到中文字体！请通过 DEFAULT_FONT_PATH 环境变量指定字体路径。"
        )

    def resolve_ffmpeg(self) -> str:
        if self.ffmpeg_binary != "ffmpeg" and shutil.which(self.ffmpeg_binary):
            return self.ffmpeg_binary
        if shutil.which("ffmpeg"):
            return "ffmpeg"
        try:
            import imageio_ffmpeg
            return imageio_ffmpeg.get_ffmpeg_exe()
        except (ImportError, RuntimeError):
            pass
        return self.ffmpeg_binary

    def check_ffmpeg(self) -> bool:
        resolved = self.resolve_ffmpeg()
        return shutil.which(resolved) is not None or Path(resolved).is_file()

    def resolve_latex_compiler(self) -> str:
        if shutil.which(self.latex_compiler):
            return self.latex_compiler
        return self.latex_compiler


@lru_cache()
def get_settings() -> Settings:
    return Settings()
