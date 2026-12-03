# -*- coding: utf-8 -*-
"""Wspólne elementy: rysowanie 240x240, komunikacja z GeekMagic SmallTV, wyszukiwanie w sieci, baza ekranów."""
from __future__ import annotations

import http.client
import io
import json
import logging
import math
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, List, Optional, Tuple

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    import sys
    sys.stderr.write("Brak biblioteki Pillow. Zainstaluj ją:  py -m pip install pillow\n")
    sys.exit(2)

from . import __version__
from . import i18n
from .i18n import _

ASSET_DIR = Path(__file__).resolve().parent / "assets"
log = logging.getLogger("smalltv")


class DeviceError(Exception):
    pass


class FileRejected(DeviceError):
    """Ekran działa, ale nie przyjął pliku (np. brak miejsca) - nie szukamy go od nowa w sieci."""


class ScreenError(Exception):
    """Błąd z krótkim komunikatem, który da się pokazać na ekranie."""

    def __init__(self, title: str, hint: str = "", *, status: Optional[int] = None,
                 retry_after: Optional[float] = None):
        super().__init__(f"{title} - {hint}" if hint else title)
        self.title = title
        self.hint = hint
        self.status = status
        self.retry_after = retry_after


# =============================================================================
#  Rysowanie
# =============================================================================
W = H = 240
S = 3  # rysujemy w 3x i zmniejszamy -> gładkie łuki i tekst

BG = (7, 7, 9)
FG = (242, 239, 232)
DIM = (130, 127, 120)
FAINT = (40, 39, 44)
OUTLINE = (70, 68, 74)
OK = (88, 196, 145)
WARN = (243, 172, 66)
CRIT = (240, 92, 78)

_FONT_FILES = {
    "bold": ["fonts/Inter-Bold.otf", "C:/Windows/Fonts/segoeuib.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/Library/Fonts/Arial Bold.ttf"],
    "semibold": ["fonts/Inter-SemiBold.otf", "C:/Windows/Fonts/seguisb.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/Library/Fonts/Arial Bold.ttf"],
    "medium": ["fonts/Inter-Medium.otf", "C:/Windows/Fonts/segoeui.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/Library/Fonts/Arial.ttf"],
}
# fonty z chińskimi znakami (Inter ich nie ma): (plik, indeks w .ttc)
_CJK_FILES = {
    "bold": [("C:/Windows/Fonts/msyhbd.ttc", 0), ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 2),
             ("/System/Library/Fonts/PingFang.ttc", 0)],
    "semibold": [("C:/Windows/Fonts/msyhbd.ttc", 0), ("/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc", 2),
                 ("/System/Library/Fonts/PingFang.ttc", 0)],
    "medium": [("C:/Windows/Fonts/msyh.ttc", 0), ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 2),
               ("/System/Library/Fonts/PingFang.ttc", 0)],
}
_font_cache: dict = {}


def font(weight: str, size: float, cjk: bool = False):
    key = (weight, size, cjk)
    if key in _font_cache:
        return _font_cache[key]
    px = max(1, int(round(size * S)))
    f = None
    if cjk:
        for path, idx in _CJK_FILES[weight]:
            if Path(path).is_file():
                try:
                    f = ImageFont.truetype(path, px, index=idx)
                    break
                except OSError:
                    continue
    for cand in ([] if f else _FONT_FILES[weight]):
        p = Path(cand)
        if not p.is_absolute():
            p = ASSET_DIR / p
        if p.is_file():
            try:
                f = ImageFont.truetype(str(p), px)
                break
            except OSError:
                continue
    if f is None:
        try:
            f = ImageFont.load_default(size=px)
        except TypeError:  # bardzo stary Pillow
            f = ImageFont.load_default()
    _font_cache[key] = f
    return f


def level_color(u: Optional[float], warn: float = 70, crit: float = 90):
    if u is None:
        return DIM
    if u >= crit:
        return CRIT
    if u >= warn:
        return WARN
    return OK


class Canvas:
    def __init__(self):
        self.img = Image.new("RGB", (W * S, H * S), BG)
        self.d = ImageDraw.Draw(self.img)

    def text(self, x, y, s, weight, size, fill, anchor="ls", tracking=0.0):
        f = font(weight, size, i18n.is_cjk(s))
        if not tracking:
            self.d.text((x * S, y * S), s, font=f, fill=fill, anchor=anchor)
            return
        total = self.text_width(s, weight, size, tracking)
        if anchor[0] == "m":
            x -= total / 2
        elif anchor[0] == "r":
            x -= total
        cx = x * S
        for ch in s:
            self.d.text((cx, y * S), ch, font=f, fill=fill, anchor="l" + anchor[1])
            cx += f.getlength(ch) + tracking * S

    @staticmethod
    def text_width(s, weight, size, tracking=0.0) -> float:
        f = font(weight, size, i18n.is_cjk(s))
        if not tracking:
            return f.getlength(s) / S
        return (sum(f.getlength(ch) for ch in s) + tracking * S * max(0, len(s) - 1)) / S

    def dot(self, x, y, r, fill):
        self.d.ellipse(((x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S), fill=fill)

    def arc(self, cx, cy, r, width, start, end, fill, round_caps=True):
        """Łuk po okręgu o promieniu r (środek linii); kąty jak w PIL: 0 = godz. 3, zgodnie z zegarem."""
        if end - start <= 0.01:
            return
        ro = r + width / 2
        box = ((cx - ro) * S, (cy - ro) * S, (cx + ro) * S, (cy + ro) * S)
        self.d.arc(box, start, end, fill=fill, width=int(round(width * S)))
        if round_caps:
            for a in (start, end):
                rad = math.radians(a)
                self.dot(cx + r * math.cos(rad), cy + r * math.sin(rad), width / 2, fill)

    def line(self, x1, y1, x2, y2, fill, width=1.0):
        self.d.line((x1 * S, y1 * S, x2 * S, y2 * S), fill=fill, width=max(1, int(round(width * S))))

    def rrect(self, x1, y1, x2, y2, r, fill=None, outline=None, width=1.0):
        self.d.rounded_rectangle((x1 * S, y1 * S, x2 * S, y2 * S), radius=r * S, fill=fill,
                                 outline=outline, width=max(1, int(round(width * S))))

    def paste_rounded(self, img: Image.Image, x1, y1, x2, y2, r):
        w, h = int(round((x2 - x1) * S)), int(round((y2 - y1) * S))
        im = cover_fit(img.convert("RGB"), w, h)
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=r * S, fill=255)
        self.img.paste(im, (int(round(x1 * S)), int(round(y1 * S))), mask)

    def finish(self) -> Image.Image:
        return self.img.resize((W, H), Image.LANCZOS)


def cover_fit(img: Image.Image, w: int, h: int) -> Image.Image:
    """Przeskaluj i przytnij do w x h z zachowaniem proporcji (jak CSS object-fit: cover)."""
    sw, sh = img.size
    scale = max(w / sw, h / sh)
    nw, nh = max(1, int(round(sw * scale))), max(1, int(round(sh * scale)))
    im = img.resize((nw, nh), Image.LANCZOS)
    left, top = (nw - w) // 2, (nh - h) // 2
    return im.crop((left, top, left + w, top + h))


def wrap(text: str, weight: str, size: float, max_w: float) -> List[str]:
    if i18n.is_cjk(text):  # chiński nie ma spacji - łamiemy po znakach, ale liczb i słów łacińskich nie dzielimy
        lines, cur = [], ""
        for tok in re.findall(r"[0-9A-Za-z.,:%/+\-]+|\s+|.", text):
            if tok.isspace() and not cur:
                continue
            if Canvas.text_width(cur + tok, weight, size) <= max_w or not cur:
                cur += tok
            elif tok[0] in "，。！？、；：）》」』”" and len(tok) == 1:  # interpunkcja nie zaczyna wiersza
                cur += tok
            else:
                lines.append(cur.rstrip())
                cur = tok.strip()
        if cur:
            lines.append(cur)
        return lines
    words, lines, cur = text.split(), [], ""
    for wd in words:
        trial = f"{cur} {wd}".strip()
        if Canvas.text_width(trial, weight, size) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def ellipsize(text: str, weight: str, size: float, max_w: float) -> str:
    if Canvas.text_width(text, weight, size) <= max_w:
        return text
    while text and Canvas.text_width(text + "…", weight, size) > max_w:
        text = text[:-1]
    return text.rstrip() + "…"


def fmt_num(v: float, decimals: int = 1) -> str:
    return i18n.fmt_num(v, decimals)


def draw_header(c: Canvas, title: str, accent, badge: Optional[str] = None, badge_color=DIM):
    c.text(14, 25, title, "bold", 13, accent, tracking=2.2)
    if badge:
        p = badge.upper()[:12]
        tw = Canvas.text_width(p, "semibold", 9.5, tracking=0.8)
        x2 = 226
        c.rrect(x2 - tw - 12, 13, x2, 29, 8, outline=OUTLINE if badge_color == DIM else badge_color, width=1.2)
        c.text(x2 - 6, 24.6, p, "semibold", 9.5, badge_color, anchor="rs", tracking=0.8)


def draw_gauge(c: Canvas, cx, cy, r, width, value: Optional[float], title: str, bottom: str,
               bottom_color=DIM, tick_frac: Optional[float] = None, color=None, unit: str = "%",
               full: float = 100.0):
    """Łuk 270° z wartością w środku (domyślnie %) i krótkim tekstem w przerwie u dołu."""
    c.text(cx, cy - r - width / 2 - 8, title, "semibold", 10.5, DIM, anchor="ms", tracking=1.4)
    c.arc(cx, cy, r, width, 135, 405, FAINT)
    col = color or level_color(value)
    if value is not None and value > 0:
        c.arc(cx, cy, r, width, 135, 135 + 270 * min(value, full) / full, col)
    if tick_frac is not None:
        a = math.radians(135 + 270 * max(0.0, min(1.0, tick_frac)))
        r1, r2 = r - width / 2 - 2.5, r + width / 2 + 2.5
        c.line(cx + r1 * math.cos(a), cy + r1 * math.sin(a), cx + r2 * math.cos(a), cy + r2 * math.sin(a),
               FG, width=1.8)
    num = "—" if value is None else f"{value:.0f}"
    nw = Canvas.text_width(num, "bold", 30)
    pw = Canvas.text_width(unit, "semibold", 13) if value is not None and unit else 0
    x0 = cx - (nw + pw + (1 if pw else 0)) / 2
    c.text(x0, cy + 10, num, "bold", 30, FG if value is not None else DIM, anchor="ls")
    if value is not None and unit:
        c.text(x0 + nw + 1, cy + 10, unit, "semibold", 13, DIM, anchor="ls")
    c.text(cx, cy + r + 4, bottom, "medium", 11, bottom_color, anchor="ms")


def draw_bar_row(c: Canvas, y, label: str, pct: Optional[float], right: str, detail: str = "",
                 bar_x1: float = 92, color=None):
    c.text(14, y, label, "medium", 11.5, FG)
    if detail:
        c.text(14 + Canvas.text_width(label, "medium", 11.5) + 6, y, detail, "medium", 10.5, DIM)
    x2 = 190
    c.rrect(bar_x1, y - 7.5, x2, y - 2.5, 2.5, fill=FAINT)
    u = max(0.0, min(100.0, pct or 0.0))
    if u > 0:
        c.rrect(bar_x1, y - 7.5, bar_x1 + max(5, (x2 - bar_x1) * u / 100), y - 2.5, 2.5,
                fill=color or level_color(pct))
    c.text(226, y, right, "semibold", 11.5, FG, anchor="rs")


def draw_status(c: Canvas, msg: str, col, y: float = 229):
    """Stopka: kolorowa kropka + krótki tekst na środku."""
    msg_w = Canvas.text_width(msg, "medium", 10)
    x = W / 2 - (msg_w + 9) / 2
    c.dot(x + 3, y - 3.4, 2.6, col)
    c.text(x + 9, y, msg, "medium", 10, DIM if col == OK else col, anchor="ls")


def footer_for(fetched_at: Optional[datetime], err: Optional[ScreenError], now: datetime,
               stale_after: timedelta, stamp_minutes: int = 1) -> Tuple[str, tuple]:
    if fetched_at:
        t = fetched_at.astimezone()
        q = max(1, int(stamp_minutes))
        t = t.replace(minute=(t.minute // q) * q, second=0, microsecond=0)
        stamp = f"{t:%H:%M}"
        stale = now - fetched_at > stale_after
    else:
        stamp, stale = "", False
    if err and fetched_at:
        return _("{err} · dane z {t}", err=err.title.lower(), t=stamp), (CRIT if stale else WARN)
    if stale:
        return _("nieaktualne · dane z {t}", t=stamp), WARN
    if fetched_at:
        return _("akt. {t}", t=stamp), OK
    return now.astimezone().strftime("%H:%M"), CRIT


def draw_message(c: Canvas, title: str, hint: str, is_error: bool = True):
    """Pełnoekranowy komunikat (brak danych / konfiguracji)."""
    c.arc(120, 92, 26, 6, 135, 405, FAINT)
    c.text(120, 103, "!" if is_error else "…", "bold", 30, CRIT if is_error else DIM, anchor="ms")
    c.text(120, 150, ellipsize(title, "bold", 17, 212), "bold", 17, FG, anchor="ms")
    for i, ln in enumerate(wrap(hint, "medium", 11.5, 205)[:3]):
        c.text(120, 172 + i * 16, ln, "medium", 11.5, DIM, anchor="ms")


def to_jpeg(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    # baseline (nie progresywny) i 4:4:4 - dekoder JPEG w ESP32 lubi proste pliki, a tekst jest ostrzejszy
    img.save(buf, "JPEG", quality=92, subsampling=0, progressive=False, optimize=False)
    return buf.getvalue()


# =============================================================================
#  HTTP pomocniczo
# =============================================================================
_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


UA = f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) SmallTV-Dashboard/{__version__}"


def http_json(url: str, *, timeout: float = 15, headers: Optional[dict] = None, local: bool = False):
    """GET -> JSON. local=True omija proxy (adresy w sieci lokalnej / localhost)."""
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": UA, **(headers or {})})
    opener = _NO_PROXY if local else urllib.request.build_opener()
    with opener.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def http_bytes(url: str, *, timeout: float = 15, max_bytes: int = 5_000_000, headers: Optional[dict] = None) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(max_bytes)


# =============================================================================
#  GeekMagic SmallTV (fabryczny firmware, HTTP w sieci lokalnej)
# =============================================================================
class SmallTV:
    def __init__(self, host: str, prefix: str = "/image//", timeout: float = 8.0):
        host = host.strip()
        for pre in ("http://", "https://"):
            if host.startswith(pre):
                host = host[len(pre):]
        host = host.strip("/")
        if ":" in host:
            h, p = host.rsplit(":", 1)
            self.host, self.port = h, int(p)
        else:
            self.host, self.port = host, 80
        self.prefix = prefix
        self.timeout = timeout

    @property
    def address(self) -> str:
        return self.host if self.port == 80 else f"{self.host}:{self.port}"

    @property
    def base(self) -> str:
        return f"http://{self.address}"

    def get(self, path: str, timeout: Optional[float] = None) -> Tuple[int, str]:
        req = urllib.request.Request(self.base + path, headers={"User-Agent": f"smalltv-dashboard/{__version__}"})
        try:
            with _NO_PROXY.open(req, timeout=timeout or self.timeout) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")
        except (urllib.error.URLError, socket.timeout, OSError, http.client.HTTPException) as e:
            raise DeviceError(_("Nie mogę połączyć się z {addr}: {err}", addr=self.base, err=getattr(e, 'reason', e))) from e

    def detect(self) -> str:
        """Zwraca 'pro', 'ultra' albo 'unknown'."""
        code, body = self.get("/v.json")
        if code == 200 and "PRO" in body.upper():
            return "pro"
        try:
            code_pro, _u = self.get("/.sys/app.json")
            if code_pro == 200:
                return "pro"
        except DeviceError:
            pass
        if code == 200 and "ULTRA" in body.upper():
            return "ultra"
        return "unknown"

    def set_theme(self, n: int):
        self.get(f"/set?theme={int(n)}")

    def _q(self, name: str) -> str:
        return urllib.parse.quote(self.prefix + name, safe="/")

    def list_images(self) -> Optional[str]:
        try:
            code, body = self.get("/filelist?dir=" + urllib.parse.quote("/image/", safe="/"))
        except DeviceError:
            return None
        return body if code == 200 else None

    def upload(self, name: str, data: bytes):
        boundary = "----smalltvdashboard" + uuid.uuid4().hex
        head = (f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="file"; filename="{name}"\r\n'
                f"Content-Type: {'image/gif' if name.lower().endswith('.gif') else 'image/jpeg'}\r\n\r\n").encode()
        body = head + data + f"\r\n--{boundary}--\r\n".encode()
        conn = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout * 3)
        status, text = None, ""
        try:
            conn.putrequest("POST", "/doUpload?dir=" + urllib.parse.quote("/image/", safe="/"))
            conn.putheader("Content-Type", f"multipart/form-data; boundary={boundary}")
            conn.putheader("Content-Length", str(len(body)))
            conn.putheader("User-Agent", f"smalltv-dashboard/{__version__}")
            conn.endheaders()
            conn.send(body)
            try:
                resp = conn.getresponse()
                status = resp.status
                text = resp.read(200).decode("utf-8", "replace").strip()
            except (http.client.HTTPException, ConnectionError, socket.timeout, OSError) as e:
                # firmware potrafi zamknąć połączenie albo odpowiedzieć krzywo mimo udanego zapisu
                log.debug("Nietypowa odpowiedź na upload (zwykle niegroźne): %r", e)
        except (ConnectionError, socket.timeout, OSError) as e:
            raise DeviceError(_("Wysyłka obrazka nie powiodła się: {err}", err=e)) from e
        finally:
            conn.close()
        if status is not None and status >= 500:
            raise DeviceError(_("Urządzenie zwróciło HTTP {code} przy wysyłce", code=status))
        if text.upper().startswith("FAIL"):
            raise FileRejected(_("Ekran odrzucił plik {name} (za mało miejsca albo zły format)", name=name))
        listing = self.list_images()
        if listing is not None and listing.strip() and name not in listing and name.lower().endswith(".gif"):
            raise FileRejected(_("Ekran nie zapisał pliku {name} (za mało miejsca?)", name=name))
        if listing is not None and listing.strip() and name not in listing:
            # nie blokujemy - format listy plików bywa różny w wersjach firmware
            log.warning("Nie widzę %s na liście plików urządzenia (brak miejsca?) - próbuję wyświetlić mimo to",
                        name)

    def space(self) -> Optional[dict]:
        """Pamięć ekranu w bajtach: {"total": …, "free": …} (gdy firmware to podaje)."""
        try:
            code, body = self.get("/space.json")
            d = json.loads(body) if code == 200 else None
            return d if isinstance(d, dict) and "free" in d else None
        except (DeviceError, ValueError):
            return None

    def show(self, name: str):
        code, _u = self.get(f"/set?img={self._q(name)}")
        if code >= 400:
            raise DeviceError(_("Urządzenie odrzuciło wybór obrazka (HTTP {code})", code=code))

    def delete(self, name: str):
        try:
            self.get(f"/delete?file={self._q(name)}")
        except DeviceError as e:
            log.debug("Nie usunięto %s: %s", name, e)


# =============================================================================
#  Wyszukiwanie ekranu w sieci lokalnej
# =============================================================================
def local_prefixes() -> List[str]:
    """Prefiksy sieci /24 tego komputera, np. ['192.168.1'] (główna karta sieciowa pierwsza)."""
    ips: List[str] = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # UDP connect nic nie wysyła, tylko wybiera interfejs
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.append(info[4][0])
    except OSError:
        pass
    prefixes: List[str] = []
    for ip in ips:
        if ip.startswith(("127.", "169.254.", "0.")):
            continue
        p = ip.rsplit(".", 1)[0]
        if p not in prefixes:
            prefixes.append(p)
    return prefixes[:4]


def _probe(ip: str, port: int, timeout: float) -> Optional[str]:
    url = f"http://{ip}/v.json" if port == 80 else f"http://{ip}:{port}/v.json"
    try:
        with _NO_PROXY.open(url, timeout=timeout) as r:
            body = r.read(512).decode("utf-8", "replace").strip()
    except Exception:  # noqa: BLE001
        return None
    if any(k in body.upper() for k in ("SMALLTV", "GEEKMAGIC", "GIFTV")):
        return body
    try:
        d = json.loads(body)
        if isinstance(d, dict) and "m" in d and "v" in d:
            return body
    except ValueError:
        pass
    return None


def discover(prefixes: Optional[List[str]] = None, port: int = 80, timeout: float = 0.8) -> List[Tuple[str, str]]:
    """Skanuje sieć lokalną i zwraca [(adres, opis z /v.json)] znalezionych ekranów GeekMagic."""
    from concurrent.futures import ThreadPoolExecutor
    prefixes = prefixes or local_prefixes()
    targets = [f"{p}.{i}" for p in prefixes for i in range(1, 255)]
    if not targets:
        return []
    log.info("Szukam ekranu SmallTV w sieci %s …", ", ".join(f"{p}.0/24" for p in prefixes))
    with ThreadPoolExecutor(max_workers=64) as ex:
        results = list(ex.map(lambda ip: _probe(ip, port, timeout), targets))
    found = [(ip if port == 80 else f"{ip}:{port}", res) for ip, res in zip(targets, results) if res]
    for addr, desc in found:
        log.info("Znaleziono ekran: %s  %s", addr, desc[:80])
    return found


# =============================================================================
#  Bazowa klasa ekranu
# =============================================================================
@dataclass
class Field:
    """Opis jednego pola w oknie ustawień."""
    key: str
    label: str
    kind: str = "text"          # text | password | int | bool | lines | choice | file | files
    help: str = ""
    choices: List[str] = field(default_factory=list)
    minimum: int = 0
    maximum: int = 100000
    advanced: bool = False


@dataclass
class Media:
    """Gotowy plik do wysłania na ekran (np. animowany GIF), zamiast obrazka rysowanego przez render()."""
    data: bytes
    ext: str = "jpg"                 # jpg | gif
    slot: str = ""                   # własne miejsce w pamięci ekranu (plik wysyłany raz i potem tylko pokazywany)
    seconds: Optional[float] = None  # ile pokazywać (None = jak inne ekrany)


class Screen:
    """Jeden ekran w rotacji.

    update()  pobiera dane we własnym tempie (wołane tuż przed pokazaniem),
    active()  czy ekran ma sens teraz (np. muzyka tylko gdy coś gra),
    render()  rysuje obrazek 240x240.
    """

    KEY = "base"
    NAME = "Ekran"
    DESCRIPTION = ""
    DEFAULTS: dict = {}
    FIELDS: List[Field] = []
    HELP = ""                    # instrukcja dla laika (pokazywana w ustawieniach)
    LINKS: List[Tuple[str, str]] = []   # (etykieta przycisku, adres)
    DEFAULT_ENABLED = True
    min_upload_interval = 0.0    # minimalny odstęp między wysyłkami tego ekranu

    def __init__(self, cfg: Optional[dict] = None):
        self.cfg = dict(self.DEFAULTS)
        self.cfg.update(cfg or {})
        self.error: Optional[ScreenError] = None

    @property
    def key(self) -> str:
        return self.KEY

    @classmethod
    def missing(cls, cfg: dict) -> Optional[str]:
        """Zwraca podpowiedź, czego brakuje w konfiguracji, albo None gdy ekran jest gotowy."""
        return None

    def update(self) -> None:
        pass

    def active(self) -> bool:
        return True

    def render(self, now: datetime) -> Image.Image:  # pragma: no cover - nadpisywane
        raise NotImplementedError

    def render_media(self, now: datetime) -> Optional[Media]:
        """Opcjonalnie: gotowy plik zamiast render() (silnik woła to najpierw)."""
        return None

    def summary(self) -> str:
        return ""

    def demo_states(self, now: datetime) -> dict:
        return {}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ago_pl(t: Optional[datetime], now: Optional[datetime] = None) -> str:
    return i18n.ago(t, now)


def plural_pl(n: int, one: str, few: str, many: str) -> str:  # zgodność wstecz (tylko polski)
    if n == 1:
        return f"1 {one}"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return f"{n} {few}"
    return f"{n} {many}"
