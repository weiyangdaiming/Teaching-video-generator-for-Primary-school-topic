"""PPTX renderer based on structured slide data.

The renderer intentionally avoids Office automation and LaTeX so it is stable
inside a frozen Windows executable.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Inches, Pt

from app.models.schemas import SlideDeck, SlideSpec, SlideType

logger = logging.getLogger(__name__)

SLIDE_WIDTH = Inches(13.333)
SLIDE_HEIGHT = Inches(7.5)
FONT_FACE = "Microsoft YaHei"

INK = RGBColor(0x24, 0x2A, 0x31)
MUTED = RGBColor(0x5F, 0x6B, 0x78)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
PAPER = RGBColor(0xFA, 0xF7, 0xEF)
PANEL = RGBColor(0xFF, 0xFF, 0xFF)

THEME: dict[SlideType, dict[str, RGBColor]] = {
    SlideType.COVER: {"accent": RGBColor(0x1F, 0x6F, 0x8B), "bg": RGBColor(0xE8, 0xF4, 0xF6)},
    SlideType.INTRO: {"accent": RGBColor(0x2E, 0x8B, 0x57), "bg": RGBColor(0xF0, 0xF7, 0xEF)},
    SlideType.KNOWLEDGE: {"accent": RGBColor(0x3A, 0x6E, 0xB5), "bg": RGBColor(0xF4, 0xF7, 0xFB)},
    SlideType.EXAMPLE: {"accent": RGBColor(0xC0, 0x6B, 0x2C), "bg": RGBColor(0xFB, 0xF2, 0xE8)},
    SlideType.EXERCISE: {"accent": RGBColor(0x7B, 0x61, 0xA8), "bg": RGBColor(0xF4, 0xEF, 0xF8)},
    SlideType.SUMMARY: {"accent": RGBColor(0x0F, 0x7C, 0x7D), "bg": RGBColor(0xEC, 0xF7, 0xF7)},
    SlideType.HOMEWORK: {"accent": RGBColor(0x6E, 0x7F, 0x2A), "bg": RGBColor(0xF4, 0xF6, 0xEA)},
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


def _theme(spec: SlideSpec) -> dict[str, RGBColor]:
    return THEME.get(spec.slide_type, THEME[SlideType.KNOWLEDGE])


def _text_len(text: str) -> int:
    return sum(2 if ord(ch) > 127 else 1 for ch in text)


def _font_size(text: str, base: int, minimum: int, capacity: int) -> int:
    excess = max(0, _text_len(text) - capacity)
    return max(minimum, base - excess // 8)


def _clean(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text


def _prepare_bullets(spec: SlideSpec) -> list[str]:
    bullets = [_clean(item) for item in spec.body_bullets if _clean(item)]
    if spec.learning_goal:
        bullets.insert(0, f"学习目标: {_clean(spec.learning_goal)}")
    return bullets[:6]


def _set_font(paragraph, size: int, color: RGBColor, bold: bool = False) -> None:
    paragraph.font.name = FONT_FACE
    paragraph.font.size = Pt(size)
    paragraph.font.color.rgb = color
    paragraph.font.bold = bold


def _add_textbox(
    slide,
    left,
    top,
    width,
    height,
    text: str,
    *,
    size: int,
    color: RGBColor = INK,
    bold: bool = False,
    align=PP_ALIGN.LEFT,
):
    box = slide.shapes.add_textbox(left, top, width, height)
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
    frame.margin_left = Inches(0.08)
    frame.margin_right = Inches(0.08)
    frame.margin_top = Inches(0.04)
    frame.margin_bottom = Inches(0.04)

    paragraph = frame.paragraphs[0]
    paragraph.text = _clean(text)
    paragraph.alignment = align
    _set_font(paragraph, size, color, bold)
    return box


def _add_shape(slide, shape_type, left, top, width, height, fill: RGBColor, line=None):
    shape = slide.shapes.add_shape(shape_type, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
    return shape


def _set_slide_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_header(slide, spec: SlideSpec, total: int) -> None:
    colors = _theme(spec)
    accent = colors["accent"]
    _add_shape(slide, MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_WIDTH, Inches(0.56), accent)
    _add_textbox(
        slide,
        Inches(0.55),
        Inches(0.12),
        Inches(3.0),
        Inches(0.25),
        TYPE_LABELS.get(spec.slide_type, "课程内容"),
        size=12,
        color=WHITE,
        bold=True,
    )
    _add_textbox(
        slide,
        Inches(11.25),
        Inches(0.12),
        Inches(1.45),
        Inches(0.25),
        f"{spec.slide_number}/{total}",
        size=12,
        color=WHITE,
        align=PP_ALIGN.RIGHT,
    )


def _render_cover(slide, deck: SlideDeck, spec: SlideSpec, total: int) -> None:
    colors = _theme(spec)
    accent = colors["accent"]
    _set_slide_bg(slide, accent)

    _add_shape(slide, MSO_SHAPE.RECTANGLE, Inches(0.0), Inches(5.9), SLIDE_WIDTH, Inches(1.6), PAPER)
    _add_shape(slide, MSO_SHAPE.OVAL, Inches(10.65), Inches(0.7), Inches(1.3), Inches(1.3), RGBColor(0xF4, 0xC5, 0x42))
    _add_shape(slide, MSO_SHAPE.OVAL, Inches(11.55), Inches(1.35), Inches(0.62), Inches(0.62), RGBColor(0xE7, 0x8A, 0x4A))
    _add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(0.75), Inches(2.2), Inches(0.42), PAPER)
    _add_textbox(
        slide,
        Inches(0.95),
        Inches(0.83),
        Inches(1.9),
        Inches(0.20),
        TYPE_LABELS[SlideType.COVER],
        size=12,
        color=accent,
        bold=True,
        align=PP_ALIGN.CENTER,
    )

    title = spec.title or deck.topic
    _add_textbox(
        slide,
        Inches(0.85),
        Inches(1.75),
        Inches(9.7),
        Inches(1.35),
        title,
        size=_font_size(title, 44, 30, 28),
        color=WHITE,
        bold=True,
    )

    subtitle = " · ".join(_prepare_bullets(spec)[:2]) or "小学数学教学视频"
    _add_textbox(
        slide,
        Inches(0.9),
        Inches(3.28),
        Inches(7.6),
        Inches(0.65),
        subtitle,
        size=21,
        color=WHITE,
    )

    _add_textbox(
        slide,
        Inches(9.25),
        Inches(6.4),
        Inches(3.2),
        Inches(0.36),
        f"共 {total} 页",
        size=14,
        color=INK,
        bold=True,
        align=PP_ALIGN.RIGHT,
    )


def _add_bullet_panel(slide, bullets: list[str], top) -> None:
    _add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), top, Inches(11.7), Inches(4.25), PANEL)
    y = top + Inches(0.32)
    for index, bullet in enumerate(bullets, 1):
        marker = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(1.12), y + Inches(0.06), Inches(0.28), Inches(0.28))
        marker.fill.solid()
        marker.fill.fore_color.rgb = RGBColor(0xF2, 0xC1, 0x4B)
        marker.line.fill.background()
        _add_textbox(
            slide,
            Inches(1.18),
            y + Inches(0.065),
            Inches(0.17),
            Inches(0.16),
            str(index),
            size=8,
            color=INK,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _add_textbox(
            slide,
            Inches(1.58),
            y,
            Inches(10.25),
            Inches(0.46),
            bullet,
            size=_font_size(bullet, 21, 16, 54),
            color=INK,
            bold=index == 1,
        )
        y += Inches(0.57)


def _add_example_box(slide, spec: SlideSpec, accent: RGBColor) -> None:
    if not spec.example:
        return
    _add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(6.05), Inches(11.7), Inches(0.62), RGBColor(0xFE, 0xF3, 0xD6), accent)
    _add_textbox(
        slide,
        Inches(1.05),
        Inches(6.18),
        Inches(11.1),
        Inches(0.28),
        f"例: {_clean(spec.example)}",
        size=_font_size(spec.example, 16, 12, 80),
        color=INK,
        bold=True,
    )


def _render_content(slide, deck: SlideDeck, spec: SlideSpec, total: int) -> None:
    colors = _theme(spec)
    accent = colors["accent"]
    _set_slide_bg(slide, colors["bg"])
    _add_header(slide, spec, total)

    title = spec.title or deck.topic
    _add_textbox(
        slide,
        Inches(0.75),
        Inches(0.92),
        Inches(9.8),
        Inches(0.72),
        title,
        size=_font_size(title, 31, 23, 34),
        color=INK,
        bold=True,
    )
    _add_shape(slide, MSO_SHAPE.RECTANGLE, Inches(0.84), Inches(1.72), Inches(1.25), Inches(0.08), accent)

    bullets = _prepare_bullets(spec)
    if not bullets:
        bullets = ["观察题目中的信息", "说一说你的发现", "尝试用今天的方法解决"]
    _add_bullet_panel(slide, bullets, Inches(2.0))
    _add_example_box(slide, spec, accent)

    footer = deck.topic or "数学课堂"
    _add_textbox(
        slide,
        Inches(0.78),
        Inches(6.92),
        Inches(4.8),
        Inches(0.22),
        footer,
        size=10,
        color=MUTED,
    )


def render_pptx(deck: SlideDeck, output_path: str) -> str:
    """Generate a PPTX file and return its path."""
    prs = Presentation()
    prs.slide_width = SLIDE_WIDTH
    prs.slide_height = SLIDE_HEIGHT
    blank_layout = prs.slide_layouts[6]

    total = len(deck.slides)
    for spec in deck.slides:
        slide = prs.slides.add_slide(blank_layout)
        if spec.slide_type == SlideType.COVER or spec.slide_number == 1:
            _render_cover(slide, deck, spec, total)
        else:
            _render_content(slide, deck, spec, total)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    prs.save(output_path)
    logger.info("PPTX generated: %s", output_path)
    return output_path
