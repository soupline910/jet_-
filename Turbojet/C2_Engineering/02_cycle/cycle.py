#!/usr/bin/env python3
"""0D two-gas turbojet + ideal 1D convergent nozzle feasibility screen.

All selected efficiencies, pressure ratios and TITs are assumptions, not maps.
Run: python cycle.py --output-dir .
Only the Python standard library is needed. No CFD, hardware test or rotor design.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from dataclasses import asdict, dataclass, replace
from pathlib import Path


@dataclass(frozen=True)
class Inputs:
    name: str = "A_conditional_sensitivity_not_a_design"
    compressor_pressure_ratio: float = 2.5
    compressor_tt_efficiency: float = 0.72
    turbine_tt_efficiency: float = 0.75
    turbine_inlet_total_temperature_K: float = 1100.0
    combustor_total_pressure_loss_fraction: float = 0.05
    combustor_efficiency: float = 0.97
    mechanical_efficiency: float = 0.95
    intake_total_pressure_recovery: float = 0.99
    exhaust_total_pressure_recovery: float = 0.98
    auxiliary_shaft_work_J_per_kg_air: float = 0.0
    air_cp_J_kgK: float = 1005.0
    gas_cp_J_kgK: float = 1150.0
    gas_constant_J_kgK: float = 287.0
    fuel_LHV_J_kg: float = 43e6
    enthalpy_reference_temperature_K: float = 298.15
    ambient_static_pressure_Pa: float = 101325.0
    ambient_static_temperature_K: float = 288.15


HOLD_N = 47.22975
EXAMPLE_ACCEL_N = 62.22975
LOW_DRAG_HOLD_N = 16.72425


def cycle(inp: Inputs, speed_m_s: float = 15.0) -> dict:
    """Return states and per-unit-airflow performance; no map closure implied."""
    p = inp
    assert p.compressor_pressure_ratio > 1.0
    assert all(0.0 < z <= 1.0 for z in [
        p.compressor_tt_efficiency, p.turbine_tt_efficiency,
        p.combustor_efficiency, p.mechanical_efficiency,
        p.intake_total_pressure_recovery, p.exhaust_total_pressure_recovery])
    assert 0.0 <= p.combustor_total_pressure_loss_fraction < 1.0
    assert p.auxiliary_shaft_work_J_per_kg_air >= 0.0
    cpa, cpg, r = p.air_cp_J_kgK, p.gas_cp_J_kgK, p.gas_constant_J_kgK
    ga, gg = cpa / (cpa - r), cpg / (cpg - r)
    pa, ta = p.ambient_static_pressure_Pa, p.ambient_static_temperature_K
    t2 = ta + speed_m_s ** 2 / (2.0 * cpa)
    p02 = pa * (t2 / ta) ** (ga / (ga - 1.0))
    p2 = p02 * p.intake_total_pressure_recovery
    p3 = p2 * p.compressor_pressure_ratio
    t3s = t2 * p.compressor_pressure_ratio ** ((ga - 1.0) / ga)
    t3 = t2 + (t3s - t2) / p.compressor_tt_efficiency
    wc = cpa * (t3 - t2)
    p4 = p3 * (1.0 - p.combustor_total_pressure_loss_fraction)
    t4 = p.turbine_inlet_total_temperature_K
    h3 = cpa * (t3 - p.enthalpy_reference_temperature_K)
    h4 = cpg * (t4 - p.enthalpy_reference_temperature_K)
    fuel_denominator = p.combustor_efficiency * p.fuel_LHV_J_kg - h4
    base = {
        "name": p.name, "speed_m_s": speed_m_s,
        "gamma_air": ga, "gamma_gas": gg,
        "Tt2_K": t2, "Pt2_Pa": p2, "Tt3_K": t3, "Pt3_Pa": p3,
        "Tt4_K": t4, "Pt4_Pa": p4,
        "compressor_work_J_per_kg_air": wc,
        "critical_nozzle_total_to_static_pressure_ratio": ((gg + 1.0) / 2.0) ** (gg / (gg - 1.0)),
        "map_matched": False,
    }
    if t4 <= t3 or fuel_denominator <= 0.0:
        return {**base, "cycle_feasible_0D": False, "failure": "invalid_positive_heat_addition_or_fuel_balance"}
    f = (h4 - h3) / fuel_denominator
    wt_air = (wc + p.auxiliary_shaft_work_J_per_kg_air) / p.mechanical_efficiency
    dt = wt_air / ((1.0 + f) * cpg)
    t5 = t4 - dt
    t5s = t4 - dt / p.turbine_tt_efficiency
    base.update({"fuel_air_ratio": f, "Tt5_K": t5, "Tt5s_K": t5s,
                 "turbine_work_J_per_kg_air": wt_air,
                 "turbine_work_J_per_kg_hot_gas": cpg * dt})
    if f <= 0.0 or t5s <= 0.0:
        return {**base, "cycle_feasible_0D": False, "failure": "turbine_work_exceeds_available_isentropic_enthalpy"}
    p5 = p4 * (t5s / t4) ** (gg / (gg - 1.0))
    p7 = p5 * p.exhaust_total_pressure_recovery
    base.update({"Pt5_Pa": p5, "Pt7_Pa": p7,
                 "nozzle_total_to_ambient_pressure_ratio": p7 / pa,
                 "turbine_total_expansion_ratio": p4 / p5})
    if p7 <= pa:
        return {**base, "cycle_feasible_0D": False, "failure": "no_positive_forward_discharge_pressure_to_ambient"}
    critical = base["critical_nozzle_total_to_static_pressure_ratio"]
    choked = p7 / pa >= critical
    pe = p7 / critical if choked else pa
    # expm1 preserves the tiny enthalpy head at the discharge-pressure root.
    # Direct subtraction t5 - t5*(pe/p7)**k can round to zero there.
    nozzle_temperature_drop = -t5 * math.expm1(((gg - 1.0) / gg) * math.log(pe / p7))
    te = t5 - nozzle_temperature_drop
    ve = math.sqrt(2.0 * cpg * nozzle_temperature_drop)
    rhoe = pe / (r * te)
    mass_flux = rhoe * ve
    area_per_airflow = (1.0 + f) / mass_flux
    momentum = (1.0 + f) * ve
    pressure = (pe - pa) * area_per_airflow
    specific = momentum + pressure - speed_m_s
    base.update({
        "cycle_feasible_0D": specific > 0.0,
        "failure": "" if specific > 0.0 else "nonpositive_net_specific_thrust",
        "nozzle_choked": choked, "exit_Mach": ve / math.sqrt(gg * r * te),
        "exit_static_pressure_Pa": pe, "exit_static_temperature_K": te,
        "exit_velocity_m_s": ve, "exit_density_kg_m3": rhoe,
        "hot_gas_nozzle_mass_flux_kg_m2s": mass_flux,
        "nozzle_area_per_airflow_m2_per_kg_s": area_per_airflow,
        "specific_gross_momentum_N_per_kg_s_air": momentum,
        "specific_pressure_thrust_N_per_kg_s_air": pressure,
        "specific_ram_drag_N_per_kg_s_air": speed_m_s,
        "specific_net_thrust_N_per_kg_s_air": specific,
    })
    # Meaningful conservation checks, independent of the headline rounding.
    e_res = h3 + f * p.combustor_efficiency * p.fuel_LHV_J_kg - (1.0 + f) * h4
    w_res = p.mechanical_efficiency * (1.0 + f) * cpg * (t4 - t5) - wc - p.auxiliary_shaft_work_J_per_kg_air
    m_res = rhoe * ve * area_per_airflow - (1.0 + f)
    if choked:
        assert math.isclose(base["exit_Mach"], 1.0, rel_tol=1e-11)
    else:
        assert pe == pa
        assert pressure == 0.0
    assert abs(e_res) < 1e-6 and abs(w_res) < 1e-6 and abs(m_res) < 1e-10
    base["conservation_residuals"] = {"combustor_J_per_kg_air": e_res,
                                         "shaft_J_per_kg_air": w_res,
                                         "mass_kg_per_kg_air": m_res}
    return base


def size_point(inp: Inputs, target_N: float, speed_m_s: float = 15.0) -> dict:
    s = cycle(inp, speed_m_s)
    d = {**s, "target_net_thrust_N": target_N}
    if not s["cycle_feasible_0D"]:
        return d
    mdot = target_N / s["specific_net_thrust_N_per_kg_s_air"]
    f = s["fuel_air_ratio"]
    ae = mdot * s["nozzle_area_per_airflow_m2_per_kg_s"]
    grossmom = mdot * s["specific_gross_momentum_N_per_kg_s_air"]
    pressure = mdot * s["specific_pressure_thrust_N_per_kg_s_air"]
    mfuel = mdot * f
    d.update({
        "air_mass_flow_kg_s": mdot, "hot_gas_mass_flow_kg_s": mdot * (1.0 + f),
        "fuel_mass_flow_kg_s": mfuel, "fuel_mass_600s_kg": mfuel * 600.0,
        "fuel_volume_600s_L_at_assumed_800kg_m3": mfuel * 600.0 / 0.8,
        "maximum_nonfuel_mass_kg_if_total_30kg": 30.0 - mfuel * 600.0,
        "compressor_power_W": mdot * s["compressor_work_J_per_kg_air"],
        "turbine_gas_power_W": mdot * s["turbine_work_J_per_kg_air"],
        "auxiliary_shaft_power_W": mdot * inp.auxiliary_shaft_work_J_per_kg_air,
        "fuel_LHV_power_W": mfuel * inp.fuel_LHV_J_kg,
        "useful_cart_power_W": target_N * speed_m_s,
        "cart_power_over_fuel_LHV_power": target_N * speed_m_s / (mfuel * inp.fuel_LHV_J_kg),
        "nozzle_exit_area_m2": ae,
        "nozzle_equivalent_round_diameter_mm": math.sqrt(4.0 * ae / math.pi) * 1000.0,
        "gross_momentum_thrust_N": grossmom,
        "pressure_thrust_N": pressure, "ram_drag_N": mdot * speed_m_s,
        "net_thrust_N": grossmom + pressure - mdot * speed_m_s,
        "TSFC_kg_N_h": mfuel / target_N * 3600.0,
    })
    # Same nozzle, PR, efficiencies and TIT; mdot follows 1D nozzle continuity.
    # This is a map-free static surrogate, not a measured off-design engine curve.
    static = cycle(inp, 0.0)
    if static["cycle_feasible_0D"]:
        m0 = ae * static["hot_gas_nozzle_mass_flux_kg_m2s"] / (1.0 + static["fuel_air_ratio"])
        d["static_surrogate_fixed_nozzle_assumed_fixed_PR_eta_TIT"] = {
            "not_a_map_matched_prediction": True, "air_mass_flow_kg_s": m0,
            "static_thrust_N": m0 * static["specific_net_thrust_N_per_kg_s_air"],
            "pressure_thrust_N": m0 * static["specific_pressure_thrust_N_per_kg_s_air"],
            "same_nozzle_exit_area_m2": ae,
        }
    else:
        d["static_surrogate_fixed_nozzle_assumed_fixed_PR_eta_TIT"] = {"cycle_feasible_0D": False}
    assert math.isclose(d["net_thrust_N"], target_N, rel_tol=1e-12)
    return d


def minimum_tit_for_discharge(inp: Inputs, lower=300.0, upper=5000.0) -> float | None:
    """Root Pt7/Pa=1 (necessary condition only, zero positive thrust at root)."""
    def above(temp):
        s = cycle(replace(inp, turbine_inlet_total_temperature_K=temp), 15.0)
        return s.get("nozzle_total_to_ambient_pressure_ratio", 0.0) > 1.0
    if not above(upper):
        return None
    for _ in range(80):
        mid = 0.5 * (lower + upper)
        if above(mid):
            upper = mid
        else:
            lower = mid
    return upper


def flatten(row: dict) -> dict:
    return {k: v for k, v in row.items() if not isinstance(v, (dict, list))}


def write_csv(path: Path, rows: list[dict]):
    flat = [flatten(r) for r in rows]
    keys = list(dict.fromkeys(k for r in flat for k in r))
    with path.open("w", newline="", encoding="utf-8") as h:
        writer = csv.DictWriter(h, fieldnames=keys)
        writer.writeheader()
        writer.writerows(flat)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    args = ap.parse_args()
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    a = Inputs()
    cases = [
        a,
        replace(a, name="B_lower_efficiency_larger_TIT", compressor_tt_efficiency=.65,
                turbine_tt_efficiency=.70, turbine_inlet_total_temperature_K=1200.0,
                combustor_total_pressure_loss_fraction=.08),
        replace(a, name="C_near_discharge_boundary", compressor_tt_efficiency=.60,
                turbine_tt_efficiency=.65, combustor_total_pressure_loss_fraction=.08),
        replace(a, name="D_low_efficiency_no_forward_discharge", compressor_tt_efficiency=.45,
                turbine_tt_efficiency=.50, combustor_total_pressure_loss_fraction=.12),
        replace(a, name="E_high_PR_choked_hot_assumption_not_material_qualified", compressor_pressure_ratio=4.0,
                compressor_tt_efficiency=.75, turbine_tt_efficiency=.80,
                turbine_inlet_total_temperature_K=1400.0),
        replace(a, name="F_lower_PR_assumption", compressor_pressure_ratio=1.5,
                compressor_tt_efficiency=.65, turbine_tt_efficiency=.70,
                turbine_inlet_total_temperature_K=1000.0),
        replace(a, name="G_same_A_low_TIT", turbine_inlet_total_temperature_K=850.0),
        replace(a, name="H_same_A_auxiliary_1kJ_kg_air", auxiliary_shaft_work_J_per_kg_air=1000.0),
    ]
    sized = []
    bycase = []
    for p in cases:
        rows = [size_point(p, force) for force in [HOLD_N, EXAMPLE_ACCEL_N, LOW_DRAG_HOLD_N]]
        sized.extend(rows)
        bycase.append({"inputs": asdict(p), "necessary_TIT_for_positive_discharge_K": minimum_tit_for_discharge(p),
                       "points": rows})
    grid = []
    for pr in [1.3, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]:
        for ec in [.35, .45, .55, .65, .75]:
            for et in [.45, .55, .65, .75, .80]:
                for tit in [850.0, 1000.0, 1100.0, 1200.0, 1300.0]:
                    for loss in [.03, .05, .10, .15]:
                        p = replace(a, name="unvalidated_parameter_grid", compressor_pressure_ratio=pr,
                                    compressor_tt_efficiency=ec, turbine_tt_efficiency=et,
                                    turbine_inlet_total_temperature_K=tit,
                                    combustor_total_pressure_loss_fraction=loss)
                        row = size_point(p, HOLD_N)
                        row.update({"PR_input": pr, "eta_c_input": ec, "eta_t_input": et,
                                    "TIT_input_K": tit, "burner_pressure_loss_input": loss})
                        grid.append(row)
    feasible = [x for x in grid if x["cycle_feasible_0D"]]
    grid_summary = {
        "total_parameter_combinations": len(grid),
        "0D_positive_discharge_and_thrust_combinations": len(feasible),
        "physically_proven_designs": 0,
        "minimum_assumed_fuel_600s_kg": min(x["fuel_mass_600s_kg"] for x in feasible),
        "maximum_assumed_fuel_600s_kg": max(x["fuel_mass_600s_kg"] for x in feasible),
        "warning": "not probabilities or an attainable design envelope; independently chosen inputs lack maps",
    }
    # One-variable sensitivities hold all remaining A assumptions fixed.
    sensitivities = []
    axes = {
        "compressor_tt_efficiency": [.35, .45, .55, .60, .65, .70, .72, .75, .80],
        "turbine_tt_efficiency": [.45, .50, .55, .60, .65, .70, .75, .80],
        "turbine_inlet_total_temperature_K": [800., 850., 900., 1000., 1100., 1200., 1300.],
        "compressor_pressure_ratio": [1.3, 1.5, 2.0, 2.5, 3., 3.5, 4.],
        "combustor_total_pressure_loss_fraction": [0., .03, .05, .08, .10, .15, .20],
        "gas_cp_J_kgK": [1050., 1100., 1150., 1200., 1250.],
        "auxiliary_shaft_work_J_per_kg_air": [0., 500., 1000., 2000., 5000.],
    }
    for axis, values in axes.items():
        for v in values:
            row = size_point(replace(a, **{axis: v}), HOLD_N)
            row.update({"sensitivity_input": axis, "sensitivity_value": v})
            sensitivities.append(row)
    result = {
        "scope": "0D/1D feasibility screen only; all component operating points are unvalidated assumptions",
        "created_utc_date": "2026-10-20",
        "input_status": "No compressor/turbine maps, RPM, geometry-specific losses or hardware tests supplied",
        "loads": {"hold_15m_s_N": HOLD_N,
                  "example_only_30s_uniform_acceleration_at_15m_s_N": EXAMPLE_ACCEL_N,
                  "low_drag_example_hold_N": LOW_DRAG_HOLD_N},
        "case_sizing_warning": "hold and acceleration rows at equal PR/eta/TIT size different nozzle/flow designs, not throttle points of one established engine",
        "cases": bycase, "grid_summary": grid_summary,
        "startup": "steady self-sustaining core is not a self-starting engine; start energy and onboard auxiliaries are not validated",
        "fuel_mass_exclusions": ["acceleration unless separately stated", "starting", "taxi/idle", "unusable tank fuel", "reserve", "separate lubricating oil"],
    }
    (out / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "conditional_case_A.json").write_text(json.dumps(bycase[0], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(out / "cases.csv", sized)
    write_csv(out / "sensitivity.csv", sensitivities)
    write_csv(out / "parameter_grid.csv", grid)
    # Cross-check force input and both nozzle branches, and a deliberately invalid cycle.
    assert math.isclose(.02 * 30 * 9.81 + .5 * 1.225 * .30 * 15 ** 2, HOLD_N, abs_tol=1e-12)
    assert any(x.get("nozzle_choked", False) for x in sized)
    assert any(x.get("nozzle_choked") is False for x in sized)
    assert not bycase[3]["points"][0]["cycle_feasible_0D"]
    assert all(abs(x["net_thrust_N"] - x["target_net_thrust_N"]) < 1e-9 for x in feasible)
    print(json.dumps({"cases_written": len(cases), "sized_rows": len(sized), "grid": grid_summary,
                      "A_hold": {k: bycase[0]["points"][0][k] for k in ["air_mass_flow_kg_s", "fuel_mass_600s_kg", "compressor_power_W", "nozzle_exit_area_m2", "nozzle_choked"]},
                      "verification": "conservation, load arithmetic, both nozzle branches and failed cycle checks passed"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
