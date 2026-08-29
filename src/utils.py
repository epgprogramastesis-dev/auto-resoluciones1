from __future__ import annotations

import os
import re
import subprocess
import sys
from datetime import date, datetime, time
from pathlib import Path
from typing import Any


INVALID_FILENAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def as_text(value: Any) -> str:
    """Convierte valores de Excel a texto predecible para las plantillas."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y %H:%M") if value.time() != time() else value.strftime("%d/%m/%Y")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def safe_filename(value: Any, fallback: str = "expediente") -> str:
    cleaned = INVALID_FILENAME.sub("_", as_text(value)).strip(" .")
    return cleaned or fallback


def open_folder(path: str | Path) -> None:
    path = str(Path(path).resolve())
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])
