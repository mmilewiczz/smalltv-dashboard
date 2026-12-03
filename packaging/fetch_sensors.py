"""Pobiera do smalltv/assets/sensors/ bibliotekę LibreHardwareMonitorLib (NuGet, .NET Framework) z zależnościami
oraz instalator sterownika PawnIO. Uruchamiane w CI przed budowaniem .exe (pliki nie są w repozytorium)."""
import io
import json
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "smalltv" / "assets" / "sensors"
NUGET = "https://api.nuget.org/v3-flatcontainer"
PAWNIO = "https://github.com/namazso/PawnIO.Setup/releases/latest/download/PawnIO_setup.exe"
# najlepsze dopasowanie folderu lib/ dla .NET Framework 4.8 (pythonnet "netfx")
LIBS = ["net48", "net472", "net471", "net47", "net462", "net461", "net46", "net452", "net45", "netstandard2.0"]
FRAMEWORK = {".netframework4.8", ".netframework4.7.2", ".netframework4.7.1", ".netframework4.7", ".netframework4.6.2",
             ".netframework4.6.1", ".netframework4.6", ".netframework4.5", "net48", "net472", "net471", "net47",
             "net462", "net461", "net46", "net45"}


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "smalltv-dashboard-ci"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def latest(pkg: str, minimum: str = "") -> str:
    vers = json.loads(get(f"{NUGET}/{pkg.lower()}/index.json"))["versions"]
    stable = [v for v in vers if "-" not in v] or vers
    key = lambda v: [int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", v)]  # noqa: E731
    if minimum:
        stable = [v for v in stable if key(v) >= key(minimum)] or stable
    return sorted(stable, key=key)[-1]


def _norm(tfm: str) -> str:
    t = urllib.parse.unquote(tfm).lower()
    m = re.match(r"\.netframework(\d)\.(\d)(?:\.(\d))?$", t)
    return f"net{m.group(1)}{m.group(2)}{m.group(3) or ''}" if m else t


def lib_dirs(names) -> dict:
    """Foldery z bibliotekami: lib/<tfm>/ albo runtimes/<rid>/lib/<tfm>/ (bierzemy win/win-x64)."""
    out: dict = {}
    for n in names:
        if not n.lower().endswith(".dll"):
            continue
        parts = n.replace("\\", "/").split("/")
        low = [x.lower() for x in parts]
        if len(parts) >= 3 and low[0] == "lib":
            out.setdefault(_norm(parts[1]), []).append(n)
        elif len(parts) >= 5 and low[0] == "runtimes" and low[1] in ("win", "win-x64") and low[2] == "lib":
            out.setdefault(_norm(parts[3]), []).append(n)
    return out


def fetch(pkg: str, ver: str, seen: set, require: bool = False) -> bool:
    if pkg.lower() in seen:
        return True
    data = get(f"{NUGET}/{pkg.lower()}/{ver}/{pkg.lower()}.{ver}.nupkg")
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    dirs = lib_dirs(names)
    print(f"{pkg} {ver}: foldery lib: {sorted(dirs)}")
    if not dirs:
        print("  zawartość paczki:", ", ".join(n for n in names if not n.endswith((".xml", ".p7s")))[:1500])
    if require and not any(t in dirs for t in LIBS):
        return False
    seen.add(pkg.lower())
    for tfm in LIBS:
        dlls = dirs.get(tfm)
        if dlls:
            for n in dlls:
                (OUT / Path(n).name).write_bytes(z.read(n))
            print(f"{pkg} {ver}: {tfm} -> {', '.join(Path(n).name for n in dlls)}")
            break
    else:
        print(f"{pkg} {ver}: brak bibliotek dla .NET Framework (pomijam)")
    nuspec = next(n for n in names if n.endswith(".nuspec"))
    xml = z.read(nuspec).decode("utf-8", "replace")
    groups = re.findall(r'<group\s+targetFramework="([^"]+)"\s*>(.*?)</group>', xml, re.S)
    chosen = None
    for g, body in groups:
        if g.lower() in FRAMEWORK:
            chosen = body
            break
    if chosen is None:
        chosen = next((b for g, b in groups if g.lower().startswith(".netstandard2.0")), "")
    for dep, rng in re.findall(r'<dependency\s+id="([^"]+)"\s+version="([^"]+)"', chosen):
        v = re.sub(r"[\[\]() ]", "", rng).split(",")[0]
        try:
            fetch(dep, v, seen)
        except Exception as e:  # noqa: BLE001
            print(f"  zależność {dep} {v}: {e}")
    return True


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    vers = json.loads(get(f"{NUGET}/librehardwaremonitorlib/index.json"))["versions"]
    key = lambda v: [int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", v)]  # noqa: E731
    cands = sorted([v for v in vers if "-" not in v and key(v) >= key("0.9.5")], key=key, reverse=True)
    ver = ""
    for v in cands:  # najnowsza wersja, która ma bibliotekę dla .NET Framework (pythonnet „netfx”)
        if fetch("LibreHardwareMonitorLib", v, set(), require=True):
            ver = v
            break
    if not ver:
        print("Żadna wersja LibreHardwareMonitorLib >= 0.9.5 nie ma biblioteki dla .NET Framework")
        return 1
    (OUT / "PawnIO_setup.exe").write_bytes(get(PAWNIO))
    print("PawnIO_setup.exe:", (OUT / "PawnIO_setup.exe").stat().st_size // 1024, "KB")
    (OUT / "VERSION.txt").write_text(f"LibreHardwareMonitorLib {ver} (MPL-2.0)\nPawnIO (namazso)\n", encoding="utf-8")
    if not (OUT / "LibreHardwareMonitorLib.dll").is_file():
        print("BRAK LibreHardwareMonitorLib.dll")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
