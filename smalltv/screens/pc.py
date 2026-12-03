# -*- coding: utf-8 -*-
"""Ekran: obciążenie i temperatury komputera (CPU, GPU, RAM, VRAM, dysk).

Źródła danych (wszystko lokalnie, nic nie wychodzi do internetu):
  * psutil                  - obciążenie CPU, RAM, dysk
  * Windows (winsensors.py) - karta graficzna: temperatura, obciążenie, VRAM; temperatura ze stref
                              termicznych ACPI - bez dodatkowych programów i bez administratora
  * nvidia-smi              - zapas dla kart NVIDIA, gdy Windows nie podaje temperatury
  * LibreHardwareMonitor    - opcjonalnie, dokładna temperatura rdzeni CPU (jeśli ktoś go używa)
"""
from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from .. import i18n
from ..i18n import _
from ..core import (DIM, FAINT, Canvas, Field, Screen, draw_bar_row, draw_gauge, draw_header, draw_message,
                    draw_status, fmt_num, http_json, level_color, log, utcnow)
from ..winsensors import WindowsSensors

try:
    import psutil  # type: ignore
except ImportError:  # pragma: no cover - obsłużone komunikatem na ekranie
    psutil = None

ACCENT = (96, 165, 250)
GB = 1024 ** 3


@dataclass
class PcStats:
    cpu_pct: Optional[float] = None
    cpu_temp: Optional[float] = None
    gpu_name: Optional[str] = None
    gpu_pct: Optional[float] = None
    gpu_temp: Optional[float] = None
    vram_used: Optional[float] = None   # GB
    vram_total: Optional[float] = None  # GB
    ram_used: Optional[float] = None    # GB
    ram_total: Optional[float] = None   # GB
    disk_label: str = ""
    disk_used: Optional[float] = None   # GB
    disk_total: Optional[float] = None  # GB
    sources: List[str] = field(default_factory=list)
    sampled_at: datetime = field(default_factory=utcnow)

    @property
    def ram_pct(self) -> Optional[float]:
        return 100 * self.ram_used / self.ram_total if self.ram_used is not None and self.ram_total else None

    @property
    def vram_pct(self) -> Optional[float]:
        return 100 * self.vram_used / self.vram_total if self.vram_used is not None and self.vram_total else None

    @property
    def disk_pct(self) -> Optional[float]:
        return 100 * self.disk_used / self.disk_total if self.disk_used is not None and self.disk_total else None


# =============================================================================
#  LibreHardwareMonitor (data.json z wbudowanego serwera www)
# =============================================================================
_NUM = re.compile(r"-?\d+(?:[.,]\d+)?")


def _value(s) -> Optional[float]:
    if isinstance(s, (int, float)):
        return float(s)
    m = _NUM.search(str(s or "").replace("\u00a0", " "))
    return float(m.group(0).replace(",", ".")) if m else None


def _kind_from_id(sid: str) -> Optional[str]:
    first = sid.strip("/").split("/")[0].lower() if sid else ""
    if "cpu" in first:
        return "cpu"
    if "gpu" in first:
        return "gpu"
    return None


def _kind_from_image(img: str) -> Optional[str]:
    name = (img or "").lower().rsplit("/", 1)[-1]
    if name == "cpu.png":
        return "cpu"
    if name in ("nvidia.png", "ati.png", "amd.png", "intel.png", "gpu.png"):
        return "gpu"
    return None


def lhm_sensors(tree: dict) -> List[Tuple[str, str, str, str, Optional[float]]]:
    """Spłaszcza drzewo do listy (rodzaj sprzętu, nazwa sprzętu, typ czujnika, nazwa czujnika, wartość)."""
    out = []

    def walk(node, kind=None, hw=None, group=None):
        text = str(node.get("Text") or "")
        sid = str(node.get("SensorId") or "")
        children = node.get("Children") or []
        img_kind = _kind_from_image(node.get("ImageURL") or "")
        if img_kind and children:  # węzeł sprzętu
            kind, hw = img_kind, text
        if sid:  # nowsze wersje: /amdcpu/0/temperature/2, /gpu-nvidia/0/load/0
            parts = sid.strip("/").split("/")
            stype = parts[2].lower() if len(parts) > 2 else (group or "").lower()
            out.append((_kind_from_id(sid) or kind or "", hw or "", stype, text, _value(node.get("Value"))))
        elif not children and group and node.get("Value") not in (None, ""):
            gl = group.lower()
            stype = "temperature" if "temp" in gl else "load" if "load" in gl else gl
            out.append((kind or "", hw or "", stype, text, _value(node.get("Value"))))
        sub_group = text if children and not img_kind else group
        for ch in children:
            walk(ch, kind, hw, sub_group)

    walk(tree)
    return out


def _pick(sensors, kind, stype, preferred: List[str], agg=max) -> Optional[float]:
    stypes = (stype,) if isinstance(stype, str) else tuple(stype)
    cand = [(n, v) for k, _u, t, n, v in sensors if k == kind and t in stypes and v is not None]
    for p in preferred:
        for n, v in cand:
            if n.lower() == p.lower():
                return v
    for p in preferred:
        for n, v in cand:
            if p.lower() in n.lower():
                return v
    return agg(v for _u, v in cand) if cand else None


def parse_lhm(tree: dict) -> dict:
    s = lhm_sensors(tree)
    gpu_names = [hw for k, hw, *_u in s if k == "gpu" and hw]
    mem = ("smalldata", "data")
    mem_used = _pick(s, "gpu", mem, ["GPU Memory Used", "D3D Dedicated Memory Used"], agg=lambda x: None)
    mem_total = _pick(s, "gpu", mem, ["GPU Memory Total"], agg=lambda x: None)
    return {
        "cpu_temp": _pick(s, "cpu", "temperature",
                          ["CPU Package", "Core (Tctl/Tdie)", "Tctl/Tdie", "Core Max", "CPU (Tctl/Tdie)", "Tdie",
                           "Core Average"]),
        "cpu_pct": _pick(s, "cpu", "load", ["CPU Total"], agg=lambda x: None),
        "gpu_temp": _pick(s, "gpu", "temperature", ["GPU Core", "GPU Temperature", "GPU Hot Spot"]),
        "gpu_pct": _pick(s, "gpu", "load", ["GPU Core", "D3D 3D"], agg=lambda x: None),
        "gpu_name": gpu_names[0] if gpu_names else None,
        "vram_used": mem_used / 1024 if mem_used is not None else None,   # MB -> GB
        "vram_total": mem_total / 1024 if mem_total is not None else None,
    }


# =============================================================================
#  nvidia-smi
# =============================================================================
def _nvidia_smi_path() -> Optional[str]:
    exe = shutil.which("nvidia-smi")
    if exe:
        return exe
    if os.name == "nt":
        for p in (r"C:\Windows\System32\nvidia-smi.exe",
                  r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"):
            if os.path.isfile(p):
                return p
    return None


def parse_nvidia_smi(out: str) -> Optional[dict]:
    line = next((ln for ln in out.splitlines() if ln.strip()), "")
    parts = [p.strip() for p in line.split(",")]
    if len(parts) < 5:
        return None

    def num(x):
        try:
            return float(x)
        except ValueError:
            return None

    used, total = num(parts[3]), num(parts[4])
    return {"gpu_name": parts[0], "gpu_pct": num(parts[1]), "gpu_temp": num(parts[2]),
            "vram_used": used / 1024 if used is not None else None,
            "vram_total": total / 1024 if total is not None else None}


# =============================================================================
#  Zbieranie
# =============================================================================
class PcCollector:
    def __init__(self, cfg: dict):
        self.disk = cfg.get("disk") or ("C:\\" if os.name == "nt" else "/")
        self.lhm_url = cfg.get("lhm_url", "")
        self.use_nvidia = cfg.get("nvidia_smi", True)
        self._smi = _nvidia_smi_path() if self.use_nvidia else None
        self._smi_off_until = 0.0
        self._lhm_off_until = 0.0
        self._helper_off_until = 0.0
        self.lhm_ok = False
        self.win: Optional[WindowsSensors] = None
        if sys.platform.startswith("win"):
            try:
                self.win = WindowsSensors()
                log.info("Czujniki Windows: %s", "; ".join(self.win.notes))
            except Exception:  # noqa: BLE001
                log.exception("Czujniki Windows")
        self._primed = False
        if psutil:
            psutil.cpu_percent(None)  # pierwszy pomiar startuje licznik

    def _helper(self) -> Optional[float]:
        """Temperatura z wbudowanego pomocnika czujników (jeśli włączony w ustawieniach)."""
        if not sys.platform.startswith("win") or time.time() < self._helper_off_until:
            return None
        from ..cpusensor import query
        d = query(timeout=0.5)
        if not d:
            self._helper_off_until = time.time() + 60
            return None
        t = d.get("cpu_temp")
        return float(t) if isinstance(t, (int, float)) else None

    def _lhm(self) -> Optional[dict]:
        if not self.lhm_url or time.time() < self._lhm_off_until:
            return None
        try:
            data = parse_lhm(http_json(self.lhm_url, timeout=1.5, local=True))
            self.lhm_ok = True
            return data
        except Exception as e:  # noqa: BLE001
            if self.lhm_ok:
                log.info("LibreHardwareMonitor przestał odpowiadać (%s)", e)
            self.lhm_ok = False
            self._lhm_off_until = time.time() + 60
            return None

    def _nvidia(self) -> Optional[dict]:
        if not self._smi or time.time() < self._smi_off_until:
            return None
        try:
            kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
            out = subprocess.run([self._smi, "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,"
                                  "memory.total", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=5, **kw)
            if out.returncode == 0:
                return parse_nvidia_smi(out.stdout)
        except (OSError, subprocess.SubprocessError) as e:
            log.debug("nvidia-smi: %s", e)
        self._smi_off_until = time.time() + 600
        return None

    def collect(self) -> PcStats:
        st = PcStats(disk_label=self._disk_label())
        if psutil:
            st.sources.append("psutil")
            # pierwszy odczyt tuż po starcie byłby pusty - zmierz krótko
            st.cpu_pct = float(psutil.cpu_percent(None if self._primed else 0.5))
            self._primed = True
            vm = psutil.virtual_memory()
            st.ram_used, st.ram_total = (vm.total - vm.available) / GB, vm.total / GB
            try:
                du = psutil.disk_usage(self.disk)
                st.disk_used, st.disk_total = du.used / GB, du.total / GB
            except OSError:
                pass
            if not sys.platform.startswith("win"):
                st.cpu_temp = _psutil_cpu_temp()
        if self.win:
            try:
                w = self.win.read(st.cpu_pct)
            except Exception:  # noqa: BLE001
                log.exception("Czujniki Windows")
                w = {}
            if w:
                st.sources.append("Windows")
                for k, v in w.items():
                    setattr(st, k, v)
        if st.gpu_temp is None:  # Windows nie podał temperatury karty - spróbuj nvidia-smi
            nv = self._nvidia()
            if nv:
                st.sources.append("nvidia-smi")
                for k, v in nv.items():  # dane całej karty NVIDIA razem (nie mieszaj z inną kartą)
                    if v is not None:
                        setattr(st, k, v)
        h = self._helper()  # dokładna temperatura rdzeni z wbudowanego pomocnika ma pierwszeństwo przed ACPI
        if h is not None:
            st.cpu_temp = h
            st.sources.append(_("czujnik SmallTV"))
        lhm = self._lhm()
        if lhm:
            st.sources.append("LibreHardwareMonitor")
            for k, v in lhm.items():
                if v is None:
                    continue
                if k == "cpu_temp" or getattr(st, k) is None:  # LHM zna temperaturę rdzeni - jest dokładniejszy
                    setattr(st, k, v)
        return st

    def _disk_label(self) -> str:
        d = str(self.disk)
        if os.name == "nt" and len(d) >= 2 and d[1] == ":":
            return _("Dysk {d}:", d=d[0].upper())
        return _("Dysk")


def _psutil_cpu_temp() -> Optional[float]:
    try:
        temps = psutil.sensors_temperatures()  # type: ignore[union-attr]
    except (AttributeError, OSError):
        return None
    for name in ("coretemp", "k10temp", "zenpower", "cpu_thermal", "cpu-thermal", "acpitz"):
        entries = temps.get(name) or []
        for e in entries:
            if e.label in ("Package id 0", "Tctl", "Tdie", "") and e.current:
                return float(e.current)
        if entries:
            return float(max(e.current for e in entries))
    return None


# =============================================================================
#  Rysowanie
# =============================================================================
def _temp_text(t: Optional[float]):
    if t is None:
        return "— °C", DIM
    return f"{t:.0f}°C", level_color(t, warn=75, crit=88)


def _gb(v: Optional[float], total: bool = False) -> str:
    if v is None:
        return "—"
    if v >= 100:
        return f"{v:.0f}"
    return fmt_num(v, 0 if total and v >= 10 else 1)


def render_pc(st: Optional[PcStats], hostname: str, now: Optional[datetime] = None, *,
              hint_missing_temp: Optional[bool] = None, error: str = ""):
    if hint_missing_temp is None:
        hint_missing_temp = sys.platform.startswith("win")
    now = now or utcnow()
    c = Canvas()
    draw_header(c, _("KOMPUTER"), ACCENT, hostname[:12] if hostname else None)
    if st is None or not st.sources:
        draw_message(c, error or _("Brak danych"), _("Zainstaluj psutil: py -m pip install psutil"))
        return c.finish()

    has_gpu = st.gpu_pct is not None or st.gpu_temp is not None
    cy, r, width = 100, 42, 9
    t, tc = _temp_text(st.cpu_temp)
    draw_gauge(c, 63, cy, r, width, st.cpu_pct, "CPU", t, bottom_color=tc)
    if has_gpu:
        t, tc = _temp_text(st.gpu_temp)
        draw_gauge(c, 177, cy, r, width, st.gpu_pct, "GPU", t, bottom_color=tc)
    else:
        ram_txt = f"{_gb(st.ram_used)}/{_gb(st.ram_total, True)} GB" if st.ram_total else "—"
        draw_gauge(c, 177, cy, r, width, st.ram_pct, "RAM", ram_txt)

    c.line(14, 163, 226, 163, FAINT, width=1)
    rows = []
    if has_gpu and st.ram_total:
        rows.append(("RAM", f"{_gb(st.ram_used)}/{_gb(st.ram_total, True)} GB", st.ram_pct))
    if st.vram_total:
        rows.append(("VRAM", f"{_gb(st.vram_used)}/{_gb(st.vram_total, True)} GB", st.vram_pct))
    if st.disk_total and len(rows) < 2:
        rows.append((st.disk_label or _("Dysk"), f"{_gb(st.disk_used)}/{_gb(st.disk_total, True)} GB", st.disk_pct))
    for i, (label, detail, pct) in enumerate(rows[:2]):
        draw_bar_row(c, 183 + i * 20, label, pct, "—" if pct is None else f"{pct:.0f}%", detail=detail, bar_x1=136)

    if hint_missing_temp and st.cpu_temp is None:
        draw_status(c, _("temp. CPU: włącz czujnik w ustawieniach"), DIM)
    else:
        draw_status(c, _("akt. {t}", t=f"{st.sampled_at.astimezone():%H:%M}"), (88, 196, 145))
    return c.finish()


# =============================================================================
#  Ekran
# =============================================================================
class PcScreen(Screen):
    KEY = "pc"
    NAME = "Komputer"
    DESCRIPTION = "Obciążenie i temperatury: CPU, GPU, RAM, VRAM albo dysk."
    DEFAULTS = {"disk": "", "lhm_url": "", "nvidia_smi": True, "name": "",
                "update_seconds": 2}
    FIELDS = [
        Field("name", "Nazwa w rogu ekranu (puste = nazwa komputera)"),
        Field("disk", "Dysk do pokazania (puste = C:\\)", help="Np. D:\\ - widoczny, gdy brak danych o karcie graficznej."),
        Field("nvidia_smi", "Odczytuj kartę NVIDIA (nvidia-smi)", "bool", advanced=True),
        Field("lhm_url", "Adres LibreHardwareMonitor (opcjonalnie)", advanced=True,
              help="Puste = nie używaj. Np. http://127.0.0.1:8085/data.json"),
    ]
    HELP = ("Obciążenie CPU, RAM i dysk oraz temperatura, obciążenie i pamięć karty graficznej (NVIDIA, AMD, Intel)\n"
            "działają od razu - aplikacja czyta je z Windows, tak jak Menedżer zadań.\n"
            "Temperatura procesora: Windows podaje ją zwykłym programom tylko na części laptopów. Przycisk\n"
            "„Włącz temperaturę CPU” powyżej instaluje wbudowany czujnik (sterownik PawnIO, ten sam co\n"
            "w LibreHardwareMonitor) - Windows raz zapyta o zgodę administratora, potem działa samo.")
    LINKS = []
    min_upload_interval = 30.0

    def __init__(self, cfg: Optional[dict] = None):
        super().__init__(cfg)
        self.every = max(1, int(self.cfg.get("update_seconds") or 2))
        self.hostname = self.cfg.get("name") or socket.gethostname().split(".")[0]
        self.collector = PcCollector(self.cfg) if psutil or self.cfg.get("lhm_url") else None
        self.stats: Optional[PcStats] = None
        self.next_at = 0.0
        if psutil is None:
            log.warning("Brak biblioteki psutil - ekran komputera pokaże tylko dane z LibreHardwareMonitor.")

    def update(self):
        if time.time() < self.next_at or not self.collector:
            return
        try:
            self.stats = self.collector.collect()
        except Exception:  # noqa: BLE001
            log.exception("Komputer: błąd odczytu")
        self.next_at = time.time() + self.every

    def render(self, now: datetime):
        return render_pc(self.stats, self.hostname, now)

    def summary(self) -> str:
        s = self.stats
        if not s:
            return _("brak danych")
        f = lambda v, u="%": "—" if v is None else f"{v:.0f}{u}"  # noqa: E731
        parts = [f"CPU {f(s.cpu_pct)} {f(s.cpu_temp, '°C')}"]
        if s.gpu_pct is not None or s.gpu_temp is not None:
            parts.append(f"GPU {f(s.gpu_pct)} {f(s.gpu_temp, '°C')} ({s.gpu_name or '?'})")
        parts.append(f"RAM {f(s.ram_pct)}")
        if s.vram_total:
            parts.append(f"VRAM {f(s.vram_pct)}")
        if s.disk_total:
            parts.append(f"{s.disk_label} {f(s.disk_pct)}")
        return ", ".join(parts) + "  [" + _("źródła: {s}", s=", ".join(s.sources) or "—") + "]"

    def demo_states(self, now: datetime) -> dict:
        ok = PcStats(23, 48, "RTX 4070", 8, 41, 1.2, 12, 15.1, 32, _("Dysk {d}:", d="C"), 412, 931,
                     ["psutil", "nvidia-smi", "LibreHardwareMonitor"], now)
        hot = PcStats(91, 86, "RTX 4070", 99, 78, 10.8, 12, 26.3, 32, _("Dysk {d}:", d="C"), 870, 931,
                      ["psutil", "nvidia-smi", "LibreHardwareMonitor"], now)
        bare = PcStats(37, None, None, None, None, None, None, 9.4, 16, _("Dysk {d}:", d="C"), 301, 476, ["psutil"], now)
        name = self.hostname.upper()
        return {"normalnie": render_pc(ok, name, now), "obciazenie": render_pc(hot, name, now),
                "bez-temperatur": render_pc(bare, name, now, hint_missing_temp=True)}
