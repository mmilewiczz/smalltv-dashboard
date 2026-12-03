# -*- coding: utf-8 -*-
"""Ekran: własne obrazki i animowane GIF-y (pliki z dysku, foldery albo linki).

GIF-y odtwarza sam SmallTV - aplikacja wysyła każdy tylko raz (przycięty do 240x240 i zmniejszony tak,
żeby zmieścił się w ok. 1 MB pamięci ekranu), a potem tylko go przełącza. Zwykłe obrazki idą jako JPG.
"""
from __future__ import annotations

import hashlib
import io
import os
import random
import re
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageOps, ImageSequence

from ..i18n import _
from ..core import (BG, DIM, Canvas, Field, Media, Screen, ScreenError, draw_header, draw_message, http_bytes, log,
                    to_jpeg)

ACCENT = (232, 121, 249)
SIZE = 240
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".gif"}
MAX_SOURCE = 25_000_000  # bajtów pobieranych z sieci


# =============================================================================
#  Źródła
# =============================================================================
def giphy_direct(url: str) -> str:
    """Link do strony Giphy -> bezpośredni plik GIF."""
    m = re.match(r"https?://(?:www\.)?giphy\.com/(?:gifs|stickers)/(?:[\w-]*-)?([A-Za-z0-9]+)/?$", url.strip())
    return f"https://media.giphy.com/media/{m.group(1)}/giphy.gif" if m else url


def expand_items(lines: List[str]) -> List[str]:
    """Linie z ustawień -> lista plików/linków (folder rozwija się do obrazków w środku)."""
    out: List[str] = []
    for ln in lines or []:
        ln = ln.strip().strip('"')
        if not ln or ln.startswith("#"):
            continue
        if re.match(r"https?://", ln, re.I):
            out.append(giphy_direct(ln))
            continue
        p = Path(os.path.expandvars(os.path.expanduser(ln)))
        if p.is_dir():
            out.extend(str(f) for f in sorted(p.iterdir(), key=lambda f: f.name.lower())
                       if f.is_file() and f.suffix.lower() in IMAGE_EXT)
        else:
            out.append(str(p))
    return out


def load_source(item: str) -> bytes:
    if re.match(r"https?://", item, re.I):
        return http_bytes(item, timeout=30, max_bytes=MAX_SOURCE)
    p = Path(item)
    if not p.is_file():
        raise ScreenError(_("Nie ma pliku"), p.name[:40])
    if p.stat().st_size > MAX_SOURCE:
        raise ScreenError(_("Plik jest za duży"), p.name[:40])
    return p.read_bytes()


# =============================================================================
#  Przygotowanie obrazów
# =============================================================================
def _fit(img: Image.Image, crop: bool) -> Image.Image:
    img = img.convert("RGBA")
    bg = Image.new("RGBA", img.size, BG + (255,))
    img = Image.alpha_composite(bg, img).convert("RGB")
    if crop:
        return ImageOps.fit(img, (SIZE, SIZE), Image.LANCZOS, centering=(0.5, 0.5))
    im = ImageOps.contain(img, (SIZE, SIZE), Image.LANCZOS)
    out = Image.new("RGB", (SIZE, SIZE), BG)
    out.paste(im, ((SIZE - im.width) // 2, (SIZE - im.height) // 2))
    return out


def is_animated(data: bytes) -> bool:
    try:
        with Image.open(io.BytesIO(data)) as im:
            return bool(getattr(im, "is_animated", False)) and getattr(im, "n_frames", 1) > 1
    except Exception:  # noqa: BLE001
        return False


def still_image(data: bytes, crop: bool = True) -> Image.Image:
    with Image.open(io.BytesIO(data)) as im:
        im = ImageOps.exif_transpose(im)
        return _fit(im, crop)


def gif_frames(data: bytes, crop: bool = True, max_frames: int = 150) -> Tuple[List[Image.Image], List[int]]:
    frames, durs = [], []
    with Image.open(io.BytesIO(data)) as im:
        for fr in ImageSequence.Iterator(im):
            frames.append(_fit(fr, crop))
            durs.append(max(20, int(fr.info.get("duration") or im.info.get("duration") or 100)))
            if len(frames) >= max_frames:
                break
    return frames, durs


def _shared_palette(frames: List[Image.Image], colors: int, dither: bool) -> Image.Image:
    """Jedna paleta dla wszystkich klatek (z próbki klatek), żeby GIF miał tylko globalną tablicę kolorów."""
    sample = frames[:: max(1, len(frames) // 16)][:16]
    tile = 80
    mosaic = Image.new("RGB", (tile * len(sample), tile))
    for i, f in enumerate(sample):
        mosaic.paste(f.resize((tile, tile), Image.BILINEAR), (i * tile, 0))
    return mosaic.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)


def _gif_blocks(data: bytes) -> Tuple[bytes, bytes]:
    """Z jednoklatkowego GIF-a wyciąga (globalna paleta, deskryptor obrazu + dane LZW)."""
    packed = data[10]
    pos = 13
    gct = b""
    if packed & 0x80:
        n = 3 * (2 ** ((packed & 7) + 1))
        gct, pos = data[13:13 + n], 13 + n
    while pos < len(data):
        tag = data[pos]
        if tag == 0x21:  # rozszerzenie - pomijamy (własne dopiszemy sami)
            pos += 2
            while data[pos]:
                pos += data[pos] + 1
            pos += 1
        elif tag == 0x2C:
            start = pos
            ipacked = data[pos + 9]
            if ipacked & 0x80:
                raise ValueError("lokalna paleta")
            pos += 11  # deskryptor (10) + minimalny rozmiar kodu LZW (1)
            while data[pos]:
                pos += data[pos] + 1
            return gct, data[start:pos + 1]
        else:
            break
    raise ValueError("brak obrazu w GIF")


def encode_gif(frames: List[Image.Image], durs: List[int], colors: int, step: int, dither: bool) -> bytes:
    """Najprostszy możliwy animowany GIF: jedna globalna paleta, każda klatka pełna 240x240,
    bez przezroczystości i bez „optymalizacji” zmienionych fragmentów - tak, żeby prosty dekoder
    w SmallTV (ESP8266) odtworzył go bez problemów."""
    sel = frames[::step]
    # czas pominiętych klatek doliczamy do pokazanej, żeby animacja nie przyspieszyła
    d = [sum(durs[i:i + step]) for i in range(0, len(durs), step)][:len(sel)]
    pal = _shared_palette(sel, colors, dither)
    dith = Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE
    gct, body = None, []
    for f in sel:
        q = f.quantize(palette=pal, dither=dith)
        buf = io.BytesIO()
        q.save(buf, "GIF", optimize=False)
        g, blk = _gif_blocks(buf.getvalue())
        if gct is None:
            gct = g
        elif g != gct:  # Pillow przyciął paletę inaczej niż w 1. klatce - indeksy by się rozjechały
            raise ValueError("różne palety klatek")
        body.append(blk)
    assert gct is not None
    size_bits = max(0, (len(gct) // 3).bit_length() - 2)
    out = bytearray(b"GIF89a")
    out += SIZE.to_bytes(2, "little") + SIZE.to_bytes(2, "little")
    out += bytes([0x80 | 0x70 | size_bits, 0, 0]) + gct
    if len(body) > 1:
        out += b"!\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"  # zapętlanie bez końca
    for blk, ms in zip(body, d):
        cs = max(2, min(65535, round(ms / 10)))
        out += b"!\xf9\x04" + bytes([0x04]) + cs.to_bytes(2, "little") + b"\x00\x00"  # bez przezroczystości
        out += blk
    out += b";"
    return bytes(out)


def encode_gif_pillow(frames: List[Image.Image], durs: List[int], colors: int, step: int, dither: bool) -> bytes:
    """Zapas: zapis przez Pillow (gdyby własny się nie udał)."""
    sel = frames[::step]
    d = [sum(durs[i:i + step]) for i in range(0, len(durs), step)][:len(sel)]
    pal = _shared_palette(sel, colors, dither)
    dith = Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE
    q = [f.quantize(palette=pal, dither=dith) for f in sel]
    buf = io.BytesIO()
    q[0].save(buf, "GIF", save_all=True, append_images=q[1:], duration=d, loop=0, optimize=False, disposal=1)
    return buf.getvalue()


def _encode(frames, durs, colors, step, dither) -> bytes:
    try:
        return encode_gif(frames, durs, colors, step, dither)
    except Exception as e:  # noqa: BLE001
        log.warning("Własny zapis GIF nie wyszedł (%s) - używam Pillow", e)
        return encode_gif_pillow(frames, durs, colors, step, dither)


def prepare_gif(data: bytes, max_bytes: int, crop: bool = True) -> bytes:
    """Animowany GIF 240x240 nie większy niż max_bytes (mniej kolorów i klatek, aż się zmieści)."""
    frames, durs = gif_frames(data, crop)
    if not frames:
        raise ScreenError(_("Pusty GIF"), "")
    best = None
    for colors, dither in ((128, True), (64, True), (64, False), (32, False), (16, False)):
        for step in (1, 2, 3, 4, 6):
            if step > 1 and len(frames) // step < 2:
                break
            out = _encode(frames, durs, colors, step, dither)
            if best is None or len(out) < len(best):
                best = out
            if len(out) <= max_bytes:
                return out
    # nic się nie zmieściło - zostaw co drugą klatkę z ośmiu i 16 kolorów albo pojedynczą klatkę
    if best is not None and len(best) <= max_bytes * 1.15:
        return best
    return _encode(frames[:1], durs[:1], 64, 1, True)


# pamięć podręczna przygotowanych plików (klucz: źródło + data zmiany + ustawienia)
_CACHE: Dict[str, Tuple[bytes, str, Optional[Image.Image]]] = {}


def _cache_key(item: str, crop: bool, max_kb: int) -> str:
    stamp = ""
    if not re.match(r"https?://", item, re.I):
        try:
            st = os.stat(item)
            stamp = f"{st.st_mtime_ns}:{st.st_size}"
        except OSError:
            pass
    return hashlib.sha1(f"{item}|{stamp}|{crop}|{max_kb}".encode()).hexdigest()[:12]


def prepare(item: str, crop: bool = True, max_kb: int = 300) -> Tuple[bytes, str, Image.Image, str]:
    """Zwraca (dane pliku, rozszerzenie, podgląd 240x240, klucz)."""
    key = _cache_key(item, crop, max_kb)
    hit = _CACHE.get(key)
    if hit:
        return hit[0], hit[1], hit[2], key
    src = load_source(item)
    try:
        if is_animated(src):
            data, ext = prepare_gif(src, max_kb * 1024, crop), "gif"
            with Image.open(io.BytesIO(data)) as im:
                preview = im.convert("RGB")
        else:
            preview = still_image(src, crop)
            data, ext = to_jpeg(preview), "jpg"
    except ScreenError:
        raise
    except Exception as e:  # noqa: BLE001
        raise ScreenError(_("Nie mogę odczytać obrazka"), f"{Path(item).name[:30]}: {e}"[:60]) from e
    if len(_CACHE) > 40:
        _CACHE.clear()
    _CACHE[key] = (data, ext, preview)
    return data, ext, preview, key


# =============================================================================
#  Powiadomienie Claude Code jako GIF
# =============================================================================
def alert_media(ev, alerts_cfg: dict) -> Optional[Media]:
    path = (alerts_cfg.get("gif_stop") if ev.kind == "stop" else alerts_cfg.get("gif_notification")) or ""
    if not path.strip():
        return None
    try:
        data, ext, _p, key = prepare(expand_items([path])[0], True, int(alerts_cfg.get("gif_max_kb") or 300))
    except ScreenError as e:
        log.warning("GIF powiadomienia: %s", e)
        return None
    return Media(data, ext, "a" + key[:8])


# =============================================================================
#  Ekran
# =============================================================================
@dataclass
class Item:
    source: str
    data: bytes
    ext: str
    preview: Image.Image
    key: str


def render_info(title: str, hint: str, err: bool = False) -> Image.Image:
    c = Canvas()
    draw_header(c, _("OBRAZKI"), ACCENT)
    draw_message(c, title, hint, is_error=err)
    return c.finish()


class GalleryScreen(Screen):
    KEY = "gallery"
    NAME = "Obrazki i GIF-y"
    DESCRIPTION = "Twoje zdjęcia i animowane GIF-y - z dysku, z folderu albo z internetu."
    DEFAULT_ENABLED = False
    DEFAULTS = {"items": [], "crop": True, "shuffle": False, "seconds": 0, "gif_max_kb": 300}
    FIELDS = [
        Field("items", "Obrazki i GIF-y (jeden na linię: plik, folder albo link)", "files",
              help="Przycisk „Dodaj pliki…” niżej wpisze ścieżki za Ciebie. Folder = wszystkie obrazki w środku. "
                   "Działają też linki do GIF-ów, np. ze strony Giphy."),
        Field("seconds", "Jak długo pokazywać jeden obrazek (sekundy, 0 = jak inne ekrany)", "int",
              minimum=0, maximum=600),
        Field("crop", "Przycinaj do kwadratu (wyłączone = cały obrazek z czarnymi pasami)", "bool"),
        Field("shuffle", "Losowa kolejność", "bool"),
        Field("gif_max_kb", "Największy GIF na ekranie (KB)", "int", minimum=60, maximum=700, advanced=True,
              help="Ekran ma ok. 1 MB na wszystkie pliki. Większe GIF-y aplikacja sama zmniejsza "
                   "(mniej kolorów i klatek)."),
    ]
    HELP = ("Za każdym razem, gdy przychodzi kolej tego ekranu, pokazuje się następny obrazek z listy.\n"
            "Animowane GIF-y odtwarza sam SmallTV - aplikacja wysyła każdy tylko raz, potem tylko go przełącza.\n"
            "Ekran ma mało pamięci (ok. 1 MB), dlatego najlepiej sprawdzają się 2-4 krótkie GIF-y.\n"
            "Zdjęć może być dowolnie dużo - wysyłane są po kolei jako małe pliki JPG.")
    LINKS = [("Szukaj GIF-ów na Giphy", "https://giphy.com/")]

    def __init__(self, cfg: Optional[dict] = None):
        super().__init__(cfg)
        self.items = expand_items(self.cfg.get("items") or [])
        self.order = list(range(len(self.items)))
        if self.cfg.get("shuffle"):
            random.shuffle(self.order)
        self.pos = -1
        self.current: Optional[Item] = None
        self.failed: Dict[str, float] = {}
        self.gif_sizes: Dict[str, int] = {}

    @classmethod
    def missing(cls, cfg: dict) -> Optional[str]:
        return None if [x for x in (cfg or {}).get("items") or [] if str(x).strip()] else "Dodaj obrazki albo GIF-y"

    def update(self):
        """Przejdź do następnego obrazka (pomijając te, które ostatnio się nie wczytały)."""
        if not self.items:
            self.current, self.error = None, ScreenError(_("Brak obrazków"), _("Folder jest pusty albo pliki nie istnieją"))
            return
        for _u in range(len(self.items)):
            self.pos = (self.pos + 1) % len(self.items)
            if self.pos == 0 and self.cfg.get("shuffle") and len(self.items) > 2:
                random.shuffle(self.order)
            src = self.items[self.order[self.pos]]
            if time.time() < self.failed.get(src, 0):
                continue
            try:
                data, ext, preview, key = prepare(src, bool(self.cfg.get("crop", True)),
                                                  int(self.cfg.get("gif_max_kb") or 300))
                self.current, self.error = Item(src, data, ext, preview, key), None
                if ext == "gif":
                    self.gif_sizes[src] = len(data)
                return
            except ScreenError as e:
                log.warning("Obrazki: %s - %s", src, e)
                self.error = e
            except Exception as e:  # noqa: BLE001
                log.warning("Obrazki: %s - %s", src, e)
                self.error = ScreenError(_("Nie mogę wczytać obrazka"), str(e)[:60])
            self.failed[src] = time.time() + 600
        self.current = None

    def render_media(self, now: datetime) -> Optional[Media]:
        it = self.current
        if it is None:
            return None
        secs = float(self.cfg.get("seconds") or 0) or None
        # GIF dostaje własne, trwałe miejsce (wysyłany raz); zdjęcia dzielą jedno (małe pliki JPG)
        return Media(it.data, it.ext, ("g" + it.key[:8]) if it.ext == "gif" else "p", secs)

    def render(self, now: datetime) -> Image.Image:
        if self.current is not None:
            return self.current.preview
        e = self.error or ScreenError(_("Brak obrazków"), _("Dodaj obrazki albo GIF-y"))
        return render_info(e.title, e.hint, err=True)

    def summary(self) -> str:
        n = len(self.items)
        gifs = sum(1 for s in self.items if s.lower().endswith(".gif") or "giphy" in s.lower())
        cur = f" · {_('teraz')}: {Path(self.current.source).name[:40]} ({len(self.current.data) // 1024} KB)" \
            if self.current else ""
        total = sum(self.gif_sizes.values()) // 1024
        warn = (" · ⚠ " + _("GIF-y razem {kb} KB - ekran może ich nie pomieścić (ma ok. 600 KB wolnego)", kb=total)
                if total > 600 else "")
        return _("{n} plików, w tym GIF-ów: {g}", n=n, g=gifs) + cur + warn

    def demo_states(self, now: datetime) -> dict:
        # obrazek demo rysujemy sami (bez plików): gradient z kółkami
        img = Image.new("RGB", (SIZE, SIZE))
        px = img.load()
        for y in range(SIZE):
            for x in range(SIZE):
                px[x, y] = (40 + x // 2, 30 + y // 3, 120 + (x + y) // 6)
        c = Canvas()
        c.paste_rounded(img, 0, 0, SIZE, SIZE, 0)
        for i, col in enumerate(((250, 204, 21), (232, 121, 249), (96, 165, 250))):
            c.dot(70 + i * 50, 120 + (i % 2) * 30, 22, col)
        return {"obrazek": c.finish(), "brak": render_info(_("Brak obrazków"), _("Dodaj obrazki albo GIF-y"), True)}
