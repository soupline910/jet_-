#!/usr/bin/env python3
"""Check C7 source integrity, purchase unknowns and actual SVG assets."""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    inp = json.loads((HERE / "selection_inputs.json").read_text())
    procurement = json.loads((HERE / "procurement_acceptance_matrix.json").read_text())
    baseline = json.loads((HERE.parent / "00_basis/baseline.json").read_text())
    criteria = json.loads((HERE / "decision_criteria.json").read_text())
    checks = []

    def check(name: str, ok: bool, detail: object) -> None:
        checks.append({"id": name, "pass": bool(ok), "detail": detail})

    for row in inp["sources"]:
        path = REPO / row["path"]
        check(f"source_{row['id']}_hash", path.exists() and sha(path) == row["sha256"], row["path"])
    for rel, frozen_sha in baseline["source_files"].items():
        path = REPO / rel
        check(f"C7_baseline_{Path(rel).name}", path.exists() and sha(path) == frozen_sha, rel)
    rows = procurement["rows"]
    check("procurement_scope_22_rows", len(rows) == 22, len(rows))
    unknown_fields = ["manufacturer", "exact_SKU", "actual_orifice_m", "actual_supply_setpoint_Pa_abs", "unit_price_KRW", "price_evidence", "ownership_or_rental_status"]
    check("procurement_unknowns_preserved", all(r[k] is None for r in rows for k in unknown_fields), unknown_fields)
    check("full_cost_not_zero", procurement["full_system_cost_KRW"] is None and procurement["budget_target_met"] is None, "unknown full-system affordability")
    check("500k_partial_body_arithmetic", inp["budget"]["planning_remainder_after_low_body_KRW"] == 119004 and inp["budget"]["planning_overrun_at_high_body_KRW"] == 507490, inp["budget"])
    with (HERE / "procurement_acceptance_matrix.csv").open(encoding="utf-8-sig", newline="") as f:
        csv_rows = list(csv.DictReader(f))
    check("csv_json_row_identity", [r["id"] for r in csv_rows] == [r["id"] for r in rows], [r["id"] for r in csv_rows])
    check("csv_price_unknown_empty", all(r["unit_price_KRW"] == "" for r in csv_rows), "CSV empty means JSON null, not zero")
    check("criteria_before_result_review_declared", criteria["results_read_at_freeze"] is False, criteria["frozen_utc"])
    for name in ["architecture.svg", "architecture_KO.svg"]:
        root = ElementTree.parse(HERE / name).getroot()
        texts = [e.text or "" for e in root.iter("{http://www.w3.org/2000/svg}text")]
        check(f"{name}_actual_xml", root.attrib.get("viewBox") == "0 0 1600 1080" and len(texts) == 64, {"text_nodes": len(texts)})
    check("KO_font_declared", "Noto Sans CJK KR" in (HERE / "architecture_KO.svg").read_text(), "Noto Sans CJK KR available in managed image")
    check("KO_and_EN_rendered", all((HERE / n).is_file() and (HERE / n).stat().st_size > 10000 for n in ["architecture.png", "architecture_KO.png"]), "PNG renders were viewed by author")
    if (HERE / "selection_decision.json").exists():
        decision = json.loads((HERE / "selection_decision.json").read_text())
        snapshot = json.loads((HERE / "selection_evidence_snapshot.json").read_text())
        claim_map = json.loads((HERE / "source_to_claim_map.json").read_text())
        check("decision_unknown_parts_and_operating_values", all(decision[k] is None for k in ["actual_product", "exact_injector_SKU", "orifice_m", "Cd", "actual_supply_setpoint_Pa_abs", "actual_fuel_demand_kg_s", "full_system_cost_KRW", "budget_target_met"]), "Architecture choice does not invent missing operating inputs")
        check("no_physical_engine_pass", not any(decision[k] for k in ["C7_geometry_modified", "C7_capped_stub_repurposed", "self_sustained_hot_operation_validated", "thrust_validated", "mission_600s_validated"]), "No C7 modification or engine-performance claim")
        evidence_rows = [e for c in claim_map["claims"] for e in c.get("evidence", [])]
        check("claim_map_actual_files_and_hashes", all((HERE.parent / e["path"]).is_file() and sha(HERE.parent / e["path"]) == e["sha256"] for e in evidence_rows), {"claims": len(claim_map["claims"]), "file_references": len(evidence_rows)})
        check("snapshot_actual_file_hashes", all((HERE.parent / e["path"]).is_file() and sha(HERE.parent / e["path"]) == e["sha256"] for e in snapshot["sources"]), len(snapshot["sources"]))
        check("review_status_consistent", decision["independent_review_status"] == snapshot["independent_review_status"] == claim_map["independent_review_status"], decision["independent_review_status"])
        if decision["independent_review_status"] == "passed":
            check("actual_independent_review_pass_and_hash", bool(decision["independent_evidence"]) and all(sha(HERE.parent / e["path"]) == e["sha256"] and json.loads((HERE.parent / e["path"]).read_text()).get("pass") is True for e in decision["independent_evidence"]), decision["independent_evidence"])
        ctime = datetime.fromisoformat(criteria["frozen_utc"])
        check("criteria_predate_actual_campaign_completions", all(ctime < datetime.fromisoformat(t) for t in snapshot["selection_written_after_actual_run_completions"].values()), snapshot["selection_written_after_actual_run_completions"])
    result = {"schema": "C8_selection_asset_verification_v1", "created_utc": datetime.now(timezone.utc).isoformat(), "all_pass": all(c["pass"] for c in checks), "checks": checks,
              "verification_scope": "Read-only lineage, explicit procurement unknowns, budget arithmetic and diagram asset completeness; no physical system or engine performance qualification"}
    (HERE / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"all_pass": result["all_pass"], "checks": len(checks)}, ensure_ascii=False))
    if not result["all_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
