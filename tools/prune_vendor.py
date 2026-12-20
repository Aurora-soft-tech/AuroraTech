"""Remove every vendored three.js addon the site doesn't import (follows imports from /js).

    python tools/prune_vendor.py          # dry run
    python tools/prune_vendor.py --apply
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ADDONS = ROOT / "public/vendor/three/addons"
IMPORT = re.compile(r"""(?:import|export)\s[^'"]*?from\s*['"]([^'"]+)['"]|import\s*['"]([^'"]+)['"]""")


def resolve(spec: str, here: pathlib.Path):
    if spec.startswith("three/addons/"):
        return ADDONS / spec[len("three/addons/"):]
    if spec.startswith("."):
        return (here.parent / spec).resolve()
    return None


def main():
    apply = "--apply" in sys.argv
    seen, todo = set(), list((ROOT / "public/js").rglob("*.js"))
    while todo:
        f = todo.pop()
        if f in seen or not f.exists():
            continue
        seen.add(f)
        for m in IMPORT.finditer(f.read_text(encoding="utf-8", errors="ignore")):
            target = resolve(m.group(1) or m.group(2), f)
            if target and target.suffix == ".js":
                todo.append(target)
    keep = {p.resolve() for p in seen if ADDONS in p.resolve().parents}
    removed = 0
    for p in sorted(ADDONS.rglob("*")):
        if p.is_file() and p.resolve() not in keep:
            removed += 1
            if apply:
                p.unlink()
    if apply:
        for d in sorted((d for d in ADDONS.rglob("*") if d.is_dir()), key=lambda d: -len(d.parts)):
            if not any(d.iterdir()):
                d.rmdir()
        for f in ("three.module.js", "three.core.js"):
            (ROOT / "public/vendor/three/build" / f).unlink(missing_ok=True)
    print("keep:")
    for k in sorted(keep):
        print("  ", k.relative_to(ROOT))
    print(f"{'removed' if apply else 'would remove'} {removed} addon files")


if __name__ == "__main__":
    main()
