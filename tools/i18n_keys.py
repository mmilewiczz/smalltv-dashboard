"""Wypisuje wszystkie teksty do tłumaczenia (klucze polskie) znalezione w smalltv/."""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "smalltv"
CLASS_ATTRS = {"NAME", "DESCRIPTION", "HELP"}
ERR_CLASSES = {"ScreenError", "DeviceError"}
# słowniki/listy, których wartości idą przez _() dynamicznie
DYN_NAMES = {"STATES", "BANDS", "CI_BADGE", "LABELS", "UI_THEMES", "CODES"}
SKIP_FIRST = {"UI_THEMES", "CODES"}  # (kod, tekst)


def const_str(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return n.value
    if isinstance(n, ast.JoinedStr):
        return None
    return None


def strings_in(n):
    for x in ast.walk(n):
        s = const_str(x)
        if s is not None:
            yield s


def collect(bare=None):
    """bare - lista, do której trafią teksty podane do ScreenError/DeviceError bez _()."""
    keys = {}
    dynamic = []
    for path in sorted(ROOT.rglob("*.py")):
        if path.name in ("i18n_data.py",):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        rel = path.relative_to(ROOT.parent)

        def add(s, node):
            if s and s.strip():
                keys.setdefault(s, f"{rel}:{getattr(node, 'lineno', 0)}")

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else ""
                if name == "_" and node.args:
                    s = const_str(node.args[0])
                    if s is not None:
                        add(s, node)
                    else:
                        dynamic.append(f"{rel}:{node.lineno}: {ast.unparse(node.args[0])}")
                elif name in ERR_CLASSES:
                    for a in node.args[:2]:
                        add(const_str(a), node)
                        if bare is not None and const_str(a):
                            bare.append(f"{rel}:{node.lineno}: {const_str(a)!r}")
                    for kw in node.keywords:
                        if kw.arg == "hint":
                            add(const_str(kw.value), node)
                elif name == "Field":
                    if len(node.args) > 1:
                        add(const_str(node.args[1]), node)
                    for kw in node.keywords:
                        if kw.arg in ("label", "help"):
                            add(const_str(kw.value), node)
            elif isinstance(node, ast.ClassDef):
                for st in node.body:
                    if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
                        t = st.targets[0].id
                        if t in CLASS_ATTRS:
                            add(const_str(st.value), st)
                        elif t == "LINKS" and isinstance(st.value, (ast.List, ast.Tuple)):
                            for el in st.value.elts:
                                if isinstance(el, (ast.Tuple, ast.List)) and el.elts:
                                    add(const_str(el.elts[0]), st)
                    if isinstance(st, ast.FunctionDef) and st.name == "missing":
                        for r in ast.walk(st):
                            if isinstance(r, ast.Return) and r.value is not None:
                                for s in strings_in(r.value):
                                    if not (s.isidentifier() or len(s) < 2):  # klucze konfiguracji
                                        add(s, r)
            elif ((isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name))
                  or (isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value)):
                tgt = node.targets[0] if isinstance(node, ast.Assign) else node.target
                if tgt.id in DYN_NAMES:
                    v = node.value
                    vals = []
                    if isinstance(v, ast.Dict):
                        vals = v.values
                    elif isinstance(v, (ast.List, ast.Tuple)):
                        vals = v.elts
                    for el in vals:
                        if isinstance(el, (ast.Tuple, ast.List)):
                            # (próg, etykieta, kolor) / (wartość, etykieta) - bierzemy teksty niebędące kodami
                            strs = [const_str(e) for e in el.elts if const_str(e) is not None]
                            if tgt.id in SKIP_FIRST:
                                strs = strs[1:]
                            for s in strs:
                                add(s, node)
                        else:
                            add(const_str(el), node)
    return keys, dynamic


if __name__ == "__main__":
    keys, dynamic = collect()
    if "--dynamic" in sys.argv:
        print("\n".join(dynamic))
    else:
        for k, where in keys.items():
            print(f"{where}\t{k!r}")
        print(len(keys), "kluczy", file=sys.stderr)
