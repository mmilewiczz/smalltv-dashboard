# -*- coding: utf-8 -*-
"""Ekran: limity subskrypcji Claude (sesja 5h, tydzień), dane z logowania Claude Code."""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional, Tuple

from .. import i18n
from ..i18n import _
from ..core import (DIM, FAINT, Canvas, Field, Screen, ScreenError, draw_bar_row, draw_gauge, draw_header,
                    draw_message, draw_status, footer_for, log, utcnow)

UsageError = ScreenError  # zgodność wstecz

ACCENT = (217, 119, 87)

# --- Anthropic (nieoficjalne endpointy używane przez Claude Code) -------------
USAGE_URL = os.environ.get("CLAUDE_SMALLTV_USAGE_URL", "https://api.anthropic.com/api/oauth/usage")
TOKEN_URLS = [u.strip() for u in os.environ.get("CLAUDE_SMALLTV_TOKEN_URL", "").split(",") if u.strip()] or [
    "https://platform.claude.com/v1/oauth/token",
    "https://console.anthropic.com/v1/oauth/token",
]
CLIENT_ID = "9d1c250a-e61b-44d9-88ed-5944d1962f5e"  # publiczny identyfikator aplikacji Claude Code
OAUTH_BETA = "oauth-2025-04-20"


_UA: Optional[str] = None


def user_agent() -> str:
    """User-Agent w stylu Claude Code (część endpointów go sprawdza)."""
    global _UA
    if _UA:
        return _UA
    ver = None
    exe = shutil.which("claude")
    if not exe:  # instalator natywny kładzie claude do ~/.local/bin, które bywa poza PATH
        cand = Path.home() / ".local" / "bin" / ("claude.exe" if os.name == "nt" else "claude")
        exe = str(cand) if cand.is_file() else None
    if exe:
        try:
            kw = {"creationflags": 0x08000000} if os.name == "nt" else {}  # bez okna konsoli
            out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=15, **kw)
            tok = (out.stdout or "").strip().split()
            if tok and tok[0][:1].isdigit():
                ver = tok[0]
        except Exception:  # noqa: BLE001
            pass
    _UA = f"claude-code/{ver or '2.0.0'}"
    return _UA


def _retry_after(headers) -> Optional[float]:
    try:
        v = headers.get("retry-after") if headers else None
        return float(v) if v else None
    except (TypeError, ValueError):
        return None


class Credentials:
    def __init__(self, config_dir: str = "", auto_refresh: bool = True):
        base = config_dir or os.environ.get("CLAUDE_CONFIG_DIR") or str(Path.home() / ".claude")
        self.base = Path(base).expanduser()
        self.auto_refresh = auto_refresh
        self.refresh_fails = 0          # kolejne odmowy serwera (HTTP 429) przy odświeżaniu
        self.refresh_blocked_until = 0.0
        self.source: Optional[str] = None
        self.path: Optional[Path] = None

    def _find_file(self) -> Optional[Path]:
        for name in (".credentials.json", "credentials.json"):
            p = self.base / name
            if p.is_file():
                return p
        return None

    @staticmethod
    def _read_keychain() -> Optional[dict]:
        if sys.platform != "darwin":
            return None
        try:
            out = subprocess.run(["security", "find-generic-password", "-s", "Claude Code-credentials", "-w"],
                                 capture_output=True, text=True, timeout=10)
            if out.returncode == 0 and out.stdout.strip():
                return json.loads(out.stdout.strip())
        except Exception:  # noqa: BLE001
            pass
        return None

    def load(self) -> dict:
        p = self._find_file()
        if p:
            self.source, self.path = "file", p
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        data = self._read_keychain()
        if data:
            self.source, self.path = "keychain", None
            return data
        raise ScreenError(_("Brak logowania"), _("Zainstaluj Claude Code i zaloguj się: claude, potem /login"))

    def oauth(self) -> Tuple[dict, dict]:
        data = self.load()
        o = data.get("claudeAiOauth") or {}
        if not o.get("accessToken"):
            raise ScreenError(_("Brak logowania"), _("W Claude Code wpisz /login (konto claude.ai)"))
        return data, o

    @staticmethod
    def _expired(o: dict, margin_ms: int = 60_000) -> bool:
        exp = o.get("expiresAt")
        if not exp:
            return False
        return time.time() * 1000 > float(exp) - margin_ms

    def access_token(self) -> Tuple[str, dict]:
        _u, o = self.oauth()
        if self._expired(o):
            o = self.refresh(used_token=o.get("accessToken"))
        return o["accessToken"], o

    def refresh(self, used_token: Optional[str] = None) -> dict:
        """Odświeża token tak jak Claude Code i zapisuje go z powrotem do pliku,
        żeby sam Claude Code dalej działał (refresh token bywa jednorazowy)."""
        data, o = self.oauth()
        if o.get("accessToken") != used_token and not self._expired(o):
            return o  # ktoś (Claude Code) już odświeżył
        if not self.auto_refresh or self.source != "file" or not o.get("refreshToken"):
            raise ScreenError(_("Sesja wygasła"), _("Uruchom Claude Code (claude), żeby odświeżyć logowanie"))
        wait = self.refresh_blocked_until - time.time()
        if wait > 0:  # serwer kazał poczekać - nie dobijamy się (Claude Code sam odświeży, gdy go uruchomisz)
            raise ScreenError(_("Logowanie wygasło"), _("Uruchom claude - odświeży logowanie"), status=429,
                              retry_after=min(wait, 600))
        limited = None

        payload = {"grant_type": "refresh_token", "refresh_token": o["refreshToken"], "client_id": CLIENT_ID}
        for url in TOKEN_URLS:
            for mode in ("json", "form"):
                if mode == "json":
                    body, ctype = json.dumps(payload).encode(), "application/json"
                else:
                    body, ctype = urllib.parse.urlencode(payload).encode(), "application/x-www-form-urlencoded"
                req = urllib.request.Request(url, data=body, method="POST", headers={
                    "Content-Type": ctype, "Accept": "application/json",
                    "anthropic-beta": OAUTH_BETA, "User-Agent": user_agent()})
                try:
                    with urllib.request.urlopen(req, timeout=20) as r:
                        resp = json.loads(r.read().decode("utf-8"))
                except urllib.error.HTTPError as e:
                    detail = e.read()[:300].decode("utf-8", "replace")
                    log.warning("Odświeżanie logowania: HTTP %s z %s (%s): %s", e.code, url, mode, detail)
                    if e.code == 429:
                        limited = _retry_after(e.headers) or 0
                        break  # spróbuj drugiego adresu, potem odczekaj
                    if "invalid_grant" in detail:
                        _u, o2 = self.oauth()  # może Claude Code właśnie wymienił token
                        if o2.get("accessToken") != o.get("accessToken") and not self._expired(o2):
                            return o2
                        raise ScreenError(_("Sesja wygasła"), _("Uruchom claude i zaloguj się ponownie (/login)"))
                    continue
                except (urllib.error.URLError, OSError) as e:
                    log.warning("Odświeżanie logowania: %s: %s", url, e)
                    break  # host nieosiągalny -> następny adres
                if not resp.get("access_token"):
                    continue
                self.refresh_fails, self.refresh_blocked_until = 0, 0.0
                return self._store(data, o, resp)
        if limited is not None:
            # odmowa „za często”: odczekaj coraz dłużej (5, 10, 20, 40 min, potem co godzinę)
            self.refresh_fails += 1
            block = max(limited, min(3600, 300 * 2 ** (self.refresh_fails - 1)))
            self.refresh_blocked_until = time.time() + block
            log.warning("Odświeżanie logowania: serwer odmawia (za często) - następna próba za %d min", block // 60)
            raise ScreenError(_("Logowanie wygasło"), _("Uruchom claude - odświeży logowanie"), status=429,
                              retry_after=min(block, 600))
        raise ScreenError(_("Nie odświeżono logowania"), _("Uruchom claude, żeby zalogować się ponownie"))

    def _store(self, data: dict, o: dict, resp: dict) -> dict:
        new = dict(o)
        new["accessToken"] = resp["access_token"]
        if resp.get("refresh_token"):
            new["refreshToken"] = resp["refresh_token"]
        if resp.get("expires_in") is not None:
            new["expiresAt"] = int(time.time() * 1000 + float(resp["expires_in"]) * 1000)
        if isinstance(resp.get("scope"), str) and resp["scope"].strip():
            new["scopes"] = resp["scope"].split()
        data["claudeAiOauth"] = new
        assert self.path is not None
        tmp = self.path.with_name(f"{self.path.name}.tmp-{os.getpid()}")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        try:
            os.chmod(tmp, os.stat(self.path).st_mode & 0o777)
        except OSError:
            pass
        os.replace(tmp, self.path)
        log.info("Odświeżono logowanie Claude Code (ważne do %s)",
                 datetime.fromtimestamp(new.get("expiresAt", 0) / 1000).strftime("%H:%M"))
        return new


# =============================================================================
#  Dane o zużyciu
# =============================================================================
LABELS = {
    "five_hour": "SESJA 5H",
    "seven_day": "TYDZIEŃ",
    "seven_day_opus": "Opus",
    "seven_day_sonnet": "Sonnet",
    "seven_day_oauth_apps": "Aplikacje",
    "seven_day_cowork": "Cowork",
    "extra_usage": "Dodatkowe",
}


@dataclass
class Window:
    key: str
    label: str
    util: Optional[float]
    resets_at: Optional[datetime]
    length: timedelta

    def elapsed_fraction(self, now: datetime) -> Optional[float]:
        if not self.resets_at:
            return None
        start = self.resets_at - self.length
        frac = (now - start) / self.length
        return max(0.0, min(1.0, frac))


@dataclass
class Snapshot:
    session: Optional[Window]
    week: Optional[Window]
    extras: List[Window] = field(default_factory=list)
    plan: Optional[str] = None
    fetched_at: datetime = field(default_factory=utcnow)


def parse_time(v) -> Optional[datetime]:
    if v in (None, "", 0):
        return None
    try:
        if isinstance(v, (int, float)):
            ts = float(v)
            if ts > 1e10:
                ts /= 1000.0
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        s = str(v).strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        if "." in s:  # przytnij ułamki sekund do 6 cyfr (zgodność ze starszym Pythonem)
            head, _u, rest = s.partition(".")
            digits = "".join(ch for ch in rest if ch.isdigit())
            tz = rest[len(digits):]
            s = f"{head}.{digits[:6].ljust(6, '0')}{tz}"
        d = datetime.fromisoformat(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


def parse_usage(raw: dict, plan: Optional[str] = None) -> Snapshot:
    data = raw.get("usage") if isinstance(raw.get("usage"), dict) else raw
    session = week = None
    extras: List[Window] = []
    for key, val in data.items():
        if not isinstance(val, dict) or "utilization" not in val:
            continue
        util = val.get("utilization")
        util = float(util) if isinstance(util, (int, float)) else None
        if key == "five_hour":
            length = timedelta(hours=5)
        elif key.startswith("seven_day"):
            length = timedelta(days=7)
        else:
            continue
        label = LABELS.get(key) or key.replace("seven_day_", "").replace("_", " ").capitalize()
        w = Window(key, label, util, parse_time(val.get("resets_at")), length)
        if key == "five_hour":
            session = w
        elif key == "seven_day":
            week = w
        elif util is not None:
            extras.append(w)

    extra = data.get("extra_usage")
    if isinstance(extra, dict) and extra.get("is_enabled") and isinstance(extra.get("utilization"), (int, float)):
        extras.append(Window("extra_usage", LABELS["extra_usage"], float(extra["utilization"]), None, timedelta(days=30)))

    extras.sort(key=lambda w: w.util or 0, reverse=True)
    return Snapshot(session, week, extras[:2], plan)


def fetch_usage(token: str) -> dict:
    req = urllib.request.Request(USAGE_URL, headers={
        "Authorization": f"Bearer {token}",
        "anthropic-beta": OAUTH_BETA,
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": user_agent(),
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read()[:400].decode("utf-8", "replace")
        log.debug("API %s: %s", e.code, body)
        if e.code == 401:
            raise ScreenError(_("Sesja wygasła"), _("Uruchom claude i zaloguj się (/login)"), status=401)
        if e.code == 403:
            if "user:profile" in body:
                raise ScreenError(_("Zły typ logowania"), _("Zaloguj się przez /login, nie setup-token"), status=403)
            raise ScreenError(_("Brak dostępu"), _("Czy konto ma plan Pro/Max?"), status=403)
        if e.code == 429:
            raise ScreenError(_("Za często"), _("Odczekam chwilę"), status=429, retry_after=_retry_after(e.headers) or 300)
        raise ScreenError(_("Błąd API {code}", code=e.code), _("Spróbuję ponownie za chwilę"), status=e.code)
    except (urllib.error.URLError, socket.timeout, OSError) as e:
        raise ScreenError(_("Brak internetu"), str(getattr(e, "reason", e))[:60])
    except json.JSONDecodeError:
        raise ScreenError(_("Dziwna odpowiedź API"), _("Spróbuję ponownie za chwilę"))


def get_snapshot(creds: Credentials) -> Snapshot:
    token, o = creds.access_token()
    try:
        raw = fetch_usage(token)
    except ScreenError as e:
        if e.status == 401 and creds.auto_refresh and creds.source == "file":
            o = creds.refresh(used_token=token)
            raw = fetch_usage(o["accessToken"])
        else:
            raise
    return parse_usage(raw, plan=o.get("subscriptionType"))


# =============================================================================
#  Rysowanie
# =============================================================================
def fmt_reset(w: Optional[Window], now: datetime) -> str:
    if not w:
        return "—"
    if not w.resets_at:
        return _("nieaktywna") if w.key == "five_hour" else "—"
    local = w.resets_at.astimezone()
    if local - now.astimezone() <= timedelta(hours=20):
        return _("do {t}", t=f"{local:%H:%M}")
    return f"{i18n.day_short(local.weekday())} {local:%H:%M}"


def _gauge(c: Canvas, cx, cy, r, width, w: Optional[Window], title: str, now: datetime):
    util = w.util if w else None
    if w and w.key == "five_hour" and not w.resets_at and not util:
        util = 0.0
    frac = w.elapsed_fraction(now) if w else None
    if frac is not None:
        frac = round(frac * 50) / 50  # co 2%, żeby obrazek nie zmieniał się co minutę
    draw_gauge(c, cx, cy, r, width, util, title, fmt_reset(w, now), tick_frac=frac)


def render_claude(snap: Optional[Snapshot], err: Optional[ScreenError], now: Optional[datetime] = None, *,
                  stale_after: timedelta = timedelta(minutes=10), stamp_minutes: int = 10):
    now = now or utcnow()
    c = Canvas()
    draw_header(c, "CLAUDE", ACCENT, snap.plan if snap else None)
    if not snap:
        e = err or ScreenError(_("Łączenie…"), "")
        draw_message(c, e.title, e.hint, is_error=bool(err))
        draw_status(c, now.astimezone().strftime("%H:%M"), DIM if not err else (240, 92, 78))
        return c.finish()

    rows = snap.extras
    cy, r, width = (100, 42, 9) if rows else (112, 45, 10)
    _gauge(c, 63, cy, r, width, snap.session, _("SESJA 5H"), now)
    _gauge(c, 177, cy, r, width, snap.week, _("TYDZIEŃ"), now)
    if rows:
        c.line(14, 163, 226, 163, FAINT, width=1)
        for i, w in enumerate(rows[:2]):
            draw_bar_row(c, 183 + i * 20, _(w.label), w.util, f"{(w.util or 0):.0f}%")
    msg, col = footer_for(snap.fetched_at, err, now, stale_after, stamp_minutes)
    draw_status(c, msg, col)
    return c.finish()


# =============================================================================
#  Ekran
# =============================================================================
class ClaudeScreen(Screen):
    KEY = "claude"
    NAME = "Claude"
    DESCRIPTION = "Zużycie limitów subskrypcji Claude: sesja 5-godzinna i limit tygodniowy."
    DEFAULTS = {"poll_seconds": 120, "auto_refresh_token": True, "claude_config_dir": "", "stamp_minutes": 10}
    FIELDS = [
        Field("poll_seconds", "Odświeżanie (sekundy)", "int", minimum=60, maximum=3600),
        Field("auto_refresh_token", "Sam odświeżaj wygasłe logowanie Claude Code", "bool",
              help="Wyłącz, jeśli wolisz, żeby aplikacja nie zapisywała odświeżonego tokenu."),
        Field("claude_config_dir", "Folder logowania Claude Code (puste = domyślny)", "text", advanced=True),
    ]
    HELP = ("Potrzebny jest Claude Code zalogowany Twoim kontem claude.ai (Pro lub Max).\n"
            "1. Otwórz PowerShell i wpisz:  irm https://claude.ai/install.ps1 | iex\n"
            "2. Uruchom  claude  i zaloguj się kontem claude.ai (nie kluczem API), potem wpisz /exit.\n"
            "Claude Code nie musi być włączony - aplikacja korzysta tylko z zapisanego logowania.")
    LINKS = [("Instrukcja instalacji Claude Code", "https://code.claude.com/docs/en/setup")]

    def __init__(self, cfg: Optional[dict] = None):
        super().__init__(cfg)
        cfg = self.cfg
        self.creds = Credentials(cfg.get("claude_config_dir") or "", bool(cfg.get("auto_refresh_token", True)))
        self.poll = max(30, int(cfg.get("poll_seconds") or 120))
        self.stamp_minutes = int(cfg.get("stamp_minutes") or 10)
        self.snapshot: Optional[Snapshot] = None
        self.error: Optional[ScreenError] = None
        self.next_fetch = 0.0

    @classmethod
    def missing(cls, cfg: dict) -> Optional[str]:
        c = Credentials((cfg or {}).get("claude_config_dir") or "")
        if c._find_file() or sys.platform == "darwin":
            return None
        return "Brak logowania Claude Code na tym komputerze"

    def update(self):
        if time.time() < self.next_fetch:
            return
        try:
            self.snapshot = get_snapshot(self.creds)
            self.error = None
            log.info("Claude: %s", self.summary())
        except ScreenError as e:
            self.error = e
            log.warning("Claude: nie pobrano zużycia: %s", e)
        except Exception as e:  # noqa: BLE001
            self.error = ScreenError(_("Błąd"), str(e)[:80])
            log.exception("Claude: nieoczekiwany błąd")
        delay = self.poll
        if self.error and self.error.retry_after:
            delay = max(delay, self.error.retry_after)
        self.next_fetch = time.time() + delay

    def render(self, now: datetime):
        return render_claude(self.snapshot, self.error, now,
                             stale_after=timedelta(seconds=max(600, 3 * self.poll)),
                             stamp_minutes=self.stamp_minutes)

    def summary(self) -> str:
        s = self.snapshot
        if not s:
            return _("brak danych ({err})", err=self.error) if self.error else _("brak danych")
        f = lambda v: "—" if v is None else f"{v:.0f}%"  # noqa: E731
        now = utcnow()
        parts = [_("sesja {v} ({r})", v=f(s.session.util if s.session else None), r=fmt_reset(s.session, now)),
                 _("tydzień {v} ({r})", v=f(s.week.util if s.week else None), r=fmt_reset(s.week, now))]
        parts += [f"{_(w.label)} {f(w.util)}" for w in s.extras]
        return _("plan {p}", p=s.plan or "?") + ": " + ", ".join(parts)

    def demo_states(self, now: datetime) -> dict:
        def win(key, util, reset_in, length):
            return Window(key, LABELS.get(key, key), util, now + reset_in if reset_in is not None else None, length)

        h5, d7 = timedelta(hours=5), timedelta(days=7)
        fresh = now - timedelta(minutes=1)
        states = {
            "spokojnie": (Snapshot(win("five_hour", 23, timedelta(hours=3, minutes=12), h5),
                                   win("seven_day", 41, timedelta(days=3, hours=4), d7), [], "max", fresh), None),
            "intensywnie": (Snapshot(win("five_hour", 78, timedelta(minutes=48), h5),
                                     win("seven_day", 92, timedelta(hours=14), d7),
                                     [win("seven_day_opus", 64, timedelta(days=2), d7),
                                      Window("extra_usage", LABELS["extra_usage"], 12, None, timedelta(days=30))], "max",
                                     fresh), None),
            "nowa-sesja": (Snapshot(win("five_hour", 0, None, h5), win("seven_day", 7, timedelta(days=6, hours=2), d7),
                                    [], "pro", fresh), None),
            "brak-internetu": (Snapshot(win("five_hour", 35, timedelta(hours=2), h5),
                                        win("seven_day", 58, timedelta(days=1, hours=5), d7), [], "max",
                                        now - timedelta(minutes=25)), ScreenError(_("Brak internetu"), "")),
            "brak-logowania": (None, ScreenError(_("Brak logowania"),
                                                 _("Zainstaluj Claude Code i zaloguj się: claude, potem /login"))),
        }
        return {k: render_claude(s, e, now) for k, (s, e) in states.items()}
