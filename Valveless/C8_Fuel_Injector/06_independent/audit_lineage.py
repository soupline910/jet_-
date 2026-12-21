"""Read-only source/checkpoint audit. All outputs stay in 06_independent."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
C8 = HERE.parent
REPO = C8.parents[1]


def digest(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


def main():
    baseline = json.loads((C8/"00_basis/baseline.json").read_text())
    baseline_checks = []
    for relative, expected in baseline["source_files"].items():
        path = REPO/relative
        actual = digest(path) if path.is_file() else None
        baseline_checks.append({"path": relative, "expected_sha256": expected,
                                "observed_sha256": actual, "pass": actual == expected})
    selection_source_checks = []
    selection = C8/"05_selection/selection_inputs.json"
    if selection.exists():
        for source in json.loads(selection.read_text())["sources"]:
            path = REPO/source["path"]
            actual = digest(path) if path.is_file() else None
            selection_source_checks.append({"id": source["id"], "path": source["path"],
                "expected_sha256": source["sha256"], "observed_sha256": actual,
                "pass": actual == source["sha256"]})
    effective_freeze = {}
    freeze_sources = []
    for name in ("THERMO_PRE_RUN_FREEZE.json", "FEED_PRE_RUN_FREEZE.json", "NUMERICAL_FIX_R1_FREEZE.json"):
        path = C8/"00_basis"/name
        if path.exists():
            record = json.loads(path.read_text())
            freeze_sources.append({"path": str(path.relative_to(C8)), "sha256": digest(path)})
            effective_freeze.update(record.get("files", record.get("hashes", {})))
    freeze_checks = []
    for relative, expected in effective_freeze.items():
        path = C8/relative
        actual = digest(path) if path.is_file() else None
        freeze_checks.append({"path": relative, "expected_sha256": expected,
                              "observed_sha256": actual, "pass": actual == expected})
    artifact_checks = []
    thermo = C8/"03_thermochemistry/results/campaign_r1"
    manifest = thermo/"artifact_manifest.json"
    if manifest.exists():
        for row in json.loads(manifest.read_text()):
            path = thermo/row["path"]
            actual = digest(path) if path.is_file() else None
            artifact_checks.append({"path": str(path.relative_to(C8)),
                                   "expected_sha256": row["sha256"], "observed_sha256": actual,
                                   "pass": actual == row["sha256"] and path.stat().st_size == row["size_bytes"]})
    inputs = []
    include_suffixes = {".json", ".py", ".csv", ".gz", ".yaml", ".md", ".log"}
    for directory in ("00_basis", "01_fuels", "02_injectors", "03_thermochemistry",
                      "04_feed_dynamics", "05_selection"):
        for path in sorted((C8/directory).rglob("*")):
            if path.is_file() and path.suffix in include_suffixes and "__pycache__" not in path.parts:
                inputs.append({"path": str(path.relative_to(C8)),
                               "bytes": path.stat().st_size, "sha256": digest(path)})
    receipt = {"schema": "C8_independent_lineage_audit_v1",
               "observed_utc": datetime.now(timezone.utc).isoformat(),
               "baseline_reference_sha256": digest(C8/"00_basis/baseline.json"),
               "auditor_sha256": digest(Path(__file__)),
               "baseline_checks": baseline_checks,
               "baseline_tracked_files_pass": all(x["pass"] for x in baseline_checks),
               "selection_source_checks": selection_source_checks,
               "selection_sources_pass": all(x["pass"] for x in selection_source_checks),
               "effective_freeze_source_records": freeze_sources,
               "effective_freeze_checks": freeze_checks,
               "effective_freeze_pass": all(x["pass"] for x in freeze_checks),
               "thermo_campaign_artifact_checks": artifact_checks,
               "thermo_campaign_artifact_manifest_pass": all(x["pass"] for x in artifact_checks),
               "coverage_note": "Only four files tracked in C8 baseline are byte-compared here; this does not assert an independent whole-repository or whole-C7 scan.",
               "reviewed_input_and_checkpoint_hashes": inputs}
    (HERE/"raw").mkdir(exist_ok=True)
    destination = HERE/"raw/checkpoint_lineage.json"
    destination.write_text(json.dumps(receipt, indent=2, ensure_ascii=False)+"\n")
    print(json.dumps({"tracked_baseline_files": len(baseline_checks),
                      "pass": receipt["baseline_tracked_files_pass"],
                      "checkpoint_files_hashed": len(inputs),
                      "receipt": str(destination)}, ensure_ascii=False))
    if not all(receipt[key] for key in ("baseline_tracked_files_pass", "selection_sources_pass", "effective_freeze_pass", "thermo_campaign_artifact_manifest_pass")):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
