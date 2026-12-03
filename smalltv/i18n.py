# -*- coding: utf-8 -*-
"""Tłumaczenia i formaty zależne od języka (polski, angielski, chiński uproszczony).

Teksty w kodzie są po polsku i przechodzą przez _("…"); słownik tłumaczeń jest w i18n_data.py.
"""
from __future__ import annotations

import locale
import os
from datetime import datetime, timezone
from typing import Optional

from .i18n_data import TR

LANGUAGES = {"pl": "Polski", "en": "English", "zh": "简体中文"}
_lang = "pl"


def detect_system_language() -> str:
    code = ""
    if os.name == "nt":
        try:
            import ctypes
            lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()  # type: ignore[attr-defined]
            primary = lid & 0x3FF
            return {0x15: "pl", 0x04: "zh"}.get(primary, "en")
        except Exception:  # noqa: BLE001
            pass
    try:
        code = (locale.getlocale()[0] or os.environ.get("LANG", "")).lower()
    except (ValueError, TypeError):
        code = os.environ.get("LANG", "").lower()
    if code.startswith(("pl", "polish")):
        return "pl"
    if code.startswith(("zh", "chinese")):
        return "zh"
    return "en"


def resolve(code: Optional[str]) -> str:
    return code if code in LANGUAGES else detect_system_language()


def set_language(code: Optional[str]) -> str:
    global _lang
    _lang = resolve(code)
    return _lang


def get_language() -> str:
    return _lang


def _(text: str, /, **kw) -> str:  # "/" - parametr {text} w tłumaczeniu nie koliduje
    """Tłumaczy tekst (polski jest źródłem) i wstawia parametry {nazwa}."""
    if _lang != "pl":
        entry = TR.get(text)
        if entry:
            text = entry.get(_lang) or text
    if kw:
        try:
            return text.format(**kw)
        except (KeyError, IndexError, ValueError):
            return text
    return text


# ----------------------------------------------------------------- daty i liczby
_DAYS = {
    "pl": ["pn", "wt", "śr", "cz", "pt", "sb", "nd"],
    "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    "zh": ["周一", "周二", "周三", "周四", "周五", "周六", "周日"],
}
_MONTHS = {
    "pl": ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}


def day_short(weekday: int) -> str:
    return _DAYS[_lang][weekday]


def month_short(month: int) -> str:
    if _lang == "zh":
        return f"{month}月"
    return _MONTHS[_lang][month - 1]


_MONTHS_FULL = {
    "pl": ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień", "wrzesień",
           "październik", "listopad", "grudzień"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
    "zh": ["一月", "二月", "三月", "四月", "五月", "六月", "七月", "八月", "九月", "十月", "十一月", "十二月"],
}
_DAYS_FULL = {
    "pl": ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "zh": ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"],
}


def month_full(month: int) -> str:
    return _MONTHS_FULL[_lang][month - 1]


def day_full(weekday: int) -> str:
    return _DAYS_FULL[_lang][weekday]


def date_short(d) -> str:
    """'12 lis' / '12 Nov' / '11月12日'."""
    if _lang == "zh":
        return f"{d.month}月{d.day}日"
    return f"{d.day} {month_short(d.month)}"


def day_month(d) -> str:
    """Krótka data do etykiet: '30.11' / '30/11' / '11/30'."""
    if _lang == "zh":
        return f"{d.month}/{d.day}"
    if _lang == "en":
        return f"{d.day}/{d.month}"
    return f"{d.day}.{d.month:02d}"


def full_date(d) -> str:
    if _lang == "zh":
        return f"{d.year}年{d.month}月{d.day}日"
    if _lang == "en":
        return f"{d.day} {month_short(d.month)} {d.year}"
    return f"{d.day}.{d.month:02d}.{d.year}"


def weekday_date(d) -> str:
    """Odznaka z datą: 'wt 2 gru' / 'Tue 2 Dec' / '周二 12月2日'."""
    if _lang == "zh":
        return f"{day_short(d.weekday())} {d.month}月{d.day}日"
    return f"{day_short(d.weekday())} {d.day} {month_short(d.month)}"


def fmt_num(v: float, decimals: int = 1) -> str:
    """Liczba w lokalnym formacie; zbędne ',0' / '.0' jest obcinane."""
    s = f"{v:,.{decimals}f}"
    if decimals and s.endswith("." + "0" * decimals):
        s = s[: -(decimals + 1)]
    if _lang == "pl":
        s = s.replace(",", " ").replace(".", ",")
    return s


_PLURALS = {
    "games": {"pl": ("gra", "gry", "gier"), "en": ("game", "games"), "zh": "款游戏"},
    "events": {"pl": ("wydarzenie", "wydarzenia", "wydarzeń"), "en": ("event", "events"), "zh": "个日程"},
    "days": {"pl": ("dzień", "dni", "dni"), "en": ("day", "days"), "zh": "天"},
}


def plural(n: int, key: str, with_number: bool = True) -> str:
    forms = _PLURALS[key][_lang]
    if _lang == "zh":
        word = forms
    elif _lang == "en":
        word = forms[0] if n == 1 else forms[1]
    else:
        if n == 1:
            word = forms[0]
        elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
            word = forms[1]
        else:
            word = forms[2]
    if not with_number:
        return word
    return f"{n}{word}" if _lang == "zh" else f"{n} {word}"


def ago(t: Optional[datetime], now: Optional[datetime] = None) -> str:
    """'przed chwilą' / '5 min temu' / '3 godz. temu' / 'wczoraj' / '3 dni temu' / '12 lis'."""
    if not t:
        return ""
    now = now or datetime.now(timezone.utc)
    sec = (now - t).total_seconds()
    if sec < 90:
        return _("przed chwilą")
    if sec < 3600:
        return _("{n} min temu", n=int(sec // 60))
    if sec < 6 * 3600 or t.astimezone().date() == now.astimezone().date():
        return _("{n} godz. temu", n=int(sec // 3600))
    d = (now.astimezone().date() - t.astimezone().date()).days
    if d == 1:
        return _("wczoraj")
    if d < 7:
        return _("{n} dni temu", n=d)
    return date_short(t.astimezone())


def days_ago(d: int, t) -> str:
    """Dni od daty: 'dziś', 'wczoraj', '3 dni temu', '12 lis'."""
    if d <= 0:
        return _("dziś")
    if d == 1:
        return _("wczoraj")
    if d < 7:
        return _("{n} dni temu", n=d)
    return date_short(t)


def is_cjk(s: str) -> bool:
    return any("⺀" <= ch <= "鿿" or "　" <= ch <= "〿" or "＀" <= ch <= "￯"
               or "가" <= ch <= "힯" or "぀" <= ch <= "ヿ" for ch in s)

