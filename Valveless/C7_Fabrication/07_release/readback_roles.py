#!/usr/bin/env python3
"""Serial fresh-process Blender dumps for the independent reader.

This orchestrates saved-file reads only; it does not import a producer geometry
function, alter a model, select physical inputs, or evaluate hot performance.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

BASE = Path(__file__).resolve().parents[1]
REPO = BASE.parents[1]
CAD = BASE / "02_cad"
IV = BASE / "06_verification"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    index_path = CAD / "visual_export_manifest.json"
    index = json.loads(index_path.read_text())
    master_hash = sha(BASE / "01_parameters/master.json")
    if index["master_sha256"] != master_hash:
        raise RuntimeError("Stale visual index")
    records = []
    for role, row in index["roles"].items():
        blend = CAD / row["blend"]
        before = sha(blend)
        out = IV / "fresh_blend" / role
        command = ["blender", "-b", str(blend), "--python",
                   str(IV / "independent_blender_dump.py"), "--", "--out", str(out)]
        subprocess.run(command, cwd=REPO, check=True)
        if sha(blend) != before:
            raise RuntimeError(f"Saved source changed: {role}")
        records.append({"role": role, "command": command,
                        "blend_sha256": before, "raw_json_sha256": sha(out / "raw.json"),
                        "source_unchanged": True})
    result = {"master_sha256": master_hash, "reader_sha256": sha(IV / "independent_blender_dump.py"),
              "scope": "Each role read in its own fresh Blender process; semantic checks are separate",
              "roles": records}
    (BASE / "07_release/fresh_readback_jobs.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"fresh_processes": len(records), "status": "READ_COMPLETED"}))


if __name__ == "__main__":
    main()
