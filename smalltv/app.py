# -*- coding: utf-8 -*-
"""Aplikacja: tray + silnik + lokalny serwer + okno ustawień."""
from __future__ import annotations

import argparse
import copy
import logging
import logging.handlers
import os
import queue
import subprocess
import sys
import tempfile
import threading
import traceback
from pathlib import Path
from typing import List, Optional, Tuple

from . import APP_NAME, __version__, autostart, config, i18n, theme
from .core import log
from .i18n import _
from .engine import Engine, Status
from .paths import data_dir, is_frozen, log_path
from .screens import BY_KEY
from .screens.alert import event_from_hook
from .server import LocalServer, ask_other_to_open, other_instance_running
from .tray import Tray


def setup_logging(verbose: bool = False):
    log.setLevel(logging.DEBUG if verbose else logging.INFO)
    for h in list(log.handlers):
        log.removeHandler(h)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(threadName)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    fh = logging.handlers.RotatingFileHandler(log_path(), maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    fh.setFormatter(fmt)
    log.addHandler(fh)
    if sys.stderr is not None:
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        log.addHandler(sh)


def dpi_aware():
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass


class App:
    def __init__(self, background: bool = False):
        self.background = background
        self.first_run = not config.exists()
        if self.first_run:
            self.cfg = config.first_run_defaults(i18n.resolve("auto"))
        else:
            self.cfg = config.load()
        i18n.set_language(self.cfg.get("language") or "auto")
        self.palette = dict(theme.LIGHT, bg="#f0f0f0")
        self.q: "queue.Queue" = queue.Queue()
        self.root = None
        self.settings = None
        self.engine: Optional[Engine] = None
        self.tray = Tray(self)
        self.server: Optional[LocalServer] = None
        self.last_status = Status()

    # ---------------------------------------------------------------- wątki -> UI
    def call_in_ui(self, fn):
        self.q.put(fn)

    def _pump(self):
        try:
            while True:
                fn = self.q.get_nowait()
                try:
                    fn()
                except Exception:  # noqa: BLE001
                    log.exception("Błąd w akcji okna")
        except queue.Empty:
            pass
        if self.root is not None:
            self.root.after(150 if self.settings else 500, self._pump)

    # ---------------------------------------------------------------- zdarzenia
    def _on_status(self, st: Status):
        self.last_status = st
        self.tray.update(st.state, st.text)

    def _on_engine_cfg(self, cfg: dict):
        host = cfg.get("device_host", "")

        def apply():
            self.cfg["device_host"] = host
            config.save(self.cfg)
            if self.settings:
                self.settings.set_host(host)
        self.call_in_ui(apply)

    def _on_hook(self, payload: dict):
        a = self.cfg.get("alerts") or {}
        if not a.get("enabled", True):
            return
        ev = event_from_hook(payload)
        if ev is None:
            return
        if ev.kind == "stop" and not a.get("on_stop", True):
            return
        if ev.kind == "notification" and not a.get("on_notification", True):
            return
        log.info("Claude Code: %s (%s)", ev.kind, ev.project)
        if self.engine:
            self.engine.push_alert(ev)

    # ---------------------------------------------------------------- akcje
    def apply(self, cfg: dict):
        cfg = copy.deepcopy(cfg)
        cfg["first_run_done"] = True
        old_lang = i18n.get_language()
        old_theme = self.cfg.get("ui_theme")
        self.cfg = cfg
        config.save(cfg)
        i18n.set_language(cfg.get("language") or "auto")
        if cfg.get("ui_theme") != old_theme:
            self.apply_theme()
        if self.engine:
            self.engine.apply_config(cfg)
        if i18n.get_language() != old_lang:
            self.tray.relabel()
        self.tray.update(self.last_status.state, self.last_status.text)

    def apply_theme(self):
        if self.root is not None:
            self.palette = theme.apply(self.root, self.cfg.get("ui_theme") or "system")

    def toggle_pause(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["paused"] = not cfg.get("paused")
        self.apply(cfg)

    def autostart_enabled(self) -> bool:
        try:
            return autostart.is_enabled()
        except Exception:  # noqa: BLE001
            return False

    def toggle_autostart(self):
        autostart.set_enabled(not self.autostart_enabled())
        self.tray.update(self.last_status.state, self.last_status.text)

    def screen_choices(self) -> List[Tuple[str, str]]:
        out = []
        for key in self.cfg.get("order") or []:
            cls = BY_KEY.get(key)
            if cls and self.cfg.get("enabled", {}).get(key) and not cls.missing(self.cfg.get(key) or {}):
                out.append((key, _(cls.NAME)))
        return out

    def open_settings(self, tab: int = 0):
        if self.settings and self.settings.alive():
            self.settings.win.deiconify()
            self.settings.win.lift()
            self.settings.win.focus_force()
            return
        from .ui import SettingsWindow
        self.settings = SettingsWindow(self, tab)

    def reopen_settings(self, tab: int = 0):
        """Po zmianie języka/motywu: zamknij okno i zbuduj je od nowa na tej samej zakładce."""
        if self.settings:
            geo = None
            try:
                geo = self.settings.win.geometry()
            except Exception:  # noqa: BLE001
                pass
            self.settings.close()
            self.open_settings(tab)
            if geo and self.settings:
                self.settings.win.geometry(geo)
        else:
            self.open_settings(tab)

    def open_data_dir(self):
        p = str(data_dir())
        try:
            if os.name == "nt":
                os.startfile(p)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", p])
            else:
                subprocess.Popen(["xdg-open", p])
        except Exception:  # noqa: BLE001
            log.exception("Otwieranie folderu")

    def quit(self):
        log.info("Zamykanie")
        self.tray.stop()
        if self.engine:
            self.engine.stop()
        if self.server:
            self.server.stop()
        if self.root is not None:
            self.root.quit()

    # ---------------------------------------------------------------- start
    def run(self) -> int:
        port = int((self.cfg.get("alerts") or {}).get("port") or 47812)
        self.server = LocalServer(port, on_hook=self._on_hook, on_open=lambda: self.call_in_ui(self.open_settings))
        if not self.server.start():
            if other_instance_running(port):
                log.info("Aplikacja już działa - otwieram jej ustawienia")
                ask_other_to_open(port)
                return 0
            log.warning("Port %s zajęty przez inny program - powiadomienia z Claude Code nie będą działać", port)
            self.server = None

        import tkinter as tk
        from tkinter import font as tkfont
        dpi_aware()
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title(APP_NAME)
        try:
            tkfont.nametofont("TkDefaultFont").configure(size=10)
            tkfont.nametofont("TkTextFont").configure(size=10)
        except tk.TclError:
            pass

        self.apply_theme()
        if self.first_run:
            config.save(self.cfg)

        self.engine = Engine(self.cfg, on_status=self._on_status, on_config_change=self._on_engine_cfg)
        self.engine.start()
        tray_ok = self.tray.start()
        if not self.background or self.first_run or not tray_ok:
            self.open_settings()
        if tray_ok and self.first_run:
            self.root.after(3000, lambda: self.tray.notify(APP_NAME, _("Działam w tle - ikona jest przy zegarze.")))
        self.root.after(150, self._pump)
        log.info("%s %s uruchomiony (dane: %s)", APP_NAME, __version__, data_dir())
        self.root.mainloop()
        try:
            self.root.destroy()
        except Exception:  # noqa: BLE001
            pass
        return 0


# ==================================================================== autotest i demo
def render_demos(out: Path, languages: Optional[List[str]] = None) -> int:
    """Przykładowe ekrany PNG; dla kilku języków pliki dostają przyrostek _en/_zh."""
    from .core import utcnow
    from .screens import SCREEN_CLASSES
    from .screens import alert
    out.mkdir(parents=True, exist_ok=True)
    before = i18n.get_language()
    now = utcnow()
    n = 0
    try:
        for lang in languages or [before]:
            i18n.set_language(lang)
            sfx = "" if not languages or lang == "pl" else f"_{lang}"
            defaults = config.defaults()
            for cls in SCREEN_CLASSES:
                for name, img in cls(defaults[cls.KEY]).demo_states(now).items():
                    assert img.size == (240, 240), (cls.KEY, name, img.size)
                    img.save(out / f"{cls.KEY}_{name}{sfx}.png")
                    n += 1
            for name, img in alert.demo_states(now).items():
                img.save(out / f"alert_{name}{sfx}.png")
                n += 1
    finally:
        i18n.set_language(before)
    return n


def selftest(report: Optional[str]) -> int:
    tmp = Path(tempfile.mkdtemp(prefix="smalltv-selftest-"))
    os.environ["SMALLTV_DATA_DIR"] = str(tmp / "data")
    lines: List[str] = [f"{APP_NAME} {__version__} selftest, frozen={is_frozen()}, python={sys.version.split()[0]}"]
    ok = True

    def check(name, fn, required=True):
        nonlocal ok
        try:
            res = fn()
            lines.append(f"OK    {name}: {res}")
        except Exception:  # noqa: BLE001
            if required:
                ok = False
            lines.append(f"{'FAIL' if required else 'WARN'}  {name}\n{traceback.format_exc()}")

    check("fonty", lambda: __import__("smalltv.core", fromlist=["font"]).font("bold", 12).getname())
    check("ekrany demo (pl/en/zh)", lambda: f"{render_demos(tmp / 'demo', list(i18n.LANGUAGES))} obrazków")

    def cjk():
        from .core import font
        f = font("bold", 12, cjk=True)
        name = " ".join(f.getname())
        if os.name == "nt" and "YaHei" not in name and "Noto" not in name:
            raise RuntimeError(f"brak chińskiej czcionki, jest: {name}")
        return name
    check("czcionka chińska", cjk, required=os.name == "nt")
    check("konfiguracja", lambda: (config.save(config.defaults()), sorted(config.load().keys()))[1][:5])
    check("ikona tray", lambda: __import__("smalltv.tray", fromlist=["icon_image"]).icon_image("warn").size)
    check("psutil", lambda: __import__("psutil").cpu_count())

    def gif():
        from PIL import Image
        from .screens import gallery
        fr = [Image.new("RGB", (320, 320), (i * 20, 80, 160)) for i in range(10)]
        p = tmp / "test.gif"
        fr[0].save(p, save_all=True, append_images=fr[1:], duration=80, loop=0)
        data, ext, _p, _k = gallery.prepare(str(p), True, 100)
        return f"{ext}, {len(data) // 1024} KB"
    check("GIF (przygotowanie)", gif)
    if os.name == "nt":
        check("pystray", lambda: __import__("pystray").Icon.__module__)
        check("autostart (polecenie)", autostart.command)

        def media():
            from .screens import media as m
            res = {}

            def worker():
                try:
                    s = m.MediaScreen({})
                    s.update()
                    res["v"] = f"winrt={m.WINRT}, {s.summary()}"
                except Exception as e:  # noqa: BLE001
                    res["e"] = e
            t = threading.Thread(target=worker)
            t.start()
            t.join(30)
            if "e" in res:
                raise res["e"]
            if not m.WINRT:
                raise RuntimeError("winrt niedostępne")
            return res.get("v")
        check("muzyka (winrt)", media)
        check("strefy czasowe", lambda: str(__import__("zoneinfo").ZoneInfo("Europe/Warsaw")))

        def sensors():
            import time as _t
            from .winsensors import WindowsSensors
            w = WindowsSensors()
            probe = w.kmt.probe() if w.kmt else []
            _t.sleep(1)
            r = w.read(10)
            zones = w.thermal_zones()
            w.close()
            return f"{'; '.join(w.notes)}; {' '.join(probe)}; strefy={zones}; odczyt={r}"
        check("czujniki Windows", sensors)

        def lhm():
            from . import cpusensor
            if not cpusensor.bundled():
                return "brak bibliotek (wersja ze źródeł)"
            r = cpusensor.LhmReader()
            temps = r.read()
            r.close()
            return f"{r.cpu_name}; PawnIO: {cpusensor.pawnio_installed()}; czujniki: {temps or 'brak (bez uprawnień)'}"
        check("czujnik CPU (biblioteka)", lhm, required=bool(getattr(sys, "frozen", False)))

    def ui():
        import tkinter as tk
        app = App(background=True)
        app.engine = Engine(app.cfg)  # nieuruchomiony
        app.root = tk.Tk()
        app.root.withdraw()
        tabs = []
        for th, lang in (("dark", "zh"), ("light", "en"), ("dark", "pl")):
            app.cfg["ui_theme"] = th
            i18n.set_language(lang)
            app.apply_theme()
            app.open_settings()
            app.root.update()
            nb = app.settings.nb
            tabs = [nb.tab(i, "text") for i in nb.tabs()]
            for i in range(len(tabs)):
                nb.select(i)
                app.root.update()
            app.settings.collect()
            app.reopen_settings(len(tabs) - 1)
            app.root.update()
            app.settings.close()
        app.root.destroy()
        return f"{len(tabs)} zakładek, motywy ciemny/jasny, języki zh/en/pl"
    check("okno ustawień", ui, required=os.name == "nt")

    text = "\n".join(lines) + f"\nWYNIK: {'OK' if ok else 'BŁĄD'}\n"
    if report:
        Path(report).write_text(text, encoding="utf-8")
    if sys.stdout is not None:
        print(text)
    return 0 if ok else 1


def screenshots(out: str, lang: str = "", ui_theme: str = "", prefix: str = "ui") -> int:
    """Zrzuty wszystkich zakładek okna ustawień (do kontroli wyglądu w CI)."""
    import tkinter as tk
    from PIL import ImageGrab
    dpi_aware()
    tmp = Path(tempfile.mkdtemp(prefix="smalltv-shots-"))
    os.environ.setdefault("SMALLTV_DATA_DIR", str(tmp / "data"))
    outp = Path(out)
    outp.mkdir(parents=True, exist_ok=True)
    app = App(background=True)
    if lang:
        app.cfg["language"] = lang
        i18n.set_language(lang)
    if ui_theme:
        app.cfg["ui_theme"] = ui_theme
    app.engine = Engine(app.cfg)
    app.root = tk.Tk()
    app.root.withdraw()
    app.apply_theme()
    app.open_settings()
    win = app.settings.win
    win.geometry("+20+20")
    nb = app.settings.nb
    for i, _tab in enumerate(nb.tabs()):
        nb.select(i)
        for _u in range(5):
            app.root.update()
        win.lift()
        win.attributes("-topmost", True)
        app.root.update()
        import time as _t
        _t.sleep(0.4)
        x, y = win.winfo_rootx(), win.winfo_rooty()
        w, h = win.winfo_width(), win.winfo_height()
        ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True).save(outp / f"{prefix}_{i:02d}.png")
    app.settings.close()
    app.root.destroy()
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="SmallTVDashboard", description=APP_NAME)
    ap.add_argument("--background", action="store_true", help="start bez otwierania okna (autostart)")
    ap.add_argument("--selftest", nargs="?", const="", metavar="RAPORT", help="sprawdź działanie i zakończ")
    ap.add_argument("--demo", metavar="KATALOG", help="zapisz przykładowe ekrany PNG i zakończ")
    ap.add_argument("--version", action="store_true")
    ap.add_argument("--screenshots", metavar="KATALOG", help=argparse.SUPPRESS)
    ap.add_argument("--lang", default="", help=argparse.SUPPRESS)
    ap.add_argument("--theme", default="", help=argparse.SUPPRESS)
    ap.add_argument("--prefix", default="ui", help=argparse.SUPPRESS)
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--sensor-helper", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--install-sensors", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--uninstall-sensors", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--uninstall-cleanup", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.sensor_helper or args.install_sensors or args.uninstall_sensors or args.uninstall_cleanup:
        from . import cpusensor
        if args.sensor_helper:
            return cpusensor.helper_main()
        setup_logging(args.verbose)
        if args.install_sensors:
            return cpusensor.install()
        if args.uninstall_sensors:
            return cpusensor.uninstall()
        # deinstalator aplikacji: jeśli czujnik był włączony, poproś o zgodę i posprzątaj
        if cpusensor.task_installed():
            cpusensor.run_elevated("--uninstall-sensors", wait=True, timeout=180)
        return 0
    if args.version:
        if sys.stdout is not None:
            print(__version__)
        return 0
    if args.selftest is not None:
        return selftest(args.selftest or None)
    if args.screenshots:
        return screenshots(args.screenshots, args.lang, args.theme, args.prefix)
    if args.demo:
        n = render_demos(Path(args.demo), [args.lang] if args.lang else None)
        if sys.stdout is not None:
            print(f"Zapisano {n} obrazków w {args.demo}")
        return 0
    setup_logging(args.verbose)
    try:
        return App(background=args.background).run()
    except Exception:  # noqa: BLE001
        log.exception("Błąd krytyczny")
        try:
            import tkinter.messagebox as mb
            mb.showerror(APP_NAME, _("Aplikacja napotkała błąd i musi się zamknąć.\n\nSzczegóły w pliku:\n{path}",
                                     path=log_path()))
        except Exception:  # noqa: BLE001
            pass
        return 1
