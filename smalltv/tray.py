# -*- coding: utf-8 -*-
"""Ikona w zasobniku systemowym (tray) z menu."""
from __future__ import annotations

import threading
from typing import TYPE_CHECKING, Optional

from PIL import Image, ImageDraw

from . import APP_NAME
from .core import log
from .i18n import _

if TYPE_CHECKING:  # pragma: no cover
    from .app import App

STATE_COLORS = {"ok": (88, 196, 145), "warn": (243, 172, 66), "error": (240, 92, 78),
                "paused": (140, 138, 132), "starting": (120, 160, 230)}


def app_icon(size: int = 256) -> Image.Image:
    """Ikona aplikacji (bez kropki stanu) - okno, instalator, „O programie”."""
    s = 4
    W = size * s
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((int(W * .04), int(W * .08), int(W * .96), int(W * .80)), radius=int(W * .13),
                        fill=(36, 36, 42, 255))
    d.rounded_rectangle((int(W * .14), int(W * .18), int(W * .86), int(W * .70)), radius=int(W * .07),
                        fill=(217, 119, 87, 255))
    d.arc((int(W * .30), int(W * .26), int(W * .70), int(W * .66)), 150, 390, fill=(255, 244, 236, 255),
          width=int(W * .06))
    d.rounded_rectangle((int(W * .34), int(W * .80), int(W * .66), int(W * .93)), radius=int(W * .03),
                        fill=(36, 36, 42, 255))
    return im.resize((size, size), Image.LANCZOS)


def icon_image(state: str = "ok", size: int = 64) -> Image.Image:
    s = 4
    W = size * s
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # obudowa ekranu
    d.rounded_rectangle((int(W * .06), int(W * .10), int(W * .94), int(W * .80)), radius=int(W * .12),
                        fill=(36, 36, 42, 255))
    # wyświetlacz
    d.rounded_rectangle((int(W * .16), int(W * .20), int(W * .84), int(W * .70)), radius=int(W * .06),
                        fill=(217, 119, 87, 255))
    # łuk "wskaźnika" na wyświetlaczu
    d.arc((int(W * .30), int(W * .28), int(W * .70), int(W * .68)), 150, 390, fill=(255, 244, 236, 255),
          width=int(W * .06))
    # nóżka
    d.rounded_rectangle((int(W * .36), int(W * .80), int(W * .64), int(W * .92)), radius=int(W * .03),
                        fill=(36, 36, 42, 255))
    # kropka stanu
    col = STATE_COLORS.get(state, STATE_COLORS["ok"])
    r = W * .17
    cx, cy = W * .80, W * .80
    d.ellipse((cx - r - W * .03, cy - r - W * .03, cx + r + W * .03, cy + r + W * .03), fill=(20, 20, 24, 255))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col + (255,))
    return img.resize((size, size), Image.LANCZOS)


class Tray:
    def __init__(self, app: "App"):
        self.app = app
        self.icon = None
        self._state = "starting"

    def start(self) -> bool:
        try:
            import pystray  # type: ignore
        except Exception as e:  # noqa: BLE001
            log.warning("Ikona w trayu niedostępna: %s", e)
            return False
        self._pystray = pystray
        self.icon = pystray.Icon("smalltv-dashboard", icon_image("starting"), APP_NAME, self.build_menu())
        threading.Thread(target=self._run, name="smalltv-tray", daemon=True).start()
        return True

    def build_menu(self):
        pystray = self._pystray
        M = pystray.MenuItem

        def screens_menu():
            items = []
            for key, name in self.app.screen_choices():
                items.append(M(name, (lambda k: (lambda icon, item: self.app.engine.show_now(k, 60)))(key)))
            if not items:
                items.append(M(_("(brak skonfigurowanych ekranów)"), None, enabled=False))
            return items

        return pystray.Menu(
            M(_("Ustawienia…"), lambda icon, item: self.app.call_in_ui(self.app.open_settings), default=True),
            M(_("Pokaż teraz"), pystray.Menu(screens_menu)),
            pystray.Menu.SEPARATOR,
            M(_("Wstrzymaj wyświetlanie"), lambda icon, item: self.app.call_in_ui(self.app.toggle_pause),
              checked=lambda item: bool(self.app.cfg.get("paused"))),
            M(_("Uruchamiaj z Windows"), lambda icon, item: self.app.call_in_ui(self.app.toggle_autostart),
              checked=lambda item: self.app.autostart_enabled()),
            pystray.Menu.SEPARATOR,
            M(_("Otwórz folder z logami"), lambda icon, item: self.app.open_data_dir()),
            M(_("Zakończ"), lambda icon, item: self.app.call_in_ui(self.app.quit)),
        )

    def relabel(self):
        """Po zmianie języka - nowe podpisy w menu."""
        if self.icon is not None:
            try:
                self.icon.menu = self.build_menu()
                self.icon.update_menu()
            except Exception:  # noqa: BLE001
                log.debug("Tray relabel", exc_info=True)

    def _run(self):
        try:
            self.icon.run()
        except Exception:  # noqa: BLE001
            log.exception("Tray")

    def update(self, state: str, text: str):
        if not self.icon:
            return
        try:
            if state != self._state:
                self._state = state
                self.icon.icon = icon_image(state)
            self.icon.title = f"{APP_NAME}\n{text}"[:127]
            self.icon.update_menu()
        except Exception:  # noqa: BLE001
            log.debug("Tray update", exc_info=True)

    def notify(self, title: str, message: str):
        if self.icon is not None:
            try:
                self.icon.notify(message, title)
            except Exception:  # noqa: BLE001
                pass

    def stop(self):
        if self.icon is not None:
            try:
                self.icon.stop()
            except Exception:  # noqa: BLE001
                pass

    @property
    def available(self) -> Optional[bool]:
        return self.icon is not None
