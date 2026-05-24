"""LaTeX 编译服务 — 编译 Beamer .tex 为 PDF，并转换 PDF 页面为 PNG 帧。"""

import logging
import subprocess
import shutil
from pathlib import Path

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_LOG_ERROR_PATTERNS = [
    "LaTeX Error:",
    "! Emergency stop",
    "Package graphics Error:",
    "xdvipdfmx:fatal",
    "not found on input",
    "Unable to load picture",
    "Division by 0",
]


def _count_frames(tex_path: Path) -> int:
    text = tex_path.read_text(encoding="utf-8", errors="ignore")
    return text.count("\\begin{frame}")


def _get_pdf_page_count(pdf_path: Path) -> int:
    try:
        import fitz
        doc = fitz.open(str(pdf_path))
        count = len(doc)
        doc.close()
        return count
    except Exception:
        return 0


def _scan_log_errors(log_path: Path) -> list[str]:
    if not log_path.exists():
        return []
    log_text = log_path.read_text(encoding="utf-8", errors="ignore")
    errors: list[str] = []
    for line in log_text.splitlines():
        for pat in _LOG_ERROR_PATTERNS:
            if pat in line:
                errors.append(line.strip())
                break
    return errors


def compile_latex(tex_path: str, output_dir: str, max_retries: int = 2) -> str:
    settings = get_settings()
    compiler = settings.resolve_latex_compiler()

    if not shutil.which(compiler):
        raise RuntimeError(
            f"未找到 LaTeX 编译器 '{compiler}'。请安装 TeX Live 或 MacTeX。\n"
            "macOS: brew install --cask mactex\n"
            "Ubuntu: sudo apt install texlive-xetex texlive-lang-chinese\n"
        )

    tex = Path(tex_path)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    expected_frames = _count_frames(tex)
    logger.info("LaTeX 源文件包含 %d 个 frame 环境", expected_frames)

    last_error = ""
    for attempt in range(max_retries + 1):
        cmd = [
            compiler,
            "-interaction=nonstopmode",
            "-file-line-error",
            "-output-directory", str(out),
            str(tex.resolve()),
        ]
        logger.info("编译 LaTeX (attempt %d): %s", attempt + 1, " ".join(cmd[:4]))

        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=120,
        )

        pdf_path = out / tex.with_suffix(".pdf").name
        if pdf_path.exists():
            log_path = out / tex.with_suffix(".log").name
            error_lines = _scan_log_errors(log_path)

            page_count = _get_pdf_page_count(pdf_path)
            logger.info("编译产出 PDF: %d 页（期望 %d 页）", page_count, expected_frames)

            if page_count == 0:
                logger.warning("PDF 为空（0 页），编译可能被致命错误中断")
                error_lines.insert(0, f"PDF 为空（0 页），期望 {expected_frames} 页")

            if error_lines:
                logger.warning("编译日志中发现错误: %s", "; ".join(error_lines[:5]))
                if attempt < max_retries:
                    logger.info("尝试重新编译 (attempt %d)", attempt + 2)
                    continue
                logger.warning("仍有错误但已达最大重试次数，返回当前 PDF")

            logger.info("PDF 已生成: %s (%d 页)", pdf_path, page_count)
            return str(pdf_path)

        last_error = result.stderr[-1000:] if result.stderr else result.stdout[-1000:]
        logger.warning("编译失败 (attempt %d): %s", attempt + 1, last_error[-300:])

    raise RuntimeError(f"LaTeX 编译失败（重试 {max_retries} 次后）:\n{last_error[-500:]}")


def pdf_to_frames(
    pdf_path: str,
    output_dir: str,
    width: int = 1280,
    height: int = 720,
    dpi: int = 150,
) -> list[str]:
    try:
        import fitz
    except ImportError:
        raise ImportError("请安装 pymupdf: pip install pymupdf")

    pdf = Path(pdf_path)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(str(pdf))
    if len(doc) == 0:
        doc.close()
        raise RuntimeError(
            f"PDF 文件 {pdf_path} 包含 0 页，无法生成帧。"
            "这通常是因为 LaTeX 编译出错（如引用了不存在的图片文件）。"
        )

    paths: list[str] = []

    zoom = dpi / 72
    matrix = fitz.Matrix(zoom, zoom)

    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        pix = page.get_pixmap(matrix=matrix)

        frame_path = out / f"slide_{page_num + 1:02d}.png"
        pix.save(str(frame_path))
        paths.append(str(frame_path))
        logger.info("渲染帧 %d: %s", page_num + 1, frame_path)

    doc.close()
    logger.info("共渲染 %d 帧", len(paths))
    return paths
