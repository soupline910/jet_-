"""Independent raw-checkpoint audit using explicit NASA7 polynomial algebra."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from independent_algorithms import RU, nasa7, equilibrium_from_element_potentials

HERE = Path(__file__).resolve().parent
C8 = HERE.parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def readcsv(path):
    with Path(path).open(newline="") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--solve-selected", action="store_true",
                    help="Root-scheduled separate element-potential HP reproduction")
    args = ap.parse_args()
    root = args.results
    inp = json.loads((root/"inputs_frozen_copy.json").read_text())
    gates = json.loads((root/"gates_frozen_copy.json").read_text())
    igates = json.loads((HERE/"gates.json").read_text())
    metadata = json.loads((root/"models_metadata.json").read_text())
    refs = {r["fuel_id"]: r for r in json.loads((root/"fuel_properties.json").read_text())}
    specs = {}
    for name, s in metadata["species"].items():
        if s["thermo_type"] != "NasaPoly2":
            raise ValueError("Unsupported non-NASA7 independent evaluation: "+name)
        specs[name] = {"name": name, "composition": s["composition"],
                       "molecular_weight": s["molecular_weight_kg_kmol"],
                       "reference_pressure_Pa": s["reference_pressure_Pa"],
                       "coeffs": s["coeffs_Cantera_order"]}
    fuels = {f["id"]: f for f in inp["fuels"]}
    records = [json.loads(line) for line in (root/"equilibrium_states.jsonl").read_text().splitlines() if line]
    maxima, failures = {}, []
    state_checks = []

    def check(metric, value, limit, state):
        value = float(value)
        if metric not in maxima or value > maxima[metric]["value"]:
            maxima[metric] = {"value": value, "limit": limit, "state_id": state}
        if not math.isfinite(value) or value > limit:
            failures.append({"metric": metric, "value": value, "limit": limit, "state_id": state})

    for r in records:
        names = metadata["models"][r["model_key"]]["species_names"]
        elements = metadata["models"][r["model_key"]]["element_names"]
        sp = [specs[n] for n in names]
        mw = np.array([s["molecular_weight"] for s in sp])
        atoms = np.array([[s["composition"].get(e, 0.0) for e in elements] for s in sp])
        y = np.array([r["equilibrium_mass_fractions"][n] for n in names])
        x = np.array([r["equilibrium_mole_fractions"][n] for n in names])
        yi = np.array([r["initial_mass_fractions"][n] for n in names])
        temperature, p = r["equilibrium_temperature_K"], r["equilibrium_pressure_Pa"]
        vals = np.array([nasa7(temperature, s["coeffs"]) for s in sp])
        h = float(np.dot(y/mw, vals[:, 1])*RU*temperature)
        cp = float(np.dot(y/mw, vals[:, 0])*RU)
        target = r["initial_target_enthalpy_J_kg"]
        fsp = specs[r["fuel_species"]]
        c, hh, o = [fsp["composition"].get(e, 0) for e in ("C", "H", "O")]
        nu = c+hh/4-o/2
        reactants = {r["fuel_species"]: 1.0, "O2": nu/r["phi"],
                     "N2": nu*inp["air_mole_definition"]["N2"]/r["phi"]}
        initial_mass = sum(v*specs[n]["molecular_weight"] for n, v in reactants.items())
        yi_expected = np.array([reactants.get(n, 0)*specs[n]["molecular_weight"]/initial_mass for n in names])
        bridge = refs[r["fuel_id"]]["fuel_phase_bridge_J_kg"] if r["basis_variant"] == "phase_correct" else 0.0
        h_in = 0.0
        for s, yy in zip(sp, yi_expected):
            tf = r["fuel_temperature_K"] if s["name"] == r["fuel_species"] else r["air_temperature_K"]
            hh_in = RU*tf*nasa7(tf, s["coeffs"])[1]/s["molecular_weight"]
            if s["name"] == r["fuel_species"]:
                hh_in += bridge
            h_in += yy*hh_in
        final_b = (y/mw)@atoms
        initial_b = (yi_expected/mw)@atoms
        x_from_y = y/mw/np.sum(y/mw)
        mean_mw = 1/np.sum(y/mw)
        active = x >= igates["chemical_potential_projection"]["active_species_mole_fraction_min"]
        mu = vals[:, 1]-vals[:, 2]+np.log(np.maximum(x, 1e-300)*p/
                np.array([s["reference_pressure_Pa"] for s in sp]))
        lam = np.linalg.lstsq(atoms[active], mu[active], rcond=None)[0]
        stat = float(np.max(np.abs(mu[active]-atoms[active]@lam)))
        sid = r["state_id"]
        limits = gates["numerical"]
        check("mass_fraction_sum_error", abs(sum(y)-1), limits["mass_fraction_sum_absolute_error_max"], sid)
        check("reactant_mass_fraction_error", np.max(np.abs(yi-yi_expected)), 1e-10, sid)
        check("mole_mass_conversion_error", np.max(np.abs(x-x_from_y)), 1e-10, sid)
        check("atomic_inventory_kmol_kg_error", np.max(np.abs(final_b-initial_b)), limits["element_kmol_per_kg_absolute_error_max"], sid)
        check("NASA_enthalpy_vs_record_J_kg", abs(h-r["equilibrium_enthalpy_J_kg"]), 1e-5, sid)
        check("NASA_cp_vs_record_relative", abs(cp-r["equilibrium_cp_J_kg_K"])/cp, 1e-10, sid)
        check("inlet_enthalpy_vs_record_J_kg", abs(h_in-target), 1e-5, sid)
        check("HP_energy_scaled", abs(h-h_in)/max(abs(h_in), limits["energy_residual_scale_J_kg"]), limits["energy_residual_scaled_max"], sid)
        check("ideal_density_relative", abs(p*mean_mw/(RU*temperature)-r["equilibrium_density_kg_m3"])/r["equilibrium_density_kg_m3"], 1e-10, sid)
        check("stationarity_projection", stat, igates["chemical_potential_projection"]["max_dimensionless_residual"], sid)
        state_checks.append({"state_id": sid, "NASA_h_J_kg": h, "independent_inlet_h_J_kg": h_in,
                             "atom_inventory_max_error_kmol_kg": float(np.max(np.abs(final_b-initial_b))),
                             "stationarity_projection": stat})

    ref_checks = []
    for fid, r in refs.items():
        f = specs[r["fuel_species"]]
        t, mw = r["reference_temperature_K"], f["molecular_weight"]
        c, hh, o = [f["composition"].get(e, 0) for e in ("C", "H", "O")]
        nu = c+hh/4-o/2
        enthalpy = lambda n: RU*t*nasa7(t, specs[n]["coeffs"])[1]
        qgas = enthalpy(f["name"])+nu*enthalpy("O2")-c*enthalpy("CO2")-hh/2*enthalpy("H2O")
        bridge = (1000*(r["CP_native_fuel_h_J_mol"]-r["CP_ideal_fuel_h_J_mol"])/mw
                  if fuels[fid]["initial_phase"] == "liquid" else 0.0)
        lhv = (qgas/mw+bridge)/1e6
        hhv = lhv+hh/2*r["water_ideal_vapor_to_liquid_J_kmol"]/mw/1e6
        afr = nu*(specs["O2"]["molecular_weight"]+
              inp["air_mole_definition"]["N2"]*specs["N2"]["molecular_weight"])/mw
        for metric, delta in (("phase_bridge_J_kg", abs(bridge-r["fuel_phase_bridge_J_kg"])),
                              ("LHV_MJ_kg", abs(lhv-r["LHV_phase_correct_MJ_kg"])),
                              ("HHV_MJ_kg", abs(hhv-r["HHV_phase_correct_MJ_kg"])),
                              ("stoichiometric_AFR", abs(afr-r["stoichiometric_dry_air_fuel_mass_ratio"]))):
            check(metric, delta, 1e-7 if metric == "phase_bridge_J_kg" else 1e-10, fid)
        ref_checks.append({"fuel_id": fid, "independent_LHV_MJ_kg": lhv,
                           "independent_HHV_MJ_kg": hhv, "independent_AFR": afr,
                           "independent_phase_bridge_J_kg": bridge})

    separate = []
    if args.solve_selected:
        # The full same-species stationarity/bookkeeping audit above covers every
        # saved state. Separate solve covers all five fuels at common phi=1 and
        # propane at lean/rich edge; no primary composition/temperature seed.
        selected = [r for r in records if r["sensitivity_variant"] == "base"
                    and r["basis_variant"] == "phase_correct" and r["air_temperature_K"] == 300
                    and r["pressure_Pa"] == 100000 and
                    (r["phi"] == 1.0 or (r["fuel_id"] == "propane" and r["phi"] in (.7, 1.3)))]
        for r in selected:
            names = metadata["models"][r["model_key"]]["species_names"]
            elements = metadata["models"][r["model_key"]]["element_names"]
            result = equilibrium_from_element_potentials([specs[n] for n in names], elements,
                [r["initial_element_kmol_per_kg"][e] for e in elements],
                r["initial_target_enthalpy_J_kg"], r["pressure_Pa"])
            dt = abs(result["temperature_K"]-r["equilibrium_temperature_K"])
            result.update({"primary_state_id": r["state_id"],
                           "primary_temperature_K": r["equilibrium_temperature_K"],
                           "absolute_temperature_difference_K": dt})
            separate.append(result)
            check("separate_solve_temperature_K", dt,
                  igates["independent_element_potential_HP_solve"]["absolute_temperature_difference_K_max"], r["state_id"])
            check("separate_solve_equation_residual", result["max_equation_residual"],
                  igates["independent_element_potential_HP_solve"]["max_transformed_balance_residual"], r["state_id"])
            if not result["success"]:
                failures.append({"state_id": r["state_id"], "metric": "separate_solve_success", "value": False})

    final_receipt_path = root/"run_receipt.json"
    primary_complete = final_receipt_path.is_file()
    primary_receipt = json.loads(final_receipt_path.read_text()) if primary_complete else None
    complete_and_matched = (primary_complete and primary_receipt["total_state_count"] == len(records)
                            and primary_receipt["numerical_and_sensitivity_gate_pass"])
    receipt = {"schema": "C8_independent_thermo_audit_v1", "observed_utc": datetime.now(timezone.utc).isoformat(),
               "algorithm": "explicit NASA7; element atom counts; ideal-gas chemical-potential projection; optional independent elemental-potential least-squares HP",
               "dependencies": "No primary Python modules imported. Shared NASA coefficients, raw model set and CoolProp bridge snapshots; NumPy/SciPy are shared numerical dependencies. This is not property-model-independent validation.",
               "input_hashes": {str(p.relative_to(C8)): sha(p) for p in [root/"inputs_frozen_copy.json", root/"gates_frozen_copy.json", root/"models_metadata.json", root/"fuel_properties.json", root/"equilibrium_states.jsonl", HERE/"gates.json", Path(__file__), HERE/"independent_algorithms.py"]},
               "state_count": len(records), "maxima": maxima, "fuel_reconstructions": ref_checks,
               "state_reconstructions": state_checks, "separate_HP_reproductions": separate,
               "primary_run_complete": primary_complete,
               "primary_completion_and_count_match": complete_and_matched,
               "raw_checkpoint_numerical_pass": not failures,
               "failure_count": len(failures), "failures": failures,
               "pass": not failures and complete_and_matched}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2, ensure_ascii=False, allow_nan=False)+"\n")
    print(json.dumps({"states": len(records), "separate_HP_solves": len(separate),
                      "failure_count": len(failures), "primary_run_complete": primary_complete,
                      "pass": receipt["pass"], "output": str(args.output)}))
    return 0 if receipt["pass"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
