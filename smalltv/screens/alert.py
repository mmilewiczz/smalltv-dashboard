# -*- coding: utf-8 -*-
"""Plansza powiadomienia z Claude Code (hooki Stop / Notification) - przerywa rotację na chwilę."""
from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from .. import i18n
from ..i18n import _
from ..core import DIM, FG, OK, WARN, Canvas, draw_header, draw_status, ellipsize, log, utcnow, wrap

ACCENT = (217, 119, 87)
ALERT_DEFAULTS = {"enabled": True, "on_stop": True, "on_notification": True, "seconds": 45, "port": 47812,
                  "gif_stop": "", "gif_notification": "", "gif_max_kb": 300}
HOOK_MARK = "smalltv-dashboard"

# komunikaty Claude Code są po angielsku - tłumaczymy typowe frazy (tekst źródłowy angielski)
PHRASES = ["needs your permission to use", "needs your permission", "is waiting for your input",
           "waiting for your input", "needs your attention"]
PHRASES_PL = {"needs your permission to use": "potrzebuje zgody na użycie",
              "needs your permission": "potrzebuje Twojej zgody", "is waiting for your input": "czeka na Twoją odpowiedź",
              "waiting for your input": "czeka na Twoją odpowiedź", "needs your attention": "potrzebuje Twojej uwagi"}
PHRASES_ZH = {"needs your permission to use": "需要你批准使用", "needs your permission": "需要你的批准",
              "is waiting for your input": "正在等待你的回复", "waiting for your input": "正在等待你的回复",
              "needs your attention": "需要你的注意"}


def localize_message(msg: str) -> str:
    """Tłumaczy typowy komunikat Claude Code na bieżący język (angielski zostaje bez zmian)."""
    table = {"pl": PHRASES_PL, "zh": PHRASES_ZH}.get(i18n.get_language())
    if not table or not msg:
        return msg
    low = msg.lower()
    for en in PHRASES:
        if en in low:
            i = low.index(en)
            return msg[:i] + table[en] + msg[i + len(en):]
    return msg


@dataclass
class AlertEvent:
    kind: str                       # "stop" | "notification"
    project: str = ""
    message: str = ""
    at: datetime = field(default_factory=utcnow)


def event_from_hook(payload: dict) -> Optional[AlertEvent]:
    name = str(payload.get("hook_event_name") or "").lower()
    cwd = str(payload.get("cwd") or "")
    project = Path(cwd.replace("\\", "/")).name if cwd else ""
    if name in ("stop", "subagentstop"):
        return AlertEvent("stop", project, "")
    if name == "notification":
        return AlertEvent("notification", project, str(payload.get("message") or ""))
    return None


def _check(c: Canvas, cx, cy, r, col):
    c.arc(cx, cy, r, 7, 0, 360, col, round_caps=False)
    c.line(cx - r * 0.42, cy + r * 0.02, cx - r * 0.1, cy + r * 0.34, col, 7)
    c.line(cx - r * 0.1, cy + r * 0.34, cx + r * 0.45, cy - r * 0.3, col, 7)
    for x, y in ((cx - r * 0.42, cy + r * 0.02), (cx - r * 0.1, cy + r * 0.34), (cx + r * 0.45, cy - r * 0.3)):
        c.dot(x, y, 3.5, col)


def _bell(c: Canvas, cx, cy, r, col):
    c.arc(cx, cy, r, 7, 0, 360, col, round_caps=False)
    c.text(cx, cy + 15, "!", "bold", 44, col, anchor="ms")


def render_alert(ev: AlertEvent, now: Optional[datetime] = None):
    now = now or utcnow()
    c = Canvas()
    draw_header(c, "CLAUDE CODE", ACCENT, ellipsize(ev.project, "semibold", 9.5, 100) if ev.project else None)
    if ev.kind == "stop":
        _check(c, 120, 92, 34, OK)
        c.text(120, 160, _("Gotowe!"), "bold", 24, FG, anchor="ms")
        c.text(120, 184, _("Claude skończył zadanie"), "medium", 12, DIM, anchor="ms")
    else:
        _bell(c, 120, 92, 34, WARN)
        c.text(120, 160, _("Czeka na Ciebie"), "bold", 22, FG, anchor="ms")
        msg = localize_message(ev.message) or _("Claude potrzebuje Twojej uwagi")
        for i, ln in enumerate(wrap(msg, "medium", 11.5, 210)[:2]):
            c.text(120, 182 + i * 15, ln, "medium", 11.5, DIM, anchor="ms")
    draw_status(c, _("o {t}", t=f"{ev.at.astimezone():%H:%M}"), OK if ev.kind == "stop" else WARN)
    return c.finish()


# =============================================================================
#  Instalacja hooków w ~/.claude/settings.json
# =============================================================================
def claude_settings_path() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR") or str(Path.home() / ".claude")
    return Path(base) / "settings.json"


def hook_command(port: int) -> str:
    # curl jest wbudowany w Windows 10/11; "|| exit 0" - brak aplikacji nie ma przeszkadzać Claude Code
    return (f'curl -s -m 2 -X POST -H "Content-Type: application/json" --data-binary @- '
            f'http://127.0.0.1:{int(port)}/claude-hook?src={HOOK_MARK} || exit 0')


def _ours(h: dict) -> bool:
    return HOOK_MARK in str(h.get("command", "")) or HOOK_MARK in str(h.get("url", ""))


def hooks_installed(path: Optional[Path] = None) -> bool:
    path = path or claude_settings_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    for groups in (data.get("hooks") or {}).values():
        for g in groups or []:
            if any(_ours(h) for h in g.get("hooks") or []):
                return True
    return False


def install_hooks(port: int, on_stop: bool = True, on_notification: bool = True,
                  path: Optional[Path] = None) -> Path:
    """Dopisuje hooki do ustawień Claude Code, zachowując wszystko inne. Zwraca ścieżkę pliku."""
    path = path or claude_settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {}
    if path.is_file():
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw) if raw.strip() else {}
        backup = path.with_name("settings.json.bak-smalltv")
        if not backup.exists():
            shutil.copy2(path, backup)
    remove_hooks_from(data)
    hooks = data.setdefault("hooks", {})
    entry = {"type": "command", "command": hook_command(port), "timeout": 5}
    if on_stop:
        hooks.setdefault("Stop", []).append({"hooks": [dict(entry)]})
    if on_notification:
        hooks.setdefault("Notification", []).append({"matcher": "", "hooks": [dict(entry)]})
    tmp = path.with_name(path.name + ".tmp-smalltv")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    log.info("Zainstalowano powiadomienia w %s", path)
    return path


def remove_hooks_from(data: dict):
    hooks = data.get("hooks")
    if not isinstance(hooks, dict):
        return
    for ev in list(hooks):
        groups = []
        for g in hooks[ev] or []:
            hs = [h for h in g.get("hooks") or [] if not _ours(h)]
            if hs:
                g = dict(g)
                g["hooks"] = hs
                groups.append(g)
        if groups:
            hooks[ev] = groups
        else:
            del hooks[ev]
    if not hooks:
        del data["hooks"]


def uninstall_hooks(path: Optional[Path] = None) -> bool:
    path = path or claude_settings_path()
    if not path.is_file():
        return False
    data = json.loads(path.read_text(encoding="utf-8") or "{}")
    before = json.dumps(data, sort_keys=True)
    remove_hooks_from(data)
    if json.dumps(data, sort_keys=True) == before:
        return False
    tmp = path.with_name(path.name + ".tmp-smalltv")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return True


def demo_states(now: datetime) -> dict:
    return {"gotowe": render_alert(AlertEvent("stop", _("moj-projekt"), "", now), now),
            "zgoda": render_alert(event_from_hook({"hook_event_name": "Notification", "cwd": "C:\\Projekty\\gra",
                                                   "message": "Claude needs your permission to use Bash"}), now)}
