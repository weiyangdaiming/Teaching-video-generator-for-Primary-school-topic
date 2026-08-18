"""Runtime hook for bundled Tk/Tcl on Windows."""

from __future__ import annotations

import os
import sys
from pathlib import Path

root = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
py_stdlib = root / "py_stdlib"
tcl_data = root / "_tcl_data"
tk_data = root / "_tk_data"

if py_stdlib.exists():
    sys.path.insert(0, str(py_stdlib))
if tcl_data.exists():
    os.environ.setdefault("TCL_LIBRARY", str(tcl_data))
if tk_data.exists():
    os.environ.setdefault("TK_LIBRARY", str(tk_data))
