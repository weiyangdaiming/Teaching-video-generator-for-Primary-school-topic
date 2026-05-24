"""PNG 帧渲染器 — 用 Pillow 根据 SlideSpec 生成视频帧图片。"""

import logging
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from app.core.config import get_settings
from app.models.schemas import SlideDeck, SlideSpec, SlideType

logger = logging.getLogger(__name__)

# 配色方案（与 PPTX 一致）
BG_COLORS = {
    SlideType.COVER: (66, 165, 245),
    SlideType.INTRO: (102, 187, 106),
    SlideType.KNOWLEDGE: (255, 249, 196),
    SlideType.EXAMPLE: (255, 204, 128),
    SlideType.EXERCISE: (206, 147, 216),
    SlideType.SUMMARY: (128, 222, 234),
    SlideType.HOMEWORK: (165, 214, 167),
}

TEXT_COLORS = {
    SlideType.COVER: (255, 255, 255),
    SlideType.INTRO: (255, 255, 255),
}
DEFAULT_TEXT_COLOR = (33, 33, 33)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """加载中文字体。"""
    try:
        font_path = get_settings().resolve_font_path()
        return ImageFont.truetype(font_path, size)
    except (FileNotFoundError, OSError) as e:
        logger.warning("字体加载失败，使用默认字体: %s", e)
        return ImageFont.load_default()


def render_frame(spec: SlideSpec, output_path: str, width: int = 1280, height: int = 720) -> str:
    """渲染单页 PNG 帧。"""
    bg_color = BG_COLORS.get(spec.slide_type, (255, 249, 196))
    text_color = TEXT_COLORS.get(spec.slide_type, DEFAULT_TEXT_COLOR)

    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    font_title = _load_font(42 if spec.slide_type == SlideType.COVER else 36)
    font_body = _load_font(24)
    font_small = _load_font(18)

    # 标题
    title_y = 40 if spec.slide_type == SlideType.COVER else 30
    _draw_centered_text(draw, spec.title, width, title_y, font_title, text_color)

    # 正文要点
    y = 140
    for bullet in spec.body_bullets:
        text = f"• {bullet}"
        draw.text((100, y), text, fill=text_color, font=font_body)
        y += 50

    # 示例
    if spec.example:
        y += 10
        draw.text((100, y), f"📝 {spec.example}", fill=text_color, font=font_body)
        y += 50

    # 页码
    page_text = f"{spec.slide_number}"
    draw.text((width - 80, height - 40), page_text, fill=text_color, font=font_small)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, "PNG")
    return output_path


def _draw_centered_text(draw: ImageDraw.ImageDraw, text: str,
                        canvas_width: int, y: int,
                        font: ImageFont.FreeTypeFont, color: tuple):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    x = (canvas_width - tw) // 2
    draw.text((x, y), text, fill=color, font=font)


def render_all_frames(deck: SlideDeck, output_dir: str,
                      width: int = 1280, height: int = 720) -> list[str]:
    """渲染所有页面的 PNG 帧。"""
    paths = []
    for spec in deck.slides:
        filename = f"slide_{spec.slide_number:02d}.png"
        path = str(Path(output_dir) / filename)
        render_frame(spec, path, width, height)
        paths.append(path)
    logger.info("已渲染 %d 个帧到 %s", len(paths), output_dir)
    return paths

