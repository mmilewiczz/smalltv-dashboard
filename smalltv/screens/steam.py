# -*- coding: utf-8 -*-
"""Ekran: Steam - gra, w którą grasz teraz albo grałeś ostatnio, godziny z 2 tygodni i łącznie.

Wymaga klucza Steam Web API (https://steamcommunity.com/dev/apikey) i publicznych
„Szczegółów gier” w ustawieniach prywatności profilu.
"""
from __future__ import annotations

import glob
import hashlib
import io
import os
import re
import socket
import time
import urllib.error
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

from PIL import Image

from .. import i18n
from ..i18n import _
from ..core import (DIM, FG, OK, Canvas, Field, Screen, ScreenError, draw_header, draw_message, draw_status,
                    ellipsize, fmt_num, footer_for, http_bytes, http_json, log, utcnow)
from ..paths import cache_dir

ACCENT = (102, 192, 244)
API = os.environ.get("CLAUDE_SMALLTV_STEAM_API", "https://api.steampowered.com").rstrip("/")
STORE = os.environ.get("CLAUDE_SMALLTV_STEAM_STORE", "https://store.steampowered.com").rstrip("/")
CDN_HEADER = "https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}/header.jpg"

STATES = {0: "OFFLINE", 1: "ONLINE", 2: "ZAJĘTY", 3: "ZW", 4: "DRZEMKA", 5: "ONLINE", 6: "ONLINE"}


@dataclass
class Game:
    appid: int
    name: str
    forever_min: int = 0
    two_weeks_min: int = 0
    last_played: Optional[datetime] = None


@dataclass
class SteamData:
    persona: str = ""
    state: int = 0
    playing_appid: Optional[int] = None
    playing_name: Optional[str] = None
    last: Optional[Game] = None
    games: Dict[int, Game] = field(default_factory=dict)
    library_count: int = 0
    library_minutes: int = 0
    fetched_at: datetime = field(default_factory=utcnow)

    def hero(self) -> Optional[Game]:
        if self.playing_appid:
            g = self.games.get(self.playing_appid)
            return g or Game(self.playing_appid, self.playing_name or "?")
        if self.playing_name:
            return Game(0, self.playing_name)
        return self.last


# =============================================================================
#  Steam Web API
# =============================================================================
class SteamClient:
    def __init__(self, api_key: str, profile: str):
        self.key = (api_key or "").strip()
        self.profile = (profile or "").strip()
        self._steamid: Optional[str] = None

    def _call(self, path: str, **params) -> dict:
        q = urllib.parse.urlencode({"key": self.key, "format": "json", **params})
        try:
            return http_json(f"{API}/{path}/?{q}", timeout=20)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise ScreenError(_("Zły klucz Steam"), _("Sprawdź steam.api_key w config.json"), status=e.code)
            if e.code == 429:
                raise ScreenError(_("Steam: za często"), _("Odczekam chwilę"), status=429, retry_after=900)
            raise ScreenError(_("Błąd Steam {code}", code=e.code), _("Spróbuję ponownie później"), status=e.code)
        except (urllib.error.URLError, socket.timeout, OSError) as e:
            raise ScreenError(_("Brak internetu"), str(getattr(e, "reason", e))[:60])
        except ValueError:
            raise ScreenError(_("Dziwna odpowiedź Steam"), _("Spróbuję ponownie później"))

    def steamid(self) -> str:
        if self._steamid:
            return self._steamid
        p = self.profile.rstrip("/")
        m = re.search(r"/profiles/(\d{17})", p) or re.fullmatch(r"(\d{17})", p)
        if m:
            self._steamid = m.group(1)
            return self._steamid
        m = re.search(r"/id/([^/?#]+)", p)
        vanity = m.group(1) if m else p
        r = self._call("ISteamUser/ResolveVanityURL/v1", vanityurl=vanity).get("response", {})
        if str(r.get("success")) != "1" or not r.get("steamid"):
            raise ScreenError(_("Nie znaleziono profilu"), _("Sprawdź steam.profile (link do profilu albo SteamID64)"))
        self._steamid = str(r["steamid"])
        return self._steamid

    def player(self) -> dict:
        players = self._call("ISteamUser/GetPlayerSummaries/v2", steamids=self.steamid()) \
            .get("response", {}).get("players") or []
        if not players:
            raise ScreenError(_("Nie znaleziono profilu"), _("Sprawdź steam.profile w config.json"))
        return players[0]

    def owned(self) -> Optional[list]:
        r = self._call("IPlayerService/GetOwnedGames/v1", steamid=self.steamid(), include_appinfo=1,
                       include_played_free_games=1).get("response", {})
        return r.get("games") if "games" in r else None

    def recent(self) -> Optional[list]:
        r = self._call("IPlayerService/GetRecentlyPlayedGames/v1", steamid=self.steamid(), count=5) \
            .get("response", {})
        return r.get("games") if "games" in r else None


def _game(d: dict) -> Game:
    lp = d.get("rtime_last_played")
    return Game(int(d.get("appid", 0)), str(d.get("name") or f"App {d.get('appid')}"),
                int(d.get("playtime_forever") or 0), int(d.get("playtime_2weeks") or 0),
                datetime.fromtimestamp(int(lp), tz=timezone.utc) if lp else None)


def build_library(owned: Optional[list], recent: Optional[list]) -> SteamData:
    data = SteamData()
    for d in owned or []:
        g = _game(d)
        data.games[g.appid] = g
    for d in recent or []:  # uzupełnia nazwy / 2 tygodnie, gdy biblioteka jest ukryta
        g = _game(d)
        cur = data.games.get(g.appid)
        if cur:
            cur.two_weeks_min = max(cur.two_weeks_min, g.two_weeks_min)
        else:
            data.games[g.appid] = g
    data.library_count = len(owned or [])
    data.library_minutes = sum(int(d.get("playtime_forever") or 0) for d in owned or [])
    dated = [g for g in data.games.values() if g.last_played]
    if dated:
        data.last = max(dated, key=lambda g: g.last_played)
    elif recent:
        data.last = data.games.get(int(recent[0].get("appid", 0)))
    return data


# =============================================================================
#  Okładki gier
# =============================================================================
def _steam_dirs() -> List[Path]:
    dirs = []
    if os.name == "nt":
        try:
            import winreg  # type: ignore
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                dirs.append(Path(winreg.QueryValueEx(k, "SteamPath")[0]))
        except OSError:
            pass
        dirs.append(Path(r"C:\Program Files (x86)\Steam"))
    else:
        dirs += [Path.home() / ".steam/steam", Path.home() / ".local/share/Steam",
                 Path.home() / "Library/Application Support/Steam"]
    return [d for d in dirs if d.is_dir()]


class Covers:
    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self.mem: Dict[int, Optional[Image.Image]] = {}
        self.failed_at: Dict[int, float] = {}

    def _local(self, appid: int) -> Optional[Path]:
        for d in _steam_dirs():
            lc = d / "appcache" / "librarycache"
            for pattern in (f"{appid}_header.jpg", f"{appid}/header.jpg", f"{appid}/*/header.jpg",
                            f"{appid}_library_header.jpg", f"{appid}/library_header.jpg"):
                hits = glob.glob(str(lc / pattern))
                if hits:
                    return Path(hits[0])
        return None

    def _download(self, appid: int) -> Optional[bytes]:
        urls = []
        try:
            info = http_json(f"{STORE}/api/appdetails?appids={appid}&filters=basic", timeout=10)
            url = (info.get(str(appid)) or {}).get("data", {}).get("header_image")
            if url:
                urls.append(url)
        except Exception as e:  # noqa: BLE001
            log.debug("Steam appdetails %s: %s", appid, e)
        urls.append(CDN_HEADER.format(appid=appid))
        for url in urls:
            try:
                data = http_bytes(url, timeout=10)
                Image.open(io.BytesIO(data)).verify()
                return data
            except Exception as e:  # noqa: BLE001
                log.debug("Okładka %s z %s: %s", appid, url, e)
        return None

    def get(self, appid: int) -> Optional[Image.Image]:
        if not appid:
            return None
        if appid in self.mem:
            return self.mem[appid]
        if time.time() - self.failed_at.get(appid, 0) < 3600:
            return None
        img = None
        cached = self.cache_dir / f"steam_{appid}.jpg"
        src = self._local(appid) or (cached if cached.is_file() else None)
        try:
            if src:
                img = Image.open(src).convert("RGB")
            else:
                data = self._download(appid)
                if data:
                    self.cache_dir.mkdir(parents=True, exist_ok=True)
                    cached.write_bytes(data)
                    img = Image.open(io.BytesIO(data)).convert("RGB")
        except Exception as e:  # noqa: BLE001
            log.debug("Okładka %s: %s", appid, e)
            img = None
        if img is None:
            self.failed_at[appid] = time.time()
        else:
            img.thumbnail((920, 430))
            self.mem[appid] = img
        return img


# =============================================================================
#  Rysowanie
# =============================================================================
def fmt_hours(minutes: int) -> str:
    h = minutes / 60
    if minutes and h < 0.1:
        return _("{n} min", n=minutes)
    return _("{n} h", n=fmt_num(h, 1 if h < 10 else 0))


def games_pl(n: int) -> str:
    return i18n.plural(n, "games")


def fmt_when(t: Optional[datetime], now: datetime) -> str:
    if not t:
        return ""
    d = (now.astimezone().date() - t.astimezone().date()).days
    if d <= 0:
        return _("dziś")
    if d == 1:
        return _("wczoraj")
    if d < 7:
        return _("{n} dni temu", n=d)
    return i18n.date_short(t.astimezone())


def _placeholder(c: Canvas, game: Game, x1, y1, x2, y2):
    h = hashlib.sha1(f"{game.appid}:{game.name}".encode()).digest()
    base = (30 + h[0] % 50, 40 + h[1] % 60, 70 + h[2] % 80)
    c.rrect(x1, y1, x2, y2, 8, fill=base)
    initials = "".join(w[0] for w in re.findall(r"[^\W_]+", game.name)[:3]).upper() or "?"
    c.text((x1 + x2) / 2, (y1 + y2) / 2 + 12, initials, "bold", 34, (235, 240, 250), anchor="ms", tracking=2)


def render_steam(data: Optional[SteamData], err: Optional[ScreenError], covers: Optional[Covers],
                 now: Optional[datetime] = None, *, stale_after: timedelta = timedelta(minutes=40),
                 cover_override: Optional[Image.Image] = None):
    now = now or utcnow()
    c = Canvas()
    if data is None:
        draw_header(c, "STEAM", ACCENT)
        e = err or ScreenError(_("Łączenie…"), "")
        draw_message(c, e.title, e.hint, is_error=bool(err))
        return c.finish()

    playing = bool(data.playing_appid or data.playing_name)
    draw_header(c, "STEAM", ACCENT, _("W GRZE") if playing else _(STATES.get(data.state, "ONLINE")),
                badge_color=OK if playing else DIM)
    g = data.hero()
    if not g:
        draw_message(c, _("Brak ostatnich gier"), _("Steam nie zwrócił żadnej gry. Czy szczegóły gier są publiczne?"))
        return c.finish()

    x1, y1, x2, y2 = 14, 38, 226, 137
    img = cover_override or (covers.get(g.appid) if covers else None)
    if img is not None:
        c.paste_rounded(img, x1, y1, x2, y2, 8)
    else:
        _placeholder(c, g, x1, y1, x2, y2)

    if playing:
        c.text(14, 155, _("GRASZ TERAZ"), "semibold", 9.5, OK, tracking=1.2)
    else:
        when = fmt_when(g.last_played, now)
        c.text(14, 155, _("OSTATNIO GRANE") + (f" · {when.upper()}" if when else ""), "semibold", 9.5, DIM,
               tracking=1.2)
    c.text(14, 174, ellipsize(g.name, "bold", 15, 212), "bold", 15, FG)

    c.text(14, 193, _("2 TYGODNIE"), "semibold", 9, DIM, tracking=1.0)
    c.text(14, 211, fmt_hours(g.two_weeks_min), "bold", 15, FG)
    c.text(124, 193, _("ŁĄCZNIE"), "semibold", 9, DIM, tracking=1.0)
    c.text(124, 211, fmt_hours(g.forever_min), "bold", 15, FG)

    if err or now - data.fetched_at > stale_after:
        msg, col = footer_for(data.fetched_at, err, now, stale_after)
        draw_status(c, msg, col)
    elif data.library_count:
        draw_status(c, _("{games} · {hours} w bibliotece", games=games_pl(data.library_count),
                         hours=fmt_hours(data.library_minutes)), DIM)
    return c.finish()


# =============================================================================
#  Ekran
# =============================================================================
class SteamScreen(Screen):
    KEY = "steam"
    NAME = "Steam"
    DESCRIPTION = "Gra, w którą grasz teraz albo grałeś ostatnio, z okładką i godzinami."
    DEFAULTS = {"api_key": "", "profile": "", "update_seconds": 600, "status_seconds": 120}
    FIELDS = [
        Field("api_key", "Klucz Steam Web API", "password"),
        Field("profile", "Twój profil Steam (link)", help="Np. https://steamcommunity.com/id/twoja-nazwa/"),
        Field("update_seconds", "Odświeżanie godzin (sekundy)", "int", minimum=300, maximum=86400, advanced=True),
    ]
    HELP = ("1. Wejdź na stronę klucza API (przycisk niżej), zaloguj się, jako domenę wpisz np. localhost.\n"
            "2. Skopiuj klucz i link do swojego profilu Steam do pól powyżej.\n"
            "3. W Steamie: Edytuj profil → Ustawienia prywatności → Szczegóły gier: Publiczne.\n"
            "Okładki gier są brane z folderu Steama albo pobierane ze sklepu.")
    LINKS = [("Zdobądź klucz Steam API", "https://steamcommunity.com/dev/apikey")]

    def __init__(self, cfg: Optional[dict] = None):
        super().__init__(cfg)
        self.client = SteamClient(self.cfg.get("api_key", ""), self.cfg.get("profile", ""))
        self.covers = Covers(Path(self.cfg.get("cache_dir") or cache_dir()))
        self.library_every = max(120, int(self.cfg.get("update_seconds") or 600))
        self.status_every = max(60, int(self.cfg.get("status_seconds") or 120))
        self.data: Optional[SteamData] = None
        self.next_library = 0.0
        self.next_status = 0.0
        self.configured = bool(self.client.key and self.client.profile)
        if not self.configured:
            self.error = ScreenError(_("Steam nieskonfigurowany"), _("Wpisz klucz API i profil w ustawieniach"))

    @classmethod
    def missing(cls, cfg: dict) -> Optional[str]:
        cfg = cfg or {}
        if not cfg.get("api_key"):
            return "Wpisz klucz Steam API"
        if not cfg.get("profile"):
            return "Wpisz link do profilu Steam"
        return None

    def update(self):
        if not self.configured:
            return
        now = time.time()
        if now < self.next_library and now < self.next_status:
            return
        try:
            if now >= self.next_library or self.data is None:
                owned = self.client.owned()
                recent = self.client.recent()
                if owned is None and not recent:
                    raise ScreenError(_("Profil prywatny"),
                                      _("Steam: Edytuj profil → Prywatność → Szczegóły gier: Publiczne"))
                fresh = build_library(owned, recent)
                if self.data:  # zachowaj status gracza do czasu następnego odczytu
                    fresh.persona, fresh.state = self.data.persona, self.data.state
                    fresh.playing_appid, fresh.playing_name = self.data.playing_appid, self.data.playing_name
                self.data = fresh
                self.next_library = now + self.library_every
                self.next_status = 0.0
            if time.time() >= self.next_status:
                p = self.client.player()
                self.data.persona = p.get("personaname", "")
                self.data.state = int(p.get("personastate") or 0)
                gid = p.get("gameid")
                self.data.playing_appid = int(gid) if gid and str(gid).isdigit() and int(gid) < 2 ** 32 else None
                self.data.playing_name = p.get("gameextrainfo")
                self.data.fetched_at = utcnow()
                self.next_status = time.time() + self.status_every
            self.error = None
            log.info("Steam: %s", self.summary())
        except ScreenError as e:
            self.error = e
            log.warning("Steam: %s", e)
            wait = e.retry_after or (300 if e.status not in (401, 403) else 1800)
            self.next_library = max(self.next_library, now + wait)
            self.next_status = max(self.next_status, now + wait)
        except Exception as e:  # noqa: BLE001
            self.error = ScreenError(_("Błąd Steam"), str(e)[:60])
            log.exception("Steam: nieoczekiwany błąd")
            self.next_library = self.next_status = now + 300

    def render(self, now: datetime):
        return render_steam(self.data, self.error, self.covers, now,
                            stale_after=timedelta(seconds=max(2400, 3 * self.library_every)))

    def summary(self) -> str:
        d = self.data
        if not d:
            return _("brak danych ({err})", err=self.error) if self.error else _("brak danych")
        g = d.hero()
        state = _("gra teraz") if (d.playing_appid or d.playing_name) else _(STATES.get(d.state, "?")).lower()
        if not g:
            return f"{d.persona} ({state}), " + _("brak gier")
        return f"{d.persona} ({state}): {g.name} - " + _(
            "2 tyg. {a}, łącznie {b}; biblioteka: {c}", a=fmt_hours(g.two_weeks_min), b=fmt_hours(g.forever_min),
            c=games_pl(d.library_count))

    def demo_states(self, now: datetime) -> dict:
        games = {
            1145360: Game(1145360, "Hades", 2930, 312, now - timedelta(hours=3)),
            413150: Game(413150, "Stardew Valley", 9120, 95, now - timedelta(days=4)),
            1086940: Game(1086940, "Baldur's Gate 3", 20460, 0, now - timedelta(days=19)),
        }
        playing = SteamData("Gracz", 1, 1145360, "Hades", games[1145360], games, 164, 128_400, now)
        recent = SteamData("Gracz", 3, None, None, games[1145360], games, 164, 128_400, now)
        recent2 = SteamData("Gracz", 0, None, None, games[413150], games, 164, 128_400,
                            now - timedelta(hours=2))
        return {
            "gra-teraz": render_steam(playing, None, None, now),
            "ostatnio": render_steam(recent, None, None, now),
            "brak-internetu": render_steam(recent2, ScreenError(_("Brak internetu")), None, now),
            "prywatny": render_steam(None, ScreenError(
                _("Profil prywatny"), _("Steam: Edytuj profil → Prywatność → Szczegóły gier: Publiczne")), None, now),
        }
