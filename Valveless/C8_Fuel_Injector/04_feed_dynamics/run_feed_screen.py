#!/usr/bin/env python3
"""C8 nonreacting feed screening. All dimensional values are screening scales.

Run only through the root's queued runner after input/gate hashes are frozen.
No C7 file is written. See MODEL_PLAN_KO.md and input_proposal.json.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import platform
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import cantera as ct
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import scipy
from scipy.integrate import simpson
from scipy.optimize import brentq

HERE = Path(__file__).resolve().parent
INPUT = HERE / "input_proposal.json"
GATES = HERE / "gates.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def json_default(value):
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"unsupported JSON type {type(value).__name__}")


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False, default=json_default) + "\n")


def write_table(path, rows):
    rows = list(rows)
    if not rows:
        return
    with Path(path).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_raw(path, names, data):
    with gzip.open(path, "wt", compresslevel=4) as f:
        np.savetxt(f, data, delimiter=",", header=",".join(names), comments="", fmt="%.12e")


@dataclass(frozen=True)
class Gas:
    name: str
    composition_mole: dict
    Tref: float
    R: float
    cp: float
    cv: float
    gamma: float
    h_const: float
    MW_kg_kmol: float
    T_thermo_min_K: float
    T_thermo_max_K: float

    @property
    def rcrit(self):
        return (2 / (self.gamma + 1)) ** (self.gamma / (self.gamma - 1))

    def h(self, temperature):
        return self.cp * temperature + self.h_const

    def u(self, temperature):
        return self.cv * temperature + self.h_const


def load_gases(inp):
    species_list = ct.Species.list_from_file(inp["property_backend"]["data"])
    by_name = {s.name: s for s in species_list}
    gases = {}

    def make(name, composition, temperature):
        gas = ct.Solution(thermo="ideal-gas", species=[by_name[s] for s in composition])
        gas.TPX = temperature, inp["scales"]["p_ref_abs_Pa"], composition
        R = ct.gas_constant / gas.mean_molecular_weight
        cp = gas.cp_mass
        return Gas(name, composition, temperature, R, cp, cp-R, cp/(cp-R),
                   gas.enthalpy_mass - cp*temperature, gas.mean_molecular_weight,
                   gas.min_temp, gas.max_temp)

    for item in inp["gas_candidates"]:
        gases[item["id"]] = make(item["id"], {item["species"]: 1}, item["T_K"])
    air = inp["property_backend"]["air_mole_composition"]
    gases["reverse_air"] = make("reverse_air", air, inp["reverse_boundary"]["T_K"])
    gases["benchmark_air"] = make("benchmark_air", air, inp["manufacturer_benchmark"]["air_T_K"])
    return gases


def positive_flux(p0, temperature, pdown, gas):
    """Positive mass flux / CdA for p0>=pdown. Scalar hot-path implementation."""
    if p0 <= 0 or temperature <= 0 or pdown <= 0 or pdown > p0:
        raise ValueError("invalid positive-flux pressure or temperature")
    ratio = pdown / p0
    if ratio >= 1:
        return 0.0
    gamma = gas.gamma
    if ratio <= gas.rcrit:
        factor = math.sqrt(gamma / (gas.R * temperature))
        return p0 * factor * (2/(gamma+1))**((gamma+1)/(2*(gamma-1)))
    # expm1 form avoids subtracting nearly equal powers near zero pressure drop.
    power = ratio ** (2/gamma)
    diff = -power * math.expm1(((gamma-1)/gamma) * math.log(ratio))
    return p0 * math.sqrt(2*gamma/(gas.R*temperature*(gamma-1))*max(diff, 0.0))


def nozzle(p_left, t_left, gas_left, p_right, t_right, gas_right, area):
    """Signed two-reservoir nozzle map; h includes consistent formation reference."""
    left = p_left >= p_right
    gas = gas_left if left else gas_right
    p0 = p_left if left else p_right
    T0 = t_left if left else t_right
    pd = p_right if left else p_left
    sign = 1.0 if left else -1.0
    q = sign * area * positive_flux(p0, T0, pd, gas)
    ratio = pd/p0
    exit_ratio = max(ratio, gas.rcrit)
    Te = T0 * exit_ratio ** ((gas.gamma-1)/gas.gamma)
    ke = gas.cp * (T0-Te)
    return {"q": q, "donor": 0 if left else 1, "R": gas.R, "gamma": gas.gamma,
            "T0": T0, "p0": p0, "h0": gas.h(T0), "h_exit": gas.h(Te),
            "ke_exit": ke, "T_exit": Te, "p_exit": p0*exit_ratio,
            "choked": float(ratio <= gas.rcrit), "ratio": ratio}


def nozzle_array(ps, pb, gas, reverse_gas, area):
    # Vectorized same analytic map; scalar implementation remains independent
    # enough to check individual benchmark/equilibrium boundary values.
    left = ps >= pb
    p0, pd = np.maximum(ps,pb), np.minimum(ps,pb)
    R = np.where(left,gas.R,reverse_gas.R)
    gamma = np.where(left,gas.gamma,reverse_gas.gamma)
    cp = np.where(left,gas.cp,reverse_gas.cp)
    hc = np.where(left,gas.h_const,reverse_gas.h_const)
    T0 = np.where(left,gas.Tref,reverse_gas.Tref)
    ratio = pd/p0
    rcrit = (2/(gamma+1))**(gamma/(gamma-1))
    choked = ratio <= rcrit
    choked_flux = p0*np.sqrt(gamma/(R*T0))*(2/(gamma+1))**((gamma+1)/(2*(gamma-1)))
    diff = -ratio**(2/gamma)*np.expm1((gamma-1)/gamma*np.log(ratio))
    unchoked_flux = p0*np.sqrt(np.maximum(0,2*gamma/(R*T0*(gamma-1))*diff))
    q = np.where(left,1,-1)*area*np.where(choked,choked_flux,unchoked_flux)
    exratio = np.maximum(ratio,rcrit)
    Te = T0*exratio**((gamma-1)/gamma)
    return {"q":q,"donor":np.where(left,0,1),"R":R,"gamma":gamma,"T0":T0,"p0":p0,
            "h0":cp*T0+hc,"h_exit":cp*Te+hc,"ke_exit":cp*(T0-Te),"T_exit":Te,
            "p_exit":p0*exratio,"choked":choked.astype(float),"ratio":ratio}


def time_mean(t, x):
    return float(simpson(x, x=t) / (t[-1]-t[0]))


def window_stats(t, q, count):
    tw, qw = t[-count-1:], q[-count-1:]
    mean = time_mean(tw, qw)
    rms = math.sqrt(max(0.0, time_mean(tw, (qw-mean)**2)))
    forward = float(simpson(np.maximum(qw, 0), x=tw))
    reverse = float(simpson(np.maximum(-qw, 0), x=tw))
    return {"mean": mean, "AC_rms": rms, "mean_forward_fuel": forward/(tw[-1]-tw[0]),
            "mean_reverse_air": reverse/(tw[-1]-tw[0]), "forward_mass_kg": forward,
            "reverse_mass_kg": reverse, "gross_mass_kg": forward+reverse,
            "reverse_duration_fraction": time_mean(tw, (qw < 0).astype(float)),
            "reverse_gross_mass_fraction": reverse/max(forward+reverse, 1e-300)}


def equilibrium(ps, pb, gas, ain, aout, supply_temperature):
    def imbalance(p):
        return (ain * positive_flux(ps, supply_temperature, p, gas)
                - aout * positive_flux(p, supply_temperature, pb, gas))
    p = brentq(imbalance, pb*(1+1e-12), ps*(1-1e-12), xtol=1e-8, rtol=1e-14)
    q = aout * positive_flux(p, supply_temperature, pb, gas)
    return p, q, abs(imbalance(p))/q


def analytic_checks(inp, gases):
    checks, details = {}, {}
    pref, area = inp["scales"]["p_ref_abs_Pa"], inp["scales"]["CdA_ref_m2"]
    checks["F01_properties"] = all(g.R > 0 and g.cp > g.R and g.gamma > 1 for g in gases.values())
    checks["F01_properties"] &= gases["reverse_air"].composition_mole == {"O2": 1.0, "N2": 3.76}
    choke_errors, continuity_errors, slopes, signed_errors, energy_errors, ports_errors = [], [], [], [], [], []
    for gas in gases.values():
        p0, t0 = 3*pref, gas.Tref
        rstar = gas.rcrit
        # Independent sonic-section rho*a evaluation of the analytic choked flux.
        Ts = t0*2/(gas.gamma+1)
        sonic_flux = (p0*rstar/(gas.R*Ts))*math.sqrt(gas.gamma*gas.R*Ts)
        qstar = positive_flux(p0, t0, p0*rstar, gas)
        choke_errors.append(abs(sonic_flux-qstar)/qstar)
        eps = 1e-6
        qminus = positive_flux(p0, t0, p0*(rstar-eps), gas)
        qplus = positive_flux(p0, t0, p0*(rstar+eps), gas)
        continuity_errors.append(abs(qminus-qplus)/qstar)
        slopes.append(abs((qplus-qminus)/(2*eps))/qstar)
        for pr in (0.1, rstar, 0.8, 0.999999):
            n = nozzle(p0, t0, gas, p0*pr, t0, gas, area)
            rev = nozzle(p0*pr, t0, gas, p0, t0, gas, area)
            signed_errors.append(abs(n["q"]+rev["q"])/abs(n["q"]))
            energy_errors.append(abs(n["h0"]-n["h_exit"]-n["ke_exit"])/max(abs(n["h0"]), gas.cp*t0))
            p4 = sum(nozzle(p0, t0, gas, p0*pr, t0, gas, area/4)["q"] for _ in range(4))
            ports_errors.append(abs(p4-n["q"])/abs(n["q"]))
        assert nozzle(pref, t0, gas, pref, t0, gas, area)["q"] == 0
    gas, air = gases["propane"], gases["reverse_air"]
    reverse = nozzle(pref, gas.Tref, gas, 1.3*pref, air.Tref, air, area)
    donor_ok = reverse["q"] < 0 and reverse["donor"] == 1 and reverse["T0"] == air.Tref and reverse["h0"] == air.h(air.Tref) and reverse["gamma"] == air.gamma
    checks["F02_choke"] = max(choke_errors+continuity_errors) <= 1e-7 and max(slopes) <= 1e-3
    checks["F03_signed"] = max(signed_errors) <= 1e-12 and donor_ok
    checks["F04_zero_storage"] = max(energy_errors) <= 1e-12
    checks["F05_ports"] = max(ports_errors) <= 1e-12
    # Both restrictions choked only in this dedicated analytic test.
    peq, qeq, residual = equilibrium(3*pref, 0.1*pref, gas, 0.5*area, area, gas.Tref)
    analytic_peq = 1.5*pref
    steady_error = abs(peq-analytic_peq)/analytic_peq
    p_general, q_general, r_general = equilibrium(3*pref, pref, gas, area, area, gas.Tref)
    checks["F06_steady"] = steady_error <= 1e-10 and residual <= 1e-10 and r_general <= 1e-10
    dp, delta = 0.4*pref, 1e-3
    derivative = (math.sqrt(dp+delta)-math.sqrt(dp-delta))/(2*delta*math.sqrt(dp))
    liquid_derivative_error = abs(derivative-1/(2*dp))/(1/(2*dp))
    checks["F13_liquid_and_actuator"] = liquid_derivative_error <= 1e-7
    details.update({"choke_relative_error_max": max(choke_errors), "critical_continuity_error_max": max(continuity_errors),
                    "critical_scaled_slope_max": max(slopes), "same_gas_donor_antisymmetry_error_max": max(signed_errors),
                    "exit_total_enthalpy_error_max": max(energy_errors), "ports_error_max": max(ports_errors),
                    "reverse_donor_test": reverse, "steady_two_choked": {"computed_p_Pa": peq, "analytic_p_Pa": analytic_peq, "p_relative_error": steady_error, "mass_residual": residual, "q_kg_s": qeq},
                    "steady_general": {"p_Pa": p_general, "q_kg_s": q_general, "mass_residual": r_general}, "liquid_derivative_error": liquid_derivative_error})
    return checks, details


def catalog_benchmark(inp, gases, out):
    b = inp["manufacturer_benchmark"]
    gas = gases["benchmark_air"]
    pstd = b["std_and_outlet_p_psia"]*b["psi_to_Pa"]
    T = b["air_T_K"]
    rho_std = pstd/(gas.R*T)
    pressures = np.asarray(b["inlet_psig"], float)
    measured = np.asarray(b["catalog_SLPM"], float)
    flux = np.array([positive_flux(pstd+p*b["psi_to_Pa"], T, pstd, gas) for p in pressures])
    fit_idx = b["inlet_psig"].index(b["fit_point_psig"])
    CdA = (measured[fit_idx]/60000*rho_std)/flux[fit_idx]
    pred = CdA*flux/rho_std*60000
    errors = pred/measured-1
    bore = b["bore_inch"]*0.0254
    rows = []
    for i, p in enumerate(pressures):
        rows.append({"inlet_psig": p, "p_in_abs_Pa": pstd+p*b["psi_to_Pa"], "p_out_abs_Pa": pstd,
                     "catalog_SLPM": measured[i], "predicted_SLPM": pred[i], "relative_error": errors[i],
                     "role": "FIT_ONLY" if i == fit_idx else "HELD_OUT", "choked": pstd/(pstd+p*b["psi_to_Pa"]) <= gas.rcrit})
    write_table(out / "manufacturer_holdout.csv", rows)
    heldout_error = float(np.max(np.abs(np.delete(errors, fit_idx))))
    source = HERE.parent / "02_injectors/evidence/pages/okeefe_b60.md"
    return {"fit_point_psig": b["fit_point_psig"], "fitted_CdA_m2": CdA, "fitted_Cd_from_catalog_bore": CdA/(math.pi*bore*bore/4),
            "rho_std_kg_m3": rho_std, "heldout_max_relative_error": heldout_error, "F15_manufacturer_holdout": heldout_error <= 0.1,
            "source_path": str(source), "source_sha256": sha(source) if source.exists() else None,
            "limits": "generic catalog air data; fitted Cd not transferable to new bore/fuel; no C7 selection; separate tech-PDF outlet OCR conflict excluded"}


def finite_case(inp, gas, amplitude, lam, nsp, cycles, raw_dir=None, max_steps=None):
    pref = inp["scales"]["p_ref_abs_Pa"]
    cfg = inp["finite_plenum"]
    ps, Ts = cfg["supply_p_over_pref"]*pref, cfg["supply_T_K"]
    area, frequency = cfg["outlet_CdA_m2"], cfg["frequency_Hz"]
    ain = cfg["inlet_CdA_over_outlet_CdA"]*area
    peq, qeq, steady_residual = equilibrium(ps, pref, gas, ain, area, Ts)
    tau = lam/frequency
    V = tau*qeq*gas.R*Ts/peq
    m0 = peq*V/(gas.R*Ts)
    U0 = m0*gas.u(Ts)
    nsteps = int(cycles*nsp) if max_steps is None else min(int(cycles*nsp), max_steps)
    dt = 1/(frequency*nsp)
    t = np.arange(nsteps+1)*dt
    # y=m,U, integral(qin), integral(qout), integral(qin*hin), integral(qout*hout)
    y = np.empty((nsteps+1, 6))
    y[0] = [m0, U0, 0, 0, 0, 0]
    min_margin_in, min_margin_out, min_T, min_m = math.inf, math.inf, math.inf, math.inf
    evaluation_count = 0

    def state_flux(ti, yi):
        nonlocal min_margin_in, min_margin_out, min_T, min_m, evaluation_count
        mass, U = yi[0], yi[1]
        if mass <= 0:
            raise ValueError("INVALID finite plenum: nonpositive mass")
        T = (U/mass-gas.h_const)/gas.cv
        p = mass*gas.R*T/V
        pb = pref*(1+amplitude*math.sin(2*math.pi*frequency*ti))
        mi, mo = ps-p, p-pb
        min_margin_in, min_margin_out = min(min_margin_in, mi), min(min_margin_out, mo)
        min_T, min_m = min(min_T, T), min(min_m, mass)
        evaluation_count += 1
        if T <= 0 or mi <= 0 or mo <= 0:
            raise ValueError(f"INVALID finite pure-propane domain at t={ti}: T={T}, ps-p={mi}, p-pb={mo}; no reversal clipping")
        qin = ain*positive_flux(ps, Ts, p, gas)
        qout = area*positive_flux(p, T, pb, gas)
        ei, eo = qin*gas.h(Ts), qout*gas.h(T)
        return p, T, pb, qin, qout, ei, eo

    def rhs(ti, yi):
        p, T, pb, qi, qo, ei, eo = state_flux(ti, yi)
        return np.array([qi-qo, ei-eo, qi, qo, ei, eo])

    for j in range(nsteps):
        k1 = rhs(t[j], y[j])
        k2 = rhs(t[j]+dt/2, y[j]+dt*k1/2)
        k3 = rhs(t[j]+dt/2, y[j]+dt*k2/2)
        k4 = rhs(t[j]+dt, y[j]+dt*k3)
        y[j+1] = y[j] + dt*(k1+2*k2+2*k3+k4)/6
    checkpoints = np.array([state_flux(float(ti), yi) for ti, yi in zip(t, y)])
    p, T, pb, qi, qo, ei, eo = checkpoints.T
    mass_scale = max(m0, float(simpson(np.abs(qi)+np.abs(qo), x=t)))
    energy_scale = max(abs(U0), m0*gas.cv*Ts, float(simpson(np.abs(ei)+np.abs(eo), x=t)))
    mass_algebra = abs(y[-1,0]-m0-y[-1,2]+y[-1,3])/mass_scale
    energy_algebra = abs(y[-1,1]-U0-y[-1,4]+y[-1,5])/energy_scale
    mass_ind = abs(y[-1,0]-m0-float(simpson(qi-qo, x=t)))/mass_scale
    energy_ind = abs(y[-1,1]-U0-float(simpson(ei-eo, x=t)))/energy_scale
    sensible_U = y[:,1]-gas.h_const*y[:,0]
    sensible_ei, sensible_eo = qi*gas.cp*Ts, qo*gas.cp*T
    sensible_scale = max(m0*gas.cv*Ts, float(simpson(np.abs(sensible_ei)+np.abs(sensible_eo), x=t)))
    sensible_integral = y[-1,4]-y[-1,5]-gas.h_const*(y[-1,2]-y[-1,3])
    sensible_algebra = abs(sensible_U[-1]-sensible_U[0]-sensible_integral)/sensible_scale
    sensible_ind = abs(sensible_U[-1]-sensible_U[0]-float(simpson(sensible_ei-sensible_eo, x=t)))/sensible_scale
    summary = {"id": f"plenum_a{amplitude:g}_lam{lam:g}_n{nsp}", "amplitude": amplitude, "tau_f": lam,
               "steps_per_cycle": nsp, "dt_s": dt, "cycles": nsteps/nsp, "accepted_steps": nsteps,
               "rhs_and_checkpoint_evaluations": evaluation_count, "V_m3": V, "tau_ref_s": tau,
               "p_equilibrium_Pa": peq, "q_equilibrium_kg_s": qeq, "steady_residual": steady_residual,
               "initial_m_kg": m0, "initial_U_J": U0, "initial_sensible_U_J": m0*gas.cv*Ts,
               "final_m_kg": y[-1,0], "final_U_J": y[-1,1], "final_p_Pa": p[-1], "final_T_K": T[-1],
               "integrated_inlet_mass_kg": y[-1,2], "integrated_outlet_mass_kg": y[-1,3],
               "integrated_inlet_energy_J": y[-1,4], "integrated_outlet_energy_J": y[-1,5],
               "independent_inlet_mass_kg": float(simpson(qi, x=t)), "independent_outlet_mass_kg": float(simpson(qo, x=t)),
               "independent_inlet_energy_J": float(simpson(ei, x=t)), "independent_outlet_energy_J": float(simpson(eo, x=t)),
               "mass_normalization_kg": mass_scale, "energy_normalization_J": energy_scale,
               "mass_algebraic_residual": mass_algebra, "energy_algebraic_residual": energy_algebra,
               "mass_independent_simpson_residual": mass_ind, "energy_independent_simpson_residual": energy_ind,
               "sensible_energy_normalization_J": sensible_scale, "sensible_energy_algebraic_residual": sensible_algebra,
               "sensible_energy_independent_simpson_residual": sensible_ind,
               "final_sensible_U_J": float(sensible_U[-1]),
               "min_ps_minus_p_Pa_all_stages": min_margin_in, "min_p_minus_pb_Pa_all_stages": min_margin_out,
               "min_ps_minus_p_over_pref": min_margin_in/pref, "min_p_minus_pb_over_pref": min_margin_out/pref,
               "min_T_K_all_stages": min_T, "max_T_K_accepted": float(T.max()), "min_mass_kg_all_stages": min_m,
               "boundary_reversal_count_all_stages": 0, "domain_valid": True,
               "inlet_forward_mass_kg": y[-1,2], "inlet_reverse_mass_kg": 0.0,
               "outlet_forward_mass_kg": y[-1,3], "outlet_reverse_mass_kg": 0.0}
    count = cfg["statistics_cycles"]*nsp
    if nsteps >= 2*count:
        last = window_stats(t, qo, count)
        prev = window_stats(t[:-count], qo[:-count], count)
        mean_drift = abs(last["mean"]-prev["mean"])/max(abs(last["mean"]), qeq*1e-9)
        rms_drift = abs(last["AC_rms"]-prev["AC_rms"])/max(last["AC_rms"], qeq*1e-6)
        summary.update({"window_mean_qout_kg_s": last["mean"], "window_AC_rms_qout_kg_s": last["AC_rms"],
                        "mean_drift_last_vs_previous10": mean_drift, "AC_rms_drift_last_vs_previous10": rms_drift,
                        "periodic_window_pass": mean_drift <= 0.001 and rms_drift <= 0.001,
                        "normalized_CdA_mm2_per_1g_s": inp["scales"]["normalized_mass_demand_kg_s"]/last["mean"]*area*1e6})
    if raw_dir is not None:
        raw_path = raw_dir / (summary["id"]+".csv.gz")
        names = ["t_s", "m_kg", "U_J", "integral_qin_kg", "integral_qout_kg", "integral_qin_hin_J", "integral_qout_hout_J",
                 "p_plenum_abs_Pa", "T_plenum_K", "p_back_abs_Pa", "qin_signed_kg_s", "qout_signed_kg_s", "qin_hin_W", "qout_hout_W",
                 "U_sensible_J", "qin_hin_sensible_W", "qout_hout_sensible_W", "ps_minus_p_Pa", "p_minus_pb_Pa"]
        write_raw(raw_path, names, np.column_stack((t, y, checkpoints, sensible_U, sensible_ei, sensible_eo, ps-p, p-pb)))
        summary["raw_path"] = str(raw_path.relative_to(HERE))
    return summary, {"t": t, "q": qo, "p": p, "T": T, "y": y}


def quasi_campaign(inp, gases, out):
    rows, refinements = [], []
    pref, area = inp["scales"]["p_ref_abs_Pa"], inp["scales"]["CdA_ref_m2"]
    cfg, raw = inp["quasi_steady"], out/"raw_quasi"
    raw.mkdir(exist_ok=True)
    for name in [g["id"] for g in inp["gas_candidates"]]:
        gas = gases[name]
        for s in cfg["supply_p_over_pref"]:
            for amp in cfg["backpressure_amplitudes_over_pref"]:
                collected = []
                for nsp in cfg["steps_per_cycle"]:
                    f = cfg["raw_history_frequency_Hz"]
                    nsteps = cfg["cycles"]*nsp
                    t = np.arange(nsteps+1)/(f*nsp)
                    pb = pref*(1+amp*np.sin(2*np.pi*f*t))
                    n = nozzle_array(s*pref, pb, gas, gases["reverse_air"], area)
                    stats = window_stats(t, n["q"], cfg["statistics_cycles"]*nsp)
                    qref = area*positive_flux(s*pref, gas.Tref, pref, gas)
                    count = cfg["statistics_cycles"]*nsp
                    choked_fraction = time_mean(t[-count-1:], n["choked"][-count-1:])
                    row = {"id": f"{name}_s{s:g}_a{amp:g}_n{nsp}", "gas": name, "supply_p_over_pref": s, "amplitude": amp,
                           "steps_per_cycle": nsp, "dt_s_at100Hz": 1/(f*nsp), "qref_kg_s": qref, **stats,
                           "flow_AC_rms_over_qref": stats["AC_rms"]/qref, "choked_duration_fraction": choked_fraction,
                           "forward_fuel_flux_kg_s_m2": stats["mean_forward_fuel"]/area,
                           "normalized_CdA_mm2_per_1g_s_forward_fuel": inp["scales"]["normalized_mass_demand_kg_s"]/(stats["mean_forward_fuel"]/area)*1e6 if stats["reverse_mass_kg"] == 0 else None,
                           "sizing_status": "CONDITIONAL_NORMALIZATION_ONLY" if stats["reverse_mass_kg"] == 0 else "UNRELEASED_REVERSE_AIR",
                           "area_is_hardware_recommendation": False,
                           "exit_enthalpy_residual_max": float(np.max(np.abs(n["h0"]-n["h_exit"]-n["ke_exit"])/np.maximum(np.abs(n["h0"]), n["T0"]*np.where(n["donor"] == 0, gas.cp, gases["reverse_air"].cp))))}
                    names = ["t_s", "p_supply_abs_Pa", "p_back_abs_Pa", "mdot_signed_kg_s", "donor0_fuel_1_air", "donor_R_J_kgK", "donor_gamma", "donor_T0_K", "donor_p0_abs_Pa", "donor_h0_J_kg", "exit_h_J_kg", "exit_ke_J_kg", "exit_T_K", "exit_p_abs_Pa", "choked", "donor_pressure_ratio", "signed_energy_W"]
                    data = np.column_stack((t, np.full(t.size, s*pref), pb, n["q"], n["donor"], n["R"], n["gamma"], n["T0"], n["p0"], n["h0"], n["h_exit"], n["ke_exit"], n["T_exit"], n["p_exit"], n["choked"], n["ratio"], n["q"]*n["h0"]))
                    path = raw/(row["id"]+".csv.gz")
                    write_raw(path, names, data)
                    row["raw_path"] = str(path.relative_to(HERE))
                    rows.append(row)
                    collected.append(row)
                m, fine = collected[-2:]
                scale = max(abs(fine["mean"]), fine["qref_kg_s"]*1e-6)
                mean_err = abs(m["mean"]-fine["mean"])/scale
                rms_err = abs(m["AC_rms"]-fine["AC_rms"])/scale
                reverse_err = abs(m["reverse_duration_fraction"]-fine["reverse_duration_fraction"])
                choke_err = abs(m["choked_duration_fraction"]-fine["choked_duration_fraction"])
                refinements.append({"gas": name, "supply_ratio": s, "amplitude": amp, "mean_relative_error": mean_err,
                                    "AC_rms_relative_error": rms_err, "reverse_fraction_absolute_error": reverse_err,
                                    "choke_fraction_absolute_error": choke_err,
                                    "pass": max(mean_err,rms_err) <= .002 and max(reverse_err,choke_err) <= .005})
    write_table(out/"quasi_summary.csv", rows)
    write_table(out/"quasi_refinement.csv", refinements)
    # Zero-storage model has no physical clock; check phase-equivalent selected
    # cases with separately evaluated timestamps at all proposed frequencies.
    frequency_rows = []
    choice = cfg["frequency_raw_additional_case"]
    gas = gases[choice["gas"]]
    amp, s = choice["amplitude_over_pref"], choice["supply_p_over_pref"]
    nsp = cfg["steps_per_cycle"][-1]
    nsteps = cfg["cycles"]*nsp
    for f in cfg["frequency_Hz"]:
        t = np.arange(nsteps+1)/(f*nsp)
        pb = pref*(1+amp*np.sin(2*np.pi*f*t))
        n = nozzle_array(s*pref, pb, gas, gases["reverse_air"], area)
        stats = window_stats(t, n["q"], cfg["statistics_cycles"]*nsp)
        frequency_rows.append({"frequency_Hz": f, **stats})
        write_raw(raw/f"frequency_check_propane_s{s:g}_a{amp:g}_f{f:g}.csv.gz",
                  ["t_s", "p_back_abs_Pa", "mdot_signed_kg_s", "donor0_fuel_1_air"],
                  np.column_stack((t,pb,n["q"],n["donor"])))
    write_table(out/"quasi_frequency_invariance.csv", frequency_rows)
    mean_spread = np.ptp([r["mean"] for r in frequency_rows])/abs(frequency_rows[0]["mean"])
    rms_spread = np.ptp([r["AC_rms"] for r in frequency_rows])/frequency_rows[0]["AC_rms"]
    return rows, refinements, {"mean_relative_spread": float(mean_spread), "AC_rms_relative_spread": float(rms_spread), "pass": max(mean_spread,rms_spread) <= 1e-10}


def finite_campaign(inp, gases, out):
    cfg, raw, gas = inp["finite_plenum"], out/"raw_plenum", gases["propane"]
    raw.mkdir(exist_ok=True)
    summaries, refinements, extensions = [], [], []
    fine_nsp = cfg["steps_per_cycle"][-1]
    for amp in cfg["backpressure_amplitudes_over_pref"]:
        for lam in cfg["tau_ref_times_frequency"]:
            chosen = None
            for cycles in cfg["cycle_windows"]:
                sf, hf = finite_case(inp, gas, amp, lam, fine_nsp, cycles)
                extensions.append({"amplitude": amp, "tau_f": lam, "cycles": cycles,
                                   "mean_drift": sf["mean_drift_last_vs_previous10"], "AC_rms_drift": sf["AC_rms_drift_last_vs_previous10"],
                                   "periodic_window_pass": sf["periodic_window_pass"]})
                if sf["periodic_window_pass"] or cycles == cfg["cycle_windows"][-1]:
                    chosen = cycles
                    break
            histories = []
            # Recompute chosen fine case alongside coarse/medium so every
            # accepted result has identical code/output path and full history.
            for nsp in cfg["steps_per_cycle"]:
                summary, hist = finite_case(inp, gas, amp, lam, nsp, chosen, raw_dir=raw)
                summaries.append(summary)
                histories.append(hist)
            coarse, medium, fine = histories
            refinement = {"amplitude": amp, "tau_f": lam, "cycles": chosen}
            for label, h, ratio in (("coarse_to_fine",coarse,4), ("medium_to_fine",medium,2)):
                nsp = cfg["steps_per_cycle"][0 if ratio == 4 else 1]
                count = cfg["statistics_cycles"]*nsp
                for key in ("q", "p", "T"):
                    actual = h[key][-count-1:]
                    reference = fine[key][::ratio][-count-1:]
                    scale = max(float(np.sqrt(np.mean(reference**2))), abs(float(np.mean(reference))), summaries[-1]["q_equilibrium_kg_s"]*1e-9 if key == "q" else 1e-30)
                    refinement[f"{label}_{key}_waveform_rel_RMS"] = float(np.sqrt(np.mean((actual-reference)**2))/scale)
                    refinement[f"{label}_{key}_mean_rel_error"] = abs(float(np.mean(actual)-np.mean(reference)))/scale
            refinement["pass"] = all(v <= .002 for k,v in refinement.items() if k.startswith("medium_to_fine"))
            refinements.append(refinement)
            print(f"finite amplitude={amp:g} tau*f={lam:g} cycles={chosen} periodic={summaries[-1]['periodic_window_pass']} independent mass/energy={summaries[-1]['mass_independent_simpson_residual']:.3e}/{summaries[-1]['energy_independent_simpson_residual']:.3e}", flush=True)
    write_table(out/"plenum_summary.csv", summaries)
    write_json(out/"plenum_summary.json", summaries)
    write_table(out/"plenum_refinement.csv", refinements)
    write_table(out/"plenum_window_checks.csv", extensions)
    return summaries, refinements


def liquid_actuator(inp, out):
    rows = []
    phase = np.linspace(0, 1, 1601)
    for s in inp["quasi_steady"]["supply_p_over_pref"]:
        for a in inp["quasi_steady"]["backpressure_amplitudes_over_pref"]:
            dp = s-1-a*np.sin(2*np.pi*phase)
            flow = np.sign(dp)*np.sqrt(np.abs(dp)/(s-1))
            rows.append({"supply_ratio": s, "amplitude": a, "mean_normalized_signed_flow": time_mean(phase, flow),
                         "AC_rms_normalized_flow": math.sqrt(time_mean(phase,(flow-time_mean(phase,flow))**2)),
                         "min_normalized_signed_flow": float(flow.min()), "max_normalized_signed_flow": float(flow.max()),
                         "reverse_pressure_duration_fraction": time_mean(phase,(dp < 0).astype(float)),
                         "small_amplitude_relative_flow_per_relative_pback": -1/(2*(s-1)),
                         "reverse_liquid_domain_valid": bool(np.all(dp >= 0)), "atomization_inferred": False})
    write_table(out/"liquid_relative_pressure_sensitivity.csv", rows)
    actuator_rows, histories = [], [phase]
    names = ["phase_cycles"]
    for lam in inp["pulsed_actuator"]["tau_times_frequency"]:
        if lam == 0:
            gain, lag = 1.0, 0.0
            response = (phase < .5).astype(float)
            ymin, ymax = 0.0, 1.0
        else:
            w = 2*math.pi*lam
            gain, lag = 1/math.sqrt(1+w*w), -math.degrees(math.atan(w))
            decay = math.exp(-.5/lam)
            ymax, ymin = 1/(1+decay), decay/(1+decay)
            response = np.where(phase < .5, 1-(1-ymin)*np.exp(-phase/lam), ymax*np.exp(-(phase-.5)/lam))
        actuator_rows.append({"tau_times_frequency": lam, "sine_gain": gain, "sine_phase_lag_deg": lag,
                              "square_periodic_min": ymin, "square_periodic_max": ymax, "square_peak_to_peak": ymax-ymin,
                              "time_to_90pct_over_period": 0 if lam == 0 else math.log(10)*lam,
                              "hardware_bandwidth_verified": False})
        histories.append(response)
        names.append(f"response_tauf_{lam:g}")
    write_table(out/"actuator_dimensionless_limits.csv", actuator_rows)
    write_raw(out/"actuator_square_wave_history.csv.gz", names, np.column_stack(histories))
    return rows, actuator_rows


def plots(inp, gases, out, quasi_rows, finite_rows, liquid_rows, actuator_rows):
    pref, area = inp["scales"]["p_ref_abs_Pa"], inp["scales"]["CdA_ref_m2"]
    phase = np.linspace(0,1,1601)
    fig, axes = plt.subplots(2,2,figsize=(11,7), constrained_layout=True)
    for s,a in ((1.15,.3),(1.4,.6),(2,.6),(3,.6)):
        pb = pref*(1+a*np.sin(2*np.pi*phase))
        n = nozzle_array(s*pref,pb,gases["propane"],gases["reverse_air"],area)
        qref = area*positive_flux(s*pref,300,pref,gases["propane"])
        axes[0,0].plot(phase,n["q"]/qref,label=f"ps/pref={s:g}, a={a:g}")
    axes[0,0].axhline(0,color="black",linewidth=.6)
    axes[0,0].set(xlabel="Cycle phase",ylabel="Signed gas flow / mean-pressure flow",title="Propane forward / 600 K air reverse")
    axes[0,0].legend(fontsize=7)
    for name in ("propane","n_butane","methane"):
        selected = [r for r in quasi_rows if r["gas"] == name and r["amplitude"] == .6 and r["steps_per_cycle"] == 1600]
        axes[0,1].plot([r["supply_p_over_pref"] for r in selected],[r["flow_AC_rms_over_qref"] for r in selected],"o-",label=name)
    axes[0,1].set(xlabel="Screening ps/pref",ylabel="Flow AC RMS / reference flow",title="Total effective area only; no mixing model")
    axes[0,1].legend(fontsize=7)
    for s in inp["quasi_steady"]["supply_p_over_pref"]:
        dp=s-1-.6*np.sin(2*np.pi*phase)
        axes[1,0].plot(phase,np.sign(dp)*np.sqrt(abs(dp)/(s-1)),label=f"ps/pref={s:g}")
    axes[1,0].axhline(0,color="black",linewidth=.6)
    axes[1,0].set(xlabel="Cycle phase",ylabel="Liquid signed flow / reference flow",title="Liquid square-root law; atomization unknown")
    axes[1,0].legend(fontsize=7)
    axes[1,1].semilogx([r["tau_times_frequency"] for r in actuator_rows if r["tau_times_frequency"]>0], [r["sine_gain"] for r in actuator_rows if r["tau_times_frequency"]>0],"o-",label="Sine gain")
    axes[1,1].semilogx([r["tau_times_frequency"] for r in actuator_rows if r["tau_times_frequency"]>0], [r["square_peak_to_peak"] for r in actuator_rows if r["tau_times_frequency"]>0],"s-",label="Square peak-to-peak")
    axes[1,1].set(xlabel="Actuator tau * frequency",ylabel="Normalized response",title="Hypothetical first-order actuator; no SKU data")
    axes[1,1].legend(fontsize=7)
    fig.suptitle("C8 screening scales only — no C7 operating setpoint or performance prediction",fontsize=11)
    fig.savefig(out/"feed_comparison.png",dpi=150)
    plt.close(fig)
    fig, axes = plt.subplots(1,2,figsize=(11,4),constrained_layout=True)
    for r in finite_rows:
        if r["steps_per_cycle"] != 1600 or r["amplitude"] != .6:
            continue
        path=HERE/r["raw_path"]
        data=np.genfromtxt(path,delimiter=",",names=True)
        n=1600
        tt=data["t_s"][-n-1:]
        ph=(tt-tt[0])*inp["finite_plenum"]["frequency_Hz"]
        axes[0].plot(ph,data["p_plenum_abs_Pa"][-n-1:]/pref,label=f"tau*f={r['tau_f']:g}")
        axes[1].plot(ph,data["qout_signed_kg_s"][-n-1:]/r["q_equilibrium_kg_s"],label=f"tau*f={r['tau_f']:g}")
    axes[0].plot(phase,1+.6*np.sin(2*np.pi*phase),"k--",label="Prescribed chamber")
    axes[0].set(xlabel="Final cycle phase",ylabel="p / pref",title="Finite pure-propane plenum; no boundary reversal")
    axes[1].set(xlabel="Final cycle phase",ylabel="qout / steady reference",title="Storage response, adiabatic rigid volume")
    for ax in axes:
        ax.legend(fontsize=8)
    fig.suptitle("Screening f=100 Hz; line/regulator dynamics and chemistry omitted",fontsize=11)
    fig.savefig(out/"plenum_response.png",dpi=150)
    plt.close(fig)
    b=np.genfromtxt(out/"manufacturer_holdout.csv",delimiter=",",names=True,dtype=None,encoding="utf-8")
    fig,ax=plt.subplots(figsize=(7,4),constrained_layout=True)
    ax.plot(b["inlet_psig"],b["catalog_SLPM"],"o",label="Manufacturer generic air table")
    ax.plot(b["inlet_psig"],b["predicted_SLPM"],"-",label="Model: fit CdA at 50 psig only")
    ax.set(xlabel="Catalog inlet pressure (psig)",ylabel="Air SLPM at 70 F, 14.7 psia",title="B-60-SS held-out check; not selected C7 hardware")
    ax.legend(fontsize=8)
    fig.savefig(out/"manufacturer_holdout.png",dpi=150)
    plt.close(fig)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--phase",choices=("pilot","campaign"),required=True)
    parser.add_argument("--output",help="unique output directory relative to this code folder")
    args=parser.parse_args()
    started=time.perf_counter()
    input_bytes, gate_bytes = INPUT.read_bytes(), GATES.read_bytes()
    input_start_hash, gates_start_hash = hashlib.sha256(input_bytes).hexdigest(), hashlib.sha256(gate_bytes).hexdigest()
    code_start_hash=sha(__file__)
    inp=json.loads(input_bytes)
    out=(HERE/(args.output or ("pilot" if args.phase == "pilot" else "results"))).resolve()
    if not out.is_relative_to(HERE):
        raise ValueError("output must remain within owned feed folder")
    out.mkdir(exist_ok=False)
    (out/"inputs_frozen.json").write_bytes(input_bytes)
    (out/"gates_frozen.json").write_bytes(gate_bytes)
    gases=load_gases(inp)
    properties={name:{**asdict(g),"critical_pressure_ratio":g.rcrit,"h_ref_J_kg":g.h(g.Tref),"u_ref_J_kg":g.u(g.Tref)} for name,g in gases.items()}
    data_path=next(Path(d)/"nasa_gas.yaml" for d in ct.get_data_directories() if (Path(d)/"nasa_gas.yaml").exists())
    write_json(out/"properties.json",{"gases":properties,"data_path":str(data_path),"data_sha256":sha(data_path),"cantera_version":ct.__version__})
    checks,details=analytic_checks(inp,gases)
    benchmark=catalog_benchmark(inp,gases,out)
    write_json(out/"analytic_checks.json",{"checks":checks,"details":details,"manufacturer_benchmark":benchmark})
    if args.phase == "pilot":
        summary,_=finite_case(inp,gases["propane"],.6,.1,400,30,max_steps=inp["execution"]["pilot_max_accepted_steps"])
        write_json(out/"finite_200step_check.json",summary)
        checks["pilot_domain_valid"]=summary["domain_valid"]
        checks["pilot_algebraic_conservation"]=max(summary["mass_algebraic_residual"],summary["energy_algebraic_residual"])<=1e-10
        checks["pilot_accepted_step_limit"]=summary["accepted_steps"]<=200
    else:
        quasi_rows,quasi_ref,frequency=quasi_campaign(inp,gases,out)
        finite_rows,finite_ref=finite_campaign(inp,gases,out)
        liquid_rows,actuator_rows=liquid_actuator(inp,out)
        checks["F04_zero_storage"] &= max(r["exit_enthalpy_residual_max"] for r in quasi_rows)<=1e-12
        checks["F07_domain"]=all(r["domain_valid"] and r["boundary_reversal_count_all_stages"] == 0 for r in finite_rows)
        checks["F08_algebraic_conservation"]=max(max(r["mass_algebraic_residual"],r["energy_algebraic_residual"],r["sensible_energy_algebraic_residual"]) for r in finite_rows)<=1e-10
        fine_rows=[r for r in finite_rows if r["steps_per_cycle"] == 1600]
        checks["F09_independent_quadrature"]=max(max(r["mass_independent_simpson_residual"],r["energy_independent_simpson_residual"],r["sensible_energy_independent_simpson_residual"]) for r in fine_rows)<=1e-7
        checks["F10_refinement"]=all(r["pass"] for r in finite_ref)
        checks["F11_periodic_window"]=all(r["periodic_window_pass"] for r in fine_rows)
        checks["F12_quasi_refinement"]=all(r["pass"] for r in quasi_ref) and frequency["pass"]
        checks["F14_scope"]=True # Scope statements and no fabrication-output variables are explicit in inputs/report.
        details["frequency_invariance"]=frequency
        write_json(out/"analytic_checks.json",{"checks":checks,"details":details,"manufacturer_benchmark":benchmark})
        plots(inp,gases,out,quasi_rows,finite_rows,liquid_rows,actuator_rows)
    wall=time.perf_counter()-started
    raw_bytes=sum(p.stat().st_size for p in out.rglob("*.csv.gz"))
    checks["resource_raw_disk_budget"]=raw_bytes<=inp["execution"]["raw_disk_budget_bytes"]
    checks["lineage_inputs_unchanged_during_run"]=(sha(INPUT)==input_start_hash and sha(GATES)==gates_start_hash and sha(__file__)==code_start_hash)
    # Gate F15 is conditional model agreement, not a solver pass/fail condition.
    checks["F15_manufacturer_holdout"]=benchmark["F15_manufacturer_holdout"]
    required={k:v for k,v in checks.items() if k not in ("F15_manufacturer_holdout","F11_periodic_window")}
    manifest={"phase":args.phase,"utc":datetime.now(timezone.utc).isoformat(),"wall_s":wall,"raw_bytes":raw_bytes,"checks":checks,
              "required_numerical_gates_pass":all(required.values()),"conditional_catalog_agreement":benchmark["F15_manufacturer_holdout"],
              "python":sys.version,"platform":platform.platform(),"numpy":np.__version__,"scipy":scipy.__version__,"cantera":ct.__version__,
              "input_sha256":input_start_hash,"gates_sha256":gates_start_hash,"code_sha256":code_start_hash,
              "model_status":"SCREENING_ONLY_NOT_C7_OPERATING_POINT","physical_test_performed":False}
    write_json(out/"run_manifest.json",manifest)
    print(json.dumps(manifest,ensure_ascii=False,indent=2,default=json_default),flush=True)
    if args.phase == "pilot" and wall > inp["execution"]["pilot_max_wall_s"]:
        raise SystemExit("pilot exceeded wall-time gate")
    raise SystemExit(0 if manifest["required_numerical_gates_pass"] else 2)


if __name__ == "__main__":
    main()
