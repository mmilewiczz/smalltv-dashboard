# -*- coding: utf-8 -*-
"""Ekran: aktywność w repozytorium GitHub - commity dziś i w tygodniu, wykres 14 dni, status CI."""
from __future__ import annotations

import os
import re
import socket
import time
import urllib.error
import urllib.parse
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional

from .. import i18n
from ..i18n import _
from ..core import (CRIT, DIM, FAINT, FG, OK, WARN, Canvas, Field, Screen, ScreenError, draw_header,
                    draw_message, draw_status, ellipsize, footer_for, http_json, log, utcnow)

ACCENT = (167, 139, 250)
API = os.environ.get("SMALLTV_GITHUB_API", "https://api.github.com").rstrip("/")


@dataclass
class RepoStats:
    repo: str
    per_day: Dict[date, int] = field(default_factory=dict)
    open_issues: Optional[int] = None
    last_message: str = ""
    last_when: Optional[datetime] = None
    ci: Optional[str] = None        # "ok" | "fail" | "running" | None
    fetched_at: datetime = field(default_factory=utcnow)

    def count(self, days: int, today: date) -> int:
        return sum(v for d, v in self.per_day.items() if (today - d).days < days)


def normalize_repo(s: str) -> str:
    s = (s or "").strip().rstrip("/")
    m = re.search(r"github\.com[/:]([^/\s]+)/([^/\s#?]+)", s)
    if m:
        return f"{m.group(1)}/{m.group(2).removesuffix('.git')}"
    return s


class GitHubClient:
    def __init__(self, token: str = ""):
        self.token = (token or "").strip()

    def get(self, path: str, **params):
        q = ("?" + urllib.parse.urlencode(params)) if params else ""
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            return http_json(f"{API}{path}{q}", timeout=20, headers=headers)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise ScreenError(_("Nie znaleziono repo"), _("Sprawdź nazwę; prywatne repo wymaga tokenu"), status=404)
            if e.code == 401:
                raise ScreenError(_("Zły token GitHub"), _("Wygeneruj nowy token w ustawieniach GitHub"), status=401)
            if e.code in (403, 429):
                raise ScreenError(_("GitHub: limit zapytań"), _("Dodaj token albo wydłuż odświeżanie"), status=e.code,
                                  retry_after=1800)
            raise ScreenError(_("Błąd GitHub {code}", code=e.code), _("Spróbuję ponownie później"), status=e.code)
        except (urllib.error.URLError, socket.timeout, OSError) as e:
            raise ScreenError(_("Brak internetu"), str(getattr(e, "reason", e))[:60])


def fetch_stats(client: GitHubClient, repo: str) -> RepoStats:
    info = client.get(f"/repos/{repo}")
    st = RepoStats(repo=info.get("full_name") or repo, open_issues=info.get("open_issues_count"))
    since = (utcnow() - timedelta(days=15)).strftime("%Y-%m-%dT%H:%M:%SZ")
    commits = client.get(f"/repos/{repo}/commits", since=since, per_page=100,
                         sha=info.get("default_branch") or "")
    for cm in commits or []:
        c = cm.get("commit") or {}
        when = (c.get("author") or {}).get("date") or (c.get("committer") or {}).get("date")
        if not when:
            continue
        t = datetime.fromisoformat(when.replace("Z", "+00:00"))
        d = t.astimezone().date()
        st.per_day[d] = st.per_day.get(d, 0) + 1
        if st.last_when is None or t > st.last_when:
            st.last_when, st.last_message = t, (c.get("message") or "").splitlines()[0]
    if st.last_when is None:  # brak commitów w 15 dni - pokaż ostatni w ogóle
        last = client.get(f"/repos/{repo}/commits", per_page=1)
        if last:
            c = last[0].get("commit") or {}
            when = (c.get("author") or {}).get("date")
            st.last_when = datetime.fromisoformat(when.replace("Z", "+00:00")) if when else None
            st.last_message = (c.get("message") or "").splitlines()[0] if c.get("message") else ""
    try:
        runs = client.get(f"/repos/{repo}/actions/runs", per_page=1).get("workflow_runs") or []
        if runs:
            r = runs[0]
            if r.get("status") != "completed":
                st.ci = "running"
            else:
                st.ci = "ok" if r.get("conclusion") in ("success", "skipped", "neutral") else "fail"
    except ScreenError as e:
        log.debug("GitHub: CI niedostępne: %s", e)
    return st


CI_BADGE = {"ok": ("CI OK", OK), "fail": ("CI BŁĄD", CRIT), "running": ("CI W TOKU", WARN)}  # tłumaczone przy rysowaniu


def render_github(st: Optional[RepoStats], err: Optional[ScreenError], now: Optional[datetime] = None):
    now = now or utcnow()
    c = Canvas()
    if st is None:
        draw_header(c, "GITHUB", ACCENT)
        e = err or ScreenError(_("Łączenie…"), "")
        draw_message(c, e.title, e.hint, is_error=bool(err))
        return c.finish()
    badge, col = CI_BADGE.get(st.ci or "", (None, DIM))
    draw_header(c, "GITHUB", ACCENT, _(badge) if badge else None, badge_color=col)
    c.text(14, 50, ellipsize(st.repo, "semibold", 12, 212), "semibold", 12, DIM)
    today = now.astimezone().date()
    stats = [(_("DZIŚ"), st.count(1, today)), (_("7 DNI"), st.count(7, today)),
             (_("ZGŁOSZENIA"), st.open_issues if st.open_issues is not None else "—")]
    for i, (label, val) in enumerate(stats):
        x = 14 + i * 74
        c.text(x, 68, label, "semibold", 8.5, DIM, tracking=1.0)
        c.text(x, 96, str(val), "bold", 26, FG)
    # wykres 14 dni
    days = [today - timedelta(days=13 - i) for i in range(14)]
    vals = [st.per_day.get(d, 0) for d in days]
    top = max(vals + [1])
    x0, bw, gap, base, hmax = 14, 13, 2.2, 168, 52
    for i, (d, v) in enumerate(zip(days, vals)):
        x = x0 + i * (bw + gap)
        h = 3 if v == 0 else max(5, hmax * v / top)
        c.rrect(x, base - h, x + bw, base, 2.5, fill=ACCENT if v else FAINT)
        if i in (0, 13) or (d.weekday() == 0 and 2 <= i <= 10):
            c.text(x + bw / 2, base + 12, _("dziś") if i == 13 else i18n.day_month(d), "medium", 8, DIM,
                   anchor="ms")
    if st.last_message:
        c.text(14, 200, ellipsize(st.last_message, "medium", 11.5, 212), "medium", 11.5, FG)
    if err:
        msg, col = footer_for(st.fetched_at, err, now, timedelta(hours=2))
        draw_status(c, msg, col)
    elif st.last_when:
        draw_status(c, _("ostatni commit {ago}", ago=i18n.ago(st.last_when, now)), DIM)
    return c.finish()


class GitHubScreen(Screen):
    KEY = "github"
    NAME = "GitHub"
    DESCRIPTION = "Commity dziś i w tygodniu, wykres z 14 dni, zgłoszenia i status ostatniego builda."
    DEFAULT_ENABLED = False
    DEFAULTS = {"repo": "", "token": "", "update_minutes": 10}
    FIELDS = [
        Field("repo", "Repozytorium", help="Np. twoj-login/nazwa-repo albo link do repo."),
        Field("token", "Token GitHub (wymagany dla prywatnych repo)", "password",
              help="Fine-grained token z uprawnieniami tylko do odczytu: Contents, Metadata, Actions."),
        Field("update_minutes", "Odświeżanie (minuty)", "int", minimum=2, maximum=240, advanced=True),
    ]
    HELP = ("Wpisz repozytorium w formie właściciel/nazwa. Publiczne repo działa bez tokenu.\n"
            "Dla prywatnego repo utwórz token (przycisk niżej): Fine-grained → wybierz repo →\n"
            "Permissions: Contents: Read, Metadata: Read, Actions: Read.")
    LINKS = [("Utwórz token GitHub", "https://github.com/settings/personal-access-tokens/new")]

    def __init__(self, cfg: Optional[dict] = None):
        super().__init__(cfg)
        self.repo = normalize_repo(self.cfg.get("repo", ""))
        self.client = GitHubClient(self.cfg.get("token", ""))
        self.stats: Optional[RepoStats] = None
        self.next_fetch = 0.0

    @classmethod
    def missing(cls, cfg: dict) -> Optional[str]:
        return None if normalize_repo((cfg or {}).get("repo", "")).count("/") == 1 else "Wpisz repozytorium"

    def update(self):
        if time.time() < self.next_fetch:
            return
        wait = 60 * max(2, int(self.cfg.get("update_minutes") or 10))
        try:
            self.stats = fetch_stats(self.client, self.repo)
            self.error = None
        except ScreenError as e:
            self.error = e
            log.warning("GitHub: %s", e)
            wait = max(wait, e.retry_after or 0)
        except Exception as e:  # noqa: BLE001
            self.error = ScreenError(_("Błąd GitHub"), str(e)[:60])
            log.exception("GitHub")
        self.next_fetch = time.time() + wait

    def render(self, now: datetime):
        return render_github(self.stats, self.error, now)

    def summary(self) -> str:
        if not self.stats:
            return _("brak danych ({err})", err=self.error) if self.error else _("brak danych")
        t = utcnow().astimezone().date()
        return f"{self.stats.repo}: " + _("dziś {a}, 7 dni {b}, zgłoszenia {c}, CI {d}", a=self.stats.count(1, t),
                                            b=self.stats.count(7, t), c=self.stats.open_issues, d=self.stats.ci or "—")

    def demo_states(self, now: datetime) -> dict:
        today = now.astimezone().date()
        pattern = [0, 2, 5, 1, 0, 0, 3, 7, 4, 0, 2, 6, 3, 4]
        st = RepoStats("twoj-login/twoja-gra", {today - timedelta(days=13 - i): v for i, v in enumerate(pattern)},
                       3, _("Dodaj AI piratów: abordaż i ucieczka łodzią"), now - timedelta(hours=2), "ok", now)
        st2 = RepoStats("twoj-login/smalltv-dashboard", {today: 9, today - timedelta(days=1): 4}, 0,
                        _("Napraw okładki Steam"), now - timedelta(minutes=8), "fail", now)
        return {"aktywnie": render_github(st, None, now), "ci-błąd": render_github(st2, None, now)}
