# -*- coding: utf-8 -*-
"""Czujniki wbudowane w Windows - bez dodatkowych programów, bez uprawnień administratora.

* Karta graficzna (NVIDIA, AMD, Intel): temperatura, nazwa i ilość pamięci z interfejsu sterownika
  ekranu (D3DKMT, ten sam, z którego korzysta Menedżer zadań; Windows 10 2004+ i sterownik WDDM 2.4+),
  obciążenie i zajęta pamięć z liczników wydajności „GPU Engine” / „GPU Adapter Memory”.
* Procesor: strefy termiczne ACPI z liczników „Thermal Zone Information”. Na laptopach zwykle
  pokazują temperaturę procesora; na części komputerów stacjonarnych płyta główna podaje tam stałą
  atrapę (np. 27,8°C) - taka strefa jest rozpoznawana i pomijana.

Dokładna temperatura rdzeni procesora wymaga w Windows sterownika jądra (i uprawnień administratora),
dlatego tego nie robimy - dla chętnych zostaje opcjonalny LibreHardwareMonitor.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .core import log

IS_WIN = os.name == "nt"

# --------------------------------------------------------------------------- logika niezależna od systemu
# wartości, które płyty główne często podają na stałe zamiast prawdziwego odczytu
DUMMY_VALUES = (20.0, 25.0, 27.8, 27.9, 28.0, 29.8, 30.0, 40.0)


@dataclass
class ZoneHistory:
    first_t: float
    lo: float
    hi: float
    cpu_lo: float = 100.0
    cpu_hi: float = 0.0


@dataclass
class ZoneFilter:
    """Odsiewa strefy termiczne, które nie mierzą niczego (stała wartość mimo zmian obciążenia)."""
    static_after: float = 600.0   # sekund bez zmiany przy zmiennym obciążeniu
    history: Dict[str, ZoneHistory] = field(default_factory=dict)
    dead: set = field(default_factory=set)

    def feed(self, zones: Dict[str, float], cpu_pct: Optional[float], now: Optional[float] = None) -> Optional[float]:
        now = time.time() if now is None else now
        good: List[Tuple[str, float]] = []
        for name, v in zones.items():
            if v is None or not (5.0 <= v <= 115.0) or name in self.dead:
                continue
            h = self.history.get(name)
            if h is None:
                h = self.history[name] = ZoneHistory(now, v, v)
            h.lo, h.hi = min(h.lo, v), max(h.hi, v)
            if cpu_pct is not None:
                h.cpu_lo, h.cpu_hi = min(h.cpu_lo, cpu_pct), max(h.cpu_hi, cpu_pct)
            moved = h.hi - h.lo >= 0.5
            if not moved and now - h.first_t >= self.static_after and h.cpu_hi - h.cpu_lo >= 20:
                log.info("Strefa termiczna %s stoi na %.1f°C mimo zmian obciążenia - pomijam ją", name, v)
                self.dead.add(name)
                continue
            if not moved and round(v, 1) in DUMMY_VALUES:
                continue  # podejrzana atrapa - pokażemy, gdy choć raz drgnie
            good.append((name, v))
        if not good:
            return None
        cpu_named = [v for n, v in good if "cpu" in n.lower()]
        return max(cpu_named or [v for _n, v in good])


def luid_tag(high: int, low: int) -> str:
    """Fragment nazwy instancji licznika wydajności dla danej karty: luid_0x00000000_0x0000C3A5."""
    return f"luid_0x{high & 0xFFFFFFFF:08x}_0x{low & 0xFFFFFFFF:08x}"


def gpu_load(items: Dict[str, float], tag: str) -> Optional[float]:
    """Obciążenie karty jak w Menedżerze zadań: suma procesów dla każdego typu silnika, potem maksimum."""
    per_type: Dict[str, float] = {}
    tag = tag.lower()
    for name, v in items.items():
        n = name.lower()
        if tag not in n or "engtype_" not in n or v is None:
            continue
        et = n.rsplit("engtype_", 1)[1]
        per_type[et] = per_type.get(et, 0.0) + float(v)
    if not per_type:
        return None
    return max(0.0, min(100.0, max(per_type.values())))


def vram_used(items: Dict[str, float], tag: str) -> Optional[float]:
    tag = tag.lower()
    vals = [v for n, v in items.items() if tag in n.lower() and v is not None]
    return sum(vals) if vals else None


# --------------------------------------------------------------------------- Windows
if IS_WIN:  # pragma: no cover - sprawdzane w CI na Windows
    import ctypes as C
    from ctypes import wintypes as WT

    # ---------------- PDH (liczniki wydajności)
    PDH_FMT_DOUBLE, PDH_FMT_NOCAP100 = 0x00000200, 0x00008000
    PDH_MORE_DATA = 0x800007D2

    class _PdhUnion(C.Union):
        _fields_ = [("longValue", C.c_long), ("doubleValue", C.c_double), ("largeValue", C.c_longlong),
                    ("AnsiStringValue", C.c_char_p), ("WideStringValue", C.c_wchar_p)]

    class PDH_FMT_COUNTERVALUE(C.Structure):
        _fields_ = [("CStatus", WT.DWORD), ("u", _PdhUnion)]

    class PDH_FMT_COUNTERVALUE_ITEM_W(C.Structure):
        _fields_ = [("szName", C.c_wchar_p), ("FmtValue", PDH_FMT_COUNTERVALUE)]

    class Pdh:
        def __init__(self):
            self.dll = C.WinDLL("pdh.dll")
            self.dll.PdhOpenQueryW.argtypes = [C.c_wchar_p, C.c_size_t, C.POINTER(C.c_void_p)]
            self.dll.PdhAddEnglishCounterW.argtypes = [C.c_void_p, C.c_wchar_p, C.c_size_t, C.POINTER(C.c_void_p)]
            self.dll.PdhCollectQueryData.argtypes = [C.c_void_p]
            self.dll.PdhGetFormattedCounterArrayW.argtypes = [C.c_void_p, WT.DWORD, C.POINTER(WT.DWORD),
                                                              C.POINTER(WT.DWORD), C.c_void_p]
            self.dll.PdhCloseQuery.argtypes = [C.c_void_p]
            for fn in ("PdhOpenQueryW", "PdhAddEnglishCounterW", "PdhCollectQueryData",
                       "PdhGetFormattedCounterArrayW", "PdhCloseQuery"):
                getattr(self.dll, fn).restype = C.c_long
            self.q = C.c_void_p()
            st = self.dll.PdhOpenQueryW(None, 0, C.byref(self.q))
            if st != 0:
                raise OSError(f"PdhOpenQuery 0x{st & 0xFFFFFFFF:08X}")
            self.counters: Dict[str, C.c_void_p] = {}

        def add(self, key: str, path: str) -> bool:
            h = C.c_void_p()
            st = self.dll.PdhAddEnglishCounterW(self.q, path, 0, C.byref(h))
            if st == 0:
                self.counters[key] = h
                return True
            log.debug("PDH: brak licznika %s (0x%08X)", path, st & 0xFFFFFFFF)
            return False

        def collect(self) -> bool:
            return self.dll.PdhCollectQueryData(self.q) == 0

        def values(self, key: str) -> Dict[str, float]:
            h = self.counters.get(key)
            if h is None:
                return {}
            size, count = WT.DWORD(0), WT.DWORD(0)
            fmt = PDH_FMT_DOUBLE | PDH_FMT_NOCAP100
            st = self.dll.PdhGetFormattedCounterArrayW(h, fmt, C.byref(size), C.byref(count), None)
            if (st & 0xFFFFFFFF) != PDH_MORE_DATA or not size.value:
                return {}
            buf = C.create_string_buffer(size.value)
            st = self.dll.PdhGetFormattedCounterArrayW(h, fmt, C.byref(size), C.byref(count), buf)
            if st != 0:
                return {}
            arr = C.cast(buf, C.POINTER(PDH_FMT_COUNTERVALUE_ITEM_W))
            out = {}
            for i in range(count.value):
                it = arr[i]
                if it.FmtValue.CStatus in (0, 1):
                    out[it.szName or ""] = it.FmtValue.u.doubleValue
            return out

        def close(self):
            try:
                self.dll.PdhCloseQuery(self.q)
            except Exception:  # noqa: BLE001
                pass

    # ---------------- D3DKMT (sterownik ekranu)
    KMTQAITYPE_GETSEGMENTSIZE = 3
    KMTQAITYPE_ADAPTERREGISTRYINFO = 8
    KMTQAITYPE_ADAPTERPERFDATA = 62

    class LUID(C.Structure):
        _fields_ = [("LowPart", WT.DWORD), ("HighPart", WT.LONG)]

    class D3DKMT_ADAPTERINFO(C.Structure):
        _fields_ = [("hAdapter", C.c_uint32), ("AdapterLuid", LUID), ("NumOfSources", C.c_ulong),
                    ("bPrecisePresentRegionsPreferred", WT.BOOL)]

    class D3DKMT_ENUMADAPTERS2(C.Structure):
        _fields_ = [("NumAdapters", C.c_ulong), ("pAdapters", C.POINTER(D3DKMT_ADAPTERINFO))]

    class D3DKMT_QUERYADAPTERINFO(C.Structure):
        _fields_ = [("hAdapter", C.c_uint32), ("Type", C.c_int), ("pPrivateDriverData", C.c_void_p),
                    ("PrivateDriverDataSize", C.c_uint)]

    class D3DKMT_ADAPTER_PERFDATA(C.Structure):
        _fields_ = [("PhysicalAdapterIndex", C.c_uint32), ("MemoryFrequency", C.c_uint64),
                    ("MaxMemoryFrequency", C.c_uint64), ("MaxMemoryFrequencyOC", C.c_uint64),
                    ("MemoryBandwidth", C.c_uint64), ("PCIEBandwidth", C.c_uint64), ("FanRPM", C.c_ulong),
                    ("Power", C.c_ulong), ("Temperature", C.c_ulong), ("PowerStateOverride", C.c_ubyte)]

    class D3DKMT_SEGMENTSIZEINFO(C.Structure):
        _fields_ = [("DedicatedVideoMemorySize", C.c_uint64), ("DedicatedSystemMemorySize", C.c_uint64),
                    ("SharedSystemMemorySize", C.c_uint64)]

    class D3DKMT_ADAPTERREGISTRYINFO(C.Structure):
        _fields_ = [("AdapterString", C.c_wchar * 260), ("BiosString", C.c_wchar * 260),
                    ("DacType", C.c_wchar * 260), ("ChipType", C.c_wchar * 260)]

    class D3DKMT_CLOSEADAPTER(C.Structure):
        _fields_ = [("hAdapter", C.c_uint32)]

    @dataclass
    class Adapter:
        handle: int
        high: int
        low: int
        name: str
        dedicated: int  # bajty

        @property
        def tag(self) -> str:
            return luid_tag(self.high, self.low)

    class Kmt:
        def __init__(self):
            self.gdi = C.WinDLL("gdi32.dll")
            for fn in ("D3DKMTEnumAdapters2", "D3DKMTQueryAdapterInfo", "D3DKMTCloseAdapter"):
                getattr(self.gdi, fn).restype = C.c_long
                getattr(self.gdi, fn).argtypes = [C.c_void_p]
            self.adapters: List[Adapter] = []
            self.perf_type: Optional[int] = None  # numer zapytania, który zadziałał
            self._enum()

        def _query(self, h: int, qtype: int, struct) -> bool:
            q = D3DKMT_QUERYADAPTERINFO(h, qtype, C.cast(C.byref(struct), C.c_void_p), C.sizeof(struct))
            return self.gdi.D3DKMTQueryAdapterInfo(C.byref(q)) == 0

        def _enum(self):
            e = D3DKMT_ENUMADAPTERS2(0, None)
            if self.gdi.D3DKMTEnumAdapters2(C.byref(e)) != 0 or not e.NumAdapters:
                return
            arr = (D3DKMT_ADAPTERINFO * e.NumAdapters)()
            e.pAdapters = C.cast(arr, C.POINTER(D3DKMT_ADAPTERINFO))
            if self.gdi.D3DKMTEnumAdapters2(C.byref(e)) != 0:
                return
            seen = set()
            names = _display_device_names()
            for i in range(e.NumAdapters):
                a = arr[i]
                key = (a.AdapterLuid.HighPart, a.AdapterLuid.LowPart)
                reg = D3DKMT_ADAPTERREGISTRYINFO()
                name = reg.AdapterString.strip() if self._query(a.hAdapter, KMTQAITYPE_ADAPTERREGISTRYINFO, reg) else ""
                seg = D3DKMT_SEGMENTSIZEINFO()
                ded = seg.DedicatedVideoMemorySize if self._query(a.hAdapter, KMTQAITYPE_GETSEGMENTSIZE, seg) else 0
                if not name and len(names) == 1:
                    name = names[0]
                if key in seen or "basic render" in name.lower() or "basic display" in name.lower():
                    self.gdi.D3DKMTCloseAdapter(C.byref(D3DKMT_CLOSEADAPTER(a.hAdapter)))
                    continue
                seen.add(key)
                self.adapters.append(Adapter(a.hAdapter, key[0], key[1], name, int(ded)))

        def probe(self) -> List[str]:
            """Diagnostyka (autotest): status zapytań dla każdej karty, także programowej."""
            out = []
            e = D3DKMT_ENUMADAPTERS2(0, None)
            st = self.gdi.D3DKMTEnumAdapters2(C.byref(e))
            out.append(f"enum={st & 0xFFFFFFFF:#x} n={e.NumAdapters}")
            if st != 0 or not e.NumAdapters:
                return out
            arr = (D3DKMT_ADAPTERINFO * e.NumAdapters)()
            e.pAdapters = C.cast(arr, C.POINTER(D3DKMT_ADAPTERINFO))
            self.gdi.D3DKMTEnumAdapters2(C.byref(e))
            for i in range(e.NumAdapters):
                h = arr[i].hAdapter
                reg, seg, perf = D3DKMT_ADAPTERREGISTRYINFO(), D3DKMT_SEGMENTSIZEINFO(), D3DKMT_ADAPTER_PERFDATA()
                r = [self.gdi.D3DKMTQueryAdapterInfo(C.byref(D3DKMT_QUERYADAPTERINFO(
                    h, t, C.cast(C.byref(x), C.c_void_p), C.sizeof(x)))) & 0xFFFFFFFF
                    for t, x in ((KMTQAITYPE_ADAPTERREGISTRYINFO, reg), (KMTQAITYPE_GETSEGMENTSIZE, seg),
                                 (KMTQAITYPE_ADAPTERPERFDATA, perf))]
                out.append(f"[{reg.AdapterString or '?'}: reg={r[0]:#x} seg={r[1]:#x}/{seg.DedicatedVideoMemorySize >> 20}MB "
                           f"perf={r[2]:#x}/{perf.Temperature}]")
                self.gdi.D3DKMTCloseAdapter(C.byref(D3DKMT_CLOSEADAPTER(h)))
            return out

        def temperature(self, a: Adapter) -> Optional[float]:
            # 62 wg nagłówka WDK; sąsiednie numery to zapas - jądro odrzuca zapytanie o złym rozmiarze danych
            types = [self.perf_type] if self.perf_type is not None else [KMTQAITYPE_ADAPTERPERFDATA, 61, 63, 60, 64]
            for qt in types:
                p = D3DKMT_ADAPTER_PERFDATA()
                if not self._query(a.handle, qt, p):
                    continue
                t = p.Temperature / 10.0  # dziesiąte części °C
                if 5.0 <= t <= 125.0:
                    if self.perf_type is None:
                        self.perf_type = qt
                        log.info("Temperatura karty %s: zapytanie D3DKMT nr %s", a.name, qt)
                    return t
            return None

        def close(self):
            for a in self.adapters:
                try:
                    self.gdi.D3DKMTCloseAdapter(C.byref(D3DKMT_CLOSEADAPTER(a.handle)))
                except Exception:  # noqa: BLE001
                    pass
            self.adapters = []


def _display_device_names() -> List[str]:
    """Nazwy kart graficznych z EnumDisplayDevices (zapas, gdy sterownik nie poda nazwy w D3DKMT)."""
    if not IS_WIN:
        return []
    try:
        class DISPLAY_DEVICEW(C.Structure):
            _fields_ = [("cb", WT.DWORD), ("DeviceName", C.c_wchar * 32), ("DeviceString", C.c_wchar * 128),
                        ("StateFlags", WT.DWORD), ("DeviceID", C.c_wchar * 128), ("DeviceKey", C.c_wchar * 128)]
        out: List[str] = []
        i = 0
        while i < 16:
            d = DISPLAY_DEVICEW()
            d.cb = C.sizeof(d)
            if not C.windll.user32.EnumDisplayDevicesW(None, i, C.byref(d), 0):
                break
            s = d.DeviceString.strip()
            if s and s not in out and "basic" not in s.lower():
                out.append(s)
            i += 1
        return out
    except Exception:  # noqa: BLE001
        return []


class WindowsSensors:
    """Czyta wszystko, co Windows udostępnia sam. Na innych systemach zwraca pusty słownik."""

    def __init__(self):
        self.pdh = None
        self.kmt = None
        self.zones = ZoneFilter()
        self.notes: List[str] = []
        if not IS_WIN:
            return
        try:
            self.kmt = Kmt()
            self.notes.append("karty: " + (", ".join(f"{a.name or '?'} ({a.dedicated // 2**20} MB)"
                                                     for a in self.kmt.adapters) or "brak"))
        except Exception as e:  # noqa: BLE001
            log.info("D3DKMT niedostępne: %s", e)
            self.notes.append(f"D3DKMT: {e}")
        try:
            self.pdh = Pdh()
            got = [k for k, p in (("tz_hp", r"\Thermal Zone Information(*)\High Precision Temperature"),
                                  ("tz", r"\Thermal Zone Information(*)\Temperature"),
                                  ("gpu", r"\GPU Engine(*)\Utilization Percentage"),
                                  ("vram", r"\GPU Adapter Memory(*)\Dedicated Usage")) if self.pdh.add(k, p)]
            self.notes.append("liczniki: " + (", ".join(got) or "brak"))
            self.pdh.collect()  # pierwszy pomiar - liczniki procentowe potrzebują dwóch
        except Exception as e:  # noqa: BLE001
            log.info("PDH niedostępne: %s", e)
            self.notes.append(f"PDH: {e}")
            self.pdh = None

    def main_adapter(self):
        if not self.kmt or not self.kmt.adapters:
            return None
        return max(self.kmt.adapters, key=lambda a: a.dedicated)

    def thermal_zones(self) -> Dict[str, float]:
        if not self.pdh:
            return {}
        hp = self.pdh.values("tz_hp")
        if hp:
            return {n: v / 10.0 - 273.15 for n, v in hp.items() if v > 0}
        return {n: v - 273.15 for n, v in self.pdh.values("tz").items() if v > 0}

    def read(self, cpu_pct: Optional[float] = None) -> dict:
        out: dict = {}
        if not IS_WIN:
            return out
        if self.pdh:
            self.pdh.collect()
            out["cpu_temp"] = self.zones.feed(self.thermal_zones(), cpu_pct)
        a = self.main_adapter()
        if a is not None:
            g = {"gpu_temp": self.kmt.temperature(a) if self.kmt else None}
            if self.pdh:
                g["gpu_pct"] = gpu_load(self.pdh.values("gpu"), a.tag)
            if g["gpu_temp"] is not None or g["gpu_pct"] is not None:  # wirtualne karty bez danych pomijamy
                g["gpu_name"] = _short_gpu(a.name) or None
                if a.dedicated:
                    g["vram_total"] = a.dedicated / 1024 ** 3
                if self.pdh:
                    used = vram_used(self.pdh.values("vram"), a.tag)
                    g["vram_used"] = used / 1024 ** 3 if used is not None else None
                out.update(g)
        return {k: v for k, v in out.items() if v is not None}

    def close(self):
        if self.pdh:
            self.pdh.close()
        if self.kmt:
            self.kmt.close()


def _short_gpu(name: str) -> str:
    for p in ("NVIDIA GeForce ", "NVIDIA ", "AMD Radeon(TM) ", "AMD Radeon ", "Intel(R) ", "AMD "):
        if name.startswith(p):
            return name[len(p):]
    return name
