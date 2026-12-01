# -*- coding: utf-8 -*-
"""Ekran: najbliższe wydarzenia z kalendarza (prywatny link iCal z Google, Outlooka, planu zajęć)."""
from __future__ import annotations

import calendar as _cal
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Dict, Iterator, List, Optional, Set, Tuple, Union

from .. import i18n
from ..i18n import _
from ..core import (DIM, FAINT, FG, Canvas, Field, Screen, ScreenError, draw_header, draw_message, draw_status,
                    ellipsize, http_bytes, log, utcnow, wrap)

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore

ACCENT = (251, 146, 60)
When = Union[date, datetime]

WINDOWS_TZ = {
    "central european standard time": "Europe/Warsaw", "central europe standard time": "Europe/Warsaw",
    "w. europe standard time": "Europe/Berlin", "romance standard time": "Europe/Paris",
    "gmt standard time": "Europe/London", "greenwich standard time": "Atlantic/Reykjavik",
    "e. europe standard time": "Europe/Bucharest", "fle standard time": "Europe/Kiev",
    "eastern standard time": "America/New_York", "pacific standard time": "America/Los_Angeles",
    "utc": "UTC", "coordinated universal time": "UTC",
}


def local_tz():
    return datetime.now().astimezone().tzinfo


def get_tz(tzid: Optional[str]):
    if not tzid:
        return local_tz()
    name = tzid.strip().strip('"')
    name = WINDOWS_TZ.get(name.lower(), name)
    if ZoneInfo is not None:
        try:
            return ZoneInfo(name)
        except Exception:  # noqa: BLE001 - brak bazy stref albo nieznana nazwa
            pass
    return local_tz()


def _unescape(v: str) -> str:
    return v.replace("\\n", " ").replace("\\N", " ").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\")


def unfold(text: str) -> List[str]:
    out: List[str] = []
    for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if ln[:1] in (" ", "\t") and out:
            out[-1] += ln[1:]
        elif ln:
            out.append(ln)
    return out


def split_line(ln: str) -> Tuple[str, Dict[str, str], str]:
    in_q, idx = False, -1
    for i, ch in enumerate(ln):
        if ch == '"':
            in_q = not in_q
        elif ch == ":" and not in_q:
            idx = i
            break
    head, value = (ln, "") if idx < 0 else (ln[:idx], ln[idx + 1:])
    parts = head.split(";")
    params = {}
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            params[k.upper()] = v.strip('"')
    return parts[0].upper(), params, value


def parse_when(value: str, params: Dict[str, str]) -> When:
    v = value.strip()
    if params.get("VALUE", "").upper() == "DATE" or re.fullmatch(r"\d{8}", v):
        return date(int(v[:4]), int(v[4:6]), int(v[6:8]))
    m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})?(Z?)", v)
    if not m:
        raise ValueError(f"zła data: {value}")
    y, mo, d, h, mi = (int(m.group(i)) for i in range(1, 6))
    s = int(m.group(6) or 0)
    if m.group(7) == "Z":
        return datetime(y, mo, d, h, mi, s, tzinfo=timezone.utc)
    return datetime(y, mo, d, h, mi, s, tzinfo=get_tz(params.get("TZID")))


def parse_duration(v: str) -> timedelta:
    m = re.fullmatch(r"([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", v.strip())
    if not m:
        return timedelta(0)
    sign = -1 if m.group(1) == "-" else 1
    w, d, h, mi, s = (int(x or 0) for x in m.groups()[1:])
    return sign * timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s)


def _key(w: When):
    return w.isoformat() if not isinstance(w, datetime) else round(w.astimezone(timezone.utc).timestamp())


@dataclass
class Event:
    uid: str = ""
    summary: str = ""
    location: str = ""
    start: Optional[When] = None
    end: Optional[When] = None
    duration: Optional[timedelta] = None
    rrule: Dict[str, str] = field(default_factory=dict)
    exdates: Set = field(default_factory=set)
    recurrence_id: Optional[When] = None
    cancelled: bool = False

    @property
    def all_day(self) -> bool:
        return not isinstance(self.start, datetime)

    def length(self) -> timedelta:
        if self.end is not None and self.start is not None:
            return as_dt(self.end) - as_dt(self.start)
        if self.duration:
            return self.duration
        return timedelta(days=1) if self.all_day else timedelta(0)


@dataclass
class Occurrence:
    summary: str
    location: str
    start: datetime
    end: datetime
    all_day: bool


def as_dt(w: When) -> datetime:
    if isinstance(w, datetime):
        return w
    return datetime(w.year, w.month, w.day, tzinfo=local_tz())


def parse_ics(text: str) -> List[Event]:
    events, cur, depth = [], None, 0
    for ln in unfold(text):
        name, params, value = split_line(ln)
        if name == "BEGIN" and value.upper() == "VEVENT":
            cur, depth = Event(), 0
            continue
        if cur is None:
            continue
        if name == "BEGIN":
            depth += 1  # np. VALARM w środku wydarzenia
            continue
        if name == "END":
            if value.upper() == "VEVENT":
                if cur.start is not None:
                    events.append(cur)
                cur = None
            else:
                depth = max(0, depth - 1)
            continue
        if depth:
            continue
        try:
            if name == "UID":
                cur.uid = value.strip()
            elif name == "SUMMARY":
                cur.summary = _unescape(value).strip()
            elif name == "LOCATION":
                cur.location = _unescape(value).strip()
            elif name == "DTSTART":
                cur.start = parse_when(value, params)
            elif name == "DTEND":
                cur.end = parse_when(value, params)
            elif name == "DURATION":
                cur.duration = parse_duration(value)
            elif name == "RRULE":
                cur.rrule = {k.upper(): v for k, v in (p.split("=", 1) for p in value.split(";") if "=" in p)}
            elif name == "EXDATE":
                for v in value.split(","):
                    if v.strip():
                        cur.exdates.add(_key(parse_when(v, params)))
            elif name == "RECURRENCE-ID":
                cur.recurrence_id = parse_when(value, params)
            elif name == "STATUS" and value.strip().upper() == "CANCELLED":
                cur.cancelled = True
        except (ValueError, OverflowError) as e:
            log.debug("Kalendarz: pomijam %s: %s", name, e)
    return events


_WD = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}


def _add_months(w: When, n: int, day: Optional[int] = None) -> Optional[When]:
    y, m = divmod(w.month - 1 + n, 12)
    y, m = w.year + y, m + 1
    d = day if day is not None else w.day
    last = _cal.monthrange(y, m)[1]
    if d < 0:
        d = last + 1 + d
    if not 1 <= d <= last:
        return None
    return w.replace(year=y, month=m, day=d)


def _nth_weekday(year: int, month: int, wd: int, n: int) -> Optional[int]:
    days = [d for d in range(1, _cal.monthrange(year, month)[1] + 1) if _cal.weekday(year, month, d) == wd]
    try:
        return days[n - 1] if n > 0 else days[n]
    except IndexError:
        return None


def expand(ev: Event, win_start: datetime, win_end: datetime, limit: int = 3000) -> Iterator[When]:
    """Daty rozpoczęcia wystąpień wydarzenia (z RRULE) - tylko te, które mogą zachodzić na okno."""
    start = ev.start
    assert start is not None
    length = ev.length()
    if not ev.rrule:
        if as_dt(start) + length >= win_start and as_dt(start) <= win_end:
            yield start
        return
    r = ev.rrule
    freq = r.get("FREQ", "").upper()
    interval = max(1, int(r.get("INTERVAL", "1") or 1))
    count = int(r["COUNT"]) if r.get("COUNT", "").isdigit() else None
    until = parse_when(r["UNTIL"], {}) if r.get("UNTIL") else None
    if until is not None and not isinstance(until, datetime) and isinstance(start, datetime):
        until = datetime(until.year, until.month, until.day, 23, 59, 59, tzinfo=start.tzinfo)
    byday = [b for b in r.get("BYDAY", "").split(",") if b]
    bymonthday = [int(x) for x in r.get("BYMONTHDAY", "").split(",") if x.lstrip("-").isdigit()]

    def candidates() -> Iterator[When]:
        i = 0
        while i < limit:
            if freq == "DAILY":
                yield start + timedelta(days=i * interval)
            elif freq == "WEEKLY":
                week0 = start - timedelta(days=start.weekday()) + timedelta(weeks=i * interval)
                days = sorted(_WD[b[-2:]] for b in byday if b[-2:] in _WD) or [start.weekday()]
                for wd in days:
                    c = week0 + timedelta(days=wd)
                    if c >= start:
                        yield c
            elif freq == "MONTHLY":
                base = _add_months(start.replace(day=1), i * interval, 1)
                if base is not None:
                    if bymonthday:
                        for md in sorted(bymonthday):
                            c = _add_months(base, 0, md)
                            if c is not None and c >= start:
                                yield c
                    elif byday:
                        found = []
                        for b in byday:
                            m = re.fullmatch(r"([+-]?\d+)?([A-Z]{2})", b)
                            if m and m.group(2) in _WD:
                                nth = int(m.group(1) or 1)
                                d = _nth_weekday(base.year, base.month, _WD[m.group(2)], nth)
                                if d:
                                    found.append(base.replace(day=d))
                        for c in sorted(found, key=as_dt):
                            if c >= start:
                                yield c
                    else:
                        c = _add_months(start, i * interval)
                        if c is not None:
                            yield c
            elif freq == "YEARLY":
                try:
                    yield start.replace(year=start.year + i * interval)
                except ValueError:  # 29 lutego
                    pass
            else:
                if i == 0:
                    yield start
                return
            i += 1

    n = 0
    for c in candidates():
        if until is not None and as_dt(c) > as_dt(until):
            return
        n += 1
        if count is not None and n > count:
            return
        if as_dt(c) > win_end:
            return
        if as_dt(c) + length >= win_start and _key(c) not in ev.exdates:
            yield c


def occurrences(events: List[Event], win_start: datetime, win_end: datetime) -> List[Occurrence]:
    overrides = {(e.uid, _key(e.recurrence_id)) for e in events if e.recurrence_id is not None}
    out: List[Occurrence] = []
    for ev in events:
        for st in expand(ev, win_start, win_end):
            if ev.recurrence_id is None and (ev.uid, _key(st)) in overrides:
                continue
            if ev.cancelled:
                continue
            s = as_dt(st)
            out.append(Occurrence(ev.summary or _("(bez tytułu)"), ev.location, s, s + ev.length(), ev.all_day))
    out.sort(key=lambda o: (o.start, not o.all_day))
    return out


def when_label(o: Occurrence, now: datetime) -> Tuple[str, str]:
    """(etykieta, odliczanie) np. ('DZIŚ 14:00', 'za 2 h 15 min')."""
    s, e = o.start.astimezone(), o.end.astimezone()
    n = now.astimezone()
    days = (s.date() - n.date()).days
    if o.all_day:
        day = (_("DZIŚ") if days <= 0 else _("JUTRO") if days == 1
               else f"{i18n.day_short(s.weekday()).upper()} {i18n.day_month(s)}")
        return f"{day} · " + _("CAŁY DZIEŃ"), ""
    if s <= n < e:
        return _("TERAZ · DO {t}", t=f"{e:%H:%M}"), ""
    mins = int((s - n).total_seconds() // 60)
    count = (_("za {m} min", m=mins) if mins < 60 else _("za {h} h {m} min", h=mins // 60, m=mins % 60)
             if mins < 24 * 60 else "")
    if days == 0:
        return f"{_('DZIŚ')} {s:%H:%M}", count
    if days == 1:
        return f"{_('JUTRO')} {s:%H:%M}", count
    if days < 7:
        return f"{i18n.day_short(s.weekday()).upper()} {s:%H:%M}", ""
    return f"{i18n.day_month(s)} {s:%H:%M}", ""


def render_calendar(occ: List[Occurrence], err: Optional[ScreenError], now: Optional[datetime] = None,
                    days_ahead: int = 7):
    now = now or utcnow()
    n = now.astimezone()
    c = Canvas()
    draw_header(c, _("KALENDARZ"), ACCENT, i18n.weekday_date(n))
    upcoming = [o for o in occ if o.end > now]
    if not upcoming:
        e = err or ScreenError(_("Wolne!"), _("Brak wydarzeń w najbliższych {n} dniach", n=days_ahead))
        draw_message(c, e.title, e.hint, is_error=bool(err))
        return c.finish()
    first = upcoming[0]
    label, count = when_label(first, now)
    c.text(14, 52, label, "semibold", 10, ACCENT, tracking=1.1)
    if count:
        c.text(226, 52, count, "semibold", 10, FG, anchor="rs")
    lines = wrap(first.summary, "bold", 17, 212)
    if len(lines) > 2:
        lines = [lines[0], ellipsize(" ".join(lines[1:]), "bold", 17, 212)]
    y = 76
    for ln in lines:
        c.text(14, y, ln, "bold", 17, FG)
        y += 22
    detail = "" if first.all_day else f"{first.start.astimezone():%H:%M}–{first.end.astimezone():%H:%M}"
    if first.location:
        detail = f"{detail} · {first.location}" if detail else first.location
    if detail:
        c.text(14, y - 2, ellipsize(detail, "medium", 11, 212), "medium", 11, DIM)
        y += 16
    y = max(y, 128)
    c.line(14, y - 6, 226, y - 6, FAINT, width=1)
    for o in upcoming[1:3]:
        lab, _cnt = when_label(o, now)
        c.text(14, y + 10, lab, "semibold", 9, ACCENT, tracking=1.0)
        c.text(14, y + 27, ellipsize(o.summary, "medium", 12.5, 212), "medium", 12.5, FG)
        y += 40
    in_week = [o for o in upcoming if o.start <= now + timedelta(days=7)]
    msg = _("{events} w 7 dni", events=i18n.plural(len(in_week), "events"))
    draw_status(c, msg if not err else f"{err.title.lower()}", DIM)
    return c.finish()


class CalendarScreen(Screen):
    KEY = "calendar"
    NAME = "Kalendarz"
    DESCRIPTION = "Najbliższe wydarzenia z Twojego kalendarza z odliczaniem."
    DEFAULT_ENABLED = False
    DEFAULTS = {"urls": [], "days_ahead": 7, "update_minutes": 15}
    FIELDS = [
        Field("urls", "Prywatne linki iCal (jeden na linię)", "lines",
              help="Link kończy się zwykle na .ics. Możesz dodać kilka kalendarzy."),
        Field("days_ahead", "Ile dni do przodu", "int", minimum=1, maximum=60),
        Field("update_minutes", "Odświeżanie (minuty)", "int", minimum=5, maximum=240, advanced=True),
    ]
    HELP = ("Google Calendar: na komputerze otwórz Ustawienia → wybierz kalendarz po lewej →\n"
            "„Integracja kalendarza” → skopiuj „Tajny adres w formacie iCal”.\n"
            "Outlook: Ustawienia → Kalendarz → Kalendarze udostępnione → Opublikuj → link ICS.\n"
            "Link działa jak hasło do kalendarza - nie udostępniaj go nikomu.")
    LINKS = [("Ustawienia Google Calendar", "https://calendar.google.com/calendar/r/settings")]

    def __init__(self, cfg: Optional[dict] = None):
        super().__init__(cfg)
        self.events: List[Event] = []
        self.next_fetch = 0.0
        self.loaded = False

    @classmethod
    def missing(cls, cfg: dict) -> Optional[str]:
        return None if [u for u in (cfg or {}).get("urls", []) if u.strip()] else "Wklej link iCal do kalendarza"

    def update(self):
        if time.time() < self.next_fetch:
            return
        events, errors = [], 0
        for url in self.cfg.get("urls") or []:
            url = url.strip()
            if not url:
                continue
            if url.lower().startswith("webcal://"):
                url = "https://" + url[9:]
            try:
                events += parse_ics(http_bytes(url, timeout=20).decode("utf-8", "replace"))
            except Exception as e:  # noqa: BLE001
                errors += 1
                log.warning("Kalendarz: nie pobrano kalendarza: %s", e)
        if events or not errors:
            self.events, self.loaded, self.error = events, True, None
        else:
            self.error = ScreenError(_("Brak połączenia z kalendarzem"), _("Sprawdź link iCal w ustawieniach"))
        self.next_fetch = time.time() + 60 * max(5, int(self.cfg.get("update_minutes") or 15))

    def occurrences(self, now: datetime) -> List[Occurrence]:
        return occurrences(self.events, now - timedelta(hours=12),
                           now + timedelta(days=int(self.cfg.get("days_ahead") or 7)))

    def render(self, now: datetime):
        return render_calendar(self.occurrences(now), self.error, now, int(self.cfg.get("days_ahead") or 7))

    def summary(self) -> str:
        occ = [o for o in self.occurrences(utcnow()) if o.end > utcnow()]
        if not occ:
            return _("brak wydarzeń ({err})", err=self.error) if self.error else _("brak wydarzeń")
        return _("{n} wydarzeń, najbliższe: {when} {title}", n=len(occ), when=when_label(occ[0], utcnow())[0],
                 title=occ[0].summary)

    def demo_states(self, now: datetime) -> dict:
        n = now.astimezone().replace(second=0, microsecond=0)
        occ = [Occurrence(_("Seminarium dyplomowe"), _("s. 204, budynek C"), n + timedelta(hours=2, minutes=15),
                          n + timedelta(hours=3, minutes=45), False),
               Occurrence(_("Konsultacje z promotorem"), "", n + timedelta(days=1, hours=1),
                          n + timedelta(days=1, hours=2), False),
               Occurrence(_("Oddanie rozdziału 3"), "", (n + timedelta(days=3)).replace(hour=0, minute=0),
                          (n + timedelta(days=4)).replace(hour=0, minute=0), True)]
        return {"plan": render_calendar(occ, None, now), "pusto": render_calendar([], None, now)}
