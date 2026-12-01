# -*- coding: utf-8 -*-
"""Ekran: co teraz gra (Spotify, YouTube w przeglądarce, dowolny odtwarzacz zgłaszający się do Windows).

Korzysta z systemowego interfejsu Windows "Global System Media Transport Controls"
(ten sam, który pokazuje okienko multimediów przy regulacji głośności). Bez kluczy i logowania.
"""
from __future__ import annotations

import asyncio
import io
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

from PIL import Image

from .. import i18n
from ..i18n import _
from ..core import (DIM, FAINT, FG, OK, Canvas, Field, Screen, ScreenError, draw_header, draw_message, draw_status,
                    ellipsize, log, utcnow)

ACCENT = (236, 72, 153)

def _available() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import importlib.util
        return importlib.util.find_spec("winrt.windows.media.control") is not None
    except (ImportError, ValueError):
        return False


# Import winrt odkładamy do wątku roboczego: inicjuje on COM (MTA) w wątku, który go importuje,
# a główny wątek należy do okna ustawień (tkinter używa STA).
WINRT = _available()
_W: dict = {}


def _winrt():  # pragma: no cover - tylko Windows
    if not _W:
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as mm  # type: ignore
        from winrt.windows.storage.streams import Buffer, DataReader, InputStreamOptions  # type: ignore
        _W.update(manager=mm, Buffer=Buffer, DataReader=DataReader, opts=InputStreamOptions)
    return _W

PLAYING, PAUSED = 4, 5


@dataclass
class NowPlaying:
    title: str = ""
    artist: str = ""
    album: str = ""
    app: str = ""
    status: int = 0
    position: Optional[float] = None   # sekundy
    duration: Optional[float] = None   # sekundy
    cover: Optional[Image.Image] = None
    seen_at: datetime = field(default_factory=utcnow)

    @property
    def playing(self) -> bool:
        return self.status == PLAYING


def app_label(app_id: str) -> str:
    a = (app_id or "").lower()
    for key, label in (("spotify", "SPOTIFY"), ("chrome", "CHROME"), ("msedge", "EDGE"), ("firefox", "FIREFOX"),
                       ("opera", "OPERA"), ("brave", "BRAVE"), ("vlc", "VLC"), ("tidal", "TIDAL"),
                       ("deezer", "DEEZER"), ("zunemusic", "MEDIA PLAYER"), ("music", _("MUZYKA"))):
        if key in a:
            return label
    base = a.split("!")[-1].split("\\")[-1].split(".")[0]
    return base.upper()[:10] if base else ""


def _seconds(v) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, timedelta):
        return v.total_seconds()
    try:
        d = getattr(v, "duration", None)  # winrt TimeSpan (100 ns)
        return d / 1e7 if d is not None else float(v)
    except (TypeError, ValueError):
        return None


async def _read_thumbnail(thumb) -> Optional[bytes]:  # pragma: no cover - tylko Windows
    stream = await thumb.open_read_async()
    size = int(stream.size)
    if size <= 0 or size > 8_000_000:
        return None
    w = _winrt()
    buf = w["Buffer"](size)
    await stream.read_async(buf, size, w["opts"].READ_AHEAD)
    for attempt in (lambda: bytes(memoryview(buf)),  # pywinrt 2+: Buffer obsługuje protokół bufora
                    lambda: bytes(buf)):
        try:
            data = attempt()
            if data:
                return data[: buf.length] if hasattr(buf, "length") else data
        except Exception:  # noqa: BLE001
            pass
    reader = w["DataReader"].from_buffer(buf)
    arr = bytearray(buf.length)
    reader.read_bytes(arr)
    return bytes(arr)


async def _query(cached_key: Optional[tuple] = None) -> Optional[NowPlaying]:  # pragma: no cover - tylko Windows
    mgr = await _winrt()["manager"].request_async()
    s = mgr.get_current_session()
    if s is None:
        return None
    props = await s.try_get_media_properties_async()
    info = s.get_playback_info()
    tl = s.get_timeline_properties()
    np_ = NowPlaying(title=props.title or "", artist=props.artist or props.album_artist or "",
                     album=props.album_title or "", app=app_label(s.source_app_user_model_id or ""),
                     status=int(info.playback_status) if info is not None else 0)
    try:
        pos, end = _seconds(tl.position), _seconds(tl.end_time)
        start = _seconds(tl.start_time) or 0.0
        if end and end > start:
            np_.position, np_.duration = (pos or 0.0) - start, end - start
            updated = getattr(tl, "last_updated_time", None)
            if np_.playing and isinstance(updated, datetime):  # dolicz czas od ostatniej aktualizacji
                np_.position += max(0.0, (utcnow() - updated).total_seconds())
            np_.position = max(0.0, min(np_.position, np_.duration))
    except Exception as e:  # noqa: BLE001
        log.debug("Muzyka: oś czasu: %s", e)
    if (np_.title, np_.artist, np_.album) != cached_key and props.thumbnail is not None:
        try:
            data = await _read_thumbnail(props.thumbnail)
            if data:
                np_.cover = Image.open(io.BytesIO(data)).convert("RGB")
        except Exception as e:  # noqa: BLE001
            log.debug("Muzyka: okładka: %s", e)
    return np_


def fmt_time(sec: Optional[float]) -> str:
    if sec is None:
        return ""
    sec = int(sec)
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60}:{sec % 60:02d}"


def _note(c: Canvas, x1, y1, x2, y2):
    c.rrect(x1, y1, x2, y2, 10, fill=(38, 30, 48))
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    c.dot(cx - 14, cy + 22, 11, ACCENT)
    c.dot(cx + 22, cy + 14, 11, ACCENT)
    c.rrect(cx - 5, cy - 30, cx + 1, cy + 22, 2, fill=ACCENT)
    c.rrect(cx + 31, cy - 38, cx + 37, cy + 14, 2, fill=ACCENT)
    c.d.polygon([((cx - 5) * 3, (cy - 30) * 3), ((cx + 37) * 3, (cy - 38) * 3), ((cx + 37) * 3, (cy - 26) * 3),
                 ((cx - 5) * 3, (cy - 18) * 3)], fill=ACCENT)


def render_media(np_: Optional[NowPlaying], err: Optional[ScreenError] = None, now: Optional[datetime] = None):
    c = Canvas()
    if np_ is None or not np_.title:
        draw_header(c, _("TERAZ GRA"), ACCENT)
        e = err or ScreenError(_("Nic nie gra"), _("Włącz muzykę w Spotify, przeglądarce albo innym odtwarzaczu"))
        draw_message(c, e.title, e.hint, is_error=bool(err))
        return c.finish()
    draw_header(c, _("TERAZ GRA"), ACCENT, np_.app or None)
    x1, y1, x2, y2 = 66, 38, 174, 146
    if np_.cover is not None:
        c.paste_rounded(np_.cover, x1, y1, x2, y2, 10)
    else:
        _note(c, x1, y1, x2, y2)
    c.text(120, 170, ellipsize(np_.title, "bold", 16, 212), "bold", 16, FG, anchor="ms")
    sub = " · ".join(p for p in (np_.artist, np_.album) if p)
    c.text(120, 188, ellipsize(sub, "medium", 11.5, 212), "medium", 11.5, DIM, anchor="ms")
    if np_.duration:
        frac = (np_.position or 0) / np_.duration
        c.rrect(14, 199, 226, 203, 2, fill=FAINT)
        c.rrect(14, 199, 14 + max(4, 212 * frac), 203, 2, fill=ACCENT if np_.playing else DIM)
        c.text(14, 216, fmt_time(np_.position), "medium", 9.5, DIM)
        c.text(226, 216, fmt_time(np_.duration), "medium", 9.5, DIM, anchor="rs")
    draw_status(c, _("odtwarzanie") if np_.playing else _("pauza"), OK if np_.playing else DIM)
    return c.finish()


class MediaScreen(Screen):
    KEY = "media"
    NAME = "Teraz gra"
    DESCRIPTION = "Okładka, tytuł i wykonawca utworu, który właśnie leci na komputerze."
    DEFAULTS = {"only_when_playing": True}
    FIELDS = [Field("only_when_playing", "Pokazuj tylko, gdy coś gra (przy pauzie pomijaj)", "bool")]
    HELP = ("Działa ze Spotify, YouTube w przeglądarce, Apple Music, Tidal i innymi odtwarzaczami,\n"
            "które pokazują się w okienku multimediów Windows (przy regulacji głośności). Nic nie trzeba ustawiać.\n"
            "Gdy nic nie gra, ekran jest pomijany w rotacji.")

    def __init__(self, cfg: Optional[dict] = None):
        super().__init__(cfg)
        self.np: Optional[NowPlaying] = None
        self._cover_key: Optional[tuple] = None
        self._cover: Optional[Image.Image] = None

    @classmethod
    def missing(cls, cfg: dict) -> Optional[str]:
        return None if WINRT else "Działa tylko na Windows 10/11"

    def update(self):
        if not WINRT:
            self.np = None
            return
        try:
            np_ = asyncio.run(_query(self._cover_key))
            if np_ is not None:
                k = (np_.title, np_.artist, np_.album)
                if np_.cover is None and k == self._cover_key:
                    np_.cover = self._cover
                elif np_.cover is not None:
                    self._cover_key, self._cover = k, np_.cover
            self.np = np_
            self.error = None
        except Exception as e:  # noqa: BLE001
            log.debug("Muzyka: %s", e)
            self.np = None
            self.error = ScreenError(_("Brak danych"), _("Nie udało się odczytać odtwarzacza"))

    def active(self) -> bool:
        if not self.np or not self.np.title:
            return False
        return self.np.playing or not self.cfg.get("only_when_playing", True)

    def render(self, now: datetime):
        return render_media(self.np, self.error, now)

    def summary(self) -> str:
        if not WINRT:
            return _("niedostępne (tylko Windows)")
        if not self.np or not self.np.title:
            return _("nic nie gra")
        return (f"{_('gra') if self.np.playing else _('pauza')}: {self.np.artist} - {self.np.title} ({self.np.app})"
                + (", " + _("z okładką") if self.np.cover else ""))

    def demo_states(self, now: datetime) -> dict:
        cover = Image.new("RGB", (300, 300), (30, 60, 110))
        g = Image.linear_gradient("L").resize((300, 300)).rotate(35)
        cover = Image.composite(Image.new("RGB", (300, 300), (240, 120, 80)), cover, g)
        a = NowPlaying(_("Nazwa utworu"), _("Wykonawca"), "Album", "SPOTIFY", PLAYING, 83, 214, cover, now)
        b = NowPlaying(_("Bardzo długi tytuł utworu, który się nie mieści"), _("Ktoś"), "", "CHROME", PAUSED, 1500, 3725,
                       None, now)
        return {"gra": render_media(a, None, now), "pauza": render_media(b, None, now),
                "nic": render_media(None, None, now)}
