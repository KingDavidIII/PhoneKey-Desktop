from __future__ import annotations

import os
import sys
from pathlib import Path


APP_NAME = "PhoneKey"
APP_PUBLISHER = "King David Labs"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def application_root() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def app_data_dir() -> Path:
    base = os.getenv("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    path = root / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def resource_path(relative: str | Path) -> Path:
    """Resolve source and PyInstaller-bundled resources consistently."""

    relative_path = Path(relative)
    bundle_root = Path(getattr(sys, "_MEIPASS", application_root()))
    return bundle_root / relative_path
