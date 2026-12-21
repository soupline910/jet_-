#!/usr/bin/env python3
"""Rebuild C thermal ledgers and saved profiles without importing C functions.

The primary model uses backward-Euler step powers evaluated with midpoint
boundary conditions. Its discrete energy integral is therefore a right endpoint
sum, not a continuous-time Simpson/trapezoid integral across the on/off event.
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
C = ROOT/"03_thermal_interface"
STEFAN_BOLTZMANN = 5.670374419e-8


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def json_scalar(value):
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"Unsupported JSON value type: {type(value).__name__}")


def table_value(x, knots, values):
    if x <= knots[0]:
        return values[0]
    for j in range(1, len(knots)):
        if x <= knots[j]:
            weight = (x-knots[j-1])/(knots[j]-knots[j-1])
            return values[j-1]+weight*(values[j]-values[j-1])
    return values[-1]


def profile_terms(T, width, x, p, t, dt):
    """Direct physical sums, junction balance, and sequential heat exchanger."""
    metal = T[:-1]
    block = float(T[-1])
    annulus_area = math.pi*(p["OD_m"]**2-p["ID_m"]**2)/4
    exterior_area = math.pi*p["OD_m"]*width
    if p["endface_hot_transfer"]:
        exterior_area[-1] += annulus_area
    exposed = x >= p["cold_length_m"]
    sample_boundary_t = t-dt/2
    flowing = sample_boundary_t <= p["on_s"]
    decay = 1. if flowing else math.exp(-(sample_boundary_t-p["on_s"])/p["cooling_tau_s"])
    ambient = p["ambient_K"]
    radiator = ambient+(p["radiating_wall_K"]-ambient)*decay
    mount_wall = ambient+(p["mount_wall_K"]-ambient)*decay
    conv_terms, rad_terms = [], []
    for j, temperature in enumerate(metal):
        h = (p["h_hot_W_m2K"] if flowing else p["h_hot_off_W_m2K"]) if exposed[j] else p["h_cold_W_m2K"]
        fluid_temperature = p["hot_gas_K"] if flowing and exposed[j] else ambient
        conv_terms.append(h*exterior_area[j]*(fluid_temperature-temperature))
        view = 1. if exposed[j] else p["cold_hot_view_factor"]
        rad_terms.append(p["emissivity_tube"]*STEFAN_BOLTZMANN*exterior_area[j]
            *(view*(radiator**4-temperature**4)+(1-view)*(ambient**4-temperature**4)))
    conv_terms.append(p["block_h_W_m2K"]*p["block_area_m2"]*(ambient-block))
    rad_terms.append(p["block_emissivity"]*STEFAN_BOLTZMANN*p["block_area_m2"]
        *(p["block_hot_view_factor"]*(radiator**4-block**4)+(1-p["block_hot_view_factor"])*(ambient**4-block**4)))
    conductivity = [p["k_constant_W_mK"] if p["k_mode"] == "constant" else
        table_value(float(temperature), p["k_table_K"], p["k_table_W_mK"]) for temperature in metal]
    last_cold = max(j for j, hot in enumerate(exposed) if not hot)
    next_hot = last_cold+1
    g_left = 2*conductivity[last_cold]*annulus_area/width[last_cold]
    g_right = 2*conductivity[next_hot]*annulus_area/width[next_hot]
    g_wall = p["shell_contact_W_K"]
    junction = (g_left*metal[last_cold]+g_right*metal[next_hot]+g_wall*mount_wall)/(g_left+g_right+g_wall)
    mount = g_wall*(mount_wall-junction)
    sensible = math.fsum(float(w)*(float(temperature)-p["initial_K"])
        for w, temperature in zip(width, metal))*p["rho_metal_kg_m3"]*p["cp_metal_J_kgK"]*annulus_area
    sensible += p["block_capacity_J_K"]*(block-p["initial_K"])
    fuel_terms = []
    outlet = None
    if flowing and p["mass_flow_kg_s"] > 0:
        heat_rate_capacity = p["mass_flow_kg_s"]*p["fuel_cp_J_kgK"]
        fluid = p["inlet_fuel_K"]
        new_fluid = block+(fluid-block)*math.exp(-p["block_internal_UA_W_K"]/heat_rate_capacity)
        fuel_terms.append(heat_rate_capacity*(new_fluid-fluid))
        fluid = new_fluid
        for w, temperature in zip(width, metal):
            new_fluid = float(temperature)+(fluid-float(temperature))*math.exp(-p["h_internal_W_m2K"]*math.pi*p["ID_m"]*float(w)/heat_rate_capacity)
            fuel_terms.append(heat_rate_capacity*(new_fluid-fluid))
            fluid = new_fluid
        outlet = fluid
    return {"conv_W": math.fsum(conv_terms), "rad_W": math.fsum(rad_terms),
        "mount_W": float(mount), "fuel_W": math.fsum(fuel_terms), "fuel_out_K": outlet,
        "sensible_J": sensible, "absolute_exchange_W": math.fsum(map(abs, conv_terms+rad_terms+fuel_terms))+abs(mount)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="results_campaign_r2")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    start = time.monotonic()
    stage = C/args.stage
    out = Path(args.out).resolve()
    if out.exists() or HERE not in out.parents:
        raise ValueError("Output must be new and inside 06_independent")
    data = load(C/"inputs.json")
    receipt = load(stage/"run_receipt.json")
    results = load(stage/"results.json")
    if receipt["state"] not in ["PASS_NUMERIC_CONDITIONAL", "FAIL_NUMERIC"]:
        raise ValueError("A completed full thermal campaign is required")
    summaries = results["conditional_summary"]+results["convergence"]["computed_runs"]
    paths = [Path(__file__), HERE/"gates.json", C/"inputs.json", C/"thermal_fv.py", C/"PLAN_INPUTS_GATES_KO.md",
        stage/"run_receipt.json", stage/"results.json", stage/"summary.csv"]
    for summary in summaries:
        paths += [stage/"raw"/(summary["id"]+".csv"), stage/"raw"/(summary["id"]+"_profiles.npz")]
    hashes = {str(p.relative_to(ROOT)): sha(p) for p in paths}
    checks = [
        {"id": "F01:C_code_matches_receipt", "pass": sha(C/"thermal_fv.py") == receipt["code_sha256"]},
        {"id": "F01:C_input_matches_receipt", "pass": sha(C/"inputs.json") == receipt["input_sha256"]},
        {"id": "F01:C_gate_contract_matches_receipt", "pass": sha(C/"PLAN_INPUTS_GATES_KO.md") == receipt["gate_contract_sha256"]},
        {"id": "F07:all_primary_cases_present", "pass": len(results["conditional_summary"]) == len(data["cases"])},
        {"id": "F07:primary_predeclared_numeric_gates", "pass": results["all_predeclared_numeric_gates_pass"] is True},
        {"id": "F07:actual_hot_assembly_stays_unqualified", "pass": results["actual_hot_assembly"] == "UNQUALIFIED" and results["actual_input_status"] == "MISSING_INPUT"},
    ]
    gate = data["gates"]
    rows = []
    for summary in summaries:
        cid = summary["id"]
        base = max((case for case in data["cases"] if cid == case["id"] or cid.startswith(case["id"]+"_")), key=lambda c: len(c["id"]))
        p = {**data["defaults"], **base}
        with (stage/"raw"/(cid+".csv")).open() as stream:
            raw = [{name: None if value == "" else float(value) for name, value in row.items()} for row in csv.DictReader(stream)]
        series = {name: np.array([row[name] for row in raw], dtype=float) for name in raw[0]}
        t = series["time_s"]
        dt = np.diff(np.r_[0., t])
        power = series["external_convection_W"]+series["external_radiation_W"]+series["mount_heat_W"]-series["fuel_heat_W"]
        exchange = abs(series["external_convection_W"])+abs(series["external_radiation_W"])+abs(series["mount_heat_W"])+abs(series["fuel_heat_W"])
        cumulative = np.cumsum(power*dt)
        stored = series["stored_sensible_change_J"]
        scale = max(1., float(np.sum(exchange*dt)))
        step_scale = np.maximum(1., exchange*dt)
        step_residual = np.diff(np.r_[0., stored])-power*dt
        integral_error = float(np.max(abs(stored-cumulative))/scale)
        step_error = float(np.max(abs(step_residual)/step_scale))
        ledger_error = float(np.max(abs(cumulative-series["net_integral_J"]))/scale)
        conv_rad_error = float(np.max(abs(series["external_net_W"]-series["external_convection_W"]-series["external_radiation_W"])*dt)/scale)
        qfuel_mask = np.isfinite(series["fuel_out_K_or_blank"])
        qbulk = p["mass_flow_kg_s"]*p["fuel_cp_J_kgK"]*(series["fuel_out_K_or_blank"][qfuel_mask]-p["inlet_fuel_K"])
        gas_error = float(np.max(abs(qbulk-series["fuel_heat_W"][qfuel_mask])/np.maximum(1., abs(qbulk)))) if np.any(qfuel_mask) else 0.
        profile_rows = []
        with np.load(stage/"raw"/(cid+"_profiles.npz"), allow_pickle=False) as archive:
            width, x = archive["cell_width_m"], archive["x_m"]
            geometry_error = abs(float(sum(width))-(p["cold_length_m"]+p["exposed_length_m"]))/sum(width)
            for label in archive.files:
                if not label.startswith("t"):
                    continue
                tp = float(label[1:])
                index = int(np.argmin(abs(t-tp)))
                if abs(t[index]-tp)>1e-8:
                    raise ValueError("Profile does not match a raw step")
                T = archive[label]
                rebuilt = profile_terms(T, width, x, p, tp, float(dt[index]))
                absolute_power_scale = max(1., rebuilt["absolute_exchange_W"])
                power_errors = {
                    "conv": abs(rebuilt["conv_W"]-series["external_convection_W"][index])/absolute_power_scale,
                    "rad": abs(rebuilt["rad_W"]-series["external_radiation_W"][index])/absolute_power_scale,
                    "mount": abs(rebuilt["mount_W"]-series["mount_heat_W"][index])/absolute_power_scale,
                    "fuel": abs(rebuilt["fuel_W"]-series["fuel_heat_W"][index])/max(1., abs(rebuilt["fuel_W"]))}
                sensible_error = abs(rebuilt["sensible_J"]-stored[index])/max(1., abs(rebuilt["sensible_J"]))
                outlet_error = None if rebuilt["fuel_out_K"] is None else abs(rebuilt["fuel_out_K"]-series["fuel_out_K_or_blank"][index])
                profile_rows.append({"time_s": tp, "rebuilt": rebuilt,
                    "power_relative_errors": power_errors, "sensible_relative_error": sensible_error,
                    "fuel_out_error_K": outlet_error,
                    "pass": max(power_errors.values()) <= gate["gas_energy_relative"] and sensible_error <= gate["energy_relative"]
                        and (outlet_error is None or outlet_error <= gate["internal_NTU_K"])})
        applicable_gates = {
            "backward_Euler_cumulative_energy": integral_error <= gate["energy_relative"],
            "backward_Euler_step_energy": step_error <= gate["energy_step_relative"],
            "raw_integral_reconstruction": ledger_error <= gate["energy_relative"],
            "external_convection_plus_radiation": conv_rad_error <= gate["energy_relative"],
            "fuel_sensible_enthalpy": gas_error <= gate["gas_energy_relative"],
            "profile_flux_and_sensible_energy": bool(profile_rows) and all(row["pass"] for row in profile_rows),
            "profile_geometry": geometry_error <= load(HERE/"gates.json")["gates"]["geometric_volume_relative_difference"],
            "all_accepted_steps_saved": len(raw) == summary["accepted_steps"],
            "conditional_screen_classification": bool(summary["conditional_cold_metal_screen"]) == (max(p["initial_K"], max(series["block_metal_K"])) <= p["screen_cold_metal_K"]),
            "actual_hot_rating_stays_unqualified": summary["hot_assembly_rating"] == "UNQUALIFIED" and summary["screen_is_component_rating"] is False,
        }
        row = {"case": cid, "accepted_steps": len(raw), "cumulative_energy_relative": integral_error,
            "step_energy_relative": step_error, "integral_ledger_difference_relative": ledger_error,
            "external_component_difference_relative": conv_rad_error, "gas_enthalpy_relative": gas_error,
            "dynamic_scale_J": scale, "dynamic_scale_scope": "sum of absolute exported net convection/radiation/mount/fuel rates; no absolute internal-energy reservoir",
            "end_storage_J": float(stored[-1]), "independent_net_integral_J": float(cumulative[-1]),
            "conditional_cold_metal_screen": bool(summary["conditional_cold_metal_screen"]),
            "profiles": profile_rows, "checks": applicable_gates, "pass": all(applicable_gates.values())}
        rows.append(row)
        checks += [{"id": "F07:"+cid+":"+name, "pass": bool(ok)} for name, ok in applicable_gates.items()]
    checks.append({"id": "F01:C_audit_input_unchanged", "pass": all(sha(ROOT/path)==h for path, h in hashes.items())})
    failures = [check["id"] for check in checks if not check["pass"]]
    result = {"schema": "C10-independent-thermal-ledger-v1", "utc": datetime.now(timezone.utc).isoformat(),
        "stage": args.stage, "implementation_sha256": sha(__file__), "input_hashes": hashes,
        "primary_functions_imported": False, "method": "Backward-Euler raw step-power sum; independent annular sensible capacity; direct convection and absolute-K radiation; wall-junction balance; sequential NTU recursion",
        "cases": rows, "checks": checks, "failed_checks": failures, "all_checks_pass": not failures,
        "numerical_status": "PASS" if not failures else "FAIL", "execution_status": "RUN_COMPLETED",
        "primary_cases": len(results["conditional_summary"]), "refinement_and_horizon_cases": len(results["convergence"]["computed_runs"]),
        "conditional_screen_primary_pass_count": sum(bool(s["conditional_cold_metal_screen"]) for s in results["conditional_summary"]),
        "conditional_screen_primary_fail_count": sum(not bool(s["conditional_cold_metal_screen"]) for s in results["conditional_summary"]),
        "model_status": "SHARED_1D_CONSTANT_CAPACITY_METAL_AND_PRESCRIBED_POSITIVE_FLOW_NTU_MODEL; no B/C feedback or reverse hot-gas physics",
        "experimental_status": "NOT_RUN", "actual_engine_validated": False,
        "limitations": ["Only saved end/on profiles permit full independent spatial flux reconstruction; intervening states are not stored",
            "Shared k/cp/emissivity/film coefficients/geometries/boundary conditions remain model assumptions",
            "50C cold-metal screen is a design threshold, not an exact component or assembly temperature rating",
            "Passing numerical conservation does not establish real peak temperatures or hot hardware release"],
        "elapsed_wall_s": time.monotonic()-start}
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False, default=json_scalar)+"\n")
    print(json.dumps({"out": str(out), "cases": len(rows), "failed_checks": len(failures),
        "max_energy_relative": max(r["cumulative_energy_relative"] for r in rows),
        "max_step_energy_relative": max(r["step_energy_relative"] for r in rows),
        "numeric_status": result["numerical_status"], "wall_s": result["elapsed_wall_s"]}))
    return 0 if not failures else 2


if __name__ == "__main__":
    raise SystemExit(main())
