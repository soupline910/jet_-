#!/usr/bin/env python3
"""Create or read-only verify a SHA-256 manifest of the local review package."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "SHA256SUMS"


def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def included(p):
    return p.is_file() and p != MANIFEST and not any(x in p.parts for x in ("__pycache__", "node_modules", ".git")) and not p.name.endswith((".pyc", ".blend1", ".blend2")) and p.name != ".DS_Store"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verify", action="store_true", help="Read-only; fail on changed, missing or additional included files")
    a = ap.parse_args()
    paths = sorted(p for p in ROOT.rglob("*") if included(p))
    current = {str(p.relative_to(ROOT)): digest(p) for p in paths}
    if a.verify:
        expected = {}
        for line in MANIFEST.read_text().splitlines():
            value, name = line.split("  ", 1)
            expected[name] = value
        missing = sorted(expected.keys() - current.keys())
        extra = sorted(current.keys() - expected.keys())
        changed = sorted(n for n in expected.keys() & current.keys() if expected[n] != current[n])
        status = "PASS" if not (missing or extra or changed) else "FAIL"
        print(json.dumps({"status": status, "files": len(current), "missing": missing, "extra": extra, "changed": changed}))
        return int(status != "PASS")
    MANIFEST.write_text("".join(f"{value}  {name}\n" for name, value in current.items()))
    print(json.dumps({"manifest": str(MANIFEST), "files": len(current), "bytes": sum(p.stat().st_size for p in paths), "manifest_sha256": digest(MANIFEST)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
