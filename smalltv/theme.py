# -*- coding: utf-8 -*-
"""Wygląd okna ustawień: motyw jasny/ciemny/systemowy oraz flagi języków."""
from __future__ import annotations

import math
import os
from typing import Dict

from PIL import Image, ImageDraw

LIGHT = {"dark": False, "bg": None, "fg": "#1f1f1f", "hint": "#6b6b6b", "warn": "#b45309", "ok": "#15803d",
         "link": "#b4532a", "field": "#ffffff", "text_fg": "#1f1f1f", "border": "#c8c8c8", "preview": "#111111"}
DARK = {"dark": True, "bg": "#1e1f22", "panel": "#2a2b2f", "fg": "#e8e6e3", "hint": "#a3a09a", "warn": "#f0a35e",
        "ok": "#6dd3a0", "link": "#f0a07e", "field": "#2f3035", "text_fg": "#e8e6e3", "border": "#3d3e44",
        "sel": "#3b3d44", "accent": "#d97757", "preview": "#0b0b0d"}


def system_prefers_dark() -> bool:
    if os.name != "nt":
        return False
    try:
        import winreg  # type: ignore
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def resolve(mode: str) -> str:
    if mode in ("light", "dark"):
        return mode
    return "dark" if system_prefers_dark() else "light"


def apply(root, mode: str) -> Dict:
    """Ustawia style ttk dla całej aplikacji i zwraca paletę kolorów dla zwykłych widżetów tk."""
    from tkinter import ttk
    style = ttk.Style(root)
    if resolve(mode) == "light":
        names = style.theme_names()
        style.theme_use("vista" if "vista" in names else "clam")
        pal = dict(LIGHT)
        pal["bg"] = style.lookup("TFrame", "background") or "#f0f0f0"
        style.configure("Link.TLabel", foreground=pal["link"])
        style.configure("Hint.TLabel", foreground=pal["hint"])
        style.configure("Warn.TLabel", foreground=pal["warn"])
        style.configure("Ok.TLabel", foreground=pal["ok"])
        root.option_add("*TCombobox*Listbox.background", "#ffffff")
        root.option_add("*TCombobox*Listbox.foreground", "#1f1f1f")
        return pal

    p = DARK
    style.theme_use("clam")
    style.configure(".", background=p["bg"], foreground=p["fg"], fieldbackground=p["field"],
                    bordercolor=p["border"], lightcolor=p["bg"], darkcolor=p["bg"], troughcolor=p["panel"],
                    focuscolor=p["accent"], selectbackground=p["accent"], selectforeground="#ffffff",
                    insertcolor=p["fg"], arrowcolor=p["fg"])
    style.map(".", foreground=[("disabled", "#6c6b68")])
    style.configure("TFrame", background=p["bg"])
    style.configure("TLabel", background=p["bg"], foreground=p["fg"])
    style.configure("TNotebook", background=p["bg"], borderwidth=0, tabmargins=(2, 4, 2, 0))
    style.configure("TNotebook.Tab", background=p["panel"], foreground=p["hint"], padding=(9, 4),
                    bordercolor=p["border"])
    style.map("TNotebook.Tab", background=[("selected", p["bg"]), ("active", p["sel"])],
              foreground=[("selected", p["fg"]), ("active", p["fg"])])
    style.configure("TButton", background=p["panel"], foreground=p["fg"], bordercolor=p["border"],
                    focusthickness=1, padding=(10, 4))
    style.map("TButton", background=[("pressed", p["border"]), ("active", p["sel"])])
    style.configure("Toolbutton", background=p["panel"], foreground=p["fg"], padding=(8, 4))
    style.map("Toolbutton", background=[("selected", p["sel"]), ("active", p["sel"])],
              foreground=[("selected", "#ffffff")], bordercolor=[("selected", p["accent"])])
    for w in ("TCheckbutton", "TRadiobutton"):
        style.configure(w, background=p["bg"], foreground=p["fg"])
        style.map(w, background=[("active", p["bg"])])
    _indicators(root, style, p)
    style.configure("TEntry", fieldbackground=p["field"], foreground=p["fg"], insertcolor=p["fg"],
                    bordercolor=p["border"])
    style.configure("TSpinbox", fieldbackground=p["field"], foreground=p["fg"], background=p["panel"],
                    arrowcolor=p["fg"], bordercolor=p["border"], insertcolor=p["fg"])
    style.configure("TCombobox", fieldbackground=p["field"], foreground=p["fg"], background=p["panel"],
                    arrowcolor=p["fg"], bordercolor=p["border"])
    style.map("TCombobox", fieldbackground=[("readonly", p["field"])], foreground=[("readonly", p["fg"])])
    style.configure("TLabelframe", background=p["bg"], bordercolor=p["border"])
    style.configure("TLabelframe.Label", background=p["bg"], foreground=p["hint"])
    style.configure("TScrollbar", background=p["panel"], troughcolor=p["bg"], bordercolor=p["bg"],
                    arrowcolor=p["hint"])
    style.map("TScrollbar", background=[("disabled", p["bg"]), ("pressed", p["border"]), ("active", p["sel"])],
              arrowcolor=[("disabled", p["border"])])
    style.configure("Link.TLabel", foreground=p["link"])
    style.configure("Hint.TLabel", foreground=p["hint"])
    style.configure("Warn.TLabel", foreground=p["warn"])
    style.configure("Ok.TLabel", foreground=p["ok"])
    root.option_add("*TCombobox*Listbox.background", p["field"])
    root.option_add("*TCombobox*Listbox.foreground", p["fg"])
    root.option_add("*TCombobox*Listbox.selectBackground", p["accent"])
    return dict(p)


_IND: Dict[str, object] = {}  # obrazki znaczników - tk musi mieć do nich stałą referencję


def _indicator(kind: str, state: str, p: Dict, px: int) -> Image.Image:
    """Znacznik pola wyboru / opcji rysowany z 4-krotnym nadpróbkowaniem."""
    k = 4
    n = px * k
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    on = state == "on"
    fill = p["accent"] if on else p["field"]
    line = p["accent"] if on else "#6f7076"
    if state == "dis":
        fill, line = p["panel"], p["border"]
    w = max(k, n // 12)
    if kind == "cb":
        d.rounded_rectangle((w // 2, w // 2, n - w // 2 - 1, n - w // 2 - 1), radius=n // 5, fill=fill, outline=line,
                            width=w)
        if on:
            pts = [(n * 0.24, n * 0.52), (n * 0.43, n * 0.70), (n * 0.77, n * 0.32)]
            d.line(pts, fill="#ffffff", width=int(n * 0.13), joint="curve")
    else:
        d.ellipse((w // 2, w // 2, n - w // 2 - 1, n - w // 2 - 1), fill=p["field"], outline=line, width=w)
        if on:
            r = n * 0.24
            d.ellipse((n / 2 - r, n / 2 - r, n / 2 + r, n / 2 + r), fill=p["accent"])
    return im.resize((px, px), Image.LANCZOS)


def _indicators(root, style, p: Dict):
    """Ptaszek zamiast krzyżyka (motyw clam) w polach wyboru i ładne kółka w opcjach."""
    from PIL import ImageTk
    if _IND.get("root") is not root:  # nowy interpreter tk (np. drugie okno główne) - nowe obrazki
        _IND.clear()
        _IND["root"] = root
        try:
            scale = max(1.0, float(root.winfo_fpixels("1i")) / 96.0)
        except Exception:  # noqa: BLE001
            scale = 1.0
        px = max(13, round(14 * scale))
        _IND["images"] = {f"{kind}_{st}": ImageTk.PhotoImage(_indicator(kind, st, p, px), master=root)
                          for kind in ("cb", "rb") for st in ("off", "on", "dis")}
    im = _IND["images"]
    names = style.element_names()
    if "stv.Checkbutton.indicator" not in names:
        style.element_create("stv.Checkbutton.indicator", "image", im["cb_off"],
                             ("disabled", im["cb_dis"]), ("selected", im["cb_on"]), border=0, sticky="",
                             padding=(0, 0, 6, 0))
        style.element_create("stv.Radiobutton.indicator", "image", im["rb_off"],
                             ("disabled", im["rb_dis"]), ("selected", im["rb_on"]), border=0, sticky="",
                             padding=(0, 0, 6, 0))
    for w in ("Checkbutton", "Radiobutton"):
        style.layout("T" + w, [(w + ".padding", {"sticky": "nswe", "children": [
            (f"stv.{w}.indicator", {"side": "left", "sticky": ""}),
            (w + ".focus", {"side": "left", "sticky": "w", "children": [
                (w + ".label", {"sticky": "nswe"})]})]})])


def dark_titlebar(win, dark: bool):
    """Windows 10/11: ciemny pasek tytułu okna."""
    if os.name != "nt":
        return
    try:
        import ctypes
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())  # type: ignore[attr-defined]
        val = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (nowe / starsze kompilacje)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val),  # type: ignore
                                                          ctypes.sizeof(val)) == 0:
                break
    except Exception:  # noqa: BLE001
        pass


# ----------------------------------------------------------------- flagi
def _star(d: ImageDraw.ImageDraw, cx, cy, r, rot, fill):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.382
        a = math.radians(rot - 90 + i * 36)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill)


def flag(code: str, w: int = 30, h: int = 20) -> Image.Image:
    s = 6
    W, H = w * s, h * s
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    if code == "pl":
        d.rectangle((0, H // 2, W, H), fill=(220, 20, 60))
    elif code == "zh":
        d.rectangle((0, 0, W, H), fill=(238, 28, 37))
        u = H / 20  # siatka 30x20 jak w oficjalnym wzorze
        _star(d, 5 * u, 5 * u, 3 * u, 0, (255, 255, 0))
        for (x, y) in ((10, 2), (12, 4), (12, 7), (10, 9)):
            ang = math.degrees(math.atan2(5 - y, 5 - x)) + 90
            _star(d, x * u, y * u, 1 * u, ang, (255, 255, 0))
    else:  # en - Union Jack
        blue, red = (1, 33, 105), (200, 16, 46)
        d.rectangle((0, 0, W, H), fill=blue)
        t = H / 5
        d.line((0, 0, W, H), fill="white", width=int(t))
        d.line((0, H, W, 0), fill="white", width=int(t))
        d.line((0, 0, W, H), fill=red, width=int(t / 3))
        d.line((0, H, W, 0), fill=red, width=int(t / 3))
        d.rectangle((W / 2 - H / 6, 0, W / 2 + H / 6, H), fill="white")
        d.rectangle((0, H / 2 - H / 6, W, H / 2 + H / 6), fill="white")
        d.rectangle((W / 2 - H / 10, 0, W / 2 + H / 10, H), fill=red)
        d.rectangle((0, H / 2 - H / 10, W, H / 2 + H / 10), fill=red)
    out = im.resize((w, h), Image.LANCZOS)
    ImageDraw.Draw(out).rectangle((0, 0, w - 1, h - 1), outline=(120, 120, 120))
    return out
