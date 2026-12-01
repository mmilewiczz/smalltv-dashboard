# -*- coding: utf-8 -*-
"""Okno ustawień (tkinter) - wszystko, co laik potrzebuje kliknąć."""
from __future__ import annotations

import copy
import threading
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk
from tkinter import font as tkfont
from typing import TYPE_CHECKING, Dict, Optional, Tuple

from PIL import Image, ImageTk

from . import APP_NAME, __version__, autostart
from .core import (DIM, FG, OK, Canvas, DeviceError, Field, ScreenError, SmallTV, discover, draw_header,
                   draw_message, log, to_jpeg, utcnow)
from .screens import BY_KEY, SCREEN_CLASSES
from .screens import alert as alert_mod
from .screens.news import PRESETS
from .tray import icon_image

if TYPE_CHECKING:  # pragma: no cover
    from .app import App

WARN_FG = "#b45309"
HINT_FG = "#6b6b6b"
OK_FG = "#15803d"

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
]


class ScrollFrame(ttk.Frame):
    """Ramka z pionowym paskiem przewijania (długie zakładki)."""

    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0)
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


def message_image(title: str, hint: str, accent=(217, 119, 87), header: str = "PODGLĄD") -> Image.Image:
    c = Canvas()
    draw_header(c, header, accent)
    draw_message(c, title, hint, is_error=False)
    return c.finish()


class SettingsWindow:
    def __init__(self, app: "App"):
        self.app = app
        self.cfg = copy.deepcopy(app.cfg)
        self.widgets: Dict[Tuple[Optional[str], str], tuple] = {}
        self.enabled_vars = {cls.KEY: tk.BooleanVar(value=bool(self.cfg["enabled"].get(cls.KEY)))
                             for cls in SCREEN_CLASSES}
        self.order = list(self.cfg["order"])
        self.previews: Dict[str, dict] = {}
        self.autostart_var = tk.BooleanVar(value=app.autostart_enabled())

        self.win = tk.Toplevel(app.root)
        self.win.title(f"{APP_NAME} - ustawienia")
        self.win.geometry("960x700")
        self.win.minsize(820, 560)
        try:
            self._icon = ImageTk.PhotoImage(icon_image("ok", 64))
            self.win.iconphoto(True, self._icon)
        except tk.TclError:
            pass
        self.win.protocol("WM_DELETE_WINDOW", self.on_close)

        bold = tkfont.nametofont("TkDefaultFont").copy()
        bold.configure(weight="bold")
        self.bold = bold
        big = tkfont.nametofont("TkDefaultFont").copy()
        big.configure(size=big.cget("size") + 3, weight="bold")
        self.big = big

        self.nb = ttk.Notebook(self.win)
        self.nb.pack(fill="both", expand=True, padx=10, pady=(10, 0))
        self._build_general()
        for cls in SCREEN_CLASSES:
            self._build_screen_tab(cls)
        self._build_alerts()
        self.nb.bind("<<NotebookTabChanged>>", self._tab_changed)

        bar = ttk.Frame(self.win, padding=(10, 8))
        bar.pack(fill="x")
        self.status_var = tk.StringVar(value="")
        ttk.Label(bar, textvariable=self.status_var, foreground=HINT_FG).pack(side="left")
        ttk.Button(bar, text="Zapisz i zamknij", command=self.save_close).pack(side="right")
        ttk.Button(bar, text="Zapisz", command=self.save).pack(side="right", padx=6)
        ttk.Button(bar, text="Anuluj", command=self.cancel).pack(side="right")
        self._poll_status()
        self.win.lift()
        self.win.focus_force()

    # ------------------------------------------------------------------ pola
    def _field(self, parent, section: Optional[str], f: Field, row: int) -> int:
        src = self.cfg if section is None else self.cfg.setdefault(section, {})
        val = src.get(f.key)
        if f.kind == "bool":
            var = tk.BooleanVar(value=bool(val))
            ttk.Checkbutton(parent, text=f.label, variable=var).grid(row=row, column=0, columnspan=3, sticky="w",
                                                                     pady=3)
            w = var
        elif f.kind == "lines":
            ttk.Label(parent, text=f.label).grid(row=row, column=0, columnspan=3, sticky="w", pady=(6, 2))
            row += 1
            txt = tk.Text(parent, height=5, width=64, wrap="none", relief="solid", borderwidth=1,
                          font="TkTextFont", padx=4, pady=3)
            txt.insert("1.0", "\n".join(val or []))
            txt.grid(row=row, column=0, columnspan=3, sticky="we")
            w = txt
        elif f.kind == "int":
            var = tk.StringVar(value=str(val if val is not None else ""))
            ttk.Label(parent, text=f.label).grid(row=row, column=0, sticky="w", pady=3)
            ttk.Spinbox(parent, from_=f.minimum, to=f.maximum, textvariable=var, width=8).grid(
                row=row, column=1, sticky="w", padx=8)
            w = var
        else:
            var = tk.StringVar(value=str(val or ""))
            ttk.Label(parent, text=f.label).grid(row=row, column=0, sticky="w", pady=3)
            ttk.Entry(parent, textvariable=var, width=52, show="•" if f.kind == "password" else "").grid(
                row=row, column=1, columnspan=2, sticky="we", padx=8)
            w = var
        self.widgets[(section, f.key)] = (f, w)
        row += 1
        if f.help:
            ttk.Label(parent, text=f.help, foreground=HINT_FG, wraplength=560, justify="left").grid(
                row=row, column=0, columnspan=3, sticky="w", pady=(0, 4))
            row += 1
        return row

    def _value(self, f: Field, w):
        if f.kind == "lines":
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
        return cfg

    def section_cfg(self, key: str) -> dict:
        return self.collect().get(key) or {}

    # ------------------------------------------------------------------ zakładka Ogólne
    def _build_general(self):
        sf = ScrollFrame(self.nb)
        self.nb.add(sf, text="Ogólne")
        p = sf.inner
        p.columnconfigure(0, weight=1)

        dev = ttk.LabelFrame(p, text="Ekran SmallTV", padding=10)
        dev.grid(row=0, column=0, sticky="we", pady=(0, 10))
        dev.columnconfigure(1, weight=1)
        self._field(dev, None, GENERAL_FIELDS[0], 0)
        btns = ttk.Frame(dev)
        btns.grid(row=1, column=1, sticky="w", padx=8, pady=(4, 0))
        self.find_btn = ttk.Button(btns, text="Znajdź automatycznie", command=self.find_device)
        self.find_btn.pack(side="left")
        self.test_btn = ttk.Button(btns, text="Wyślij ekran testowy", command=self.test_device)
        self.test_btn.pack(side="left", padx=6)
        self.dev_status = tk.StringVar(value="")
        ttk.Label(dev, textvariable=self.dev_status, wraplength=560, justify="left").grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Label(dev, text="Ekran musi być w tym samym Wi-Fi co komputer. Sieć GIFTV służy tylko do pierwszej "
                            "konfiguracji ekranu i potem znika - tak ma być. Ekran musi być w trybie albumu zdjęć.",
                  foreground=HINT_FG, wraplength=600, justify="left").grid(row=3, column=0, columnspan=3,
                                                                          sticky="w", pady=(6, 0))

        scr = ttk.LabelFrame(p, text="Ekrany i ich kolejność", padding=10)
        scr.grid(row=1, column=0, sticky="we", pady=(0, 10))
        scr.columnconfigure(1, weight=1)
        self.order_frame = scr
        self._build_order_rows()

        disp = ttk.LabelFrame(p, text="Wyświetlanie", padding=10)
        disp.grid(row=2, column=0, sticky="we", pady=(0, 10))
        r = self._field(disp, None, GENERAL_FIELDS[1], 0)
        self._field(disp, None, GENERAL_FIELDS[2], r)

        sysf = ttk.LabelFrame(p, text="System", padding=10)
        sysf.grid(row=3, column=0, sticky="we")
        cb = ttk.Checkbutton(sysf, text="Uruchamiaj przy starcie Windows (w tle, z ikoną przy zegarze)",
                             variable=self.autostart_var)
        cb.grid(row=0, column=0, sticky="w")
        if not autostart.supported():
            cb.state(["disabled"])
        ttk.Button(sysf, text="Otwórz folder z logami", command=self.app.open_data_dir).grid(
            row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Label(sysf, text=f"{APP_NAME} {__version__}", foreground=HINT_FG).grid(row=2, column=0, sticky="w",
                                                                                   pady=(8, 0))

    def _build_order_rows(self):
        for ch in self.order_frame.winfo_children():
            ch.destroy()
        cfg = self.collect() if self.widgets else self.cfg
        summaries = self.app.engine.summaries() if self.app.engine else {}
        for i, key in enumerate(self.order):
            cls = BY_KEY.get(key)
            if not cls:
                continue
            ttk.Checkbutton(self.order_frame, text=cls.NAME, variable=self.enabled_vars[key], width=14).grid(
                row=i, column=0, sticky="w", pady=1)
            hint = cls.missing(cfg.get(key) or {})
            if hint:
                text, fg = f"⚠ {hint} (zakładka „{cls.NAME}”)", WARN_FG
            else:
                text, fg = (summaries.get(key) or cls.DESCRIPTION), HINT_FG
            ttk.Label(self.order_frame, text=text[:110], foreground=fg).grid(row=i, column=1, sticky="w", padx=6)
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

    # ------------------------------------------------------------------ zakładki ekranów
    def _build_screen_tab(self, cls):
        tab = ttk.Frame(self.nb)
        self.nb.add(tab, text=cls.NAME)
        right = ttk.Frame(tab, padding=(6, 10, 12, 10))
        right.pack(side="right", fill="y")
        sf = ScrollFrame(tab)
        sf.pack(side="left", fill="both", expand=True)
        p = sf.inner
        p.columnconfigure(1, weight=1)

        ttk.Label(p, text=cls.NAME, font=self.big).grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(p, text=cls.DESCRIPTION, wraplength=560, justify="left").grid(row=1, column=0, columnspan=3,
                                                                               sticky="w", pady=(2, 8))
        ttk.Checkbutton(p, text="Wyświetlaj ten ekran", variable=self.enabled_vars[cls.KEY]).grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(0, 8))
        row = 3
        for f in [f for f in cls.FIELDS if not f.advanced]:
            row = self._field(p, cls.KEY, f, row)
        if cls.KEY == "news":
            row = self._news_presets(p, row)
        adv = [f for f in cls.FIELDS if f.advanced]
        if adv:
            box = ttk.LabelFrame(p, text="Zaawansowane", padding=8)
            box.grid(row=row, column=0, columnspan=3, sticky="we", pady=(10, 0))
            box.columnconfigure(1, weight=1)
            r = 0
            for f in adv:
                r = self._field(box, cls.KEY, f, r)
            row += 1
        if cls.HELP or cls.LINKS:
            box = ttk.LabelFrame(p, text="Jak to ustawić", padding=8)
            box.grid(row=row, column=0, columnspan=3, sticky="we", pady=(10, 0))
            ttk.Label(box, text=cls.HELP, wraplength=560, justify="left").pack(anchor="w")
            for label, url in cls.LINKS:
                ttk.Button(box, text=label, command=lambda u=url: webbrowser.open(u)).pack(anchor="w", pady=(6, 0))
            row += 1

        # podgląd
        holder = tk.Label(right, bg="#111", width=240, height=240, bd=0)
        holder.pack()
        img = ImageTk.PhotoImage(message_image("Podgląd", "Kliknij „Odśwież podgląd”"))
        holder.configure(image=img)
        info = tk.StringVar(value="")
        self.previews[cls.KEY] = {"label": holder, "img": img, "info": info, "busy": False, "shown": False}
        ttk.Button(right, text="Odśwież podgląd", command=lambda k=cls.KEY: self.preview(k)).pack(fill="x",
                                                                                                pady=(8, 0))
        ttk.Button(right, text="Pokaż teraz na SmallTV", command=lambda k=cls.KEY: self.show_now(k)).pack(
            fill="x", pady=(4, 0))
        ttk.Label(right, textvariable=info, wraplength=240, justify="left", foreground=HINT_FG).pack(
            anchor="w", pady=(8, 0))

    def _news_presets(self, p, row: int) -> int:
        fr = ttk.Frame(p)
        fr.grid(row=row, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Label(fr, text="Gotowe źródła:").pack(side="left")
        var = tk.StringVar(value=PRESETS[0][0])
        ttk.Combobox(fr, textvariable=var, values=[n for n, _ in PRESETS], state="readonly", width=32).pack(
            side="left", padx=6)

        def add():
            url = dict(PRESETS).get(var.get())
            f, txt = self.widgets[("news", "feeds")]
            cur = txt.get("1.0", "end").strip()
            if url and url not in cur:
                txt.insert("end", ("\n" if cur else "") + f"{var.get().split(' - ')[0]} | {url}")
        ttk.Button(fr, text="Dodaj", command=add).pack(side="left")
        return row + 1

    def preview(self, key: str):
        pv = self.previews[key]
        if pv["busy"]:
            return
        pv["busy"] = True
        pv["info"].set("Pobieram dane…")
        scfg = self.section_cfg(key)
        cls = BY_KEY[key]

        def work():
            info = ""
            try:
                hint = cls.missing(scfg)
                if hint:
                    img, info = message_image("Brak ustawień", hint), hint
                else:
                    s = cls(scfg)
                    s.update()
                    img = s.render(utcnow())
                    info = s.summary()
                    if not s.active():
                        info = (info + " · teraz pomijany w rotacji").strip(" ·")
            except Exception as e:  # noqa: BLE001
                log.exception("Podgląd %s", key)
                img, info = message_image("Błąd", str(e)[:80]), str(e)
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
            messagebox.showinfo(APP_NAME, f"Najpierw uzupełnij ustawienia: {hint}", parent=self.win)
            return
        self.app.apply(self.collect())
        self.app.engine.show_now(key, 60)
        self.status_var.set(f"Pokazuję „{cls.NAME}” przez minutę…")

    # ------------------------------------------------------------------ powiadomienia
    def _build_alerts(self):
        sf = ScrollFrame(self.nb)
        self.nb.add(sf, text="Powiadomienia Claude Code")
        p = sf.inner
        p.columnconfigure(1, weight=1)
        ttk.Label(p, text="Powiadomienia z Claude Code", font=self.big).grid(row=0, column=0, columnspan=3,
                                                                            sticky="w")
        ttk.Label(p, text="Gdy Claude Code skończy zadanie albo poprosi o zgodę, ekran od razu przerywa rotację "
                          "i pokazuje planszę z nazwą projektu.", wraplength=600, justify="left").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(2, 8))
        row = 2
        for f in ALERT_FIELDS:
            row = self._field(p, "alerts", f, row)
        btns = ttk.Frame(p)
        btns.grid(row=row, column=0, columnspan=3, sticky="w", pady=(10, 0))
        ttk.Button(btns, text="Zainstaluj w Claude Code", command=self.install_hooks).pack(side="left")
        ttk.Button(btns, text="Usuń z Claude Code", command=self.uninstall_hooks).pack(side="left", padx=6)
        ttk.Button(btns, text="Pokaż przykład na ekranie", command=self.test_alert).pack(side="left")
        row += 1
        self.hook_status = tk.StringVar()
        ttk.Label(p, textvariable=self.hook_status, wraplength=600, justify="left").grid(
            row=row, column=0, columnspan=3, sticky="w", pady=(8, 0))
        row += 1
        ttk.Label(p, text=("„Zainstaluj” dopisuje do ustawień Claude Code (plik .claude\\settings.json w Twoim "
                           "folderze użytkownika) dwa krótkie polecenia, które przy zakończeniu zadania albo prośbie "
                           "o zgodę wysyłają sygnał do tej aplikacji. Inne ustawienia zostają nietknięte, a przed "
                           "pierwszą zmianą powstaje kopia settings.json.bak-smalltv. Już otwarte sesje Claude Code "
                           "uruchom ponownie."), foreground=HINT_FG, wraplength=600, justify="left").grid(
            row=row, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self._refresh_hook_status()

    def _refresh_hook_status(self):
        path = alert_mod.claude_settings_path()
        if alert_mod.hooks_installed(path):
            self.hook_status.set(f"✔ Zainstalowane w {path}")
        else:
            self.hook_status.set("Jeszcze nie zainstalowane.")

    def install_hooks(self):
        a = self.collect()["alerts"]
        try:
            path = alert_mod.install_hooks(int(a.get("port") or 47812), bool(a.get("on_stop", True)),
                                           bool(a.get("on_notification", True)))
            self._refresh_hook_status()
            messagebox.showinfo(APP_NAME, f"Gotowe. Powiadomienia dopisane do:\n{path}\n\n"
                                          "Uruchom ponownie otwarte sesje Claude Code.", parent=self.win)
        except Exception as e:  # noqa: BLE001
            log.exception("Instalacja hooków")
            messagebox.showerror(APP_NAME, f"Nie udało się zapisać ustawień Claude Code:\n{e}", parent=self.win)

    def uninstall_hooks(self):
        try:
            changed = alert_mod.uninstall_hooks()
            self._refresh_hook_status()
            messagebox.showinfo(APP_NAME, "Usunięto powiadomienia z Claude Code." if changed
                                else "Nie było czego usuwać.", parent=self.win)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror(APP_NAME, f"Nie udało się:\n{e}", parent=self.win)

    def test_alert(self):
        self.app.engine.push_alert(alert_mod.AlertEvent("stop", "przykład"))
        self.status_var.set("Wysłano przykładowe powiadomienie na ekran.")

    # ------------------------------------------------------------------ urządzenie
    def find_device(self):
        self.find_btn.state(["disabled"])
        self.dev_status.set("Szukam ekranu w sieci… (to potrwa do 30 sekund)")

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
            self.dev_status.set(f"Błąd wyszukiwania: {found}")
        elif len(found) == 1:
            var.set(found[0][0])
            self.dev_status.set(f"✔ Znaleziono ekran: {found[0][0]}. Kliknij „Zapisz”.")
        elif found:
            var.set(found[0][0])
            self.dev_status.set("Znaleziono kilka ekranów: " + ", ".join(a for a, _ in found) +
                                ". Wpisano pierwszy - zmień, jeśli to nie ten.")
        else:
            self.dev_status.set("Nie znaleziono ekranu. Sprawdź, czy ekran jest włączony i w tym samym Wi-Fi co "
                                "komputer (nie w sieci dla gości), i spróbuj ponownie. Adres możesz też odczytać "
                                "w panelu routera.")

    def test_device(self):
        f, var = self.widgets[(None, "device_host")]
        host = var.get().strip()
        if not host:
            self.dev_status.set("Najpierw wpisz adres albo kliknij „Znajdź automatycznie”.")
            return
        self.test_btn.state(["disabled"])
        self.dev_status.set(f"Łączę się z {host}…")

        def work():
            try:
                tv = SmallTV(host)
                model = tv.detect()
                c = Canvas()
                draw_header(c, "SMALLTV", (217, 119, 87))
                c.arc(120, 100, 34, 8, 0, 360, OK, round_caps=False)
                c.text(120, 111, "OK", "bold", 28, FG, anchor="ms")
                c.text(120, 170, "Połączenie działa!", "semibold", 14, FG, anchor="ms")
                c.text(120, 192, APP_NAME, "medium", 11, DIM, anchor="ms")
                if model in ("pro", "ultra"):
                    tv.set_theme(4 if model == "pro" else 3)
                tv.upload("stv_test.jpg", to_jpeg(c.finish()))
                tv.show("stv_test.jpg")
                msg = (f"✔ Działa! Na ekranie powinna być plansza „OK” (model: {model}). Jeśli jej nie widać, "
                       "przełącz ekran na album zdjęć przyciskiem na obudowie.")
            except DeviceError as e:
                msg = f"✖ {e}"
            except Exception as e:  # noqa: BLE001
                msg = f"✖ Błąd: {e}"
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
            self.dev_status.set(f"✔ Aplikacja sama znalazła ekran: {host}")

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
        if st:
            self.status_var.set(f"Stan: {st.text}" + (f"  ·  ekran {st.device}" if st.device else ""))
        self.win.after(1500, self._poll_status)

    def alive(self) -> bool:
        try:
            return bool(self.win.winfo_exists())
        except tk.TclError:
            return False

    def save(self) -> bool:
        cfg = self.collect()
        try:
            self.app.apply(cfg)
            if autostart.supported() and self.autostart_var.get() != self.app.autostart_enabled():
                autostart.set_enabled(self.autostart_var.get())
            self.cfg = copy.deepcopy(cfg)
            self.status_var.set("Zapisano.")
            self._build_order_rows()
            return True
        except Exception as e:  # noqa: BLE001
            log.exception("Zapis ustawień")
            messagebox.showerror(APP_NAME, f"Nie udało się zapisać ustawień:\n{e}", parent=self.win)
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
            ans = messagebox.askyesnocancel(APP_NAME, "Zapisać zmiany?", parent=self.win)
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
        self.app.settings = None
