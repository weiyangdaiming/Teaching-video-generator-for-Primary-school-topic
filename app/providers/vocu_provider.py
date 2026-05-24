"""vocu.ai TTS Provider — 通过 vocu.ai REST API 合成语音。"""

import asyncio
import logging
from pathlib import Path

import httpx

from app.core.config import get_settings
from app.providers.base import TTSProvider
from app.models.schemas import AudioArtifact

logger = logging.getLogger(__name__)

MAX_TTS_CHARS = 150
DOWNLOAD_RETRIES = 3


def _split_text(text: str, max_chars: int = MAX_TTS_CHARS) -> list[str]:
    """将长文本按句子拆分为不超过 max_chars 的片段。"""
    if len(text) <= max_chars:
        return [text]

    import re
    sentences = re.split(r'(?<=[。！？；，、])', text)
    chunks: list[str] = []
    current = ""

    for sent in sentences:
        if not sent:
            continue
        if len(current) + len(sent) > max_chars and current:
            chunks.append(current)
            current = sent
        else:
            current += sent

    if current:
        chunks.append(current)

    if not chunks:
        chunks = [text]

    return chunks


class VocuTTSProvider(TTSProvider):
    """通过 vocu.ai API 合成高质量语音。"""

    def __init__(self):
        settings = get_settings()
        self.api_key = settings.vocu_api_key
        self.base_url = settings.vocu_base_url.rstrip("/")
        self.voice_id = settings.vocu_voice_id
        self.speech_rate = settings.vocu_speech_rate
        self.preset = settings.vocu_preset
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                timeout=120.0,
            )
        return self._client

    async def _get_first_voice_id(self) -> str:
        """如果未配置 voice_id，自动获取第一个可用的声音。"""
        client = await self._get_client()
        resp = await client.get("/api/voice?showMarket=true")
        resp.raise_for_status()
        data = resp.json()
        voices = data.get("data", data) if isinstance(data, dict) else data
        if isinstance(voices, list) and voices:
            voice_id = voices[0].get("idForGenerate") or voices[0].get("id", "")
            logger.info("[vocu] 自动选择声音: %s (%s)", voices[0].get("name", "unknown"), voice_id)
            return voice_id
        raise RuntimeError("vocu.ai 账户中没有可用的声音角色，请先在 vocu.ai 创建或添加声音")

    async def synthesize(
        self, text: str, output_path: str, voice: str = ""
    ) -> AudioArtifact:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        voice_id = voice or self.voice_id
        if not voice_id:
            voice_id = await self._get_first_voice_id()
            self.voice_id = voice_id

        chunks = _split_text(text)
        if len(chunks) == 1:
            duration = await self._synthesize_single(chunks[0], voice_id, output_path)
            return AudioArtifact(slide_number=0, file_path=output_path, duration_sec=duration)

        tmp_files: list[str] = []
        total_duration = 0.0

        for i, chunk in enumerate(chunks):
            tmp_path = str(Path(output_path).parent / f"_tmp_{i:02d}.mp3")
            dur = await self._synthesize_single(chunk, voice_id, tmp_path)
            tmp_files.append(tmp_path)
            total_duration += dur

        self._concat_audio(tmp_files, output_path)

        for f in tmp_files:
            try:
                Path(f).unlink()
            except Exception:
                pass

        logger.info("[vocu] 合并 %d 段音频: %s (%.1fs)", len(chunks), output_path, total_duration)
        return AudioArtifact(slide_number=0, file_path=output_path, duration_sec=total_duration)

    async def _synthesize_single(self, text: str, voice_id: str, output_path: str) -> float:
        """合成单段音频，返回时长。"""
        client = await self._get_client()
        payload = {
            "voiceId": voice_id,
            "text": text,
            "preset": self.preset,
            "language": "zh",
            "speechRate": self.speech_rate,
            "break_clone": True,
            "stream": False,
            "srt": False,
        }

        logger.info("[vocu] 合成语音 (%s, rate=%.1f, %d字): %s...",
                     self.preset, self.speech_rate, len(text), text[:30])

        for attempt in range(3):
            try:
                resp = await client.post("/api/tts/simple-generate", json=payload)
                if resp.status_code == 403:
                    raise RuntimeError("vocu.ai 积分不足，无法合成语音")
                if resp.status_code == 429 or resp.status_code >= 500:
                    resp.raise_for_status()
                resp.raise_for_status()
                break
            except (
                httpx.ReadTimeout,
                httpx.RemoteProtocolError,
                httpx.ConnectError,
                httpx.HTTPStatusError,
            ) as e:
                if (
                    isinstance(e, httpx.HTTPStatusError)
                    and e.response.status_code not in {429}
                    and e.response.status_code < 500
                ):
                    raise
                logger.warning("[vocu] 请求失败 (attempt %d): %s", attempt + 1, e)
                if attempt == 2:
                    raise
                await asyncio.sleep(3 * (attempt + 1))

        result = resp.json()
        audio_url = result.get("data", {}).get("audio", "")
        if not audio_url:
            raise RuntimeError(f"vocu.ai 未返回音频 URL: {result}")

        await self._download_audio(client, audio_url, output_path)

        duration = self._get_audio_duration(output_path)
        logger.info("[vocu] 音频已保存: %s (%.1fs)", output_path, duration)
        return duration

    @staticmethod
    async def _download_audio(client: httpx.AsyncClient, audio_url: str, output_path: str):
        """Download generated audio with retries and atomic file replacement."""
        path = Path(output_path)
        tmp_path = path.with_suffix(path.suffix + ".part")

        for attempt in range(DOWNLOAD_RETRIES):
            try:
                if tmp_path.exists():
                    tmp_path.unlink()

                async with client.stream("GET", audio_url) as resp:
                    resp.raise_for_status()
                    expected = resp.headers.get("content-length")
                    bytes_written = 0
                    with tmp_path.open("wb") as f:
                        async for chunk in resp.aiter_bytes():
                            if chunk:
                                f.write(chunk)
                                bytes_written += len(chunk)

                if expected and bytes_written != int(expected):
                    raise RuntimeError(
                        f"vocu.ai 音频下载不完整: received={bytes_written}, expected={expected}"
                    )

                tmp_path.replace(path)
                return
            except (httpx.ReadTimeout, httpx.RemoteProtocolError, httpx.ConnectError, RuntimeError) as e:
                logger.warning("[vocu] 音频下载失败 (attempt %d): %s", attempt + 1, e)
                if attempt == DOWNLOAD_RETRIES - 1:
                    raise
                await asyncio.sleep(3 * (attempt + 1))

    @staticmethod
    def _get_audio_duration(file_path: str) -> float:
        """读取音频文件的实际时长。"""
        try:
            import subprocess
            result = subprocess.run(
                ["ffprobe", "-v", "quiet", "-show_entries",
                 "format=duration", "-of", "csv=p=0", file_path],
                capture_output=True, text=True, timeout=10,
            )
            if result.returncode == 0 and result.stdout.strip():
                return float(result.stdout.strip())
        except Exception:
            pass
        return max(3.0, 0.15 * Path(file_path).stat().st_size / 1000)

    @staticmethod
    def _concat_audio(input_files: list[str], output_path: str):
        """用 ffmpeg 拼接多个音频文件。"""
        import subprocess, tempfile
        list_file = tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False)
        for f in input_files:
            list_file.write(f"file '{Path(f).resolve()}'\n")
        list_file.close()
        try:
            subprocess.run(
                ["ffmpeg", "-y", "-f", "concat", "-safe", "0",
                 "-i", list_file.name, "-c", "copy", output_path],
                capture_output=True, text=True, timeout=30,
            )
        finally:
            Path(list_file.name).unlink(missing_ok=True)

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
