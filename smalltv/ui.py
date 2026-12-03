# -*- coding: utf-8 -*-
"""Okno ustawień (tkinter) - wszystko, co laik potrzebuje kliknąć."""
from __future__ import annotations

import copy
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont
from typing import TYPE_CHECKING, Dict, Optional, Tuple

from PIL import Image, ImageTk

from . import APP_NAME, AUTHOR, AUTHOR_URL, LICENSE_NAME, REPO_URL, __version__, autostart, i18n, theme
from .core import (ASSET_DIR, DIM, FG, OK, Canvas, DeviceError, Field, SmallTV, discover, draw_header, draw_message,
                   log, to_jpeg, utcnow)
from .i18n import _
from .screens import BY_KEY, SCREEN_CLASSES
from .screens import alert as alert_mod
from .screens.news import PRESETS
from .tray import app_icon, icon_image

if TYPE_CHECKING:  # pragma: no cover
    from .app import App

GENERAL_FIELDS = [
    Field("device_host", "Adres IP ekranu"),
    Field("rotate_seconds", "Każdy ekran wyświetlaj przez (sekundy)", "int", minimum=5, maximum=600),
    Field("paused", "Wstrzymaj wyświetlanie", "bool"),
]
ALERT_FIELDS = [
    Field("enabled", "Pokazuj powiadomienia z Claude Code na ekranie", "bool"),
    Field("on_stop", "Gdy Claude skończy zadanie", "bool"),
    Field("on_notification", "Gdy Claude czeka na Twoją zgodę albo odpowiedź", "bool"),
    Field("seconds", "Jak długo pokazywać powiadomienie (sekundy)", "int", minimum=5, maximum=600),
    Field("gif_stop", "GIF po zakończeniu zadania (opcjonalnie)", "file",
          help="Zamiast planszy „Gotowe!” ekran odtworzy wybrany GIF albo obrazek. Puste = zwykła plansza."),
    Field("gif_notification", "GIF, gdy Claude czeka na Ciebie (opcjonalnie)", "file"),
]
IMAGE_TYPES = [("Obrazki i GIF-y", "*.gif *.jpg *.jpeg *.png *.webp *.bmp"), ("GIF", "*.gif")]
UI_THEMES = [("system", "Systemowy"), ("light", "Jasny"), ("dark", "Ciemny")]
COMPONENTS = [("Python", "PSF License"), ("Pillow", "MIT-CMU"), ("psutil", "BSD-3-Clause"), ("pystray", "LGPL-3.0"),
              ("PyWinRT", "MIT"), ("tzdata", "Apache-2.0"), ("Inter (font)", "SIL OFL 1.1"),
              ("PyInstaller", "GPL-2.0 + bootloader exception"), ("LibreHardwareMonitorLib", "MPL-2.0"),
              ("PawnIO", "namazso"), ("pythonnet", "MIT")]


class ScrollFrame(ttk.Frame):
    """Ramka z pionowym paskiem przewijania (długie zakładki)."""

    def __init__(self, parent, bg: str):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0, background=bg)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas, padding=(12, 10))
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb.pack(side="right", fill="y")
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", self._wheel))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

    def _wheel(self, e):
        self.canvas.yview_scroll(int(-e.delta / 120), "units")


def message_image(title: str, hint: str, accent=(217, 119, 87), header: Optional[str] = None) -> Image.Image:
    c = Canvas()
    draw_header(c, header or _("PODGLĄD"), accent)
    draw_message(c, title, hint, is_error=False)
    return c.finish()


def read_asset(name: str) -> str:
    try:
        return (ASSET_DIR / name).read_text(encoding="utf-8")
    except OSError:
        return ""


class SettingsWindow:
    def __init__(self, app: "App", tab: int = 0):
        self.app = app
        self.pal = app.palette
        self.cfg = copy.deepcopy(app.cfg)
        self.widgets: Dict[Tuple[Optional[str], str], tuple] = {}
        self.enabled_vars = {cls.KEY: tk.BooleanVar(value=bool(self.cfg["enabled"].get(cls.KEY)))
                             for cls in SCREEN_CLASSES}
        self.order = list(self.cfg["order"])
        self.previews: Dict[str, dict] = {}
        self.autostart_var = tk.BooleanVar(value=app.autostart_enabled())
        self.lang_var = tk.StringVar(value=self.cfg.get("language") or "auto")
        if self.lang_var.get() not in i18n.LANGUAGES:
            self.lang_var.set(i18n.get_language())
        self.theme_var = tk.StringVar(value=self.cfg.get("ui_theme") or "system")
        self._images = []  # referencje do obrazków (tk je gubi bez tego)

        self.win = tk.Toplevel(app.root)
        self.win.title(_("{app} - ustawienia", app=APP_NAME))
        self.win.geometry("1100x720")
        self.win.minsize(900, 580)
        self.win.configure(background=self.pal["bg"])
        try:
            self._icon = ImageTk.PhotoImage(icon_image("ok", 64))
            self.win.iconphoto(True, self._icon)
        except tk.TclError:
            pass
        self.win.protocol("WM_DELETE_WINDOW", self.on_close)

        base = tkfont.nametofont("TkDefaultFont")
        self.bold = base.copy()
        self.bold.configure(weight="bold")
        self.big = base.copy()
        self.big.configure(size=base.cget("size") + 3, weight="bold")
        self.huge = base.copy()
        self.huge.configure(size=base.cget("size") + 8, weight="bold")

        self.nb = ttk.Notebook(self.win)
        self.nb.pack(fill="both", expand=True, padx=10, pady=(10, 0))
        self._build_general()
        for cls in SCREEN_CLASSES:
            self._build_screen_tab(cls)
        self._build_alerts()
        self._build_about()
        self.nb.bind("<<NotebookTabChanged>>", self._tab_changed)

        bar = ttk.Frame(self.win, padding=(10, 8))
        bar.pack(fill="x")
        self.status_var = tk.StringVar(value="")
        ttk.Label(bar, textvariable=self.status_var, style="Hint.TLabel").pack(side="left")
        ttk.Button(bar, text=_("Zapisz i zamknij"), command=self.save_close).pack(side="right")
        ttk.Button(bar, text=_("Zapisz"), command=self.save).pack(side="right", padx=6)
        ttk.Button(bar, text=_("Anuluj"), command=self.cancel).pack(side="right")
        if tab:
            try:
                self.nb.select(tab)
            except tk.TclError:
                pass
        theme.dark_titlebar(self.win, bool(self.pal.get("dark")))
        self._poll_status()
        self.win.lift()
        self.win.focus_force()

    # ------------------------------------------------------------------ pola
    def _text_widget(self, parent, height=5, width=64):
        return tk.Text(parent, height=height, width=width, wrap="none", relief="flat", borderwidth=1,
                       highlightthickness=1, highlightbackground=self.pal["border"], highlightcolor=self.pal["border"],
                       background=self.pal["field"], foreground=self.pal["text_fg"],
                       insertbackground=self.pal["text_fg"], font="TkTextFont", padx=4, pady=3)

    def _field(self, parent, section: Optional[str], f: Field, row: int) -> int:
        src = self.cfg if section is None else self.cfg.setdefault(section, {})
        val = src.get(f.key)
        if f.kind == "bool":
            var = tk.BooleanVar(value=bool(val))
            ttk.Checkbutton(parent, text=_(f.label), variable=var).grid(row=row, column=0, columnspan=3,
                                                                        sticky="w", pady=3)
            w = var
        elif f.kind in ("lines", "files"):
            ttk.Label(parent, text=_(f.label)).grid(row=row, column=0, columnspan=3, sticky="w", pady=(6, 2))
            row += 1
            txt = self._text_widget(parent)
            txt.insert("1.0", "\n".join(val or []))
            txt.grid(row=row, column=0, columnspan=3, sticky="we")
            w = txt
            if f.kind == "files":
                row += 1
                bf = ttk.Frame(parent)
                bf.grid(row=row, column=0, columnspan=3, sticky="w", pady=(4, 0))
                ttk.Button(bf, text=_("Dodaj pliki…"), command=lambda t=txt: self._add_paths(t, False)).pack(side="left")
                ttk.Button(bf, text=_("Dodaj folder…"), command=lambda t=txt: self._add_paths(t, True)).pack(
                    side="left", padx=6)
        elif f.kind == "file":
            var = tk.StringVar(value=str(val or ""))
            ttk.Label(parent, text=_(f.label)).grid(row=row, column=0, sticky="w", pady=3)
            ttk.Entry(parent, textvariable=var, width=44).grid(row=row, column=1, sticky="we", padx=8)

            def pick(v=var):
                p = filedialog.askopenfilename(parent=self.win, filetypes=[(_(n), t) for n, t in IMAGE_TYPES])
                if p:
                    v.set(p)
            ttk.Button(parent, text=_("Wybierz…"), command=pick).grid(row=row, column=2, sticky="w")
            w = var
        elif f.kind == "int":
            var = tk.StringVar(value=str(val if val is not None else ""))
            ttk.Label(parent, text=_(f.label)).grid(row=row, column=0, sticky="w", pady=3)
            ttk.Spinbox(parent, from_=f.minimum, to=f.maximum, textvariable=var, width=8).grid(
                row=row, column=1, sticky="w", padx=8)
            w = var
        else:
            var = tk.StringVar(value=str(val or ""))
            ttk.Label(parent, text=_(f.label)).grid(row=row, column=0, sticky="w", pady=3)
            ttk.Entry(parent, textvariable=var, width=52, show="•" if f.kind == "password" else "").grid(
                row=row, column=1, columnspan=2, sticky="we", padx=8)
            w = var
        self.widgets[(section, f.key)] = (f, w)
        row += 1
        if f.help:
            ttk.Label(parent, text=_(f.help), style="Hint.TLabel", wraplength=560, justify="left").grid(
                row=row, column=0, columnspan=3, sticky="w", pady=(0, 4))
            row += 1
        return row

    def _add_paths(self, txt, folder: bool):
        if folder:
            p = filedialog.askdirectory(parent=self.win)
            paths = [p] if p else []
        else:
            paths = list(filedialog.askopenfilenames(parent=self.win,
                                                     filetypes=[(_(n), t) for n, t in IMAGE_TYPES]) or [])
        cur = txt.get("1.0", "end").strip()
        new = [p for p in paths if p and p not in cur.splitlines()]
        if new:
            txt.insert("end", ("\n" if cur else "") + "\n".join(new))

    def _value(self, f: Field, w):
        if f.kind in ("lines", "files"):
            return [ln.strip() for ln in w.get("1.0", "end").splitlines() if ln.strip()]
        if f.kind == "bool":
            return bool(w.get())
        if f.kind == "int":
            try:
                return max(f.minimum, min(f.maximum, int(str(w.get()).strip())))
            except ValueError:
                return None
        return str(w.get()).strip()

    def collect(self) -> dict:
        cfg = copy.deepcopy(self.cfg)
        for (section, key), (f, w) in self.widgets.items():
            v = self._value(f, w)
            target = cfg if section is None else cfg.setdefault(section, {})
            if v is None:  # zła liczba - zostaw poprzednią
                continue
            target[key] = v
        cfg["enabled"] = {k: bool(v.get()) for k, v in self.enabled_vars.items()}
        cfg["order"] = list(self.order)
        lang = self.lang_var.get()
        if not (cfg.get("language") == "auto" and lang == i18n.get_language()):
            cfg["language"] = lang
        cfg["ui_theme"] = self.theme_var.get()
        return cfg

    def section_cfg(self, key: str) -> dict:
        return self.collect().get(key) or {}

    # ------------------------------------------------------------------ zakładka Ogólne
    def _build_general(self):
        sf = ScrollFrame(self.nb, self.pal["bg"])
        self.nb.add(sf, text=_("Ogólne"))
        p = sf.inner
        p.columnconfigure(0, weight=1)

        look = ttk.LabelFrame(p, text="Język · Language · 语言", padding=10)
        look.grid(row=0, column=0, sticky="we", pady=(0, 10))
        langs = ttk.Frame(look)
        langs.grid(row=0, column=0, columnspan=4, sticky="w")
        for code, name in i18n.LANGUAGES.items():
            img = ImageTk.PhotoImage(theme.flag(code, 30, 20))
            self._images.append(img)
            ttk.Radiobutton(langs, text=f" {name}", image=img, compound="left", value=code,
                            variable=self.lang_var, style="Toolbutton",
                            command=self.change_look).pack(side="left", padx=(0, 6))
        ttk.Label(look, text=_("Wygląd okna:")).grid(row=1, column=0, sticky="w", pady=(10, 0))
        th = ttk.Frame(look)
        th.grid(row=1, column=1, sticky="w", padx=8, pady=(10, 0))
        for value, label in UI_THEMES:
            ttk.Radiobutton(th, text=_(label), value=value, variable=self.theme_var,
                            command=self.change_look).pack(side="left", padx=(0, 10))

        dev = ttk.LabelFrame(p, text=_("Ekran SmallTV"), padding=10)
        dev.grid(row=1, column=0, sticky="we", pady=(0, 10))
        dev.columnconfigure(1, weight=1)
        self._field(dev, None, GENERAL_FIELDS[0], 0)
        btns = ttk.Frame(dev)
        btns.grid(row=1, column=1, sticky="w", padx=8, pady=(4, 0))
        self.find_btn = ttk.Button(btns, text=_("Znajdź automatycznie"), command=self.find_device)
        self.find_btn.pack(side="left")
        self.test_btn = ttk.Button(btns, text=_("Wyślij ekran testowy"), command=self.test_device)
        self.test_btn.pack(side="left", padx=6)
        self.dev_status = tk.StringVar(value="")
        ttk.Label(dev, textvariable=self.dev_status, wraplength=600, justify="left").grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Label(dev, text=_("Ekran musi być w tym samym Wi-Fi co komputer. Sieć GIFTV służy tylko do pierwszej "
                              "konfiguracji ekranu i potem znika - tak ma być. Ekran musi być w trybie albumu "
                              "zdjęć."), style="Hint.TLabel", wraplength=640, justify="left").grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))

        scr = ttk.LabelFrame(p, text=_("Ekrany i ich kolejność"), padding=10)
        scr.grid(row=2, column=0, sticky="we", pady=(0, 10))
        scr.columnconfigure(1, weight=1)
        self.order_frame = scr
        self._build_order_rows()

        disp = ttk.LabelFrame(p, text=_("Wyświetlanie"), padding=10)
        disp.grid(row=3, column=0, sticky="we", pady=(0, 10))
        r = self._field(disp, None, GENERAL_FIELDS[1], 0)
        self._field(disp, None, GENERAL_FIELDS[2], r)

        sysf = ttk.LabelFrame(p, text=_("System"), padding=10)
        sysf.grid(row=4, column=0, sticky="we")
        cb = ttk.Checkbutton(sysf, text=_("Uruchamiaj przy starcie Windows (w tle, z ikoną przy zegarze)"),
                             variable=self.autostart_var)
        cb.grid(row=0, column=0, sticky="w")
        if not autostart.supported():
            cb.state(["disabled"])
        ttk.Button(sysf, text=_("Otwórz folder z logami"), command=self.app.open_data_dir).grid(
            row=1, column=0, sticky="w", pady=(8, 0))

    def _build_order_rows(self):
        for ch in self.order_frame.winfo_children():
            ch.destroy()
        cfg = self.collect() if self.widgets else self.cfg
        summaries = self.app.engine.summaries() if self.app.engine else {}
        for i, key in enumerate(self.order):
            cls = BY_KEY.get(key)
            if not cls:
                continue
            ttk.Checkbutton(self.order_frame, text=_(cls.NAME), variable=self.enabled_vars[key], width=18).grid(
                row=i, column=0, sticky="w", pady=1)
            hint = cls.missing(cfg.get(key) or {})
            if hint:
                text, style = "⚠ " + _("{hint} (zakładka „{tab}”)", hint=_(hint), tab=_(cls.NAME)), "Warn.TLabel"
            else:
                text, style = (summaries.get(key) or _(cls.DESCRIPTION)), "Hint.TLabel"
            ttk.Label(self.order_frame, text=text[:110], style=style).grid(row=i, column=1, sticky="w", padx=6)
            ttk.Button(self.order_frame, text="▲", width=3, command=lambda k=key: self.move(k, -1)).grid(
                row=i, column=2)
            ttk.Button(self.order_frame, text="▼", width=3, command=lambda k=key: self.move(k, 1)).grid(
                row=i, column=3)

    def move(self, key: str, delta: int):
        i = self.order.index(key)
        j = i + delta
        if 0 <= j < len(self.order):
            self.order[i], self.order[j] = self.order[j], self.order[i]
            self._build_order_rows()

    def change_look(self):
        """Zmiana języka albo motywu - zapisz i otwórz okno od nowa w nowym wyglądzie."""
        cfg = self.collect()
        if (i18n.resolve(cfg.get("language") or "auto") == i18n.get_language()
                and cfg["ui_theme"] == (self.app.cfg.get("ui_theme") or "system")):
            return
        tab = self.nb.index(self.nb.select())
        if self.save(quiet=True):
            self.app.call_in_ui(lambda: self.app.reopen_settings(tab))

    # ------------------------------------------------------------------ zakładki ekranów
    def _build_screen_tab(self, cls):
        tab = ttk.Frame(self.nb)
        self.nb.add(tab, text=_(cls.NAME))
        right = ttk.Frame(tab, padding=(6, 10, 12, 10))
        right.pack(side="right", fill="y")
        sf = ScrollFrame(tab, self.pal["bg"])
        sf.pack(side="left", fill="both", expand=True)
        p = sf.inner
        p.columnconfigure(1, weight=1)

        ttk.Label(p, text=_(cls.NAME), font=self.big).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(p, text=_(cls.DESCRIPTION), wraplength=560, justify="left").grid(row=1, column=0, columnspan=3,
                                                                                  sticky="w", pady=(2, 8))
        ttk.Checkbutton(p, text=_("Wyświetlaj ten ekran"), variable=self.enabled_vars[cls.KEY]).grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(0, 8))
        row = 3
        for f in [f for f in cls.FIELDS if not f.advanced]:
            row = self._field(p, cls.KEY, f, row)
        if cls.KEY == "news":
            row = self._news_presets(p, row)
        if cls.KEY == "pc" and sys.platform.startswith("win"):
            row = self._cpu_sensor_box(p, row)
        adv = [f for f in cls.FIELDS if f.advanced]
        if adv:
            box = ttk.LabelFrame(p, text=_("Zaawansowane"), padding=8)
            box.grid(row=row, column=0, columnspan=3, sticky="we", pady=(10, 0))
            box.columnconfigure(1, weight=1)
            r = 0
            for f in adv:
                r = self._field(box, cls.KEY, f, r)
            row += 1
        if cls.HELP or cls.LINKS:
            box = ttk.LabelFrame(p, text=_("Jak to ustawić"), padding=8)
            box.grid(row=row, column=0, columnspan=3, sticky="we", pady=(10, 0))
            if cls.HELP:
                ttk.Label(box, text=_(cls.HELP), wraplength=560, justify="left").pack(anchor="w")
            for label, url in cls.LINKS:
                ttk.Button(box, text=_(label), command=lambda u=url: webbrowser.open(u)).pack(anchor="w",
                                                                                             pady=(6, 0))
            row += 1

        holder = tk.Label(right, bg=self.pal["preview"], width=240, height=240, bd=0)
        holder.pack()
        img = ImageTk.PhotoImage(message_image(_("Podgląd"), _("Kliknij „Odśwież podgląd”")))
        holder.configure(image=img)
        info = tk.StringVar(value="")
        self.previews[cls.KEY] = {"label": holder, "img": img, "info": info, "busy": False, "shown": False}
        ttk.Button(right, text=_("Odśwież podgląd"), command=lambda k=cls.KEY: self.preview(k)).pack(
            fill="x", pady=(8, 0))
        ttk.Button(right, text=_("Pokaż teraz na SmallTV"), command=lambda k=cls.KEY: self.show_now(k)).pack(
            fill="x", pady=(4, 0))
        ttk.Label(right, textvariable=info, wraplength=240, justify="left", style="Hint.TLabel").pack(
            anchor="w", pady=(8, 0))

    def _cpu_sensor_box(self, p, row: int) -> int:
        from . import cpusensor
        box = ttk.LabelFrame(p, text=_("Temperatura procesora"), padding=8)
        box.grid(row=row, column=0, columnspan=3, sticky="we", pady=(10, 0))
        self.cpu_status = tk.StringVar(value=_("Sprawdzam…"))
        ttk.Label(box, textvariable=self.cpu_status, wraplength=560, justify="left").pack(anchor="w")
        bf = ttk.Frame(box)
        bf.pack(anchor="w", pady=(6, 0))
        self.cpu_on = ttk.Button(bf, text="🛡 " + _("Włącz temperaturę CPU"), command=lambda: self._cpu_sensor(True))
        self.cpu_on.pack(side="left")
        self.cpu_off = ttk.Button(bf, text=_("Wyłącz"), command=lambda: self._cpu_sensor(False))
        self.cpu_off.pack(side="left", padx=6)
        ttk.Label(box, text=_("Windows zapyta raz o zgodę administratora. Aplikacja zainstaluje podpisany sterownik "
                              "czujników PawnIO i małego pomocnika, który startuje razem z Windows i podaje "
                              "temperaturę tylko na tym komputerze. „Wyłącz” usuwa oba."),
                  style="Hint.TLabel", wraplength=560, justify="left").pack(anchor="w", pady=(6, 0))
        if not cpusensor.bundled():
            self.cpu_on.state(["disabled"])
        self._cpu_refresh()
        return row + 1

    def _cpu_refresh(self):
        from . import cpusensor

        def work():
            st, info = cpusensor.status()
            self.app.call_in_ui(lambda: self._cpu_show(st, info))
        threading.Thread(target=work, daemon=True).start()

    def _cpu_show(self, st: str, info: str):
        if not self.alive():
            return
        texts = {"ok": "✔ " + _("Działa: {info}", info=info),
                 "starting": _("Włączony - czujnik startuje…"),
                 "nosensor": "⚠ " + _("Czujnik działa, ale nie znalazł temperatury procesora: {info}", info=info),
                 "error": "⚠ " + _("Błąd czujnika: {info}", info=info),
                 "off": _("Wyłączony. Bez niego temperatura CPU jest widoczna tylko, jeśli Windows sam ją podaje.")}
        self.cpu_status.set(texts.get(st, st))
        self.cpu_off.state(["!disabled"] if st != "off" else ["disabled"])
        if st == "starting":
            self.win.after(3000, self._cpu_refresh)

    def _cpu_sensor(self, enable: bool):
        from . import cpusensor
        self.cpu_on.state(["disabled"])
        self.cpu_off.state(["disabled"])
        self.cpu_status.set(_("Czekam na zgodę Windows i instaluję… (do minuty)") if enable else _("Usuwam…"))

        def work():
            code = cpusensor.run_elevated("--install-sensors" if enable else "--uninstall-sensors")
            res = cpusensor.last_result()
            for _i in range(20 if enable and code == 0 else 0):
                if cpusensor.query():
                    break
                time.sleep(1)

            def done():
                if not self.alive():
                    return
                self.cpu_on.state(["!disabled"])
                if code is None:
                    self.cpu_status.set(_("Anulowano - Windows nie dostał zgody."))
                    self.cpu_off.state(["!disabled"])
                    return
                if code != 0:
                    messagebox.showerror(APP_NAME, _("Nie udało się:\n{err}", err=res.get("message") or code),
                                         parent=self.win)
                self._cpu_refresh()
            self.app.call_in_ui(done)
        threading.Thread(target=work, daemon=True).start()

    def _news_presets(self, p, row: int) -> int:
        fr = ttk.Frame(p)
        fr.grid(row=row, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Label(fr, text=_("Gotowe źródła:")).pack(side="left")
        var = tk.StringVar(value=PRESETS[0][0])
        ttk.Combobox(fr, textvariable=var, values=[n for n, _u in PRESETS], state="readonly", width=32).pack(
            side="left", padx=6)

        def add():
            url = dict(PRESETS).get(var.get())
            f, txt = self.widgets[("news", "feeds")]
            cur = txt.get("1.0", "end").strip()
            if url and url not in cur:
                txt.insert("end", ("\n" if cur else "") + f"{var.get().split(' - ')[0]} | {url}")
        ttk.Button(fr, text=_("Dodaj"), command=add).pack(side="left")
        return row + 1

    def preview(self, key: str):
        pv = self.previews[key]
        if pv["busy"]:
            return
        pv["busy"] = True
        pv["info"].set(_("Pobieram dane…"))
        scfg = self.section_cfg(key)
        cls = BY_KEY[key]

        def work():
            info = ""
            try:
                hint = cls.missing(scfg)
                if hint:
                    img, info = message_image(_("Brak ustawień"), _(hint)), _(hint)
                else:
                    s = cls(scfg)
                    s.update()
                    img = s.render(utcnow())
                    info = s.summary()
                    if not s.active():
                        info = (info + " · " + _("teraz pomijany w rotacji")).strip(" ·")
            except Exception as e:  # noqa: BLE001
                log.exception("Podgląd %s", key)
                img, info = message_image(_("Błąd"), str(e)[:80]), str(e)
            self.app.call_in_ui(lambda: self._set_preview(key, img, info))

        threading.Thread(target=work, daemon=True).start()

    def _set_preview(self, key: str, img: Image.Image, info: str):
        pv = self.previews.get(key)
        if not pv or not self.alive():
            return
        pv["img"] = ImageTk.PhotoImage(img)
        pv["label"].configure(image=pv["img"])
        pv["info"].set(info)
        pv["busy"] = False

    def show_now(self, key: str):
        cls = BY_KEY[key]
        hint = cls.missing(self.section_cfg(key))
        if hint:
            messagebox.showinfo(APP_NAME, _("Najpierw uzupełnij ustawienia: {hint}", hint=_(hint)), parent=self.win)
            return
        self.app.apply(self.collect())
        self.app.engine.show_now(key, 60)
        self.status_var.set(_("Pokazuję „{name}” przez minutę…", name=_(cls.NAME)))

    # ------------------------------------------------------------------ powiadomienia
    def _build_alerts(self):
        sf = ScrollFrame(self.nb, self.pal["bg"])
        self.nb.add(sf, text=_("Powiadomienia Claude Code"))
        p = sf.inner
        p.columnconfigure(1, weight=1)
        ttk.Label(p, text=_("Powiadomienia z Claude Code"), font=self.big).grid(row=0, column=0, columnspan=3,
                                                                               sticky="w")
        ttk.Label(p, text=_("Gdy Claude Code skończy zadanie albo poprosi o zgodę, ekran od razu przerywa rotację "
                            "i pokazuje planszę z nazwą projektu."), wraplength=620, justify="left").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(2, 8))
        row = 2
        for f in ALERT_FIELDS:
            row = self._field(p, "alerts", f, row)
        btns = ttk.Frame(p)
        btns.grid(row=row, column=0, columnspan=3, sticky="w", pady=(10, 0))
        ttk.Button(btns, text=_("Zainstaluj w Claude Code"), command=self.install_hooks).pack(side="left")
        ttk.Button(btns, text=_("Usuń z Claude Code"), command=self.uninstall_hooks).pack(side="left", padx=6)
        ttk.Button(btns, text=_("Pokaż przykład na ekranie"), command=self.test_alert).pack(side="left")
        row += 1
        self.hook_status = tk.StringVar()
        ttk.Label(p, textvariable=self.hook_status, wraplength=620, justify="left").grid(
            row=row, column=0, columnspan=3, sticky="w", pady=(8, 0))
        row += 1
        ttk.Label(p, text=_("„Zainstaluj” dopisuje do ustawień Claude Code (plik .claude\\settings.json w Twoim "
                            "folderze użytkownika) dwa krótkie polecenia, które przy zakończeniu zadania albo "
                            "prośbie o zgodę wysyłają sygnał do tej aplikacji. Inne ustawienia zostają nietknięte, "
                            "a przed pierwszą zmianą powstaje kopia settings.json.bak-smalltv. Już otwarte sesje "
                            "Claude Code uruchom ponownie."), style="Hint.TLabel", wraplength=620,
                  justify="left").grid(row=row, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self._refresh_hook_status()

    def _refresh_hook_status(self):
        path = alert_mod.claude_settings_path()
        if alert_mod.hooks_installed(path):
            self.hook_status.set("✔ " + _("Zainstalowane w {path}", path=path))
        else:
            self.hook_status.set(_("Jeszcze nie zainstalowane."))

    def install_hooks(self):
        a = self.collect()["alerts"]
        try:
            path = alert_mod.install_hooks(int(a.get("port") or 47812), bool(a.get("on_stop", True)),
                                           bool(a.get("on_notification", True)))
            self._refresh_hook_status()
            messagebox.showinfo(APP_NAME, _("Gotowe. Powiadomienia dopisane do:\n{path}\n\nUruchom ponownie "
                                            "otwarte sesje Claude Code.", path=path), parent=self.win)
        except Exception as e:  # noqa: BLE001
            log.exception("Instalacja hooków")
            messagebox.showerror(APP_NAME, _("Nie udało się zapisać ustawień Claude Code:\n{err}", err=e),
                                 parent=self.win)

    def uninstall_hooks(self):
        try:
            changed = alert_mod.uninstall_hooks()
            self._refresh_hook_status()
            messagebox.showinfo(APP_NAME, _("Usunięto powiadomienia z Claude Code.") if changed
                                else _("Nie było czego usuwać."), parent=self.win)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror(APP_NAME, _("Nie udało się:\n{err}", err=e), parent=self.win)

    def test_alert(self):
        self.app.engine.push_alert(alert_mod.AlertEvent("stop", _("przykład")))
        self.status_var.set(_("Wysłano przykładowe powiadomienie na ekran."))

    # ------------------------------------------------------------------ O programie
    def _build_about(self):
        sf = ScrollFrame(self.nb, self.pal["bg"])
        self.nb.add(sf, text=_("O programie"))
        p = sf.inner
        p.columnconfigure(1, weight=1)
        logo = ImageTk.PhotoImage(app_icon(96))
        self._images.append(logo)
        ttk.Label(p, image=logo).grid(row=0, column=0, rowspan=3, sticky="nw", padx=(0, 16))
        ttk.Label(p, text=APP_NAME, font=self.huge).grid(row=0, column=1, sticky="w")
        ttk.Label(p, text=_("Wersja {v}", v=__version__), font=self.bold).grid(row=1, column=1, sticky="w")
        author = ttk.Frame(p)
        author.grid(row=2, column=1, sticky="w", pady=(4, 0))
        ttk.Label(author, text=_("Autor:")).pack(side="left")
        link = ttk.Label(author, text=AUTHOR, style="Link.TLabel", cursor="hand2", font=self.bold)
        link.pack(side="left", padx=4)
        link.bind("<Button-1>", lambda e: webbrowser.open(AUTHOR_URL))
        ttk.Label(author, text="·  github.com/" + AUTHOR, style="Hint.TLabel").pack(side="left")

        ttk.Label(p, text=_("Aplikacja zamienia ekran GeekMagic SmallTV Pro w tablicę informacyjną: limity Claude, "
                            "stan komputera, muzyka, newsy, Steam, kalendarz, powietrze i GitHub."),
                  wraplength=640, justify="left").grid(row=3, column=0, columnspan=2, sticky="w", pady=(14, 8))
        btns = ttk.Frame(p)
        btns.grid(row=4, column=0, columnspan=2, sticky="w")
        ttk.Button(btns, text=_("Strona projektu na GitHubie"), command=lambda: webbrowser.open(REPO_URL)).pack(
            side="left")
        ttk.Button(btns, text=_("Pobierz najnowszą wersję"),
                   command=lambda: webbrowser.open(REPO_URL + "/releases")).pack(side="left", padx=6)
        ttk.Button(btns, text=_("Zgłoś problem"), command=lambda: webbrowser.open(REPO_URL + "/issues")).pack(
            side="left")

        lic = ttk.LabelFrame(p, text=_("Licencja: {name}", name=LICENSE_NAME), padding=10)
        lic.grid(row=5, column=0, columnspan=2, sticky="we", pady=(14, 0))
        ttk.Label(lic, text=_("To wolne i otwarte oprogramowanie. Możesz je używać, kopiować, zmieniać i "
                              "rozpowszechniać - także komercyjnie - pod warunkiem zachowania informacji o autorze "
                              "i treści licencji. Program jest dostarczany bez gwarancji."),
                  wraplength=640, justify="left").pack(anchor="w")
        txt = self._text_widget(lic, height=9, width=80)
        txt.insert("1.0", read_asset("LICENSE.txt") or "MIT License")
        txt.configure(state="disabled", wrap="word")
        txt.pack(fill="x", pady=(8, 0))

        comp = ttk.LabelFrame(p, text=_("Wykorzystane składniki"), padding=10)
        comp.grid(row=6, column=0, columnspan=2, sticky="we", pady=(14, 0))
        for i, (name, lic_name) in enumerate(COMPONENTS):
            ttk.Label(comp, text=name).grid(row=i, column=0, sticky="w", padx=(0, 20))
            ttk.Label(comp, text=lic_name, style="Hint.TLabel").grid(row=i, column=1, sticky="w")
        ttk.Label(comp, text=_("Dane o powietrzu: Open-Meteo.com (CC BY 4.0), Copernicus CAMS."),
                  style="Hint.TLabel", wraplength=640, justify="left").grid(row=len(COMPONENTS), column=0,
                                                                            columnspan=2, sticky="w", pady=(8, 0))

    # ------------------------------------------------------------------ urządzenie
    def find_device(self):
        self.find_btn.state(["disabled"])
        self.dev_status.set(_("Szukam ekranu w sieci… (to potrwa do 30 sekund)"))

        def work():
            try:
                found = discover()
            except Exception as e:  # noqa: BLE001
                found = e
            self.app.call_in_ui(lambda: self._found(found))

        threading.Thread(target=work, daemon=True).start()

    def _found(self, found):
        if not self.alive():
            return
        self.find_btn.state(["!disabled"])
        f, var = self.widgets[(None, "device_host")]
        if isinstance(found, Exception):
            self.dev_status.set(_("Błąd wyszukiwania: {err}", err=found))
        elif len(found) == 1:
            var.set(found[0][0])
            self.dev_status.set("✔ " + _("Znaleziono ekran: {addr}. Kliknij „Zapisz”.", addr=found[0][0]))
        elif found:
            var.set(found[0][0])
            self.dev_status.set(_("Znaleziono kilka ekranów: {list}. Wpisano pierwszy - zmień, jeśli to nie ten.",
                                  list=", ".join(a for a, _u in found)))
        else:
            self.dev_status.set(_("Nie znaleziono ekranu. Sprawdź, czy ekran jest włączony i w tym samym Wi-Fi co "
                                  "komputer (nie w sieci dla gości), i spróbuj ponownie. Adres możesz też odczytać "
                                  "w panelu routera."))

    def test_device(self):
        f, var = self.widgets[(None, "device_host")]
        host = var.get().strip()
        if not host:
            self.dev_status.set(_("Najpierw wpisz adres albo kliknij „Znajdź automatycznie”."))
            return
        self.test_btn.state(["disabled"])
        self.dev_status.set(_("Łączę się z {addr}…", addr=host))

        def work():
            try:
                tv = SmallTV(host)
                model = tv.detect()
                c = Canvas()
                draw_header(c, "SMALLTV", (217, 119, 87))
                c.arc(120, 100, 34, 8, 0, 360, OK, round_caps=False)
                c.text(120, 111, "OK", "bold", 28, FG, anchor="ms")
                c.text(120, 170, _("Połączenie działa!"), "semibold", 14, FG, anchor="ms")
                c.text(120, 192, APP_NAME, "medium", 11, DIM, anchor="ms")
                if model in ("pro", "ultra"):
                    tv.set_theme(4 if model == "pro" else 3)
                tv.upload("stv_test.jpg", to_jpeg(c.finish()))
                tv.show("stv_test.jpg")
                msg = "✔ " + _("Działa! Na ekranie powinna być plansza „OK” (model: {model}). Jeśli jej nie widać, "
                               "przełącz ekran na album zdjęć przyciskiem na obudowie.", model=model)
            except DeviceError as e:
                msg = f"✖ {e}"
            except Exception as e:  # noqa: BLE001
                msg = "✖ " + _("Błąd: {err}", err=e)
            self.app.call_in_ui(lambda: self._tested(msg))

        threading.Thread(target=work, daemon=True).start()

    def _tested(self, msg: str):
        if not self.alive():
            return
        self.test_btn.state(["!disabled"])
        self.dev_status.set(msg)
        self.app.engine.invalidate(delay=8)

    def set_host(self, host: str):
        f, var = self.widgets[(None, "device_host")]
        if not var.get().strip():
            var.set(host)
            self.dev_status.set("✔ " + _("Aplikacja sama znalazła ekran: {addr}", addr=host))

    # ------------------------------------------------------------------ okno
    def _tab_changed(self, _e=None):
        try:
            idx = self.nb.index(self.nb.select())
        except tk.TclError:
            return
        if idx == 0:
            self._build_order_rows()
        elif 1 <= idx <= len(SCREEN_CLASSES):
            key = SCREEN_CLASSES[idx - 1].KEY
            pv = self.previews.get(key)
            if pv and not pv["shown"]:  # pierwszy podgląd sam, przy wejściu w zakładkę
                pv["shown"] = True
                self.preview(key)

    def _poll_status(self):
        if not self.alive():
            return
        st = self.app.engine.status if self.app.engine else None
        if st and st.text:
            self.status_var.set(_("Stan: {text}", text=st.text) +
                                ("  ·  " + _("ekran {addr}", addr=st.device) if st.device else ""))
        self.win.after(1500, self._poll_status)

    def alive(self) -> bool:
        try:
            return bool(self.win.winfo_exists())
        except tk.TclError:
            return False

    def save(self, quiet: bool = False) -> bool:
        cfg = self.collect()
        try:
            self.app.apply(cfg)
            if autostart.supported() and self.autostart_var.get() != self.app.autostart_enabled():
                autostart.set_enabled(self.autostart_var.get())
            self.cfg = copy.deepcopy(cfg)
            if not quiet:
                self.status_var.set(_("Zapisano."))
                self._build_order_rows()
            return True
        except Exception as e:  # noqa: BLE001
            log.exception("Zapis ustawień")
            messagebox.showerror(APP_NAME, _("Nie udało się zapisać ustawień:\n{err}", err=e), parent=self.win)
            return False

    def save_close(self):
        if self.save():
            self.close()

    def changed(self) -> bool:
        return self.collect() != self.cfg or self.autostart_var.get() != self.app.autostart_enabled()

    def cancel(self):
        self.close()

    def on_close(self):
        if self.changed():
            ans = messagebox.askyesnocancel(APP_NAME, _("Zapisać zmiany?"), parent=self.win)
            if ans is None:
                return
            if ans and not self.save():
                return
        self.close()

    def close(self):
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        if self.app.settings is self:
            self.app.settings = None
