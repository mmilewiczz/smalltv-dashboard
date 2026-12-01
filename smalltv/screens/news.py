# -*- coding: utf-8 -*-
"""Ekran: karuzela newsów z kanałów RSS/Atom - przy każdym pojawieniu się kolejny nagłówek."""
from __future__ import annotations

import html
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import List, Optional, Tuple

from .. import i18n
from ..i18n import _
from ..core import (DIM, FG, Canvas, Field, Screen, ScreenError, draw_header, draw_message, draw_status,
                    ellipsize, http_bytes, log, utcnow, wrap)

ACCENT = (250, 204, 21)

PRESETS: List[Tuple[str, str]] = [
    ("Polsat News - najnowsze", "https://www.polsatnews.pl/rss/wszystkie.xml"),
    ("Polsat News - Polska", "https://www.polsatnews.pl/rss/polska.xml"),
    ("Polsat News - świat", "https://www.polsatnews.pl/rss/swiat.xml"),
    ("Polsat News - technologie", "https://www.polsatnews.pl/rss/technologie.xml"),
    ("Polsat News - biznes", "https://www.polsatnews.pl/rss/biznes.xml"),
    ("Polsat News - sport", "https://www.polsatnews.pl/rss/sport.xml"),
    ("Bankier - wiadomości", "https://www.bankier.pl/rss/wiadomosci.xml"),
    ("Nauka w Polsce (PAP)", "https://naukawpolsce.pap.pl/all/rss.xml"),
    ("BBC News (EN)", "https://feeds.bbci.co.uk/news/rss.xml"),
    ("BBC News - World (EN)", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("BBC News - Technology (EN)", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
    ("BBC 中文 (简体)", "https://feeds.bbci.co.uk/zhongwen/simp/rss.xml"),
]


@dataclass
class Headline:
    title: str
    source: str
    published: Optional[datetime]
    link: str = ""


_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def clean(text: Optional[str]) -> str:
    text = html.unescape(_TAG.sub(" ", text or ""))
    return _WS.sub(" ", text).strip()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _child(el, *names: str):
    """Pierwsze dziecko o jednej z nazw (uwaga: pusty Element jest 'fałszywy', stąd jawne None)."""
    for name in names:
        for ch in el:
            if _local(ch.tag) == name:
                return ch
    return None


def _date(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    s = s.strip()
    try:
        d = parsedate_to_datetime(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError, IndexError):
        pass
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def parse_feed(data: bytes, fallback_name: str = "") -> Tuple[str, List[Headline]]:
    """Obsługuje RSS 2.0, RSS 1.0 (RDF) i Atom. Zwraca (nazwa źródła, nagłówki)."""
    root = ET.fromstring(data)
    kind = _local(root.tag)
    items, name = [], fallback_name
    if kind == "feed":  # Atom
        t = _child(root, "title")
        name = name or clean(t.text if t is not None else "")
        for e in root:
            if _local(e.tag) != "entry":
                continue
            title = _child(e, "title")
            when = _child(e, "published", "updated")
            link = _child(e, "link")
            items.append(Headline(clean(title.text if title is not None else ""), name,
                                  _date(when.text if when is not None else None),
                                  link.get("href", "") if link is not None else ""))
    else:  # RSS 2.0 / RDF
        channel = _child(root, "channel")
        if channel is not None:
            t = _child(channel, "title")
            name = name or clean(t.text if t is not None else "")
        containers = [channel, root] if channel is not None else [root]
        for cont in containers:
            for it in cont:
                if _local(it.tag) != "item":
                    continue
                title = _child(it, "title")
                when = _child(it, "pubdate", "date", "published")
                link = _child(it, "link")
                items.append(Headline(clean(title.text if title is not None else ""), name,
                                      _date(when.text if when is not None else None),
                                      (link.text or "").strip() if link is not None else ""))
    return name, [h for h in items if h.title]


def short_source(name: str, url: str) -> str:
    name = (name or "").strip()
    if name:
        name = re.split(r"\s[-–|:]\s", name)[0].strip()
    if not name:
        name = urllib.parse.urlparse(url).netloc.replace("www.", "")
    return name


def parse_feed_line(line: str) -> Tuple[str, str]:
    """'Nazwa | https://...' albo samo 'https://...'."""
    if "|" in line:
        n, u = line.split("|", 1)
        return n.strip(), u.strip()
    return "", line.strip()


def render_news(items: List[Headline], idx: int, err: Optional[ScreenError], now: Optional[datetime] = None):
    now = now or utcnow()
    c = Canvas()
    if not items:
        draw_header(c, _("NEWSY"), ACCENT)
        e = err or ScreenError(_("Brak newsów"), _("Dodaj kanały RSS w ustawieniach"))
        draw_message(c, e.title, e.hint, is_error=bool(err))
        return c.finish()
    h = items[idx % len(items)]
    draw_header(c, _("NEWSY"), ACCENT, ellipsize(h.source.upper(), "semibold", 9.5, 110) if h.source else None)
    when = i18n.ago(h.published, now) if h.published else ""
    if when:
        c.text(14, 52, when.upper(), "semibold", 9.5, ACCENT, tracking=1.1)
    size, lh, max_lines = 18.5, 24, 6
    lines = wrap(h.title, "bold", size, 212)
    if len(lines) > max_lines:
        size, lh, max_lines = 16, 20.5, 7
        lines = wrap(h.title, "bold", size, 212)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = ellipsize(lines[-1] + " …", "bold", size, 212)
    y = 82
    for ln in lines:
        c.text(14, y, ln, "bold", size, FG)
        y += lh
    # kropki pozycji w karuzeli
    n = min(len(items), 12)
    pos = idx % len(items)
    if len(items) <= 12:
        x0 = 120 - (n - 1) * 5
        for i in range(n):
            c.dot(x0 + i * 10, 214, 2.4 if i == pos else 1.8, ACCENT if i == pos else (70, 68, 74))
    draw_status(c, f"{pos + 1} / {len(items)}" + (f" · {err.title.lower()}" if err else ""), DIM)
    return c.finish()


class NewsScreen(Screen):
    KEY = "news"
    NAME = "Newsy"
    DESCRIPTION = "Karuzela najnowszych nagłówków z wybranych serwisów (RSS)."
    DEFAULTS = {"feeds": ["Polsat News | https://www.polsatnews.pl/rss/wszystkie.xml"], "max_items": 15,
                "max_age_hours": 24, "update_minutes": 15}
    FIELDS = [
        Field("feeds", "Kanały RSS (jeden na linię, opcjonalnie: Nazwa | adres)", "lines",
              help="Możesz dodać gotowe źródło z listy poniżej albo wkleić adres RSS dowolnego serwisu."),
        Field("max_items", "Ile nagłówków w karuzeli", "int", minimum=3, maximum=50),
        Field("max_age_hours", "Pomijaj starsze niż (godziny)", "int", minimum=1, maximum=240),
        Field("update_minutes", "Odświeżanie (minuty)", "int", minimum=5, maximum=240, advanced=True),
    ]
    HELP = ("Każde pojawienie się ekranu pokazuje następny nagłówek.\n"
            "Adres RSS znajdziesz zwykle na stronie serwisu pod hasłem „RSS” albo „kanały RSS”.")
    LINKS: List[Tuple[str, str]] = []

    def __init__(self, cfg: Optional[dict] = None):
        super().__init__(cfg)
        self.items: List[Headline] = []
        self.idx = -1
        self.next_fetch = 0.0
        self.fetched_at: Optional[datetime] = None

    @classmethod
    def missing(cls, cfg: dict) -> Optional[str]:
        return None if [f for f in (cfg or {}).get("feeds", []) if f.strip()] else "Dodaj przynajmniej jeden kanał RSS"

    def _fetch(self):
        all_items: List[Headline] = []
        errors = []
        for line in self.cfg.get("feeds") or []:
            if not line.strip():
                continue
            name, url = parse_feed_line(line)
            try:
                data = http_bytes(url, timeout=15, headers={"Accept": "application/rss+xml, application/xml, */*"})
                feed_name, items = parse_feed(data, name)
                src = short_source(name or feed_name, url)
                for h in items:
                    h.source = src
                all_items += items
            except Exception as e:  # noqa: BLE001
                errors.append(f"{url}: {e}")
                log.warning("Newsy: nie pobrano %s: %s", url, e)
        cutoff = utcnow() - timedelta(hours=int(self.cfg.get("max_age_hours") or 24))
        fresh = [h for h in all_items if not h.published or h.published >= cutoff]
        seen, uniq = set(), []
        for h in sorted(fresh, key=lambda h: h.published or utcnow(), reverse=True):
            k = h.title.lower()
            if k not in seen:
                seen.add(k)
                uniq.append(h)
        uniq = uniq[: int(self.cfg.get("max_items") or 15)]
        if uniq:
            old_title = self.items[self.idx % len(self.items)].title if self.items and self.idx >= 0 else None
            self.items = uniq
            self.idx = next((i for i, h in enumerate(uniq) if h.title == old_title), -1)
            self.fetched_at = utcnow()
            self.error = None
        elif errors:
            self.error = ScreenError(_("Brak połączenia z serwisem"), _("Sprawdź adresy kanałów RSS"))
        else:
            self.error = ScreenError(_("Brak świeżych newsów"), _("Kanały nie mają nic nowego"))

    def update(self):
        if time.time() >= self.next_fetch:
            self._fetch()
            self.next_fetch = time.time() + 60 * max(5, int(self.cfg.get("update_minutes") or 15))
        self.idx += 1  # karuzela: przy każdym pokazaniu kolejny nagłówek

    def render(self, now: datetime):
        return render_news(self.items, max(0, self.idx), self.error if not self.items else None, now)

    def summary(self) -> str:
        if not self.items:
            return _("brak newsów ({err})", err=self.error) if self.error else _("brak newsów")
        h = self.items[max(0, self.idx) % len(self.items)]
        return _("{n} nagłówków, teraz: {src}: {title}", n=len(self.items), src=h.source, title=h.title[:80])

    def demo_states(self, now: datetime) -> dict:
        items = [
            Headline(_("Sejm przyjął ustawę o nowych zasadach planowania przestrzennego w gminach"), "Polsat News",
                     now - timedelta(minutes=25)),
            Headline(_("Rekordowo ciepły grudzień? Synoptycy zapowiadają nawet 14 stopni na zachodzie kraju"),
                     "Polsat News", now - timedelta(hours=2)),
            Headline(_("Nowy teleskop pokazał najodleglejszą galaktykę"), "Nauka w Polsce", now - timedelta(hours=5)),
        ]
        return {"nagłówek": render_news(items, 0, None, now), "dłuższy": render_news(items, 1, None, now),
                "brak-kanałów": render_news([], 0, None, now)}
