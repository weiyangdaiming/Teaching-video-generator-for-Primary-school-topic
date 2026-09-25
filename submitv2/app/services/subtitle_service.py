"""字幕生成服务 — 根据讲解词和音频时长生成 SRT 字幕文件。"""

import logging
from pathlib import Path
from app.models.schemas import NarrationScript, AudioArtifact

logger = logging.getLogger(__name__)


def _format_srt_time(seconds: float) -> str:
    """将秒数格式化为 SRT 时间码 HH:MM:SS,mmm。"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _split_sentences(text: str) -> list[str]:
    """将文本按标点拆分为句子。"""
    import re
    sentences = re.split(r'[。！？；\n]+', text)
    return [s.strip() for s in sentences if s.strip()]


def generate_srt(
    narration: NarrationScript,
    audio_artifacts: list[AudioArtifact],
    output_path: str,
) -> str:
    """生成 SRT 字幕文件。"""
    # 建立页码到实际音频时长的映射
    duration_map: dict[int, float] = {}
    for a in audio_artifacts:
        duration_map[a.slide_number] = a.duration_sec

    lines: list[str] = []
    idx = 1
    current_time = 0.0

    for page in narration.pages:
        page_duration = duration_map.get(
            page.slide_number, page.estimated_duration_sec
        )
        sentences = _split_sentences(page.narration_text)
        if not sentences:
            sentences = [page.narration_text]

        # 按句子数均分页面时长
        sent_duration = page_duration / len(sentences) if sentences else page_duration

        for sent in sentences:
            start = current_time
            end = current_time + sent_duration
            lines.append(str(idx))
            lines.append(f"{_format_srt_time(start)} --> {_format_srt_time(end)}")
            lines.append(sent)
            lines.append("")
            idx += 1
            current_time = end

        current_time += page.pause_after_sec

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    logger.info("字幕文件已生成: %s", output_path)
    return output_path
