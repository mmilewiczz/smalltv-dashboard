# -*- coding: utf-8 -*-
"""Mały serwer HTTP tylko na 127.0.0.1: odbiera hooki Claude Code i pilnuje jednej kopii aplikacji."""
from __future__ import annotations

import json
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable, Optional

from . import __version__
from .core import log

APP_ID = "smalltv-dashboard"


class _Handler(BaseHTTPRequestHandler):
    server_version = f"{APP_ID}/{__version__}"

    def log_message(self, *a):
        pass

    def _reply(self, code: int, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/ping"):
            return self._reply(200, {"app": APP_ID, "version": __version__})
        self._reply(404, {"error": "not found"})

    def do_POST(self):
        n = min(int(self.headers.get("Content-Length") or 0), 1_000_000)
        raw = self.rfile.read(n) if n else b""
        cb = self.server.callbacks  # type: ignore[attr-defined]
        if self.path.startswith("/claude-hook"):
            try:
                payload = json.loads(raw.decode("utf-8", "replace") or "{}")
            except ValueError:
                payload = {}
            try:
                cb["hook"](payload)
            except Exception:  # noqa: BLE001
                log.exception("Hook Claude Code")
            return self._reply(200, {"ok": True})
        if self.path.startswith("/open"):
            cb["open"]()
            return self._reply(200, {"ok": True})
        self._reply(404, {"error": "not found"})


class _ExclusiveServer(ThreadingHTTPServer):
    """Na Windows SO_REUSEADDR pozwala drugiemu procesowi zająć ten sam port - wyłączamy to."""
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        import socket
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            try:
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            except OSError:
                pass
        super().server_bind()


class LocalServer:
    def __init__(self, port: int, on_hook: Callable[[dict], None], on_open: Callable[[], None]):
        self.port = port
        self.httpd: Optional[ThreadingHTTPServer] = None
        self.callbacks = {"hook": on_hook, "open": on_open}

    def start(self) -> bool:
        """False, gdy port jest zajęty (np. działa już inna kopia aplikacji)."""
        try:
            self.httpd = _ExclusiveServer(("127.0.0.1", self.port), _Handler)
        except OSError:
            return False
        self.httpd.daemon_threads = True
        self.httpd.callbacks = self.callbacks  # type: ignore[attr-defined]
        threading.Thread(target=self.httpd.serve_forever, name="smalltv-server", daemon=True).start()
        return True

    def stop(self):
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()


def _opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def other_instance_running(port: int) -> bool:
    try:
        with _opener().open(f"http://127.0.0.1:{port}/ping", timeout=2) as r:
            return json.loads(r.read().decode()).get("app") == APP_ID
    except Exception:  # noqa: BLE001
        return False


def ask_other_to_open(port: int) -> bool:
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/open", data=b"{}", method="POST")
        with _opener().open(req, timeout=3):
            return True
    except Exception:  # noqa: BLE001
        return False
