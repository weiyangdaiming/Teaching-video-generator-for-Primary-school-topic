"""视频合成服务 — 将 PNG 帧 + 音频拼接为 MP4。"""

import logging
import subprocess
import shutil
from pathlib import Path

from app.core.config import get_settings
from app.models.schemas import AudioArtifact

logger = logging.getLogger(__name__)

PAGE_GAP_SEC = 0.5


def compose_video(
    frame_paths: list[str],
    audio_artifacts: list[AudioArtifact],
    subtitle_path: str,
    output_path: str,
    width: int = 0,
    height: int = 0,
) -> str:
    """将帧和音频合成为最终 MP4 视频。"""
    settings = get_settings()
    ffmpeg = settings.resolve_ffmpeg()
    if not (shutil.which(ffmpeg) or Path(ffmpeg).is_file()):
        raise RuntimeError(
            f"未找到 ffmpeg（路径: {ffmpeg}）。请安装 ffmpeg 或设置 FFMPEG_BINARY 环境变量。\n"
            "macOS: brew install ffmpeg\n"
            "Ubuntu: sudo apt install ffmpeg\n"
            "Windows: https://ffmpeg.org/download.html"
        )

    w = width or settings.video_width
    h = height or settings.video_height

    if not frame_paths:
        raise RuntimeError(
            "没有可用的 PPT 帧（frame_paths 为空）。"
            "这通常是因为 LaTeX 编译失败导致 PDF 为空页。"
            "请检查 .tex 源码是否有编译错误（如引用了不存在的图片）。"
        )

    output_dir = Path(output_path).parent
    output_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = output_dir / "_tmp_segments"
    tmp_dir.mkdir(exist_ok=True)

    audio_map: dict[int, AudioArtifact] = {}
    for a in audio_artifacts:
        audio_map[a.slide_number] = a

    segment_files: list[str] = []

    for i, frame_path in enumerate(frame_paths):
        slide_num = i + 1
        segment_path = str(tmp_dir / f"seg_{slide_num:02d}.mp4")
        art = audio_map.get(slide_num)

        if art and Path(art.file_path).exists():
            audio_path = art.file_path
            pause_after = art.pause_after_sec
            cmd = [
                ffmpeg, "-y",
                "-loop", "1", "-i", frame_path,
                "-i", audio_path,
                "-c:v", "libx264", "-tune", "stillimage",
                "-c:a", "aac", "-b:a", "128k",
                "-af", f"apad=pad_dur={pause_after}",
                "-vf", f"scale={w}:{h}",
                "-pix_fmt", "yuv420p",
                "-shortest",
                "-t", str(art.duration_sec + pause_after),
                segment_path,
            ]
        else:
            duration = 3.0 + PAGE_GAP_SEC
            cmd = [
                ffmpeg, "-y",
                "-loop", "1", "-i", frame_path,
                "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                "-c:v", "libx264", "-tune", "stillimage",
                "-c:a", "aac",
                "-vf", f"scale={w}:{h}",
                "-pix_fmt", "yuv420p",
                "-t", str(duration),
                segment_path,
            ]

        logger.info("生成片段 %d: %s", slide_num, " ".join(cmd[:6]))
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            logger.error("ffmpeg 片段生成失败: %s", result.stderr[-500:])
            raise RuntimeError(f"ffmpeg 错误 (片段 {slide_num}): {result.stderr[-300:]}")
        segment_files.append(segment_path)

    concat_list = tmp_dir / "concat.txt"
    with open(concat_list, "w", encoding="utf-8") as f:
        for seg in segment_files:
            f.write(f"file '{Path(seg).resolve().as_posix()}'\n")

    concat_cmd = [
        ffmpeg, "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_list),
        "-c", "copy",
        output_path,
    ]
    logger.info("拼接视频: %s", output_path)
    result = subprocess.run(concat_cmd, capture_output=True, text=True)
    if result.returncode != 0:
        logger.error("ffmpeg 拼接失败: %s", result.stderr[-500:])
        raise RuntimeError(f"ffmpeg 拼接错误: {result.stderr[-300:]}")

    try:
        shutil.rmtree(tmp_dir)
    except Exception:
        pass

    logger.info("最终视频已生成: %s", output_path)
    return output_path
