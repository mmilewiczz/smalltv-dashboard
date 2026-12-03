# -*- coding: utf-8 -*-
"""Silnik: rotacja ekranów, wysyłka na SmallTV, powiadomienia. Działa w osobnym wątku i głównie śpi."""
from __future__ import annotations

import copy
import hashlib
import re
import threading
import time
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from . import core
from .core import DeviceError, FileRejected, Media, Screen, SmallTV, log, to_jpeg, utcnow
from .i18n import _
from .screens import BY_KEY
from .screens.alert import AlertEvent, render_alert

OUR_FILES = re.compile(r"(?:stv|smalltv)_[a-z0-9_]+\.(?:jpg|gif)|claude_usage_[ab]\.jpg")


@dataclass
class Status:
    state: str = "starting"      # starting | ok | warn | error | paused
    text: str = ""
    screen: str = ""
    device: str = ""


@dataclass
class Slot:
    name: str
    digest: str
    ts: float


class Engine(threading.Thread):
    def __init__(self, cfg: dict, on_status: Optional[Callable[[Status], None]] = None,
                 on_config_change: Optional[Callable[[dict], None]] = None):
        super().__init__(name="smalltv-engine", daemon=True)
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stopped = threading.Event()
        self._pending: Optional[dict] = copy.deepcopy(cfg)
        self.on_status = on_status
        self.on_config_change = on_config_change
        self.cfg: dict = {}
        self.screens: List[Screen] = []
        self.tv: Optional[SmallTV] = None
        self.status = Status()
        # stan rotacji
        self.idx = -1
        self.alert: Optional[Tuple[AlertEvent, float]] = None
        self.pinned: Optional[Tuple[str, float]] = None
        # stan urządzenia
        self.slots: Dict[str, Slot] = {}
        self.doomed: List[str] = []
        self.rejected: Dict[str, Tuple[float, str]] = {}  # pliki odrzucone przez ekran (np. brak miejsca)   # nasze pliki na ekranie do usunięcia (np. GIF-y wyrzucone z listy)
        self.shown: Optional[str] = None
        self.device_ready = False
        self.retry_at = 0.0
        self.failures = 0
        self.last_discovery = 0.0

    # ------------------------------------------------------------ API (dowolny wątek)
    def apply_config(self, cfg: dict):
        with self._lock:
            self._pending = copy.deepcopy(cfg)
        self._wake.set()

    def show_now(self, key: str, seconds: float = 60):
        with self._lock:
            self.pinned = (key, time.time() + seconds)
            self.idx = -1 if key not in [s.key for s in self.screens] else self.idx
        self._wake.set()

    def push_alert(self, ev: AlertEvent):
        secs = float((self.cfg.get("alerts") or {}).get("seconds") or 45)
        with self._lock:
            self.alert = (ev, time.time() + secs)
        self._wake.set()

    def stop(self):
        self._stopped.set()
        self._wake.set()

    def invalidate(self, delay: float = 0.0):
        """Coś innego zmieniło obraz na ekranie (np. test z ustawień) - przy następnym kroku ustaw wszystko od nowa."""
        with self._lock:
            self.shown = None
            self.device_ready = False
            self.retry_at = time.time() + delay
        self._wake.set()

    def screen_keys(self) -> List[str]:
        return [s.key for s in self.screens]

    def summaries(self) -> Dict[str, str]:
        out = {}
        for s in list(self.screens):
            try:
                out[s.key] = s.summary()
            except Exception:  # noqa: BLE001
                out[s.key] = ""
        return out

    # ------------------------------------------------------------ wewnętrzne
    def _set_status(self, state: str, text: str, screen: str = ""):
        st = Status(state, text, screen or self.status.screen, self.tv.address if self.tv else "")
        if st != self.status:
            self.status = st
            if self.on_status:
                try:
                    self.on_status(st)
                except Exception:  # noqa: BLE001
                    log.exception("on_status")

    def _rebuild(self, cfg: dict):
        old_host = self.cfg.get("device_host")
        if cfg.get("language") != self.cfg.get("language"):
            self.screens = []  # nowy język - wszystko rysujemy od nowa
            self.slots.clear()
        # zmieniona lista obrazków / GIF powiadomienia: stare pliki na ekranie do usunięcia (nowe wyślą się same)
        for section in ("gallery", "alerts"):
            if self.cfg and (cfg.get(section) or {}) != (self.cfg.get(section) or {}):
                prefix = "gallery_" if section == "gallery" else "alert_"
                for k in [k for k in self.slots if k.startswith(prefix)]:
                    self.doomed.append(self.slots.pop(k).name)
                for k in [k for k in self.rejected if k.startswith(prefix)]:
                    del self.rejected[k]
        self.cfg = cfg
        screens: List[Screen] = []
        enabled = cfg.get("enabled") or {}
        for key in cfg.get("order") or []:
            cls = BY_KEY.get(key)
            if not cls or not enabled.get(key, False):
                continue
            scfg = cfg.get(key) or {}
            hint = cls.missing(scfg)
            if hint:
                log.info("Ekran %s pominięty: %s", cls.NAME, hint)
                continue
            prev = next((s for s in self.screens if s.key == key and s.cfg == {**cls.DEFAULTS, **scfg}), None)
            try:
                screens.append(prev or cls(scfg))  # niezmieniony ekran zachowuje swoje dane
            except Exception:  # noqa: BLE001
                log.exception("Nie udało się utworzyć ekranu %s", key)
        self.screens = screens
        host = (cfg.get("device_host") or "").strip()
        if host != (old_host or "").strip() or (host and self.tv is None):
            self.tv = SmallTV(host, cfg.get("image_prefix") or "/image//") if host else None
            self.device_ready = False
            self.retry_at = 0.0
            self.failures = 0
        log.info("Ekrany w rotacji: %s", ", ".join(s.key for s in screens) or "(brak)")

    def _discover(self) -> bool:
        if time.time() - self.last_discovery < 120:
            return False
        self.last_discovery = time.time()
        self._set_status("warn", _("Szukam ekranu SmallTV w sieci…"))
        found = core.discover()
        if len(found) == 1:
            host = found[0][0]
            log.info("Znaleziono ekran: %s", host)
            if self.tv is None or self.tv.address != host:
                self.cfg["device_host"] = host
                self.tv = SmallTV(host, self.cfg.get("image_prefix") or "/image//")
                self.device_ready = False
                if self.on_config_change:
                    self.on_config_change(copy.deepcopy(self.cfg))
            self.failures, self.retry_at = 0, 0.0
            return True
        if len(found) > 1:
            self._set_status("warn", _("Znaleziono kilka ekranów - wybierz adres w ustawieniach"))
        else:
            self._set_status("error", _("Nie znaleziono ekranu SmallTV w sieci"))
        return False

    def _setup_device(self):
        assert self.tv
        model = self.tv.detect()
        if model == "ultra" and (self.cfg.get("image_prefix") or "/image//") == "/image//":
            self.tv.prefix = "/image/"  # Ultra: ścieżka jak w jego dokumentacji (ważne dla GIF-ów)
        theme = self.cfg.get("theme", "auto")
        if theme == "auto":
            theme = {"pro": 4, "ultra": 3}.get(model)
        if theme is not None:
            try:
                self.tv.set_theme(int(theme))
            except (DeviceError, ValueError) as e:
                log.warning("Nie przełączono motywu: %s", e)
        listing = self.tv.list_images() or ""
        for name in sorted(set(OUR_FILES.findall(listing))):
            self.tv.delete(name)
        self.slots.clear()
        self.shown = None
        self.device_ready = True
        log.info("SmallTV %s gotowy (model: %s)", self.tv.address, model)

    def _upload(self, key: str, data: bytes, digest: str, min_interval: float,
                ext: str = "jpg") -> Tuple[str, Optional[str]]:
        """Zwraca (plik do pokazania, plik do usunięcia po pokazaniu)."""
        assert self.tv
        now = time.time()
        slot = self.slots.get(key)
        if slot and slot.digest == digest:
            return slot.name, None
        if slot and min_interval and now - slot.ts < min_interval:
            return slot.name, None  # za wcześnie na kolejny zapis do pamięci flash
        if ext == "gif":  # GIF-y są duże - sprawdź najpierw, czy ekran ma miejsce
            sp = self.tv.space()
            if sp and int(sp.get("free") or 0) < len(data) + 20_000:
                raise FileRejected(_("Za mało miejsca na ekranie na GIF: wolne {free} KB, potrzeba {need} KB",
                                    free=int(sp["free"]) // 1024, need=len(data) // 1024 + 20))
        a, b = f"stv_{key}_a.{ext}", f"stv_{key}_b.{ext}"
        name = slot.name if slot and slot.name in (a, b) else a
        if name == self.shown:
            name = b if name == a else a  # wyświetlanego pliku nie nadpisujemy
        self.tv.upload(name, data)
        old = slot.name if slot and slot.name != name else None
        self.slots[key] = Slot(name, digest, now)
        return name, old

    def _display(self, key: str, label: str, img, min_interval: float = 0.0) -> bool:
        if not self.tv:
            return False
        if time.time() < self.retry_at:
            return False
        if isinstance(img, Media):
            data, ext = img.data, img.ext
            if img.slot:
                key = f"{key}_{re.sub(r'[^a-z0-9]', '', img.slot.lower())[:12]}"
        else:
            data, ext = to_jpeg(img), "jpg"
        digest = hashlib.sha1(data).hexdigest()
        rej = self.rejected.get(key)
        if rej and time.time() < rej[0] and (key not in self.slots or self.slots[key].digest != digest):
            self._set_status("warn", rej[1])
            return False  # ten plik ekran niedawno odrzucił - nie próbuj co chwilę
        try:
            if not self.device_ready:
                self._setup_device()
            name, old = self._upload(key, data, digest, min_interval, ext)
            if name != self.shown:
                self.tv.show(name)
                self.shown = name
            if old:
                self.tv.delete(old)
            while self.doomed:
                n = self.doomed.pop()
                if n != self.shown:
                    self.tv.delete(n)
            self.failures = 0
            self._set_status("ok", _("Wyświetlam: {name}", name=label), label)
            return True
        except FileRejected as e:
            log.warning("%s", e)
            self.rejected[key] = (time.time() + 1800, str(e))
            self._set_status("warn", str(e))
            return False
        except DeviceError as e:
            log.warning("%s", e)
            self.device_ready = False
            self.failures += 1
            self.retry_at = time.time() + min(120, 15 * self.failures)
            self._set_status("error", _("Ekran nie odpowiada ({addr})", addr=self.tv.address))
            if self.failures >= 3 and self.cfg.get("auto_discover", True):
                self._discover()
            return False

    def _render(self, s: Screen):
        try:
            m = s.render_media(utcnow())
            if m is not None:
                return m
            return s.render(utcnow())
        except Exception:  # noqa: BLE001
            log.exception("Błąd rysowania ekranu %s", s.key)
            return None

    def _step(self) -> float:
        rotate = max(5.0, float(self.cfg.get("rotate_seconds") or 15))
        now = time.time()
        with self._lock:
            alert, pinned = self.alert, self.pinned
        if alert and now < alert[1]:
            img = None
            try:
                from .screens.gallery import alert_media
                img = alert_media(alert[0], self.cfg.get("alerts") or {})
            except Exception:  # noqa: BLE001
                log.exception("GIF powiadomienia")
            self._display("alert", _("powiadomienie Claude Code"), img or render_alert(alert[0]))
            return max(1.0, min(alert[1] - now, rotate))
        if alert:
            with self._lock:
                self.alert = None
        if pinned and now < pinned[1]:
            s = next((x for x in self.screens if x.key == pinned[0]), None)
            if s is None:  # ekran nieaktywny w rotacji - utwórz tymczasowo
                cls = BY_KEY.get(pinned[0])
                if cls:
                    s = cls(self.cfg.get(pinned[0]) or {})
                    self.screens.append(s)
            if s is not None:
                self._safe_update(s)
                img = self._render(s)
                if img is not None:
                    self._display(s.key, _(BY_KEY[s.key].NAME), img)
                return min(rotate, max(1.0, pinned[1] - now))
        if pinned:
            with self._lock:
                self.pinned = None
            self._rebuild(self.cfg)  # usuń tymczasowy ekran
        if not self.screens:
            self._set_status("warn", _("Żaden ekran nie jest skonfigurowany - otwórz ustawienia"))
            return 30.0
        for _u in range(len(self.screens)):
            self.idx = (self.idx + 1) % len(self.screens)
            s = self.screens[self.idx]
            self._safe_update(s)
            if s.active():
                img = self._render(s)
                if img is not None:
                    shown = self._display(s.key, _(BY_KEY[s.key].NAME), img, s.min_upload_interval)
                    if isinstance(img, Media) and not shown and self.tv and self.failures == 0:
                        return 1.0  # ekran odrzucił plik (np. brak miejsca) - od razu następny ekran
                    if isinstance(img, Media) and img.seconds:
                        return max(5.0, float(img.seconds))
                return rotate
        self._set_status("warn", _("Nic do pokazania (np. nic nie gra)"))
        return rotate

    @staticmethod
    def _safe_update(s: Screen):
        try:
            s.update()
        except Exception:  # noqa: BLE001
            log.exception("Błąd aktualizacji ekranu %s", s.key)

    def run(self):
        log.info("Silnik wystartował")
        while not self._stopped.is_set():
            with self._lock:
                pending, self._pending = self._pending, None
            if pending is not None:
                self._rebuild(pending)
            wait = 10.0
            try:
                if self.cfg.get("paused"):
                    self._set_status("paused", _("Wstrzymane"))
                    wait = 3600.0
                elif not self.tv:
                    if self.cfg.get("auto_discover", True):
                        self._discover()
                    if not self.tv:
                        self._set_status("error", _("Nie znaleziono ekranu - wpisz adres w ustawieniach"))
                        wait = 30.0
                    else:
                        wait = 0.1
                else:
                    wait = self._step()
            except Exception:  # noqa: BLE001
                log.exception("Błąd w pętli silnika")
                wait = 10.0
            self._wake.wait(wait)
            self._wake.clear()
        log.info("Silnik zatrzymany")
