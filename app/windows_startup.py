from __future__ import annotations

import os
import sys
from contextlib import suppress
from pathlib import Path

from app.bootstrap import is_frozen

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "PhoneKey"


def _startup_command() -> str:
    if is_frozen():
        return f'"{Path(sys.executable).resolve()}" --minimized'

    pythonw = Path(sys.executable).with_name("pythonw.exe")
    launcher = Path(__file__).resolve().parents[1] / "server.py"
    executable = pythonw if pythonw.exists() else Path(sys.executable)
    return f'"{executable}" "{launcher}" --minimized'


def set_launch_at_login(enabled: bool) -> None:
    if os.name != "nt":
        return

    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        RUN_KEY,
        0,
        winreg.KEY_SET_VALUE,
    ) as key:
        if enabled:
            winreg.SetValueEx(
                key,
                VALUE_NAME,
                0,
                winreg.REG_SZ,
                _startup_command(),
            )
        else:
            with suppress(FileNotFoundError):
                winreg.DeleteValue(key, VALUE_NAME)


def is_launch_at_login_enabled() -> bool:
    if os.name != "nt":
        return False

    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY,
            0,
            winreg.KEY_QUERY_VALUE,
        ) as key:
            winreg.QueryValueEx(key, VALUE_NAME)
            return True
    except FileNotFoundError:
        return False
