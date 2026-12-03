# -*- coding: utf-8 -*-
"""Ekran: BIG DATE - dzień miesiąca na dużych „klapkach” jak w zegarze HTC Sense, pod spodem miesiąc i rok."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from .. import i18n
from ..core import DIM, FG, S, Canvas, Field, Screen
from ..i18n import _

CARD_TOP = (46, 47, 51)
CARD_BOTTOM = (34, 35, 38)
CARD_EDGE = (62, 63, 68)
SPLIT = (8, 8, 9)
ACCENT = (217, 119, 87)


def _gradient_card(c: Canvas, x0: float, y0: float, x1: float, y1: float, r: float):
    """Karta z delikatnym połyskiem: górna połowa jaśniejsza, dolna ciemniejsza (jak klapka)."""
    mid = (y0 + y1) / 2
    c.rrect(x0 + 1.5, y0 + 3, x1 + 1.5, y1 + 3, r, fill=(0, 0, 0))            # cień
    c.rrect(x0, y0, x1, y1, r, fill=CARD_BOTTOM)
    c.rrect(x0, y0, x1, mid + r, r, fill=CARD_TOP)
    c.d.rectangle((x0 * S, (mid - 0.5) * S, x1 * S, (mid + r) * S), fill=CARD_BOTTOM)
    c.d.rectangle((x0 * S, (mid - 0.5) * S, x1 * S, (mid + 0.5) * S), fill=CARD_TOP)
    # połysk na samej górze
    c.d.rounded_rectangle((x0 * S, y0 * S, x1 * S, (y0 + 2) * S), radius=int(r * S), fill=CARD_EDGE)


def render_bigdate(now: datetime, show_weekday: bool = True, accent_sunday: bool = True):
    local = now.astimezone()
    c = Canvas()
    if show_weekday:
        wd = i18n.day_full(local.weekday())
        col = ACCENT if (accent_sunday and local.weekday() == 6) else DIM
        c.text(120, 26, wd.upper(), "semibold", 12, col, anchor="ms", tracking=2)
    top, bottom = 38, 156
    mid = (top + bottom) / 2
    day = f"{local.day:02d}"
    for i, ch in enumerate(day):
        x0 = 14 + i * 110
        x1 = x0 + 102
        _gradient_card(c, x0, top, x1, bottom, 9)
        c.text((x0 + x1) / 2, mid + 2, ch, "bold", 112, FG, anchor="mm")
        # szczelina „klapki” przez środek i zawiasy po bokach
        c.d.rectangle((x0 * S, (mid - 1) * S, x1 * S, (mid + 1) * S), fill=SPLIT)
        for hx in (x0 - 2, x1 - 3):
            c.rrect(hx, mid - 7, hx + 5, mid + 7, 1.5, fill=(18, 18, 20))
    month = i18n.month_full(local.month)
    c.text(120, 192, month.upper() if not i18n.is_cjk(month) else month, "bold", 24, FG, anchor="ms",
           tracking=1 if not i18n.is_cjk(month) else 0)
    c.text(120, 222, str(local.year), "medium", 18, DIM, anchor="ms", tracking=3)
    return c.finish()


class BigDateScreen(Screen):
    KEY = "bigdate"
    NAME = "BIG DATE"
    DESCRIPTION = "Duży dzień miesiąca na klapkach jak w zegarze HTC, pod spodem miesiąc i rok."
    DEFAULTS = {"weekday": True, "sunday_accent": True}
    FIELDS = [
        Field("weekday", "Pokazuj dzień tygodnia nad datą", "bool"),
        Field("sunday_accent", "Niedziela w kolorze", "bool"),
    ]
    HELP = ""

    def render(self, now: datetime):
        return render_bigdate(now, bool(self.cfg.get("weekday", True)), bool(self.cfg.get("sunday_accent", True)))

    def summary(self) -> str:
        return i18n.full_date(datetime.now().date())

    def demo_states(self, now: datetime) -> dict:
        return {"dziś": render_bigdate(now),
                "niedziela": render_bigdate(datetime(2026, 12, 27, 12).astimezone()),
                "bez-dnia": render_bigdate(datetime(2027, 2, 15, 12).astimezone(), show_weekday=False)}
