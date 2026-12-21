#!/usr/bin/env python3
"""Summarize existing archived solver results; never launches a solver."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def csv_out(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True)
    parser.add_argument("--independent-audit", type=Path,
                        help="Read an existing module06 audit; never runs or issues an independent audit")
    args = parser.parse_args()
    stage = HERE / "raw" / args.stage
    assert stage.parent == HERE / "raw", "Select a stage inside this module"
    receipt = load(stage / "run_receipt.json")
    verification = load(stage / "verification.json")
    assert receipt["state"] == "COMPLETE"
    assert verification["HP_base_count"] == verification["expected_HP_base_count"], "Incomplete campaigns remain diagnostic only"
    for name, digest in load(stage / "artifact_manifest.json").items():
        assert sha(stage / name) == digest, (stage, name)
    inputs = load(stage / "inputs_frozen_copy.json")
    thermo = table(stage / "thermo_summary.csv")
    sonic = table(stage / "meter_temperature_sensitivity.csv")
    sensitivity = table(stage / "sensitivity.csv")
    author = table(stage / "author_checks.csv")
    assert len(thermo) == len({row["case_id"] for row in thermo}) == verification["expected_HP_base_count"]
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    rows = []
    power = []
    common = load(HERE.parent / "00_basis/common_parameters.json")
    for item in sonic:
        fuel = item["fuel_id"]
        temperature = float(item["fuel_T_K"])
        th = [r for r in thermo if r["fuel_id"] == fuel and float(r["fuel_T_K"]) == temperature]
        assert len(th) == len(inputs["phi"])
        cold = {float(r["phi"]): r for r in thermo if r["fuel_id"] == fuel and float(r["fuel_T_K"]) == inputs["reference_T_K"]}
        gain = float(th[0]["sensible_gain_kJ_kg_fuel"])
        fraction = float(th[0]["sensible_gain_fraction_LHV"])
        gratio = float(item["G_ratio_to_cold_same_fuel"])
        rows.append({"fuel_id": fuel, "fuel_T_K": temperature,
                     "sensible_gain_kJ_kg_fuel": gain, "sensible_gain_percent_LHV": 100 * fraction,
                     "G_ideal_kg_m2_s_at_300kPa_abs": float(item["G_kg_m2_s"]),
                     "G_ratio_same_p0_area": gratio,
                     "LHV_plus_sensible_power_ratio_same_p0_area": gratio * (1 + fraction),
                     "LHV_plus_sensible_power_ratio_same_mass_flow": 1 + fraction,
                     "ideal_area_or_p0_ratio_to_restore_cold_mass_flow": 1 / gratio,
                     "HP_T_gain_min_K_across_phi": min(float(r["HP_T_K"]) - float(cold[float(r["phi"])]["HP_T_K"]) for r in th),
                     "HP_T_gain_max_K_across_phi": max(float(r["HP_T_K"]) - float(cold[float(r["phi"])]["HP_T_K"]) for r in th),
                     "pstar_over_p0": float(item["pstar_over_p0"]),
                     "comparison_is_not_actual_meter_calibration": True})
        for mdot in common["shared_lance_sensitivity"]["mean_flow_comparison_kg_s"]:
            power.append({"fuel_id": fuel, "fuel_T_K": temperature, "mass_flow_design_sensitivity_kg_s": mdot,
                          "fuel_preheat_power_W": mdot * gain * 1000,
                          "chemical_LHV_power_W": mdot * float(th[0]["LHV_MJ_kg_gas_293_15K"]) * 1e6,
                          "actual_demand": "MISSING_INPUT", "B_C_E_coupling": "NOT_CLOSED"})
    history = []
    for path in sorted((HERE / "raw").glob("*/verification.json")):
        run = path.parent
        rv = load(path)
        rc = load(run / "run_receipt.json")
        max_element = max(float(r["element_mass_fraction_abs"]) for r in table(run / "author_checks.csv"))
        history.append({"stage": run.name, "author_numerical_verdict": rv["author_numerical_verdict"],
                        "completed_HP_records": rv["HP_base_count"], "expected_HP_records": rv["expected_HP_base_count"],
                        "failure_count": rv["failure_count"], "elapsed_solver_wall_s": rc["elapsed_wall_s"],
                        "max_element_conservation_in_all_emitted_author_rows": max_element,
                        "receipt_sha256": sha(run / "run_receipt.json"),
                        "note": "Author gate only. Independent F verdict is a separate artifact; incomplete case CSV rows are not complete HP records."})
    independent = {"status": "PENDING_MODULE06", "authority": "06_independent/F"}
    if args.independent_audit:
        audit_path = args.independent_audit.resolve()
        assert audit_path.is_relative_to(HERE.parent / "06_independent"), audit_path
        audit = load(audit_path)
        assert audit["stage"] == args.stage
        for name, digest in audit["input_hashes"].items():
            assert sha(HERE.parent / name) == digest, ("Independent audit input changed", name)
        independent = {"authority": "06_independent/F", "path": str(audit_path.relative_to(HERE.parent)),
                       "sha256": sha(audit_path), "status": audit["numerical_status"],
                       "execution_status": audit["execution_status"], "subverdicts": audit["subverdicts"],
                       "checks": len(audit["checks"]), "failed_checks": len(audit["failed_checks"]),
                       "state_reconstructions": len(audit["state_reconstruction"]),
                       "conservation_rows": len(audit["conservation"]), "sonic_comparisons": len(audit["sonic"]),
                       "NASA_h_absolute_max_J_kg": max(r["h_abs_J_kg"] for r in audit["state_reconstruction"]),
                       "NASA_s_absolute_max_J_kg_K": max(r["s_abs_J_kg_K"] for r in audit["state_reconstruction"]),
                       "element_conservation_max": max(r["element_mass_fraction_abs"] for r in audit["conservation"]),
                       "sonic_G_relative_max": max(r["relative_G_difference"] for r in audit["sonic"]),
                       "limit": audit["model_status"]}
    summary = {"schema": "C10-E-thermodynamic-screen-summary-v2", "selected_stage": args.stage,
               "raw_receipt_sha256": sha(stage / "run_receipt.json"), "raw_manifest_sha256": sha(stage / "artifact_manifest.json"),
               "source_ledger_sha256": sha(HERE / "sources/SOURCE_LEDGER.json"),
               "equilibrium_solver": inputs["equilibrium_solver"],
               "author_numerical_verdict": verification["author_numerical_verdict"],
               "independent_audit": independent,
               "independent_verdict_authority": "../06_independent; this script does not issue independent PASS",
               "HP_states": len(thermo), "variant_states": len(sensitivity), "fixed_product_states": verification["fixed_product_count"],
               "sonic_states": len(sonic), "sonic_refinement_states": len(sonic),
               "HP_T_range_K": [min(float(r["HP_T_K"]) for r in thermo), max(float(r["HP_T_K"]) for r in thermo)],
               "fixed_minus_HP_range_K": [min(float(r["fixed_minus_equilibrium_K"]) for r in thermo if r["fixed_minus_equilibrium_K"]), max(float(r["fixed_minus_equilibrium_K"]) for r in thermo if r["fixed_minus_equilibrium_K"])],
               "author_check_maxima": verification["author_check_maxima"],
               "sensitivity_maxima_by_variant": {v: {k: max(float(r[k]) for r in sensitivity if r["variant"] == v) for k in ["delta_T_K", "major_X_abs_difference"]} for v in sorted({r["variant"] for r in sensitivity})},
               "sonic_maxima": {k: max(float(r[k]) for r in sonic) for k in ["energy_relative_residual", "entropy_abs_residual_J_kg_K", "refined_T_difference_K", "refined_G_relative_difference"]},
               "historical_runs": history, "temperature_energy_tradeoff": rows,
               "actual_flow_backpressure_temperature": "MISSING_INPUT", "B_C_E_same_face_coupling": "NOT_CLOSED",
               "hot_assembly": "UNQUALIFIED", "engine_experimental_validation": "NOT_RUN"}
    save(out / "summary.json", summary)
    csv_out(out / "fuel_preheat_tradeoff.csv", rows)
    csv_out(out / "energy_scale_at_shared_flows.csv", power)
    save(out / "solver_history.json", history)
    print(json.dumps({"selected_stage": args.stage, "author": verification["author_numerical_verdict"], "HP_states": len(thermo), "tradeoff_rows": len(rows), "energy_scale_rows": len(power)}))


if __name__ == "__main__":
    main()
