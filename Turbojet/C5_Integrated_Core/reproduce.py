#!/usr/bin/env python3
"""Fresh numerical replay into a separate output directory; never refreeze inputs."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, help="Empty/new output directory; default is a new /tmp directory")
    args = ap.parse_args()
    out = args.out.resolve() if args.out else Path(tempfile.mkdtemp(prefix="c5-numerical-replay-"))
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise SystemExit(f"Use an empty output directory: {out}")
    cfg = ROOT / "shared/parameters.json"
    digest = sha(cfg)
    expected = (ROOT / "shared/parameters.sha256").read_text().split()[0]
    if digest != expected:
        raise SystemExit("Frozen input hash mismatch")
    parameters = read(cfg)
    baseline = ROOT.parents[1] / parameters["baseline"]["blend_path"]
    # ROOT=repo/Turbojet/C5, therefore repo is ROOT.parents[1].
    if sha(baseline) != parameters["baseline"]["blend_sha256"]:
        raise SystemExit("Source BLEND hash mismatch")
    commands = []
    checks = {}
    observed_verification_gates = {}

    def run(label, argv):
        start = time.perf_counter()
        done = subprocess.run([str(v) for v in argv], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        log = out / (label + ".log")
        log.write_text(done.stdout)
        commands.append({"label": label, "argv": [str(v) for v in argv], "cwd": str(ROOT), "returncode": done.returncode, "wall_seconds": time.perf_counter() - start, "log": log.name, "log_sha256": sha(log)})
        print(f"{label}: exit={done.returncode}", flush=True)
        if done.returncode:
            raise RuntimeError(f"{label} failed; see {log}")

    py = sys.executable
    try:
        run("B_compressor", [py, ROOT / "03_compressor/compressor_model.py", "--config", cfg, "--out", out / "B"])
        new_b = read(out / "B/results.json")
        old_b = read(ROOT / "03_compressor/results/results.json")
        checks["B_references_exact"] = new_b["references"] == old_b["references"]
        for f in ("variant_reference_points.csv", "reduced_order_speed_flow_sweep.csv", "eta_slip_sensitivity.csv"):
            checks["B_bytes_" + f] = (out / "B" / f).read_bytes() == (ROOT / "03_compressor/results" / f).read_bytes()
        run("C_loss_ledger", [py, ROOT / "04_diffuser/compare_losses.py", "--shared", cfg, "--out", out / "C"])
        new_c, old_c = read(out / "C/loss_comparison.json"), read(ROOT / "04_diffuser/results/loss_comparison.json")
        for key in ("nominal_reference_points", "scenario_envelope_summary"):
            checks["C_exact_" + key] = new_c[key] == old_c[key]
        run("A_coupled_network", [py, ROOT / "02_system/integrated_solver.py", "--parameters", cfg, "--out", out / "A"])
        new_a, old_a = read(out / "A/results.json"), read(ROOT / "02_system/results/results.json")
        for key in ("cases", "attempts", "sensitivities", "sensitivity_cases", "geometry_only_equal_coefficients"):
            checks["A_exact_" + key] = new_a[key] == old_a[key]
        # Common D comparison state is derived from the new coupled root, not copied numerics.
        common = next(c for c in new_a["cases"] if c["summary"]["variant"] == "minimal_change" and c["summary"]["mode"] == "hot_conditional" and c["summary"]["N_rpm"] == 52000 and c["summary"]["TIT_K"] == 1100)
        s = common["summary"]
        s4 = next(v for v in common["stations"] if v["station_id"] == "S4")
        state = {"case_id": s["case_id"], "variant": s["variant"], "mode": s["mode"], "N_rpm": s["N_rpm"], "mdot_air_kg_s": s["mdot_air_kg_s"], "Pt4_Pa": s4["Pt_Pa"], "Tt4_K": s4["Tt_K"], "Tt5_K": s["TIT_K"], "shared_input_sha256": digest, "status": "derived from fresh conditional A root; common component boundary only"}
        state_path = out / "fresh_common_state_for_D.json"
        state_path.write_text(json.dumps(state, indent=2) + "\n")
        run("D_air_fuel_heat", [py, ROOT / "05_combustor/combustor_model.py", "--parameters", cfg, "--state", state_path, "--out", out / "D"])
        new_d, old_d = read(out / "D/results.json"), read(ROOT / "05_combustor/results/results.json")
        for key in ("reference_state", "variants", "thermal_scenarios", "pattern_factor", "spray_and_flame"):
            checks["D_exact_" + key] = new_d[key] == old_d[key]
        run("F_independent_components", [py, ROOT / "07_verification/independent_components.py", "--root", ROOT, "--out", out / "independent_components.json"])
        component = read(out / "independent_components.json")
        checks["F_component_version"] = component["version_match"]
        checks["F_component_references"] = all(v["comparison"]["status"] == "PASS" for v in component["compressor_reference"].values())
        checks["F_component_sweep"] = component["sweep"]["status"] == "PASS"
        run("F_independent_system", [py, ROOT / "07_verification/independent_system.py", "--root", ROOT, "--results", out / "A/results.json", "--out", out / "independent_system.json"])
        fresh_f = read(out / "independent_system.json")
        saved_f = read(ROOT / "07_verification/system_replay.json")
        checks["F_saved_input_arithmetic"] = all(c["comparison"]["status"] == "PASS" for c in fresh_f["cases"])
        checks["F_model_version_checks"] = all(fresh_f["version_checks"].values())
        checks["F_sensitivity_arithmetic"] = fresh_f["sensitivity_replay"]["status"] == "PASS"
        # Reproduce the declared acceptance decision, including an existing FAIL.
        # Do not turn numerical reproduction into a claim that every gate passes.
        def strict_coordinate_gate(f):
            failures = []
            for c in f["cases"]:
                own, saved = c["local_independent_root"], c["independent"]
                for key, primary, delta in (("mdot", saved["mdot_air_kg_s"], own["mdot_kg_s"] - saved["mdot_air_kg_s"]), ("Pt6", saved["Pt6_core_Pa"], own["Pt6_core_Pa"] - saved["Pt6_core_Pa"])):
                    if abs(delta) > max(1e-9, 1e-8*abs(primary)):
                        failures.append(c["case_id"])
                        break
            return sorted(failures)
        fresh_failed, saved_failed = strict_coordinate_gate(fresh_f), strict_coordinate_gate(saved_f)
        checks["F_strict_coordinate_classification_reproduced"] = fresh_failed == saved_failed
        observed_verification_gates["independent_local_root_coordinates"] = {"status": "FAIL" if fresh_failed else "PASS", "rtol": 1e-8, "atol": 1e-9, "failed_case_ids": fresh_failed, "failed_count": len(fresh_failed), "total": len(fresh_f["cases"]), "scope": "Predeclared coordinate comparison; kept separate from saved-input arithmetic and equation residuals"}
        checks["shared_input_unchanged"] = sha(cfg) == digest
        checks["baseline_blend_unchanged"] = sha(baseline) == parameters["baseline"]["blend_sha256"]
    except Exception as exc:
        checks["execution_exception"] = str(exc)
        report = {"status": "FAIL", "checks": checks, "commands": commands, "shared_sha256": digest}
        (out / "reproduction_summary.json").write_text(json.dumps(report, indent=2) + "\n")
        raise
    status = "PASS" if all(v is True for v in checks.values()) else "FAIL"
    report = {"status": status, "scope": "Reproducing calculations AND their observed gate decisions, including FAIL; not blanket verification or physical validation", "shared_revision": parameters["revision"], "shared_sha256": digest, "checks": checks, "observed_verification_gates": observed_verification_gates, "commands": commands, "output_directory": str(out)}
    (out / "reproduction_summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"status": status, "checks": checks, "observed_verification_gates": observed_verification_gates, "output": str(out)}, indent=2))
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
