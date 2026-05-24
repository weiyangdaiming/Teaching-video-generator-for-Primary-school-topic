"""渲染器测试。"""

import pytest
import tempfile
from pathlib import Path

from app.models.schemas import SlideDeck, SlideSpec, SlideType
from app.renderers.pptx_renderer import render_pptx
from app.renderers.frame_renderer import render_frame, render_all_frames


def test_render_pptx(sample_deck):
    """测试 PPTX 文件生成。"""
    with tempfile.TemporaryDirectory() as tmp:
        output = str(Path(tmp) / "test.pptx")
        result = render_pptx(sample_deck, output)
        assert Path(result).exists()
        assert Path(result).stat().st_size > 0


def test_render_single_frame():
    """测试单页 PNG 渲染。"""
    spec = SlideSpec(
        slide_number=1,
        slide_type=SlideType.COVER,
        title="测试封面",
        body_bullets=["要点1", "要点2"],
        narration_text="测试讲解",
    )
    with tempfile.TemporaryDirectory() as tmp:
        output = str(Path(tmp) / "slide_01.png")
        result = render_frame(spec, output, 1280, 720)
        assert Path(result).exists()
        # 验证图片尺寸
        from PIL import Image
        img = Image.open(result)
        assert img.size == (1280, 720)


def test_render_all_frames(sample_deck):
    """测试全部帧渲染。"""
    with tempfile.TemporaryDirectory() as tmp:
        paths = render_all_frames(sample_deck, tmp, 1280, 720)
        assert len(paths) == len(sample_deck.slides)
        for p in paths:
            assert Path(p).exists()


def test_pptx_has_correct_slide_count(sample_deck):
    """验证 PPTX 幻灯片数量。"""
    with tempfile.TemporaryDirectory() as tmp:
        output = str(Path(tmp) / "test.pptx")
        render_pptx(sample_deck, output)
        from pptx import Presentation
        prs = Presentation(output)
        assert len(prs.slides) == len(sample_deck.slides)

