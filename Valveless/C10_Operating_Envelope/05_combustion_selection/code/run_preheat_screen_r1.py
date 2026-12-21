#!/usr/bin/env python3
"""C10-E thermodynamic interface screening. No kinetic reactions are used.

Author checks are reported as such. Independent validation belongs to module06.
All pressures are absolute SI. Specified states are not measured engine states.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import shutil
import sys
import time

import cantera as ct
import numpy as np
import scipy
from scipy.optimize import brentq


HERE = Path(__file__).resolve().parents[1]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2,
                                    allow_nan=False) + "\n", encoding="utf-8")


def write_csv(path, rows):
    if not rows:
        return
    with Path(path).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def make_gas(species):
    return ct.Solution(thermo="ideal-gas", species=species)


def state(gas):
    return {
        "T_K": float(gas.T), "p_Pa_abs": float(gas.P),
        "h_J_kg": float(gas.enthalpy_mass), "s_J_kg_K": float(gas.entropy_mass),
        "cp_frozen_J_kg_K": float(gas.cp_mass),
        "cv_frozen_J_kg_K": float(gas.cv_mass),
        "rho_kg_m3": float(gas.density),
        "MW_kg_kmol": float(gas.mean_molecular_weight),
        "X": dict(zip(gas.species_names, map(float, gas.X))),
        "Y": dict(zip(gas.species_names, map(float, gas.Y))),
        "element_mass_fraction": {e: float(gas.elemental_mass_fraction(e))
                                  for e in gas.element_names},
        "element_kmol_kg": {
            e: float(sum(gas.Y[k] * gas.n_atoms(k, e) / gas.molecular_weights[k]
                         for k in range(gas.n_species)))
            for e in gas.element_names},
        "species_Tmin_K": float(gas.min_temp),
        "species_Tmax_K": float(gas.max_temp)
    }


def model_metadata(gas):
    return {
        "species_names": gas.species_names, "element_names": gas.element_names,
        "atomic_weights_kg_kmol": dict(zip(gas.element_names,
                                           map(float, gas.atomic_weights))),
        "species": {
            s.name: {"composition": dict(s.composition),
                     "MW_kg_kmol": float(gas.molecular_weights[k]),
                     "thermo_class": type(s.thermo).__name__,
                     "thermo_coeffs": list(map(float, s.thermo.coeffs)),
                     "Tmin_K": float(s.thermo.min_temp),
                     "Tmax_K": float(s.thermo.max_temp),
                     "p_reference_Pa_abs": float(s.thermo.reference_pressure)}
            for k, s in enumerate(gas.species())},
        "R_J_kmol_K": float(ct.gas_constant),
        "equilibrium_reactions": int(gas.n_reactions),
        "transport_model": str(gas.transport_model),
        "note": "NASA7 coefficient array is [Tmid,7high,7low]; independent audit must not import author functions."
    }


def inlet(base, fuel_x, fuel_T, phi, inputs):
    gas = make_gas(base)
    fuel_x = {key: value / sum(fuel_x.values()) for key, value in fuel_x.items()}
    gas.TPX = inputs["reference_T_K"], inputs["reference_p_Pa_abs"], fuel_x
    fuel_MW = float(gas.mean_molecular_weight)
    C = sum(value * gas.n_atoms(key, "C") for key, value in fuel_x.items())
    H = sum(value * gas.n_atoms(key, "H") for key, value in fuel_x.items())
    nu_o2_stoich = C + H / 4
    o2 = nu_o2_stoich / phi
    n2 = inputs["air_mole_composition"]["N2"] * o2
    fuel_mass = fuel_MW  # one kmol total fuel basis
    air_mass = (o2 * gas.molecular_weights[gas.species_index("O2")]
                + n2 * gas.molecular_weights[gas.species_index("N2")])
    mass_total = fuel_mass + air_mass
    Yfuel = fuel_mass / mass_total
    reactants = dict(fuel_x, O2=o2, N2=n2)
    gas.TPX = inputs["reference_T_K"], inputs["reference_p_Pa_abs"], fuel_x
    h_fuel_ref = float(gas.enthalpy_mass)
    h_fuel_ref_mole = float(gas.enthalpy_mole)
    gas.TPX = inputs["reference_T_K"], inputs["reference_p_Pa_abs"], {"O2": 1}
    h_o2_ref_mole = float(gas.enthalpy_mole)
    gas.TPX = inputs["reference_T_K"], inputs["reference_p_Pa_abs"], {"CO2": 1}
    h_co2_ref_mole = float(gas.enthalpy_mole)
    gas.TPX = inputs["reference_T_K"], inputs["reference_p_Pa_abs"], {"H2O": 1}
    h_h2o_ref_mole = float(gas.enthalpy_mole)
    lhv = (h_fuel_ref_mole + nu_o2_stoich * h_o2_ref_mole
           - C * h_co2_ref_mole - H / 2 * h_h2o_ref_mole) / fuel_MW
    gas.TPX = fuel_T, inputs["metering_reference"]["p0_Pa_abs"], fuel_x
    fuel_state = state(gas)
    gas.TPX = inputs["air_T_K"], inputs["HP_pressure_Pa_abs"], inputs["air_mole_composition"]
    air_state = state(gas)
    hin = Yfuel * fuel_state["h_J_kg"] + (1 - Yfuel) * air_state["h_J_kg"]
    gas.TPX = inputs["air_T_K"], inputs["HP_pressure_Pa_abs"], reactants
    gas.HP = hin, inputs["HP_pressure_Pa_abs"]
    mixed_state = state(gas)
    return {"fuel_x": fuel_x, "C_kmol_per_kmol_fuel": C,
            "H_kmol_per_kmol_fuel": H, "oxygen_stoich_kmol_per_kmol_fuel": nu_o2_stoich,
            "fuel_mass_kg_basis": fuel_mass, "air_mass_kg_basis": air_mass,
            "AFR_stoich": air_mass / fuel_mass * phi,
            "fuel_mass_fraction": Yfuel, "reactants_kmol_basis": reactants,
            "h_in_J_kg_mixture": hin, "LHV_gas_293_15K_J_kg_fuel": lhv,
            "fuel_sensible_gain_J_kg_fuel": fuel_state["h_J_kg"] - h_fuel_ref,
            "fuel": fuel_state, "air": air_state, "mixed_unreacted": mixed_state,
            "reference_formation_enthalpy_terms_J_kmol": {
                "fuel_mixture": h_fuel_ref_mole, "O2": h_o2_ref_mole,
                "CO2": h_co2_ref_mole, "H2O_vapor": h_h2o_ref_mole}}


def equilibrium(species, streams, inputs, solver, rtol, seed_x=None):
    gas = make_gas(species)
    gas.TPX = (inputs["equilibrium_seed_T_K"], inputs["HP_pressure_Pa_abs"],
               seed_x if seed_x is not None else streams["reactants_kmol_basis"])
    gas.equilibrate("TP", solver=solver, rtol=rtol,
                    max_steps=inputs["equilibrium_max_steps"],
                    max_iter=inputs["equilibrium_max_iter"])
    gas.HP = streams["h_in_J_kg_mixture"], inputs["HP_pressure_Pa_abs"]
    gas.equilibrate("HP", solver=solver, rtol=rtol,
                    max_steps=inputs["equilibrium_max_steps"],
                    max_iter=inputs["equilibrium_max_iter"])
    return state(gas)


def fixed_products(species, streams, phi, inputs):
    if phi > 1:
        return None
    o2 = streams["oxygen_stoich_kmol_per_kmol_fuel"] / phi
    products = {"CO2": streams["C_kmol_per_kmol_fuel"],
                "H2O": streams["H_kmol_per_kmol_fuel"] / 2,
                "O2": max(0, o2 - streams["oxygen_stoich_kmol_per_kmol_fuel"]),
                "N2": inputs["air_mole_composition"]["N2"] * o2}
    gas = make_gas(species)
    gas.TPX = 2000, inputs["HP_pressure_Pa_abs"], products
    gas.HP = streams["h_in_J_kg_mixture"], inputs["HP_pressure_Pa_abs"]
    return state(gas)


def throat(species, fuel_x, T0, inputs, refined=False):
    gas = make_gas(species)
    p0 = inputs["metering_reference"]["p0_Pa_abs"]
    gas.TPX = T0, p0, fuel_x
    reservoir = state(gas)
    h0, s0 = reservoir["h_J_kg"], reservoir["s_J_kg_K"]
    Rmix = ct.gas_constant / gas.mean_molecular_weight

    def residual(T):
        gas.TPX = T, p0, fuel_x
        a2 = gas.cp_mass / gas.cv_mass * Rmix * T
        return h0 - gas.enthalpy_mass - a2 / 2

    opts = inputs["metering_reference"]
    prefix = "refined_" if refined else ""
    Tmin = max(s.thermo.min_temp for s in species)
    Tstar = brentq(residual, max(Tmin + 1e-5, 0.6 * T0), T0,
                  xtol=opts[prefix + "root_xtol_K"], rtol=opts[prefix + "root_rtol"])
    gas.TPX = Tstar, p0, fuel_x
    pstar = p0 * math.exp((gas.entropy_mass - s0) / Rmix)
    gas.TPX = Tstar, pstar, fuel_x
    result = state(gas)
    a = math.sqrt(gas.cp_mass / gas.cv_mass * Rmix * Tstar)
    G = gas.density * a
    gamma0 = reservoir["cp_frozen_J_kg_K"] / reservoir["cv_frozen_J_kg_K"]
    Gconstant = p0 / math.sqrt(Rmix * T0) * math.sqrt(gamma0) * (
        2 / (gamma0 + 1)) ** ((gamma0 + 1) / (2 * (gamma0 - 1)))
    return {"reservoir": reservoir, "sonic": result, "a_star_m_s": a,
            "mass_flux_ideal_kg_m2_s": float(G),
            "pstar_over_p0": float(pstar / p0),
            "G_constant_inlet_gamma_kg_m2_s": float(Gconstant),
            "G_constant_vs_variable_relative": float(Gconstant / G - 1),
            "energy_relative_residual": float(abs(h0 - result["h_J_kg"] - a * a / 2)
                                              / max(a * a / 2, 1)),
            "entropy_abs_residual_J_kg_K": float(abs(result["s_J_kg_K"] - s0))}


def checks(initial, final, hin, p, thresholds):
    element_error = max(abs(initial["element_mass_fraction"][e]
                            - final["element_mass_fraction"].get(e, 0))
                        for e in initial["element_mass_fraction"])
    kmol_error = max(abs(initial["element_kmol_kg"][e]
                         - final["element_kmol_kg"].get(e, 0))
                     for e in initial["element_kmol_kg"])
    values = {
        "species_sum_abs": abs(sum(final["Y"].values()) - 1),
        "element_mass_fraction_abs": element_error,
        "element_kmol_kg_abs": kmol_error,
        "enthalpy_residual_scaled": abs(final["h_J_kg"] - hin)
        / max(abs(hin), thresholds["enthalpy_scale_J_kg"]),
        "pressure_relative_error": abs(final["p_Pa_abs"] / p - 1),
        "minimum_mass_fraction": min(final["Y"].values()),
        "temperature_in_range": final["species_Tmin_K"] <= final["T_K"] <= final["species_Tmax_K"]}
    passed = (
        values["species_sum_abs"] <= thresholds["species_sum_abs_max"]
        and values["element_mass_fraction_abs"] <= thresholds["element_mass_fraction_abs_max"]
        and values["element_kmol_kg_abs"] <= thresholds["element_kmol_kg_abs_max"]
        and values["enthalpy_residual_scaled"] <= thresholds["enthalpy_residual_scaled_max"]
        and values["pressure_relative_error"] <= thresholds["pressure_relative_error_max"]
        and values["minimum_mass_fraction"] >= thresholds["minimum_mass_fraction"]
        and values["temperature_in_range"])
    return dict(values, PASS=bool(passed))


def major_x_difference(left, right, threshold):
    keys = set(left) | set(right)
    active = [key for key in keys if max(left.get(key, 0), right.get(key, 0)) >= threshold]
    return max(abs(left.get(key, 0) - right.get(key, 0)) for key in active)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["pilot", "campaign"], required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    args = parser.parse_args()
    inputs_path = args.inputs.resolve()
    start = time.monotonic()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    inputs = json.loads((inputs_path).read_text())
    gates = json.loads((HERE / "gates.json").read_text())
    thresholds = gates["numerical"]
    shutil.copy2(inputs_path, out / "inputs_frozen_copy.json")
    shutil.copy2(HERE / "gates.json", out / "gates_frozen_copy.json")
    source = next(Path(d) / "nasa_gas.yaml" for d in ct.get_data_directories()
                  if (Path(d) / "nasa_gas.yaml").exists())
    shutil.copy2(source, out / "nasa_gas_source.yaml")
    all_species = ct.Species.list_from_file(str(source))
    byname = {s.name: s for s in all_species}
    base = [byname[name] for name in inputs["base_species"]]
    expanded = [s for s in all_species if set(s.composition) <= set("CHON")
                and s.charge == 0 and s.thermo.min_temp <= inputs["reference_T_K"]
                and s.thermo.max_temp >= 4000]
    metadata = {"base": model_metadata(make_gas(base)),
                "expanded": model_metadata(make_gas(expanded))}
    gri = ct.Solution("gri30.yaml")
    metadata["available_kinetics_inspection"] = {
        "gri_species": gri.n_species, "gri_reactions": gri.n_reactions,
        "gri_C3_or_larger_species": [n for n in gri.species_names if gri.n_atoms(n, "C") >= 3],
        "installed_yaml_files": [str(p.relative_to(Path(d)))
                                 for d in ct.get_data_directories() if "site-packages" in d
                                 for p in sorted(Path(d).rglob("*.yaml"))],
        "gri30_source_sha256": sha256(next(Path(d) / "gri30.yaml"
                                    for d in ct.get_data_directories()
                                    if (Path(d) / "gri30.yaml").exists())),
        "no_kinetic_reaction_integration_performed": True}
    save_json(out / "models_metadata.json", metadata)
    receipt = {"argv": sys.argv, "mode": args.mode,
               "versions": {"python": platform.python_version(), "cantera": ct.__version__,
                            "numpy": np.__version__, "scipy": scipy.__version__},
               "code_sha256": sha256(__file__), "inputs_sha256": sha256(inputs_path),
               "inputs_path": str(inputs_path),
               "gates_sha256": sha256(HERE / "gates.json"),
               "nasa_gas_sha256": sha256(source), "state": "RUNNING"}
    save_json(out / "run_receipt_started.json", receipt)
    refs = inputs["fuel_references"] if args.mode == "campaign" else inputs["fuel_references"][:1]
    phis = inputs["phi"] if args.mode == "campaign" else [1.0]
    raw = []
    summary = []
    checks_rows = []
    variant_rows = []
    flux_raw = []
    flux_rows = []
    failures = []
    for fuel in refs:
        fuel_species = [byname[n] for n in fuel["X"]]
        for fuel_T in inputs["fuel_T_K"]:
            try:
                flow = throat(fuel_species, fuel["X"], fuel_T, inputs)
                refined = throat(fuel_species, fuel["X"], fuel_T, inputs, refined=True)
                dT = abs(flow["sonic"]["T_K"] - refined["sonic"]["T_K"])
                dG = abs(flow["mass_flux_ideal_kg_m2_s"] / refined["mass_flux_ideal_kg_m2_s"] - 1)
                passflow = (flow["energy_relative_residual"] <= thresholds["sonic_energy_relative_max"]
                            and flow["entropy_abs_residual_J_kg_K"] <= thresholds["sonic_entropy_abs_J_kg_K_max"]
                            and dT <= thresholds["throat_refinement_T_difference_K_max"]
                            and dG <= thresholds["throat_refinement_G_relative_max"]
                            and flow["sonic"]["species_Tmin_K"] <= flow["sonic"]["T_K"] <= flow["sonic"]["species_Tmax_K"])
                flux_raw.append({"fuel_id": fuel["id"], "fuel_T_K": fuel_T,
                                 "model": "thermally_perfect_frozen_ideal_gas", "flow": flow,
                                 "refined_flow": refined})
                flux_rows.append({"fuel_id": fuel["id"], "fuel_T_K": fuel_T,
                                  "G_kg_m2_s": flow["mass_flux_ideal_kg_m2_s"],
                                  "T_star_K": flow["sonic"]["T_K"],
                                  "pstar_over_p0": flow["pstar_over_p0"],
                                  "G_constant_vs_variable_relative": flow["G_constant_vs_variable_relative"],
                                  "energy_relative_residual": flow["energy_relative_residual"],
                                  "entropy_abs_residual_J_kg_K": flow["entropy_abs_residual_J_kg_K"],
                                  "refined_T_difference_K": dT,
                                  "refined_G_relative_difference": dG,
                                  "PASS": bool(passflow)})
            except Exception as exc:
                failures.append({"stage": "throat", "fuel_id": fuel["id"], "fuel_T_K": fuel_T,
                                 "type": type(exc).__name__, "error": str(exc)})
            for phi in phis:
                case_id = f'{fuel["id"]}_Tf{fuel_T:.2f}_phi{phi:.2f}'
                try:
                    streams = inlet(base, fuel["X"], fuel_T, phi, inputs)
                    result = equilibrium(base, streams, inputs, inputs["equilibrium_solver"],
                                         inputs["equilibrium_rtol"])
                    fixed = fixed_products(base, streams, phi, inputs)
                    check = checks(streams["mixed_unreacted"], result,
                                   streams["h_in_J_kg_mixture"], inputs["HP_pressure_Pa_abs"], thresholds)
                    checks_rows.append({"case_id": case_id, "variant": "base", **check})
                    fixed_check = None
                    if fixed is not None:
                        fixed_check = checks(streams["mixed_unreacted"], fixed,
                                             streams["h_in_J_kg_mixture"], inputs["HP_pressure_Pa_abs"], thresholds)
                        checks_rows.append({"case_id": case_id, "variant": "fixed_products", **fixed_check})
                    variants = {}
                    for variant in inputs["sensitivity"]:
                        variant_species = expanded if variant == "expanded_species" else base
                        solver = "vcs" if variant == "vcs_solver" else inputs["equilibrium_solver"]
                        rtol = float(variant.removeprefix("tight_rtol_")) if variant.startswith("tight_rtol_") else inputs["equilibrium_rtol"]
                        v = equilibrium(variant_species, streams, inputs, solver, rtol, seed_x=result["X"])
                        vcheck = checks(streams["mixed_unreacted"], v,
                                        streams["h_in_J_kg_mixture"], inputs["HP_pressure_Pa_abs"], thresholds)
                        checks_rows.append({"case_id": case_id, "variant": variant, **vcheck})
                        dT = abs(v["T_K"] - result["T_K"])
                        dX = major_x_difference(v["X"], result["X"], thresholds["major_X_union_threshold"])
                        prefix = "sensitivity_expanded" if variant == "expanded_species" else "sensitivity_tight_and_vcs"
                        passed = (vcheck["PASS"] and dT <= thresholds[prefix + "_T_K_max"]
                                  and dX <= thresholds[prefix + "_major_X_abs_max"])
                        variants[variant] = {"state": v, "checks": vcheck,
                                             "delta_T_K": dT, "major_X_abs_difference": dX,
                                             "PASS": bool(passed)}
                        variant_rows.append({"case_id": case_id, "variant": variant,
                                             "delta_T_K": dT, "major_X_abs_difference": dX,
                                             "PASS": bool(passed)})
                    raw.append({"case_id": case_id, "fuel_id": fuel["id"],
                                "fuel_T_K": fuel_T, "phi": phi, "streams": streams,
                                "HP_equilibrium": result, "fixed_products": fixed,
                                "checks": check, "fixed_checks": fixed_check, "variants": variants})
                    summary.append({"case_id": case_id, "fuel_id": fuel["id"],
                                    "fuel_T_K": fuel_T, "phi": phi,
                                    "AFR_stoich": streams["AFR_stoich"],
                                    "LHV_MJ_kg_gas_293_15K": streams["LHV_gas_293_15K_J_kg_fuel"] / 1e6,
                                    "sensible_gain_kJ_kg_fuel": streams["fuel_sensible_gain_J_kg_fuel"] / 1000,
                                    "sensible_gain_fraction_LHV": streams["fuel_sensible_gain_J_kg_fuel"] / streams["LHV_gas_293_15K_J_kg_fuel"],
                                    "HP_T_K": result["T_K"],
                                    "fixed_product_T_K": None if fixed is None else fixed["T_K"],
                                    "fixed_minus_equilibrium_K": None if fixed is None else fixed["T_K"] - result["T_K"],
                                    "CO_X_equilibrium": result["X"]["CO"],
                                    "NO_X_equilibrium": result["X"]["NO"],
                                    "PASS_author": bool(check["PASS"] and all(v["PASS"] for v in variants.values())
                                                        and (fixed_check is None or fixed_check["PASS"]))})
                    print(case_id, "AUTHOR_PASS" if summary[-1]["PASS_author"] else "AUTHOR_FAIL", flush=True)
                except Exception as exc:
                    failures.append({"stage": "HP", "case_id": case_id,
                                     "type": type(exc).__name__, "error": str(exc)})
                    print(case_id, "ERROR", type(exc).__name__, str(exc), flush=True)
    for row in flux_rows:
        cold = next(r for r in flux_rows if r["fuel_id"] == row["fuel_id"]
                    and r["fuel_T_K"] == inputs["reference_T_K"]) if any(
                        r["fuel_id"] == row["fuel_id"] and r["fuel_T_K"] == inputs["reference_T_K"]
                        for r in flux_rows) else None
        row["G_ratio_to_cold_same_fuel"] = None if cold is None else row["G_kg_m2_s"] / cold["G_kg_m2_s"]
        thermal = next(r for r in summary if r["fuel_id"] == row["fuel_id"]
                       and r["fuel_T_K"] == row["fuel_T_K"]) if any(
                           r["fuel_id"] == row["fuel_id"] and r["fuel_T_K"] == row["fuel_T_K"]
                           for r in summary) else None
        row["LHV_plus_sensible_power_ratio_same_ideal_meter"] = (
            None if cold is None or thermal is None else
            row["G_ratio_to_cold_same_fuel"] * (1 + thermal["sensible_gain_fraction_LHV"]))
    with (out / "thermo_states.jsonl").open("w", encoding="utf-8") as stream:
        for record in raw:
            stream.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n")
    save_json(out / "sonic_states.json", flux_raw)
    save_json(out / "failures.json", failures)
    write_csv(out / "thermo_summary.csv", summary)
    write_csv(out / "author_checks.csv", checks_rows)
    write_csv(out / "sensitivity.csv", variant_rows)
    write_csv(out / "meter_temperature_sensitivity.csv", flux_rows)
    expected = len(refs) * len(inputs["fuel_T_K"]) * len(phis)
    passed = (not failures and len(raw) == expected
              and len(variant_rows) == 3 * expected
              and len(flux_rows) == len(refs) * len(inputs["fuel_T_K"])
              and all(r["PASS_author"] for r in summary)
              and all(r["PASS"] for r in flux_rows))
    maxima = {key: max(float(r[key]) for r in checks_rows) for key in (
        "species_sum_abs", "element_mass_fraction_abs", "element_kmol_kg_abs",
        "enthalpy_residual_scaled", "pressure_relative_error")} if checks_rows else {}
    verification = {"author_numerical_verdict": "PASS" if passed else "FAIL",
                    "independent_numerical_verdict": "PENDING_MODULE06",
                    "engine_operating_release": "NOT_ESTABLISHED",
                    "expected_HP_base_count": expected, "HP_base_count": len(raw),
                    "variant_count": len(variant_rows),
                    "fixed_product_count": sum(r["fixed_products"] is not None for r in raw),
                    "throat_count": len(flux_rows), "failure_count": len(failures),
                    "author_check_maxima": maxima,
                    "not_kinetic_or_real_engine_validation": True}
    save_json(out / "verification.json", verification)
    receipt.update(state="COMPLETE", elapsed_wall_s=time.monotonic() - start,
                   author_numerical_verdict=verification["author_numerical_verdict"])
    save_json(out / "run_receipt.json", receipt)
    manifest = {str(p.relative_to(out)): sha256(p) for p in sorted(out.rglob("*")) if p.is_file()}
    save_json(out / "artifact_manifest.json", manifest)
    print(json.dumps(verification), flush=True)
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
