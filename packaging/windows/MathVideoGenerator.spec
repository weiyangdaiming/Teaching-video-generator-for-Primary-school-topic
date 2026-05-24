# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files


repo_root = Path(SPECPATH).parents[1]


def existing_data(src: Path, dest: str):
    if src.exists():
        return [(str(src), dest)]
    return []


datas = []
datas += existing_data(repo_root / ".env.example", ".")
datas += existing_data(repo_root / "README.md", ".")
datas += existing_data(repo_root / "examples", "examples")
datas += existing_data(repo_root / "templates", "templates")
datas += collect_data_files("imageio_ffmpeg")

hiddenimports = [
    "app.providers.mock_provider",
    "app.providers.openai_provider",
    "app.providers.deepseek_provider",
    "app.providers.vocu_provider",
    "PIL._tkinter_finder",
    "fitz",
]

a = Analysis(
    [str(repo_root / "app" / "windows_app.py")],
    pathex=[str(repo_root)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tests", "outputs", "data"],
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
