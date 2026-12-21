"""Refresh D artifacts after a root-owned input revision with unchanged numbers.

Refuses stale A states and refuses to relabel the report if its common numerical
boundary changed. It never writes shared inputs or the frozen cycle API module.
"""
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import combustor_model as model


def main():
    folder = Path(__file__).resolve().parent
    parameters = folder.parent / "shared" / "parameters.json"
    common = folder.parent / "02_system" / "results" / "common_state_for_D.json"
    raw = parameters.read_bytes()
    config = json.loads(raw)
    fingerprint = hashlib.sha256(raw).hexdigest()
    state = json.loads(common.read_text())
    if state["shared_input_sha256"] != fingerprint:
        raise ValueError("A common-state file has not yet been regenerated for the frozen shared input")
    old_result = folder / "results" / "results.json"
    if old_result.exists():
        previous = json.loads(old_result.read_text())["reference_state"]
        for key in ("mdot_air_kg_s", "Pt4_Pa", "Tt4_K", "Tt5_K"):
            if not math.isclose(previous[key], state[key], rel_tol=1e-10, abs_tol=1e-10):
                raise ValueError("Common boundary changed; manually update report numbers before provenance-only refresh: " + key)
    api_hash_before = hashlib.sha256((folder / "combustor_model.py").read_bytes()).hexdigest()
    model.run_from_parameters(parameters, folder / "results" / "sizing_reference")
    model.run_from_parameters(parameters, folder / "results", common)
    for arguments in (
        ["build_review.py", "--out", "results/sizing_reference"],
        ["build_review.py", "--state", str(common), "--out", "results"],
        ["verify_combustor.py", "--parameters", str(parameters), "--variant", "minimal_change"],
    ):
        subprocess.run([sys.executable, *arguments], cwd=folder, check=True, capture_output=True, text=True)
    if hashlib.sha256((folder / "combustor_model.py").read_bytes()).hexdigest() != api_hash_before:
        raise ValueError("Frozen API module changed during refresh")
    report = folder / "report_KO.md"
    text = report.read_text()
    text, count = re.subn(
        r"입력은 C5-R[0-9.]+ (\[공유 파라미터\]\(../shared/parameters.json\)), SHA-256 `[a-f0-9]{64}`다\.",
        "입력은 " + config["revision"] + r" \1, SHA-256 `" + fingerprint + "`다.", text)
    if count != 1:
        raise ValueError("Expected exactly one report shared-input revision/hash line")
    report.write_text(text)
    items = []
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix in (".py", ".md", ".txt", ".json", ".csv") and path.name != "artifact_manifest.json":
            items.append({"path": str(path.relative_to(folder)), "bytes": path.stat().st_size,
                          "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    manifest = {"shared_parameters_path": "../shared/parameters.json", "shared_parameters_sha256": fingerprint,
                "module_sha256": api_hash_before, "files": items,
                "scope": "D-owned combustor artifacts only; mathematical/cold reduced-order models and sourced evidence, no reacting or physical life validation"}
    (folder / "artifact_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"revision": config["revision"], "shared_sha256": fingerprint,
                      "D_API_sha256": api_hash_before, "common_case": state["case_id"],
                      "nominal_boundary_unchanged": True, "checks": 13,
                      "manifest_files": len(items)}, indent=2))


if __name__ == "__main__":
    main()
