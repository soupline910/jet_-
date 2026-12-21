#!/usr/bin/env python3
"""Conditional finite propane-vapor source model. No engine-demand inference.

Parent runs this serially. Direct HEOS properties, vector RK4 (T,m), exact fixed
volume phase split, and open-system total-energy diagnostics. Do not import this
module in the independent reference calculation.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import platform
import sys
import time
from pathlib import Path

import CoolProp
import CoolProp.CoolProp as CP
import numpy as np
import scipy
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq

HERE = Path(__file__).resolve().parent
TREF = 293.15
FIELDS = ("T_K", "p_Pa", "m_kg", "ml_kg", "mv_kg", "U_J", "Qin_J", "Hout_J", "hout_J_kg", "Qdot_W", "phase", "phase_margin_kg")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, data):
    Path(path).write_text(json.dumps(data, indent=2, allow_nan=False, ensure_ascii=False) + "\n")


def write_csv(path, rows):
    if not rows:
        return
    with Path(path).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def direct_sat(T):
    st = CP.AbstractState("HEOS", "Propane")
    st.update(CP.QT_INPUTS, 0.0, float(T))
    p, rl, ul, hl = st.p(), st.rhomass(), st.umass(), st.hmass()
    st.update(CP.QT_INPUTS, 1.0, float(T))
    return {"p": p, "rl": rl, "rg": st.rhomass(), "ul": ul, "ug": st.umass(), "hl": hl, "hg": st.hmass()}


class Saturation:
    def __init__(self, cfg, spacing):
        lo, hi = cfg["T_min_K"], cfg["T_max_K"]
        Ts = np.linspace(lo, hi, round((hi - lo) / spacing) + 1)
        values = {k: [] for k in ("p", "rl", "rg", "ul", "ug")}
        for T in Ts:
            d = direct_sat(T)
            for k in values:
                values[k].append(d[k])
        self.lo, self.hi = lo, hi
        self.spacing = spacing
        self.T = Ts
        self.raw = {k: np.asarray(v) for k, v in values.items()}
        self.interp = {k: PchipInterpolator(Ts, v, extrapolate=False) for k, v in self.raw.items()}
        self.derivative = {k: f.derivative() for k, f in self.interp.items()}

    def at(self, T):
        d = {k: f(T) for k, f in self.interp.items()}
        d["vl"], d["vg"] = 1.0 / d["rl"], 1.0 / d["rg"]
        d["hl"] = d["ul"] + d["p"] * d["vl"]
        d["hg"] = d["ug"] + d["p"] * d["vg"]
        return d

    def export(self, path):
        write_csv(path, [{"T_K": float(T), **{k: float(v[i]) for k, v in self.raw.items()}} for i, T in enumerate(self.T)])


class TankModel:
    def __init__(self, table, cases):
        self.table = table
        self.cases = cases
        self.V = np.array([c["V_m3"] for c in cases])
        self.Cw = np.array([c["Cwall_J_K"] for c in cases])
        self.Ta = np.array([c["Tamb_K"] for c in cases])
        self.UA = np.array([c["UA_W_K"] for c in cases])
        self.q = np.array([c["q_kg_s"] for c in cases])
        self.m0 = np.array([c["m0_kg"] for c in cases])
        self.gas = CP.AbstractState("HEOS", "Propane")

    def state(self, T, m):
        d = self.table.at(T)
        n = len(T)
        vl, vg, ul, ug = d["vl"], d["vg"], d["ul"], d["ug"]
        den = vg - vl
        mv = (self.V - m * vl) / den
        ml = m - mv
        phase = np.where(ml >= 0, 2.0, 1.0)
        p, hout = d["p"].copy(), d["hg"].copy()
        U = ml * ul + mv * ug + self.Cw * (T - TREF)
        Um = ul - vl * (ug - ul) / den
        vlT = -self.table.derivative["rl"](T) / d["rl"] ** 2
        vgT = -self.table.derivative["rg"](T) / d["rg"] ** 2
        mvT = (-m * vlT * den - (self.V - m * vl) * (vgT - vlT)) / den ** 2
        UT = ((m - mv) * self.table.derivative["ul"](T)
              + mv * self.table.derivative["ug"](T) + mvT * (ug - ul) + self.Cw)
        volume_resid = np.abs(ml * vl + mv * vg - self.V) / self.V
        for i in np.flatnonzero(phase == 1):
            rho = float(m[i] / self.V[i])
            self.gas.update(CP.DmassT_INPUTS, rho, float(T[i]))
            if self.gas.phase() in (CP.iphase_liquid, CP.iphase_twophase):
                raise RuntimeError(f"Invalid gas extension case={self.cases[i]['case_id']}: phase={self.gas.phase()}")
            u = self.gas.umass()
            UT[i] = m[i] * self.gas.first_partial_deriv(CP.iUmass, CP.iT, CP.iDmass) + self.Cw[i]
            Um[i] = u + rho * self.gas.first_partial_deriv(CP.iUmass, CP.iDmass, CP.iT)
            U[i] = m[i] * u + self.Cw[i] * (T[i] - TREF)
            p[i], hout[i] = self.gas.p(), self.gas.hmass()
            ml[i], mv[i] = 0.0, m[i]
            volume_resid[i] = abs(m[i] / rho - self.V[i]) / self.V[i]
        if np.any(~np.isfinite(UT)) or np.any(UT <= 0):
            raise RuntimeError("Nonpositive or nonfinite total isochoric thermal capacity")
        return {"T_K": T, "p_Pa": p, "m_kg": m, "ml_kg": ml, "mv_kg": mv,
                "U_J": U, "hout_J_kg": hout, "Qdot_W": self.UA * (self.Ta - T),
                "phase": phase, "phase_margin_kg": m-self.V*d["rg"], "Um": Um, "UT": UT, "volume_resid": volume_resid}

    def rhs(self, T, m):
        d = self.state(T, m)
        return (d["Qdot_W"] - self.q * (d["hout_J_kg"] - d["Um"])) / d["UT"], d["Qdot_W"], self.q * d["hout_J_kg"]


def thresholds(cfg):
    link = cfg["regulator_link"]
    return [(g, cfg["ambient_pressure_Pa"] + g * 1e5 + link["minimum_inlet_above_outlet_Pa"])
            for g in link["outlet_gauge_bar_assumed"]]


def build_cases(cfg, table):
    cases = []
    for vessel, fill, Tc, UA, qg in itertools.product(
            cfg["vessels_assumed"], cfg["initial_liquid_volume_fractions_assumed"],
            cfg["ambient_and_initial_temperature_C"], cfg["effective_ambient_UA_W_K_assumed"],
            cfg["candidate_withdrawal_g_s_assumed"]):
        T = Tc + 273.15
        d = table.at(np.array([T]))
        ml0 = fill * vessel["volume_m3"] * float(d["rl"][0])
        mv0 = (1 - fill) * vessel["volume_m3"] * float(d["rg"][0])
        cid = f"{vessel['id']}_f{fill:.2f}_T{Tc:+.0f}_UA{UA:g}_q{qg:.6f}"
        cases.append({"case_id": cid, "vessel_id": vessel["id"], "V_m3": vessel["volume_m3"],
                      "Cwall_J_K": vessel["wall_heat_capacity_J_K"], "liquid_volume_fraction": fill,
                      "Tamb_K": T, "UA_W_K": UA, "q_kg_s": qg / 1000,
                      "ml0_kg": ml0, "mv0_kg": mv0, "m0_kg": ml0 + mv0})
    return cases


def choose_pilot(cases):
    targets = [("V12L", .5, 20, 5, 1), ("V12L", .5, 0, 5, 1),
               ("V0071L", .2, 20, 0, 5), ("V0071L", .2, 20, 15, .2),
               ("V0071L", .2, 20, 30, 2), ("V24L", .8, -10, 30, .5)]
    return [next(c for c in cases if c["vessel_id"] == v and c["liquid_volume_fraction"] == f
                 and abs(c["Tamb_K"] - 273.15 - T) < 1e-6 and c["UA_W_K"] == UA
                 and abs(c["q_kg_s"] * 1000 - q) < 1e-5) for v, f, T, UA, q in targets]


def integrate(cfg, table, cases, dt, stop_pressure=None):
    """RK4 T and heat/enthalpy quadratures; analytic m, conservative stop.

    Keep the first node below source-side minimum pressure as crossing bracket.
    Inactive columns become NaN. A pressure failure is not a numerical failure.
    """
    model = TankModel(table, cases)
    n = len(cases)
    N = round(cfg["duration_s"] / dt)
    if abs(N * dt - cfg["duration_s"]) > 1e-9:
        raise ValueError("dt must exactly divide duration")
    ts = np.arange(N + 1) * dt
    stop_p = np.full(n, min(p for _, p in thresholds(cfg))) if stop_pressure is None else np.array(stop_pressure)
    T, Q, H = model.Ta.copy(), np.zeros(n), np.zeros(n)
    arr = {k: np.full((N + 1, n), np.nan) for k in FIELDS}
    end_reason = np.full(n, "duration_complete", dtype=object)
    active = np.ones(n, dtype=bool)
    min_UT, max_volume = float("inf"), 0.0

    def record(k, mask):
        nonlocal min_UT, max_volume
        m = model.m0 - model.q * ts[k]
        # Safe values on inactive entries prevent EOS evaluation outside domain.
        safe_T = np.where(mask, T, model.Ta)
        safe_m = np.where(mask, m, model.m0)
        d = model.state(safe_T, safe_m)
        min_UT = min(min_UT, float(np.min(d["UT"][mask]))) if np.any(mask) else min_UT
        max_volume = max(max_volume, float(np.max(d["volume_resid"][mask]))) if np.any(mask) else max_volume
        for name in FIELDS:
            vals = Q if name == "Qin_J" else H if name == "Hout_J" else d[name]
            arr[name][k, mask] = vals[mask]
        return d

    d = record(0, active)
    fail = d["p_Pa"] < stop_p
    active[fail] = False
    end_reason[fail] = "initial_pressure_below_source_threshold"
    for k in range(N):
        if not np.any(active):
            break
        t = ts[k]
        enough = model.m0 - model.q * (t + dt) > cfg["minimum_remaining_mass_kg"]
        active[active & ~enough] = False
        end_reason[~enough & (end_reason == "duration_complete")] = "inventory_domain_stop"
        if not np.any(active):
            break
        # Evaluate every vector with valid dummy states for inactive cases.
        def rhs(Tstage, tstage):
            Tstage = np.where(active, Tstage, model.Ta)
            mstage = np.where(active, model.m0 - model.q * tstage, model.m0)
            valid = (Tstage >= table.lo) & (Tstage <= table.hi)
            if not np.all(valid[active]):
                bad = np.flatnonzero(active & ~valid)
                raise RuntimeError(f"RK stage left frozen temperature domain at t={tstage}: {[cases[i]['case_id'] for i in bad]}")
            vals = model.rhs(Tstage, mstage)
            return [np.where(active, v, 0.0) for v in vals]
        k1 = rhs(T, t)
        k2 = rhs(T + dt * k1[0] / 2, t + dt / 2)
        k3 = rhs(T + dt * k2[0] / 2, t + dt / 2)
        k4 = rhs(T + dt * k3[0], t + dt)
        for i, state in enumerate((T, Q, H)):
            state[active] += dt * (k1[i][active] + 2*k2[i][active] + 2*k3[i][active] + k4[i][active]) / 6
        d = record(k + 1, active)
        fail = active & (d["p_Pa"] < stop_p)
        active[fail] = False
        end_reason[fail] = "source_pressure_threshold_crossed"
    return {"time_s": ts, "case_id": np.array([c["case_id"] for c in cases]), **arr,
            "end_reason": end_reason, "min_UT_J_K": min_UT, "max_volume_residual_relative": max_volume}


def crossing(t, vals, level, descending=True):
    good = np.isfinite(vals)
    t, v = t[good], vals[good]
    hit = np.flatnonzero(v < level if descending else v >= level)
    if not len(hit):
        return None
    j = int(hit[0])
    if j == 0:
        return float(t[0])
    return float(t[j-1] + (level - v[j-1]) * (t[j] - t[j-1]) / (v[j] - v[j-1]))


def summaries(cfg, cases, raw):
    rows = []
    for i, c in enumerate(cases):
        inds = np.flatnonzero(np.isfinite(raw["T_K"][:, i]))
        j = int(inds[-1])
        tlast = raw["time_s"][j]
        used = c["q_kg_s"] * tlast
        row = {**c, "last_model_time_s": float(tlast), "end_reason": str(raw["end_reason"][i]),
               "last_T_K": float(raw["T_K"][j, i]), "last_p_bar_abs": float(raw["p_Pa"][j, i] / 1e5),
               "last_ml_kg": float(raw["ml_kg"][j, i]), "last_mv_kg": float(raw["mv_kg"][j, i]),
               "withdrawn_to_last_model_time_kg": float(used),
               "liquid_to_vapor_to_last_model_time_kg": float(used + raw["mv_kg"][j, i] - c["mv0_kg"]),
               "inventory_only_600s_flow_g_s": c["m0_kg"] / cfg["duration_s"] * 1000,
               "demand_600s_kg": c["q_kg_s"] * cfg["duration_s"],
               "chemical_input_comparison_kW": c["q_kg_s"] * cfg["propane_LHV_J_kg"] / 1000,
               "first_liquid_exhaustion_s": crossing(raw["time_s"], raw["phase_margin_kg"][:, i], 0.0)}
        for g, pmin in thresholds(cfg):
            tag = f"out{g:g}bar_g_assumed"
            t_cross = crossing(raw["time_s"], raw["p_Pa"][:, i], pmin)
            row[f"crossing_s_{tag}"] = t_cross
            row[f"conditional_600s_pass_{tag}"] = bool(t_cross is None and tlast >= cfg["duration_s"]
                                                        and raw["p_Pa"][j, i] >= pmin)
        rows.append(row)
    return rows


def raw_checks(cfg, raw, cases):
    m0 = np.array([c["m0_kg"] for c in cases])[None, :]
    q = np.array([c["q_kg_s"] for c in cases])[None, :]
    t = raw["time_s"][:, None]
    mr = raw["m_kg"] - m0 + q*t
    er = raw["U_J"] - raw["U_J"][0] - raw["Qin_J"] + raw["Hout_J"]
    # Dynamic scale excludes arbitrary initial absolute U. The floor is only 1J.
    scale = np.maximum.reduce([np.ones_like(er), np.abs(raw["U_J"]-raw["U_J"][0]),
                               np.abs(raw["Qin_J"]), np.abs(raw["Hout_J"])])
    shift = cfg["enthalpy_reference_shift_J_kg"]
    shifted = ((raw["U_J"] + shift*raw["m_kg"]) - (raw["U_J"][0] + shift*m0)
               - raw["Qin_J"] + raw["Hout_J"] + shift*q*t)
    return {"mass_balance_absolute_kg_max": float(np.nanmax(np.abs(mr))),
            "dynamic_energy_closure_relative_max": float(np.nanmax(np.abs(er)/scale)),
            "dynamic_energy_closure_absolute_J_max": float(np.nanmax(np.abs(er))),
            "reference_shift_energy_closure_difference_J_max": float(np.nanmax(np.abs(shifted-er))),
            "two_phase_volume_residual_relative_max": float(raw["max_volume_residual_relative"]),
            "minimum_total_thermal_capacity_J_K": float(raw["min_UT_J_K"])}


def refine_comparison(cfg, cases, coarse, fine):
    # Common times include the last crossing bracket retained by each solver.
    ratio = round((coarse["time_s"][1]-coarse["time_s"][0])/(fine["time_s"][1]-fine["time_s"][0]))
    vals = {}
    vals["T_max_K"] = float(np.nanmax(np.abs(coarse["T_K"] - fine["T_K"][::ratio])))
    vals["p_relative_max"] = float(np.nanmax(np.abs(coarse["p_Pa"]-fine["p_Pa"][::ratio])/fine["p_Pa"][::ratio]))
    vals["liquid_mass_over_initial_max"] = float(np.nanmax(np.abs(coarse["ml_kg"]-fine["ml_kg"][::ratio]) / np.array([c["m0_kg"] for c in cases])))
    cr, fr = summaries(cfg, cases, coarse), summaries(cfg, cases, fine)
    deltas = []
    for r1, r2 in zip(cr, fr):
        for g, _ in thresholds(cfg):
            key = f"crossing_s_out{g:g}bar_g_assumed"
            if r1[key] is not None and r2[key] is not None:
                deltas.append(abs(r1[key]-r2[key]))
    vals["pressure_crossing_time_max_s"] = float(max(deltas, default=0.0))
    return vals


def property_checks(table):
    errors = []
    identities = []
    # Half cells challenge interpolation; selected initial points also included.
    tests = np.r_[np.linspace(table.lo + table.spacing/2, table.hi-table.spacing/2, 101), [253.15, 263.15, 273.15, 293.15]]
    for T in tests:
        ref = direct_sat(float(T))
        got = table.at(np.array([T]))
        for k in ("p", "rl", "rg", "ul", "ug", "hl", "hg"):
            errors.append(abs(float(got[k][0])-ref[k])/max(abs(ref[k]), 1))
        vl, vg = 1/ref["rl"], 1/ref["rg"]
        Um = ref["ul"] - vl*(ref["ug"]-ref["ul"])/(vg-vl)
        identities.append(abs((ref["hg"]-Um) - (ref["hg"]-ref["hl"])/(1-ref["rg"]/ref["rl"])) / abs(ref["hg"]-Um))
    return {"saturation_interpolation_property_relative_max": float(max(errors)),
            "saturation_thermodynamic_identity_relative_max": float(max(identities)),
            "direct_HEOS_test_temperatures_count": len(tests)}


def thermal_requirements(cfg):
    rows = []
    for g, pmin in thresholds(cfg):
        Tmin = brentq(lambda T: direct_sat(T)["p"]-pmin, 230, 300, xtol=1e-10)
        d = direct_sat(Tmin)
        hfg = d["hg"] - d["hl"]
        heff = hfg/(1-d["rg"]/d["rl"])
        for TaC, qg in itertools.product(cfg["ambient_and_initial_temperature_C"], cfg["candidate_withdrawal_g_s_assumed"]):
            delta = TaC + 273.15 - Tmin
            rows.append({"outlet_bar_g_assumed": g, "minimum_cylinder_bar_abs": pmin/1e5,
                         "saturated_T_min_C": Tmin-273.15, "ambient_C": TaC, "q_g_s": qg,
                         "hfg_J_kg": hfg, "exact_isothermal_heat_per_kg_out_J_kg": heff,
                         "simple_mdot_hfg_W": qg/1000*hfg, "exact_isothermal_heat_W": qg/1000*heff,
                         "steady_UA_required_W_K": qg/1000*heff/delta if delta > 0 else None,
                         "steady_isothermal_feasible_at_ambient": delta > 0,
                         "interpretation": "thermal steady-state requirement only; finite600s may use sensible storage; not an installed heater recommendation"})
    return rows


def capacities(cfg, table, cases, dt):
    base = [c for c in cases if abs(c["q_kg_s"]-.0002) < 1e-12]
    capcases, ps, labels = [], [], []
    for c, (g, p) in itertools.product(base, thresholds(cfg)):
        capcases.append(dict(c))
        ps.append(p)
        labels.append(g)
    ps = np.array(ps)
    lo = np.zeros(len(capcases))
    hi = np.full(len(capcases), cfg["capacity_bisection"]["flow_upper_g_s"]/1000)
    initial_p = np.array([float(table.at(np.array([c["Tamb_K"]]))["p"][0]) for c in capcases])
    impossible = initial_p < ps

    def feasible(qs):
        cs = [{**c, "q_kg_s": float(q)} for c, q in zip(capcases, qs)]
        raw = integrate(cfg, table, cs, dt, stop_pressure=ps)
        return np.isfinite(raw["p_Pa"][-1]) & (raw["p_Pa"][-1] >= ps)

    upper_censored = feasible(hi) & ~impossible
    for _ in range(cfg["capacity_bisection"]["iterations"]):
        mid = (lo+hi)/2
        ok = feasible(mid) & ~impossible
        lo = np.where(ok, mid, lo)
        hi = np.where(ok, hi, mid)
    lo[impossible], hi[impossible] = 0.0, 0.0
    qmax = cfg["capacity_bisection"]["flow_upper_g_s"]/1000
    lo[upper_censored], hi[upper_censored] = qmax, qmax
    rows = []
    for i, c in enumerate(capcases):
        rows.append({"vessel_id": c["vessel_id"], "V_m3": c["V_m3"], "Cwall_J_K": c["Cwall_J_K"],
                     "liquid_volume_fraction": c["liquid_volume_fraction"], "ambient_C": c["Tamb_K"]-273.15,
                     "UA_W_K_assumed": c["UA_W_K"], "outlet_bar_g_assumed": labels[i],
                     "minimum_cylinder_bar_abs": ps[i]/1e5, "capacity_lower_g_s": float(lo[i]*1000),
                     "capacity_upper_g_s": float(hi[i]*1000), "upper_censored_at_search_max": bool(upper_censored[i]),
                     "initial_pressure_insufficient": bool(impossible[i]),
                     "capacity_lower_kg_h": float(lo[i]*3600), "fuel_600s_at_lower_kg": float(lo[i]*cfg["duration_s"]),
                     "chemical_input_at_lower_kW": float(lo[i]*cfg["propane_LHV_J_kg"]/1000),
                     "nominal_regulator_12kg_h_unverified_curve": bool(lo[i]*3600 <= cfg["regulator_link"]["nominal_capacity_kg_h"])})
    return rows


def selected_traces(out, cfg, cases, raw):
    out.mkdir(exist_ok=True)
    selected_ids = {c["case_id"] for c in choose_pilot(cases)}
    selected_ids.update(c["case_id"] for c in cases if c["vessel_id"] == "V0071L" and c["liquid_volume_fraction"] == .2
                        and c["Tamb_K"] == 293.15 and c["UA_W_K"] == 15 and c["q_kg_s"] == .005)
    ids = []
    for i, c in enumerate(cases):
        if c["case_id"] not in selected_ids:
            continue
        rows = [{"time_s": float(t), **{f: float(raw[f][k, i]) for f in FIELDS}}
                for k, t in enumerate(raw["time_s"]) if np.isfinite(raw["T_K"][k, i])]
        write_csv(out / (c["case_id"] + ".csv"), rows)
        ids.append(c["case_id"])
    return ids


def failure_pair(cfg, rows):
    def get(q):
        return next(r for r in rows if r["vessel_id"] == "V0071L" and r["liquid_volume_fraction"] == .2
                    and r["Tamb_K"] == 293.15 and r["UA_W_K"] == 15 and abs(r["q_kg_s"]-q)<1e-12)
    bad, changed = get(.005), get(.0002)
    key = "conditional_600s_pass_out0.5bar_g_assumed"
    return {"failure_kind": "physical prescribed-demand scenario, not intentionally induced numerical failure",
            "original_failed_case": bad, "changed_case": changed,
            "only_changed_input": {"q_kg_s": [.005, .0002]},
            "diagnosis": "Compare600s inventory-only bound with imposed demand and first regulator-inlet pressure crossing. Same vessel/temperature/fill/UA/gates retained.",
            "failure_then_pass_confirmed": bool(not bad[key] and changed[key])}


def author_gates(gates, checks, refinements, propertygrid, caps, capfine):
    items = []
    def add(name, value, bound):
        items.append({"name": name, "value": value, "bound": bound, "pass": bool(value <= bound)})
    for key in ("mass_balance_absolute_kg_max", "dynamic_energy_closure_relative_max",
                "reference_shift_energy_closure_difference_J_max", "two_phase_volume_residual_relative_max",
                "saturation_interpolation_property_relative_max", "saturation_thermodynamic_identity_relative_max"):
        add(key, checks[key], gates[key])
    add("positive_minimum_total_thermal_capacity", -checks["minimum_total_thermal_capacity_J_K"], 0)
    if refinements:
        rr = refinements["2s_vs_1s"]
        for metric, gkey in (("T_max_K", "time_refinement_2s_vs_1s_common_states_T_max_K"),
                             ("p_relative_max", "time_refinement_2s_vs_1s_common_states_p_relative_max"),
                             ("liquid_mass_over_initial_max", "time_refinement_2s_vs_1s_liquid_mass_over_initial_mass_max"),
                             ("pressure_crossing_time_max_s", "time_refinement_2s_vs_1s_pressure_crossing_time_max_s")):
            add("2s_vs_1s_"+metric, rr[metric], gates[gkey])
        add("propertygrid_T_max_K", propertygrid["T_max_K"], gates["property_grid_0p1_vs_0p05_K_temperature_max_K"])
        add("propertygrid_p_relative_max", propertygrid["p_relative_max"], gates["property_grid_0p1_vs_0p05_K_pressure_relative_max"])
        widths = [r["capacity_upper_g_s"]-r["capacity_lower_g_s"] for r in caps]
        add("capacity_bisection_bracket_width_g_s", max(widths), gates["capacity_bisection_bracket_width_g_s_max"])
        diffs = [abs(r["capacity_lower_g_s"]-s["capacity_lower_g_s"]) for r,s in zip(caps,capfine)]
        scaled = [d/max(s["capacity_lower_g_s"],gates["capacity_relative_denominator_floor_g_s"]) for d,s in zip(diffs,capfine)]
        add("capacity_dt2_vs_dt1_absolute_g_s", max(diffs), gates["capacity_refinement_absolute_g_s_max"])
        add("capacity_dt2_vs_dt1_relative", max(scaled), gates["capacity_refinement_relative_max"])
    return {"status": "PASS" if all(i["pass"] for i in items) else "FAIL", "items": items,
            "not_validated": ["actual cylinder600s performance", "actual regulator droop/flow", "commercial LPG composition", "engine demand/combustion/thrust"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("pilot", "campaign"), required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    started = time.time()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    cfg = json.loads((HERE/"inputs.json").read_text())
    gates = json.loads((HERE/"gates.json").read_text())
    write_json(out/"inputs_frozen.json", cfg)
    write_json(out/"gates_frozen.json", gates)
    write_json(out/"started.json", {"mode": args.mode, "command": sys.argv, "code_sha256": sha(__file__),
                                    "inputs_sha256": sha(HERE/"inputs.json"), "gates_sha256": sha(HERE/"gates.json")})
    try:
        table = Saturation(cfg["saturation_table"], cfg["saturation_table"]["base_spacing_K"])
        table.export(out/"saturation_properties_0p1K.csv")
        cases = build_cases(cfg, table)
        refinements, gridcheck, caps, capfine = {}, {}, [], []
        if args.mode == "pilot":
            cases = choose_pilot(cases)
            dt = cfg["pilot"]["timestep_s"]
            if cfg["duration_s"]/dt > cfg["pilot"]["maximum_steps"]:
                raise ValueError("pilot frozen step cap exceeded")
            raw = integrate(cfg, table, cases, dt)
        else:
            raw4 = integrate(cfg, table, cases, 4.0)
            raw2 = integrate(cfg, table, cases, 2.0)
            raw = integrate(cfg, table, cases, 1.0)
            refinements = {"4s_vs_2s": refine_comparison(cfg,cases,raw4,raw2),
                           "2s_vs_1s": refine_comparison(cfg,cases,raw2,raw)}
            fine = Saturation(cfg["saturation_table"], cfg["saturation_table"]["refined_spacing_K"])
            fine.export(out/"saturation_properties_0p05K.csv")
            # All cases, including phase crossings and initial pressure failures.
            rawgrid = integrate(cfg, fine, cases, 1.0)
            gridcheck = refine_comparison(cfg,cases,raw,rawgrid)
            caps = capacities(cfg, table, cases, cfg["capacity_bisection"]["timestep_s"])
            capfine = capacities(cfg, fine, cases, 1.0)
            write_csv(out/"capacity_600s.csv", caps)
            write_csv(out/"capacity_600s_refined.csv", capfine)
            write_json(out/"refinement_checks.json", {"time": refinements, "property_grid": gridcheck})
            del raw4, raw2, rawgrid
        rows = summaries(cfg,cases,raw)
        write_csv(out/"case_index.csv", cases)
        write_csv(out/("summary_dt4.csv" if args.mode == "pilot" else "summary_dt1.csv"), rows)
        np.savez_compressed(out/("raw_dt4.npz" if args.mode == "pilot" else "raw_dt1.npz"),
                            **{k:v for k,v in raw.items() if k not in ("end_reason",)})
        trace_ids = selected_traces(out/"selected_traces",cfg,cases,raw) if args.mode == "campaign" else []
        checks = {**raw_checks(cfg,raw,cases), **property_checks(table)}
        check_status = author_gates(gates, checks, refinements, gridcheck, caps, capfine)
        write_json(out/"checks.json", {"metrics": checks, "author_numerical_gates": check_status})
        write_csv(out/"thermal_requirements.csv", thermal_requirements(cfg))
        if args.mode == "campaign":
            write_json(out/"failure_and_changed_input.json", failure_pair(cfg, rows))
        write_json(out/"run_manifest.json", {"mode":args.mode,"command":sys.argv,"wall_time_s":time.time()-started,
                  "python":platform.python_version(),"CoolProp":CoolProp.__version__,"CoolProp_gitrevision":CoolProp.__gitrevision__,
                  "NumPy":np.__version__,"SciPy":scipy.__version__,"cases":len(cases),"trace_ids":trace_ids,
                  "code_sha256":sha(__file__),"inputs_sha256":sha(HERE/"inputs.json"),"gates_sha256":sha(HERE/"gates.json"),
                  "physical_candidate_failures_are_not_numerical_failures":True,
                  "output_bytes_before_manifest":sum(p.stat().st_size for p in out.rglob("*") if p.is_file()),
                  "author_numerical_status":check_status["status"]})
        print(json.dumps({"mode":args.mode,"cases":len(cases),"wall_time_s":time.time()-started,
                          "numerical_status":check_status["status"],"out":str(out)}),flush=True)
        return 0 if check_status["status"] == "PASS" else 2
    except Exception as exc:
        import traceback
        write_json(out/"failure.json", {"error_type":type(exc).__name__,"error":str(exc),"traceback":traceback.format_exc(),
                                        "wall_time_s":time.time()-started,"code_sha256":sha(__file__)})
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
