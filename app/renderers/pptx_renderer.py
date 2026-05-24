"""PPTX 渲染器 — 根据 SlideDeck 生成真实 .pptx 文件。"""

import logging
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

from app.models.schemas import SlideDeck, SlideSpec, SlideType

logger = logging.getLogger(__name__)

# 配色方案（适合儿童）
COLORS = {
    "bg_cover": RGBColor(0x42, 0xA5, 0xF5),       # 蓝色
    "bg_intro": RGBColor(0x66, 0xBB, 0x6A),        # 绿色
    "bg_knowledge": RGBColor(0xFF, 0xF9, 0xC4),    # 浅黄色
    "bg_example": RGBColor(0xFF, 0xCC, 0x80),       # 橙色
    "bg_exercise": RGBColor(0xCE, 0x93, 0xD8),      # 紫色
    "bg_summary": RGBColor(0x80, 0xDE, 0xEA),       # 青色
    "bg_homework": RGBColor(0xA5, 0xD6, 0xA7),      # 浅绿色
    "text_dark": RGBColor(0x21, 0x21, 0x21),
    "text_white": RGBColor(0xFF, 0xFF, 0xFF),
}

SLIDE_WIDTH = Inches(13.33)
SLIDE_HEIGHT = Inches(7.5)


def _get_bg_color(slide_type: SlideType) -> RGBColor:
    return COLORS.get(f"bg_{slide_type.value}", COLORS["bg_knowledge"])


def _get_text_color(slide_type: SlideType) -> RGBColor:
    if slide_type in (SlideType.COVER, SlideType.INTRO):
        return COLORS["text_white"]
    return COLORS["text_dark"]


def _set_slide_bg(slide, color: RGBColor):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_textbox(slide, left, top, width, height, text, font_size=18,
                 bold=False, color=None, alignment=PP_ALIGN.LEFT):
    txBox = slide.shapes.add_textbox(left, top, width, height)
    tf = txBox.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(font_size)
    p.font.bold = bold
    if color:
        p.font.color.rgb = color
    p.alignment = alignment
    return txBox


def render_pptx(deck: SlideDeck, output_path: str) -> str:
    """生成 PPTX 文件，返回文件路径。"""
    prs = Presentation()
    prs.slide_width = SLIDE_WIDTH
    prs.slide_height = SLIDE_HEIGHT

    blank_layout = prs.slide_layouts[6]  # 空白布局

    for spec in deck.slides:
        slide = prs.slides.add_slide(blank_layout)
        bg_color = _get_bg_color(spec.slide_type)
        txt_color = _get_text_color(spec.slide_type)
        _set_slide_bg(slide, bg_color)

        # 标题
        title_size = 36 if spec.slide_type == SlideType.COVER else 28
        _add_textbox(slide, Inches(0.8), Inches(0.5), Inches(11), Inches(1.2),
                     spec.title, font_size=title_size, bold=True,
                     color=txt_color, alignment=PP_ALIGN.CENTER)

        # 正文要点
        y = Inches(2.0)
        for bullet in spec.body_bullets:
            _add_textbox(slide, Inches(1.2), y, Inches(10), Inches(0.6),
                         f"• {bullet}", font_size=20, color=txt_color)
            y += Inches(0.6)

        # 示例
        if spec.example:
            _add_textbox(slide, Inches(1.2), y, Inches(10), Inches(0.8),
                         f"📝 {spec.example}", font_size=22, bold=True,
                         color=txt_color)
            y += Inches(0.8)

        # 页码
        _add_textbox(slide, Inches(11.5), Inches(6.8), Inches(1.5), Inches(0.4),
                     f"{spec.slide_number}/{len(deck.slides)}", font_size=12,
                     color=txt_color, alignment=PP_ALIGN.RIGHT)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    prs.save(output_path)
    logger.info("PPTX 已生成: %s", output_path)
    return output_path

