"""PNG frame renderer used by the Windows-friendly PPT pipeline."""

from __future__ import annotations

import logging
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.core.config import get_settings
from app.models.schemas import SlideDeck, SlideSpec, SlideType

logger = logging.getLogger(__name__)

INK = (36, 42, 49)
MUTED = (95, 107, 120)
WHITE = (255, 255, 255)
PAPER = (250, 247, 239)
PANEL = (255, 255, 255)
GOLD = (242, 193, 75)

THEME: dict[SlideType, dict[str, tuple[int, int, int]]] = {
    SlideType.COVER: {"accent": (31, 111, 139), "bg": (232, 244, 246)},
    SlideType.INTRO: {"accent": (46, 139, 87), "bg": (240, 247, 239)},
    SlideType.KNOWLEDGE: {"accent": (58, 110, 181), "bg": (244, 247, 251)},
    SlideType.EXAMPLE: {"accent": (192, 107, 44), "bg": (251, 242, 232)},
    SlideType.EXERCISE: {"accent": (123, 97, 168), "bg": (244, 239, 248)},
    SlideType.SUMMARY: {"accent": (15, 124, 125), "bg": (236, 247, 247)},
    SlideType.HOMEWORK: {"accent": (110, 127, 42), "bg": (244, 246, 234)},
}

TYPE_LABELS = {
    SlideType.COVER: "课程导入",
    SlideType.INTRO: "情境导入",
    SlideType.KNOWLEDGE: "知识讲解",
    SlideType.EXAMPLE: "例题讲解",
    SlideType.EXERCISE: "课堂练习",
    SlideType.SUMMARY: "课堂总结",
    SlideType.HOMEWORK: "课后任务",
}


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _theme(spec: SlideSpec) -> dict[str, tuple[int, int, int]]:
    return THEME.get(spec.slide_type, THEME[SlideType.KNOWLEDGE])


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.truetype(get_settings().resolve_font_path(), size)
    except (FileNotFoundError, OSError) as exc:
        logger.warning("字体加载失败，使用默认字体: %s", exc)
        return ImageFont.load_default()


def _text_width(draw: ImageDraw.ImageDraw, text: str, font) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0]


def _fit_font(draw: ImageDraw.ImageDraw, text: str, start: int, minimum: int, max_width: int):
    size = start
    font = _load_font(size)
    while size > minimum and _text_width(draw, text, font) > max_width:
        size -= 2
        font = _load_font(size)
    return font


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int, max_lines: int) -> list[str]:
    words = list(_clean(text))
    lines: list[str] = []
    current = ""
    for ch in words:
        candidate = current + ch
        if current and _text_width(draw, candidate, font) > max_width:
            lines.append(current)
            current = ch
            if len(lines) >= max_lines:
                break
        else:
            current = candidate
    if current and len(lines) < max_lines:
        lines.append(current)
    if len(lines) == max_lines and _text_width(draw, lines[-1], font) > max_width:
        while lines[-1] and _text_width(draw, lines[-1] + "...", font) > max_width:
            lines[-1] = lines[-1][:-1]
        lines[-1] += "..."
    return lines


def _draw_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    font,
    fill: tuple[int, int, int],
    *,
    max_width: int | None = None,
    max_lines: int = 1,
    line_gap: int = 8,
) -> int:
    x, y = xy
    if max_width is None:
        draw.text((x, y), _clean(text), fill=fill, font=font)
        return y + getattr(font, "size", 12)
    lines = _wrap_text(draw, text, font, max_width, max_lines)
    for line in lines:
        draw.text((x, y), line, fill=fill, font=font)
        y += getattr(font, "size", 12) + line_gap
    return y


def _draw_centered(
    draw: ImageDraw.ImageDraw,
    text: str,
    canvas_width: int,
    y: int,
    font,
    fill: tuple[int, int, int],
) -> None:
    text = _clean(text)
    draw.text(((canvas_width - _text_width(draw, text, font)) // 2, y), text, fill=fill, font=font)


def _prepare_bullets(spec: SlideSpec) -> list[str]:
    bullets = [_clean(item) for item in spec.body_bullets if _clean(item)]
    if spec.learning_goal:
        bullets.insert(0, f"学习目标: {_clean(spec.learning_goal)}")
    return bullets[:6]


def _rounded(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def _render_cover(draw: ImageDraw.ImageDraw, img: Image.Image, spec: SlideSpec, total: int) -> None:
    width, height = img.size
    accent = _theme(spec)["accent"]
    draw.rectangle((0, 0, width, height), fill=accent)
    draw.rectangle((0, int(height * 0.79), width, height), fill=PAPER)
    draw.ellipse((int(width * 0.80), 70, int(width * 0.90), 170), fill=(244, 197, 66))
    draw.ellipse((int(width * 0.875), 142, int(width * 0.925), 192), fill=(231, 138, 74))

    title = spec.title
    title_font = _fit_font(draw, title, 54, 34, int(width * 0.74))
    _draw_text(
        draw,
        (82, 170),
        title,
        title_font,
        WHITE,
        max_width=int(width * 0.74),
        max_lines=2,
        line_gap=10,
    )

    bullets = _prepare_bullets(spec)
    subtitle = " · ".join(bullets[:2]) or "小学数学教学视频"
    subtitle_font = _load_font(28)
    _draw_text(draw, (86, 330), subtitle, subtitle_font, WHITE, max_width=int(width * 0.62), max_lines=2)

    label_font = _load_font(17)
    _rounded(draw, (82, 72, 288, 116), 18, PAPER)
    _draw_centered(draw, TYPE_LABELS[SlideType.COVER], 370, 82, label_font, accent)

    page_font = _load_font(20)
    page = f"共 {total} 页"
    draw.text((width - _text_width(draw, page, page_font) - 90, height - 84), page, fill=INK, font=page_font)


def _render_content(
    draw: ImageDraw.ImageDraw,
    img: Image.Image,
    deck: SlideDeck,
    spec: SlideSpec,
    total: int,
) -> None:
    width, height = img.size
    colors = _theme(spec)
    accent = colors["accent"]
    draw.rectangle((0, 0, width, height), fill=colors["bg"])
    draw.rectangle((0, 0, width, 54), fill=accent)

    small = _load_font(17)
    draw.text((54, 17), TYPE_LABELS.get(spec.slide_type, "课程内容"), fill=WHITE, font=small)
    page = f"{spec.slide_number}/{total}"
    draw.text((width - _text_width(draw, page, small) - 54, 17), page, fill=WHITE, font=small)

    title_font = _fit_font(draw, spec.title, 38, 27, int(width * 0.78))
    _draw_text(
        draw,
        (72, 88),
        spec.title,
        title_font,
        INK,
        max_width=int(width * 0.78),
        max_lines=2,
        line_gap=6,
    )
    draw.rounded_rectangle((80, 165, 205, 174), radius=4, fill=accent)

    panel = (76, 198, width - 76, height - 118)
    _rounded(draw, panel, 18, PANEL)

    bullets = _prepare_bullets(spec)
    if not bullets:
        bullets = ["观察题目中的信息", "说一说你的发现", "尝试用今天的方法解决"]

    bullet_font = _load_font(27)
    y = 230
    for idx, bullet in enumerate(bullets, 1):
        draw.ellipse((112, y + 6, 140, y + 34), fill=GOLD)
        number_font = _load_font(13)
        num = str(idx)
        draw.text((126 - _text_width(draw, num, number_font) // 2, y + 10), num, fill=INK, font=number_font)
        y = _draw_text(
            draw,
            (158, y),
            bullet,
            bullet_font,
            INK,
            max_width=width - 250,
            max_lines=2,
            line_gap=4,
        )
        y += 11
        if y > height - 175:
            break

    if spec.example:
        box = (76, height - 104, width - 76, height - 50)
        _rounded(draw, box, 14, (254, 243, 214), outline=accent, width=2)
        example_font = _load_font(20)
        _draw_text(
            draw,
            (104, height - 91),
            f"例: {spec.example}",
            example_font,
            INK,
            max_width=width - 210,
            max_lines=1,
        )

    footer_font = _load_font(14)
    draw.text((78, height - 28), deck.topic or "数学课堂", fill=MUTED, font=footer_font)


def render_frame(spec: SlideSpec, output_path: str, width: int = 1280, height: int = 720) -> str:
    """Render one slide to a PNG frame."""
    deck = SlideDeck(topic=spec.title, slides=[spec])
    img = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(img)
    if spec.slide_type == SlideType.COVER or spec.slide_number == 1:
        _render_cover(draw, img, spec, 1)
    else:
        _render_content(draw, img, deck, spec, 1)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, "PNG")
    return output_path


def render_all_frames(
    deck: SlideDeck,
    output_dir: str,
    width: int = 1280,
    height: int = 720,
) -> list[str]:
    """Render every slide in a deck to PNG frames."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    paths: list[str] = []
    total = len(deck.slides)
    for spec in deck.slides:
        filename = f"slide_{spec.slide_number:02d}.png"
        path = out / filename
        img = Image.new("RGB", (width, height), PAPER)
        draw = ImageDraw.Draw(img)
        if spec.slide_type == SlideType.COVER or spec.slide_number == 1:
            _render_cover(draw, img, spec, total)
        else:
            _render_content(draw, img, deck, spec, total)
        img.save(path, "PNG")
        paths.append(str(path))

    logger.info("Rendered %d frames to %s", len(paths), output_dir)
    return paths
