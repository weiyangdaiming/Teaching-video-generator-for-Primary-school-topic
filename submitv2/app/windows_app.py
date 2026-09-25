"""Windows desktop launcher for the math video generator."""

from __future__ import annotations

import asyncio
import logging
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from app.core.config import PROJECT_ROOT, get_settings
from app.db.engine import init_db
from app.models.schemas import GenerationRequest
from app.services.pipeline import Pipeline

if "--smoke-test" in sys.argv:
    get_settings()
    sys.exit(0)


class QueueLogHandler(logging.Handler):
    """Send log records to the Tk event queue."""

    def __init__(self, events: queue.Queue[tuple[str, str]]):
        super().__init__()
        self.events = events

    def emit(self, record: logging.LogRecord) -> None:
        self.events.put(("log", self.format(record)))


def open_path(path: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(str(path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)


class MathVideoDesktop(tk.Tk):
    """Small desktop UI for running the generation pipeline."""

    def __init__(self) -> None:
        super().__init__()
        self.title("AI 数学教学视频生成器")
        self.geometry("880x640")
        self.minsize(760, 560)

        self.events: queue.Queue[tuple[str, str]] = queue.Queue()
        self.worker: threading.Thread | None = None
        self.current_output_dir = get_settings().output_path

        self.topic_var = tk.StringVar(value="时分秒")
        self.knowledge_var = tk.StringVar()
        self.slides_var = tk.IntVar(value=get_settings().default_ppt_pages)
        self.style_var = tk.StringVar(value="活泼、易懂、适合视频讲解")
        self.status_var = tk.StringVar(value="就绪")

        self._configure_logging()
        self._build_ui()
        self._init_database()
        self.after(100, self._drain_events)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _configure_logging(self) -> None:
        handler = QueueLogHandler(self.events)
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        root = logging.getLogger()
        root.setLevel(logging.INFO)
        root.addHandler(handler)

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=16)
        root.pack(fill=tk.BOTH, expand=True)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(7, weight=1)

        settings = get_settings()
        provider_text = f"LLM: {settings.llm_provider}    TTS: {settings.tts_provider}"

        ttk.Label(root, text="课题").grid(row=0, column=0, sticky=tk.W, pady=6)
        ttk.Entry(root, textvariable=self.topic_var).grid(row=0, column=1, sticky=tk.EW, pady=6)

        ttk.Label(root, text="知识点").grid(row=1, column=0, sticky=tk.W, pady=6)
        ttk.Entry(root, textvariable=self.knowledge_var).grid(row=1, column=1, sticky=tk.EW, pady=6)
        ttk.Label(root, text="可留空，多个知识点用逗号分隔").grid(row=1, column=2, sticky=tk.W, padx=8)

        ttk.Label(root, text="页数").grid(row=2, column=0, sticky=tk.W, pady=6)
        ttk.Spinbox(root, from_=6, to=20, textvariable=self.slides_var, width=8).grid(
            row=2, column=1, sticky=tk.W, pady=6
        )

        ttk.Label(root, text="风格").grid(row=3, column=0, sticky=tk.W, pady=6)
        ttk.Entry(root, textvariable=self.style_var).grid(row=3, column=1, sticky=tk.EW, pady=6)

        ttk.Label(root, text=provider_text).grid(row=4, column=1, sticky=tk.W, pady=6)
        ttk.Label(root, textvariable=self.status_var).grid(row=5, column=1, sticky=tk.W, pady=6)

        buttons = ttk.Frame(root)
        buttons.grid(row=6, column=1, sticky=tk.W, pady=10)
        self.generate_button = ttk.Button(buttons, text="生成教学视频", command=self._start_generation)
        self.generate_button.pack(side=tk.LEFT)
        ttk.Button(buttons, text="打开输出目录", command=self._open_output_dir).pack(side=tk.LEFT, padx=8)
        ttk.Button(buttons, text="打开配置文件", command=self._open_env_file).pack(side=tk.LEFT)

        self.log_text = tk.Text(root, height=18, wrap=tk.WORD)
        self.log_text.grid(row=7, column=0, columnspan=3, sticky=tk.NSEW, pady=(8, 0))
        scrollbar = ttk.Scrollbar(root, orient=tk.VERTICAL, command=self.log_text.yview)
        scrollbar.grid(row=7, column=3, sticky=tk.NS, pady=(8, 0))
        self.log_text.configure(yscrollcommand=scrollbar.set)

    def _init_database(self) -> None:
        try:
            init_db()
            logging.info("运行目录: %s", PROJECT_ROOT)
            logging.info("输出目录: %s", self.current_output_dir)
        except Exception as exc:
            messagebox.showerror("初始化失败", str(exc))
            logging.exception("初始化失败")

    def _start_generation(self) -> None:
        if self.worker and self.worker.is_alive():
            messagebox.showinfo("任务运行中", "请等待当前任务完成。")
            return

        topic = self.topic_var.get().strip()
        if not topic:
            messagebox.showwarning("缺少课题", "请输入课题名称。")
            return

        try:
            num_slides = int(self.slides_var.get())
            request = GenerationRequest(
                topic=topic,
                knowledge_points=self._parse_knowledge_points(),
                num_slides=num_slides,
                style=self.style_var.get().strip() or "活泼、易懂、适合视频讲解",
            )
        except Exception as exc:
            messagebox.showwarning("参数无效", str(exc))
            return

        self.generate_button.configure(state=tk.DISABLED)
        self.status_var.set("正在生成...")
        self._append_log("开始生成任务")

        self.worker = threading.Thread(target=self._run_pipeline, args=(request,), daemon=True)
        self.worker.start()

    def _parse_knowledge_points(self) -> list[str]:
        raw = self.knowledge_var.get().replace("，", ",")
        return [item.strip() for item in raw.split(",") if item.strip()]

    def _run_pipeline(self, request: GenerationRequest) -> None:
        try:
            pipeline = Pipeline()
            job_id = pipeline.create_job(request)
            logging.info("任务已创建: %s", job_id)
            manifest = asyncio.run(pipeline.run_job(job_id))
            self.events.put(("done", manifest.output_dir))
            if manifest.video_path:
                logging.info("视频已生成: %s", manifest.video_path)
        except Exception as exc:
            logging.exception("任务失败")
            self.events.put(("error", str(exc)))

    def _drain_events(self) -> None:
        while True:
            try:
                event, payload = self.events.get_nowait()
            except queue.Empty:
                break

            if event == "log":
                self._append_log(payload)
            elif event == "done":
                self.current_output_dir = Path(payload)
                self.status_var.set("生成完成")
                self.generate_button.configure(state=tk.NORMAL)
                messagebox.showinfo("完成", f"生成完成。\n输出目录：{payload}")
            elif event == "error":
                self.status_var.set("生成失败")
                self.generate_button.configure(state=tk.NORMAL)
                messagebox.showerror("生成失败", payload)

        self.after(100, self._drain_events)

    def _append_log(self, text: str) -> None:
        self.log_text.insert(tk.END, text + "\n")
        self.log_text.see(tk.END)

    def _open_output_dir(self) -> None:
        self.current_output_dir.mkdir(parents=True, exist_ok=True)
        open_path(self.current_output_dir)

    def _open_env_file(self) -> None:
        env_path = PROJECT_ROOT / ".env"
        if not env_path.exists():
            env_path.write_text("", encoding="utf-8")
        open_path(env_path)

    def _on_close(self) -> None:
        if self.worker and self.worker.is_alive():
            messagebox.showinfo("任务运行中", "当前任务仍在运行，请完成后再关闭。")
            return
        self.destroy()


def main() -> None:
    app = MathVideoDesktop()
    app.mainloop()


if __name__ == "__main__":
    main()
