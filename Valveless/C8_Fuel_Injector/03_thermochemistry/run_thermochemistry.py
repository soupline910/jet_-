#!/usr/bin/env python3
"""Reproducible pure-fuel properties and zero-reaction HP equilibrium screen.

Run only through the root's serial resource wrapper after input/gate freeze.
No finite-rate kinetics, combustor geometry, atomization, or thrust model.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import platform
import shutil
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import cantera as ct
import CoolProp
import CoolProp.CoolProp as CP
import numpy as np

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2,
                                    allow_nan=False) + "\n")


def write_csv(path, rows):
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with Path(path).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def source_path(name):
    for directory in ct.get_data_directories():
        candidate = Path(directory) / name
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(name)


class Models:
    def __init__(self, inputs):
        self.inputs = inputs
        self.nasa = {sp.name: sp for sp in ct.Species.list_from_file("nasa_gas.yaml")}
        self.reitz = {sp.name: sp for sp in ct.Species.list_from_file("nDodecane_Reitz.yaml")}
        self.cache = {}

    def species(self, fuel, expanded=False):
        if expanded:
            selected = [sp for sp in self.nasa.values()
                        if set(sp.composition).issubset({"C", "H", "O", "N"})
                        and sp.charge == 0 and sp.thermo.min_temp <= 300
                        and sp.thermo.max_temp >= 4000]
        else:
            selected = [self.nasa[name] for name in
                        self.inputs["equilibrium"]["base_product_species"]]
        names = {sp.name for sp in selected}
        fuel_sp = (self.reitz if fuel["source"] == "nDodecane_Reitz.yaml"
                   else self.nasa)[fuel["species"]]
        if fuel_sp.name not in names:
            selected.append(fuel_sp)
        return selected

    def get(self, fuel, expanded=False):
        key = (fuel["id"], expanded)
        if key not in self.cache:
            self.cache[key] = ct.Solution(thermo="ideal-gas", kinetics=None,
                                          species=self.species(fuel, expanded))
            assert self.cache[key].n_reactions == 0
        return self.cache[key]

    def archive(self, out):
        data = out / "data"
        data.mkdir()
        provenance = []
        for name in ["nasa_gas.yaml", "nDodecane_Reitz.yaml"]:
            src = source_path(name)
            dst = data / name
            shutil.copy2(src, dst)
            provenance.append({"source": str(src), "archived_path": str(dst.relative_to(out)),
                               "sha256": digest(dst), "size_bytes": dst.stat().st_size})
        for fluid in self.inputs["properties"]["heos_fluids_to_archive"]:
            dst = data / (fluid + "_CoolProp_HEOS.json")
            dst.write_text(CP.get_fluid_param_string(fluid, "JSON") + "\n")
            provenance.append({"source": "CoolProp 7.2.0 embedded HEOS JSON: " + fluid,
                               "archived_path": str(dst.relative_to(out)),
                               "sha256": digest(dst), "size_bytes": dst.stat().st_size})
        metadata = {"species": {}, "models": {}, "source_files": provenance,
                    "NASA7_formula": "cp/R=a1+a2*T+a3*T^2+a4*T^3+a5*T^4; h/RT=a1+a2*T/2+a3*T^2/3+a4*T^3/4+a5*T^4/5+a6/T; s/R=a1*ln(T)+a2*T+a3*T^2/2+a4*T^3/3+a5*T^4/4+a7",
                    "gas_constant_J_kmol_K": ct.gas_constant,
                    "scope": "All models ideal-gas, zero reactions, no condensed carbon"}
        for fuel in self.inputs["fuels"]:
            for expanded in [False, True]:
                gas = self.get(fuel, expanded)
                key = fuel["id"] + ("_expanded" if expanded else "_base")
                metadata["models"][key] = {"species_names": gas.species_names,
                    "element_names": gas.element_names, "n_reactions": gas.n_reactions,
                    "thermo_model": gas.thermo_model}
                gas.write_yaml(str(data / (key + ".yaml")))
                for index, sp in enumerate(gas.species()):
                    coeffs = [float(v) for v in sp.thermo.coeffs]
                    metadata["species"][sp.name] = {
                        "composition": dict(sp.composition),
                        "molecular_weight_kg_kmol": float(gas.molecular_weights[index]),
                        "reference_pressure_Pa": float(sp.thermo.reference_pressure),
                        "minimum_temperature_K": float(sp.thermo.min_temp),
                        "maximum_temperature_K": float(sp.thermo.max_temp),
                        "thermo_type": type(sp.thermo).__name__,
                        "coeffs_Cantera_order": coeffs,
                        "NASA7_midpoint_K": coeffs[0],
                        "NASA7_high_coefficients": coeffs[1:8],
                        "NASA7_low_coefficients": coeffs[8:15],
                        "source": fuel["source"] if sp.name == "c12h26" else "nasa_gas.yaml",
                        "note": str(sp.thermo.input_data.get("note", ""))}
        write_json(out / "models_metadata.json", metadata)
        return metadata


def get_fuel_reference(fuel, models, inp):
    t = inp["reference_temperature_K"]
    p = inp["reference_pressure_Pa"]
    gas = models.get(fuel)
    gas.TPX = t, p, {fuel["species"]: 1}
    mw = float(gas.mean_molecular_weight)
    hgas = float(gas.enthalpy_mole)
    state = CoolProp.AbstractState("HEOS", fuel["coolprop"])
    state.update(CP.PT_INPUTS, p, t)
    native_phase = CP.PhaseSI("T", t, "P", p, fuel["coolprop"])
    hcp = float(state.hmolar())
    higcp = float(state.hmolar_idealgas())
    bridge = (hcp - higcp) * 1000 if fuel["initial_phase"] == "liquid" else 0.0
    if fuel["initial_phase"] == "liquid" and native_phase != "liquid":
        raise ValueError("Requested liquid state is not liquid: " + fuel["id"])
    atoms = gas.species(fuel["species"]).composition
    c, h, o = [float(atoms.get(e, 0)) for e in ["C", "H", "O"]]
    nu = c + h / 4 - o / 2
    hmoles = dict(zip(gas.species_names, map(float, gas.partial_molar_enthalpies)))
    # In a pure-fuel gas phase partial molar h is still the standard ideal h of
    # every included species, independent of mole fraction.
    qideal = hgas + nu * hmoles["O2"] - c * hmoles["CO2"] - h / 2 * hmoles["H2O"]
    water = CoolProp.AbstractState("HEOS", "Water")
    water.update(CP.PT_INPUTS, p, t)
    water_condense = (water.hmolar_idealgas() - water.hmolar()) * 1000
    air_mass = nu * (gas.molecular_weights[gas.species_index("O2")]
                    + inp["air_mole_definition"]["N2"]
                    * gas.molecular_weights[gas.species_index("N2")])
    return {"fuel_id": fuel["id"], "label_ko": fuel["label_ko"],
            "fuel_species": fuel["species"], "coolprop_fluid": fuel["coolprop"],
            "reference_temperature_K": t, "reference_pressure_Pa": p,
            "selected_initial_phase": fuel["initial_phase"],
            "coolprop_native_phase_at_reference": native_phase,
            "molecular_weight_Cantera_kg_kmol": mw,
            "molecular_weight_CoolProp_kg_mol": float(state.molar_mass()),
            "C_atoms": c, "H_atoms": h, "O_atoms": o,
            "stoichiometric_O2_kmol_per_kmol_fuel": nu,
            "stoichiometric_dry_air_fuel_mass_ratio": float(air_mass / mw),
            "CT_ideal_fuel_h_J_kmol": hgas,
            "CP_native_fuel_h_J_mol": hcp,
            "CP_ideal_fuel_h_J_mol": higcp,
            "fuel_phase_bridge_J_kmol": bridge,
            "fuel_phase_bridge_J_kg": bridge / mw,
            "initial_fuel_h_phase_correct_J_kg": (hgas + bridge) / mw,
            "water_ideal_vapor_to_liquid_J_kmol": float(water_condense),
            "LHV_all_gas_ideal_MJ_kg": qideal / mw / 1e6,
            "LHV_phase_correct_MJ_kg": (qideal + bridge) / mw / 1e6,
            "HHV_phase_correct_MJ_kg": (qideal + bridge + h / 2 * water_condense) / mw / 1e6,
            "LHV_basis_note": "300 K; ideal gaseous CO2/H2O products. Liquid fuel reference bridged with same-T CoolProp native-minus-ideal molar enthalpy. No CP absolute h mixed with CT."}


def properties(inp, models, out):
    refs, saturation, vaporization = [], [], []
    for fuel in inp["fuels"]:
        reference = get_fuel_reference(fuel, models, inp)
        refs.append(reference)
        fluid = fuel["coolprop"]
        state = CoolProp.AbstractState("HEOS", fluid)
        ttriple, tcrit = float(state.Ttriple()), float(state.T_critical())
        patm = inp["properties"]["atmospheric_pressure_Pa"]
        tboil = float(CP.PropsSI("T", "P", patm, "Q", 0, fluid))
        hboil_v = float(CP.PropsSI("Hmass", "P", patm, "Q", 1, fluid))
        hboil_l = float(CP.PropsSI("Hmass", "P", patm, "Q", 0, fluid))
        reference.update({"triple_temperature_K": ttriple,
                          "critical_temperature_K": tcrit,
                          "normal_boiling_temperature_K": tboil,
                          "normal_boiling_latent_heat_J_kg": hboil_v - hboil_l})
        for t in inp["properties"]["ambient_temperatures_K"]:
            row = {"fuel_id": fuel["id"], "temperature_K": t,
                   "temperature_C": t - 273.15, "triple_temperature_K": ttriple,
                   "critical_temperature_K": tcrit}
            if t <= ttriple or t >= tcrit:
                row.update({"status": "unsupported_below_triple" if t <= ttriple
                            else "unsupported_above_critical"})
            else:
                psat = CP.PropsSI("P", "T", t, "Q", 0, fluid)
                hl = CP.PropsSI("Hmass", "T", t, "Q", 0, fluid)
                hv = CP.PropsSI("Hmass", "T", t, "Q", 1, fluid)
                row.update({"status": "ok", "saturation_pressure_Pa_abs": float(psat),
                    "saturation_pressure_bar_abs": float(psat / 1e5),
                    "saturated_liquid_density_kg_m3": float(CP.PropsSI("Dmass", "T", t, "Q", 0, fluid)),
                    "saturated_vapor_density_kg_m3": float(CP.PropsSI("Dmass", "T", t, "Q", 1, fluid)),
                    "saturated_liquid_h_J_kg": float(hl), "saturated_vapor_h_J_kg": float(hv),
                    "saturation_latent_heat_J_kg": float(hv - hl)})
            saturation.append(row)
            heater = {"fuel_id": fuel["id"], "ambient_temperature_K": t,
                      "pressure_Pa": patm, "normal_boiling_temperature_K": tboil,
                      "normal_boiling_latent_heat_J_kg": hboil_v - hboil_l}
            if t <= ttriple:
                heater["status"] = "unsupported_below_triple_no_liquid_heating_model"
            elif t >= tboil:
                heater["status"] = "no_stable_atmospheric_liquid_at_ambient"
            else:
                hl_ambient = CP.PropsSI("Hmass", "T", t, "P", patm, fluid)
                heater.update({"status": "ok_liquid_to_atmospheric_saturated_vapor",
                    "ambient_liquid_h_J_kg": float(hl_ambient),
                    "saturated_vapor_h_J_kg": hboil_v,
                    "sensible_heating_J_kg": float(hboil_l - hl_ambient),
                    "total_heating_vaporization_J_kg": float(hboil_v - hl_ambient)})
            vaporization.append(heater)
    write_csv(out / "fuel_properties.csv", refs)
    write_json(out / "fuel_properties.json", refs)
    write_csv(out / "saturation_properties.csv", saturation)
    write_csv(out / "heating_vaporization.csv", vaporization)
    return {r["fuel_id"]: r for r in refs}, saturation, vaporization


def binary_vle(inp, gates, out):
    config = inp["binary_VLE"]
    limits = gates["binary_VLE"]
    rows = []
    for x, temperature in itertools.product(config["propane_nominal_mole_fractions"],
                                           config["temperatures_K"]):
        row = {"nominal_propane_mole_fraction": x, "temperature_K": temperature,
               "temperature_C": temperature - 273.15,
               "scope": "Hypothetical Propane/n-Butane binary; not commercial LPG or tank transient"}
        try:
            state = CoolProp.AbstractState("HEOS", "&".join(config["components"]))
            state.set_mole_fractions([x, 1 - x])
            state.update(CP.QT_INPUTS, 0.0, temperature)
            bubble_p = float(state.p())
            bubble_x = list(map(float, state.mole_fractions_liquid()))
            bubble_y = list(map(float, state.mole_fractions_vapor()))
            state.update(CP.QT_INPUTS, 1.0, temperature)
            dew_p = float(state.p())
            dew_x = list(map(float, state.mole_fractions_liquid()))
            dew_y = list(map(float, state.mole_fractions_vapor()))
            all_fractions = bubble_x + bubble_y + dew_x + dew_y
            sum_error = max(abs(sum(v) - 1) for v in [bubble_x, bubble_y, dew_x, dew_y])
            passed = (bubble_p >= dew_p > 0 and bubble_y[0] >= bubble_x[0]
                      and min(all_fractions) >= limits["component_fraction_min"]
                      and max(all_fractions) <= limits["component_fraction_max"]
                      and sum_error <= limits["composition_sum_absolute_error_max"])
            row.update({"status": "ok", "bubble_pressure_Pa_abs_given_liquid_x": bubble_p,
                "bubble_liquid_x_propane": bubble_x[0], "bubble_liquid_x_n_butane": bubble_x[1],
                "bubble_vapor_y_propane": bubble_y[0], "bubble_vapor_y_n_butane": bubble_y[1],
                "dew_pressure_Pa_abs_given_vapor_z": dew_p,
                "dew_liquid_x_propane": dew_x[0], "dew_liquid_x_n_butane": dew_x[1],
                "dew_vapor_y_propane": dew_y[0], "dew_vapor_y_n_butane": dew_y[1],
                "composition_sum_absolute_error": sum_error, "binary_VLE_gate_pass": passed})
        except Exception as exc:
            row.update({"status": "unsupported_solver_failure", "exception_type": type(exc).__name__,
                        "exception_message": str(exc), "binary_VLE_gate_pass": False})
        rows.append(row)
    write_csv(out / "binary_propane_nbutane_VLE.csv", rows)
    write_json(out / "binary_propane_nbutane_VLE.json", rows)
    return rows


def elemental_state(gas):
    atom_kmol = {}
    for e in gas.element_names:
        atom_kmol[e] = float(sum(gas.Y[k] / gas.molecular_weights[k]
                                * gas.n_atoms(k, e) for k in range(gas.n_species)))
    return ({e: float(gas.elemental_mass_fraction(e)) for e in gas.element_names}, atom_kmol)


def solve_state(fuel, phi, tair, pressure, basis, refs, models, inp, gates,
                variant="base", seed_state=None):
    eq = inp["equilibrium"]
    expanded = variant == "expanded_species"
    gas = models.get(fuel, expanded)
    rtol = 1e-11 if variant == "tight_rtol_1e-11" else eq["rtol"]
    solver = "vcs" if variant == "vcs_solver" else eq["solver"]
    tfuel = eq["fuel_temperature_K"]
    gas.TP = tfuel, pressure
    gas.set_equivalence_ratio(phi, {fuel["species"]: 1.0}, inp["air_mole_definition"])
    initial_y = gas.Y.copy()
    initial_x = gas.X.copy()
    initial_elements, initial_atoms = elemental_state(gas)
    h_at_fuel_t = gas.partial_molar_enthalpies.copy() / gas.molecular_weights
    gas.TP = tair, pressure
    h_at_air_t = gas.partial_molar_enthalpies.copy() / gas.molecular_weights
    kfuel = gas.species_index(fuel["species"])
    bridge = refs[fuel["id"]]["fuel_phase_bridge_J_kg"] if basis == "phase_correct" else 0.0
    fuel_h = float(h_at_fuel_t[kfuel] + bridge)
    fuel_y = float(initial_y[kfuel])
    air_h_contribution = float(sum(initial_y[k] * h_at_air_t[k]
                                   for k in range(gas.n_species) if k != kfuel))
    target_h = fuel_y * fuel_h + air_h_contribution
    started = time.perf_counter()
    # Hot product seed avoids assigning low apparent T to a virtual all-gas
    # unburned mixture merely to encode a liquid-fuel inlet enthalpy.
    seed_x = seed_state["equilibrium_mole_fractions"] if expanded and seed_state is not None else initial_x
    gas.TPX = eq["product_seed_temperature_K"], pressure, seed_x
    gas.equilibrate("TP", solver=solver, rtol=rtol, max_steps=eq["max_steps"], max_iter=eq["max_iter"])
    gas.HP = target_h, pressure
    seeded_t = float(gas.T)
    gas.equilibrate("HP", solver=solver, rtol=rtol, max_steps=eq["max_steps"], max_iter=eq["max_iter"])
    elapsed = time.perf_counter() - started
    final_elements, final_atoms = elemental_state(gas)
    n = gates["numerical"]
    active = np.flatnonzero(gas.X >= n["stationarity_active_mole_fraction_min"])
    a = np.array([[gas.n_atoms(int(k), e) for e in gas.element_names] for k in active])
    mu = gas.chemical_potentials[active] / (ct.gas_constant * gas.T)
    potential, _, _, _ = np.linalg.lstsq(a, mu, rcond=None)
    stationarity = float(np.max(np.abs(mu - a @ potential)))
    energy_error = float(gas.enthalpy_mass - target_h)
    checks = {
        "mass_fraction_sum_absolute_error": float(abs(np.sum(gas.Y) - 1)),
        "element_mass_fraction_absolute_error": max(abs(final_elements[e] - initial_elements[e]) for e in gas.element_names),
        "element_kmol_per_kg_absolute_error": max(abs(final_atoms[e] - initial_atoms[e]) for e in gas.element_names),
        "energy_residual_J_kg": energy_error,
        "energy_residual_scaled": abs(energy_error) / max(abs(target_h), n["energy_residual_scale_J_kg"]),
        "pressure_relative_error": float(abs(gas.P - pressure) / pressure),
        "minimum_mass_fraction": float(np.min(gas.Y)),
        "stationarity_mu_RT_projection_residual": stationarity,
        "thermo_range_valid": bool(all(sp.thermo.min_temp <= min(tfuel, gas.T, seeded_t)
                                      and sp.thermo.max_temp >= max(tair, gas.T, seeded_t)
                                      for sp in gas.species()))}
    passed = (
        checks["mass_fraction_sum_absolute_error"] <= n["mass_fraction_sum_absolute_error_max"]
        and checks["element_mass_fraction_absolute_error"] <= n["element_mass_fraction_absolute_error_max"]
        and checks["element_kmol_per_kg_absolute_error"] <= n["element_kmol_per_kg_absolute_error_max"]
        and checks["energy_residual_scaled"] <= n["energy_residual_scaled_max"]
        and checks["pressure_relative_error"] <= n["pressure_relative_error_max"]
        and checks["minimum_mass_fraction"] >= n["negative_mass_fraction_min"]
        and stationarity <= n["stationarity_mu_RT_projection_residual_max"]
        and n["equilibrium_temperature_K_min"] <= gas.T <= n["equilibrium_temperature_K_max"]
        and checks["thermo_range_valid"])
    return {
        "state_id": f"{fuel['id']}__phi{phi:g}__Ta{tair:g}__P{pressure:g}__{basis}__{variant}",
        "fuel_id": fuel["id"], "fuel_species": fuel["species"], "phi": phi,
        "fuel_temperature_K": tfuel, "air_temperature_K": tair,
        "pressure_Pa": pressure, "basis_variant": basis, "sensitivity_variant": variant,
        "solver": solver, "rtol": rtol, "species_count": gas.n_species,
        "TP_seed_source_state_id": seed_state["state_id"] if expanded and seed_state is not None else "original_reactants",
        "reaction_count": gas.n_reactions, "wall_elapsed_s": elapsed,
        "model_key": fuel["id"] + ("_expanded" if expanded else "_base"),
        "initial_mass_basis_kg": 1.0,
        "initial_mass_fractions": dict(zip(gas.species_names, map(float, initial_y))),
        "initial_mole_fractions": dict(zip(gas.species_names, map(float, initial_x))),
        "initial_element_mass_fractions": initial_elements,
        "initial_element_kmol_per_kg": initial_atoms,
        "initial_fuel_mass_fraction": fuel_y, "initial_fuel_enthalpy_J_kg": fuel_h,
        "initial_fuel_phase_bridge_J_kg_fuel": bridge,
        "initial_air_enthalpy_contribution_J_kg_mixture": air_h_contribution,
        "initial_target_enthalpy_J_kg": target_h,
        "post_seed_HP_temperature_K": seeded_t,
        "equilibrium_temperature_K": float(gas.T), "equilibrium_pressure_Pa": float(gas.P),
        "equilibrium_density_kg_m3": float(gas.density_mass),
        "equilibrium_enthalpy_J_kg": float(gas.enthalpy_mass),
        "equilibrium_cp_J_kg_K": float(gas.cp_mass),
        "equilibrium_molecular_weight_kg_kmol": float(gas.mean_molecular_weight),
        "equilibrium_mass_fractions": dict(zip(gas.species_names, map(float, gas.Y))),
        "equilibrium_mole_fractions": dict(zip(gas.species_names, map(float, gas.X))),
        "equilibrium_kmol_species_per_initial_kg": dict(zip(gas.species_names, map(float, gas.Y / gas.molecular_weights))),
        "equilibrium_element_mass_fractions": final_elements,
        "equilibrium_element_kmol_per_kg": final_atoms,
        "checks": checks, "numerical_gate_pass": bool(passed)}


def summary_row(row):
    keys = ["state_id", "fuel_id", "phi", "fuel_temperature_K", "air_temperature_K",
            "pressure_Pa", "basis_variant", "sensitivity_variant", "solver", "rtol",
            "species_count", "wall_elapsed_s", "initial_fuel_mass_fraction",
            "initial_target_enthalpy_J_kg", "equilibrium_temperature_K", "equilibrium_pressure_Pa",
            "equilibrium_enthalpy_J_kg", "numerical_gate_pass"]
    result = {k: row[k] for k in keys}
    result.update(row["checks"])
    for sp in ["CO2", "H2O", "CO", "H2", "O2", "NO", "NO2"]:
        result["X_" + sp] = row["equilibrium_mole_fractions"].get(sp, 0.0)
    return result


def compare(base, other, gates):
    a, b = base["equilibrium_mole_fractions"], other["equilibrium_mole_fractions"]
    major = {sp for sp in set(a) | set(b) if max(a.get(sp, 0), b.get(sp, 0)) >= 1e-4}
    dt = abs(base["equilibrium_temperature_K"] - other["equilibrium_temperature_K"])
    dx = max(abs(a.get(sp, 0) - b.get(sp, 0)) for sp in major)
    limits = gates["sensitivity"][other["sensitivity_variant"]]
    return {"base_state_id": base["state_id"], "variant_state_id": other["state_id"],
            "fuel_id": base["fuel_id"], "phi": base["phi"], "air_temperature_K": base["air_temperature_K"],
            "pressure_Pa": base["pressure_Pa"], "variant": other["sensitivity_variant"],
            "absolute_temperature_change_K": dt,
            "major_species_mole_fraction_absolute_change": dx,
            "sensitivity_gate_pass": bool(dt <= limits["absolute_temperature_change_K_max"]
                and dx <= limits["major_species_mole_fraction_absolute_change_max"])}


def make_figures(out, refs, saturation, states):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = dict(zip(refs, ["#1867b3", "#5e4fa2", "#178768", "#d6811d", "#a64051"]))
    fig, ax = plt.subplots(figsize=(8.3, 4.8), layout="constrained")
    for fuel_id in refs:
        data = [r for r in saturation if r["fuel_id"] == fuel_id and r["status"] == "ok"]
        if data:
            ax.semilogy([r["temperature_C"] for r in data], [r["saturation_pressure_bar_abs"] for r in data],
                        "o-", label=fuel_id, color=colors[fuel_id])
    ax.axhline(1.01325, color="0.5", linestyle=":", label="1 atm")
    ax.set(xlabel="Ambient temperature (deg C)", ylabel="Pure-fluid saturation pressure (bar absolute)",
           title="HEOS saturation screen; methane above critical, dodecane -20 C below triple")
    ax.legend(fontsize=8, ncols=2); ax.grid(True, alpha=.2)
    fig.savefig(out / "saturation_pressure.png", dpi=180); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8.3, 4.8), layout="constrained")
    for fuel_id in refs:
        data = [r for r in states if r["fuel_id"] == fuel_id and r["sensitivity_variant"] == "base"
                and r["basis_variant"] == "phase_correct" and r["air_temperature_K"] == 300
                and r["pressure_Pa"] == 100000]
        data.sort(key=lambda r: r["phi"])
        ax.plot([r["phi"] for r in data], [r["equilibrium_temperature_K"] for r in data],
                "o-", label=fuel_id, color=colors[fuel_id])
    ax.set(xlabel="Equivalence ratio phi", ylabel="Adiabatic equilibrium temperature (K)",
           title="Zero-reaction thermodynamic screen: fuel/air 300 K, 1 bar; no engine-performance inference")
    ax.legend(fontsize=8, ncols=2); ax.grid(True, alpha=.2)
    fig.savefig(out / "equilibrium_temperature.png", dpi=180); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8.3, 4.8), layout="constrained")
    ids = list(refs)
    xx = np.arange(len(ids)); width = .35
    ax.bar(xx - width / 2, [refs[x]["LHV_all_gas_ideal_MJ_kg"] for x in ids], width, label="All ideal gas fuel")
    ax.bar(xx + width / 2, [refs[x]["LHV_phase_correct_MJ_kg"] for x in ids], width, label="Selected inlet phase")
    ax.set(xticks=xx, xticklabels=ids, ylabel="LHV at 300 K (MJ/kg)",
           title="Common 300 K reference; pure ethanol/dodecane liquid bridge included")
    ax.legend(fontsize=8); ax.grid(axis="y", alpha=.2)
    fig.savefig(out / "calorific_phase_comparison.png", dpi=180); plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["pilot", "campaign"], required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    inp = json.loads((HERE / "inputs.json").read_text())
    gates = json.loads((HERE / "gates.json").read_text())
    out = args.output or HERE / "results" / args.mode
    if out.exists():
        raise FileExistsError(f"Refusing to overwrite existing run: {out}")
    out.mkdir(parents=True)
    started = time.perf_counter()
    receipt = {"mode": args.mode, "started_utc": datetime.now(timezone.utc).isoformat(),
               "python": sys.version, "platform": platform.platform(), "cantera_version": ct.__version__,
               "coolprop_version": CP.get_global_param_string("version"),
               "coolprop_git_revision": CP.get_global_param_string("gitrevision"),
               "numpy_version": np.__version__, "inputs_sha256": digest(HERE / "inputs.json"),
               "gates_sha256": digest(HERE / "gates.json"), "script_sha256": digest(__file__),
               "command_argv": sys.argv, "max_threads_requested": 1}
    write_json(out / "run_receipt_started.json", receipt)
    print(json.dumps({"event": "start", "out": str(out), **receipt}), flush=True)
    shutil.copy2(HERE / "inputs.json", out / "inputs_frozen_copy.json")
    shutil.copy2(HERE / "gates.json", out / "gates_frozen_copy.json")
    models = Models(inp)
    metadata = models.archive(out)
    refs, saturation, vaporization = properties(inp, models, out)
    mixture_rows = binary_vle(inp, gates, out)
    fuels = {f["id"]: f for f in inp["fuels"]}
    if args.mode == "pilot":
        p = inp["pilot"]
        axes = ([p["equivalence_ratio"]], [p["air_temperature_K"]], [p["pressure_Pa"]])
        sensitivity_axes = axes
    else:
        eq, sens = inp["equilibrium"], inp["sensitivity"]
        axes = (eq["equivalence_ratios"], eq["air_temperatures_K"], eq["pressures_Pa"])
        sensitivity_axes = (sens["equivalence_ratios"], sens["air_temperatures_K"], [sens["pressure_Pa"]])
    states, sensitivity, failures, lookup = [], [], [], {}
    attempts = 0
    with (out / "equilibrium_states.jsonl").open("w") as raw, (out / "solver_failures.jsonl").open("w") as error_log:
        def attempt(fuel, phi, ta, pressure, basis, variant="base", seed_state=None):
            nonlocal attempts
            attempts += 1
            try:
                row = solve_state(fuel, phi, ta, pressure, basis, refs, models, inp, gates, variant, seed_state)
            except Exception as exc:
                failure = {"record_type": "solver_failure", "fuel_id": fuel["id"], "phi": phi,
                    "air_temperature_K": ta, "fuel_temperature_K": inp["equilibrium"]["fuel_temperature_K"],
                    "pressure_Pa": pressure, "basis_variant": basis, "sensitivity_variant": variant,
                    "seed_source_state_id": seed_state["state_id"] if seed_state is not None else "original_reactants",
                    "exception_type": type(exc).__name__, "exception": str(exc), "traceback": traceback.format_exc()}
                failures.append({"type": "solver_failure", **failure})
                error_log.write(json.dumps(failure, allow_nan=False) + "\n"); error_log.flush()
                raw.write(json.dumps(failure, allow_nan=False) + "\n"); raw.flush()
                print(json.dumps({"event": "solver_failure", **failure}), flush=True)
                return None
            raw.write(json.dumps(row, allow_nan=False) + "\n"); raw.flush()
            states.append(row)
            if not row["numerical_gate_pass"]:
                failures.append({"type": "numerical", "state_id": row["state_id"], "checks": row["checks"]})
            return row
        for fuel, phi, ta, pressure, basis in itertools.product(inp["fuels"], *axes, inp["equilibrium"]["basis_variants"]):
            row = attempt(fuel, phi, ta, pressure, basis)
            if row is None:
                continue
            lookup[(fuel["id"], phi, ta, pressure, basis)] = row
            print(json.dumps({"event": "state", **summary_row(row)}), flush=True)
        for fuel, phi, ta, pressure, variant in itertools.product(inp["fuels"], *sensitivity_axes, inp["sensitivity"]["variants"]):
            base = lookup.get((fuel["id"], phi, ta, pressure, "phase_correct"))
            row = attempt(fuel, phi, ta, pressure, "phase_correct", variant, base)
            if row is None:
                continue
            if base is None:
                failures.append({"type": "missing_baseline_sensitivity", "state_id": row["state_id"]})
                continue
            comparison = compare(base, row, gates)
            sensitivity.append(comparison)
            if not comparison["sensitivity_gate_pass"]:
                failures.append({"type": "sensitivity", **comparison})
            print(json.dumps({"event": "sensitivity", **comparison,
                              "numerical_gate_pass": row["numerical_gate_pass"]}), flush=True)
    property_checks = []
    for fuel_id, r in refs.items():
        lo, hi = gates["numerical"]["fuel_heating_value_plausibility_MJ_kg"][fuel_id]
        property_checks.append({"fuel_id": fuel_id, "check": "phase_correct_LHV_plausibility",
                               "value": r["LHV_phase_correct_MJ_kg"], "pass": lo <= r["LHV_phase_correct_MJ_kg"] <= hi})
        if fuels[fuel_id]["initial_phase"] == "liquid":
            property_checks.append({"fuel_id": fuel_id, "check": "liquid_bridge_negative",
                                    "value": r["fuel_phase_bridge_J_kg"], "pass": r["fuel_phase_bridge_J_kg"] < 0})
    for r in saturation:
        if r["status"] == "ok":
            ok = (r["saturation_pressure_Pa_abs"] > 0 and r["saturation_latent_heat_J_kg"] > 0
                  and r["saturated_liquid_density_kg_m3"] > r["saturated_vapor_density_kg_m3"] > 0)
            property_checks.append({"fuel_id": r["fuel_id"], "temperature_K": r["temperature_K"],
                                    "check": "saturation_physical_order", "pass": ok})
    failures.extend({"type": "property", **r} for r in property_checks if not r["pass"])
    write_csv(out / "equilibrium_summary.csv", [summary_row(r) for r in states])
    write_csv(out / "sensitivity_comparison.csv", sensitivity)
    write_json(out / "property_checks.json", property_checks)
    make_figures(out, refs, saturation, states)
    receipt.update({"completed_utc": datetime.now(timezone.utc).isoformat(),
                    "wall_elapsed_s": time.perf_counter() - started,
                    "baseline_state_count": len(lookup), "sensitivity_state_count": len(sensitivity),
                    "planned_state_attempt_count": attempts,
                    "total_state_count": len(states), "failed_gate_count": len(failures),
                    "numerical_and_sensitivity_gate_pass": not failures, "failures": failures,
                    "binary_VLE_row_count": len(mixture_rows),
                    "binary_VLE_all_pass": all(r["binary_VLE_gate_pass"] for r in mixture_rows),
                    "mechanism_sources_sha256": metadata["source_files"],
                    "scope": gates["scope"]})
    write_json(out / "run_receipt.json", receipt)
    manifest = [{"path": str(p.relative_to(out)), "sha256": digest(p), "size_bytes": p.stat().st_size}
                for p in sorted(out.rglob("*")) if p.is_file()]
    write_json(out / "artifact_manifest.json", manifest)
    print(json.dumps({"event": "completed", "state_count": len(states), "wall_elapsed_s": receipt["wall_elapsed_s"],
                      "failed_gate_count": len(failures), "pass": not failures}), flush=True)
    return 0 if not failures else 2


if __name__ == "__main__":
    raise SystemExit(main())
