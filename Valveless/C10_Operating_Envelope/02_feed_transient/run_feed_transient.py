#!/usr/bin/env python3
"""C10 distributed feed acoustic diagnostic. Root-serialized execution only.

No engine pressure trace, fuel requirement, regulator curve, hot rating, or
self-excited combustion is inferred. All output is written in a new --out.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import shutil
import time
from collections import deque
from pathlib import Path

import numpy as np
import scipy
from scipy.integrate import simpson
from scipy.optimize import brentq

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def default(x):
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, complex):
        return {"real": x.real, "imag": x.imag}
    raise TypeError(type(x).__name__)


def json_text(obj, indent=None):
    return json.dumps(obj, indent=indent, ensure_ascii=False,
                      allow_nan=False, default=default)


def js(path, obj):
    Path(path).write_text(json_text(obj,indent=2)+"\n")


def csvout(path, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with Path(path).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def load():
    inp = json.loads((HERE/"inputs.json").read_text())
    gates = json.loads((HERE/"gates.json").read_text())
    props_path = (HERE/inp["property_source"]).resolve()
    models_path = (HERE/inp["catalog_model_source"]).resolve()
    curves_path = (HERE/inp["catalog_source"]).resolve()
    gas = json.loads(props_path.read_text())["propane"]
    gas["c"] = math.sqrt(gas["gamma"]*gas["R"]*gas["T"])
    gas["h0"] = gas["cp"]*gas["T"]
    models = {m["sku"]: m for m in json.loads(models_path.read_text())}
    curves = {m["sku"]: m for m in json.loads(curves_path.read_text())["catalog_records"]}
    calibration_path = (HERE/"../../C9_Component_Selection/04_system_simulation/input_proposal.json").resolve()
    sources = {str(p): sha(p) for p in [props_path, models_path, curves_path,
               calibration_path, HERE/"inputs.json", HERE/"gates.json",
               HERE/"MODEL_PLAN_KO.md", HERE/"check_preflight.py",
               (HERE/"../00_basis/common_parameters.json").resolve(), Path(__file__)]}
    return inp, gates, gas, models, curves, sources


def positive_flux(pu, pd, gas):
    if pd >= pu:
        return 0.0
    g, R, T = gas["gamma"], gas["R"], gas["T"]
    r = pd/pu
    rc = (2/(g+1))**(g/(g-1))
    if r <= rc:
        return pu*math.sqrt(g/(R*T))*(2/(g+1))**((g+1)/(2*(g-1)))
    difference = -r**(2/g)*math.expm1((g-1)/g*math.log(r))
    return pu*math.sqrt(2*g/(R*T*(g-1))*max(0., difference))


def meter(pl, pr, gas, model):
    if min(pl, pr) <= 0:
        raise ValueError("Non-positive absolute pressure; no clipping permitted")
    donor, receiver, sign = (pl, pr, 1.) if pl >= pr else (pr, pl, -1.)
    area = float(np.interp(donor, model["all14_p0_knots_Pa_abs"],
                           model["all14_CdA_knots_m2"]))
    return sign*area*positive_flux(donor, receiver, gas)


def darcy(q, D, mu, rough):
    Re = 4*abs(q)/(math.pi*D*mu)
    if Re < 100.:
        return 64/max(Re, 1e-100)
    a = (2.457*math.log(1/((7/Re)**.9+.27*rough/D)))**16
    b = (37530/Re)**16
    return 8*((8/Re)**12+1/(a+b)**1.5)**(1/12)


def lineS(q, line, gas):
    if q == 0:
        return 0.
    D, length = line["ID_m"], line["L_m"]
    area = math.pi*D*D/4
    f = darcy(q, D, gas["mu"], line["roughness_m_assumed"])
    return (f*length/D+line["K_assumed"])*gas["R"]*gas["T"]*q*q/area**2


def equilibrium(case, inp, gas, model):
    ps, pb = inp["ambient_p_Pa_abs"]+case["source_gauge_Pa"], inp["ambient_p_Pa_abs"]
    hose = dict(inp["hose"])
    lance = dict(inp["lance"], ID_m=case["lance_ID_m"], L_m=case["lance_L_m"])

    def pressures(q):
        hs, ls = lineS(q, hose, gas), lineS(q, lance, gas)
        if ps*ps <= hs:
            return None
        ph = math.sqrt(ps*ps-hs)
        if case["layout"] == "near_tip":
            if ph*ph <= ls:
                return None
            pt = math.sqrt(ph*ph-ls)
            return (ps, ph), (ph, pt), pt, pb
        pl = math.sqrt(pb*pb+ls)
        return (ps, ph), (pl, pb), ph, pl

    def residual(q):
        states = pressures(q)
        return -q if states is None else meter(states[2], states[3], gas, model)-q

    hi = meter(ps, pb, gas, model)*1.01
    q = brentq(residual, 0., hi, xtol=1e-17, rtol=1e-13)
    hp, lp, pu, pd = pressures(q)
    rc = (2/(gas["gamma"]+1))**(gas["gamma"]/(gas["gamma"]-1))
    eq = {"q0_kg_s": q, "source_Pa_abs": ps, "chamber_mean_Pa_abs": pb,
          "hose_p_in_out_Pa_abs": hp, "lance_p_in_out_Pa_abs": lp,
          "meter_up_Pa_abs": pu, "meter_down_Pa_abs": pd,
          "mean_meter_choked": pd/pu <= rc, "critical_pressure_ratio": rc,
          "stationary_nozzle_relative_residual": abs(residual(q))/q,
          "line_p2_relative_residual": max(abs(hp[0]**2-hp[1]**2-lineS(q, hose, gas))/ps**2,
                abs(lp[0]**2-lp[1]**2-lineS(q, lance, gas))/ps**2),
          "mean_line_pressure_spread_fraction": max((hp[0]-hp[1])/np.mean(hp),
                                                       (lp[0]-lp[1])/np.mean(lp)),
          "hose": hose, "lance": lance}
    for key, line, ends in [("hose", hose, hp), ("lance", lance, lp)]:
        A = math.pi*line["ID_m"]**2/4
        rho = float(np.mean(ends))/(gas["R"]*gas["T"])
        eps = q*1e-5

        def dploss(qtest):
            return lineS(qtest, line, gas)/(2*rho*gas["R"]*gas["T"])

        eq[key+"_R_total"] = (dploss(q+eps)-dploss(q-eps))/(2*eps)
        eq[key+"_rho_base"] = rho
        eq[key+"_mean_Mach"] = q/(min(ends)/(gas["R"]*gas["T"])*A*gas["c"])
    return eq


class Network:
    def __init__(self, case, inp, gas, model, hose_edges):
        self.case, self.inp, self.gas, self.model = case, inp, gas, model
        self.eq = equilibrium(case, inp, gas, model)
        eq, c = self.eq, gas["c"]
        nh = int(hose_edges)
        nl = max(4, round(nh*eq["lance"]["L_m"]/eq["hose"]["L_m"]))
        remote = case["layout"] == "cold_remote"
        self.remote = remote
        # Pressure nodes include physical half-cell end volumes.
        hnodes = np.arange(nh+1)
        lnodes = np.arange(nh+int(remote), nh+int(remote)+nl+1)
        self.n = int(lnodes[-1]+1)
        C, W, pbase, volumes = [np.zeros(self.n) for _ in range(4)]
        src, dst, inert, resist, areas, rbase, erho = [[] for _ in range(7)]
        self.lines = []
        rho_up = eq["source_Pa_abs"]/(gas["R"]*gas["T"])
        rho_down = eq["chamber_mean_Pa_abs"]/(gas["R"]*gas["T"])
        self.rho_up, self.rho_down = rho_up, rho_down
        for name, count, nodes, ends, ref in [
                ("hose", nh, hnodes, eq["hose_p_in_out_Pa_abs"], rho_up),
                ("lance", nl, lnodes, eq["lance_p_in_out_Pa_abs"], rho_down if remote else rho_up)]:
            line = eq[name]
            A, dx = math.pi*line["ID_m"]**2/4, line["L_m"]/count
            v = np.full(count+1, A*dx)
            v[[0,-1]] *= .5
            C[nodes] += v/c**2
            W[nodes] += v/c**2/ref
            volumes[nodes] += v
            pbase[nodes] = np.sqrt(np.linspace(ends[0]**2, ends[1]**2, count+1))
            self.lines.append({"name": name, "nodes": nodes.tolist(), "N_edges": count,
                 "dx_m": dx, "A_m2": A, "rho_reference_kg_m3": ref,
                 "base_pressure_endpoints_Pa_abs": ends})
            src.extend(nodes[:-1]); dst.extend(nodes[1:])
            inert.extend([dx/A]*count)
            resist.extend([eq[name+"_R_total"]/count]*count)
            areas.extend([A]*count)
            rbase.extend([eq[name+"_rho_base"]]*count)
            erho.extend([ref]*count)
        self.C, self.W, self.pbase, self.volumes = C, W, pbase, volumes
        self.src, self.dst = np.array(src), np.array(dst)
        self.L, self.R = np.array(inert), np.array(resist)
        self.A, self.rbase, self.erho = np.array(areas), np.array(rbase), np.array(erho)
        self.up, self.down, self.tip = int(hnodes[-1]), int(lnodes[0]), int(lnodes[-1])
        self.meter_up_node = self.up if remote else self.tip
        self.chalf = C[self.tip] if remote else 0.
        self.min_dx = min(line["dx_m"] for line in self.lines)
        self.q0 = eq["q0_kg_s"]

    def forcing(self, t):
        f, a, pa = self.case["f_Hz"], self.case["amplitude_a"], self.inp["ambient_p_Pa_abs"]
        tr = self.inp["ramp_cycles"]/f
        if t < tr:
            ramp = .5*(1-math.cos(math.pi*t/tr))
            dramp = .5*math.pi/tr*math.sin(math.pi*t/tr)
        else:
            ramp, dramp = 1., 0.
        sine, cosine = math.sin(2*math.pi*f*t), math.cos(2*math.pi*f*t)
        return pa*a*ramp*sine, pa*a*(dramp*sine+ramp*2*math.pi*f*cosine)

    def pressure(self, t, state):
        p = state[:self.n].copy()
        p[0] = 0.
        if self.remote:
            p[self.tip] = self.forcing(t)[0]
        return p

    def boundary(self, t, p, q):
        pbpert, dpbdt = self.forcing(t)
        pup = self.eq["meter_up_Pa_abs"]+p[self.meter_up_node]
        pdownpert = p[self.down] if self.remote else pbpert
        pdn = self.eq["meter_down_Pa_abs"]+pdownpert
        qm = meter(pup, pdn, self.gas, self.model)
        qt = self.q0+q[-1]-self.chalf*dpbdt if self.remote else qm
        return qm, qt, pbpert, dpbdt, pup, pdn, pdownpert

    def rhs(self, t, state):
        p, q = self.pressure(t, state), state[self.n:]
        qm = self.boundary(t, p, q)[0]-self.q0
        net = (np.bincount(self.dst, weights=q, minlength=self.n)
               -np.bincount(self.src, weights=q, minlength=self.n))
        net[self.meter_up_node] -= qm
        if self.remote:
            net[self.down] += qm
        dp = net/self.C
        dp[0] = 0.
        if self.remote:
            dp[self.tip] = self.forcing(t)[1]
        dq = (p[self.src]-p[self.dst]-self.R*q)/self.L
        return np.concatenate((dp, dq))

    def fix(self, t, state):
        state[0] = 0.
        if self.remote:
            state[self.tip] = self.forcing(t)[0]

    def record(self, t, state):
        p, q = self.pressure(t, state), state[self.n:]
        qm, qt, b, db, pu, pd, pdpert = self.boundary(t, p, q)
        m = float(self.C@p)
        E = .5*float(self.W@(p*p)+(self.L/self.erho)@(q*q))
        qmp = qm-self.q0
        workb = -b*(qt-self.q0)/self.rho_down
        workm = qmp*(p[self.meter_up_node]/self.rho_up-pdpert/self.rho_down)
        diss = float((self.R/self.erho)@(q*q))
        # Isentropic density perturbation, not constant-T density reconstruction.
        rho = self.rbase+(p[self.src]+p[self.dst])/(2*self.gas["c"]**2)
        node_rho = self.pbase/(self.gas["R"]*self.gas["T"])+p/self.gas["c"]**2
        min_rho = min(float(np.min(rho)), float(np.min(node_rho)))
        if min_rho <= 0:
            raise ValueError("Non-positive acoustic density; no clipping permitted")
        Mach = float(np.max(np.abs(self.q0+q)/(rho*self.A*self.gas["c"])))
        return np.array([t, self.inp["ambient_p_Pa_abs"]+b,
             self.q0+q[0], qm, qt, pu, pd, m, self.gas["h0"]*m,
             E, workb, workm, diss, float(np.max(np.abs(p)/self.pbase)), Mach,
             min(float(np.min(self.pbase+p)), self.inp["ambient_p_Pa_abs"]+b),
             self.q0+q[-1], self.chalf*db, min_rho,
             max(float(np.max(self.pbase+p)), self.inp["ambient_p_Pa_abs"]+b),
             0.])  # Source perturbation pressure is exactly zero.

    def metadata(self):
        return {"case": self.case, "equilibrium": self.eq, "n_pressure_nodes": self.n,
          "C_kg_Pa": self.C, "node_energy_weight_C_over_rho": self.W,
          "node_volume_m3": self.volumes, "node_base_pressure_Pa_abs": self.pbase,
          "edge_src": self.src, "edge_dst": self.dst,
          "L_Pa_s2_kg": self.L, "R_Pa_s_kg": self.R,
          "edge_A_m2": self.A, "edge_base_density_kg_m3": self.rbase,
          "edge_energy_reference_density_kg_m3": self.erho,
          "meter_up_node": self.meter_up_node, "meter_down_node": self.down if self.remote else None,
          "tip_node": self.tip, "tip_half_cell_C_kg_Pa": self.chalf,
          "lines": self.lines, "rho_energy_up_kg_m3": self.rho_up,
          "rho_energy_down_kg_m3": self.rho_down}


FIELDS = ["t_s", "pb_Pa_abs", "qsource_kg_s", "qmeter_kg_s", "qtip_kg_s",
    "meter_p_up_Pa_abs", "meter_p_down_Pa_abs", "delta_m_kg", "delta_U_linear_J",
    "E_acoustic_J", "chamber_acoustic_work_W", "meter_acoustic_drop_work_W",
    "friction_acoustic_dissipation_W", "max_pressure_perturbation_fraction",
    "max_total_Mach", "min_pressure_Pa_abs", "q_last_edge_kg_s", "tip_halfcell_storage_flow_kg_s",
    "min_density_kg_m3", "max_pressure_Pa_abs", "source_acoustic_work_W"]


def rk4(rhs, t, y, dt):
    k1 = rhs(t, y)
    k2 = rhs(t+dt/2, y+dt*k1/2)
    k3 = rhs(t+dt/2, y+dt*k2/2)
    k4 = rhs(t+dt, y+dt*k3)
    return y+dt/6*(k1+2*k2+2*k3+k4)


def moments(raw):
    t, q = raw[:,0], raw[:,4]
    dur = t[-1]-t[0]
    mean = float(simpson(q, x=t)/dur)
    rms = math.sqrt(max(0., float(simpson((q-mean)**2, x=t)/dur)))
    return mean, rms


def harmonic(raw, field, f):
    t, v = raw[:,0], raw[:,field]
    return 2*simpson(v*np.exp(-2j*math.pi*f*t), x=t)/(t[-1]-t[0])


def summarize(raw, net, spc, gates, run_extrema=None):
    q0, n = net.q0, 10*spc
    previous, last = raw[-2*n-1:-n], raw[-n-1:]
    m1, r1 = moments(previous)
    m2, r2 = moments(last)
    driftm = abs(m2-m1)/q0
    driftr = abs(r2-r1)/max(r2, .01*q0)
    t, dur = raw[:,0], raw[-1,0]-raw[0,0]
    massflux = raw[:,2]-raw[:,4]
    dm, mint = float(raw[-1,7]-raw[0,7]), float(simpson(massflux,x=t))
    mnorm = max(q0*dur,1e-20)
    du, hint = float(raw[-1,8]-raw[0,8]), net.gas["h0"]*mint
    hnorm = max(net.gas["h0"]*q0*dur,1e-20)
    mres, eres = abs(dm-mint)/mnorm, abs(du-hint)/hnorm
    source_work = float(simpson(raw[:,20],x=t))
    chamber_work = float(simpson(raw[:,10],x=t))
    meter_work = float(simpson(raw[:,11],x=t))
    friction_work = float(simpson(raw[:,12],x=t))
    de = float(raw[-1,9]-raw[0,9])
    work = source_work+chamber_work-meter_work-friction_work
    e_norm = max(float(simpson(np.abs(raw[:,20])+np.abs(raw[:,10])+np.abs(raw[:,11])+raw[:,12],x=t)),
                 float(np.max(raw[:,9])), 1e-24)
    ares = abs(de-work)/e_norm
    if run_extrema is None:
        run_extrema = {}
        for row in raw:
            update_run_extrema(run_extrema,row)
    maxp, maxM = run_extrema["max_pressure_perturbation_fraction"], run_extrema["max_total_Mach"]
    flags = []
    if maxp > gates["model_pressure_perturbation_fraction_max"]:
        flags.append("PRESSURE_AMPLITUDE_GT5PCT")
    if maxM > gates["model_total_Mach_max"]:
        flags.append("MACH_GT0P10")
    if net.eq["mean_line_pressure_spread_fraction"] > gates["model_mean_line_pressure_spread_fraction_max"]:
        flags.append("MEAN_LINE_PRESSURE_SPREAD_GT2PCT")
    # Catalog domain applies to the active donor, including signed reversal.
    if run_extrema["min_meter_donor_Pa_abs"] < net.model["p20_calibration_min_Pa_abs"]:
        flags.append("DONOR_OUTSIDE_CATALOG_DOMAIN")
    if run_extrema["max_meter_donor_Pa_abs"] > net.model["p20_calibration_max_Pa_abs"]:
        flags.append("DONOR_OUTSIDE_CATALOG_DOMAIN")
    if run_extrema["max_pressure_Pa_abs"] >= net.gas["dew_Pa_abs"]:
        flags.append("GAS_PHASE_LIMIT")
    positive = run_extrema["min_pressure_Pa_abs"] > 0 and run_extrema["min_density_kg_m3"] > 0
    if not positive:
        flags.append("NONPOSITIVE_PRESSURE_OR_DENSITY")
    mh = harmonic(last,4,net.case["f_Hz"])
    input_hat = -1j*net.inp["ambient_p_Pa_abs"]*net.case["amplitude_a"]
    H = mh/input_hat if input_hat else 0j
    g = net.gas["gamma"]
    total_bias = (1+(g-1)*maxM**2/2)**(g/(g-1))-1
    return {**net.case, "q0_kg_s": q0, "q_tip_mean_kg_s": m2,
       "q_tip_AC_RMS_kg_s": r2, "q_tip_min_kg_s": float(np.min(last[:,4])),
       "q_tip_max_kg_s": float(np.max(last[:,4])),
       "q_tip_positive_mean_kg_s": float(simpson(np.maximum(last[:,4],0),x=last[:,0])/(last[-1,0]-last[0,0])),
       "q_tip_reverse_mean_magnitude_kg_s": float(simpson(np.maximum(-last[:,4],0),x=last[:,0])/(last[-1,0]-last[0,0])),
       "tip_reverse_time_fraction": float(simpson((last[:,4]<0).astype(float),x=last[:,0])/(last[-1,0]-last[0,0])),
       "q_meter_min_kg_s": float(np.min(last[:,3])),
       "q_meter_max_kg_s": float(np.max(last[:,3])),
       "meter_reverse_time_fraction": float(np.mean(last[:,3]<0)),
       "H_tip_kg_s_Pa_real": H.real, "H_tip_kg_s_Pa_imag": H.imag,
       "H_tip_kg_s_Pa_abs": abs(H), "tip_harmonic_phase_deg": math.degrees(np.angle(H)),
       "peak_to_peak_line_inventory_change_kg": float(np.ptp(last[:,7])),
       "raw_window_start_s":float(t[0]), "raw_window_end_s":float(t[-1]),
       "raw_window_duration_s":float(dur),
       "previous_window_start_s":float(previous[0,0]), "previous_window_end_s":float(previous[-1,0]),
       "last_window_start_s":float(last[0,0]), "last_window_end_s":float(last[-1,0]),
       "previous_window_q_mean_kg_s":m1, "last_window_q_mean_kg_s":m2,
       "previous_window_q_AC_RMS_kg_s":r1, "last_window_q_AC_RMS_kg_s":r2,
       "period_mean_drift_normalizer_kg_s":q0,
       "period_AC_RMS_drift_normalizer_kg_s":max(r2,.01*q0),
       "mass_storage_change_kg":dm, "mass_port_integral_kg":mint,
       "mass_signed_residual_kg":dm-mint, "mass_normalizer_kg":mnorm,
       "linear_enthalpy_storage_change_J":du, "linear_enthalpy_port_integral_J":hint,
       "linear_enthalpy_signed_residual_J":du-hint, "linear_enthalpy_normalizer_J":hnorm,
       "acoustic_energy_change_J":de, "acoustic_source_work_integral_J":source_work,
       "acoustic_chamber_work_integral_J":chamber_work, "acoustic_meter_work_integral_J":meter_work,
       "acoustic_friction_integral_J":friction_work, "acoustic_net_work_integral_J":work,
       "acoustic_signed_residual_J":de-work, "acoustic_work_normalizer_J":e_norm,
       "mass_raw_simpson_residual": mres, "linear_enthalpy_raw_simpson_residual": eres,
       "acoustic_work_raw_simpson_residual": ares,
       "positive_pressure_density_pass":bool(positive),
       "stationary_nozzle_pass":net.eq["stationary_nozzle_relative_residual"]<=gates["stationary_nozzle_relative_residual_max"],
       "stationary_line_p2_pass":net.eq["line_p2_relative_residual"]<=gates["stationary_line_p2_relative_residual_max"],
       "period_mean_drift": driftm, "period_AC_RMS_drift": driftr,
       "period_window_pass": driftm <= gates["periodic_mean_q_drift_normalized_max"] and driftr <= gates["periodic_AC_RMS_q_drift_normalized_max"],
       "max_pressure_perturbation_fraction": maxp, "max_total_Mach": maxM,
       "run_extrema":run_extrema,
       "extrema_scope":"all accepted steps, including ramp and discarded earlier cycles",
       "estimated_static_total_pressure_bias_fraction": total_bias,
       "mean_line_pressure_spread_fraction": net.eq["mean_line_pressure_spread_fraction"],
       "mean_meter_choked": net.eq["mean_meter_choked"],
       "linear_domain_status": "WITHIN_STATED_LINEAR_DOMAIN" if not flags else "OUTSIDE_LINEAR_MODEL_DOMAIN",
       "domain_flags": ";".join(flags), "actual_engine_status": "MISSING_INPUT"}


def update_run_extrema(extrema, row):
    for key,index in [("max_pressure_perturbation_fraction",13), ("max_total_Mach",14),
                      ("max_pressure_Pa_abs",19)]:
        extrema[key] = max(extrema.get(key,-math.inf),float(row[index]))
    for key,index in [("min_pressure_Pa_abs",15), ("min_density_kg_m3",18),
                      ("min_q_source_kg_s",2), ("min_q_meter_kg_s",3), ("min_q_tip_kg_s",4)]:
        extrema[key] = min(extrema.get(key,math.inf),float(row[index]))
    donor = float(max(row[5],row[6]))
    extrema["min_meter_donor_Pa_abs"] = min(extrema.get("min_meter_donor_Pa_abs",math.inf),donor)
    extrema["max_meter_donor_Pa_abs"] = max(extrema.get("max_meter_donor_Pa_abs",-math.inf),donor)


def run_case(case, inp, gates, gas, model, out, hose_edges=60, CFL=.4, pilot=False, full=True):
    started = time.monotonic()
    net = Network(case, inp, gas, model, hose_edges)
    dtmax = CFL*net.min_dx/gas["c"]
    spc = int(math.ceil(1/(case["f_Hz"]*dtmax)))
    # Even samples per cycle allow raw composite Simpson without unequal endpoints.
    spc += spc % 2
    dt = 1/(spc*case["f_Hz"])
    y = np.zeros(net.n+len(net.L))
    limits = [100] if pilot else [v*spc for v in inp["period_windows"]]
    keep = min(limits[-1]+1,20*spc+1)
    ring = np.zeros((keep,len(FIELDS)))
    snapshots = deque(maxlen=2*min(spc,256)+2)
    stride = max(1, spc//256)
    ring[0] = net.record(0.,y)
    run_extrema, window_history = {}, []
    update_run_extrema(run_extrema,ring[0])
    counter, summary, raw = 0, None, None
    for target in limits:
        while counter < target:
            t = counter*dt
            y = rk4(net.rhs,t,y,dt)
            counter += 1
            t = counter*dt
            net.fix(t,y)
            if not np.all(np.isfinite(y)):
                raise ValueError("Non-finite state; no clipping")
            ring[counter % keep] = net.record(t,y)
            update_run_extrema(run_extrema,ring[counter % keep])
            if full and counter % stride == 0:
                snapshots.append((t,y.copy()))
            if counter % 1000 == 0 and time.monotonic()-started > inp["case_wall_limit_s"]:
                raise TimeoutError("case wall limit")
        count = min(counter+1,keep)
        indices = (np.arange(counter-count+1,counter+1) % keep).astype(int)
        raw = ring[indices].copy()
        if pilot:
            break
        summary = summarize(raw,net,spc,gates,run_extrema=run_extrema)
        window_history.append({"cycles_reached":counter/spc,
            **{k:summary[k] for k in ["previous_window_q_mean_kg_s","last_window_q_mean_kg_s",
                "previous_window_q_AC_RMS_kg_s","last_window_q_AC_RMS_kg_s",
                "period_mean_drift","period_AC_RMS_drift","period_window_pass"]}})
        if summary["period_window_pass"]:
            break
    if out is not None:
        out.mkdir(parents=True,exist_ok=False)
        js(out/"metadata.json", {**net.metadata(), "dt_s":dt,"steps_per_cycle":spc,
            "CFL_requested":CFL,"accepted_steps":counter,
            "cycles_reached":counter/spc,"fields":FIELDS,
            "initial_state":"stationary equilibrium, all acoustic perturbations zero",
            "run_extrema":run_extrema, "period_window_history":window_history})
        js(out/"period_window_history.json",window_history)
        np.savez_compressed(out/"raw_scalars.npz", data=raw, fields=np.array(FIELDS))
        if snapshots:
            np.savez_compressed(out/"state_snapshots.npz",
                time_s=np.array([s[0] for s in snapshots]),state=np.array([s[1] for s in snapshots]))
        if summary:
            summary.update(accepted_steps=counter, cycles_reached=counter/spc,
                           dt_s=dt, hose_edges=hose_edges, CFL=CFL,
                           wall_s=time.monotonic()-started)
            js(out/"summary.json",summary)
    return summary, raw, net, counter


def matrix(line, Rtotal, gas, f, length=None):
    length = line["L_m"] if length is None else length
    A = math.pi*line["ID_m"]**2/4
    w = 2*math.pi*f
    alpha, beta = 1j*w/A+Rtotal/line["L_m"], 1j*w*A/gas["c"]**2
    k = np.sqrt(alpha*beta)
    z = alpha/k
    ch, sh = np.cosh(k*length), np.sinh(k*length)
    return np.array([[ch,z*sh],[sh/z,ch]],dtype=complex)


def exact_response(case, inp, gas, model, profiles=False):
    eq = equilibrium(case,inp,gas,model)
    du, dd = 1e-5*eq["meter_up_Pa_abs"], 1e-5*eq["meter_down_Pa_abs"]
    pu,pd = eq["meter_up_Pa_abs"],eq["meter_down_Pa_abs"]
    gu = (meter(pu+du,pd,gas,model)-meter(pu-du,pd,gas,model))/(2*du)
    gd = (meter(pu,pd+dd,gas,model)-meter(pu,pd-dd,gas,model))/(2*dd)
    mh = matrix(eq["hose"],eq["hose_R_total"],gas,case["f_Hz"])
    ml = matrix(eq["lance"],eq["lance_R_total"],gas,case["f_Hz"])
    if case["layout"] == "near_tip":
        mt = mh@ml
        pt,qt = np.linalg.solve(np.array([[mt[0,0],mt[0,1]],[-gu,1]],complex),
                                np.array([0,gd],complex))
        lance_right = np.array([pt,qt])
        hose_right = ml@lance_right
        qm = qt
    else:
        m = np.array([[mh[0,0],mh[0,1],0],
                     [0,1,-ml[1,1]],[-gu,1,-gd*ml[0,1]]],complex)
        p1,qm,qt = np.linalg.solve(m,np.array([0,ml[1,0],gd*ml[0,0]],complex))
        hose_right,lance_right = np.array([p1,qm]),np.array([1,qt])
    result = {"H_tip":qt,"H_meter":qm,"q0":eq["q0_kg_s"],"equilibrium":eq}
    if profiles:
        response = []
        for name,right in [("hose",hose_right),("lance",lance_right)]:
            line,ends = eq[name],eq[name+"_p_in_out_Pa_abs"]
            A = math.pi*line["ID_m"]**2/4
            for x in np.linspace(0,line["L_m"],81):
                ph,qh = matrix(line,eq[name+"_R_total"],gas,case["f_Hz"],line["L_m"]-x)@right
                pbase = math.sqrt(ends[0]**2+(ends[1]**2-ends[0]**2)*x/line["L_m"])
                response.append((pbase,A,ph,qh))
        result["profiles"] = response
    return result


def analytic_wave(pilot=False):
    rows = []
    total_steps = 0
    for N in ([20] if pilot else [20,40,80]):
        # Unit length/area/c: p=sin(pi*x)cos(pi*t), q=-cos(pi*x)sin(pi*t).
        x, xe = np.linspace(0,1,N+1),(np.arange(N)+.5)/N
        dx, C = 1/N,np.full(N+1,1/N)
        C[[0,-1]] *= .5
        y = np.r_[np.sin(math.pi*x),np.zeros(N)]
        y[[0,N]] = 0.
        # Pilot100steps atN20; campaign full exact period2 needs200/400/800.
        stop = 1. if pilot else 2.
        nsteps = 5*N if pilot else 10*N
        dt = stop/nsteps

        def rhs(t,state):
            p,q = state[:N+1],state[N+1:]
            dp = np.r_[-q[0],q[:-1]-q[1:],q[-1]]/C
            dp[[0,-1]] = 0.
            return np.r_[dp,(p[:-1]-p[1:])/dx]

        E0 = .5*(C@(y[:N+1]**2)+dx*np.sum(y[N+1:]**2))
        for j in range(nsteps):
            y = rk4(rhs,j*dt,y,dt)
        exact = np.r_[np.sin(math.pi*x)*math.cos(math.pi*stop),
                      -np.cos(math.pi*xe)*math.sin(math.pi*stop)]
        err = np.linalg.norm(y-exact)/np.linalg.norm(exact)
        E = .5*(C@(y[:N+1]**2)+dx*np.sum(y[N+1:]**2))
        rows.append({"N":N,"dt_s":dt,"time_s":stop,"relative_RMS_error":err,
                     "relative_energy_drift":abs(E-E0)/E0,"accepted_steps":nsteps})
        total_steps += nsteps
    return rows,total_steps


def catalog_check(curves,models):
    rows=[]
    for sku in ["B-28-SS","B-39-SS","B-55-SS"]:
        rec,mod = curves[sku],models[sku]
        # Reconstruct original raw table with explicit independent unit conversion.
        air={"R":287.047490982475,"gamma":1.4,"T":rec["engineering_assumed_upstream_T_K"]}
        rho = rec["standard_p_Pa"]/(air["R"]*rec["standard_T_K"])
        # C9 uses R=287.05 exactly; read its declared calibration input.
        calibration=json.loads((HERE/"../../C9_Component_Selection/04_system_simulation/input_proposal.json").resolve().read_text())
        air["R"]=calibration["catalog_air"]["R_J_kg_K"]
        air["gamma"]=calibration["catalog_air"]["gamma"]
        rho=rec["standard_p_Pa"]/(air["R"]*rec["standard_T_K"])
        for i,pt in enumerate(sorted(rec["flow_points"],key=lambda x:x["pressure_psig"])):
            pu=rec["catalog_p_down_Pa"]+pt["pressure_psig"]*calibration["psi_to_Pa"]
            mass=pt["air_scfh"]*calibration["scfh_to_m3_s"]*rho
            reconstructed=mass/positive_flux(pu,rec["catalog_p_down_Pa"],air)
            area=mod["all14_CdA_knots_m2"][i]
            rows.append({"sku":sku,"pressure_psig":pt["pressure_psig"],
                "CdA_reconstructed_m2":reconstructed,"CdA_C9_m2":area,
                "relative_difference":abs(reconstructed-area)/area})
    return rows


def make_case(layout="cold_remote",sku="B-39-SS",p=200000.,L=.35,D=.004,f=100.,a=.01):
    return {"layout":layout,"sku":sku,"source_gauge_Pa":p,"lance_L_m":L,
            "lance_ID_m":D,"f_Hz":f,"amplitude_a":a}


def campaign_cases():
    cases=[]
    for layout in ["near_tip","cold_remote"]:
        for sku in ["B-28-SS","B-39-SS","B-55-SS"]:
            for f in [50.,100.,180.]:
                for a in [.01,.05]:
                    cases.append(make_case(layout,sku,f=f,a=a))
        for a in [.01,.05]:
            cases.append(make_case(layout,p=50000.,a=a))
        for L in [.15,.55]:
            cases.append(make_case(layout,L=L))
        cases.append(make_case(layout,D=.003))
    return cases


def sweep(inp,gates,gas,models):
    rows=[]
    for layout in ["near_tip","cold_remote"]:
        for pg in [50000.,200000.]:
            for L in [.15,.35,.55]:
                spec=inp["analytic_sweep_Hz"]
                for f in np.linspace(spec["min"],spec["max"],spec["points"]):
                    case=make_case(layout,p=pg,L=L,f=float(f))
                    r=exact_response(case,inp,gas,models[case["sku"]],True)
                    q0=r["q0"]
                    p_limit,m_limit=1e30,1e30
                    for pbase,A,ph,qh in r["profiles"]:
                        if abs(ph)>0:
                            p_limit=min(p_limit,gates["model_pressure_perturbation_fraction_max"]*pbase/abs(ph))
                        allowed=gates["model_total_Mach_max"]*pbase/(gas["R"]*gas["T"])*A*gas["c"]-q0
                        if abs(qh)>0:
                            m_limit=min(m_limit,max(0.,allowed)/abs(qh))
                    pa=inp["ambient_p_Pa_abs"]
                    reverse=q0/(abs(r["H_tip"])*pa) if abs(r["H_tip"])>1e-20 else 1e30
                    allowed=min(p_limit,m_limit)/pa
                    if r["equilibrium"]["mean_line_pressure_spread_fraction"]>gates["model_mean_line_pressure_spread_fraction_max"]:
                        allowed=0.
                    rows.append({"layout":layout,"sku":"B-39-SS","source_gauge_Pa":pg,
                        "lance_L_m":L,"lance_ID_m":.004,"f_Hz":float(f),"q0_kg_s":q0,
                        "H_tip_abs_kg_s_Pa":abs(r["H_tip"]),"H_tip_real":r["H_tip"].real,
                        "H_tip_imag":r["H_tip"].imag,"a_reverse_threshold_linear":reverse,
                        "a_pressure_limit":p_limit/pa,"a_Mach_limit":m_limit/pa,
                        "a_joint_linear_limit":allowed,
                        "reversal_threshold_within_linear_bound":reverse<=allowed,
                        "quarterwave_lance_Hz":gas["c"]/(4*L)})
    return rows


def make_plots(out,summary,sweep_rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,axs=plt.subplots(2,2,figsize=(12,8),constrained_layout=True)
    for layout,style in [("near_tip","--"),("cold_remote","-")]:
        subset=[r for r in sweep_rows if r["layout"]==layout and r["source_gauge_Pa"]==200000. and r["lance_L_m"]==.35]
        axs[0,0].plot([r["f_Hz"] for r in subset],
            [r["H_tip_abs_kg_s_Pa"]*101325*.01*1000 for r in subset],style,label=layout)
        for L in [.15,.35,.55]:
            subset=[r for r in sweep_rows if r["layout"]==layout and r["source_gauge_Pa"]==200000. and r["lance_L_m"]==L]
            if layout=="cold_remote":
                axs[0,1].plot([r["f_Hz"] for r in subset],[min(1,r["a_joint_linear_limit"])*100 for r in subset],label=f"L={L}m")
        selected=[r for r in summary if r["layout"]==layout and r["source_gauge_Pa"]==200000. and r["sku"]=="B-39-SS" and r["lance_L_m"]==.35 and r["lance_ID_m"]==.004 and r["f_Hz"]==100. and r["amplitude_a"]==.01][0]
        raw=np.load(out/selected["case_id"]/"raw_scalars.npz")["data"]
        idx=raw[:,0]>=raw[-1,0]-.02
        axs[1,0].plot((raw[idx,0]-raw[-1,0])*1000,raw[idx,4]*1000,style,label=layout)
        axs[1,1].plot((raw[idx,0]-raw[-1,0])*1000,raw[idx,7]*1e6,style,label=layout)
    axs[0,0].set(xlabel="Prescribed frequency [Hz]",ylabel="Tip flow harmonic at a=1% [g/s]",title="Linear transfer, B39, source2bar_g, L0.35m")
    axs[0,1].set(xlabel="Prescribed frequency [Hz]",ylabel="Joint linear-model forcing limit [%]",title="Cold meter + ID4mm lance; no measured engine trace")
    axs[1,0].set(xlabel="Time before last sample [ms]",ylabel="Signed tip flow [g/s]",title="Nonlinear-meter forced response:100Hz, a=1%")
    axs[1,1].set(xlabel="Time before last sample [ms]",ylabel="Line acoustic inventory change [mg]",title="Same diagnostic; distributed line storage")
    for ax in axs.flat:
        ax.grid(alpha=.2);ax.legend()
    fig.savefig(out/"feed_comparison.png",dpi=160)
    plt.close(fig)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--phase",choices=["pilot","campaign"],required=True)
    ap.add_argument("--out",required=True)
    args=ap.parse_args()
    out=Path(args.out).resolve()
    out.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    inp,gates,gas,models,curves,sources=load()
    for name in ["inputs.json","gates.json", "MODEL_PLAN_KO.md"]:
        shutil.copy2(HERE/name,out/("frozen_"+name))
    js(out/"properties.json",gas)
    js(out/"source_hashes.json",sources)
    wave,wsteps=analytic_wave(args.phase=="pilot")
    js(out/"analytic_wave.json",wave)
    cat=catalog_check(curves,models)
    csvout(out/"catalog_reconstruction.csv",cat)
    analytic_checks={"wave_finest_RMS_pass":wave[-1]["relative_RMS_error"]<=gates["analytic_wave_finest_relative_RMS_max"],
        "wave_energy_pass":max(r["relative_energy_drift"] for r in wave)<=gates["analytic_wave_energy_relative_drift_max"],
        "catalog_reconstruction_pass":max(r["relative_difference"] for r in cat)<=gates["catalog_C9_CdA_reconstruction_relative_max"]}
    if args.phase=="pilot":
        summary,raw,net,steps=run_case(make_case(),inp,gates,gas,models["B-39-SS"],
                         out/"pilot_physical",hose_edges=30,pilot=True)
        analytic_checks["pilot_finite_positive"]=bool(np.all(np.isfinite(raw)) and np.min(raw[:,15])>0)
        accepted=wsteps+steps
        analytic_checks["pilot_accepted_steps_pass"]=accepted<=200
        analytic_checks["pilot_stationary_nozzle_pass"]=net.eq["stationary_nozzle_relative_residual"]<=gates["stationary_nozzle_relative_residual_max"]
        analytic_checks["pilot_stationary_line_p2_pass"]=net.eq["line_p2_relative_residual"]<=gates["stationary_line_p2_relative_residual_max"]
        analytic_checks["positive_temperature_pass"]=gas["T"]>0
        analytic_checks["source_code_input_unchanged_pass"]=all(sha(p)==s for p,s in sources.items())
        js(out/"checks.json",analytic_checks)
        js(out/"manifest.json",{"phase":args.phase,"status":"PASS" if all(analytic_checks.values()) else "FAIL",
           "accepted_steps_total":accepted,"wall_s":time.monotonic()-started,
           "input_code_unchanged":all(sha(p)==s for p,s in sources.items()),"sources":sources})
        print(json_text({"out":str(out),"checks":analytic_checks,"accepted_steps":accepted}))
        return
    analytic_checks["wave_error_decreases_pass"]=all(wave[i+1]["relative_RMS_error"]<wave[i]["relative_RMS_error"] for i in range(len(wave)-1))
    summaries=[]
    for i,case in enumerate(campaign_cases()):
        cid=f"case_{i+1:03d}"
        print(json_text({"start":cid,"case":case}),flush=True)
        summary,raw,net,steps=run_case(case,inp,gates,gas,models[case["sku"]],out/cid,
                 hose_edges=inp["main_mesh_hose_edges"],CFL=inp["CFL_main"],full=True)
        summary["case_id"]=cid
        summaries.append(summary)
        if time.monotonic()-started>inp["campaign_wall_limit_s"]:
            raise TimeoutError("Campaign wall limit")
    csvout(out/"case_summary.csv",summaries)
    refrows=[]
    refdir=out/"refinement"
    refdir.mkdir()
    for layout in ["near_tip","cold_remote"]:
        case=make_case(layout,p=50000.,a=.0001)
        exact=exact_response(case,inp,gas,models[case["sku"]])["H_tip"]
        for axis,levels in [("space",inp["spatial_hose_edges"]),("time",inp["time_CFL_refinement"])]:
            for level in levels:
                nn=int(level) if axis=="space" else inp["main_mesh_hose_edges"]
                cf=inp["CFL_main"] if axis=="space" else level
                summary,raw,net,_=run_case(case,inp,gates,gas,models[case["sku"]],
                       refdir/f"{layout}_{axis}_{level}",hose_edges=nn,CFL=cf,full=True)
                H=complex(summary["H_tip_kg_s_Pa_real"],summary["H_tip_kg_s_Pa_imag"])
                row={"layout":layout,"axis":axis,"level":level,"H_real":H.real,"H_imag":H.imag,
                   "H_exact_real":exact.real,"H_exact_imag":exact.imag,
                   "exact_relative_difference":abs(H-exact)/max(abs(exact),1e-20),
                   "period_window_pass":summary["period_window_pass"],
                   **{key:summary[key] for key in ["mass_raw_simpson_residual",
                       "linear_enthalpy_raw_simpson_residual","acoustic_work_raw_simpson_residual",
                       "positive_pressure_density_pass","stationary_nozzle_pass","stationary_line_p2_pass"]},
                   "cycles_reached":summary["cycles_reached"],"dt_s":summary["dt_s"]}
                refrows.append(row)
    csvout(out/"refinement.csv",refrows)
    checks=dict(analytic_checks)
    for layout in ["near_tip","cold_remote"]:
        for axis in ["space","time"]:
            rows=[r for r in refrows if r["layout"]==layout and r["axis"]==axis]
            h1=complex(rows[-2]["H_real"],rows[-2]["H_imag"])
            h2=complex(rows[-1]["H_real"],rows[-1]["H_imag"])
            difference=abs(h2-h1)/max(abs(h2),1e-20)
            checks[f"{layout}_{axis}_relative_difference"]=difference
            gate=gates["grid_finest_pair_tip_harmonic_relative_difference_max" if axis=="space" else "time_finest_pair_tip_harmonic_relative_difference_max"]
            checks[f"{layout}_{axis}_pass"]=difference<=gate
            if axis=="space":
                checks[f"{layout}_exact_transfer_pass"]=rows[-1]["exact_relative_difference"]<=gates["small_amplitude_transfer_exact_relative_difference_max"]
    checks["period_windows_pass"]=all(r["period_window_pass"] for r in summaries) and all(r["period_window_pass"] for r in refrows)
    for metric in ["positive_pressure_density_pass","stationary_nozzle_pass","stationary_line_p2_pass"]:
        checks[metric]=all(r[metric] for r in summaries+refrows)
    checks["positive_temperature_pass"]=gas["T"]>0
    for metric,gate in [("mass_raw_simpson_residual","mass_balance_raw_simpson_normalized_residual_max"),
        ("linear_enthalpy_raw_simpson_residual","linear_enthalpy_balance_raw_simpson_normalized_residual_max"),
        ("acoustic_work_raw_simpson_residual","acoustic_work_balance_raw_simpson_normalized_residual_max")]:
        checks[metric+"_max"]=max(r[metric] for r in summaries+refrows)
        checks[metric+"_pass"]=checks[metric+"_max"]<=gates[gate]
    sweeprows=sweep(inp,gates,gas,models)
    csvout(out/"linear_transfer_sweep.csv",sweeprows)
    peaks=[]
    for layout in ["near_tip","cold_remote"]:
        for pg in [50000.,200000.]:
            for L in [.15,.35,.55]:
                subset=[r for r in sweeprows if r["layout"]==layout and r["source_gauge_Pa"]==pg and r["lance_L_m"]==L]
                peaks.append(max(subset,key=lambda r:r["H_tip_abs_kg_s_Pa"]))
    csvout(out/"transfer_peak_bounds.csv",peaks)
    make_plots(out,summaries,sweeprows)
    checks["source_code_input_unchanged_pass"]=all(sha(p)==s for p,s in sources.items())
    js(out/"checks.json",checks)
    boolean_checks=[v for k,v in checks.items() if k.endswith("_pass")]
    manifest={"phase":args.phase,"numerical_status":"PASS" if all(boolean_checks) else "FAIL",
        "actual_engine_status":"MISSING_INPUT","case_count":len(summaries),"refinement_count":len(refrows),
        "within_linear_domain_count":sum(r["linear_domain_status"]=="WITHIN_STATED_LINEAR_DOMAIN" for r in summaries),
        "outside_linear_domain_count":sum(r["linear_domain_status"]!="WITHIN_STATED_LINEAR_DOMAIN" for r in summaries),
        "solver_and_postprocess_wall_s":time.monotonic()-started,
        "source_code_input_unchanged":all(sha(p)==s for p,s in sources.items()),"sources":sources,
        "Python":platform.python_version(),"NumPy":np.__version__,"SciPy":scipy.__version__}
    js(out/"manifest.json",manifest)
    print(json_text(manifest),flush=True)


if __name__=="__main__":
    main()
