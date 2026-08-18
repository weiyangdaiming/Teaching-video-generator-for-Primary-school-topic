# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
import sys

from PyInstaller.utils.hooks import collect_data_files


repo_root = Path(SPECPATH).parents[1]


def existing_data(src: Path, dest: str):
    if src.exists():
        return [(str(src), dest)]
    return []


datas = []
python_base = Path(sys.base_prefix)
stdlib_root = python_base / "Lib"
tcl_root = python_base / "tcl"
dll_root = python_base / "DLLs"

datas += existing_data(repo_root / ".env.example", ".")
datas += existing_data(repo_root / "README.md", ".")
datas += existing_data(repo_root / "examples", "examples")
datas += existing_data(repo_root / "templates", "templates")
datas += existing_data(stdlib_root / "tkinter", "py_stdlib/tkinter")
datas += existing_data(tcl_root / "tcl8.6", "_tcl_data")
datas += existing_data(tcl_root / "tk8.6", "_tk_data")
datas += collect_data_files("imageio_ffmpeg")

binaries = []
for dll_name in ("_tkinter.pyd", "tcl86t.dll", "tk86t.dll"):
    dll_path = dll_root / dll_name
    if dll_path.exists():
        binaries.append((str(dll_path), "."))

hiddenimports = [
    "app.providers.openai_provider",
    "app.providers.deepseek_provider",
    "app.providers.vocu_provider",
    "tkinter",
    "_tkinter",
    "PIL._tkinter_finder",
    "fitz",
]

a = Analysis(
    [str(repo_root / "app" / "windows_app.py")],
    pathex=[str(repo_root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(repo_root / "packaging" / "windows" / "pyi_tkinter_runtime.py")],
    excludes=["tests", "outputs", "data", "app.providers.mock_provider"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MathVideoGenerator",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="MathVideoGenerator",
)
