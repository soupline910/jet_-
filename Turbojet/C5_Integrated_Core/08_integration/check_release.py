#!/usr/bin/env python3
"""Check active release versions/links while preserving scientific FAIL gates."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
def read(name):
    return json.loads((ROOT / name).read_text())

digest = hashlib.sha256((ROOT / "shared/parameters.json").read_bytes()).hexdigest()
checks = {"shared_digest_file": (ROOT / "shared/parameters.sha256").read_text().split()[0] == digest}
for path, key in [("02_system/results/results.json", "shared_input_sha256"), ("03_compressor/results/results.json", "config_sha256"), ("04_diffuser/results/loss_comparison.json", "parameter_sha256"), ("05_combustor/results/results.json", "shared_parameters_sha256"), ("06_geometry/FINAL_GEOMETRY_VERIFICATION.json", "parameters_sha256"), ("07_verification/system_replay.json", "shared_sha256"), ("07_verification/gate_results.json", "shared_sha256"), ("08_integration/version.json", "shared_sha256"), ("08_integration/reproduction_check/reproduction_summary.json", "shared_sha256"), ("08_integration/viewer_check/result.json", "shared_sha256")]:
    checks["version:" + path] = read(path)[key] == digest
cf = read("04_diffuser/cfd/numerical_validation.json")
checks["nine_CFD_inputs_current"] = len(cf["cases"]) == 9 and all(c["parameter_sha256"] == digest for c in cf["cases"])
checks["primary_component_code_hashes_current"] = all(read("07_verification/system_replay.json")["version_checks"].values())
checks["preexisting_content_unchanged"] = read("00_audit/final_preservation_audit.json")["status"] == "PASS"
checks["saved_PDF_QA"] = read("08_integration/pdf_check/result.json")["status"] == "PASS"
checks["saved_viewer_QA"] = read("08_integration/viewer_check/result.json")["status"] == "PASS"
component_manifests = {}
for name, base_name, field in [("03_compressor/run_manifest.json", "03_compressor", "files_sha256"), ("04_diffuser/artifact_manifest.json", "04_diffuser", "files"), ("05_combustor/artifact_manifest.json", "05_combustor", "files"), ("07_verification/verification_manifest.json", ".", "files")]:
    data = read(name)[field]
    pairs = data.items() if isinstance(data, dict) else [(v["path"], v["sha256"]) for v in data]
    count, mismatches = 0, []
    for rel, expected in pairs:
        p = ROOT / base_name / rel
        count += 1
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != expected:
            mismatches.append(rel)
    component_manifests[name] = {"files": count, "mismatches": mismatches}
    checks["component_manifest:" + name] = not mismatches
e_pairs = [(line.split("  ", 1)[1], line.split("  ", 1)[0]) for line in (ROOT / "06_geometry/ARTIFACTS.sha256").read_text().splitlines()]
e_bad = [name for name, h in e_pairs if not (ROOT / "06_geometry" / name).is_file() or hashlib.sha256((ROOT / "06_geometry" / name).read_bytes()).hexdigest() != h]
component_manifests["06_geometry/ARTIFACTS.sha256"] = {"files": len(e_pairs), "mismatches": e_bad}
checks["component_manifest:06_geometry/ARTIFACTS.sha256"] = not e_bad
docs = ["README_KO.md", "DESIGN_REVIEW_KO.md", "REPRODUCE_KO.md", "TEAM_KO.md", "shared/INTERFACES_KO.md", "shared/CLARIFICATIONS_KO.md", "02_system/README_KO.md", "02_system/report_KO.md", "03_compressor/report_KO.md", "04_diffuser/README_KO.md", "04_diffuser/report_KO.md", "05_combustor/README_KO.md", "05_combustor/report_KO.md", "06_geometry/README_KO.md", "06_geometry/report_KO.md", "07_verification/README_KO.md", "07_verification/report_KO.md"]
broken = []
for name in docs:
    path = ROOT / name
    if not path.exists():
        broken.append({"document": name, "missing": True})
        continue
    for link in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)', path.read_text()):
        target = link.strip("<>").split("#")[0]
        if not target or "://" in target or target.startswith(("mailto:", "data:")):
            continue
        p = Path(target) if target.startswith("/") else path.parent / target
        if not p.exists():
            broken.append({"document": name, "target": target})
checks["authored_navigation_links_exist"] = not broken
gates = read("08_integration/gate_results.json")["gates"]
status = "PASS" if all(checks.values()) else "FAIL"
result = {"status": status, "scope": "Release consistency and navigation only; scientific FAIL/INSUFFICIENT are preserved below", "shared_sha256": digest, "checks": checks, "component_manifest_checks": component_manifests, "broken_links": broken, "scientific_gates": {g["id"]: g["status"] for g in gates}}
(ROOT / "08_integration/release_consistency.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(result, ensure_ascii=False))
raise SystemExit(0 if status == "PASS" else 1)
