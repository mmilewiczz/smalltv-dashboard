# -*- coding: utf-8 -*-
"""Uruchamianie razem z Windows (wpis w HKCU\\...\\Run - bez uprawnień administratora)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE = "SmallTVDashboard"


def command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --background'
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    runner = pyw if pyw.is_file() else exe
    script = Path(__file__).resolve().parent.parent / "run.py"
    return f'"{runner}" "{script}" --background'


def supported() -> bool:
    return os.name == "nt"


def is_enabled() -> bool:
    if not supported():
        return False
    import winreg  # type: ignore
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, VALUE)
            return True
    except OSError:
        return False


def set_enabled(enable: bool) -> bool:
    if not supported():
        return False
    import winreg  # type: ignore
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enable:
            winreg.SetValueEx(k, VALUE, 0, winreg.REG_SZ, command())
        else:
            try:
                winreg.DeleteValue(k, VALUE)
            except FileNotFoundError:
                pass
    return True
