#!/usr/bin/env python3
"""Read-only local provenance and exact/family-scope review of D evidence."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
D = ROOT/"04_connections"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out).resolve()
    if out.exists() or HERE not in out.parents:
        raise ValueError("Output must be new and inside 06_independent")
    ledger = load(D/"source_ledger.json")
    assembly = load(D/"connections.json")
    bom = load(D/"candidate_bom.json")
    manifest = load(D/"artifact_manifest.json")
    comp = {c["id"]: c for c in assembly["components"]}
    joints = {j["id"]: j for j in assembly["interfaces"]}
    checks = []
    for item in manifest["files"]:
        p = D/item["path"]
        checks.append({"id": "F03:D_manifest:"+item["path"], "pass": p.stat().st_size == item["bytes"] and sha(p) == item["sha256"]})
    sources = []
    for source in ledger["sources"]:
        page, raw = D/source["page_text"], D/source["raw_tool_response"]
        ok = sha(page) == source["page_text_sha256"] and sha(raw) == source["raw_tool_response_sha256"]
        checks.append({"id": "F03:D_response_and_extract_hash:"+source["source_id"], "pass": ok})
        sources.append({"source_id": source["source_id"], "url": source["url"], "retained_page": source["page_text"],
            "retained_response": source["raw_tool_response"], "hashes_match": ok,
            "publisher_original_bytes": source["original_document_bytes_downloaded"], "limitation": source["limitations"]})
    # Evidence clauses manually selected from retained official extracts.
    clauses = {
        "D01": ["Rubber assembly admissible temperature TS -30°C to +70°C"],
        "D05": ["3/8 in. Female NPT x 3/8 in. Male ISO Parallel Thread, Straight Shoulder", "SS-6-A-6RS"],
        "D06": ["SS-6-RS-2V", "Fluorocarbon FKM Inner Ring"],
        "D07": ["3/8 in. Male NPT x 1/8 in. Female NPT", "SS-6-RB-2"],
        "D09": ["SS-2MG4", "Female NPT", "400 (204)", "-10 (-23)", "0.03"],
        "D10": ["Downstream pressure 500 psig (34.4 bar) max when valve requires adjustment"],
        "C9_H11": ["| CF A | G ⅜ | 4.0 | 0.54 | 0…6 | 0…10 | FKM | 42 | 322103 |"],
    }
    evidence_rows = []
    for sid, required in clauses.items():
        source = next(s for s in ledger["sources"] if s["source_id"] == sid)
        text = (D/source["page_text"]).read_text()
        for clause in required:
            ok = clause in text
            checks.append({"id": "F03:retained_exact_clause:"+sid+":"+clause, "pass": ok})
            evidence_rows.append({"source_id": sid, "clause": clause, "present": ok})
    scope_checks = {
        "no_full_chain_documentary_fit": assembly["full_chain_documentary_fit"] is False,
        "no_full_chain_experiment": assembly["full_chain_assembled_and_tested"] is False,
        "no_system_pressure_qualification": assembly["system_pressure_qualified"] is False,
        "no_hot_assembly_qualification": assembly["hot_assembly_qualified"] is False,
        "actual_demand_missing": assembly["actual_required_fuel_kg_s"] is None,
        "actual_pressure_missing": assembly["actual_chamber_pressure_trace"] is None,
        "actual_temperature_missing": assembly["actual_hardware_temperature_trace"] is None,
        "complete_budget_unknown": bom["complete_total_KRW"] is None and bom["budget_pass"] is None,
        "unknown_costs_not_zero": bom["missing_costs_are_zero"] is False and all(r["extended_landed_price_KRW"] is None for r in bom["rows"]),
        "family_hose_temperature_labeled": comp["H_GOK"]["temperature_range_C"] == [-30, 70] and "family" in comp["H_GOK"]["temperature_scope"],
        "family_gasket_temperature_labeled": comp["G_RS"]["temperature_range_C"] == [-15, 204] and "family" in comp["G_RS"]["temperature_scope"],
        "body_temperature_not_assembly": comp["A_RS"]["qualified_assembly_temperature_range_C"] is None and comp["A_RB"]["qualified_assembly_temperature_range_C"] is None,
        "exact_alternate_temperature": comp["M_ALT"]["temperature_range_C"] == [-23, 204] and "exact" in comp["M_ALT"]["temperature_scope"],
        "meter_not_shutoff": comp["M_ALT"]["shutoff_rated"] is False,
        "valve_medium_vs_ambient": comp["V_BURKERT"]["medium_temperature_range_C"] == [0, 125] and comp["V_BURKERT"]["ambient_maximum_C"] == 55,
        "valve_pipe_port_seal_unknown": comp["V_BURKERT"]["pipe_port_seal_material"] is None,
        "LH_RH_sex_direct_joint_rejected": joints["J03_REJECT"]["status"] == "REJECT_DIRECT_CONNECTION",
        "RS_counterface_unresolved": joints["J04"]["status"] == "THREAD_MATCH_ONLY_COUNTERFACE_PENDING",
        "C7_service_stub_repurpose_rejected": joints["J08_REJECT"]["status"] == "REJECT_REPURPOSE_OF_CAPPED_SERVICE_STUB",
        "M16_vs_G3_8_direct_rejected": joints["J10_REJECT"]["status"] == "REJECT_DIRECT_CONNECTION",
    }
    for name, ok in scope_checks.items():
        checks.append({"id": "F09:"+name, "pass": ok})
    failed = [c["id"] for c in checks if not c["pass"]]
    result = {"schema": "C10-independent-connection-documentary-audit-v1", "utc": datetime.now(timezone.utc).isoformat(),
        "implementation_sha256": sha(__file__), "primary_functions_imported": False,
        "review_inputs_sha256": {p.name: sha(p) for p in [D/"source_ledger.json", D/"connections.json", D/"candidate_bom.json", D/"artifact_manifest.json"]},
        "sources": sources, "selected_evidence_clauses": evidence_rows, "checks": checks, "failed_checks": failed,
        "documentary_consistency_status": "PASS" if not failed else "FAIL", "execution_status": "RUN_COMPLETED",
        "hardware_fit_status": "INCOMPLETE", "actual_pressure_status": "UNQUALIFIED", "hot_assembly_status": "UNQUALIFIED",
        "budget_status": "UNRESOLVED", "experimental_status": "NOT_RUN", "actual_engine_validated": False,
        "limitations": ["Independent local integrity/claim-scope review of saved connector extracts; no independent publisher-byte authentication",
            "Family ratings and exact product identity do not qualify a delivered assembled chain",
            "Exact inlet valve, hose-to-valve path, RS counterface, sealant, hot lance and complete landed prices remain missing"]}
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"out": str(out), "sources": len(sources), "checks": len(checks), "failed_checks": failed, "documentary_consistency_status": result["documentary_consistency_status"]}))
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
