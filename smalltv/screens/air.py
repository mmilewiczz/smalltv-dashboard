# -*- coding: utf-8 -*-
"""Ekran: jakość powietrza (Europejski Indeks Jakości Powietrza, PM2.5, PM10) z Open-Meteo - bez klucza."""
from __future__ import annotations

import os
import socket
import time
import urllib.error
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from .. import i18n
from ..i18n import _
from ..core import (DIM, FAINT, FG, Canvas, Field, Screen, ScreenError, draw_bar_row, draw_gauge, draw_header,
                    draw_message, draw_status, footer_for, http_json, log, utcnow)

ACCENT = (56, 189, 248)
GEO = os.environ.get("SMALLTV_GEOCODE_API", "https://geocoding-api.open-meteo.com/v1/search")
AIR = os.environ.get("SMALLTV_AIR_API", "https://air-quality-api.open-meteo.com/v1/air-quality")

# progi Europejskiego Indeksu Jakości Powietrza
BANDS: List[Tuple[float, str, tuple]] = [
    (20, "bardzo dobra", (80, 200, 160)),
    (40, "dobra", (88, 196, 145)),
    (60, "umiarkowana", (243, 205, 66)),
    (80, "zła", (243, 150, 66)),
    (100, "bardzo zła", (240, 92, 78)),
    (1e9, "skrajnie zła", (170, 60, 140)),
]
NORM_PM25, NORM_PM10 = 25.0, 50.0  # dobowe poziomy odniesienia (µg/m³)


def band(aqi: Optional[float]):
    if aqi is None:
        return _("brak danych"), DIM
    for limit, label, col in BANDS:
        if aqi < limit:
            return _(label), col
    return _(BANDS[-1][1]), BANDS[-1][2]


def pm_color(pct: Optional[float]):
    """Kolor paska PM względem normy dobowej: do 50% zielony, do 100% żółty, do 150% pomarańczowy."""
    if pct is None:
        return DIM
    for limit, col in ((50, BANDS[1][2]), (100, BANDS[2][2]), (150, BANDS[3][2])):
        if pct < limit:
            return col
    return BANDS[4][2]


@dataclass
class AirData:
    place: str
    aqi: Optional[float]
    pm25: Optional[float]
    pm10: Optional[float]
    forecast: List[Tuple[datetime, Optional[float]]] = field(default_factory=list)
    fetched_at: datetime = field(default_factory=utcnow)


def geocode(city: str) -> Tuple[float, float, str]:
    q = urllib.parse.urlencode({"name": city, "count": 1, "language": i18n.get_language(), "format": "json"})
    res = (http_json(f"{GEO}?{q}", timeout=15).get("results") or [])
    if not res:
        raise ScreenError(_("Nie znaleziono miejscowości"), _("Sprawdź nazwę: {city}", city=city))
    r = res[0]
    return float(r["latitude"]), float(r["longitude"]), r.get("name") or city


def fetch_air(lat: float, lon: float, place: str) -> AirData:
    q = urllib.parse.urlencode({"latitude": f"{lat:.4f}", "longitude": f"{lon:.4f}",
                                "current": "european_aqi,pm2_5,pm10", "hourly": "european_aqi",
                                "forecast_days": 2, "timezone": "UTC"})
    d = http_json(f"{AIR}?{q}", timeout=20)
    cur = d.get("current") or {}
    data = AirData(place, cur.get("european_aqi"), cur.get("pm2_5"), cur.get("pm10"))
    hourly = d.get("hourly") or {}
    now = utcnow()
    for t, v in zip(hourly.get("time") or [], hourly.get("european_aqi") or []):
        try:
            ts = datetime.fromisoformat(t).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        if now <= ts <= now + timedelta(hours=12):
            data.forecast.append((ts, v))
    return data


def render_air(d: Optional[AirData], err: Optional[ScreenError], now: Optional[datetime] = None):
    now = now or utcnow()
    c = Canvas()
    if d is None:
        draw_header(c, _("POWIETRZE"), ACCENT)
        e = err or ScreenError(_("Łączenie…"), "")
        draw_message(c, e.title, e.hint, is_error=bool(err))
        return c.finish()
    draw_header(c, _("POWIETRZE"), ACCENT, d.place[:12] if d.place else None)
    label, col = band(d.aqi)
    draw_gauge(c, 120, 100, 44, 10, round(d.aqi) if d.aqi is not None else None, _("INDEKS JAKOŚCI"), label,
               bottom_color=col, color=col, unit="")
    c.line(14, 163, 226, 163, FAINT, width=1)
    for i, (name, v, norm) in enumerate((("PM2.5", d.pm25, NORM_PM25), ("PM10", d.pm10, NORM_PM10))):
        pct = None if v is None else 100 * v / norm
        draw_bar_row(c, 183 + i * 20, name, pct, "—" if v is None else f"{v:.0f}", detail="µg/m³",
                     bar_x1=112, color=pm_color(pct))
    if err:
        msg, col2 = footer_for(d.fetched_at, err, now, timedelta(hours=3))
        draw_status(c, msg, col2)
    else:
        vals = [v for _ts, v in d.forecast if v is not None]
        if vals:
            worst = max(vals)
            t = max((ts for ts, v in d.forecast if v == worst))
            draw_status(c, _("w ciągu 12 h: {label} (max ok. {h}:00)", label=band(worst)[0], h=f"{t.astimezone():%H}"),
                        DIM)
    return c.finish()


class AirScreen(Screen):
    KEY = "air"
    NAME = "Powietrze"
    DESCRIPTION = "Jakość powietrza i smog w Twojej miejscowości z prognozą na 12 godzin."
    DEFAULT_ENABLED = False
    DEFAULTS = {"city": "", "update_minutes": 30}
    FIELDS = [
        Field("city", "Miejscowość", help="Np. Kraków albo Warszawa Mokotów."),
        Field("update_minutes", "Odświeżanie (minuty)", "int", minimum=15, maximum=360, advanced=True),
    ]
    HELP = ("Dane pochodzą z europejskiego modelu jakości powietrza Copernicus (przez Open-Meteo),\n"
            "bez klucza i rejestracji. Indeks 0-20 bardzo dobra, 20-40 dobra, 40-60 umiarkowana, 60-80 zła,\n"
            "80-100 bardzo zła. Paski PM2.5 i PM10 pokazują stężenie względem dobowej normy (25 i 50 µg/m³).")
    LINKS = [("O źródle danych", "https://open-meteo.com/en/docs/air-quality-api")]

    def __init__(self, cfg: Optional[dict] = None):
        super().__init__(cfg)
        self.loc: Optional[Tuple[float, float, str]] = None
        self.data: Optional[AirData] = None
        self.next_fetch = 0.0

    @classmethod
    def missing(cls, cfg: dict) -> Optional[str]:
        return None if (cfg or {}).get("city", "").strip() else "Wpisz miejscowość"

    def update(self):
        if time.time() < self.next_fetch:
            return
        wait = 60 * max(15, int(self.cfg.get("update_minutes") or 30))
        try:
            if self.loc is None:
                self.loc = geocode(self.cfg.get("city", ""))
            self.data = fetch_air(*self.loc)
            self.error = None
        except ScreenError as e:
            self.error = e
            log.warning("Powietrze: %s", e)
        except urllib.error.HTTPError as e:
            self.error = ScreenError(_("Błąd Open-Meteo {code}", code=e.code), _("Spróbuję później"))
        except (urllib.error.URLError, socket.timeout, OSError) as e:
            self.error = ScreenError(_("Brak internetu"), str(getattr(e, "reason", e))[:60])
        except Exception as e:  # noqa: BLE001
            self.error = ScreenError(_("Błąd"), str(e)[:60])
            log.exception("Powietrze")
        if self.error and not self.data:
            wait = 300
        self.next_fetch = time.time() + wait

    def render(self, now: datetime):
        return render_air(self.data, self.error, now)

    def summary(self) -> str:
        if not self.data:
            return _("brak danych ({err})", err=self.error) if self.error else _("brak danych")
        d = self.data
        return f"{d.place}: " + _("indeks {a} ({b})", a=d.aqi, b=band(d.aqi)[0]) + f", PM2.5 {d.pm25}, PM10 {d.pm10}"

    def demo_states(self, now: datetime) -> dict:
        fc = [(now + timedelta(hours=h), 30 + h * 4) for h in range(1, 12)]
        good = AirData("Kraków", 34, 14.2, 22.0, fc, now)
        bad = AirData("Kraków", 87, 61.0, 94.0, [(now + timedelta(hours=3), 95)], now)
        return {"dobra": render_air(good, None, now), "smog": render_air(bad, None, now)}
