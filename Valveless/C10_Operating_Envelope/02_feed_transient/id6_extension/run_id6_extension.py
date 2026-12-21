#!/usr/bin/env python3
"""Bounded ID6 follow-up; imports unchanged R2 physics; root serial runs only."""
from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import shutil
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
_spec = importlib.util.spec_from_file_location("feed_r2_frozen", BASE / "run_feed_transient.py")
feed = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(feed)


def read_gates():
    return json.loads((HERE / "gates.json").read_text())


def evaluate(main_rows, ref_rows, gates):
    """Evaluate all runs; model applicability stays in the preserved summaries."""
    required = {("space", x) for x in [30, 60, 120]} | {
        ("time", x) for x in [.4, .2, .1]}
    if len(main_rows) != 2 or len(ref_rows) != 6 or {
            (r["axis"], float(r["level"])) for r in ref_rows} != required:
        raise ValueError("Incomplete bounded matrix: require 2 main and 3+3 refinements")
    rows = main_rows + ref_rows
    checks = {}
    for key in ["positive_pressure_density_pass", "stationary_nozzle_pass",
                "stationary_line_p2_pass", "period_window_pass"]:
        checks[key] = all(bool(r[key]) for r in rows)
    for metric, gate in [
        ("mass_raw_simpson_residual", "mass_balance_raw_simpson_normalized_residual_max"),
        ("linear_enthalpy_raw_simpson_residual", "linear_enthalpy_balance_raw_simpson_normalized_residual_max"),
        ("acoustic_work_raw_simpson_residual", "acoustic_work_balance_raw_simpson_normalized_residual_max")]:
        checks[metric + "_max"] = max(float(r[metric]) for r in rows)
        checks[metric + "_pass"] = checks[metric + "_max"] <= gates[gate]
    for axis, levels, gate in [
        ("space", [30, 60, 120], "grid_finest_pair_tip_harmonic_relative_difference_max"),
        ("time", [.4, .2, .1], "time_finest_pair_tip_harmonic_relative_difference_max")]:
        records = {(r["axis"], float(r["level"])): r for r in ref_rows}
        a, b = [records[axis, x] for x in levels[-2:]]
        h1, h2 = complex(a["H_real"], a["H_imag"]), complex(b["H_real"], b["H_imag"])
        difference = abs(h2 - h1) / max(abs(h2), 1e-20)
        checks[axis + "_relative_difference"] = difference
        checks[axis + "_pass"] = difference <= gates[gate]
    return checks


def load_frozen():
    cfg = json.loads((HERE / "inputs.json").read_text())
    inp, _, gas, models, _, base_sources = feed.load()
    if base_sources != cfg["base_sources_sha256"]:
        raise ValueError("Base R2 source set/hash differs from frozen extension input")
    for name, expected in base_sources.items():
        if feed.sha(name) != expected:
            raise ValueError("Base R2 frozen source changed: " + name)
    if (HERE / "gates.json").read_bytes() != (BASE / "gates.json").read_bytes():
        raise ValueError("ID6 gates must be a byte-identical copy of R2 gates")
    sources = dict(base_sources)
    for path in [HERE / "inputs.json", HERE / "gates.json", HERE / "ID6_PLAN_KO.md",
                 HERE / "test_extension_contract.py", Path(__file__)]:
        sources[str(path)] = feed.sha(path)
    return cfg, inp, read_gates(), gas, models, sources


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preflight", action="store_true", help="No time integration")
    parser.add_argument("--out")
    args = parser.parse_args()
    cfg, inp, gates, gas, models, sources = load_frozen()
    main_cases = cfg["main_cases"]
    if len(main_cases) != 2 or [c["sku"] for c in main_cases] != ["B-39-SS", "B-55-SS"]:
        raise ValueError("Unexpected bounded main matrix")
    for case in main_cases:
        if {k: v for k, v in case.items() if k != "sku"} != cfg["fixed_case"]:
            raise ValueError("Decision cases differ from the single frozen condition")
    if args.preflight:
        equilibria = [{"case": case, "equilibrium": feed.equilibrium(case, inp, gas, models[case["sku"]])}
                      for case in main_cases]
        checks = {
            "stationary_nozzle_pass": all(r["equilibrium"]["stationary_nozzle_relative_residual"] <=
                gates["stationary_nozzle_relative_residual_max"] for r in equilibria),
            "stationary_line_p2_pass": all(r["equilibrium"]["line_p2_relative_residual"] <=
                gates["stationary_line_p2_relative_residual_max"] for r in equilibria),
            "positive_temperature_pass": gas["T"] > 0,
            "positive_stationary_flow_pass": all(r["equilibrium"]["q0_kg_s"] > 0 for r in equilibria),
            "gates_byte_identical_to_R2_pass": True,
            "source_code_input_unchanged_pass": all(feed.sha(p) == s for p, s in sources.items()),
        }
        print(feed.json_text({"status": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
              "scope": "author preflight; no time integration",
              "main_case_count": 2, "refinement_count": 6, "gas_T_K": gas["T"],
              "equilibria": equilibria, "source_hashes": sources}, indent=2))
        if not all(checks.values()):
            raise SystemExit(1)
        return
    if not args.out:
        parser.error("--out is required for root-serialized time integration")
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    for name in ["inputs.json", "gates.json", "ID6_PLAN_KO.md"]:
        shutil.copy2(HERE / name, out / ("frozen_" + name))
    feed.js(out / "source_hashes.json", sources)
    feed.js(out / "properties.json", gas)
    main_rows, ref_rows = [], []
    for i, case in enumerate(main_cases, 1):
        cid = f"case_{i:03d}"
        print(feed.json_text({"start": cid, "case": case}), flush=True)
        summary, _, _, _ = feed.run_case(case, inp, gates, gas, models[case["sku"]],
            out / cid, hose_edges=cfg["main_hose_edges"], CFL=cfg["main_CFL"], full=True)
        summary["case_id"] = cid
        main_rows.append(summary)
    refroot = out / "refinement"
    refroot.mkdir()
    sentinel = main_cases[1]
    for axis, levels in [("space", cfg["spatial_hose_edges"]), ("time", cfg["time_CFL_refinement"])]:
        for level in levels:
            edges = int(level) if axis == "space" else cfg["main_hose_edges"]
            cfl = cfg["main_CFL"] if axis == "space" else level
            cid = f"B55_{axis}_{level}"
            print(feed.json_text({"start": cid, "case": sentinel, "edges": edges, "CFL": cfl}), flush=True)
            summary, _, _, _ = feed.run_case(sentinel, inp, gates, gas, models[sentinel["sku"]],
                refroot / cid, hose_edges=edges, CFL=cfl, full=True)
            ref_rows.append({**summary, "axis": axis, "level": level,
                "H_real": summary["H_tip_kg_s_Pa_real"], "H_imag": summary["H_tip_kg_s_Pa_imag"]})
    feed.csvout(out / "case_summary.csv", main_rows)
    feed.csvout(out / "refinement.csv", ref_rows)
    checks = evaluate(main_rows, ref_rows, gates)
    checks["positive_temperature_pass"] = gas["T"] > 0
    checks["source_code_input_unchanged_pass"] = all(feed.sha(p) == s for p, s in sources.items())
    feed.js(out / "checks.json", checks)
    baseline = BASE / "results_campaign_r2"
    comparison = []
    for row, baseid in zip(main_rows, ["case_032", "case_038"]):
        before = json.loads((baseline / baseid / "summary.json").read_text())
        for label, data in [("ID4_R2", before), ("ID6_extension", row)]:
            comparison.append({"sku": row["sku"], "branch": label,
                "source_case": baseid if label == "ID4_R2" else row["case_id"],
                **{k: data[k] for k in ["lance_ID_m", "lance_L_m", "source_gauge_Pa", "f_Hz",
                    "amplitude_a", "q0_kg_s", "q_tip_mean_kg_s", "q_tip_AC_RMS_kg_s",
                    "q_tip_min_kg_s", "q_tip_max_kg_s", "q_tip_reverse_mean_magnitude_kg_s",
                    "tip_reverse_time_fraction", "max_pressure_perturbation_fraction",
                    "max_total_Mach", "mean_line_pressure_spread_fraction",
                    "linear_domain_status", "domain_flags"]}})
    feed.csvout(out / "ID4_ID6_comparison.csv", comparison)
    manifest = {"revision": cfg["revision"], "phase": "bounded_ID6_extension",
        "numerical_status": "PASS" if all(v for k, v in checks.items() if k.endswith("_pass")) else "FAIL",
        "actual_engine_status": "MISSING_INPUT", "case_count": len(main_rows), "refinement_count": len(ref_rows),
        "within_linear_domain_count": sum(r["linear_domain_status"] == "WITHIN_STATED_LINEAR_DOMAIN" for r in main_rows),
        "outside_linear_domain_count": sum(r["linear_domain_status"] != "WITHIN_STATED_LINEAR_DOMAIN" for r in main_rows),
        "refinement_within_linear_domain_count": sum(r["linear_domain_status"] == "WITHIN_STATED_LINEAR_DOMAIN" for r in ref_rows),
        "refinement_amplitude_a": sentinel["amplitude_a"], "refinement_sentinel_sku": sentinel["sku"],
        "convergence_scope": "B55 only at decision amplitude .01; B39 has no own refinement triple",
        "inherited_analytic_verification": "R2 campaign; no new exact-transfer gate at a=.01",
        "solver_and_postprocess_wall_s": time.monotonic() - started,
        "source_code_input_unchanged": checks["source_code_input_unchanged_pass"], "sources": sources,
        "Python": platform.python_version(), "NumPy": feed.np.__version__, "SciPy": feed.scipy.__version__}
    feed.js(out / "manifest.json", manifest)
    print(feed.json_text(manifest), flush=True)


if __name__ == "__main__":
    main()
