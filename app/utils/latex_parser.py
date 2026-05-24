"""LaTeX Beamer 解析器 — 从 .tex 源码提取每页 frame 的结构化内容。"""

import re
import logging
from pathlib import Path

from app.models.schemas import SlideSpec, SlideType, SlideDeck

logger = logging.getLogger(__name__)


def _strip_latex_commands(text: str) -> str:
    """移除 LaTeX 命令，保留纯文本。"""
    text = re.sub(r'\\textbf\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\textit\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\underline\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\emph\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\alert\{([^}]*)\}', r'【\1】', text)
    text = re.sub(r'\\textcolor\{[^}]*\}\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\text\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\boxed\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\uline\{[^}]*\}', '', text)
    text = re.sub(r'\\centering', '', text)
    text = re.sub(r'\\vspace\{[^}]*\}', '', text)
    text = re.sub(r'\\vfill', '', text)
    text = re.sub(r'\\hfill', '', text)
    text = re.sub(r'\\qquad', '  ', text)
    text = re.sub(r'\\quad', ' ', text)
    text = re.sub(r'\\newline', ' ', text)
    text = re.sub(r'\\\\', ' ', text)
    text = re.sub(r'\\pause', '', text)
    text = re.sub(r'\\large', '', text)
    text = re.sub(r'\\Large', '', text)
    text = re.sub(r'\\Huge', '', text)
    text = re.sub(r'\\normalsize', '', text)
    text = re.sub(r'\\titlepage', '', text)
    text = re.sub(r'\\column\{[^}]*\}', '', text)
    text = re.sub(r'\\begin\{columns\}', '', text)
    text = re.sub(r'\\end\{columns\}', '', text)
    for sz in ['tiny', 'scriptsize', 'footnotesize', 'small', 'normalsize',
                'large', 'Large', 'LARGE', 'huge', 'Huge']:
        text = re.sub(r'\\' + sz + r'\b', '', text)
    text = text.replace('~', ' ')
    text = text.replace('\\%', '%')
    text = text.replace('\\$', '$')
    text = text.replace('\\&', '&')
    text = text.replace('\\#', '#')
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def _extract_itemize_items(body: str) -> list[str]:
    """提取 itemize/enumerate 中的列表项。"""
    items = []
    for m in re.finditer(r'\\item\s+(.*?)(?=\\item|\n\\end\{(?:itemize|enumerate)\}|\Z)', body, re.DOTALL):
        raw = m.group(1).strip()
        raw = re.sub(r'\s*\\qquad\s*', '  ', raw)
        raw = re.sub(r'\s*\\quad\s*', ' ', raw)
        raw = raw.replace('$', '')
        raw = re.sub(r'\\times', '×', raw)
        raw = re.sub(r'\\div', '÷', raw)
        raw = re.sub(r'\\le', '≤', raw)
        raw = re.sub(r'\\ge', '≥', raw)
        raw = re.sub(r'\\ne', '≠', raw)
        clean = _strip_latex_commands(raw)
        if clean:
            items.append(clean)
    return items


def _extract_block_contents(body: str) -> list[str]:
    """提取 block/exampleblock/alertblock 的标题和内容。"""
    results = []
    pattern = r'\\begin\{(block|exampleblock|alertblock)\}\{([^}]*)\}(.*?)\\end\{\1\}'
    for m in re.finditer(pattern, body, re.DOTALL):
        block_type = m.group(1)
        title = _strip_latex_commands(m.group(2))
        content = m.group(3)
        sub_items = _extract_itemize_items(content)
        if sub_items:
            for item in sub_items:
                results.append(f"{title}: {item}" if title else item)
        else:
            clean = _strip_latex_commands(content)
            if clean:
                results.append(f"{title}: {clean}" if title and title != clean else clean)
    return results


def _extract_math_formulas(body: str) -> list[str]:
    """提取数学公式。"""
    formulas = []
    for m in re.finditer(r'\\\[(.*?)\\\]', body, re.DOTALL):
        f = m.group(1).strip()
        f = re.sub(r'\\text\{([^}]*)\}', r'\1', f)
        f = re.sub(r'\\boxed\{([^}]*)\}', r'\1', f)
        f = re.sub(r'\\qquad', '  ', f)
        f = re.sub(r'\\quad', ' ', f)
        f = re.sub(r'\\(times|div)', lambda m: {'times': '×', 'div': '÷'}[m.group(1)], f)
        f = re.sub(r'\\left|\\right', '', f)
        f = re.sub(r'\\[a-zA-Z]+', '', f)
        f = re.sub(r'[{}]', '', f)
        f = f.strip()
        if f:
            formulas.append(f"公式: {f}")
    return formulas


def _classify_slide_type(title: str, frame_num: int, total: int, body: str) -> SlideType:
    """根据内容推断幻灯片类型。"""
    t = title.lower()
    if frame_num == 1 or 'titlepage' in body or '\\title' in body[:30]:
        return SlideType.COVER
    if any(k in t for k in ['总结', '收获', '回顾', '学到了']):
        return SlideType.SUMMARY
    if any(k in t for k in ['练习', '练一练', '做一做', '闯关', '抢答', '试一试']):
        return SlideType.EXERCISE
    if any(k in t for k in ['例题', '例', '题目', '大闯关']):
        return SlideType.EXAMPLE
    if any(k in t for k in ['导入', '引入', '猜', '谜', '引入']):
        return SlideType.INTRO
    if any(k in t for k in ['作业', '回家']):
        return SlideType.HOMEWORK
    return SlideType.KNOWLEDGE


def parse_latex_to_deck(tex_path: str, topic: str) -> SlideDeck:
    """解析 LaTeX Beamer 源码，提取每页 frame 的结构化内容。

    Args:
        tex_path: .tex 文件路径
        topic: 课题名称

    Returns:
        SlideDeck 包含每页 frame 的真实标题和内容
    """
    tex = Path(tex_path).read_text(encoding="utf-8")

    frame_pattern = r'\\begin\{frame\}(.*?)(?=\\begin\{frame\}|\\end\{document\})'
    raw_frames = re.findall(frame_pattern, tex, re.DOTALL)

    if not raw_frames:
        raw_frames = re.split(r'\\begin\{frame\}', tex)
        raw_frames = [f for f in raw_frames if '\\end{frame}' in f]

    slides: list[SlideSpec] = []

    for i, frame_body in enumerate(raw_frames, 1):
        frame_body = frame_body.strip()
        if not frame_body:
            continue

        end_idx = frame_body.find('\\end{frame}')
        if end_idx != -1:
            frame_body = frame_body[:end_idx]

        title = ""
        title_match = re.search(r'\\frametitle\{([^}]*)\}', frame_body)
        if title_match:
            title = _strip_latex_commands(title_match.group(1))
        elif '\\titlepage' in frame_body:
            title_match2 = re.search(r'\\title\{([^}]*)\}', tex)
            title = _strip_latex_commands(title_match2.group(1)) if title_match2 else topic

        bullets: list[str] = []
        seen_text: set[str] = set()

        def _add(text: str):
            clean = text.strip()
            if not clean or len(clean) <= 1:
                return
            core = re.sub(r'[\s【】\-+,.;:!?，。；：！？、（）()]+', '', clean)
            if core in seen_text:
                return
            seen_text.add(core)
            bullets.append(clean)

        block_items = _extract_block_contents(frame_body)
        for item in block_items:
            _add(item)

        list_items = _extract_itemize_items(frame_body)
        for item in list_items:
            parts = re.split(r'(?<=[。！？；\n])', item)
            added = False
            for part in parts:
                part = part.strip()
                if part:
                    core = re.sub(r'[\s【】\-+,.;:!?，。；：！？、（）()]+', '', part)
                    if core not in seen_text:
                        added = True
            if added:
                _add(item)

        for item in _extract_math_formulas(frame_body):
            _add(item)

        if not bullets:
            clean = _strip_latex_commands(frame_body)
            clean = re.sub(r'\\(frametitle|titlepage)[^\n]*', '', clean).strip()
            if clean:
                for line in clean.split('\n'):
                    _add(line.strip())

        slide_type = _classify_slide_type(title, i, len(raw_frames), frame_body)

        slides.append(SlideSpec(
            slide_number=i,
            slide_type=slide_type,
            title=title or f"第{i}页",
            body_bullets=bullets[:15],
            estimated_duration_sec=30,
        ))

    logger.info("解析 LaTeX: %d 个 frame, topic=%s", len(slides), topic)
    return SlideDeck(topic=topic, slides=slides)
