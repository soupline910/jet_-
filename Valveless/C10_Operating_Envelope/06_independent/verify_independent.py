#!/usr/bin/env python3
"""Light final evidence/hash check. Does not rerun a solver or alter inputs."""
import ast
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = ROOT.parents[1]


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    checks, artifacts = [], []
    def check(id_, ok, evidence=None):
        checks.append({"id": id_, "pass": bool(ok), "evidence": evidence})
    for path, expected in load(ROOT / "00_basis/baseline.json")["source_files"].items():
        check("baseline:"+path, sha(REPO / path) == expected, expected)
    check("F_gates_original_sha256", sha(HERE / "gates.json") == "21c3c74bacfbaef9d7511a695619c801dcc2f028b4a8b8d1eddaec2b337db3a1")
    entries = [
        ("baseline_raw_audit.json", "audit_baseline.py", 88),
        ("airflow_FEM_audit_r0.json", "audit_airflow.py", 78),
        ("feed_ledger_audit_r2.json", "audit_feed.py", 767),
        ("thermal_ledger_audit_r1.json", "audit_thermal.py", 807),
        ("thermo_NASA_flux_audit_r2.json", "audit_thermo_r2.py", 688),
        ("connections_documentary_audit_r2.json", "audit_connections.py", 146),
        ("id6_raw_difference_audit_r1.json", "audit_id6.py", 115),
    ]
    for raw, code, count in entries:
        p = HERE / "raw" / raw
        data = load(p)
        status = data.get("numerical_status", data.get("documentary_consistency_status"))
        check(raw+":completed", data["execution_status"] == "RUN_COMPLETED" and status == "PASS")
        check(raw+":all_checks", len(data["checks"]) == count and all(c["pass"] for c in data["checks"]))
        check(raw+":exact_implementation", data["implementation_sha256"] == sha(HERE / code))
        check(raw+":no_primary_functions", data["primary_functions_imported"] is False)
        check(raw+":no_actual_engine_claim", data.get("actual_engine_validated") is not True and data.get("actual_pressure_amplitude_or_demand_identified") is not True)
        for path, expected in data.get("input_hashes", {}).items():
            check(raw+":input:"+path, sha(ROOT / path) == expected)
        for name, expected in data.get("review_inputs_sha256", {}).items():
            check(raw+":input:"+name, sha(ROOT / "04_connections" / name) == expected)
        artifacts.append({"path": "raw/"+raw, "sha256": sha(p), "implementation": code,
            "implementation_sha256": sha(HERE / code), "checks": count, "verdict": status})
    for p in HERE.glob("*.py"):
        tree = ast.parse(p.read_text())
        imported = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module]
        check("syntax_and_no_primary_import:"+p.name, not any("run_feed_transient" in m or "thermal_fv" in m or "acoustic_study" in m or "run_preheat" in m or "run_id6_extension" in m for m in imported))
    aroot = ROOT / "01_engine_airflow"
    sa = load(aroot / "sources/SOURCE_AUDIT_R0.json")
    check("A:frozen_ledger_preserved", sha(aroot / "sources/SOURCE_LEDGER.json") == sa["frozen_ledger_sha256"])
    for row in sa["raw_responses"]:
        check("A:source_hash:"+row["file"], sha(aroot / row["file"]) == row["sha256"])
    croot = ROOT / "03_thermal_interface"
    for path, expected in load(croot / "source_ledger.json")["all_preserved_evidence_sha256"].items():
        check("C:source_hash:"+path, sha(croot / path) == expected)
    eroot = ROOT / "05_combustion_selection"
    es = load(eroot / "sources/SOURCE_LEDGER.json")
    for row in es["entries"]:
        if "path" in row:
            check("E:archived_local_source:"+row["id"], sha(row["path"]) == row["sha256"])
        else:
            check("E:source_response:"+row["id"], sha(eroot / row["response_path"]) == row["response_sha256"])
            check("E:source_extract:"+row["id"], sha(eroot / row["extracted_path"]) == row["extracted_sha256"])
    for row in es["discovery_and_failed_attempts"]:
        check("E:retained_discovery_or_error:"+row["path"], sha(eroot / row["path"]) == row["sha256"])
    for stage in ["campaign_r0", "campaign_r1", "campaign_r2"]:
        check("E:gates_unchanged:"+stage, (eroot / "raw" / stage / "gates_frozen_copy.json").read_bytes() == (eroot / "gates.json").read_bytes())
    r0 = load(HERE / "raw/thermo_NASA_flux_audit_r0_corrected.json")
    check("historical_R0_strict_FAIL_retained", r0["numerical_status"] == "FAIL" and len(r0["failed_checks"]) == 32 and r0["subverdicts"]["element_conservation_F1e-10"] == "FAIL")
    e1 = load(eroot / "raw/campaign_r1/run_receipt.json")
    check("historical_R1_22_exceptions_retained", e1["author_numerical_verdict"] == "FAIL" and len(load(eroot / "raw/campaign_r1/failures.json")) == 22)
    for name in ["connections_documentary_audit_r0_execution_error.json", "feed_ledger_audit_r0_execution_error.json", "feed_ledger_audit_r1_execution_error.json", "thermal_ledger_audit_r0_execution_error.json", "id6_raw_difference_audit_r0_execution_error.json", "thermo_R2_cli_execution_error.json"]:
        check("execution_error_history:"+name, (HERE / "raw" / name).is_file())
    reports = {str(p.relative_to(ROOT)): sha(p) for p in [ROOT / "REPORT_KO.md", croot / "REPORT_KO.md", HERE / "REPORT_KO.md", HERE / "findings.json", ROOT / "07_release/REPRODUCE_KO.md", ROOT / "07_release/RELEASE_STATUS.json"]}
    root_report = (ROOT / "REPORT_KO.md").read_text()
    check("root_report_600s_scope_corrected", "600초는 열/공급 비교 시간에도 사용" not in root_report)
    check("root_report_missing_actual_inputs", "실제 요구 유량" in root_report and "확정하지" in root_report and "50만원 예산 통과는 아니다" in root_report)
    check("root_report_ID6_thermal_not_closed", "열간 연동은 미검증" in root_report and "B39에는 별도 추가 격자 비교를 수행하지 않았다" in root_report)
    check("root_report_separate_historical_failures", "22개 case" in root_report and "1e-10" in root_report and "한도를 완화하지 않았다" in root_report)
    c_report = (croot / "REPORT_KO.md").read_text()
    check("C_report_screen_not_rating", "50°C는 프로젝트 선별값" in c_report and "55개 통과·7개 실패" in c_report and "22개 조건" in c_report)
    check("C_report_ID4_scope", "ID4/OD6mm" in c_report and "B와 실제 결합한 계산도 아니다" in c_report)
    release = load(ROOT / "07_release/RELEASE_STATUS.json")
    for key, row in release["evidence"].items():
        check("release_evidence_hash:"+key, sha(ROOT / row["path"]) == row["sha256"])
    check("release_actual_and_hardware_not_qualified", release["actual_engine_validated"] is False and release["hot_complete_assembly_released"] is False and release["all_required_hardware_gates_pass"] is False and release["best_complete_hot_SKU_combination"] is None and release["complete_landed_budget_KRW"] is None)
    check("release_main_counts", release["conditions"]["main_feed"] == 46 and release["conditions"]["thermal_primary"] == 62 and release["conditions"]["thermal_project_50C_screen_fail"] == 7 and release["conditions"]["thermal_k_property_clamp_cases"] == 22)
    reproduce = (ROOT / "07_release/REPRODUCE_KO.md").read_text()
    check("reproduce_ID6_old_reference_explicit", "원래 ID4 비교 기준은 보존된 `results_campaign_r2`" in reproduce)
    check("reproduce_C9_dependency_limit_explicit", "전체 과거 계보/모든 C9 해시 감사에는 원래 저장소가 필요" in reproduce and "원래 C9 물성 생성까지 재현하려면 C9 전체" in reproduce)
    failed = [c["id"] for c in checks if not c["pass"]]
    result = {"schema": "C10-independent-final-verification-v1", "utc": datetime.now(timezone.utc).isoformat(),
        "implementation_sha256": sha(__file__), "execution_status": "RUN_COMPLETED", "review_status": "PASS" if not failed else "FAIL",
        "scope": "Fresh local hashes, retained numerical verdicts and reviewed report claim scope; no solver rerun or physical validation",
        "checks": checks, "failed_checks": failed, "artifacts": artifacts, "reviewed_reports_sha256": reports,
        "all_latest_raw_numeric_or_documentary_checks": "PASS" if all(a["verdict"] == "PASS" for a in artifacts) else "FAIL",
        "actual_engine_status": "MISSING_INPUT", "hardware_hot_assembly_status": "UNQUALIFIED",
        "full_chain_documentary_fit": False, "complete_budget_KRW": None, "experimental_status": "NOT_RUN"}
    (HERE / "verification.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"out": str(HERE / "verification.json"), "checks": len(checks), "failed_checks": failed, "review_status": result["review_status"]}))
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
