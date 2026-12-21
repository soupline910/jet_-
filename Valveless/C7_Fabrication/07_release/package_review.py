#!/usr/bin/env python3
"""Package the frozen C7 review artifacts; no design changes or git operations.

Includes selected existing C5/C6 evidence referred to by current C7 JSON. These
are copied into the ZIP only; their workspace bytes are never changed. This is
not the full historical multi-gigabyte CFD campaign or an operating release.
"""
from pathlib import Path
import hashlib
import json
import os
import zipfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
REPO = BASE.parents[1]
ARCHIVE = HERE / "C7_Valveless_R1_Review_Package.zip"
PREFIX = "rocket-planer-review/"
EXCLUDED = {"ARTIFACT_MANIFEST.json", "DOWNLOAD_SHA256.txt", "package_receipt.json",
            "C7_Valveless_R1_Review_Package.zip", "build.lock"}


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load(rel):
    return json.loads((BASE / rel).read_text())


def current_files():
    return sorted(p for p in BASE.rglob("*") if p.is_file()
                  and p.name not in EXCLUDED and "__pycache__" not in p.parts
                  and p.suffix not in {".pyc", ".blend1"})


def dependency_files(files):
    result = set()
    prefixes = ("Valveless/C5_", "Valveless/C6_", "Shared/C6_")

    def walk(value):
        if isinstance(value, str):
            if value.startswith(str(REPO) + os.sep):
                value = value[len(str(REPO)) + 1:]
            if value.startswith(prefixes):
                path = REPO / value
                if path.is_file():
                    if path.stat().st_size > 25 * 1024 ** 2:
                        raise RuntimeError(f"Review dependency too large; classify explicitly: {value}")
                    result.add(path)
        elif isinstance(value, dict):
            for key, item in value.items():
                walk(key)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    for path in files:
        if path.suffix != ".json" or any(part in path.parts for part in ("history", "failed_attempts", "qa_history")):
            continue
        walk(json.loads(path.read_text()))
    return sorted(result)


def preflight():
    master_hash = sha(BASE / "01_parameters/master.json")
    if master_hash != "8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146":
        raise RuntimeError("This release script is locked to the reviewed R1")
    for path, key, expected in [
        ("02_cad/generation_manifest.json", "exact_step_readback_pass", True),
        ("02_cad/blender_reopen_report.json", "all_pass", True),
        ("02_cad/glb_readback.json", "all_pass", True),
        ("02_cad/analytic_chord_bounds.json", "all_pass", True),
        ("03_drawings/drawing_verification.json", "status", "PASS"),
        ("04_manufacturing/revision_consistency_checks.json", "status", "PASS"),
        ("06_verification/independent_step_package_results.json", "status", "PASS"),
    ]:
        data = load(path)
        if data.get(key) != expected:
            raise RuntimeError(f"Failed/missing evidence: {path}:{key}")
        binding = data.get("master_sha256", data.get("root_master_sha256"))
        if binding != master_hash:
            raise RuntimeError(f"Stale master binding: {path}")
    pdf = BASE / "03_drawings/C7_Valveless_Fabrication_Review_KO.pdf"
    if load("03_drawings/drawing_verification.json")["verified_pdf_sha256"] != sha(pdf):
        raise RuntimeError("Drawing check does not reference the actual PDF bytes")
    status = load("07_release/RELEASE_STATUS.json")
    if status.get("package_state") != "LOCAL_REVIEW_PACKAGE_COMPLETE":
        raise RuntimeError("Final integration review still pending")
    if status.get("can_build_functioning_engine_from_package_alone") is not False:
        raise RuntimeError("Unresolved functionality must not be marked released")
    review = load("review/final_review_round1.json")
    if review.get("final_verdict") != "NO_UNRESOLVED_ACTIONABLE_DIGITAL_FINDINGS" or review.get("open_actionable_digital_findings") != []:
        raise RuntimeError("Fresh final review not closed for the digital scope")
    independent = load("06_verification/FINAL_VERDICT.json")
    if independent.get("master_sha256") != master_hash:
        raise RuntimeError("Independent final verdict has a different master")
    if independent["scopes"]["nominal_digital_definition"]["status"] != "PASS" or independent["unresolved_actionable_digital_finding_ids"]:
        raise RuntimeError("Independent nominal digital findings remain open")
    if independent["scopes"]["functional_hot_engine"]["released"] is not False or independent["scopes"]["manufacturing_process"]["released"] is not False:
        raise RuntimeError("Missing process/functional inputs must remain unreleased")
    for record in independent["evidence"]:
        if sha(REPO / record["path"]) != record["sha256"]:
            raise RuntimeError(f"Independent evidence changed: {record['path']}")
    for row in load("00_basis/BASELINE.json")["files"]:
        if sha(REPO / row["path"]) != row["sha256"]:
            raise RuntimeError(f"Preserved source changed: {row['path']}")
    return master_hash


def main():
    master_hash = preflight()
    files = current_files()
    dependencies = dependency_files(files)
    selected = sorted(set(files + dependencies))
    records = [{"path": str(p.relative_to(REPO)), "bytes": p.stat().st_size,
                "sha256": sha(p), "role": "current_C7_or_history" if p.is_relative_to(BASE) else "selected_preserved_reference"}
               for p in selected]
    manifest = {
        "schema": "c7_review_archive_manifest_v1", "master_sha256": master_hash,
        "reference_HEAD": load("00_basis/BASELINE.json")["HEAD"],
        "scope": "C7 nominal review artifacts plus selected cited references; not whole C6 solver campaign or environment image",
        "exclusions": sorted(EXCLUDED) + ["__pycache__", "*.pyc", "*.blend1"],
        "file_count": len(records), "uncompressed_bytes": sum(r["bytes"] for r in records),
        "files": records,
    }
    manifest_path = HERE / "ARTIFACT_MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    with zipfile.ZipFile(ARCHIVE, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in selected + [manifest_path]:
            z.write(path, PREFIX + str(path.relative_to(REPO)))
    archive_hash = sha(ARCHIVE)
    (HERE / "DOWNLOAD_SHA256.txt").write_text(archive_hash + "  " + ARCHIVE.name + "\n")
    # Read every archived byte back and compare with the frozen manifest; CRC
    # alone is not the evidence. Detect concurrent source mutation as well.
    with zipfile.ZipFile(ARCHIVE) as z:
        if z.testzip() is not None:
            raise RuntimeError("Archive CRC failure")
        for record in records:
            raw = z.read(PREFIX + record["path"])
            if len(raw) != record["bytes"] or hashlib.sha256(raw).hexdigest() != record["sha256"]:
                raise RuntimeError(f"Archived bytes mismatch: {record['path']}")
            if sha(REPO / record["path"]) != record["sha256"]:
                raise RuntimeError(f"Concurrent source edit: {record['path']}")
    receipt = {"archive": str(ARCHIVE.relative_to(REPO)), "archive_sha256": archive_hash,
               "archive_bytes": ARCHIVE.stat().st_size, "checked_payload_files": len(records),
               "manifest_sha256": sha(manifest_path), "all_archived_and_workspace_bytes_match": True,
               "packager_sha256": sha(Path(__file__)), "functional_engine_release": False}
    (HERE / "package_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
