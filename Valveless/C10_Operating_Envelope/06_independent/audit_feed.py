#!/usr/bin/env python3
"""Independent raw-ledger audit of B. Never imports a primary module.

Time integration uses composite Boole quadrature, rather than B's Simpson call.
Snapshots are rebuilt by summing physical line cells and momentum segments.
This checks the declared propane acoustic model, not an actual engine.
"""
import argparse
import hashlib
import json
import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
B = ROOT / "02_feed_transient"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def json_scalar(value):
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"Unsupported JSON value type: {type(value).__name__}")


def boole(t, y):
    """Integrate uniform, four-interval panels using degree-five Newton-Cotes."""
    t, y = np.asarray(t), np.asarray(y)
    if len(t) < 5 or (len(t)-1) % 4:
        raise ValueError("Raw series must contain complete four-interval panels")
    h = (t[-1]-t[0])/(len(t)-1)
    if np.max(abs(np.diff(t)-h)) > max(1e-14, abs(h)*1e-7):
        raise ValueError("Nonuniform time samples")
    panels = np.stack([y[i:-1:4] for i in range(4)] + [y[4::4]])
    return (2*h/45)*np.tensordot(np.array([7., 32., 12., 32., 7.]), panels, axes=1).sum(axis=0)


def meter_from_expansion(p_left, p_right, gas, model):
    """Mass flux from an isentropic throat state and velocity energy balance."""
    donor, receiver = np.maximum(p_left, p_right), np.minimum(p_left, p_right)
    gamma, R, T = gas["gamma"], gas["R"], gas["T"]
    ratio_critical = (2/(gamma+1))**(gamma/(gamma-1))
    throat_p = np.maximum(receiver, donor*ratio_critical)
    throat_T = T*(throat_p/donor)**((gamma-1)/gamma)
    heat_capacity = gamma*R/(gamma-1)
    velocity = np.sqrt(np.maximum(0., 2*heat_capacity*(T-throat_T)))
    area = np.interp(donor, model["all14_p0_knots_Pa_abs"], model["all14_CdA_knots_m2"])
    return np.sign(p_left-p_right)*area*throat_p/(R*throat_T)*velocity


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="results_campaign_r2")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    started = time.monotonic()
    stage = B/args.stage
    out = Path(args.out).resolve()
    if out.exists() or HERE not in out.parents:
        raise ValueError("Output must be a new path inside 06_independent")
    manifest = load(stage/"manifest.json")
    if manifest.get("phase") != "campaign":
        raise ValueError("Full completed campaign required")
    inp = load(stage/"frozen_inputs.json")
    gates = load(stage/"frozen_gates.json")
    fg = load(HERE/"gates.json")["gates"]
    gas = load(stage/"properties.json")
    model_path = (B/inp["catalog_model_source"]).resolve()
    models = {m["sku"]: m for m in load(model_path)}
    paths = [Path(__file__), HERE/"gates.json", stage/"manifest.json", stage/"checks.json",
             stage/"frozen_inputs.json", stage/"frozen_gates.json", stage/"properties.json", model_path]
    raw_paths = sorted(stage.rglob("raw_scalars.npz"))
    for raw in raw_paths:
        paths += [raw, raw.parent/"metadata.json", raw.parent/"summary.json", raw.parent/"state_snapshots.npz"]
    hashes = {os.path.relpath(p, ROOT): sha(p) for p in paths}
    checks = []
    for p, expected in load(stage/"source_hashes.json").items():
        checks.append({"id": "F01:B_source_hash:"+p, "pass": sha(p) == expected})
    polynomial_error = max(abs(boole(np.linspace(0, 1, 17), np.linspace(0, 1, 17)**i)-1/(i+1)) for i in range(6))
    checks.append({"id": "F06:Boole_polynomials_degree0_to5", "pass": polynomial_error < 1e-14})
    count_ok = len(raw_paths) == manifest["case_count"]+manifest["refinement_count"]
    checks.append({"id": "F06:all_main_and_refinement_raw_cases", "pass": count_ok})
    c2 = gas["gamma"]*gas["R"]*gas["T"]
    h0 = c2/(gas["gamma"]-1)
    rows = []
    for raw_path in raw_paths:
        case_dir = raw_path.parent
        metadata = load(case_dir/"metadata.json")
        summary = load(case_dir/"summary.json")
        with np.load(raw_path, allow_pickle=False) as archive:
            data, fields = archive["data"], archive["fields"].tolist()
        col = {name: data[:, i] for i, name in enumerate(fields)}
        t = col["t_s"]
        duration = t[-1]-t[0]
        q0 = metadata["equilibrium"]["q0_kg_s"]
        mscale = max(q0*duration, 1e-20)
        port_mass = boole(t, col["qsource_kg_s"]-col["qtip_kg_s"])
        delta_m = col["delta_m_kg"][-1]-col["delta_m_kg"][0]
        mass_error = abs(delta_m-port_mass)/mscale
        delta_U = col["delta_U_linear_J"][-1]-col["delta_U_linear_J"][0]
        enthalpy_error = abs(delta_U-h0*port_mass)/(h0*mscale)
        enthalpy_state_error = np.max(abs(col["delta_U_linear_J"]-h0*col["delta_m_kg"]))/max(h0*mscale, 1e-20)
        # Rebuild boundary work from pressures and signed displacement flow.
        remote = metadata["case"]["layout"] == "cold_remote"
        eq = metadata["equilibrium"]
        rho_up = eq["source_Pa_abs"]/(gas["R"]*gas["T"])
        rho_dn = eq["chamber_mean_Pa_abs"]/(gas["R"]*gas["T"])
        boundary_pressure = col["pb_Pa_abs"]-inp["ambient_p_Pa_abs"]
        chamber_work = -boundary_pressure*(col["qtip_kg_s"]-q0)/rho_dn
        meter_work = (col["qmeter_kg_s"]-q0)*((col["meter_p_up_Pa_abs"]-eq["meter_up_Pa_abs"])/rho_up
            -(col["meter_p_down_Pa_abs"]-eq["meter_down_Pa_abs"])/rho_dn)
        source_work = np.zeros_like(t)  # Ideal fixed pressure has zero perturbation.
        friction = col["friction_acoustic_dissipation_W"]
        net_power = source_work+chamber_work-meter_work-friction
        delta_E = col["E_acoustic_J"][-1]-col["E_acoustic_J"][0]
        escale = max(float(boole(t, abs(source_work)+abs(chamber_work)+abs(meter_work)+abs(friction))),
                     float(np.max(col["E_acoustic_J"])), 1e-24)
        acoustic_error = abs(delta_E-boole(t, net_power))/escale
        work_reconstruction_error = boole(t, abs(chamber_work-col["chamber_acoustic_work_W"])
            +abs(meter_work-col["meter_acoustic_drop_work_W"])+abs(col["source_acoustic_work_W"]))/escale
        half_flow = metadata["tip_half_cell_C_kg_Pa"]*inp["ambient_p_Pa_abs"]*metadata["case"]["amplitude_a"]*2*math.pi*metadata["case"]["f_Hz"]*np.cos(2*math.pi*metadata["case"]["f_Hz"]*t) if remote else np.zeros_like(t)
        half_flow_error = boole(t, abs(col["q_last_edge_kg_s"]-col["qtip_kg_s"]-half_flow))/mscale if remote else 0.
        meter_q = meter_from_expansion(col["meter_p_up_Pa_abs"], col["meter_p_down_Pa_abs"], gas, models[metadata["case"]["sku"]])
        meter_error = float(np.max(abs(meter_q-col["qmeter_kg_s"]))/q0)
        # State snapshots: independent volume trapezoids along each physical line.
        with np.load(case_dir/"state_snapshots.npz", allow_pickle=False) as archive:
            ts, states = archive["time_s"], archive["state"]
        n = metadata["n_pressure_nodes"]
        pressure, flux = states[:, :n], states[:, n:]
        snapshot_mass = np.zeros(len(ts))
        snapshot_E = np.zeros(len(ts))
        snapshot_diss = np.zeros(len(ts))
        edge_offset = 0
        geometry_errors = []
        for line in metadata["lines"]:
            shape = eq[line["name"]]
            area = math.pi*shape["ID_m"]**2/4
            edges = line["N_edges"]
            dx = shape["L_m"]/edges
            nodes = line["nodes"]
            weights = np.ones(len(nodes)); weights[[0, -1]] = .5
            p = pressure[:, nodes]
            rho = rho_dn if remote and line["name"] == "lance" else rho_up
            local_flux = flux[:, edge_offset:edge_offset+edges]
            snapshot_mass += area*dx/c2*(p@weights)
            snapshot_E += area*dx/(2*c2*rho)*((p*p)@weights)
            snapshot_E += dx/(2*area*rho)*np.sum(local_flux*local_flux, axis=1)
            resistance = eq[line["name"]+"_R_total"]/edges
            snapshot_diss += resistance/rho*np.sum(local_flux*local_flux, axis=1)
            edge_offset += edges
            geometry_errors += [abs(area/line["A_m2"]-1), abs(dx/line["dx_m"]-1)]
        index = np.rint((ts-t[0])/metadata["dt_s"]).astype(int)
        if min(index)<0 or max(index)>=len(t) or np.max(abs(t[index]-ts)) > metadata["dt_s"]*1e-6:
            raise ValueError("Snapshot times do not map to raw ledger")
        snapshot_mass_error = float(np.max(abs(snapshot_mass-col["delta_m_kg"][index]))/mscale)
        snapshot_energy_error = float(np.max(abs(snapshot_E-col["E_acoustic_J"][index]))/escale)
        snapshot_diss_error = float(np.max(abs(snapshot_diss-friction[index]))*duration/escale)
        last_n = inp["analysis_cycles"]*metadata["steps_per_cycle"]
        tail_t = t[-last_n-1:]
        tail_q = col["qtip_kg_s"][-last_n-1:]
        constant = bool(np.ptp(tail_q) == 0.)
        harmonic = 0j if constant else 2*boole(tail_t, (tail_q-boole(tail_t, tail_q)/(tail_t[-1]-tail_t[0]))*np.exp(-2j*math.pi*metadata["case"]["f_Hz"]*tail_t))/(tail_t[-1]-tail_t[0])
        primary_H = complex(summary["H_tip_kg_s_Pa_real"], summary["H_tip_kg_s_Pa_imag"])
        primary_harmonic = primary_H*(-1j*inp["ambient_p_Pa_abs"]*metadata["case"]["amplitude_a"])
        harmonic_error = None if constant else abs(harmonic-primary_harmonic)/max(abs(harmonic), abs(primary_harmonic), 1e-30)
        applicable_gates = {
            "mass_port_integral": mass_error <= min(fg["independent_inventory_dynamic_residual_relative"], gates["mass_balance_raw_simpson_normalized_residual_max"]),
            "linear_enthalpy_integral": enthalpy_error <= gates["linear_enthalpy_balance_raw_simpson_normalized_residual_max"],
            "linear_enthalpy_state": enthalpy_state_error <= gates["linear_enthalpy_balance_raw_simpson_normalized_residual_max"],
            "acoustic_work_integral": acoustic_error <= min(fg["independent_energy_dynamic_residual_relative"], gates["acoustic_work_balance_raw_simpson_normalized_residual_max"]),
            "boundary_work_reconstruction": work_reconstruction_error <= gates["acoustic_work_balance_raw_simpson_normalized_residual_max"],
            "tip_halfcell_flow": half_flow_error <= fg["independent_inventory_dynamic_residual_relative"],
            "meter_donor_and_throat": meter_error <= gates["stationary_nozzle_relative_residual_max"],
            "snapshot_mass_from_geometry": snapshot_mass_error <= fg["independent_inventory_dynamic_residual_relative"],
            "snapshot_acoustic_energy_from_geometry": snapshot_energy_error <= gates["acoustic_work_balance_raw_simpson_normalized_residual_max"],
            "snapshot_friction_from_edges": snapshot_diss_error <= gates["acoustic_work_balance_raw_simpson_normalized_residual_max"],
            "geometry_metadata": max(geometry_errors) <= fg["geometric_volume_relative_difference"],
            "harmonic": constant or harmonic_error <= fg["independent_harmonic_amplitude_relative_difference"],
            "actual_engine_stays_missing": summary["actual_engine_status"] == "MISSING_INPUT",
        }
        row = {"case": str(case_dir.relative_to(stage)), "raw_rows": len(t), "snapshot_rows": len(ts),
            "mass_residual_relative": float(mass_error), "enthalpy_residual_relative": float(enthalpy_error),
            "enthalpy_state_relative": float(enthalpy_state_error), "acoustic_residual_relative": float(acoustic_error),
            "boundary_work_reconstruction_relative": float(work_reconstruction_error), "halfcell_flow_relative": float(half_flow_error),
            "meter_reconstruction_relative": meter_error, "snapshot_mass_relative": snapshot_mass_error,
            "snapshot_energy_relative": snapshot_energy_error, "snapshot_dissipation_relative": snapshot_diss_error,
            "mass_storage_change_kg": float(delta_m), "mass_port_integral_kg": float(port_mass), "mass_dynamic_scale_kg": mscale,
            "acoustic_storage_change_J": float(delta_E), "net_acoustic_work_J": float(boole(t, net_power)), "acoustic_dynamic_scale_J": escale,
            "harmonic_relative_difference": None if harmonic_error is None else float(harmonic_error),
            "harmonic_scope": "IDENTICALLY_CONSTANT_RAW_FLOW: zero Fourier amplitude analytically; relative comparison not applicable" if constant else "nonconstant raw waveform",
            "author_linear_domain_status": summary["linear_domain_status"], "checks": applicable_gates,
            "pass": all(applicable_gates.values())}
        rows.append(row)
        checks += [{"id": "F06:"+row["case"]+":"+name, "pass": bool(ok)} for name, ok in applicable_gates.items()]
    unchanged = all(sha(ROOT/path) == h for path, h in hashes.items())
    checks.append({"id": "F01:B_audit_inputs_unchanged", "pass": unchanged})
    failures = [c["id"] for c in checks if not c["pass"]]
    result = {"schema": "C10-independent-feed-ledger-v1", "utc": datetime.now(timezone.utc).isoformat(),
        "stage": args.stage, "implementation_sha256": sha(__file__), "input_hashes": hashes,
        "primary_functions_imported": False, "method": "Boole raw integrals; geometry-based line-cell sums; isentropic expansion velocity for metering; no primary module import",
        "polynomial_quadrature_selfcheck_error": float(polynomial_error), "cases": rows, "checks": checks,
        "failed_checks": failures, "all_checks_pass": not failures, "numerical_status": "PASS" if not failures else "FAIL",
        "execution_status": "RUN_COMPLETED", "model_status": "SHARED_CONSTANT_PROPANE_PROPERTIES_AND_BOUNDARY_FORCING; no regulator/engine/thermal closure",
        "experimental_status": "NOT_RUN", "actual_engine_validated": False,
        "limitations": ["Full state snapshots cover selected final cycles only; unsaved states cannot be independently reconstructed",
            "Scalar port integrals cover retained last 20 cycles; full-run extrema remain author metadata",
            "Linear enthalpy bookkeeping is algebraically tied to mass; it is not a nonlinear thermal-energy validation",
            "Meter CdA, propane properties and isentropic model are shared inputs; no reverse or hot-gas calibration"],
        "elapsed_wall_s": time.monotonic()-started}
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False, default=json_scalar)+"\n")
    print(json.dumps({"out": str(out), "cases": len(rows), "failed_checks": len(failures),
        "mass_max": max(r["mass_residual_relative"] for r in rows),
        "acoustic_max": max(r["acoustic_residual_relative"] for r in rows),
        "numerical_status": result["numerical_status"], "wall_s": result["elapsed_wall_s"]}))
    return 0 if not failures else 2


if __name__ == "__main__":
    raise SystemExit(main())
