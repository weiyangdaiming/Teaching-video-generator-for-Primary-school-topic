"""Runtime path helpers for source and frozen application modes."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path


def is_frozen() -> bool:
    """Return True when running from a PyInstaller bundle."""
    return bool(getattr(sys, "frozen", False))


def get_app_root() -> Path:
    """Directory used for writable runtime files."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_resource_root() -> Path:
    """Directory used for bundled read-only resources."""
    return Path(getattr(sys, "_MEIPASS", get_app_root())).resolve()


def ensure_runtime_layout() -> Path:
    """Create writable runtime directories and seed .env from .env.example."""
    app_root = get_app_root()
    app_root.mkdir(parents=True, exist_ok=True)

    for name in ("data", "outputs"):
        (app_root / name).mkdir(parents=True, exist_ok=True)

    env_path = app_root / ".env"
    if not env_path.exists():
        for candidate in (
            get_resource_root() / ".env.example",
            app_root / ".env.example",
        ):
            if candidate.exists():
                shutil.copyfile(candidate, env_path)
                break

    return app_root
