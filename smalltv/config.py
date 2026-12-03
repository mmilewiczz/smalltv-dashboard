# -*- coding: utf-8 -*-
"""Ustawienia aplikacji: domyślne wartości, odczyt i zapis do config.json."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Optional

from .core import log
from .paths import config_path
from .screens import ALERT_DEFAULTS, SCREEN_CLASSES

GENERAL_DEFAULTS = {
    "device_host": "",          # IP ekranu (puste = znajdź automatycznie)
    "rotate_seconds": 15,       # ile sekund każdy ekran jest wyświetlany
    "theme": "auto",            # motyw albumu na SmallTV ("auto" = 4 dla Pro, 3 dla Ultra)
    "auto_discover": True,      # szukaj ekranu w sieci, gdy nie odpowiada
    "image_prefix": "/image//",
    "paused": False,
    "order": [cls.KEY for cls in SCREEN_CLASSES],
    "enabled": {cls.KEY: cls.DEFAULT_ENABLED for cls in SCREEN_CLASSES},
    "first_run_done": False,
    "language": "auto",         # auto | pl | en | zh
    "ui_theme": "system",       # system | light | dark (okno ustawień)
}

# domyślne newsy zależnie od języka przy pierwszym uruchomieniu
DEFAULT_FEEDS = {
    "pl": ["Polsat News | https://www.polsatnews.pl/rss/wszystkie.xml"],
    "en": ["BBC News | https://feeds.bbci.co.uk/news/rss.xml"],
    "zh": ["BBC 中文 | https://feeds.bbci.co.uk/zhongwen/simp/rss.xml"],
}


def first_run_defaults(lang: str) -> dict:
    cfg = defaults()
    cfg["news"]["feeds"] = list(DEFAULT_FEEDS.get(lang, DEFAULT_FEEDS["en"]))
    return cfg


def defaults() -> dict:
    cfg = copy.deepcopy(GENERAL_DEFAULTS)
    for cls in SCREEN_CLASSES:
        cfg[cls.KEY] = copy.deepcopy(cls.DEFAULTS)
    cfg["alerts"] = copy.deepcopy(ALERT_DEFAULTS)
    return cfg


def merge(base: dict, user: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (user or {}).items():
        if k.startswith("_"):
            continue
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = v
    # śmieciowe klucze z dawnych wersji (np. „order” w powiadomieniach)
    if isinstance(out.get("alerts"), dict):
        out["alerts"].pop("order", None)
    # nowe ekrany dodane w aktualizacji trafiają na koniec kolejności
    known = [cls.KEY for cls in SCREEN_CLASSES]
    order = [k for k in out.get("order", []) if k in known]
    out["order"] = order + [k for k in known if k not in order]
    return out


def load(path: Optional[Path] = None) -> dict:
    path = path or config_path()
    if path.is_file():
        try:
            with open(path, "r", encoding="utf-8") as f:
                user = json.load(f)
            if isinstance(user, dict) and "language" not in user:
                user["language"] = "pl"  # ustawienia z wersji 1.0 (była tylko po polsku) - zostaje polski
            if isinstance(user, dict) and "weather" not in user and (user.get("air") or {}).get("city"):
                user["weather"] = {"city": user["air"]["city"]}  # pogoda dla miasta wpisanego przy powietrzu
            return merge(defaults(), user)
        except (OSError, ValueError) as e:
            log.error("Nie mogę odczytać %s (%s) - używam domyślnych ustawień", path, e)
            try:
                path.replace(path.with_suffix(".json.bad"))
            except OSError:
                pass
    return defaults()


def save(cfg: dict, path: Optional[Path] = None):
    path = path or config_path()
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def exists(path: Optional[Path] = None) -> bool:
    return (path or config_path()).is_file()
