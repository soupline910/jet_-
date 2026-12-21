#!/usr/bin/env python3
"""Compare every pre-existing tracked file against the initial content audit."""
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
initial = json.loads((ROOT / "00_audit/baseline_audit.json").read_text())
files = json.loads((ROOT / "00_audit/preexisting_files_sha256.json").read_text())
missing, changed = [], []
for name, expected in files.items():
    p = REPO / name
    if not p.exists():
        missing.append(name)
    elif hashlib.sha256(p.read_bytes()).hexdigest() != expected:
        changed.append(name)
head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
status = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=normal"], cwd=REPO, text=True).splitlines()
other = [line for line in status if line != "?? Turbojet/C5_Integrated_Core/"]
report = {"observed_utc": datetime.now(timezone.utc).isoformat(), "checked_preexisting_files": len(files), "missing": missing, "changed": changed, "HEAD": head, "initial_HEAD": initial["head"], "head_unchanged": head == initial["head"], "git_status": status, "unexplained_status_lines": other, "status": "PASS" if not (missing or changed or other) and head == initial["head"] else "FAIL", "scope": "All initially tracked content and HEAD; local C5 files are new and uncommitted. This does not prove actions of external services."}
(ROOT / "00_audit/final_preservation_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(report, ensure_ascii=False))
raise SystemExit(0 if report["status"] == "PASS" else 1)
