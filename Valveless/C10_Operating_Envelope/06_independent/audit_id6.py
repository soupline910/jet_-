#!/usr/bin/env python3
"""Independent bounded ID6 raw differences; imports F quadrature only.

No primary B functions are imported. Full-run extrema are metadata, while raw
window metrics, signed port/work integrals and refinement differences are rebuilt.
"""
import argparse
import csv
import hashlib
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from audit_feed import boole, json_scalar

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
B = ROOT / "02_feed_transient"


def load(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out).resolve()
    if out.exists() or HERE not in out.parents:
        raise ValueError("Output must be new and inside 06_independent")
    started = time.monotonic()
    stage, base = B / "results_id6_r0", B / "results_campaign_r2"
    manifest = load(stage / "manifest.json")
    inp = load(base / "frozen_inputs.json")
    plan = load(stage / "frozen_inputs.json")
    gate = load(stage / "frozen_gates.json")
    fgate = load(HERE / "gates.json")["gates"]
    gas = load(stage / "properties.json")
    checks, paths = [], [Path(__file__), HERE / "audit_feed.py", HERE / "gates.json"]
    paths += [stage / n for n in ["manifest.json", "frozen_inputs.json", "frozen_gates.json", "properties.json", "source_hashes.json", "checks.json", "ID4_ID6_comparison.csv"]]
    paths += [base / "frozen_inputs.json"]
    for p, expected in load(stage / "source_hashes.json").items():
        checks.append({"id": "source_hash:" + p, "pass": sha(p) == expected})
    checks.append({"id": "bounded_two_main_six_refinement", "pass": manifest["phase"] == "bounded_ID6_extension" and manifest["case_count"] == 2 and manifest["refinement_count"] == 6})
    checks.append({"id": "gates_not_relaxed", "pass": (stage / "frozen_gates.json").read_bytes() == (base / "frozen_gates.json").read_bytes()})
    raw_files = sorted(stage.rglob("raw_scalars.npz"))
    checks.append({"id": "all_eight_raw_cases", "pass": len(raw_files) == 8})
    rows, harmonic, summaries = [], {}, {}
    h0 = gas["gamma"] * gas["R"] * gas["T"] / (gas["gamma"] - 1)
    for path in raw_files:
        cid = str(path.parent.relative_to(stage))
        meta = load(path.parent / "metadata.json")
        summary = load(path.parent / "summary.json")
        summaries[cid] = summary
        paths += [path, path.parent / "metadata.json", path.parent / "summary.json"]
        with np.load(path, allow_pickle=False) as a:
            col = dict(zip(a["fields"].tolist(), a["data"].T))
        t, q = col["t_s"], col["qtip_kg_s"]
        n = inp["analysis_cycles"] * meta["steps_per_cycle"]
        tail_t, tail_q = t[-n-1:], q[-n-1:]
        duration = tail_t[-1] - tail_t[0]
        mean = float(boole(tail_t, tail_q) / duration)
        rms = math.sqrt(max(0., float(boole(tail_t, (tail_q-mean)**2) / duration)))
        phasor = 2 * boole(tail_t, (tail_q-mean) * np.exp(-2j*math.pi*meta["case"]["f_Hz"]*tail_t)) / duration
        H = phasor / (-1j*inp["ambient_p_Pa_abs"]*meta["case"]["amplitude_a"])
        harmonic[cid] = H
        primary_H = complex(summary["H_tip_kg_s_Pa_real"], summary["H_tip_kg_s_Pa_imag"])
        q0 = summary["q0_kg_s"]
        mass_scale = q0*(t[-1]-t[0])
        mass_integral = float(boole(t, col["qsource_kg_s"]-q))
        dm = float(col["delta_m_kg"][-1]-col["delta_m_kg"][0])
        mass_error = abs(dm-mass_integral)/mass_scale
        enthalpy_error = abs(float(col["delta_U_linear_J"][-1]-col["delta_U_linear_J"][0])-h0*mass_integral)/(h0*mass_scale)
        eq = meta["equilibrium"]
        rho_up = eq["source_Pa_abs"]/(gas["R"]*gas["T"])
        rho_down = eq["chamber_mean_Pa_abs"]/(gas["R"]*gas["T"])
        chamber_work = -(col["pb_Pa_abs"]-inp["ambient_p_Pa_abs"])*(q-q0)/rho_down
        meter_work = (col["qmeter_kg_s"]-q0)*((col["meter_p_up_Pa_abs"]-eq["meter_up_Pa_abs"])/rho_up-(col["meter_p_down_Pa_abs"]-eq["meter_down_Pa_abs"])/rho_down)
        friction = col["friction_acoustic_dissipation_W"]
        work_scale = max(float(boole(t, abs(chamber_work)+abs(meter_work)+abs(friction))), float(np.max(col["E_acoustic_J"])), 1e-24)
        dE = float(col["E_acoustic_J"][-1]-col["E_acoustic_J"][0])
        work_integral = float(boole(t, chamber_work-meter_work-friction))
        work_error = abs(dE-work_integral)/work_scale
        mean_error = abs(mean-summary["q_tip_mean_kg_s"])/q0
        rms_error = abs(rms-summary["q_tip_AC_RMS_kg_s"])/max(rms, summary["q_tip_AC_RMS_kg_s"], 1e-30)
        H_error = float(abs(H-primary_H)/max(abs(H), abs(primary_H), 1e-30))
        domain = (summary["max_pressure_perturbation_fraction"] <= gate["model_pressure_perturbation_fraction_max"]
            and summary["max_total_Mach"] <= gate["model_total_Mach_max"]
            and summary["mean_line_pressure_spread_fraction"] <= gate["model_mean_line_pressure_spread_fraction_max"])
        local = {
            "mass_raw_integral": mass_error <= min(fgate["independent_inventory_dynamic_residual_relative"], gate["mass_balance_raw_simpson_normalized_residual_max"]),
            "linear_enthalpy_raw_integral": enthalpy_error <= gate["linear_enthalpy_balance_raw_simpson_normalized_residual_max"],
            "acoustic_raw_work": work_error <= min(fgate["independent_energy_dynamic_residual_relative"], gate["acoustic_work_balance_raw_simpson_normalized_residual_max"]),
            "raw_final_window_mean": mean_error <= gate["periodic_mean_q_drift_normalized_max"],
            "raw_final_window_RMS": rms_error <= gate["periodic_AC_RMS_q_drift_normalized_max"],
            "raw_complex_harmonic": H_error <= fgate["independent_harmonic_amplitude_relative_difference"],
            "raw_window_extrema": float(np.min(tail_q)) == summary["q_tip_min_kg_s"] and float(np.max(tail_q)) == summary["q_tip_max_kg_s"],
            "no_saved_window_reversal": bool(np.all(q > 0)) and summary["tip_reverse_time_fraction"] == 0,
            "metadata_domain_classification": domain and summary["linear_domain_status"] == "WITHIN_STATED_LINEAR_DOMAIN",
            "saved_extrema_bounded_by_run_metadata": float(np.max(col["max_total_Mach"])) <= summary["max_total_Mach"] and float(np.max(col["max_pressure_perturbation_fraction"])) <= summary["max_pressure_perturbation_fraction"],
            "actual_engine_missing": summary["actual_engine_status"] == "MISSING_INPUT",
        }
        rows.append({"case": cid, "raw_rows": len(t), "mean_kg_s": mean, "AC_RMS_kg_s": rms,
            "H_real": float(H.real), "H_imag": float(H.imag), "mass_relative": mass_error,
            "linear_enthalpy_relative": enthalpy_error, "acoustic_work_relative": work_error,
            "mean_difference_relative": mean_error, "RMS_difference_relative": rms_error, "harmonic_difference_relative": H_error,
            "mass_storage_change_kg": dm, "mass_port_integral_kg": mass_integral, "mass_dynamic_scale_kg": mass_scale,
            "acoustic_storage_change_J": dE, "acoustic_work_integral_J": work_integral, "acoustic_dynamic_scale_J": work_scale,
            "metadata_Mach": summary["max_total_Mach"], "metadata_domain": summary["linear_domain_status"], "checks": local})
        checks += [{"id": cid+":"+k, "pass": bool(v)} for k, v in local.items()]
    refinement = {}
    for label, coarse, fine, limit in [
        ("space", "refinement/B55_space_60", "refinement/B55_space_120", "grid_finest_pair_tip_harmonic_relative_difference_max"),
        ("time", "refinement/B55_time_0.2", "refinement/B55_time_0.1", "time_finest_pair_tip_harmonic_relative_difference_max")]:
        difference = float(abs(harmonic[coarse]-harmonic[fine])/abs(harmonic[fine]))
        refinement[label] = {"relative_difference": difference, "gate": gate[limit], "pass": difference <= gate[limit]}
        checks.append({"id": "B55_own_raw_"+label+"_finest_pair", "pass": difference <= gate[limit]})
    comparison = []
    for cid in ["case_001", "case_002"]:
        s6 = summaries[cid]
        candidates = []
        for sp in sorted(base.glob("case_*/summary.json")):
            s4 = load(sp)
            keys = ["sku", "layout", "source_gauge_Pa", "lance_L_m", "f_Hz", "amplitude_a"]
            if s4["lance_ID_m"] == .004 and all(s4[k] == s6[k] for k in keys):
                candidates.append((sp, s4))
        if len(candidates) != 1:
            raise ValueError("ID4 comparison requires one exact matched case")
        sp, s4 = candidates[0]
        paths += [sp]
        comparison.append({"sku": s6["sku"], "ID4_case": sp.parent.name, "ID6_case": cid,
            "same_equilibrium_q0": s4["q0_kg_s"] == s6["q0_kg_s"],
            "metadata_ID4_Mach": s4["max_total_Mach"], "metadata_ID6_Mach": s6["max_total_Mach"],
            "metadata_ID4_domain": s4["linear_domain_status"], "metadata_ID6_domain": s6["linear_domain_status"],
            "raw_ID6_AC_RMS_kg_s": next(r["AC_RMS_kg_s"] for r in rows if r["case"] == cid),
            "note": "ID4 matched author summary retained; ID6 saved raw window independently integrated; full-run maxima are metadata"})
        checks.append({"id": s6["sku"]+":same_q0_with_ID4", "pass": s4["q0_kg_s"] == s6["q0_kg_s"]})
    with (stage / "ID4_ID6_comparison.csv").open(newline="") as stream:
        csv_rows = list(csv.DictReader(stream))
    checks.append({"id": "comparison_CSV_four_rows", "pass": len(csv_rows) == 4})
    for row in csv_rows:
        s = summaries[row["source_case"]] if row["branch"] == "ID6_extension" else load(base / row["source_case"] / "summary.json")
        keys = ["q0_kg_s", "q_tip_mean_kg_s", "q_tip_AC_RMS_kg_s", "max_total_Mach", "mean_line_pressure_spread_fraction"]
        checks.append({"id": "comparison_CSV:"+row["branch"]+":"+row["sku"], "pass": all(float(row[k]) == s[k] for k in keys) and row["linear_domain_status"] == s["linear_domain_status"]})
    input_hashes = {str(p.relative_to(ROOT)): sha(p) for p in paths}
    failed = [c["id"] for c in checks if not c["pass"]]
    result = {"schema": "C10-independent-ID6-raw-difference-v1", "utc": datetime.now(timezone.utc).isoformat(),
        "implementation_sha256": sha(__file__), "input_hashes": input_hashes,
        "primary_functions_imported": False, "F_helper_imported": "audit_feed.boole and strict json_scalar serializer only",
        "method": "Boole signed port and work integrals; final-window mean/RMS/complex Fourier; independently paired finest raw harmonics; exact ID4/ID6 parameter match",
        "cases": rows, "refinement": refinement, "ID4_ID6_comparison": comparison, "checks": checks, "failed_checks": failed,
        "execution_status": "RUN_COMPLETED", "numerical_status": "PASS" if not failed else "FAIL",
        "model_status": "SHARED_CONSTANT_PROPANE_FORCED_LINEAR_MODEL; B55 refinement only; B39 has no own refinement triple",
        "domain_scope": "Full-run maxima and unsaved early states cannot be independently reconstructed; their metadata classification is checked against unchanged gates",
        "actual_engine_status": "MISSING_INPUT", "actual_engine_validated": False, "experimental_status": "NOT_RUN",
        "elapsed_wall_s": time.monotonic()-started}
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False, default=json_scalar)+"\n")
    print(json.dumps({"out": str(out), "cases": len(rows), "checks": len(checks), "failed_checks": failed,
        "refinement": refinement, "numerical_status": result["numerical_status"], "wall_s": result["elapsed_wall_s"]}, allow_nan=False, default=json_scalar))
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
