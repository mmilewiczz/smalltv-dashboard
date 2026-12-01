# -*- coding: utf-8 -*-
"""Test działania gotowej aplikacji (.exe) na żywo: udawany SmallTV + prawdziwe źródła z internetu.
Użycie: python tests/smoke_exe.py ŚCIEŻKA_DO_EXE KATALOG_NA_OBRAZKI"""
import io
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psutil
from PIL import Image

EXE, OUT = sys.argv[1], Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
TV = {"files": {}, "uploads": [], "sets": []}


class TvH(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="text/html"):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == "/v.json":
            return self.send(200, '{"m":"SmallTV-PRO","v":"Pro-V3.3.68"}', "application/json")
        if u.path == "/set":
            TV["sets"].append(q)
            return self.send(200, "OK")
        if u.path == "/filelist":
            return self.send(200, "".join(f"<td>{n}</td>" for n in TV["files"]) or "Empty")
        if u.path == "/delete":
            TV["files"].pop(q["file"].split("/")[-1], None)
            return self.send(200, "OK")
        self.send(404, "nf")

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        m = re.search(rb'filename="([^"]+)"\r\nContent-Type: image/jpeg\r\n\r\n(.*)\r\n--', raw, re.S)
        name, data = m.group(1).decode(), m.group(2)
        TV["files"][name] = data
        TV["uploads"].append(name)
        Image.open(io.BytesIO(data)).save(OUT / f"{len(TV['uploads']):02d}_{name.replace('.jpg', '.png')}")
        self.send(200, "OK")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


srv = ThreadingHTTPServer(("127.0.0.1", 0), TvH)
threading.Thread(target=srv.serve_forever, daemon=True).start()
data = Path(tempfile.mkdtemp(prefix="smoke-"))
port = free_port()
enabled = {k: False for k in ("claude", "pc", "media", "news", "steam", "calendar", "countdown", "air", "github")}
enabled.update(pc=True, news=True, countdown=True, air=True)
cfg = {"device_host": f"127.0.0.1:{srv.server_port}", "rotate_seconds": 5, "enabled": enabled,
       "countdown": {"items": ["Test | 2099-01-01"]}, "air": {"city": "Kraków"},
       "alerts": {"port": port, "seconds": 6}, "first_run_done": True}
(data / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
env = dict(os.environ, SMALLTV_DATA_DIR=str(data))
proc = subprocess.Popen([EXE, "--background"], env=env)
res, ok = [], True


def check(cond, msg):
    global ok
    ok &= bool(cond)
    res.append(("OK   " if cond else "FAIL ") + msg)


try:
    deadline = time.time() + 60
    want = {"stv_pc", "stv_news", "stv_countdown", "stv_air"}
    while time.time() < deadline:
        got = {re.sub(r"_[ab]\.jpg$", "", n) for n in TV["uploads"]}
        if want <= got:
            break
        time.sleep(1)
    got = {re.sub(r"_[ab]\.jpg$", "", n) for n in TV["uploads"]}
    check(want <= got, f"ekrany wysłane na SmallTV: {sorted(got)}")
    check({"theme": "4"} in TV["sets"], "motyw albumu ustawiony")
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    op.open(urllib.request.Request(f"http://127.0.0.1:{port}/claude-hook", method="POST", data=json.dumps(
        {"hook_event_name": "Stop", "cwd": "C:\\\\x\\\\projekt"}).encode()), timeout=5)
    t0 = time.time()
    while time.time() - t0 < 10 and not any(n.startswith("stv_alert") for n in TV["uploads"]):
        time.sleep(0.5)
    check(any(n.startswith("stv_alert") for n in TV["uploads"]), "powiadomienie z Claude Code wyświetlone")
    p = psutil.Process(proc.pid)
    procs = [p] + p.children(recursive=True)
    for x in procs:
        x.cpu_percent(None)
    time.sleep(20)
    cpu = sum(x.cpu_percent(None) for x in procs if x.is_running()) / psutil.cpu_count()
    rss = sum(x.memory_info().rss for x in procs if x.is_running()) / 2**20
    res.append(f"INFO zużycie: RAM {rss:.0f} MB, CPU średnio {cpu:.2f}% (20 s, {len(procs)} proces/y)")
    check(rss < 250, "pamięć poniżej 250 MB")
    log = (data / "app.log").read_text(encoding="utf-8", errors="replace")
    errors = [ln for ln in log.splitlines() if " ERROR " in ln]
    check(not errors, f"brak błędów w logu ({len(errors)})")
    res.append("INFO log aplikacji (ostatnie linie):")
    res += ["     " + ln for ln in log.splitlines()[-25:]]
    check(proc.poll() is None, "aplikacja nadal działa")
finally:
    for x in [proc.pid]:
        try:
            pp = psutil.Process(x)
            for c in pp.children(recursive=True):
                c.kill()
            pp.kill()
        except psutil.Error:
            pass
print("\n".join(res))
print("WYNIK:", "OK" if ok else "BŁĄD")
sys.exit(0 if ok else 1)
