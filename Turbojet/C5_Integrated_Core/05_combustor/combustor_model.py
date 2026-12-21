"""C5 annular-combustor screening model. SI units; no combustor validation.

The fixed port areas determine a solved equivalent liner pressure and air split.
An independent, explicitly assumed total-pressure-loss curve supplies S5 to the
cycle. The unresolved axial pressure profile is exposed as a compatibility gate.
No spray, recirculation, flame stability, heat-transfer or life model is implied.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TREF = 298.15


def _config(config):
    if "combustor" in config:
        c = copy.deepcopy(config["combustor"])
        geometry = config.get("geometry", {}).get("combustor")
        if geometry is not None and "geometry" not in c:
            c["geometry"] = geometry
        return c
    return copy.deepcopy(config)


def _properties(config, cold=False):
    c = _config(config)
    p = c.get("properties", {})
    cpa = p.get("cp_air_J_kgK", c.get("cp_air_J_kgK", 1005.0))
    cpg = cpa if cold else p.get("cp_gas_J_kgK", c.get("cp_gas_J_kgK", 1150.0))
    r = p.get("R_J_kgK", c.get("R_J_kgK", 287.0))
    return cpa, cpg, r


def mass_flux(Pt, Tt, mach, cp=1005.0, R=287.0):
    """Ideal-gas mass flux at a plane, from total state and Mach."""
    if Pt <= 0 or Tt <= 0 or mach < 0 or cp <= R:
        raise ValueError("Nonphysical total state, Mach or gas properties")
    gamma = cp / (cp - R)
    return (Pt / math.sqrt(Tt) * math.sqrt(gamma / R) * mach *
            (1 + (gamma - 1) * mach * mach / 2) **
            (-(gamma + 1) / (2 * (gamma - 1))))


def static_from_total(mdot, Pt, Tt, area, cp=1005.0, R=287.0):
    """Select the subsonic branch; explicitly reject above-choked capacity."""
    if min(Pt, Tt, area) <= 0 or mdot < 0:
        raise ValueError("Positive area/total state and nonnegative flow required")
    capacity = area * mass_flux(Pt, Tt, 1.0, cp, R)
    if mdot > capacity * (1 + 1e-12):
        return {"admissible": False, "reason": "flow_exceeds_choked_plane_capacity",
                "capacity_kg_s": capacity, "requested_kg_s": mdot}
    low, high = 0.0, 1.0
    for _ in range(100):
        mid = (low + high) / 2
        if area * mass_flux(Pt, Tt, mid, cp, R) < mdot:
            low = mid
        else:
            high = mid
    mach = (low + high) / 2
    gamma = cp / (cp - R)
    ratio = 1 + (gamma - 1) * mach * mach / 2
    temp = Tt / ratio
    pressure = Pt / ratio ** (gamma / (gamma - 1))
    density = pressure / (R * temp)
    return {"admissible": True, "Mach": mach, "p_Pa": pressure,
            "T_K": temp, "rho_kg_m3": density,
            "velocity_m_s": mach * math.sqrt(gamma * R * temp),
            "capacity_kg_s": capacity, "area_m2": area,
            "dynamic_total_minus_static_Pa": Pt - pressure}


def orifice_flux(P_up, T_up, P_down, cp=1005.0, R=287.0):
    """Compressible ideal reservoir-to-orifice flux before empirical Cd.

    The locally recovered plenum STATIC state is treated as the transverse
    jet reservoir. Crossflow and turning are unresolved and enter uncertain Cd.
    This differs from interpreting all combustor total-pressure loss as hole dp.
    """
    if min(P_up, T_up) <= 0 or P_down < 0:
        raise ValueError("Invalid orifice pressures or temperature")
    if P_down >= P_up:
        return 0.0
    gamma = cp / (cp - R)
    crit = (2 / (gamma + 1)) ** (gamma / (gamma - 1))
    pressure_ratio = max(P_down / P_up, crit)
    square = (2 * gamma / (R * T_up * (gamma - 1)) *
              (pressure_ratio ** (2 / gamma) -
               pressure_ratio ** ((gamma + 1) / gamma)))
    return P_up * math.sqrt(max(0.0, square))


def port_table(config):
    c = _config(config)
    geometry = c["geometry"]
    rows = []
    for original in geometry["hole_rows"]:
        row = copy.deepcopy(original)
        diameter = row["diameter_m"]
        stem = row.get("blockage_diameter_m", 0.0)
        count = row["count"]
        cd = row.get("Cd", c.get("Cd_nominal", 0.65))
        if count < 1 or diameter <= stem or not 0 < cd <= 1:
            raise ValueError("Invalid hole count, diameter, blockage or Cd")
        row["geometric_open_area_m2"] = count * math.pi / 4 * (diameter ** 2 - stem ** 2)
        row["CdA_m2"] = cd * row["geometric_open_area_m2"]
        row["Cd"] = cd
        row["full_360"] = True
        rows.append(row)
    return rows


def cold_network(mdot_air, Pt4, Tt4, config):
    """Solve one common plenum and parallel fixed ports for liner pressure.

    Input flow is S4 before the declared overboard leak. Cooling air stays in
    the combustor and rejoins before S5. Local liner pressures are collapsed
    to one equivalent reservoir, not independently prescribed at each hole.
    """
    c = _config(config)
    cpa, _, r = _properties(c)
    g = c["geometry"]
    leak_fraction = c.get("seal_overboard_fraction", 0.02)
    if mdot_air <= 0 or not 0 <= leak_fraction < 1:
        raise ValueError("Positive supply flow and 0<=leak<1 required")
    area = g.get("plenum_inlet_area_m2")
    if area is None:
        area = math.pi * (g["plenum_inlet_outer_radius_m"] ** 2 -
                          g["plenum_inlet_inner_radius_m"] ** 2)
    plenum = static_from_total(mdot_air, Pt4, Tt4, area, cpa, r)
    if not plenum["admissible"]:
        return {"admissible": False, "plenum": plenum}
    rows = port_table(c)
    total_cda = sum(x["CdA_m2"] for x in rows)
    core_flow = mdot_air * (1 - leak_fraction)
    pup, tup = plenum["p_Pa"], plenum["T_K"]
    capacity = total_cda * orifice_flux(pup, tup, 0, cpa, r)
    if core_flow > capacity:
        return {"admissible": False, "reason": "ports_exceed_choked_capacity",
                "plenum": plenum, "core_request_kg_s": core_flow,
                "port_capacity_kg_s": capacity, "total_CdA_m2": total_cda}
    lower, upper = 0.0, pup
    for _ in range(110):
        pressure = (lower + upper) / 2
        if total_cda * orifice_flux(pup, tup, pressure, cpa, r) > core_flow:
            lower = pressure
        else:
            upper = pressure
    p_liner = (lower + upper) / 2
    flux = orifice_flux(pup, tup, p_liner, cpa, r)
    zones = {name: 0.0 for name in ("primary", "mixing", "dilution", "cooling")}
    for row in rows:
        row["mdot_kg_s"] = row["CdA_m2"] * flux
        row["fraction_of_S4"] = row["mdot_kg_s"] / mdot_air
        row["delta_p_static_Pa"] = pup - p_liner
        zones[row["zone"]] = zones.get(row["zone"], 0.0) + row["mdot_kg_s"]
    leak = mdot_air * leak_fraction
    zones["seal_overboard"] = leak
    ambient = c.get("ambient_pressure_Pa", 101325.0)
    leak_flux = orifice_flux(pup, tup, ambient, cpa, r)
    leak_cda = leak / leak_flux if leak_flux > 0 else None
    return {"admissible": True, "plenum": plenum, "ports": rows,
            "total_CdA_m2": total_cda,
            "equivalent_liner_static_pressure_Pa": p_liner,
            "hole_delta_p_static_Pa": pup - p_liner,
            "hole_delta_p_fraction_of_Pt4": (pup - p_liner) / Pt4,
            "port_capacity_kg_s": capacity,
            "core_air_kg_s": core_flow, "leak_mdot_kg_s": leak,
            "leak_equivalent_CdA_to_ambient_m2": leak_cda,
            "air_split": {name: {"mdot_kg_s": flow,
                                    "fraction_of_S4": flow / mdot_air}
                          for name, flow in zones.items()},
            "mass_residual_kg_s": mdot_air - sum(zones.values()),
            "assumption": "One common plenum and one equivalent liner static pressure; no resolved axial/circumferential pressure field. Cd is uncalibrated. Leak is declared, not measured or CAD-resolved."}


def assumed_total_loss(mdot_air, Pt4, Tt4, config):
    c = _config(config)
    ref = c.get("design_reference", {})
    mdot_ref = c.get("mdot_ref_kg_s", ref.get("mdot_air_kg_s", 0.20))
    pt_ref = c.get("Pt_ref_Pa", ref.get("Pt4_Pa", 220000.0))
    tt_ref = c.get("Tt_ref_K", ref.get("Tt4_K", 400.0))
    delta_ref = c.get("total_pressure_loss_fraction_ref", c.get("pressure_loss_fraction", 0.06))
    return delta_ref * (mdot_air / mdot_ref) ** 2 * (Tt4 / tt_ref) * (pt_ref / Pt4) ** 2


def evaluate(mdot_air, Pt4, Tt4, Tt5, config, cold=False):
    """Cycle API: S4 is pre-leak air; S5 is gas before NGV/turbine."""
    c = _config(config)
    cpa, cpg, r = _properties(c, cold)
    if cold and not math.isclose(Tt5, Tt4, abs_tol=1e-8):
        raise ValueError("cold=True requires Tt5=Tt4")
    leak_fraction = c.get("seal_overboard_fraction", 0.02)
    leak = mdot_air * leak_fraction
    through_air = mdot_air - leak
    eta = c.get("eta_combustion", 0.97)
    wall_fraction = c.get("heat_loss_fraction_of_released_heat_ref", 0.02)
    fuel_cfg = c.get("fuel", {})
    lhv = fuel_cfg.get("LHV_J_kg", c.get("LHV_J_kg", 43e6))
    ha, hg = cpa * (Tt4 - TREF), cpg * (Tt5 - TREF)
    if not 0 < eta <= 1 or not 0 <= wall_fraction < 1:
        raise ValueError("Invalid combustion efficiency or external heat-loss fraction")
    if cold:
        fuel = released = wall = 0.0
    else:
        denom = eta * lhv * (1 - wall_fraction) - hg
        if denom <= 0 or hg <= ha:
            raise ValueError("No positive heated combustor fuel solution")
        fuel = through_air * (hg - ha) / denom
        released = fuel * eta * lhv
        wall = wall_fraction * released
    hot_flow = through_air + fuel
    loss = assumed_total_loss(mdot_air, Pt4, Tt4, c)
    network = cold_network(mdot_air, Pt4, Tt4, c)
    pressure_admissible = 0 <= loss < 1
    pt5 = Pt4 * (1 - loss) if pressure_admissible else None
    g = c["geometry"]
    gas_area = math.pi * (g["outer_liner_inner_radius_m"] ** 2 -
                          g["inner_liner_outer_radius_m"] ** 2)
    exit_state = (static_from_total(hot_flow, pt5, Tt5, gas_area, cpg, r)
                  if pressure_admissible else
                  {"admissible": False, "reason": "total_loss_outside_0_1"})
    axial_drop = None
    if network.get("admissible") and exit_state.get("admissible"):
        axial_drop = network["equivalent_liner_static_pressure_Pa"] - exit_state["p_Pa"]
    compatibility = (network.get("admissible", False) and pressure_admissible and
                     exit_state.get("admissible", False) and axial_drop is not None and axial_drop >= 0)
    chemical_unreleased = fuel * (1 - eta) * lhv
    residual = mdot_air * ha + fuel * lhv - (hot_flow * hg + leak * ha + wall + chemical_unreleased)
    global_scale = max(1.0, abs(mdot_air * ha) + fuel * lhv)
    result = {"admissible": bool(compatibility), "operability_validated": False,
              "fuel_kg_s": fuel, "fuel_mdot_kg_s": fuel,
              "Pt5_Pa": pt5, "Tt5_K": Tt5,
              "hot_mdot_kg_s": hot_flow, "leak_mdot_kg_s": leak,
              "core_air_mdot_kg_s": through_air,
              "loss_fraction": loss,
              "loss": {"fraction": loss, "delta_Pt_Pa": Pt4 * loss,
                       "status": "uncalibrated total-pressure-loss curve, separate from solved hole static dp"},
              "air_split": network.get("air_split"), "network": network,
              "S5_static": exit_state,
              "unresolved_required_axial_static_drop_Pa": axial_drop,
              "pressure_compatibility": {"admissible": bool(compatibility),
                 "meaning": "Nonnegative residual axial pressure drop is necessary only; no axial pressure field, mixing/Rayleigh loss or measured total-loss calibration supplied."},
              "energy_balance": {"reference_temperature_K": TREF,
                 "air_in_sensible_W": mdot_air * ha,
                 "fuel_LHV_input_W": fuel * lhv,
                 "released_chemical_W": released,
                 "unreleased_chemical_W": chemical_unreleased,
                 "external_heat_loss_W": wall,
                 "gas_out_sensible_W": hot_flow * hg,
                 "leak_out_sensible_W": leak * ha,
                 "residual_W": residual, "relative_residual": residual / global_scale},
              "mass_balance": {"air_in_kg_s": mdot_air, "fuel_in_kg_s": fuel,
                 "gas_out_kg_s": hot_flow, "leak_out_kg_s": leak,
                 "residual_kg_s": mdot_air + fuel - hot_flow - leak},
              "cold": cold}
    if not cold:
        f_st = fuel_cfg.get("stoichiometric_fuel_air_ratio", 0.0684)
        primary = (network.get("air_split") or {}).get("primary", {}).get("mdot_kg_s", 0)
        result["equivalence_ratios"] = {
            "global_after_leak": fuel / through_air / f_st,
            "primary_if_all_fuel_enters_primary": fuel / primary / f_st if primary else None,
            "status": "bulk bookkeeping; not a local flame or stability prediction"}
    result["gas_volume_m3"] = gas_area * (g["x_liner_end_m"] - g["x_dome_end_m"])
    if exit_state.get("admissible"):
        result["bulk_exit_density_transit_time_s"] = result["gas_volume_m3"] * exit_state["rho_kg_m3"] / hot_flow
    result["residence_time_status"] = "Uniform exit-density volume/flow proxy; not recirculation, spray residence or chemical time."
    return result


def wall_temperature(Tgas, Tcool, hhot, hcold, eps_hot, film_eta,
                     eps_cold=0.6, Tsink=None):
    """One thin-wall steady energy balance; all coefficients are scenarios."""
    sigma = 5.670374419e-8
    Tsink = Tcool if Tsink is None else Tsink
    Taw = Tgas - film_eta * (Tgas - Tcool)
    def balance(Tw):
        qhot = hhot * (Taw - Tw) + eps_hot * sigma * (Tgas ** 4 - Tw ** 4)
        qcold = hcold * (Tw - Tcool) + eps_cold * sigma * (Tw ** 4 - Tsink ** 4)
        return qhot - qcold
    lo, hi = min(Tcool, Tsink), max(Tgas, Tcool, Tsink)
    for _ in range(100):
        mid = (lo + hi) / 2
        if balance(mid) > 0:
            lo = mid
        else:
            hi = mid
    Tw = (lo + hi) / 2
    qconv_hot = hhot * (Taw - Tw)
    qrad_hot = eps_hot * sigma * (Tgas ** 4 - Tw ** 4)
    qconv_cold = hcold * (Tw - Tcool)
    qrad_cold = eps_cold * sigma * (Tw ** 4 - Tsink ** 4)
    return {"Tgas_local_assumed_K": Tgas, "Tcool_assumed_K": Tcool,
            "h_hot_assumed_W_m2K": hhot, "h_cold_assumed_W_m2K": hcold,
            "eps_hot_effective_assumed": eps_hot,
            "film_effectiveness_assumed": film_eta,
            "Taw_assumed_K": Taw, "metal_temperature_scenario_K": Tw,
            "q_hot_conv_W_m2": qconv_hot, "q_hot_rad_W_m2": qrad_hot,
            "q_cold_conv_W_m2": qconv_cold, "q_cold_rad_W_m2": qrad_cold,
            "balance_residual_W_m2": balance(Tw),
            "status": "uncalibrated scenario, not measured/predicted C5 metal temperature or life"}


def thermal_scenarios(Tcool):
    return [wall_temperature(Tg, Tcool, hh, hc, eps, eta)
            for Tg, hh, hc, eps, eta in itertools.product(
                (1400.0, 1800.0, 2200.0), (80.0, 160.0, 320.0),
                (80.0, 160.0, 320.0), (0.1, 0.3, 0.6), (0.0, 0.3, 0.6))]


def injector_hydraulic_scenarios(result, config, tank_pressure=101325.0):
    c = _config(config)
    g = c["geometry"]
    number = g["injectors"]["count"]
    density = c.get("fuel", {}).get("density_kg_m3", 800.0)
    pc = result["network"].get("equivalent_liner_static_pressure_Pa")
    if pc is None:
        return []
    rows = []
    for capacity_gph, fuel_fraction in itertools.product((0.30, 0.50, 0.65), (0.25, 0.50, 1.0)):
        # Danfoss OD reference: 7bar, rho820kg/m3, nu3.4cSt; constant CdA assumed.
        mref = capacity_gph * 0.003785411784 * 820 / 3600
        m_each = result["fuel_kg_s"] * fuel_fraction / number
        dp = 700000 * (m_each / mref) ** 2 * 820 / density
        assumed_line_dp = 50000.0
        rows.append({"injector_count": number, "rated_USgal_h_at_7bar": capacity_gph,
                     "fuel_flow_fraction_of_evaluated_point": fuel_fraction,
                     "per_injector_kg_s": m_each,
                     "per_injector_mL_min": m_each / density * 60e6,
                     "assumed_local_chamber_static_Pa": pc,
                     "required_nozzle_delta_p_Pa": dp,
                     "required_pump_delta_p_Pa": pc + dp + assumed_line_dp - tank_pressure,
                     "line_valve_filter_loss_assumed_Pa": assumed_line_dp,
                     "SMD_um": None, "spray_angle_at_this_state_deg": None,
                     "status": "hydraulic scaling example only; constant CdA/density correction does not establish atomization, rated pressure or suitability"})
    return rows


def sensitivity_cases(mdot, Pt, Tt, Tout, config):
    c = _config(config)
    scenarios = [("reference", c)]
    for cd in (0.55, 0.75):
        cc = copy.deepcopy(c)
        for row in cc["geometry"]["hole_rows"]:
            row["Cd"] = cd
        scenarios.append(("all_Cd_" + str(cd), cc))
    for zone in ("primary", "mixing", "dilution", "cooling"):
        for cd in (0.55, 0.75):
            cc = copy.deepcopy(c)
            for row in cc["geometry"]["hole_rows"]:
                if row["zone"] == zone:
                    row["Cd"] = cd
            scenarios.append((zone + "_Cd_" + str(cd), cc))
    for key, values in (("eta_combustion", (0.92, 0.99)),
                        ("heat_loss_fraction_of_released_heat_ref", (0, 0.05)),
                        ("total_pressure_loss_fraction_ref", (0.04, 0.08)),
                        ("seal_overboard_fraction", (0, 0.04))):
        for value in values:
            cc = copy.deepcopy(c)
            cc[key] = value
            scenarios.append((key + "_" + str(value), cc))
    output = []
    for name, cc in scenarios:
        rr = evaluate(mdot, Pt, Tt, Tout, cc)
        row = {"scenario": name, "admissible": rr["admissible"],
               "fuel_kg_s": rr["fuel_kg_s"], "loss_fraction": rr["loss_fraction"],
               "hole_static_dp_Pa": rr["network"].get("hole_delta_p_static_Pa"),
               "required_axial_static_drop_Pa": rr["unresolved_required_axial_static_drop_Pa"]}
        for zone, values in (rr["air_split"] or {}).items():
            row[zone + "_fraction_S4"] = values["fraction_of_S4"]
        output.append(row)
    return output


def write_csv(path, rows):
    if not rows:
        return
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parameters", type=Path, default=ROOT.parent / "shared" / "parameters.json")
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    parser.add_argument("--state", type=Path, help="JSON with mdot_air_kg_s,Pt4_Pa,Tt4_K,Tt5_K, or S4 state")
    args = parser.parse_args()
    run_from_parameters(args.parameters, args.out, args.state)


def run_from_parameters(parameters_path, output_dir, state_path=None):
    """Read-only shared configuration consumer. Root can also call directly."""
    raw_bytes = Path(parameters_path).read_bytes()
    shared = json.loads(raw_bytes)
    state = json.loads(Path(state_path).read_text()) if state_path else shared.get("combustor_reference_state", {})
    state_provenance = "supplied_state_file" if state_path else "shared_explicit"
    if not state:
        reference = shared.get("variants", {}).get("minimal_change", {}).get("combustor", {}).get("design_reference", {})
        if reference:
            state = copy.deepcopy(reference)
            state["Tt5_K"] = shared.get("system", {}).get("exploration", {}).get("hot_TIT_bounds_K", [850, 1100])[-1]
            state_provenance = "frozen_minimal_combustor_sizing_reference_and_hot_TIT_bound_NOT_A_matched_state"
        else:
            state_provenance = "provisional_illustration_NOT_A_matched_state"
    supplied_hash = state.get("shared_input_sha256")
    if supplied_hash and supplied_hash != hashlib.sha256(raw_bytes).hexdigest():
        raise ValueError("Supplied state was generated from different shared parameters")
    mdot = state.get("mdot_air_kg_s", state.get("mdot_kg_s", 0.20))
    Pt = state.get("Pt4_Pa", state.get("Pt_Pa", 220000.0))
    Tt = state.get("Tt4_K", state.get("Tt_K", 400.0))
    Tout = state.get("Tt5_K", 1100.0)
    variants = shared.get("variants", {})
    if isinstance(variants, list):
        variants = {v.get("id", v.get("name")): v for v in variants}
    if not variants:
        variants = {"proposal": shared}
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    results = {"shared_parameters_sha256": hashlib.sha256(raw_bytes).hexdigest(),
               "reference_state": {"mdot_air_kg_s": mdot, "Pt4_Pa": Pt,
                                   "Tt4_K": Tt, "Tt5_K": Tout},
               "state_provenance": state_provenance,
               "state_record": state,
               "variants": {}}
    comparison = []
    for name, variant in variants.items():
        c = _config(variant)
        if "geometry" not in c or "hole_rows" not in c["geometry"]:
            continue
        rr = evaluate(mdot, Pt, Tt, Tout, c)
        results["variants"][name] = rr
        ports = rr["network"].get("ports", [])
        write_csv(output_dir / (name + "_port_flows.csv"), ports)
        write_csv(output_dir / (name + "_sensitivity.csv"), sensitivity_cases(mdot, Pt, Tt, Tout, c))
        write_csv(output_dir / (name + "_fuel_hydraulics.csv"), injector_hydraulic_scenarios(rr, c))
        comparison.append({"variant": name, "admissible_necessary_only": rr["admissible"],
                           "fuel_kg_s": rr["fuel_kg_s"], "Pt5_Pa": rr["Pt5_Pa"],
                           "loss_fraction_assumed": rr["loss_fraction"],
                           "hole_static_dp_Pa_solved": rr["network"].get("hole_delta_p_static_Pa"),
                           "CdA_m2": rr["network"].get("total_CdA_m2"),
                           "external_heat_loss_W_assumed": rr["energy_balance"]["external_heat_loss_W"],
                           "bulk_transit_proxy_ms": 1000 * rr.get("bulk_exit_density_transit_time_s", 0),
                           "mass_residual_kg_s": rr["mass_balance"]["residual_kg_s"],
                           "energy_residual_W": rr["energy_balance"]["residual_W"]})
    if not results["variants"]:
        raise ValueError("No variant with combustor geometry/hole_rows found in shared parameters")
    write_csv(output_dir / "common_state_comparison.csv", comparison)
    thermal = thermal_scenarios(Tt)
    write_csv(output_dir / "thermal_scenarios.csv", thermal)
    results["thermal_scenarios"] = {"count": len(thermal),
        "metal_min_K": min(v["metal_temperature_scenario_K"] for v in thermal),
        "metal_max_K": max(v["metal_temperature_scenario_K"] for v in thermal),
        "status": "Independent uncertain local heat-transfer scenarios, not measured/predicted wall temperatures or a confidence interval; net external loss is a separate energy assumption"}
    results["pattern_factor"] = {"definition": "(Tt5,max-Tt5,massmean)/(Tt5,massmean-Tt4,massmean)",
        "measured": None, "computed_from_field": None,
        "reason": "No resolved/measured circumferential and radial temperature field",
        "sensitivity": [{"PF_assumed": pf, "Tmax_K": Tout + pf * (Tout - Tt)}
                        for pf in (0.1, 0.2, 0.25, 0.4)]}
    results["spray_and_flame"] = {"SMD_measured_um": None, "evaporation_rate_constant_mm2_s": None,
        "recirculation_residence_time_s": None, "chemical_time_s": None,
        "flameholding_validated": False, "lightoff_validated": False,
        "lean_blowout_validated": False,
        "evaporation_relation_only": "tau_evap=D0^2/K; K and actual distribution at pressure/temperature/air shear must be measured; SMD alone does not bound large-drop tail"}
    (output_dir / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"out": str(output_dir), "variants": list(results["variants"]),
                      "parameters_sha256": results["shared_parameters_sha256"],
                      "state_provenance": results["state_provenance"]}, indent=2))
    return results


if __name__ == "__main__":
    main()
