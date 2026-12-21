#!/usr/bin/env python3
"""Verify artifact consistency; a software check is not acceptance of CFD or engine physics."""
from pathlib import Path
import json, hashlib, re
import numpy as np
from foam_ascii import mesh, fields
B = Path(__file__).resolve().parent
def main():
    source = B.parent / "shared/parameters.json"
    shared = json.loads(source.read_text())
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    plan = json.loads((B / "run_plan_predeclared.json").read_text())
    validation = json.loads((B / "results/numerical_validation.json").read_text())
    assert digest == plan["parameter_sha256"] == validation["input_sha256"]
    rows = []
    for spec in plan["cases"]:
        c = B / "cfd/cases" / spec["name"]
        man = json.loads((c / "case_manifest.json").read_text())
        assert man["shared_source"]["sha256"] == digest
        assert man["shared_source"]["frozen_cold_cfd"] == shared["cold_cfd"]
        assert man["numerics"]["PIMPLE_outer_correctors"] == 4
        assert man["dt_s"] == spec["dt_s"] and man["end_s"] == spec["end_s"]
        m = mesh(c)
        initial = fields(c, "0", m)
        cold = shared["cold_cfd"]
        pp = cold["initial_pulse"]["amplitude_Pa"] * np.exp(-.5 * ((m["C"][:,0] - cold["chamber_center_m"]) / cold["initial_pulse"]["sigma_m"]) ** 2)
        expected_p = cold["ambient_static_p_Pa"] + pp
        expected_T = cold["ambient_static_T_K"] * (expected_p / cold["ambient_static_p_Pa"]) ** ((cold["gamma"] - 1) / cold["gamma"])
        assert np.max(np.abs(initial["p"]["internal"] - expected_p)) < 1e-7
        assert np.max(np.abs(initial["T"]["internal"] - expected_T)) < 1e-10
        assert np.max(np.abs(initial["U"]["internal"])) == 0
        assert np.min(m["V"]) > 0
        for name in ["p", "T", "U", "rho", "phi"]:
            assert (c / "0.02" / name).is_file()
        h = np.genfromtxt(c / "history.csv", delimiter=",", names=True)
        r = json.loads((c / "results.json").read_text())
        residual = h["mass_kg"][-1] - h["mass_kg"][0] + np.trapezoid(h["inlet_net_out_kg_s"] + h["outlet_net_out_kg_s"], h["t_s"])
        assert abs(residual - r["mass_balance_error_kg"]) < 1e-14
        gauge = h["gauge_energy_ambient_referenced_J"][-1] - h["gauge_energy_ambient_referenced_J"][0] + np.trapezoid(h["gauge_enthalpy_out_W"] + h["heat_out_W"] + h["viscous_work_out_W"], h["t_s"])
        assert abs(gauge - r["gauge_energy_balance_error_J"]) < 1e-11
        assert len(h) == 401
        rows.append({"case": spec["name"], "consistency": "PASS", "independent_physics_gate": validation["cases"][spec["name"]]["all_independent_gates_pass"]})
    n = [validation["cases"][k]["nCells"] for k in ["coarse","medium","fine"]]
    assert n[1] / n[0] == 2.25 and n[2] / n[1] == 2.25
    result = {"artifact_consistency": "PASS", "not_engine_acceptance": True, "independent_accepted_cases": validation["accepted_independent_cases"], "physics_failed_gates": validation["failed_gates"], "cases": rows, "parameter_sha256": digest}
    (B / "results/artifact_verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
if __name__ == "__main__":
    main()

