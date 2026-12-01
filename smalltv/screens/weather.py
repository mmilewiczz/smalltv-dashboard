# -*- coding: utf-8 -*-
"""Ekran: pogoda teraz + prognoza na 3 dni (Open-Meteo, bez klucza)."""
from __future__ import annotations

import math
import os
import socket
import time
import urllib.error
import urllib.parse
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional, Tuple

from .. import i18n
from ..i18n import _
from ..core import (BG, DIM, FAINT, FG, S, Canvas, Field, Screen, ScreenError, draw_header, draw_message,
                    draw_status, ellipsize, footer_for, http_json, log, utcnow, wrap)
from .air import geocode

ACCENT = (251, 191, 36)
FORECAST = os.environ.get("SMALLTV_WEATHER_API", "https://api.open-meteo.com/v1/forecast")
RAIN_BLUE = (96, 165, 250)

# kody pogody WMO -> (rodzaj ikony, opis)
CODES = {
    0: ("clear", "Bezchmurnie"),
    1: ("mostly", "Przeważnie pogodnie"),
    2: ("partly", "Częściowe zachmurzenie"),
    3: ("cloudy", "Pochmurno"),
    45: ("fog", "Mgła"), 48: ("fog", "Szadź i mgła"),
    51: ("drizzle", "Mżawka"), 53: ("drizzle", "Mżawka"), 55: ("drizzle", "Gęsta mżawka"),
    56: ("sleet", "Marznąca mżawka"), 57: ("sleet", "Marznąca mżawka"),
    61: ("rain", "Słaby deszcz"), 63: ("rain", "Deszcz"), 65: ("rain", "Ulewa"),
    66: ("sleet", "Marznący deszcz"), 67: ("sleet", "Marznący deszcz"),
    71: ("snow", "Słaby śnieg"), 73: ("snow", "Śnieg"), 75: ("snow", "Intensywny śnieg"), 77: ("snow", "Ziarna śniegu"),
    80: ("showers", "Przelotny deszcz"), 81: ("showers", "Przelotny deszcz"), 82: ("rain", "Ulewa"),
    85: ("snow", "Przelotny śnieg"), 86: ("snow", "Przelotny śnieg"),
    95: ("storm", "Burza"), 96: ("storm", "Burza z gradem"), 99: ("storm", "Burza z gradem"),
}
WET = {"drizzle", "rain", "showers", "sleet", "snow", "storm"}


def describe(code: Optional[int]) -> Tuple[str, str]:
    if code is None:
        return "cloudy", "brak danych"
    return CODES.get(int(code), ("cloudy", "Pochmurno"))


@dataclass
class Day:
    day: date
    code: Optional[int]
    hi: Optional[float]
    lo: Optional[float]
    rain_prob: Optional[float] = None


@dataclass
class Hour:
    at: datetime  # UTC
    temp: Optional[float]
    code: Optional[int]
    rain_prob: Optional[float]
    precip: Optional[float]


@dataclass
class WeatherData:
    place: str
    temp: Optional[float]
    feels: Optional[float]
    code: Optional[int]
    is_day: bool
    wind: Optional[float]
    humidity: Optional[float]
    days: List[Day] = field(default_factory=list)
    hours: List[Hour] = field(default_factory=list)
    imperial: bool = False
    fetched_at: datetime = field(default_factory=utcnow)


def fetch_weather(lat: float, lon: float, place: str, imperial: bool = False) -> WeatherData:
    q = {"latitude": f"{lat:.4f}", "longitude": f"{lon:.4f}",
         "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day",
         "hourly": "temperature_2m,precipitation_probability,precipitation,weather_code",
         "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
         "timezone": "auto", "forecast_days": 5}
    if imperial:
        q.update(temperature_unit="fahrenheit", wind_speed_unit="mph", precipitation_unit="inch")
    d = http_json(f"{FORECAST}?{urllib.parse.urlencode(q)}", timeout=20)
    offset = timedelta(seconds=int(d.get("utc_offset_seconds") or 0))
    cur = d.get("current") or {}
    w = WeatherData(place, cur.get("temperature_2m"), cur.get("apparent_temperature"), cur.get("weather_code"),
                    bool(cur.get("is_day", 1)), cur.get("wind_speed_10m"), cur.get("relative_humidity_2m"),
                    imperial=imperial)
    daily = d.get("daily") or {}
    cols = [daily.get(k) or [] for k in ("time", "weather_code", "temperature_2m_max", "temperature_2m_min",
                                          "precipitation_probability_max")]
    for t, code, hi, lo, pp in zip(*cols) if cols[0] else []:
        try:
            w.days.append(Day(date.fromisoformat(t), code, hi, lo, pp))
        except ValueError:
            continue
    hourly = d.get("hourly") or {}
    cols = [hourly.get(k) or [] for k in ("time", "temperature_2m", "weather_code", "precipitation_probability",
                                           "precipitation")]
    for t, temp, code, pp, pr in zip(*cols) if cols[0] else []:
        try:
            at = (datetime.fromisoformat(t) - offset).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        w.hours.append(Hour(at, temp, code, pp, pr))
    return w


def rain_outlook(w: WeatherData, now: datetime) -> Tuple[str, tuple]:
    """Krótka informacja o opadach w najbliższych 12 godzinach."""
    soon = [h for h in w.hours if now - timedelta(minutes=30) <= h.at <= now + timedelta(hours=12)]
    if not soon:
        return "", DIM
    if describe(w.code)[0] in WET and (soon[0].precip or 0) > 0:
        dry = next((h for h in soon[1:] if (h.precip or 0) == 0 and (h.rain_prob or 0) < 40), None)
        if dry:
            return _("opady do ok. {h}:00", h=f"{dry.at.astimezone():%H}"), RAIN_BLUE
        return _("opady przez najbliższe godziny"), RAIN_BLUE
    for h in soon:
        if (h.rain_prob or 0) >= 50 or (h.precip or 0) >= 0.3:
            kind = describe(h.code)[0]
            word = _("śnieg") if kind == "snow" else _("opady")
            return _("{what} ok. {h}:00 ({p}%)", what=word, h=f"{h.at.astimezone():%H}",
                     p=f"{h.rain_prob or 0:.0f}"), RAIN_BLUE
    return _("bez opadów przez 12 h"), (88, 196, 145)


# =============================================================================
#  Ikony (rysowane, bez plików)
# =============================================================================
SUN = (250, 204, 21)
MOON = (226, 232, 240)
CLOUD = (203, 213, 225)
CLOUD_DARK = (120, 130, 148)
SNOW = (235, 242, 250)


def _circle(c: Canvas, x, y, r, fill):
    c.d.ellipse(((x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S), fill=fill)


def _sun(c: Canvas, x, y, s):
    _circle(c, x, y, 0.2 * s, SUN)
    for i in range(8):
        a = math.radians(i * 45 + 22.5)
        c.line(x + 0.29 * s * math.cos(a), y + 0.29 * s * math.sin(a),
               x + 0.41 * s * math.cos(a), y + 0.41 * s * math.sin(a), SUN, width=max(1.2, 0.055 * s))
        _circle(c, x + 0.29 * s * math.cos(a), y + 0.29 * s * math.sin(a), 0.0275 * s, SUN)
        _circle(c, x + 0.41 * s * math.cos(a), y + 0.41 * s * math.sin(a), 0.0275 * s, SUN)


def _moon(c: Canvas, x, y, s, bg=BG):
    _circle(c, x, y, 0.26 * s, MOON)
    _circle(c, x + 0.13 * s, y - 0.1 * s, 0.22 * s, bg)


def _cloud(c: Canvas, x, y, s, fill, rim: float = 0.0):
    """Chmura o szerokości ok. 0.84 s, środek (x, y). rim > 0 - obrys w kolorze tła (odcięcie od słońca)."""
    def shape(col, e):
        c.rrect(x - 0.42 * s - e, y - 0.02 * s - e, x + 0.42 * s + e, y + 0.24 * s + e, 0.13 * s + e, fill=col)
        _circle(c, x - 0.17 * s, y + 0.0 * s, 0.17 * s + e, col)
        _circle(c, x + 0.07 * s, y - 0.09 * s, 0.24 * s + e, col)
        _circle(c, x + 0.28 * s, y + 0.06 * s, 0.15 * s + e, col)
    if rim:
        shape(BG, rim)
    shape(fill, 0)


def _drops(c: Canvas, x, y, s, n=3, long=True, col=RAIN_BLUE):
    step = 0.22 * s
    x0 = x - step * (n - 1) / 2
    ln = 0.16 * s if long else 0.08 * s
    for i in range(n):
        xx = x0 + i * step
        c.line(xx, y, xx - 0.06 * s, y + ln, col, width=max(1.2, 0.06 * s))


def _flakes(c: Canvas, x, y, s, n=3):
    step = 0.22 * s
    x0 = x - step * (n - 1) / 2
    for i in range(n):
        yy = y + (0.08 * s if i % 2 else 0)
        _circle(c, x0 + i * step, yy, 0.045 * s, SNOW)


def draw_icon(c: Canvas, kind: str, x: float, y: float, s: float, night: bool = False):
    """Ikona pogody w kwadracie s x s o środku (x, y)."""
    sky = _moon if night else _sun
    if kind == "clear":
        sky(c, x, y, s * 1.05)
        return
    if kind in ("mostly", "partly"):
        sky(c, x - 0.16 * s, y - 0.16 * s, s * (0.85 if kind == "mostly" else 0.8))
        k = 0.62 if kind == "mostly" else 0.8
        _cloud(c, x + 0.1 * s, y + 0.14 * s, s * k, CLOUD, rim=0.05 * s)
        return
    if kind == "fog":
        _cloud(c, x, y - 0.12 * s, s * 0.9, CLOUD_DARK)
        for i, (a, b) in enumerate(((-0.38, 0.3), (-0.3, 0.38), (-0.38, 0.2))):
            yy = y + (0.24 + i * 0.11) * s
            c.line(x + a * s, yy, x + b * s, yy, CLOUD, width=max(1.2, 0.05 * s))
        return
    dark = kind in ("rain", "storm", "sleet", "snow", "showers", "drizzle")
    cy = y - 0.1 * s if dark else y
    if kind == "showers":
        sky(c, x - 0.18 * s, y - 0.22 * s, s * 0.7)
        _cloud(c, x + 0.06 * s, cy, s * 0.85, CLOUD, rim=0.05 * s)
    else:
        if kind == "cloudy":
            _cloud(c, x - 0.12 * s, y - 0.14 * s, s * 0.62, CLOUD_DARK)
            _cloud(c, x + 0.06 * s, y + 0.04 * s, s * 0.9, CLOUD, rim=0.04 * s)
            return
        _cloud(c, x, cy, s * 0.95, CLOUD_DARK if kind == "storm" else CLOUD)
    below = cy + 0.3 * s
    if kind in ("rain", "showers"):
        _drops(c, x, below, s)
    elif kind == "drizzle":
        _drops(c, x, below, s, long=False)
    elif kind == "snow":
        _flakes(c, x, below + 0.06 * s, s)
    elif kind == "sleet":
        _drops(c, x - 0.11 * s, below, s, n=2)
        _flakes(c, x + 0.22 * s, below + 0.1 * s, s, n=1)
    elif kind == "storm":
        pts = [(x + 0.04 * s, below - 0.04 * s), (x - 0.12 * s, below + 0.17 * s), (x + 0.0 * s, below + 0.17 * s),
               (x - 0.08 * s, below + 0.36 * s), (x + 0.16 * s, below + 0.09 * s), (x + 0.03 * s, below + 0.09 * s),
               (x + 0.12 * s, below - 0.04 * s)]
        c.d.polygon([(px * S, py * S) for px, py in pts], fill=SUN)


# =============================================================================
#  Rysowanie ekranu
# =============================================================================
def _deg(v: Optional[float]) -> str:
    if v is None:
        return "—"
    r = round(v)
    return f"{'−' if r < 0 else ''}{abs(r)}°"


def render_weather(w: Optional[WeatherData], err: Optional[ScreenError], now: Optional[datetime] = None):
    now = now or utcnow()
    c = Canvas()
    if w is None:
        draw_header(c, _("POGODA"), ACCENT)
        e = err or ScreenError(_("Łączenie…"), "")
        draw_message(c, e.title, e.hint, is_error=bool(err))
        return c.finish()
    draw_header(c, _("POGODA"), ACCENT, w.place[:12] if w.place else None)
    kind, desc = describe(w.code)
    draw_icon(c, kind, 60, 80, 78, night=not w.is_day)

    # prawa kolumna: temperatura, opis, max/min dziś
    cx = 166
    lines = wrap(_(desc), "semibold", 11.5, 118)[:2]
    ty = 88 if len(lines) < 2 else 80
    c.text(cx, ty, _deg(w.temp), "bold", 46, FG, anchor="ms")
    y = ty + 18
    for ln in lines:
        c.text(cx, y, ellipsize(ln, "semibold", 11.5, 120), "semibold", 11.5, FG, anchor="ms")
        y += 13
    today = next((d for d in w.days if d.day == now.astimezone().date()), w.days[0] if w.days else None)
    if today:
        c.text(cx, y + 2, f"↑ {_deg(today.hi)}   ↓ {_deg(today.lo)}", "medium", 11, DIM, anchor="ms")

    unit = "mph" if w.imperial else "km/h"
    bits = []
    if w.feels is not None:
        bits.append(_("odczuwalna {t}", t=_deg(w.feels)))
    if w.wind is not None:
        bits.append(_("wiatr {v} {u}", v=f"{w.wind:.0f}", u=unit))
    if bits:
        c.text(120, 146, ellipsize("  ·  ".join(bits), "medium", 10.5, 212), "medium", 10.5, DIM, anchor="ms")
    c.line(14, 155, 226, 155, FAINT, width=1)

    # prognoza: 3 kolejne dni
    local_today = now.astimezone().date()
    nxt = [d for d in w.days if d.day > local_today][:3]
    for i, d in enumerate(nxt):
        x = 46 + i * 74
        c.text(x, 170, i18n.day_short(d.day.weekday()).upper(), "semibold", 9.5, DIM, anchor="ms", tracking=1)
        draw_icon(c, describe(d.code)[0], x, 187, 26)
        hi, lo = _deg(d.hi), _deg(d.lo)
        hw = Canvas.text_width(hi, "bold", 12)
        lw = Canvas.text_width(lo, "medium", 11)
        x0 = x - (hw + 5 + lw) / 2
        c.text(x0, 213, hi, "bold", 12, FG)
        c.text(x0 + hw + 5, 213, lo, "medium", 11, DIM)

    if err:
        msg, col = footer_for(w.fetched_at, err, now, timedelta(hours=3))
    else:
        msg, col = rain_outlook(w, now)
    if msg:
        draw_status(c, msg, col, y=233)
    return c.finish()


# =============================================================================
#  Ekran
# =============================================================================
class WeatherScreen(Screen):
    KEY = "weather"
    NAME = "Pogoda"
    DESCRIPTION = "Pogoda teraz, opady w najbliższych godzinach i prognoza na 3 dni."
    DEFAULTS = {"city": "", "fahrenheit": False, "update_minutes": 15}
    FIELDS = [
        Field("city", "Miejscowość", help="Np. Kraków albo Warszawa Mokotów."),
        Field("fahrenheit", "Stopnie Fahrenheita i mph", "bool", advanced=True),
        Field("update_minutes", "Odświeżanie (minuty)", "int", minimum=10, maximum=180, advanced=True),
    ]
    HELP = ("Prognoza z Open-Meteo (modele krajowych służb meteorologicznych), bez klucza i rejestracji.\n"
            "Stopka pokazuje, czy w ciągu 12 godzin spodziewać się deszczu albo śniegu.")
    LINKS = [("O źródle danych", "https://open-meteo.com/en/docs")]

    def __init__(self, cfg: Optional[dict] = None):
        super().__init__(cfg)
        self.loc: Optional[Tuple[float, float, str]] = None
        self.data: Optional[WeatherData] = None
        self.next_fetch = 0.0

    @classmethod
    def missing(cls, cfg: dict) -> Optional[str]:
        return None if (cfg or {}).get("city", "").strip() else "Wpisz miejscowość"

    def update(self):
        if time.time() < self.next_fetch:
            return
        wait = 60 * max(10, int(self.cfg.get("update_minutes") or 15))
        try:
            if self.loc is None:
                self.loc = geocode(self.cfg.get("city", ""))
            self.data = fetch_weather(*self.loc, imperial=bool(self.cfg.get("fahrenheit")))
            self.error = None
        except ScreenError as e:
            self.error = e
            log.warning("Pogoda: %s", e)
        except urllib.error.HTTPError as e:
            self.error = ScreenError(_("Błąd Open-Meteo {code}", code=e.code), _("Spróbuję później"))
        except (urllib.error.URLError, socket.timeout, OSError) as e:
            self.error = ScreenError(_("Brak internetu"), str(getattr(e, "reason", e))[:60])
        except Exception as e:  # noqa: BLE001
            self.error = ScreenError(_("Błąd"), str(e)[:60])
            log.exception("Pogoda")
        if self.error and not self.data:
            wait = 300
        self.next_fetch = time.time() + wait

    def render(self, now: datetime):
        return render_weather(self.data, self.error, now)

    def summary(self) -> str:
        if not self.data:
            return _("brak danych ({err})", err=self.error) if self.error else _("brak danych")
        w = self.data
        return f"{w.place}: {_deg(w.temp)}, {_(describe(w.code)[1])}"

    def demo_states(self, now: datetime) -> dict:
        base = now.astimezone().date()

        def days(codes):
            return [Day(base + timedelta(days=i), code, hi, lo, 30) for i, (code, hi, lo) in enumerate(codes)]

        def hours(rain_at: Optional[int], code=61):
            return [Hour(now + timedelta(hours=h), 4, code if rain_at is not None and h >= rain_at else 2,
                         80 if rain_at is not None and h >= rain_at else 5,
                         0.8 if rain_at is not None and h >= rain_at else 0) for h in range(0, 14)]

        sunny = WeatherData("Kraków", 22.4, 21.0, 1, True, 9, 40,
                            days([(1, 23, 12), (0, 24, 13), (2, 21, 12), (95, 19, 11)]), hours(None), False, now)
        rain = WeatherData("Kraków", 4.2, 0.6, 3, True, 17, 85,
                           days([(3, 6, 1), (61, 5, 1), (71, -1, -6), (2, 2, -4)]), hours(3), False, now)
        night = WeatherData("Kraków", -3.4, -8.1, 0, False, 12, 70,
                            days([(0, 1, -7), (73, -2, -9), (45, 1, -3), (80, 6, 0)]), hours(None), False, now)
        return {"słońce": render_weather(sunny, None, now), "deszcz": render_weather(rain, None, now),
                "noc": render_weather(night, None, now)}
