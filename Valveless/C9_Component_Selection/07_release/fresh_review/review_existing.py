"""Fresh read-only claim/choice checks; never imports campaign functions or runs solvers."""
from __future__ import annotations

import collections
import csv
import datetime as dt
import gzip
import hashlib
import itertools
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
REPO = BASE.parents[1]


def read_json(rel):
    return json.loads((BASE / rel).read_text())


def read_csv(rel):
    with (BASE / rel).open(newline="") as f:
        return list(csv.DictReader(f))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def merge(intervals):
    result = []
    for lo, hi in sorted(intervals):
        if result and lo <= result[-1][1]:
            result[-1][1] = max(result[-1][1], hi)
        else:
            result.append([lo, hi])
    return result


def main():
    baseline = read_json("00_basis/baseline.json")
    preserved = [dict(path=p, expected=h, actual=digest(REPO / p))
                 for p, h in baseline["source_files"].items()]
    for row in preserved:
        row["pass"] = row["actual"] == row["expected"]

    source_hash_checks = []
    for sub, ledger_name in [("01_injector_catalog", "SOURCE_LEDGER.json"),
                             ("02_supply_hardware", "source_ledger.json")]:
        ledger = read_json(f"{sub}/{ledger_name}")
        sources = ledger["sources"] if isinstance(ledger, dict) else ledger
        for rec in sources:
            for path_key, hash_key in [("page_text", "page_text_sha256"),
                                       ("raw_tool_response", "raw_tool_response_sha256"),
                                       ("page_archive", "page_text_sha256")]:
                if path_key in rec and hash_key in rec:
                    f = BASE / sub / rec[path_key]
                    actual = digest(f) if f.exists() else None
                    source_hash_checks.append(dict(source=rec["source_id"],
                        path=str(f.relative_to(BASE)), expected=rec[hash_key],
                        actual=actual, pass_=actual == rec[hash_key]))

    records = read_json("01_injector_catalog/injector_catalog.json")["catalog_records"]
    bores = {r["sku"]: dict(inch=r["bore_in"], mm=r["bore_mm"],
        unit_conversion_matches=abs(r["bore_mm"] - 25.4 * r["bore_in"]) < 1e-12,
        hot_engine_use_status=r["hot_engine_use_status"],
        propane_specific_approval=r["propane_specific_approval"],
        maximum_temperature_C=r["maximum_temperature_C"]) for r in records}

    holds = read_csv("04_system_simulation/results_r0/catalog_holdout.csv")
    holdout = {}
    for sku in bores:
        rows = [r for r in holds if r["sku"] == sku]
        holdout[sku] = dict(catalogue_rows=len(rows),
            constant_holdout_max=max(abs(float(r["constant50_relative_error"]))
                for r in rows if r["constant50_role"] == "heldout"),
            interpolation_holdout_max=max(abs(float(r["sparse_interpolation_relative_error"]))
                for r in rows if r["sparse_interpolation_role"] == "heldout"))

    rows = read_csv("03_supply_limits/results/campaign_r0/summary_dt1.csv")
    source_counts = dict(requested=len(rows),
        initial_only=sum(float(r["last_model_time_s"]) == 0 for r in rows),
        advanced=sum(float(r["last_model_time_s"]) > 0 for r in rows),
        complete_600s=sum(float(r["last_model_time_s"]) == 600 for r in rows),
        advanced_early_stop=sum(0 < float(r["last_model_time_s"]) < 600 for r in rows))
    operating = read_csv("04_system_simulation/results_r0/operating_map.csv")
    status_counts = dict(collections.Counter(r["status"] for r in operating))
    raw = BASE / "04_system_simulation/results_r0/raw_phase"
    trace_counts = []
    for f in sorted(raw.glob("*.csv.gz")):
        with gzip.open(f, "rt") as stream:
            states = sum(1 for _ in stream) - 1
        trace_counts.append(dict(file=f.name, states=states))

    endpoints = read_csv("04_system_simulation/results_r0/robust_intervals_GOK.csv")
    intervals = {r["sku"]: [float(r["robust_min_g_s"]), float(r["robust_max_g_s"])]
                 for r in endpoints if r["all_scenarios_valid"] == "True"}
    union = merge(intervals.values())
    winners = []
    for n in range(len(intervals) + 1):
        for subset in itertools.combinations(intervals, n):
            if merge(intervals[sku] for sku in subset) == union:
                winners.append(list(subset))
        if winners:
            break

    hose = read_csv("04_system_simulation/hose_supplement_r0/named_hose_minimum_pressure.csv")
    targets = read_csv("03_supply_limits/results/targeted_r0/outcomes_dt0p5.csv")
    named_targets = [r for r in targets if r["group_id"].startswith("GOK0450200")]
    target_checks = []
    for r in named_targets:
        target_checks.append(dict(sku=r["sku"],
            setpoint_bar_g=float(r["outlet_setpoint_bar_g_assumed"]),
            required_cylinder_bar_abs=float(r["required_cylinder_bar_abs"]),
            P600_bar_abs=float(r["P600_bar_abs"]),
            P600_margin_bar=float(r["P600_margin_bar"]),
            first_pressure_crossing_s=(float(r["first_pressure_crossing_s"])
                if r["first_pressure_crossing_s"] else None),
            conditional_600s_source_pass=r["conditional_600s_source_pass"] == "True",
            headroom_arithmetic_error_bar=float(r["required_cylinder_bar_abs"])
                - float(r["outlet_setpoint_bar_g_assumed"]) - 2.51325,
            energy_ledger_arithmetic_residual_J=float(r["deltaU600_J"])
                - float(r["Qin600_J"]) + float(r["Hout600_J"])))

    decision = read_json("05_selection/selection_decision.json")
    quote = read_json("05_selection/quote_register.json")
    requirements = read_json("05_selection/requirements.json")
    bom = read_json("05_selection/kit_bom.json")
    droop = decision["coupled_1p2g_s_example"]["B55_droop10percent_source_check"]
    droop_check = dict(nominal_setpoint_Pa_g=droop["setpoint_Pa_g_assumed"],
        loaded_outlet_Pa_g=droop["loaded_outlet_pd_alternative"]["p1_loaded_Pa_g_assumed"],
        loaded_pressure_error_Pa=droop["setpoint_Pa_g_assumed"] * .9
            - droop["loaded_outlet_pd_alternative"]["p1_loaded_Pa_g_assumed"],
        manufacturer_pd_definition_verified=droop["pd_definition_verified"],
        actual_hardware_failure_proven=droop["actual_hardware_failure_proven"],
        resolved_10percent_droop_hardware_pass=droop["resolved_10percent_droop_hardware_pass"])
    audits = {}
    for name in ["coupled_campaign_audit", "tank_campaign_audit", "supplement_audit_r1"]:
        d = read_json(f"06_independent/raw/{name}.json")
        audits[name] = {k: v for k, v in d.items()
                        if not isinstance(v, (dict, list))}

    files_reviewed = [
        "REPORT_KO.md", "07_release/C9_Component_Selection_KO.pdf",
        "07_release/pdf_verification.json", "07_release/PDF_RENDER_CORRECTION.json",
        "07_release/REPRODUCE_KO.md",
        "00_basis/SCOPE_AND_PLAN_KO.md", "00_basis/baseline.json", "00_basis/ROOT_FINDINGS.json",
        "01_injector_catalog/REPORT_KO.md", "01_injector_catalog/injector_catalog.json",
        "01_injector_catalog/SOURCE_LEDGER.json", "01_injector_catalog/air_curves.json",
        "02_supply_hardware/REPORT_KO.md", "02_supply_hardware/pressure_handoff.json",
        "02_supply_hardware/source_ledger.json", "03_supply_limits/REPORT_KO.md",
        "02_supply_hardware/bom_I08_wording_delta_record.json",
        "02_supply_hardware/evidence/history/2026-10-30_bom_I08_wording_correction/supply_bom_candidates_before_I08.json",
        "03_supply_limits/inputs.json", "03_supply_limits/TARGETED_REPORT_KO.md",
        "03_supply_limits/results/campaign_r0/summary_dt1.csv",
        "03_supply_limits/results/targeted_r0/outcomes_dt0p5.csv",
        "04_system_simulation/REPORT_KO.md", "04_system_simulation/run_coupled_screen.py",
        "04_system_simulation/results_r0/verification.json",
        "04_system_simulation/results_r0/catalog_holdout.csv",
        "04_system_simulation/results_r0/operating_map.csv",
        "04_system_simulation/results_r0/robust_intervals_GOK.csv",
        "04_system_simulation/hose_supplement_r0/summary.json",
        "04_system_simulation/hose_supplement_r0/named_hose_minimum_pressure.csv",
        "05_selection/REPORT_KO.md", "05_selection/DECISION_RULE_KO.md",
        "05_selection/selection_decision.json", "05_selection/kit_bom.json",
        "05_selection/quote_register.json", "05_selection/requirements.json",
        "05_selection/subset_coverage_check.json", "05_selection/source_to_claim_map.json",
        "05_selection/verification.json", "05_selection/evidence_snapshot.json",
        "05_selection/FINAL_HANDOFF.json",
        "06_independent/REPORT_KO.md", "06_independent/findings.json",
        "06_independent/raw/coupled_campaign_audit.json",
        "06_independent/raw/tank_campaign_audit.json",
        "06_independent/raw/supplement_audit_r1.json",
        "06_independent/raw/run_lineage_audit_r2.json",
        "06_independent/raw/run_lineage_audit_r5.json",
        "06_independent/raw/hardware_lineage_audit_r3.json",
        "06_independent/raw/targeted_supply_audit.json", "06_independent/verification.json"]
    reviewed = [dict(path=rel, size_bytes=(BASE / rel).stat().st_size,
                     sha256=digest(BASE / rel)) for rel in files_reviewed]
    result = dict(schema="C9-fresh-final-review-existing-evidence-v1",
        created_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        reviewer="/root/c9_final_review",
        scope="Adversarial claim/source/choice audit and read-only arithmetic/count checks, "
              "including the root report and supplied final PDF. Not campaign rerun, "
              "physical qualification or experimental validation. Packaging metadata "
              "generated after this review is outside these recorded hashes.",
        baseline_preservation=preserved, source_hash_checks=source_hash_checks,
        bore_and_qualification=bores, holdout_errors=holdout,
        tank_case_counts=source_counts, operating_status_counts=status_counts,
        raw_phase_files=len(trace_counts), raw_phase_states=sum(r["states"] for r in trace_counts),
        qualified_sampled_intervals_g_s=intervals, qualified_sampled_union_g_s=union,
        unique_minimum_subset_for_same_union=winners,
        original_diagnostic_envelope_g_s=[.15, 1.5],
        original_envelope_covered=(len(union) == 1 and union[0][0] <= .15 and union[0][1] >= 1.5),
        named_hose_rows=len(hose), named_hose_interior_roots=sum(r["classification"] == "INTERIOR_ROOT" for r in hose),
        targeted_named_hose_arithmetic=target_checks,
        droop_matching_flow_interpretation=droop_check,
        full_costs_and_budget=dict(decision_total=decision["cost"]["full_system_total_KRW"],
            quote_total=quote["full_system_total_KRW"], requirements_total=requirements["full_system_cost_KRW"],
            bom_total=bom["full_system_total_KRW"], decision_budget_met=decision["cost"]["budget_500000_met"]),
        independent_audit_scalar_summaries=audits,
        campaign_primary_all_required_pass=read_json("04_system_simulation/results_r0/verification.json")["all_required_pass"],
        reviewed_files=reviewed)
    (HERE / "existing_evidence_check.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(dict(tank_counts=source_counts, operating=status_counts,
        raw_phase_files=len(trace_counts), raw_phase_states=result["raw_phase_states"],
        minimum_subset=winners, original_envelope_covered=result["original_envelope_covered"],
        source_hash_failures=sum(not r["pass_"] for r in source_hash_checks),
        baseline_hash_failures=sum(not r["pass"] for r in preserved)), ensure_ascii=False))


if __name__ == "__main__":
    main()
