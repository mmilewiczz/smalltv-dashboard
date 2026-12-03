# -*- coding: utf-8 -*-
"""Dokładna temperatura procesora na Windows - wbudowana, bez osobnego programu.

Windows nie udostępnia temperatury rdzeni zwykłym programom. Da się ją odczytać tylko przez sterownik
jądra; używamy podpisanego sterownika PawnIO (z niego korzysta też LibreHardwareMonitor) i biblioteki
LibreHardwareMonitorLib (MPL-2.0), dołączonych do aplikacji.

Jak to działa:
  * Przycisk w ustawieniach uruchamia `SmallTVDashboard.exe --install-sensors` z uprawnieniami
    administratora (jedno okno zgody Windows).
  * Instalacja: sterownik PawnIO (cicho), kopia aplikacji do Program Files (zwykłe programy nie mogą jej
    podmienić) i zadanie Harmonogramu zadań, które przy starcie Windows uruchamia pomocnika jako SYSTEM.
  * Pomocnik (`--sensor-helper`) co 2 s czyta czujniki i podaje wynik tylko lokalnie:
    http://127.0.0.1:47813/cpu.json. Główna aplikacja (bez uprawnień) tylko to czyta.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from . import __version__
from .core import ASSET_DIR, http_json, log

PORT = 47813
URL = f"http://127.0.0.1:{PORT}/cpu.json"
TASK = "SmallTV Dashboard Sensors"
SENSOR_DIR = ASSET_DIR / "sensors"          # LibreHardwareMonitorLib.dll + zależności, PawnIO_setup.exe
IS_WIN = os.name == "nt"
# preferowane nazwy czujników temperatury CPU w LibreHardwareMonitor (AMD i Intel)
PREFERRED = ["Core (Tctl/Tdie)", "CPU Package", "Package", "Tctl", "Tdie", "Core (Tctl)", "CCD1 (Tdie)",
             "Core Max", "Core Average", "CPU Core"]


def program_dir() -> Path:
    return Path(os.environ.get("ProgramW6432") or os.environ.get("ProgramFiles") or r"C:\Program Files") \
        / "SmallTV Dashboard" / "sensors"


def shared_dir() -> Path:
    return Path(os.environ.get("ProgramData") or r"C:\ProgramData") / "SmallTV Dashboard"


def pick_cpu_temp(sensors: Dict[str, float]) -> Optional[float]:
    vals = {k: v for k, v in sensors.items() if v is not None and 5 <= v <= 125}
    for name in PREFERRED:
        if name in vals:
            return vals[name]
    cores = [v for k, v in vals.items() if k.lower().startswith(("core", "ccd", "cpu"))]
    return max(cores) if cores else (max(vals.values()) if vals else None)


def bundled() -> bool:
    return (SENSOR_DIR / "LibreHardwareMonitorLib.dll").is_file()


# =============================================================================
#  Odczyt przez LibreHardwareMonitorLib (pythonnet, .NET Framework)
# =============================================================================
class LhmReader:
    def __init__(self, dll_dir: Path = SENSOR_DIR):
        from pythonnet import load
        load("netfx")
        import clr  # noqa: F401  (po load())
        from System import AppDomain, ResolveEventHandler  # type: ignore
        from System.Reflection import Assembly  # type: ignore

        def resolve(_sender, args):
            p = dll_dir / (str(args.Name).split(",")[0] + ".dll")
            return Assembly.LoadFrom(str(p)) if p.is_file() else None
        self._resolver = ResolveEventHandler(resolve)
        AppDomain.CurrentDomain.AssemblyResolve += self._resolver
        clr.AddReference(str(dll_dir / "LibreHardwareMonitorLib.dll"))
        from LibreHardwareMonitor.Hardware import Computer, HardwareType, SensorType  # type: ignore
        self.HardwareType, self.SensorType = HardwareType, SensorType
        self.pc = Computer()
        self.pc.IsCpuEnabled = True
        self.pc.Open()
        self.cpu_name = ""
        for hw in self.pc.Hardware:
            if hw.HardwareType == HardwareType.Cpu:
                self.cpu_name = str(hw.Name)
                break

    def read(self) -> Dict[str, float]:
        out: Dict[str, float] = {}
        for hw in self.pc.Hardware:
            if hw.HardwareType != self.HardwareType.Cpu:
                continue
            hw.Update()
            for s in hw.Sensors:
                if s.SensorType == self.SensorType.Temperature and s.Value is not None:
                    out[str(s.Name)] = round(float(s.Value), 1)
        return out

    def close(self):
        try:
            self.pc.Close()
        except Exception:  # noqa: BLE001
            pass


def pawnio_installed() -> bool:
    if not IS_WIN:
        return False
    import winreg
    for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO", 0,
                                winreg.KEY_READ | view):
                return True
        except OSError:
            continue
    return False


# =============================================================================
#  Pomocnik (działa jako SYSTEM z zadania Harmonogramu)
# =============================================================================
class _State:
    data: dict = {"cpu_temp": None, "ok": False, "error": "start", "version": __version__}


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path.split("?")[0] not in ("/cpu.json", "/"):
            self.send_response(404)
            self.end_headers()
            return
        body = json.dumps(_State.data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):  # cisza
        pass


def helper_main() -> int:
    """Pętla pomocnika: czujniki co 2 s, wynik na 127.0.0.1:47813 (tylko ten komputer)."""
    import logging
    log.setLevel(logging.INFO)
    d = shared_dir()
    try:
        d.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(d / "sensors.log", encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(fh)
    except OSError:
        pass
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), _Handler)
    except OSError:
        log.info("Pomocnik czujników już działa (port %s zajęty)", PORT)
        return 0
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    log.info("Pomocnik czujników %s wystartował (PawnIO: %s)", __version__, pawnio_installed())
    reader = None
    fails = 0
    while True:
        try:
            if reader is None:
                reader = LhmReader()
                log.info("Procesor: %s", reader.cpu_name)
            sensors = reader.read()
            t = pick_cpu_temp(sensors)
            _State.data = {"cpu_temp": t, "cpu_name": reader.cpu_name, "sensors": sensors, "ok": t is not None,
                           "pawnio": pawnio_installed(), "version": __version__, "ts": time.time(),
                           "error": None if t is not None else "brak czujnika temperatury"}
            fails = 0
            time.sleep(2)
        except Exception as e:  # noqa: BLE001
            fails += 1
            log.exception("Czujniki: błąd")
            _State.data = {"cpu_temp": None, "ok": False, "error": str(e)[:200], "version": __version__,
                           "pawnio": pawnio_installed(), "ts": time.time()}
            if reader is not None:
                reader.close()
                reader = None
            time.sleep(min(60, 5 * fails))


# =============================================================================
#  Instalacja / odinstalowanie (wymaga uprawnień administratora)
# =============================================================================
TASK_XML = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>SmallTV Dashboard: odczyt temperatury procesora dla ekranu SmallTV</Description></RegistrationInfo>
  <Triggers><BootTrigger><Enabled>true</Enabled></BootTrigger></Triggers>
  <Principals><Principal id="Author"><UserId>S-1-5-18</UserId><RunLevel>HighestAvailable</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <IdleSettings><StopOnIdleEnd>false</StopOnIdleEnd><RestartOnIdle>false</RestartOnIdle></IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>7</Priority>
    <RestartOnFailure><Interval>PT1M</Interval><Count>999</Count></RestartOnFailure>
  </Settings>
  <Actions Context="Author"><Exec><Command>{cmd}</Command><Arguments>--sensor-helper</Arguments></Exec></Actions>
</Task>
"""


def _run(cmd: List[str], timeout: int = 120) -> Tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return p.returncode, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, str(e)


def task_installed() -> bool:
    return IS_WIN and _run(["schtasks", "/Query", "/TN", TASK])[0] == 0


def _write_result(ok: bool, msg: str):
    try:
        shared_dir().mkdir(parents=True, exist_ok=True)
        (shared_dir() / "sensors-install.json").write_text(json.dumps({"ok": ok, "message": msg, "ts": time.time()}),
                                                           encoding="utf-8")
    except OSError:
        pass


def install() -> int:
    """Wywoływane z uprawnieniami administratora."""
    steps: List[str] = []
    try:
        if not IS_WIN:
            raise RuntimeError("tylko Windows")
        if not getattr(sys, "frozen", False):
            raise RuntimeError("instalacja działa tylko z zainstalowanej aplikacji (.exe)")
        if not bundled():
            raise RuntimeError("brak bibliotek czujników w tej wersji aplikacji")
        # 1. sterownik PawnIO
        if not pawnio_installed():
            setup = SENSOR_DIR / "PawnIO_setup.exe"
            code, out = _run([str(setup), "-install", "-silent"], timeout=300)
            steps.append(f"PawnIO: kod {code}")
            if not pawnio_installed():
                raise RuntimeError(f"nie zainstalowano sterownika PawnIO (kod {code}) {out[:200]}")
            (shared_dir()).mkdir(parents=True, exist_ok=True)
            (shared_dir() / "pawnio-by-smalltv").write_text("1")
        else:
            steps.append("PawnIO: już był")
        # 2. zatrzymaj starego pomocnika i skopiuj aplikację do Program Files
        _run(["schtasks", "/End", "/TN", TASK])
        src = Path(sys.executable).resolve().parent
        dst = program_dir()
        if src != dst:
            if dst.exists():
                shutil.rmtree(dst, ignore_errors=True)
                time.sleep(1)
            shutil.copytree(src, dst, dirs_exist_ok=True)
        exe = dst / Path(sys.executable).name
        steps.append(f"kopia: {dst}")
        # 3. zadanie Harmonogramu (SYSTEM, przy starcie Windows, bez limitu czasu)
        xml = shared_dir() / "sensors-task.xml"
        xml.write_text(TASK_XML.replace("{cmd}", str(exe)), encoding="utf-16")
        code, out = _run(["schtasks", "/Create", "/TN", TASK, "/XML", str(xml), "/F"])
        if code != 0:
            raise RuntimeError(f"nie utworzono zadania: {out[:200]}")
        _run(["schtasks", "/Run", "/TN", TASK])
        steps.append("zadanie uruchomione")
        _write_result(True, "; ".join(steps))
        return 0
    except Exception as e:  # noqa: BLE001
        log.exception("Instalacja czujników")
        _write_result(False, f"{e} ({'; '.join(steps)})")
        return 1


def uninstall(remove_driver: bool = True) -> int:
    if not IS_WIN:
        return 1
    _run(["schtasks", "/End", "/TN", TASK])
    _run(["schtasks", "/Delete", "/TN", TASK, "/F"])
    time.sleep(1.5)
    shutil.rmtree(program_dir(), ignore_errors=True)
    flag = shared_dir() / "pawnio-by-smalltv"
    if remove_driver and flag.exists():  # usuwamy sterownik tylko, jeśli to my go zainstalowaliśmy
        setup = SENSOR_DIR / "PawnIO_setup.exe"
        if setup.is_file():
            _run([str(setup), "-uninstall", "-silent"], timeout=300)
        flag.unlink(missing_ok=True)
    _write_result(True, "odinstalowano")
    return 0


# =============================================================================
#  Strona aplikacji (bez uprawnień)
# =============================================================================
def run_elevated(arg: str, wait: bool = True, timeout: float = 600) -> Optional[int]:
    """Uruchamia tę aplikację z uprawnieniami administratora (okno zgody Windows). None = użytkownik odmówił."""
    import ctypes
    from ctypes import wintypes as WT

    class SHELLEXECUTEINFOW(ctypes.Structure):
        _fields_ = [("cbSize", WT.DWORD), ("fMask", ctypes.c_ulong), ("hwnd", WT.HWND), ("lpVerb", WT.LPCWSTR),
                    ("lpFile", WT.LPCWSTR), ("lpParameters", WT.LPCWSTR), ("lpDirectory", WT.LPCWSTR),
                    ("nShow", ctypes.c_int), ("hInstApp", WT.HINSTANCE), ("lpIDList", ctypes.c_void_p),
                    ("lpClass", WT.LPCWSTR), ("hkeyClass", WT.HKEY), ("dwHotKey", WT.DWORD),
                    ("hIconOrMonitor", WT.HANDLE), ("hProcess", WT.HANDLE)]
    if getattr(sys, "frozen", False):
        exe, params = sys.executable, arg
    else:
        exe, params = sys.executable, f'-m smalltv {arg}'
    info = SHELLEXECUTEINFOW()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = 0x00000040  # SEE_MASK_NOCLOSEPROCESS
    info.lpVerb, info.lpFile, info.lpParameters, info.nShow = "runas", exe, params, 0
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info)):
        return None
    if not wait or not info.hProcess:
        return 0
    ctypes.windll.kernel32.WaitForSingleObject(info.hProcess, int(timeout * 1000))
    code = WT.DWORD()
    ctypes.windll.kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(info.hProcess)
    return int(code.value)


def last_result() -> dict:
    try:
        return json.loads((shared_dir() / "sensors-install.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def query(timeout: float = 0.8) -> Optional[dict]:
    """Odpowiedź pomocnika albo None, gdy nie działa."""
    try:
        d = http_json(URL, timeout=timeout, local=True)
        return d if isinstance(d, dict) else None
    except Exception:  # noqa: BLE001
        return None


def status() -> Tuple[str, str]:
    """(stan, opis): off | starting | ok | nosensor | error."""
    d = query()
    if d:
        if d.get("ok"):
            return "ok", f"{d.get('cpu_name') or 'CPU'}: {d.get('cpu_temp')}°C"
        return ("nosensor" if d.get("pawnio") else "error"), str(d.get("error") or "")
    if task_installed():
        return "starting", ""
    return "off", ""
