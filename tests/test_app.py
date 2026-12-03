# -*- coding: utf-8 -*-
"""Testy bez sprzętu i bez internetu: wszystkie serwisy są udawane lokalnie.
Uruchom:  python tests/test_app.py   (działa na Windows i Linuksie)."""
import copy
import io
import json
import os
import re
import socket
import stat
import sys
import tempfile
import threading
import time
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

for k in list(os.environ):
    if k.lower().endswith("_proxy"):
        os.environ.pop(k)
TMP = Path(tempfile.mkdtemp(prefix="stv-test-"))
os.environ["SMALLTV_DATA_DIR"] = str(TMP / "data")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from PIL import Image  # noqa: E402

RESULTS = []


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg, flush=True)
    RESULTS.append(bool(cond))
    return cond


def serve(handler):
    s = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


class Base(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body)
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    @property
    def q(self):
        return dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))

    @property
    def p(self):
        return urllib.parse.urlparse(self.path).path


def jpeg(color=(200, 40, 40), size=(460, 215)):
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, "JPEG")
    return b.getvalue()


# ============================================================ udawane serwisy
API = {"access": "AT-1", "refresh": "RT-1", "util5": 23.0, "calls": 0, "limit": False, "refresh_calls": 0}


class ClaudeH(Base):
    def do_GET(self):
        API["calls"] += 1
        if self.headers.get("Authorization", "") != f"Bearer {API['access']}":
            return self.send(401, {"type": "error"})
        self.send(200, {"five_hour": {"utilization": API["util5"], "resets_at": "2030-12-01T14:00:00Z"},
                        "seven_day": {"utilization": 41.0, "resets_at": "2030-12-04T09:00:00.5+00:00"}})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        body = json.loads(raw) if raw.startswith("{") else dict(urllib.parse.parse_qsl(raw))
        API["refresh_calls"] += 1
        if API["limit"]:
            return self.send(429, {"error": {"type": "rate_limit_error"}})
        if body.get("refresh_token") != API["refresh"]:
            return self.send(400, {"error": "invalid_grant"})
        API["access"], API["refresh"] = "AT-2", "RT-2"
        self.send(200, {"access_token": "AT-2", "refresh_token": "RT-2", "expires_in": 28800})


TV = {"files": {}, "sets": [], "deletes": [], "uploads": [], "quirk": None, "down": False}


class TvH(Base):
    def do_GET(self):
        if TV["down"]:
            self.connection.close()
            return
        p, q = self.p, self.q
        if p == "/v.json":
            return self.send(200, TV.get("vjson") or '{"m":"SmallTV-PRO","v":"Pro-V3.3.68"}')
        if p == "/set":
            TV["sets"].append(q)
            return self.send(200, "OK", "text/plain")
        if p == "/space.json":
            return self.send(200, {"total": 3_000_000, "free": TV.get("free", 1_200_000)})
        if p == "/filelist":
            return self.send(200, "".join(f"<td>{n}</td>" for n in TV["files"]) or "Empty", "text/html")
        if p == "/delete":
            TV["deletes"].append(q["file"].split("/")[-1])
            TV["files"].pop(q["file"].split("/")[-1], None)
            return self.send(200, "OK", "text/plain")
        self.send(404, "nf", "text/plain")

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        m = re.search(rb'filename="([^"]+)"\r\nContent-Type: (image/jpeg|image/gif)\r\n\r\n(.*)\r\n--', raw, re.S)
        name, data = m.group(1).decode(), m.group(3)
        TV.setdefault("types", {})[name] = m.group(2).decode()
        Image.open(io.BytesIO(data)).verify()
        TV["files"][name] = data
        TV["uploads"].append(name)
        if TV["quirk"] == "400":
            return self.send(400, "?", "text/html")
        self.send(200, "OK", "text/html")


NOW = int(time.time())
STEAM = {"img": 0}


class SteamH(Base):
    def do_GET(self):
        p, q = self.p, self.q
        if p.startswith("/img/"):
            STEAM["img"] += 1
            return self.send(200, jpeg(), "image/jpeg")
        if p == "/api/appdetails":
            a = q["appids"]
            return self.send(200, {a: {"success": True, "data": {
                "header_image": f"http://127.0.0.1:{self.server.server_port}/img/{a}.jpg"}}})
        if q.get("key") != "GOOD":
            return self.send(403, "forbidden", "text/html")
        if p == "/ISteamUser/ResolveVanityURL/v1/":
            return self.send(200, {"response": {"steamid": "76561198000000001", "success": 1}})
        if p == "/ISteamUser/GetPlayerSummaries/v2/":
            return self.send(200, {"response": {"players": [{"personaname": "X", "personastate": 1}]}})
        if p == "/IPlayerService/GetOwnedGames/v1/":
            return self.send(200, {"response": {"games": [
                {"appid": 1145360, "name": "Hades", "playtime_forever": 2930, "playtime_2weeks": 312,
                 "rtime_last_played": NOW - 3600},
                {"appid": 10, "name": "Counter-Strike", "playtime_forever": 600, "rtime_last_played": NOW - 9e5}]}})
        if p == "/IPlayerService/GetRecentlyPlayedGames/v1/":
            return self.send(200, {"response": {"games": []}})
        self.send(404, {})


def lhm_tree():
    def leaf(t, v, sid):
        return {"Text": t, "Value": v, "SensorId": sid, "Children": []}
    return {"Text": "Sensor", "Children": [{"Text": "PC", "ImageURL": "images_icon/computer.png", "Children": [
        {"Text": "Ryzen", "ImageURL": "images_icon/cpu.png", "Children": [
            {"Text": "Temperatures", "Children": [leaf("Core (Tctl/Tdie)", "61,3 °C", "/amdcpu/0/temperature/2")]}]},
        {"Text": "Radeon", "ImageURL": "images_icon/ati.png", "Children": [
            {"Text": "Temperatures", "Children": [leaf("GPU Core", "55,0 °C", "/gpu-amd/0/temperature/0")]},
            {"Text": "Load", "Children": [leaf("GPU Core", "33,0 %", "/gpu-amd/0/load/0")]}]}]}]}


class LhmH(Base):
    def do_GET(self):
        self.send(200, lhm_tree())


def rfc822(dt):
    from email.utils import format_datetime
    return format_datetime(dt)


class NewsH(Base):
    def do_GET(self):
        now = datetime.now(timezone.utc)
        if self.p == "/rss.xml":
            items = "".join(
                f"<item><title><![CDATA[Nagłówek {i} &amp; <b>coś</b>]]></title>"
                f"<pubDate>{rfc822(now - timedelta(hours=i))}</pubDate><link>https://x/{i}</link></item>"
                for i in range(1, 5))
            old = f"<item><title>Stary</title><pubDate>{rfc822(now - timedelta(days=5))}</pubDate></item>"
            dup = f"<item><title>Nagłówek 1 &amp; coś</title><pubDate>{rfc822(now)}</pubDate></item>"
            body = (f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
                    f"<title>Serwis Testowy - najnowsze</title>{items}{old}{dup}</channel></rss>")
            return self.send(200, body, "application/rss+xml")
        if self.p == "/atom.xml":
            body = ('<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><title>Atomowy</title>'
                    f'<entry><title>Atom wpis</title><updated>{now.isoformat()}</updated>'
                    '<link href="https://a/1"/></entry></feed>')
            return self.send(200, body, "application/atom+xml")
        if self.p == "/cal.ics":
            return self.send(200, ICS["text"], "text/calendar")
        self.send(404, "nf", "text/plain")


class GitHubH(Base):
    def do_GET(self):
        p = self.p
        if p == "/repos/o/r":
            return self.send(200, {"full_name": "o/r", "default_branch": "main", "open_issues_count": 4})
        if p == "/repos/o/r/commits":
            now = datetime.now(timezone.utc)
            cm = [{"commit": {"message": f"commit {i}\n\nopis", "author": {"date": (now - timedelta(days=d)).strftime(
                "%Y-%m-%dT%H:%M:%SZ")}}} for i, d in enumerate([0, 0, 1, 3, 8])]
            return self.send(200, cm)
        if p == "/repos/o/r/actions/runs":
            return self.send(200, {"workflow_runs": [{"status": "completed", "conclusion": "failure"}]})
        if p.startswith("/repos/"):
            return self.send(404, {"message": "Not Found"})
        self.send(404, {})


class AirH(Base):
    def do_GET(self):
        if self.p == "/geo":
            if self.q.get("name") == "Nigdzie":
                return self.send(200, {})
            return self.send(200, {"results": [{"latitude": 50.06, "longitude": 19.94, "name": "Kraków"}]})
        if self.p == "/air":
            now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
            times = [(now + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(-2, 20)]
            return self.send(200, {"current": {"european_aqi": 34, "pm2_5": 14.2, "pm10": 22.0},
                                   "hourly": {"time": times, "european_aqi": [30 + h for h in range(len(times))]}})
        if self.p == "/forecast":
            off = 3600  # strefa miejsca: UTC+1, czasy w odpowiedzi są lokalne dla miejsca
            loc = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(seconds=off)
            times = [(loc + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(-2, 24)]
            rain = [h >= 3 for h in range(-2, 24)]
            days = [(loc.date() + timedelta(days=i)).isoformat() for i in range(5)]
            imperial = self.q.get("temperature_unit") == "fahrenheit"
            return self.send(200, {
                "utc_offset_seconds": off,
                "current": {"temperature_2m": 39.5 if imperial else 4.2, "apparent_temperature": 0.6,
                            "relative_humidity_2m": 85, "weather_code": 3, "wind_speed_10m": 17, "is_day": 1},
                "hourly": {"time": times, "temperature_2m": [4] * len(times),
                           "precipitation_probability": [80 if r else 5 for r in rain],
                           "precipitation": [0.9 if r else 0 for r in rain],
                           "weather_code": [61 if r else 3 for r in rain]},
                "daily": {"time": days, "weather_code": [3, 61, 71, 2, 0], "temperature_2m_max": [6, 5, -1, 2, 4],
                          "temperature_2m_min": [1, 1, -6, -4, -2], "precipitation_probability_max": [90, 80, 60, 10, 0]}})
        self.send(404, {})


claude_s, tv_s, steam_s, lhm_s, news_s, gh_s, air_s = (serve(h) for h in
                                                      (ClaudeH, TvH, SteamH, LhmH, NewsH, GitHubH, AirH))
U = lambda s: f"http://127.0.0.1:{s.server_port}"  # noqa: E731
os.environ.update({
    "CLAUDE_SMALLTV_USAGE_URL": U(claude_s) + "/api/oauth/usage",
    "CLAUDE_SMALLTV_TOKEN_URL": U(claude_s) + "/v1/oauth/token",
    "CLAUDE_SMALLTV_STEAM_API": U(steam_s), "CLAUDE_SMALLTV_STEAM_STORE": U(steam_s),
    "SMALLTV_GITHUB_API": U(gh_s), "SMALLTV_GEOCODE_API": U(air_s) + "/geo", "SMALLTV_AIR_API": U(air_s) + "/air",
    "SMALLTV_WEATHER_API": U(air_s) + "/forecast",
})

bindir = TMP / "bin"
bindir.mkdir()
if os.name == "nt":
    (bindir / "nvidia-smi.cmd").write_text("@echo NVIDIA GeForce RTX 4070, 17, 44, 2048, 12282\r\n")
else:
    smi = bindir / "nvidia-smi"
    smi.write_text("#!/bin/sh\necho 'NVIDIA GeForce RTX 4070, 17, 44, 2048, 12282'\n")
    smi.chmod(smi.stat().st_mode | stat.S_IEXEC)
os.environ["PATH"] = f"{bindir}{os.pathsep}{os.environ['PATH']}"

from smalltv import config  # noqa: E402
from smalltv import core  # noqa: E402
from smalltv import i18n as _i18n  # noqa: E402

_i18n.set_language("pl")  # testy sprawdzają polskie teksty
from smalltv.engine import Engine  # noqa: E402
from smalltv.screens import BY_KEY, SCREEN_CLASSES  # noqa: E402
from smalltv.screens import alert as alert_mod  # noqa: E402
from smalltv.screens import calendar as cal  # noqa: E402
from smalltv.screens.air import AirScreen  # noqa: E402
from smalltv.screens.claude import ClaudeScreen  # noqa: E402
from smalltv.screens.countdown import CountdownScreen, parse_target  # noqa: E402
from smalltv.screens.github import GitHubScreen, normalize_repo  # noqa: E402
from smalltv.screens.news import NewsScreen, parse_feed  # noqa: E402
from smalltv.screens.pc import PcScreen, parse_lhm  # noqa: E402
from smalltv.screens.steam import SteamScreen  # noqa: E402
from smalltv.server import LocalServer, other_instance_running  # noqa: E402

utc = core.utcnow

# ============================================================ konfiguracja
cfg = config.defaults()
ok(cfg["order"][0] == "claude" and set(cfg["enabled"]) == set(BY_KEY), "config: domyślne ustawienia")
merged = config.merge(config.defaults(), {"order": ["steam", "nieznany"], "pc": {"disk": "D:\\"}, "_x": 1})
ok(merged["order"][0] == "steam" and "nieznany" not in merged["order"] and len(merged["order"]) == len(BY_KEY)
   and merged["pc"]["disk"] == "D:\\" and "lhm_url" in merged["pc"], "config: scalanie i nowe ekrany na końcu")
config.save(merged)
ok(config.load()["pc"]["disk"] == "D:\\", "config: zapis i odczyt")

# ============================================================ Claude
cred = TMP / "claude"
cred.mkdir()
(cred / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {
    "accessToken": "AT-1", "refreshToken": "RT-1", "expiresAt": int(time.time() * 1000) - 1000,
    "subscriptionType": "max"}, "inne": 1}))
cs = ClaudeScreen({"claude_config_dir": str(cred)})
ok(ClaudeScreen.missing({"claude_config_dir": str(cred)}) is None and ClaudeScreen.missing(
    {"claude_config_dir": str(TMP / "brak")}) and sys.platform != "darwin", "Claude: wykrywanie logowania")
cs.update()
saved = json.loads((cred / ".credentials.json").read_text())
ok(cs.snapshot and cs.snapshot.session.util == 23 and saved["claudeAiOauth"]["refreshToken"] == "RT-2"
   and saved["inne"] == 1, "Claude: odświeżenie tokenu i pobranie limitów")
# serwer odmawia odświeżenia (429): jedna próba, potem czekanie, a nie dobijanie się co 3 minuty
cred2 = TMP / "claude2"
cred2.mkdir()
(cred2 / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {
    "accessToken": "AT-OLD", "refreshToken": "RT-2", "expiresAt": int(time.time() * 1000) - 1000}}))
API.update(limit=True, refresh_calls=0)
c2 = ClaudeScreen({"claude_config_dir": str(cred2)})
c2.update()
first = API["refresh_calls"]
c2.next_fetch = 0
c2.update()
ok(c2.error and c2.error.title == "Logowanie wygasło" and first >= 1 and API["refresh_calls"] == first
   and c2.creds.refresh_blocked_until - time.time() >= 290, "Claude: odmowa odświeżenia - czekanie zamiast pętli")
# Claude Code sam odświeżył token w pliku -> używamy go od razu, mimo blokady
(cred2 / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {
    "accessToken": "AT-2", "refreshToken": "RT-2", "expiresAt": int(time.time() * 1000) + 3600_000}}))
API["limit"] = False
c2.next_fetch = 0
c2.update()
ok(c2.snapshot and not c2.error, "Claude: token odświeżony przez Claude Code jest przejmowany")

# ============================================================ komputer
pc = PcScreen({"lhm_url": U(lhm_s) + "/data.json"})
time.sleep(0.2)
pc.update()
st = pc.stats
ok(st and st.gpu_name == "NVIDIA GeForce RTX 4070" and st.cpu_temp == 61.3 and st.ram_total, "PC: psutil+nvidia-smi+LHM")
ok(parse_lhm(lhm_tree())["gpu_pct"] == 33.0, "PC: parser LHM")

# ============================================================ Steam
ss = SteamScreen({"api_key": "GOOD", "profile": "https://steamcommunity.com/id/x/", "cache_dir": str(TMP / "c")})
ss.update()
ok(ss.data and ss.data.last.name == "Hades" and ss.data.library_count == 2, "Steam: ostatnia gra i biblioteka")
img = ss.render(utc())
ok(img.getpixel((60, 80))[0] > 150, "Steam: okładka narysowana")
ok(SteamScreen.missing({}) and SteamScreen.missing({"api_key": "a", "profile": "b"}) is None, "Steam: missing()")

# ============================================================ newsy
data = NewsH  # noqa
ns = NewsScreen({"feeds": [U(news_s) + "/rss.xml", "Mój Atom | " + U(news_s) + "/atom.xml"]})
ns.update()
titles = [h.title for h in ns.items]
ok(len(ns.items) == 5 and "Stary" not in titles and titles.count("Nagłówek 1 & coś") == 1,
   f"Newsy: RSS+Atom, filtr wieku i duplikatów ({len(ns.items)})")
ok(any(h.source == "Mój Atom" for h in ns.items) and any(h.source == "Serwis Testowy" for h in ns.items),
   "Newsy: nazwy źródeł")
first = ns.idx
ns.update()
ok(ns.idx == first + 1, "Newsy: karuzela przesuwa się przy każdym pokazaniu")
ok(NewsScreen.missing({"feeds": []}) and NewsScreen.missing({"feeds": ["x"]}) is None, "Newsy: missing()")
nb = NewsScreen({"feeds": ["http://127.0.0.1:9/nie.xml"]})
nb.update()
ok(nb.error is not None and nb.render(utc()).size == (240, 240), "Newsy: niedziałający kanał -> komunikat")

# ============================================================ GitHub
ok(normalize_repo("https://github.com/o/r.git") == "o/r", "GitHub: normalizacja nazwy")
gs = GitHubScreen({"repo": "o/r"})
gs.update()
today = datetime.now().astimezone().date()
ok(gs.stats and gs.stats.count(1, today) == 2 and gs.stats.count(7, today) == 4 and gs.stats.ci == "fail"
   and gs.stats.open_issues == 4 and gs.stats.last_message == "commit 0", "GitHub: statystyki, CI, ostatni commit")
gx = GitHubScreen({"repo": "o/nie"})
gx.update()
ok(gx.error and gx.error.title == "Nie znaleziono repo", "GitHub: brak repo -> komunikat")

# ============================================================ powietrze
aq = AirScreen({"city": "Kraków"})
aq.update()
ok(aq.data and aq.data.aqi == 34 and aq.data.place == "Kraków" and 10 <= len(aq.data.forecast) <= 13,
   "Powietrze: geokodowanie, odczyt, prognoza 12 h")
# ============================================================ pogoda
from smalltv.screens.weather import WeatherScreen, rain_outlook  # noqa: E402
ws = WeatherScreen({"city": "Kraków"})
ws.update()
wd = ws.data
ok(wd and wd.temp == 4.2 and wd.code == 3 and wd.place == "Kraków" and len(wd.days) == 5 and wd.hours,
   "Pogoda: geokodowanie i odczyt")
_now = datetime.now(timezone.utc)
_h0 = min(wd.hours, key=lambda h: abs((h.at - _now.replace(minute=0, second=0, microsecond=0)).total_seconds()))
ok(abs((_h0.at - _now.replace(minute=0, second=0, microsecond=0)).total_seconds()) < 60,
   "Pogoda: godziny przeliczone na UTC ze strefy miejsca")
_msg, _col = rain_outlook(wd, _now)
_rain_h = (_now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=3)).astimezone()
ok(f"{_rain_h:%H}:00" in _msg and "80%" in _msg, f"Pogoda: zapowiedź opadów ({_msg})")
ok(ws.render(_now).size == (240, 240) and "4°" in ws.summary(), "Pogoda: ekran i podsumowanie")
wf = WeatherScreen({"city": "Kraków", "fahrenheit": True})
wf.update()
ok(wf.data and wf.data.temp == 39.5 and wf.data.imperial, "Pogoda: stopnie Fahrenheita")
wn = WeatherScreen({"city": "Nigdzie"})
wn.update()
ok(wn.error and wn.error.title == "Nie znaleziono miejscowości" and WeatherScreen.missing({}) == "Wpisz miejscowość",
   "Pogoda: zła albo pusta miejscowość")
_old2 = TMP / "old2.json"
_old2.write_text(json.dumps({"air": {"city": "Gdańsk"}}), encoding="utf-8")
ok(config.load(_old2)["weather"]["city"] == "Gdańsk", "Pogoda: miejscowość przejęta z ekranu powietrza")

# ============================================================ czujniki Windows (logika)
from smalltv import winsensors as wsn  # noqa: E402
zf = wsn.ZoneFilter()
t0 = 1000.0
ok(zf.feed({r"\_TZ.TZ00": 27.85}, 5, t0) is None, "Czujniki: atrapa 27,8°C nie jest pokazywana")
ok(zf.feed({r"\_TZ.TZ00": 27.85, r"\_TZ.CPUZ": 48.0}, 5, t0) == 48.0, "Czujniki: prawdziwa strefa CPU")
zf.feed({r"\_TZ.CPUZ": 52.0}, 60, t0 + 30)
ok(zf.feed({r"\_TZ.CPUZ": 47.0}, 10, t0 + 60) == 47.0, "Czujniki: zmienna temperatura jest pokazywana")
zs = wsn.ZoneFilter()
zs.feed({"Z": 45.0}, 5, t0)
zs.feed({"Z": 45.0}, 90, t0 + 300)
ok(zs.feed({"Z": 45.0}, 40, t0 + 700) is None and "Z" in zs.dead, "Czujniki: stała wartość mimo obciążenia odrzucona")
ok(wsn.ZoneFilter().feed({"X": 150.0, "Y": -3.0}, 5, t0) is None, "Czujniki: wartości spoza zakresu")
tag = wsn.luid_tag(0, 0xC3A5)
eng = {f"pid_1_{tag.upper().replace('LUID_0X', 'luid_0x')}_phys_0_eng_0_engtype_3D": 30.0,
       f"pid_2_{tag}_phys_0_eng_0_engtype_3D": 25.0,
       f"pid_2_{tag}_phys_0_eng_5_engtype_VideoDecode": 70.0,
       "pid_3_luid_0x00000000_0x0000AAAA_phys_0_eng_0_engtype_3D": 99.0}
ok(tag == "luid_0x00000000_0x0000c3a5" and wsn.gpu_load(eng, tag) == 70.0, "Czujniki: obciążenie karty jak w Menedżerze zadań")
ok(wsn.vram_used({f"{tag}_phys_0": 2.0 * 2**30, "luid_0x0_0x1_phys_0": 5.0}, tag) == 2.0 * 2**30, "Czujniki: zajęta pamięć karty")
ok(wsn.WindowsSensors().read(10) == {} if os.name != "nt" else isinstance(wsn.WindowsSensors().read(10), dict),
   "Czujniki: odczyt nie wywraca się na tym systemie")

an = AirScreen({"city": "Nigdzie"})
an.update()
ok(an.error and an.error.title == "Nie znaleziono miejscowości", "Powietrze: zła miejscowość")

# ============================================================ kalendarz
tz = cal.get_tz("Europe/Warsaw")
d0 = datetime.now(tz).date()
mon = d0 - timedelta(days=d0.weekday())  # poniedziałek tego tygodnia
f = lambda d: d.strftime("%Y%m%d")  # noqa: E731
ex = mon + timedelta(days=7)  # wykluczony poniedziałek za tydzień
ov = mon + timedelta(days=14)
ICS = {"text": "\r\n".join([
    "BEGIN:VCALENDAR", "VERSION:2.0",
    "BEGIN:VEVENT", "UID:w1", f"DTSTART;TZID=Europe/Warsaw:{f(mon)}T100000",
    f"DTEND;TZID=Europe/Warsaw:{f(mon)}T113000", "RRULE:FREQ=WEEKLY;BYDAY=MO,WE;COUNT=12",
    f"EXDATE;TZID=Europe/Warsaw:{f(ex)}T100000", "SUMMARY:Zajęcia\\, sala 5",
    "BEGIN:VALARM", "TRIGGER:-PT15M", "SUMMARY:alarm", "END:VALARM", "END:VEVENT",
    "BEGIN:VEVENT", "UID:w1", f"RECURRENCE-ID;TZID=Europe/Warsaw:{f(ov)}T100000",
    f"DTSTART;TZID=Europe/Warsaw:{f(ov)}T120000", f"DTEND;TZID=Europe/Warsaw:{f(ov)}T130000",
    "SUMMARY:Zajęcia przeniesione", "END:VEVENT",
    "BEGIN:VEVENT", "UID:a1", f"DTSTART;VALUE=DATE:{f(d0 + timedelta(days=2))}",
    f"DTEND;VALUE=DATE:{f(d0 + timedelta(days=3))}", "SUMMARY:Cały dzień", "END:VEVENT",
    "BEGIN:VEVENT", "UID:o1", f'DTSTART;TZID="Central European Standard Time":{f(d0 + timedelta(days=1))}T090000',
    "DURATION:PT1H", "SUMMARY:Outlook ze strefą", "LOCATION:Sala 1", "END:VEVENT",
    "BEGIN:VEVENT", "UID:c1", f"DTSTART:{f(d0 + timedelta(days=1))}T080000Z", "SUMMARY:Odwołane",
    "STATUS:CANCELLED", "END:VEVENT",
    "BEGIN:VEVENT", "UID:m1", f"DTSTART;TZID=Europe/Warsaw:{f(d0)}T180000", "RRULE:FREQ=MONTHLY;BYDAY=1FR",
    "SUMMARY:Pierwszy piątek", "END:VEVENT",
    "BEGIN:VEVENT", "UID:long", "DTSTART;TZID=Europe/Warsaw:20200101T070000", "RRULE:FREQ=DAILY;UNTIL=20200110T000000Z",
    "SUMMARY:Stare codzienne", "END:VEVENT",
    "END:VCALENDAR"]) + "\r\n"}
evs = cal.parse_ics(ICS["text"])
ok(len(evs) == 7 and evs[0].summary == "Zajęcia, sala 5", "Kalendarz: parsowanie (VALARM, escape, 7 wydarzeń)")
ws = datetime.combine(mon, datetime.min.time(), tz)
occ = cal.occurrences(evs, ws, ws + timedelta(days=28))
zaj = [o for o in occ if o.summary.startswith("Zajęcia")]
starts = [o.start.astimezone(tz) for o in zaj]
ok(len(zaj) == 7 and all(s.hour in (10, 12) for s in starts) and all(s.weekday() in (0, 2) for s in starts),
   f"Kalendarz: tygodniowe MO,WE z wyjątkiem i przeniesieniem ({len(zaj)})")
ok(not any(s.date() == ex for s in starts) and any(o.summary == "Zajęcia przeniesione" for o in zaj)
   and not any(s.date() == ov and s.hour == 10 for s in starts), "Kalendarz: EXDATE i RECURRENCE-ID")
ok(any(o.summary == "Outlook ze strefą" and o.start.astimezone(tz).hour == 9 and o.end - o.start == timedelta(hours=1)
       for o in occ), "Kalendarz: strefa Windows + DURATION")
ok(not any(o.summary == "Odwołane" for o in occ) and not any(o.summary == "Stare codzienne" for o in occ),
   "Kalendarz: odwołane i zakończone pominięte")
fr = [o for o in occ if o.summary == "Pierwszy piątek"]
ok(all(o.start.astimezone(tz).weekday() == 4 and o.start.astimezone(tz).day <= 7 for o in fr), "Kalendarz: 1. piątek miesiąca")
csn = cal.CalendarScreen({"urls": [U(news_s) + "/cal.ics"]})
csn.update()
ok(csn.events and csn.render(utc()).size == (240, 240) and "wydarzeń" in csn.summary(), "Kalendarz: ekran z linku")
lab, cnt = cal.when_label(cal.Occurrence("x", "", utc() + timedelta(minutes=30), utc() + timedelta(hours=1), False), utc())
ok(cnt == "za 29 min" or cnt == "za 30 min", f"Kalendarz: odliczanie ({cnt})")

# ============================================================ odliczanie
t1, t2, t3 = parse_target("Obrona | 2030-02-15"), parse_target("Wyjazd 01.07.2031"), parse_target("bez daty")
ok(t1.day == date(2030, 2, 15) and t1.name == "Obrona" and t2.day == date(2031, 7, 1) and t2.name == "Wyjazd"
   and t3 is None, "Odliczanie: formaty dat")
cd = CountdownScreen({"items": ["Stare | 2001-01-01", "Przyszłe | 2099-01-01"]})
ok(cd.active() and "Przyszłe" in cd.summary() and "Stare" not in cd.summary(), "Odliczanie: tylko przyszłe")

# ============================================================ hooki Claude Code
sp = TMP / "claude_settings.json"
sp.write_text(json.dumps({"model": "opus", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "moje"}]}]}}))
alert_mod.install_hooks(47999, path=sp)
d = json.loads(sp.read_text())
ok(d["model"] == "opus" and len(d["hooks"]["Stop"]) == 2 and d["hooks"]["Notification"][0]["matcher"] == ""
   and alert_mod.hooks_installed(sp) and (TMP / "settings.json.bak-smalltv").exists(), "Hooki: instalacja z zachowaniem")
alert_mod.install_hooks(47999, path=sp)
ok(len(json.loads(sp.read_text())["hooks"]["Stop"]) == 2, "Hooki: ponowna instalacja bez duplikatów")
alert_mod.uninstall_hooks(sp)
d = json.loads(sp.read_text())
ok(d == {"model": "opus", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "moje"}]}]}},
   "Hooki: odinstalowanie przywraca stan")
ev = alert_mod.event_from_hook({"hook_event_name": "Notification", "cwd": "C:\\Projekty\\gra",
                                "message": "Claude needs your permission to use Bash"})
ok(ev.kind == "notification" and ev.project == "gra" and "potrzebuje zgody" in alert_mod.localize_message(ev.message),
   "Hooki: tłumaczenie zdarzenia")

# ============================================================ lokalny serwer
got = []
srv_port = socket.socket()
srv_port.bind(("127.0.0.1", 0))
port = srv_port.getsockname()[1]
srv_port.close()
srv = LocalServer(port, on_hook=got.append, on_open=lambda: got.append("open"))
ok(srv.start() and not LocalServer(port, lambda p: None, lambda: None).start(), "Serwer: start i blokada drugiej kopii")
ok(other_instance_running(port), "Serwer: wykrycie działającej kopii")
import urllib.request  # noqa: E402
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
op.open(urllib.request.Request(f"http://127.0.0.1:{port}/claude-hook?src=x", method="POST",
                               data=json.dumps({"hook_event_name": "Stop", "cwd": "/a/b"}).encode()), timeout=3)
op.open(urllib.request.Request(f"http://127.0.0.1:{port}/open", method="POST", data=b"{}"), timeout=3)
ok(got and got[0].get("hook_event_name") == "Stop" and got[1] == "open", "Serwer: hook i otwieranie ustawień")
srv.stop()

# ============================================================ silnik
cfg = config.defaults()
cfg["device_host"] = U(tv_s).replace("http://", "")
cfg["enabled"] = {k: False for k in BY_KEY}
cfg["enabled"].update(countdown=True, news=True)
cfg["countdown"]["items"] = ["Test | 2099-01-01"]
cfg["news"]["feeds"] = [U(news_s) + "/rss.xml"]
TV["files"].update({"claude_usage_a.jpg": b"x", "smalltv_pc.jpg": b"x", "moje_zdjecie.jpg": b"x"})
e = Engine(cfg)
e._rebuild(cfg)
ok([s.key for s in e.screens] == ["news", "countdown"], "Silnik: tylko włączone i skonfigurowane ekrany")
e._step()
ok(set(TV["deletes"]) == {"claude_usage_a.jpg", "smalltv_pc.jpg"} and "moje_zdjecie.jpg" in TV["files"],
   "Silnik: sprząta tylko swoje stare pliki")
ok(TV["uploads"] == ["stv_news_a.jpg"] and TV["sets"][-1] == {"img": "/image//stv_news_a.jpg"}
   and {"theme": "4"} in TV["sets"], "Silnik: pierwszy ekran wysłany i wybrany")
e._step()
ok(TV["uploads"][-1] == "stv_countdown_a.jpg" and e.shown == "stv_countdown_a.jpg", "Silnik: rotacja")
n = len(TV["uploads"])
e._step()  # newsy: kolejny nagłówek -> nowa treść, plik nie jest wyświetlany -> nadpisz ten sam
ok(TV["uploads"][-1] == "stv_news_a.jpg" and len(TV["uploads"]) == n + 1, "Silnik: zmieniony ekran nadpisuje swój plik")
e._step()
ok(len(TV["uploads"]) == n + 1 and TV["sets"][-1] == {"img": "/image//stv_countdown_a.jpg"},
   "Silnik: niezmieniony ekran tylko wybrany")
# jeden ekran: zmiana treści wyświetlanego -> plik b, potem usunięcie a
cfg1 = json.loads(json.dumps(cfg))
cfg1["enabled"]["countdown"] = False
e.apply_config(cfg1)
e._rebuild(e._pending)
e._pending = None
e.shown = "stv_news_a.jpg"
e._step()
ok(TV["uploads"][-1] == "stv_news_b.jpg" and "stv_news_a.jpg" in TV["deletes"] and e.shown == "stv_news_b.jpg",
   "Silnik: wyświetlany plik nie jest nadpisywany (a/b)")
# powiadomienie przerywa rotację
e.push_alert(alert_mod.AlertEvent("stop", "proj"))
e._step()
ok(e.shown.startswith("stv_alert_") and e.status.screen == "powiadomienie Claude Code", "Silnik: powiadomienie")
e.alert = (e.alert[0], time.time() - 1)
e._step()
ok(e.shown.startswith("stv_news_"), "Silnik: po powiadomieniu wraca rotacja")
# pokaż teraz ekran spoza rotacji
cfg1["countdown"]["items"] = ["X | 2099-01-01"]
e.show_now("countdown", 30)
e._step()
ok(e.shown.startswith("stv_countdown_"), "Silnik: 'pokaż teraz' także dla ekranu spoza rotacji")
e.pinned = ("countdown", time.time() - 1)
e._step()
ok([s.key for s in e.screens] == ["news"], "Silnik: po 'pokaż teraz' rotacja wraca do normy")
# urządzenie znika -> po 3 próbach wyszukiwanie i nowy adres
tv2 = serve(TvH)
moved = U(tv2).replace("http://", "")
core.discover = lambda *a, **k: [(moved, '{"m":"SmallTV-PRO"}')]
changes = []
e.on_config_change = changes.append
tv_s.shutdown()
tv_s.server_close()
for _ in range(3):
    e.retry_at = 0
    e._step()
ok(e.tv.address == moved and changes and changes[-1]["device_host"] == moved, "Silnik: ekran zmienił IP -> znaleziony")
e.retry_at = 0
e._step()
ok(e.status.state == "ok" and e.shown, "Silnik: działa pod nowym adresem")
# pauza i brak ekranów
e2 = Engine(dict(config.defaults(), device_host="", auto_discover=False))
e2.start()
time.sleep(0.5)
ok(e2.status.state == "error", "Silnik: brak adresu -> stan błędu")
e2.apply_config(dict(config.defaults(), paused=True))
time.sleep(0.5)
ok(e2.status.state == "paused", "Silnik: pauza")
e2.stop()

# ============================================================ obrazki i GIF-y
from PIL import ImageDraw  # noqa: E402
from smalltv.screens import gallery as gal  # noqa: E402
gdir = TMP / "gify"
gdir.mkdir()
_fr = []
for i in range(40):
    im = Image.new("RGB", (480, 360), (i * 6, 40, 200 - i * 4))
    ImageDraw.Draw(im).ellipse((i * 9, 100, i * 9 + 140, 240), fill=(255, 255, 255))
    _fr.append(im)
_fr[0].save(gdir / "kot.gif", save_all=True, append_images=_fr[1:], duration=60, loop=0)
Image.new("RGB", (1000, 600), (20, 160, 90)).save(gdir / "zdjecie.jpg")
(gdir / "notatka.txt").write_text("x")
ok(gal.expand_items([str(gdir), "https://giphy.com/gifs/cat-funny-JIX9t2j0ZTN9S", "# komentarz"]) ==
   [str(gdir / "kot.gif"), str(gdir / "zdjecie.jpg"), "https://media.giphy.com/media/JIX9t2j0ZTN9S/giphy.gif"],
   "Obrazki: folder, link Giphy, komentarze")
_d, _ext, _prev, _k = gal.prepare(str(gdir / "kot.gif"), True, 120)
with Image.open(io.BytesIO(_d)) as _im:
    ok(_ext == "gif" and len(_d) <= 120 * 1024 * 1.15 and _im.size == (240, 240) and _im.n_frames >= 2
       and _im.info.get("loop") == 0, f"Obrazki: GIF przycięty i zmniejszony ({len(_d) // 1024} KB, {_im.n_frames} kl.)")
_d2, _ext2, _prev2, _k2 = gal.prepare(str(gdir / "zdjecie.jpg"), False, 300)
ok(_ext2 == "jpg" and _prev2.size == (240, 240) and _prev2.getpixel((120, 5)) == (7, 7, 9),
   "Obrazki: zdjęcie z czarnymi pasami (bez przycinania)")
ok(gal.GalleryScreen.missing({}) and not gal.GalleryScreen.missing({"items": ["a.gif"]}), "Obrazki: brak listy")
gb = gal.GalleryScreen({"items": [str(gdir / "brak.gif"), str(gdir / "zdjecie.jpg")]})
gb.update()
ok(gb.current and gb.current.ext == "jpg", "Obrazki: brakujący plik pominięty")

tv2 = serve(TvH)
TV.update(files={}, sets=[], deletes=[], uploads=[], down=False, quirk=None)
cfg3 = config.defaults()
cfg3["device_host"] = U(tv2).replace("http://", "")
cfg3["enabled"] = {k: False for k in BY_KEY}
cfg3["enabled"]["gallery"] = True
cfg3["gallery"] = dict(cfg3["gallery"], items=[str(gdir / "kot.gif"), str(gdir / "zdjecie.jpg")], seconds=25)
e3 = Engine(cfg3)
e3._rebuild(cfg3)
w1 = e3._step()
gif_name = TV["uploads"][-1] if TV["uploads"] else ""
ok(gif_name.endswith(".gif") and TV["types"].get(gif_name) == "image/gif" and TV["sets"][-1] == {"img": f"/image//{gif_name}"}
   and w1 == 25, "Silnik: GIF wysłany jako .gif i pokazany przez ustawiony czas")
e3._step()
ok(TV["uploads"][-1].endswith(".jpg") and len(TV["uploads"]) == 2, "Silnik: potem zdjęcie jako JPG")
e3._step()
ok(len(TV["uploads"]) == 2 and TV["sets"][-1] == {"img": f"/image//{gif_name}"}, "Silnik: GIF nie jest wysyłany drugi raz")
cfg4 = copy.deepcopy(cfg3)
cfg4["gallery"]["items"] = [str(gdir / "zdjecie.jpg")]
e3._rebuild(cfg4)
e3._step()
ok(gif_name in TV["deletes"] and gif_name not in TV["files"], "Silnik: usunięty z listy GIF znika z pamięci ekranu")
# SmallTV Ultra: motyw albumu 3 i ścieżka /image/ z jednym ukośnikiem (jak w dokumentacji Ultry)
TV.update(files={}, sets=[], deletes=[], uploads=[], vjson='{"m": "SmallTV-Ultra","v":"Ultra-V9.0.43"}')
e4 = Engine(cfg3)
e4._rebuild(cfg3)
e4._step()
ok({"theme": "3"} in TV["sets"] and TV["sets"][-1]["img"].startswith("/image/stv_gallery_")
   and "//" not in TV["sets"][-1]["img"], f"Silnik: SmallTV Ultra ({TV['sets'][-1]})")
TV["vjson"] = None
# za mało miejsca na GIF: komunikat, bez szukania ekranu od nowa, od razu następny obrazek
TV.update(files={}, sets=[], deletes=[], uploads=[], free=40_000)
e5 = Engine(cfg3)
e5._rebuild(cfg3)
w5 = e5._step()
ok(not any(u.endswith(".gif") for u in TV["uploads"]) and e5.failures == 0 and w5 == 1.0
   and "miejsca" in e5.status.text, f"Silnik: za mało miejsca na GIF ({e5.status.text})")
e5._step()
ok(TV["uploads"] and TV["uploads"][-1].endswith(".jpg"), "Silnik: po odrzuconym GIF-ie idzie zdjęcie")
TV["free"] = 1_200_000
from smalltv.screens.alert import AlertEvent as _AE  # noqa: E402
ok(gal.alert_media(_AE("stop", "x"), {"gif_stop": str(gdir / "kot.gif")}).ext == "gif"
   and gal.alert_media(_AE("notification", "x"), {"gif_stop": str(gdir / "kot.gif")}) is None,
   "Powiadomienia: własny GIF po zakończeniu zadania")

# ============================================================ BIG DATE, czujnik CPU, opisy ekranów
from smalltv.screens.bigdate import BigDateScreen, render_bigdate  # noqa: E402
ok(render_bigdate(datetime(2026, 12, 3, 12, tzinfo=timezone.utc)).size == (240, 240)
   and "bigdate" in config.defaults()["order"], "BIG DATE: ekran")
from smalltv import cpusensor  # noqa: E402
ok(cpusensor.pick_cpu_temp({"Core #1": 50.0, "Core (Tctl/Tdie)": 61.5, "CCD1 (Tdie)": 58.0}) == 61.5
   and cpusensor.pick_cpu_temp({"Core #1": 50.0, "Core #2": 55.0}) == 55.0
   and cpusensor.pick_cpu_temp({"X": 0.0}) is None, "Czujnik CPU: wybór temperatury")
ok(all(isinstance(getattr(c, a), str) for c in BY_KEY.values() for a in ("NAME", "DESCRIPTION", "HELP"))
   and all(isinstance(l, tuple) and len(l) == 2 for c in BY_KEY.values() for l in c.LINKS),
   "Ekrany: opisy są tekstem")
ok(_i18n._("Stan: {text}", text="x") == "Stan: x", "Język: parametr {text} w tłumaczeniu")
# GIF w najprostszej postaci (dekoder SmallTV): globalna paleta, pełne klatki, bez przezroczystości
_b = _d
_pos, _full, _fr, _lct, _tr = 13 + 3 * (2 ** ((_b[10] & 7) + 1)), 0, 0, 0, 0
while _b[_pos] != 0x3B:
    if _b[_pos] == 0x21:
        if _b[_pos + 1] == 0xF9:
            _tr += _b[_pos + 3] & 1
        _pos += 2
        while _b[_pos]:
            _pos += _b[_pos] + 1
        _pos += 1
    else:
        _geo = [int.from_bytes(_b[_pos + 1 + i * 2:_pos + 3 + i * 2], "little") for i in range(4)]
        _fr += 1
        _full += _geo == [0, 0, 240, 240]
        _lct += _b[_pos + 9] >> 7
        _pos += 11
        while _b[_pos]:
            _pos += _b[_pos] + 1
        _pos += 1
ok(_b[10] & 0x80 and _fr >= 2 and _full == _fr and not _lct and not _tr,
   f"Obrazki: GIF prosty dla SmallTV ({_fr} pełnych klatek, jedna paleta)")

# ============================================================ wszystkie ekrany demo
from smalltv.app import render_demos  # noqa: E402
ok(render_demos(TMP / "demo") >= 25, "Demo: wszystkie ekrany się rysują")
n3 = render_demos(TMP / "demo3", ["pl", "en", "zh"])
ok(n3 >= 75 and len(list((TMP / "demo3").glob("*_zh.png"))) * 3 == n3, "Demo: ekrany w trzech językach")

# ============================================================ języki
import string  # noqa: E402
from i18n_keys import collect  # noqa: E402
from smalltv import i18n  # noqa: E402
from smalltv.i18n_data import TR  # noqa: E402
_bare = []
keys, _dyn = collect(_bare)
ok(not _bare, f"Tłumaczenia: komunikaty błędów przechodzą przez _(){' ' + repr(_bare[:3]) if _bare else ''}")
missing = [k for k in keys if k not in TR or not TR[k].get("en") or not TR[k].get("zh")]
ok(not missing, f"Tłumaczenia: komplet en/zh ({len(keys)} tekstów){' brak: ' + repr(missing[:5]) if missing else ''}")
fmt = string.Formatter()


def _ph(s):
    return sorted(x[1] for x in fmt.parse(s) if x[1])


bad = [k for k, v in TR.items() for lang in ("en", "zh") if _ph(k) != _ph(v.get(lang, ""))]
ok(not bad, f"Tłumaczenia: te same parametry {{…}}{' źle: ' + repr(bad[:3]) if bad else ''}")
stale = [k for k in TR if k not in keys]
ok(not stale, f"Tłumaczenia: brak nieużywanych wpisów{' ' + repr(stale[:3]) if stale else ''}")
i18n.set_language("en")
ok(i18n._("Zapisz") == "Save" and i18n.plural(3, "days") == "3 days" and i18n.ago(datetime.now(timezone.utc)
   - timedelta(minutes=5), datetime.now(timezone.utc)) == "5 min ago", "Język: angielski")
i18n.set_language("zh")
ok(i18n._("Zapisz") == "保存" and "天" in i18n.plural(3, "days"), "Język: chiński")
from smalltv import core as _core  # noqa: E402
ok(_core.wrap("这是一个很长的中文句子用来测试按字符换行是否正常工作", "semibold", 15, 120).__len__() >= 2,
   "Język: chiński tekst łamany po znakach")
i18n.set_language("pl")
ok(i18n._("Zapisz") == "Zapisz" and i18n.fmt_num(1234.5) == "1 234,5", "Język: polski")
_old = TMP / "old.json"
_old.write_text(json.dumps({"device_host": "1.2.3.4"}), encoding="utf-8")
ok(config.load(_old)["language"] == "pl" and config.load(_old)["device_host"] == "1.2.3.4",
   "Język: aktualizacja z 1.0 zostawia polski")
ok(config.first_run_defaults("zh")["news"]["feeds"] != config.first_run_defaults("pl")["news"]["feeds"],
   "Język: domyślne newsy zależne od języka")

# ============================================================ licencja
lic = (ROOT / "LICENSE").read_text(encoding="utf-8")
ok("MIT License" in lic and "mmilewiczz" in lic
   and (ROOT / "smalltv" / "assets" / "LICENSE.txt").read_text(encoding="utf-8") == lic,
   "Licencja: MIT, kopia w aplikacji zgodna")
from smalltv import theme  # noqa: E402
ok(all(theme.flag(c).size == (30, 20) for c in ("pl", "en", "zh")), "Wygląd: flagi")
from smalltv.tray import icon_image  # noqa: E402
ok(all(icon_image(s).size == (64, 64) for s in ("ok", "warn", "error", "paused")), "Tray: ikony stanu")

print(f"\n{sum(RESULTS)}/{len(RESULTS)} OK")
sys.exit(0 if all(RESULTS) else 1)
