# -*- coding: utf-8 -*-
"""Ekran: odliczanie dni do ważnych dat (obrona, wyjazd, premiera gry...)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import List, Optional, Tuple

from ..core import (DIM, FG, Canvas, Field, Screen, ScreenError, draw_header, draw_message, draw_status, ellipsize,
                    plural_pl, utcnow, wrap)

ACCENT = (244, 114, 182)


@dataclass
class Target:
    name: str
    day: date


def parse_target(line: str) -> Optional[Target]:
    line = line.strip()
    if not line:
        return None
    name, _, rest = line.partition("|") if "|" in line else ("", "", line)
    text = rest if "|" in line else line
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", text) or None
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = re.search(r"(\d{1,2})[.\-/](\d{1,2})[.\-/](\d{4})", text)
        if not m:
            return None
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        day = date(y, mo, d)
    except ValueError:
        return None
    if not name:
        name = (text[:m.start()] + text[m.end():]).strip(" -–|:")
    return Target(name.strip() or "Wydarzenie", day)


def days_word(n: int) -> str:
    return "dzień" if n == 1 else "dni"


def render_countdown(targets: List[Target], today: date, now: Optional[datetime] = None):
    c = Canvas()
    future = sorted((t for t in targets if t.day >= today), key=lambda t: t.day)
    if not future:
        draw_header(c, "ODLICZANIE", ACCENT)
        draw_message(c, "Brak dat", "Dodaj daty w ustawieniach, np. Obrona | 2027-02-15", is_error=False)
        return c.finish()
    t = future[0]
    days = (t.day - today).days
    draw_header(c, "ODLICZANIE", ACCENT, f"{t.day.day}.{t.day.month:02d}.{t.day.year}")
    if days == 0:
        c.text(120, 118, "DZIŚ!", "bold", 52, ACCENT, anchor="ms")
    else:
        c.text(120, 122, str(days), "bold", 72 if days < 1000 else 56, FG, anchor="ms")
        c.text(120, 146, f"{days_word(days)} do", "semibold", 12, DIM, anchor="ms", tracking=1.2)
    lines = wrap(t.name, "bold", 16, 212)[:2]
    for i, ln in enumerate(lines):
        c.text(120, 172 + i * 20, ellipsize(ln, "bold", 16, 212), "bold", 16, FG, anchor="ms")
    if len(future) > 1:
        nx = future[1]
        d2 = (nx.day - today).days
        draw_status(c, ellipsize(f"potem: {nx.name} · za {d2} {days_word(d2)}", "medium", 10, 200), DIM)
    return c.finish()


class CountdownScreen(Screen):
    KEY = "countdown"
    NAME = "Odliczanie"
    DESCRIPTION = "Ile dni zostało do ważnych dla Ciebie dat."
    DEFAULT_ENABLED = False
    DEFAULTS = {"items": []}
    FIELDS = [Field("items", "Daty (jedna na linię: Nazwa | RRRR-MM-DD)", "lines",
                    help="Np.  Obrona inżynierki | 2027-02-15   albo   Wyjazd | 01.07.2027")]
    HELP = "Ekran pokazuje najbliższą datę, a w stopce następną. Minione daty są pomijane."

    @classmethod
    def missing(cls, cfg: dict) -> Optional[str]:
        return None if any(parse_target(x) for x in (cfg or {}).get("items", [])) else "Dodaj przynajmniej jedną datę"

    def targets(self) -> List[Target]:
        return [t for t in (parse_target(x) for x in self.cfg.get("items") or []) if t]

    def active(self) -> bool:
        today = datetime.now().date()
        return any(t.day >= today for t in self.targets())

    def render(self, now: datetime):
        return render_countdown(self.targets(), now.astimezone().date(), now)

    def summary(self) -> str:
        today = datetime.now().date()
        fut = sorted((t for t in self.targets() if t.day >= today), key=lambda t: t.day)
        return ", ".join(f"{t.name}: {(t.day - today).days} d" for t in fut[:3]) or "brak dat"

    def demo_states(self, now: datetime) -> dict:
        today = now.astimezone().date()
        from datetime import timedelta
        ts = [Target("Obrona pracy inżynierskiej", today + timedelta(days=74)),
              Target("Premiera dema gry", today + timedelta(days=120))]
        return {"dni": render_countdown(ts, today, now), "dziś": render_countdown([Target("Urodziny", today)], today)}
