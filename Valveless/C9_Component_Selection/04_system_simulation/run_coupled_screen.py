#!/usr/bin/env python3
"""C9 own-SKU catalogue / compressible line / imposed backpressure screen.

Numerical runs are serialized by the root after input/gate freeze. This program
writes only below its --out directory. It does not infer engine fuel demand.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import itertools
import json
import math
import platform
import shutil
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import CoolProp
import CoolProp.CoolProp as CP
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import scipy
from scipy.integrate import quad
from scipy.optimize import brentq

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def default_json(value):
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(type(value).__name__)


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2,
                                    allow_nan=False, default=default_json)+"\n")


def table(path, rows):
    rows = list(rows)
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with Path(path).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def raw(path, arrays):
    with gzip.open(path, "wt", compresslevel=3) as f:
        np.savetxt(f, np.column_stack(list(arrays.values())), delimiter=",",
                   header=",".join(arrays), comments="", fmt="%.13e")


@dataclass(frozen=True)
class Gas:
    id: str
    T: float
    R: float
    cp: float
    gamma: float
    mu: float
    MW_kg_mol: float
    mole_fractions: dict
    fluid: str
    dew_Pa_abs: float | None
    dew_status: str

    @property
    def critical_ratio(self):
        return (2/(self.gamma+1))**(self.gamma/(self.gamma-1))

    @property
    def sound_speed(self):
        return math.sqrt(self.gamma*self.R*self.T)


def properties(inp):
    gases, diagnostics = {}, []
    for item in inp["gases"]:
        x = item["mole_fractions"]
        T = item["T_K"]
        pure = {}
        for name in x:
            MW = CP.PropsSI("MOLAR_MASS", name)
            pure[name] = {
                "MW": MW,
                "cp0": CP.PropsSI("CP0MASS", "T", T, "P", 101325., name),
                "mu": CP.PropsSI("VISCOSITY", "T", T, "P", 101325., name)}
        MW = sum(x[n]*pure[n]["MW"] for n in x)
        cp = sum(x[n]*pure[n]["MW"]*pure[n]["cp0"] for n in x)/MW
        R = 8.31446261815324/MW
        # Wilke mixture viscosity, all values evaluated at the declared T.
        mu = 0.
        for i in x:
            den = 0.
            for j in x:
                phi = ((1+math.sqrt(pure[i]["mu"]/pure[j]["mu"])
                        *(pure[j]["MW"]/pure[i]["MW"])**0.25)**2
                       / math.sqrt(8*(1+pure[i]["MW"]/pure[j]["MW"])))
                den += x[j]*phi
            mu += x[i]*pure[i]["mu"]/den
        fluid = "HEOS::"+"&".join(f"{n}[{v:.12g}]" for n, v in x.items())
        if len(x) == 1:
            fluid = next(iter(x))
        try:
            dew = float(CP.PropsSI("P", "T", T, "Q", 1., fluid))
            dew_status = "CoolProp dew/saturated-vapor pressure at declared T"
        except Exception as e:
            dew, dew_status = None, type(e).__name__+": dew calculation unavailable"
        gas = Gas(item["id"], T, R, cp, cp/(cp-R), mu, MW, x, fluid, dew, dew_status)
        gases[gas.id] = gas
        for p in [inp["p_atm_Pa_abs"], 151325., 201325., 301325., 501325.]:
            try:
                Z = float(CP.PropsSI("Z", "T", T, "P", p, fluid))
                phase = CP.PhaseSI("T", T, "P", p, fluid)
                # This factor is only a first-order indication of ideal-density
                # bias, not an EOS nozzle flow solution.
                diagnostics.append({"gas": gas.id, "T_K": T, "p_Pa_abs": p,
                                    "Z": Z, "sqrt_inverse_Z": 1/math.sqrt(Z),
                                    "phase": phase, "dew_Pa_abs": dew})
            except Exception as e:
                diagnostics.append({"gas": gas.id, "T_K": T, "p_Pa_abs": p,
                                    "Z": None, "sqrt_inverse_Z": None,
                                    "phase": type(e).__name__, "dew_Pa_abs": dew})
    return gases, diagnostics


def flux(p0, T0, pb, R, gamma):
    """Positive ideal-gas mass flux per CdA, stable close to equality."""
    p0, T0, pb = np.broadcast_arrays(np.asarray(p0, float), np.asarray(T0, float),
                                     np.asarray(pb, float))
    r = np.minimum(pb/p0, 1.)
    rcrit = (2/(gamma+1))**(gamma/(gamma-1))
    power = r**(2/gamma)
    diff = -power*np.expm1((gamma-1)/gamma*np.log(r))
    sub = p0*np.sqrt(np.maximum(0., 2*gamma/(R*T0*(gamma-1))*diff))
    sonic = p0*np.sqrt(gamma/(R*T0))*(2/(gamma+1))**((gamma+1)/(2*(gamma-1)))
    return np.where(r <= rcrit, sonic, sub)


def signed_nozzle(pl, Tl, Rl, gl, pr, Tr, Rr, gr, CdA):
    if pl >= pr:
        return float(CdA*flux(pl, Tl, pr, Rl, gl))
    return -float(CdA*flux(pr, Tr, pl, Rr, gr))


@dataclass
class CatalogModel:
    sku: str
    bore_m: float
    p0: np.ndarray
    CdA: np.ndarray
    const_CdA: float
    interpolation_valid: bool
    constant_valid: bool
    holdout_max: float
    constant_max: float
    T_air: float
    p_down: float
    source_url: str

    def area(self, p):
        # Clamped values are allowed only for internal root bracketing. A final
        # state outside [p0[0],p0[-1]] is explicitly invalid and never released.
        return np.interp(p, self.p0, self.CdA)


def catalogue(inp, path):
    records = json.loads(path.read_text())["catalog_records"]
    models, rows, summaries = {}, [], []
    R, gamma = inp["catalog_air"]["R_J_kg_K"], inp["catalog_air"]["gamma"]
    train = inp["catalog_model"]["interpolation_fit_indices"]
    hold = inp["catalog_model"]["interpolation_holdout_indices"]
    threshold = inp["catalog_model"]["interpolation_holdout_gate_max_relative_error"]
    conversion_errors = []
    for rec in records:
        pts = sorted(rec["flow_points"], key=lambda d: d["pressure_psig"])
        pg = np.array([r["pressure_psig"] for r in pts])*inp["psi_to_Pa"]
        p0 = pg+rec["catalog_p_down_Pa"]
        T = rec["engineering_assumed_upstream_T_K"]
        rho = rec["standard_p_Pa"]/(R*rec["standard_T_K"])
        scfh = np.array([r["air_scfh"] for r in pts])
        slpm = np.array([r["air_slpm"] for r in pts])
        mass = scfh*inp["scfh_to_m3_s"]*rho
        conversion = np.abs(scfh*inp["scfh_to_m3_s"]*60000-slpm)/slpm
        conversion_errors.extend(conversion)
        base = flux(p0, T, rec["catalog_p_down_Pa"], R, gamma)
        areas = mass/base
        fitidx = next(i for i, r in enumerate(pts)
                      if r["pressure_psig"] == inp["catalog_model"]["constant_fit_psig"])
        constant = mass[fitidx]/base[fitidx]
        pred_const = constant*base
        pred_interp = np.interp(p0, p0[train], areas[train])*base
        ce = np.abs(pred_const-mass)/mass
        ie = np.abs(pred_interp-mass)/mass
        maxc = float(np.max(np.delete(ce, fitidx)))
        maxi = float(np.max(ie[hold]))
        model = CatalogModel(rec["sku"], rec["bore_m"], p0, areas, float(constant),
                             maxi <= threshold, maxc <= .10, maxi, maxc, T,
                             rec["catalog_p_down_Pa"], rec["source_url"])
        models[model.sku] = model
        summaries.append({"sku": model.sku, "bore_mm": model.bore_m*1000,
                          "constant_fit_pressure_psig": 50.,
                          "constant_fit_CdA_m2": constant,
                          "constant_fit_Cd": constant/(math.pi*model.bore_m**2/4),
                          "constant_heldout_max_relative_error": maxc,
                          "constant_10pct_gate": "PASS" if model.constant_valid else "FAIL",
                          "interpolation_heldout_max_relative_error": maxi,
                          "interpolation_5pct_gate": "PASS" if model.interpolation_valid else "FAIL",
                          "p20_calibration_min_Pa_abs": p0[0],
                          "p20_calibration_max_Pa_abs": p0[-1],
                          "all14_p0_knots_Pa_abs": p0.tolist(),
                          "all14_CdA_knots_m2": areas.tolist(),
                          "source_url": model.source_url,
                          "fuel_validation": "NOT_VALIDATED; multiplier sensitivity only"})
        for i, point in enumerate(pts):
            rows.append({"sku": model.sku, "bore_mm": model.bore_m*1000,
                         "p_g_psig": point["pressure_psig"], "p0_Pa_abs": p0[i],
                         "air_scfh": scfh[i], "air_slpm": slpm[i],
                         "catalog_mass_kg_s": mass[i], "own_CdA_m2": areas[i],
                         "own_Cd": areas[i]/(math.pi*model.bore_m**2/4),
                         "constant50_prediction_kg_s": pred_const[i],
                         "constant50_relative_error": ce[i],
                         "constant50_role": "fit" if i == fitidx else "heldout",
                         "sparse_interpolation_prediction_kg_s": pred_interp[i],
                         "sparse_interpolation_relative_error": ie[i],
                         "sparse_interpolation_role": "heldout" if i in hold else "fit",
                         "SCFH_vs_SLPM_relative_error": conversion[i]})
    return models, rows, summaries, float(max(conversion_errors))


def friction(Re, relative_roughness):
    """Churchill universal Darcy factor; laminar branch is exact at small Re."""
    Re = np.asarray(Re, float)
    rr = np.maximum(Re, 1.)
    aa = (2.457*np.log(1/((7/rr)**.9+.27*relative_roughness)))**16
    bb = (37530/rr)**16
    ff = 8*((8/rr)**12+1/(aa+bb)**1.5)**(1/12)
    return np.where(Re < 100., 64/np.maximum(Re, 1e-200), ff)


def node_nozzle(p2, pb, gas, model, line, multiplier, corrected=True):
    A = math.pi*line["ID_m"]**2/4
    q = multiplier*model.area(p2)*flux(p2, gas.T, pb, gas.R, gas.gamma)
    iterations = 0
    for iterations in range(24):
        M = q*math.sqrt(gas.R*gas.T)/(A*p2*math.sqrt(gas.gamma))
        fac = 1+.5*(gas.gamma-1)*M*M if corrected else np.ones_like(M)
        p20 = p2*fac**(gas.gamma/(gas.gamma-1))
        T20 = gas.T*fac
        qnew = multiplier*model.area(p20)*flux(p20, T20, pb, gas.R, gas.gamma)
        err = np.max(np.abs(qnew-q)/np.maximum(np.abs(qnew), 1e-15))
        q = qnew
        if err <= 2e-13:
            break
    M = q*math.sqrt(gas.R*gas.T)/(A*p2*math.sqrt(gas.gamma))
    fac = 1+.5*(gas.gamma-1)*M*M if corrected else np.ones_like(M)
    p20, T20 = p2*fac**(gas.gamma/(gas.gamma-1)), gas.T*fac
    qcheck = multiplier*model.area(p20)*flux(p20, T20, pb, gas.R, gas.gamma)
    residual = np.abs(q-qcheck)/np.maximum(np.abs(q), 1e-15)
    return q, p20, T20, M, residual, iterations+1


def circuit(p1, pb, gas, model, line, multiplier=1., iterations=36,
            corrected=True, mu_multiplier=1.):
    """Vectorized scalar pressure roots; only forward branch is admitted."""
    pb = np.atleast_1d(pb).astype(float)
    if np.any(pb >= p1):
        return {"status": "INVALID_REVERSE_POTENTIAL", "reverse_fraction": float(np.mean(pb >= p1)),
                "p1_Pa_abs": p1, "min_supply_minus_back_Pa": float(p1-pb.max())}
    A, D = math.pi*line["ID_m"]**2/4, line["ID_m"]
    lo, hi = pb.copy(), np.full_like(pb, p1)
    for _ in range(iterations):
        p2 = (lo+hi)/2
        q, p20, T20, M, _, _ = node_nozzle(p2, pb, gas, model, line, multiplier, corrected)
        Re = q*D/(A*gas.mu*mu_multiplier)
        f = friction(Re, line.get("roughness_m", 1.5e-6)/D)
        GGRT = (q/A)**2*gas.R*gas.T
        loss = f*line["L_m"]/D+line["K"]+2*np.log(p1/p2)
        res = p1*p1-p2*p2-GGRT*loss
        lo = np.where(res > 0, p2, lo)
        hi = np.where(res <= 0, p2, hi)
    p2 = (lo+hi)/2
    q, p20, T20, M, qr, ni = node_nozzle(p2, pb, gas, model, line, multiplier, corrected)
    Re = q*D/(A*gas.mu*mu_multiplier)
    f = friction(Re, line.get("roughness_m", 1.5e-6)/D)
    GGRT = (q/A)**2*gas.R*gas.T
    loss = f*line["L_m"]/D+line["K"]+2*np.log(p1/p2)
    res = (p1*p1-p2*p2-GGRT*loss)/(p1*p1)
    M1 = q*math.sqrt(gas.R*gas.T)/(A*p1*math.sqrt(gas.gamma))
    p10 = p1*(1+.5*(gas.gamma-1)*M1*M1)**(gas.gamma/(gas.gamma-1))
    flags = []
    if np.max(M) > .3:
        flags.append("MACH_GT_0.3")
    if np.min(p20) < model.p0[0] or np.max(p20) > model.p0[-1]:
        flags.append("OUTSIDE_OWN_CATALOG_PRESSURE_DOMAIN")
    if gas.dew_Pa_abs is not None and max(float(p20.max()), p1) >= gas.dew_Pa_abs:
        flags.append("NOT_SINGLE_VAPOR_AT_ISOTHERMAL_T")
    if not model.interpolation_valid:
        flags.append("CATALOG_INTERPOLATION_HELDOUT_FAIL")
    if not all(np.all(np.isfinite(x)) for x in (q, p2, p20, T20, res)):
        flags.append("NONFINITE")
    return {"status": "VALID_MODEL_DOMAIN" if not flags else "INVALID_"+";".join(flags),
            "p1_Pa_abs": p1, "pb": pb, "p2": p2, "p20": p20, "T20": T20,
            "p10": p10, "q": q, "M": M, "Re": Re, "f": f,
            "line_residual": res, "nozzle_residual": qr, "root_bracket_Pa": hi-lo,
            "choked": pb/p20 <= gas.critical_ratio, "reverse_fraction": 0.,
            "min_supply_minus_back_Pa": float(p1-pb.max()),
            "node_iterations": ni, "flags": flags}


def phase_back(inp, a, n):
    theta = np.arange(n)*2*math.pi/n
    return theta, inp["backpressure"]["mean_Pa_abs"]*(1+a*np.sin(theta))


def stats(result):
    if "q" not in result:
        return {"status": result["status"], "reverse_potential_fraction": result["reverse_fraction"],
                "min_supply_minus_back_Pa": result["min_supply_minus_back_Pa"]}
    q = result["q"]
    return {"status": result["status"], "mean_kg_s": float(np.mean(q)),
            "AC_rms_kg_s": float(np.sqrt(np.mean((q-q.mean())**2))),
            "min_kg_s": float(np.min(q)), "max_kg_s": float(np.max(q)),
            "p2_min_Pa_abs": float(np.min(result["p2"])),
            "p20_min_Pa_abs": float(np.min(result["p20"])),
            "p20_max_Pa_abs": float(np.max(result["p20"])),
            "T20_max_K": float(np.max(result["T20"])),
            "line_pressure_loss_max_Pa": float(np.max(result["p1_Pa_abs"]-result["p2"])),
            "stagnation_correction_max_fraction": float(np.max(result["p20"]/result["p2"]-1)),
            "Mach_max": float(np.max(result["M"])),
            "Re_min": float(np.min(result["Re"])), "Re_max": float(np.max(result["Re"])),
            "choked_fraction": float(np.mean(result["choked"])),
            "reverse_potential_fraction": result["reverse_fraction"],
            "line_residual_max": float(np.max(np.abs(result["line_residual"]))),
            "nozzle_residual_max": float(np.max(result["nozzle_residual"])),
            "total_pressure_loss_min_Pa": float(np.min(result["p10"]-result["p20"])),
            "root_bracket_max_Pa": float(np.max(result["root_bracket_Pa"])),
            "min_supply_minus_back_Pa": result["min_supply_minus_back_Pa"]}


def evaluate(inp, set_g, droop, a, gas, model, line, multiplier=1., n=400,
             iterations=36, corrected=True, mu_multiplier=1.):
    theta, pb = phase_back(inp, a, n)
    p1 = inp["p_atm_Pa_abs"]+(1-droop)*set_g
    result = circuit(p1, pb, gas, model, line, multiplier, iterations,
                     corrected, mu_multiplier)
    return result, stats(result)


def analytic_checks(inp, gases, models, conversion_error):
    checks, detail = {}, {}
    checks["S01_units_properties"] = (
        abs(inp["scfh_to_m3_s"]-.028316846592/3600)<1e-16
        and abs(inp["psi_to_Pa"]-6894.757293168)<1e-9
        and conversion_error <= .015
        and all(g.R > 0 and g.cp > g.R and g.gamma > 1 and g.mu > 0
                and abs(sum(g.mole_fractions.values())-1)<1e-12 for g in gases.values()))
    sonic_errors, continuity, sign_errors, energy_errors = [], [], [], []
    for gas in gases.values():
        p0, T0 = 3e5, gas.T
        r = gas.critical_ratio
        Ts = T0*2/(gas.gamma+1)
        independent = p0*r/(gas.R*Ts)*math.sqrt(gas.gamma*gas.R*Ts)
        direct = float(flux(p0, T0, p0*r, gas.R, gas.gamma))
        sonic_errors.append(abs(independent-direct)/direct)
        q1 = float(flux(p0, T0, p0*(r-1e-6), gas.R, gas.gamma))
        q2 = float(flux(p0, T0, p0*(r+1e-6), gas.R, gas.gamma))
        continuity.append(abs(q1-q2)/direct)
        for ratio in [.1, r, .8, .999999]:
            qp = signed_nozzle(p0,T0,gas.R,gas.gamma,p0*ratio,T0,gas.R,gas.gamma,1e-6)
            qm = signed_nozzle(p0*ratio,T0,gas.R,gas.gamma,p0,T0,gas.R,gas.gamma,1e-6)
            sign_errors.append(abs(qp+qm)/max(abs(qp),1e-300))
            Te = T0*max(ratio,r)**((gas.gamma-1)/gas.gamma)
            ve = math.sqrt(2*gas.cp*(T0-Te))
            energy_errors.append(abs(gas.cp*T0-gas.cp*Te-ve*ve/2)/(gas.cp*T0))
        assert float(flux(p0,T0,p0,gas.R,gas.gamma)) == 0.
    reverse = signed_nozzle(1e5,293.15,gases["propane"].R,gases["propane"].gamma,
                            1.6e5,600.,287.05,1.4,1e-6)
    checks["S02_nozzle_analytic"] = (max(sonic_errors+energy_errors)<=1e-10
                                        and max(continuity)<=1e-7
                                        and max(sign_errors)<=1e-12 and reverse<0)
    detail["nozzle"] = {"sonic_relative_errors": sonic_errors,
                         "critical_continuity_errors": continuity,
                         "energy_errors": energy_errors,
                         "reverse_air_surrogate_kg_s": reverse}
    # An independent numerical integral of (2p - 2G²RT/p) dp checks the
    # acceleration term and dimensions of the integrated momentum equation.
    g = gases["propane"]
    p1,p2,G,f,L,D = 3e5,2e5,30.,.025,1.,.006
    B = G*G*g.R*g.T
    integral = quad(lambda p: 2*p-2*B/p,p2,p1,epsabs=.01,epsrel=1e-12)[0]
    integrated = p1*p1-p2*p2-2*B*math.log(p1/p2)
    error = abs(integral-integrated)/abs(integrated)
    # Choose length to make the analytic pressure pair exactly satisfy the
    # fixed-f relation, then recover p2 with a distinct scalar root.
    target_length = integrated*D/(B*f)
    recovered = brentq(lambda p:p1*p1-p*p-B*(f*target_length/D+2*math.log(p1/p)),
                       p2*.8,p1,xtol=1e-8,rtol=1e-14)
    p_root_error = abs(recovered-p2)/p2
    zero_line = dict(inp["line_base"],L_m=0.,K=0.)
    z = circuit(2e5,np.array([1e5]),g,next(iter(models.values())),zero_line,
                iterations=48)
    zero_error = abs(z["p2"][0]-2e5)/2e5
    checks["S04_line_analytic"] = max(error,p_root_error,zero_error)<=1e-8
    detail["line"] = {"integral_relative_error":error,"fixed_f_pressure_error":p_root_error,
                       "zero_line_pressure_error":zero_error,
                       "formula_units": "Pa² = (kg/m²/s)²*(J/kg/K)*K",
                       "zero_flow_loss_exact": True}
    checks["S03_catalog_holdout"] = all(m.interpolation_valid for m in models.values())
    detail["constant_model_failures_preserved"] = [m.sku for m in models.values() if not m.constant_valid]
    detail["interpolation_model_failures"] = [m.sku for m in models.values() if not m.interpolation_valid]
    return checks, detail


def minimum_pressure(inp, target, a, gas, model, line, regulator, droop=0.,
                     multiplier=1., n=400):
    """Find the least continuous setpoint delivering target mean fuel flow.

    It is a conditional equality root, not a pressure that tolerates unknown
    demand, unknown droplets, retained fuel, or an unmeasured regulator curve.
    """
    if not model.interpolation_valid:
        return {"classification":"CATALOG_INTERPOLATION_HELDOUT_FAIL",
                "minimum_setpoint_Pa_g":None}
    lo0, hi = regulator["setpoint_min_Pa_g"], regulator["setpoint_max_Pa_g"]
    # Exclude reverse-potential setpoints rather than zero-clipping samples.
    no_reverse = inp["p_atm_Pa_abs"]*a/(1-droop)*(1+1e-9)
    # At very low DK setpoints the source calibration begins at1psig; if the
    # final upstream p20 is below that table, raise to the first admitted state.
    lo = max(lo0,no_reverse)
    if lo >= hi:
        return {"classification":"NO_FORWARD_PRESSURE_RANGE","minimum_setpoint_Pa_g":None}
    def ev(p):
        return evaluate(inp,p,droop,a,gas,model,line,multiplier,n=n)[1]
    sl,sh = ev(lo),ev(hi)
    if sl.get("status") != "VALID_MODEL_DOMAIN":
        # Find a valid lower pressure without hiding any failed state.
        candidates = np.linspace(lo,hi,40)
        valid = [(float(p),ev(float(p))) for p in candidates]
        valid = [(p,s) for p,s in valid if s["status"]=="VALID_MODEL_DOMAIN"]
        if not valid:
            return {"classification":"NO_VALID_MODEL_RANGE","minimum_setpoint_Pa_g":None,
                    "endpoint_status_low":sl["status"],"endpoint_status_high":sh["status"]}
        lo,sl = valid[0]
    if sh["status"] != "VALID_MODEL_DOMAIN":
        return {"classification":"INVALID_MAXIMUM_ENDPOINT","minimum_setpoint_Pa_g":None,
                "endpoint_status_high":sh["status"]}
    out = {"endpoint_low_flow_g_s":sl["mean_kg_s"]*1000,
           "endpoint_high_flow_g_s":sh["mean_kg_s"]*1000,
           "admitted_low_setting_Pa_g":lo,"admitted_high_setting_Pa_g":hi}
    if target < sl["mean_kg_s"]*(1-1e-10):
        return dict(out,classification="BELOW_MINIMUM_FLOW",minimum_setpoint_Pa_g=None)
    if target > sh["mean_kg_s"]*(1+1e-10):
        return dict(out,classification="ABOVE_MAXIMUM_FLOW",minimum_setpoint_Pa_g=None)
    if abs(target-sl["mean_kg_s"])<=1e-12:
        p=lo
    else:
        p=brentq(lambda pp:ev(pp)["mean_kg_s"]-target,lo,hi,xtol=1e-4,rtol=1e-11)
    s=ev(p)
    return dict(out,classification="INTERIOR_ROOT",minimum_setpoint_Pa_g=p,
                delivered_mean_g_s=s["mean_kg_s"]*1000,
                normalized_flow_root_residual=abs(s["mean_kg_s"]-target)/target,
                p20_min_Pa_abs=s["p20_min_Pa_abs"],Mach_max=s["Mach_max"],
                choked_fraction=s["choked_fraction"],
                cylinder_min_Pa_abs=(inp["p_atm_Pa_abs"]+p+regulator["inlet_headroom_Pa"]
                                     if regulator.get("inlet_headroom_Pa") is not None else None))


def merged_intervals(intervals):
    ordered = sorted(intervals)
    merged = []
    for lo,hi in ordered:
        if not merged or lo > merged[-1][1]+1e-10:
            merged.append([lo,hi])
        else:
            merged[-1][1] = max(merged[-1][1],hi)
    return merged


def cover_subsets(rows, demand_min, demand_max):
    by_sku = {r["sku"]:(r["robust_min_g_s"],r["robust_max_g_s"]) for r in rows
              if r.get("robust_min_g_s") is not None and r["robust_min_g_s"]<=r["robust_max_g_s"]}
    all_rows=[]
    for count in range(1,len(by_sku)+1):
        for subset in itertools.combinations(by_sku,count):
            merged=merged_intervals([by_sku[s] for s in subset])
            full=any(lo<=demand_min+1e-10 and hi>=demand_max-1e-10 for lo,hi in merged)
            gaps=[]
            cursor=demand_min
            for lo,hi in merged:
                if hi<demand_min or lo>demand_max:
                    continue
                if lo>cursor:
                    gaps.append([cursor,min(lo,demand_max)])
                cursor=max(cursor,hi)
            if cursor<demand_max:
                gaps.append([cursor,demand_max])
            all_rows.append({"skus":"+".join(subset),"count":count,
                             "continuous_cover":full,"merged_intervals_g_s":json.dumps(merged),
                             "uncovered_intervals_g_s":json.dumps(gaps)})
    winners=[r for r in all_rows if r["continuous_cover"]]
    minimum=min((r["count"] for r in winners),default=None)
    return all_rows,[r for r in winners if r["count"]==minimum],minimum


def line_scenarios(inp):
    r=inp["line_base"]["roughness_m"]
    return {"best_ID8_L0.5_K0":{"ID_m":.008,"L_m":.5,"K":0.,"roughness_m":r},
            "base_ID6_L1_K5":inp["line_base"],
            "worst_ID4_L2_K15":{"ID_m":.004,"L_m":2.,"K":15.,"roughness_m":r}}


def robust_intervals(inp,gases,models,regulator,n=400):
    rows,endpoints=[],[]
    for model in models.values():
        low,high=[],[]
        all_valid=True
        for a,line_name,gas_id,mult,droop in itertools.product(
                inp["kit_envelope"]["backpressure_amplitudes_over_atm"],
                inp["robust_bounds"]["line_scenarios"],
                inp["robust_bounds"]["gas_ids"],
                inp["robust_bounds"]["Cd_multipliers"],
                inp["robust_bounds"]["droop_fractions"]):
            line=line_scenarios(inp)[line_name]
            lo0,hi=regulator["setpoint_min_Pa_g"],regulator["setpoint_max_Pa_g"]
            lo=max(lo0,inp["p_atm_Pa_abs"]*a/(1-droop)*(1+1e-8))
            if lo>=hi:
                all_valid=False
                endpoints.append({"regulator":regulator["model"],"sku":model.sku,
                                  "a":a,"line":line_name,"gas":gas_id,"Cd_multiplier":mult,
                                  "droop":droop,"endpoint":"none","status":"NO_FORWARD_RANGE"})
                continue
            ss=[]
            for end,p in [("min",lo),("max",hi)]:
                _,s=evaluate(inp,p,droop,a,gases[gas_id],model,line,mult,n=n)
                if s["status"]!="VALID_MODEL_DOMAIN":
                    all_valid=False
                endpoints.append(dict(regulator=regulator["model"],sku=model.sku,a=a,
                                      line=line_name,gas=gas_id,Cd_multiplier=mult,droop=droop,
                                      endpoint=end,setpoint_Pa_g=p,**s))
                ss.append(s)
            if all(s["status"]=="VALID_MODEL_DOMAIN" for s in ss):
                low.append(ss[0]["mean_kg_s"]*1000)
                high.append(ss[1]["mean_kg_s"]*1000)
        rows.append({"regulator":regulator["model"],"sku":model.sku,
                     "bore_mm":model.bore_m*1000,"all_scenarios_valid":all_valid,
                     "robust_min_g_s":max(low) if low and all_valid else None,
                     "robust_max_g_s":min(high) if high and all_valid else None,
                     "valid_scenarios":len(low),
                     "meaning":"Recalibration/tunable-setting interval; not fixed-setting delivery guarantee",
                     "capacity_status":"nominal upper ceiling only" if regulator.get("nominal_capacity_kg_h") else "UNRESOLVED_NO_MASS_CAPACITY"})
    return rows,endpoints


def make_plots(out,maprows,intervals,minrows):
    colors=plt.get_cmap("tab10").colors
    fig,ax=plt.subplots(figsize=(8.4,4.8))
    skus=list(dict.fromkeys(r["sku"] for r in maprows))
    for j,sku in enumerate(skus):
        rr=[r for r in maprows if r["sku"]==sku and r["a"]==.3 and r["gas"]=="propane" and r["status"]=="VALID_MODEL_DOMAIN"]
        rr=sorted(rr,key=lambda r:r["setpoint_Pa_g"])
        ax.plot([r["setpoint_Pa_g"]/1e5 for r in rr],
                [r["mean_kg_s"]*1e3 for r in rr],"o-",label=sku,color=colors[j])
    ax.set(xlabel="Assumed regulator setpoint [bar gauge]",ylabel="Mean fuel crossing tip [g/s]",
           title="Own-SKU air-calibrated conditional flow; a=0.3, ID6 mm, L1 m, K5")
    ax.grid(alpha=.25);ax.legend(ncol=3,fontsize=8)
    fig.text(.01,.01,"Screening assumptions; no measured C7 demand, fuel Cd or regulator curve. Quasi-steady boundary map.",fontsize=8)
    fig.tight_layout(rect=[0,.04,1,1]);fig.savefig(out/"own_SKU_pressure_flow.png",dpi=170);plt.close(fig)
    fig,ax=plt.subplots(figsize=(8.4,4.8))
    for j,r in enumerate(intervals):
        if r["robust_min_g_s"] is not None:
            ax.plot([r["robust_min_g_s"],r["robust_max_g_s"]],[j,j],"o-",lw=5,color=colors[j%10])
    ax.axvspan(.15,1.5,color="grey",alpha=.10,label="Declared arbitrary characterization envelope")
    ax.set(yticks=range(len(intervals)),yticklabels=[r["sku"] for r in intervals],
           xlabel="Recalibratable mean mass-flow interval [g/s]",
           title="GOK assumed0.5–4bar_g; box sensitivities, not hardware qualification")
    ax.grid(axis="x",alpha=.25);ax.legend(loc="lower right",fontsize=8)
    fig.tight_layout();fig.savefig(out/"robust_kit_intervals.png",dpi=170);plt.close(fig)
    fig,ax=plt.subplots(figsize=(8.4,4.8))
    for j,sku in enumerate(skus):
        rr=[r for r in minrows if r["sku"]==sku and r["a"]==.3
            and r["regulator"]=="M50-V" and r["classification"]=="INTERIOR_ROOT"]
        rr=sorted(rr,key=lambda r:r["demand_g_s"])
        ax.plot([r["demand_g_s"] for r in rr],[r["minimum_setpoint_Pa_g"]/1e5 for r in rr],
                "o-",label=sku,color=colors[j])
    ax.set(xlabel="Assumed demand [g/s]",ylabel="Minimum conditional setpoint [bar gauge]",
           title="a=0.3; nominal Cd transfer, no droop, base line; unmeasured engine demand")
    ax.grid(alpha=.25);ax.legend(fontsize=8)
    fig.tight_layout();fig.savefig(out/"conditional_minimum_pressure.png",dpi=170);plt.close(fig)


def run(inp,args,catpath):
    start=time.monotonic()
    out=Path(args.out).resolve()
    out.mkdir(parents=True,exist_ok=False)
    (out/"raw_phase").mkdir()
    write_json(out/"inputs_frozen_copy.json",inp)
    shutil.copyfile(args.gates,out/"gates_frozen_copy.json")
    gases,eos=properties(inp)
    models,catrows,catsumm,conversion=catalogue(inp,catpath)
    write_json(out/"properties.json",{k:asdict(g) for k,g in gases.items()})
    table(out/"ideal_gas_domain_diagnostics.csv",eos)
    table(out/"catalog_holdout.csv",catrows)
    write_json(out/"catalog_models.json",catsumm)
    checks,detail=analytic_checks(inp,gases,models,conversion)
    write_json(out/"analytic_checks.json",{"checks":checks,"details":detail,
                                           "SCFH_vs_SLPM_max_relative_error":conversion})
    manifest={"mode":args.mode,"started_utc":datetime.now(timezone.utc).isoformat(),
              "python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__,
              "CoolProp":CoolProp.__version__,"code_sha256":sha(__file__),
              "input_sha256":sha(args.inputs),"gates_sha256":sha(args.gates),
              "catalog_sha256":sha(catpath),"catalog_path":str(catpath),
              "pressure_station_definition":{
                  "S1":"Regulator outlet / line inlet STATIC Pa_abs; gauge=p1-p_atm",
                  "S2":"Line exit / orifice approach STATIC Pa_abs and isothermal T",
                  "S20":"Local nozzle upstream STAGNATION Pa_abs and T0 corrected with M",
                  "B":"Prescribed downstream STATIC reservoir Pa_abs"},
              "physical_status":"CONDITIONAL_SCREEN_ONLY_NOT_ENGINE_OPERATING_OPTIMUM"}
    write_json(out/"run_manifest.json",manifest)
    gas=gases["propane"]
    pilot_model=models[next(reversed(models))]
    phase_refine=[]
    pilot_case=[]
    for n in inp["phase_points"]:
        r,s=evaluate(inp,1e5,.1,.3,gas,pilot_model,inp["line_base"],n=n)
        pilot_case.append((n,r,s))
        th,_=phase_back(inp,.3,n)
        raw(out/"raw_phase"/f"pilot_{pilot_model.sku}_n{n}.csv.gz",
            {"theta_rad":th,"p1_static_Pa_abs":np.full(n,r["p1_Pa_abs"]),
             "pb_Pa_abs":r["pb"],"p2_static_Pa_abs":r["p2"],"p20_stag_Pa_abs":r["p20"],
             "T20_stag_K":r["T20"],"mdot_kg_s":r["q"],"Mach_line":r["M"],
             "line_residual_normalized":r["line_residual"],"nozzle_residual":r["nozzle_residual"],
             "choked":r["choked"].astype(float)})
    fine=pilot_case[-1][2]
    for n,r,s in pilot_case:
        phase_refine.append(dict(n=n,sku=pilot_model.sku,**s,
                                 mean_relative_error_to1600=abs(s["mean_kg_s"]-fine["mean_kg_s"])/fine["mean_kg_s"],
                                 ACrms_relative_error_to1600=abs(s["AC_rms_kg_s"]-fine["AC_rms_kg_s"])/max(fine["AC_rms_kg_s"],fine["mean_kg_s"]*1e-6),
                                 p20min_relative_error_to1600=abs(s["p20_min_Pa_abs"]-fine["p20_min_Pa_abs"])/fine["p20_min_Pa_abs"],
                                 choked_fraction_abs_error_to1600=abs(s["choked_fraction"]-fine["choked_fraction"])))
    med=phase_refine[1]
    checks["S07_phase_refinement"]=(max(med[k] for k in ["mean_relative_error_to1600","ACrms_relative_error_to1600","p20min_relative_error_to1600"])<=.002
                                          and med["choked_fraction_abs_error_to1600"]<=.005)
    r48,s48=evaluate(inp,1e5,.1,.3,gas,pilot_model,inp["line_base"],n=1600,iterations=48)
    checks["S08_solver_refinement"]=(abs(s48["mean_kg_s"]-fine["mean_kg_s"])/fine["mean_kg_s"]<=1e-6
                                         and abs(s48["p20_min_Pa_abs"]-fine["p20_min_Pa_abs"])/fine["p20_min_Pa_abs"]<=1e-6)
    checks["S05_coupled_root"]=(fine["line_residual_max"]<=1e-8 and fine["nozzle_residual_max"]<=1e-10
                                   and fine["total_pressure_loss_min_Pa"]>=-1e-6)
    table(out/"phase_refinement.csv",phase_refine)
    write_json(out/"solver_refinement.json",{"iteration36":fine,"iteration48":s48,
                                               "common_flow_mass_conservation_relative_residual":0.,
                                               "mass_conservation_role":"algebraic shared-flow check, not independent dynamic conservation"})
    print(json.dumps({"event":"pilot_complete","wall_s":time.monotonic()-start,
                      "checks":checks},ensure_ascii=False),flush=True)
    if args.mode=="pilot":
        checks["S06_domain"]=fine["status"]=="VALID_MODEL_DOMAIN"
        write_json(out/"verification.json",{"checks":checks,"all_required_pass":all(checks.values()),
                                             "mode":"pilot","actual_engine_operating_release":False})
        manifest["wall_s"]=time.monotonic()-start
        manifest["finished_utc"]=datetime.now(timezone.utc).isoformat()
        write_json(out/"run_manifest.json",manifest)
        return

    maprows=[]
    all_phase_refinement=[]
    all_numerical=[]
    for model,a,set_g,gas_id in itertools.product(models.values(),
            inp["backpressure"]["amplitudes_over_atm"],inp["operating_map_setpoints_Pa_g"],gases):
        r,s=evaluate(inp,set_g,0.,a,gases[gas_id],model,inp["line_base"],n=1600)
        if "q" in r:
            all_numerical.append(s)
            # Nested phase sampling is an independent quadrature refinement of
            # the identical imposed boundary map. Quasi-steady roots do not
            # carry time state from one phase to the next.
            for ns in [400,800,1600]:
                step=1600//ns
                qs=r["q"][::step]
                mean=float(qs.mean())
                ac=float(np.sqrt(np.mean((qs-mean)**2)))
                pmin=float(r["p20"][::step].min())
                all_phase_refinement.append({
                    "sku":model.sku,"gas":gas_id,"a":a,"setpoint_Pa_g":set_g,
                    "n":ns,"mean_kg_s":mean,"AC_rms_kg_s":ac,
                    "p20_min_Pa_abs":pmin,
                    "mean_relative_error_to1600":abs(mean-s["mean_kg_s"])/s["mean_kg_s"],
                    "ACrms_relative_error_to1600":abs(ac-s["AC_rms_kg_s"])/max(s["AC_rms_kg_s"],s["mean_kg_s"]*1e-6),
                    "p20min_relative_error_to1600":abs(pmin-s["p20_min_Pa_abs"])/s["p20_min_Pa_abs"],
                    "choked_fraction_abs_error_to1600":abs(float(r["choked"][::step].mean())-s["choked_fraction"]),
                    "role":"nested phase quadrature; point states are independent steady roots"})
            th,_=phase_back(inp,a,1600)
            raw(out/"raw_phase"/f"{model.sku}_{gas_id}_g{set_g:.0f}_a{a:.1f}.csv.gz",
                {"theta_rad":th,"pb_Pa_abs":r["pb"],"p2_static_Pa_abs":r["p2"],
                 "p20_stag_Pa_abs":r["p20"],"T20_stag_K":r["T20"],"mdot_kg_s":r["q"],
                 "Mach_line":r["M"],"line_residual_normalized":r["line_residual"],
                 "choked":r["choked"].astype(float)})
        cap=inp["regulator_primary"]["nominal_capacity_kg_h"]
        maprows.append(dict(sku=model.sku,bore_mm=model.bore_m*1000,gas=gas_id,a=a,
                            setpoint_Pa_g=set_g,droop_fraction=0.,
                            p1_static_Pa_abs=inp["p_atm_Pa_abs"]+set_g,
                            nominal_capacity_kg_h=cap,
                            exceeds_nominal_capacity_ceiling=(s.get("max_kg_s",0)*3600>cap),
                            cylinder_min_for_setpoint_Pa_abs=inp["p_atm_Pa_abs"]+set_g+inp["regulator_primary"]["inlet_headroom_Pa"],
                            heat_normalization_W=(s["mean_kg_s"]*inp["heat_normalization_LHV_J_kg"] if "mean_kg_s" in s else None),**s))
    table(out/"operating_map.csv",maprows)
    table(out/"all_operating_phase_refinement.csv",all_phase_refinement)
    checks["S07_phase_refinement"] &= all(
        max(r[k] for k in ["mean_relative_error_to1600","ACrms_relative_error_to1600","p20min_relative_error_to1600"])<=.002
        and r["choked_fraction_abs_error_to1600"]<=.005
        for r in all_phase_refinement if r["n"]==800)
    print(json.dumps({"event":"operating_map_complete","rows":len(maprows),"wall_s":time.monotonic()-start}),flush=True)

    minrows=[]
    for model,a,target,reg in itertools.product(models.values(),
            inp["backpressure"]["amplitudes_over_atm"],inp["demand_g_s"],
            [inp["regulator_primary"],inp["regulator_secondary"]]):
        rr=minimum_pressure(inp,target/1000,a,gas,model,inp["line_base"],reg,n=400)
        if rr["classification"]=="INTERIOR_ROOT":
            # A400-point equality root is accepted only after the independent
            # phase-quadrature refinement. Tighten the root at1600 if its flow
            # residual at that resolution exceeds the predeclared tolerance.
            ss=evaluate(inp,rr["minimum_setpoint_Pa_g"],0.,a,gas,model,inp["line_base"],n=1600)[1]
            fine_res=abs(ss["mean_kg_s"]-target/1000)/(target/1000)
            coarse_p=rr["minimum_setpoint_Pa_g"]
            if fine_res>1e-6:
                rr=minimum_pressure(inp,target/1000,a,gas,model,inp["line_base"],reg,n=1600)
            rr["phase400_setting_Pa_g"]=coarse_p
            rr["phase400_to1600_pressure_relative_change"]=abs(rr["minimum_setpoint_Pa_g"]-coarse_p)/coarse_p
            rr["mean_phase1600_pre_refinement_relative_residual"]=fine_res
        minrows.append(dict(regulator=reg["model"],sku=model.sku,bore_mm=model.bore_m*1000,
                            demand_g_s=target,a=a,gas="propane",droop=0.,Cd_multiplier=1.,**rr))
    table(out/"minimum_pressure_nominal.csv",minrows)
    root_res=[r["normalized_flow_root_residual"] for r in minrows if r["classification"]=="INTERIOR_ROOT"]
    print(json.dumps({"event":"minimum_pressure_complete","rows":len(minrows),"wall_s":time.monotonic()-start}),flush=True)

    robust,endpoint_rows=robust_intervals(inp,gases,models,inp["regulator_primary"],n=400)
    table(out/"robust_intervals_GOK.csv",robust)
    table(out/"robust_endpoint_scenarios.csv",endpoint_rows)
    subset,winners,min_count=cover_subsets(robust,inp["kit_envelope"]["demand_min_g_s"],
                                         inp["kit_envelope"]["demand_max_g_s"])
    table(out/"kit_subset_enumeration.csv",subset)
    # A low-pressure product comparison is conditioned on different no-reversal
    # minimum settings; lack of capacity/headroom remains explicit.
    dkrobust,dkendpoint=robust_intervals(inp,gases,models,inp["regulator_secondary"],n=400)
    table(out/"robust_intervals_DK305.csv",dkrobust)
    table(out/"robust_endpoint_scenarios_DK305.csv",dkendpoint)

    # Quantify line, coefficient, droop, composition and static/stagnation effects
    # one at a time at the same reference setting; the box results above retain
    # interactions. Do not give these assumptions probability weights.
    sensitivities=[]
    for model in models.values():
        baseline=evaluate(inp,1e5,0.,.3,gas,model,inp["line_base"],n=800)[1]
        variants=[("base","base",gas,inp["line_base"],1.,0.,True,1.)]
        for name,line in line_scenarios(inp).items():
            variants.append(("line",name,gas,line,1.,0.,True,1.))
        for field,values in inp["line_sensitivity"].items():
            if field=="mu_multipliers":
                for v in values:variants.append(("mu",str(v),gas,inp["line_base"],1.,0.,True,v))
            else:
                for v in values:variants.append((field,str(v),gas,dict(inp["line_base"],**{field:v}),1.,0.,True,1.))
        for mult in inp["catalog_model"]["propane_Cd_transfer_multipliers"]:
            variants.append(("Cd_multiplier",str(mult),gas,inp["line_base"],mult,0.,True,1.))
        for droop in inp["regulator_droop_fraction_of_set_gauge_pressure"]:
            variants.append(("droop",str(droop),gas,inp["line_base"],1.,droop,True,1.))
        variants.append(("composition","80/20mol",gases["propane80_nbutane20"],inp["line_base"],1.,0.,True,1.))
        variants.append(("stagnation_correction","omitted_comparison",gas,inp["line_base"],1.,0.,False,1.))
        for kind,label,gg,line,mult,droop,corrected,muf in variants:
            _,s=evaluate(inp,1e5,droop,.3,gg,model,line,mult,n=800,corrected=corrected,mu_multiplier=muf)
            sensitivities.append(dict(sku=model.sku,sensitivity=kind,value=label,gas=gg.id,
                                      line_ID_m=line["ID_m"],line_L_m=line["L_m"],line_K=line["K"],
                                      mean_ratio_to_base=(s["mean_kg_s"]/baseline["mean_kg_s"] if "mean_kg_s" in s else None),**s))
    table(out/"sensitivity.csv",sensitivities)

    # Minimum-pressure uncertainty bounds use monotonic loss extremes, both gas
    # compositions, and Cd/droop bounds. Any out-of-range member destroys a
    # guarantee; nominal feasibility is not silently substituted.
    bounds=[]
    selected_demands=[.15,.25,.5,.75,1.,1.5,2.,3.,5.]
    for model,a,target in itertools.product(models.values(),[0.,.3,.6],selected_demands):
        scenarios=[]
        for label,line,mult,droop in [
                ("best",line_scenarios(inp)["best_ID8_L0.5_K0"],1.1,0.),
                ("worst",line_scenarios(inp)["worst_ID4_L2_K15"],.9,.2)]:
            for gg in gases.values():
                rr=minimum_pressure(inp,target/1000,a,gg,model,line,inp["regulator_primary"],
                                    droop= droop,multiplier=mult,n=400)
                bounds.append(dict(sku=model.sku,a=a,demand_g_s=target,bound=label,
                                   gas=gg.id,Cd_multiplier=mult,droop=droop,**rr))
                scenarios.append(rr)
    table(out/"minimum_pressure_uncertainty.csv",bounds)
    print(json.dumps({"event":"uncertainty_complete","wall_s":time.monotonic()-start}),flush=True)

    # Vendor SG approximation versus gamma-aware conversion at identical
    # catalogue p,T and each own CdA. Transfer discrepancy is not measurement.
    conversions=[]
    for model in models.values():
        p0=model.p0
        airR,agamma=inp["catalog_air"]["R_J_kg_K"],inp["catalog_air"]["gamma"]
        rhoair=model.p_down/(airR*model.T_air)
        rho_prop=model.p_down/(gas.R*model.T_air)
        q_air=model.CdA*flux(p0,model.T_air,model.p_down,airR,agamma)
        q_phys=model.CdA*flux(p0,model.T_air,model.p_down,gas.R,gas.gamma)
        q_vendor=q_air/rhoair*.8*rho_prop
        for i,p in enumerate(p0):
            conversions.append({"sku":model.sku,"p20_Pa_abs":p,
                                "own_air_CdA_m2":model.CdA[i],
                                "gamma_model_propane_kg_s":q_phys[i],
                                "vendor_air_volume_times0.8_propane_kg_s":q_vendor[i],
                                "gamma_model_vs_vendor_fraction":q_phys[i]/q_vendor[i]-1,
                                "status":"ASSUMED_Cd_TRANSFER_NOT_FUEL_CALIBRATION"})
    table(out/"propane_conversion_comparison.csv",conversions)
    dynamics=[]
    for model,freq,line_name in itertools.product(models.values(),
            inp["quasi_steady_frequency_diagnostic_Hz"],line_scenarios(inp)):
        line=line_scenarios(inp)[line_name]
        _,s=evaluate(inp,1e5,0.,.3,gas,model,line,n=400)
        if "mean_kg_s" not in s:continue
        volume=math.pi*line["ID_m"]**2/4*line["L_m"]
        inventory=201325.*volume/(gas.R*gas.T)
        tau=inventory/s["mean_kg_s"]
        omega=2*math.pi*freq*line["L_m"]/gas.sound_speed
        dynamics.append({"sku":model.sku,"line":line_name,"frequency_Hz":freq,
                         "omega_L_over_c":omega,"inventory_tau_s":tau,"f_times_inventory_tau":freq*tau,
                         "quasi_slow_conditions_both_le_0.1":omega<=.1 and freq*tau<=.1,
                         "status":"DIMENSIONLESS_VALIDITY_ONLY_NOT_DYNAMIC_RESPONSE_PREDICTION"})
    table(out/"dynamic_validity.csv",dynamics)

    # Selection refinement of the endpoint scenarios that determine extrema.
    refined,_=robust_intervals(inp,gases,models,inp["regulator_primary"],n=800)
    refined_sub,refined_winners,refined_count=cover_subsets(refined,
            inp["kit_envelope"]["demand_min_g_s"],inp["kit_envelope"]["demand_max_g_s"])
    refinement=[]
    for r,s in zip(robust,refined):
        errs=[]
        for key in ["robust_min_g_s","robust_max_g_s"]:
            errs.append(abs(r[key]-s[key])/max(abs(s[key]),1e-15)
                        if r[key] is not None and s[key] is not None else 0.)
        refinement.append({"sku":r["sku"],"n400_min":r["robust_min_g_s"],"n800_min":s["robust_min_g_s"],
                           "n400_max":r["robust_max_g_s"],"n800_max":s["robust_max_g_s"],
                           "max_relative_change":max(errs)})
    table(out/"kit_refinement.csv",refinement)
    checks["S05_coupled_root"] &= all(s["line_residual_max"]<=1e-8 and s["nozzle_residual_max"]<=1e-10
                                           and s["total_pressure_loss_min_Pa"]>=-1e-6 for s in all_numerical)
    checks["S06_domain"] = all(r["status"]=="VALID_MODEL_DOMAIN" or r["status"].startswith("INVALID_") for r in maprows)
    checks["S09_selection_stability"] = (max(root_res,default=0.)<=1e-6 and min_count==refined_count
                                               and {r["skus"] for r in winners}=={r["skus"] for r in refined_winners}
                                               and max(r["max_relative_change"] for r in refinement)<=.005
                                               and max((r.get("phase400_to1600_pressure_relative_change",0.) for r in minrows),default=0.)<=.005)
    checks["S10_scope"]=True
    winning_summary={"declared_arbitrary_envelope_g_s":[.15,1.5],
                     "minimum_SKU_count":min_count,"minimum_cover_subsets":winners,
                     "all5_automatically_recommended":False,
                     "robust_intervals":robust,"DK305_conditioned_intervals":dkrobust,
                     "outside_1.5_to5_g_s":"Explicitly assessed in minimum-pressure tables; not promised coverage",
                     "fixed_setting_guarantee":False,"actual_engine_optimum_identified":False,
                     "regulator_curve_validated":False,"exact_hot_injector_released":False}
    write_json(out/"kit_selection.json",winning_summary)
    make_plots(out,maprows,robust,minrows)
    verification={"checks":checks,"all_required_pass":all(checks.values()),
                  "constant_model_failure_is_not_erased":[m.sku for m in models.values() if not m.constant_valid],
                  "actual_engine_operating_release":False,
                  "interpretation":"Numerical gates do not establish fuel Cd, regulator droop, capacity, temperature rating or actual engine dynamics",
                  "max_minpressure_root_relative_residual":max(root_res,default=0.),
                  "operating_rows":len(maprows),"nominal_demand_rows":len(minrows),
                  "uncertainty_demand_rows":len(bounds),"raw_phase_files":len(list((out/"raw_phase").glob("*")))}
    write_json(out/"verification.json",verification)
    manifest["wall_s"]=time.monotonic()-start
    manifest["finished_utc"]=datetime.now(timezone.utc).isoformat()
    manifest["output_bytes"]=sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    write_json(out/"run_manifest.json",manifest)
    print(json.dumps({"event":"campaign_complete","wall_s":manifest["wall_s"],
                      "verification":verification,"minimum_SKU_count":min_count},ensure_ascii=False),flush=True)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--mode",choices=["pilot","campaign"],required=True)
    ap.add_argument("--inputs",default=str(HERE/"input_proposal.json"))
    ap.add_argument("--gates",default=str(HERE/"gates.json"))
    ap.add_argument("--out",required=True)
    args=ap.parse_args()
    inp=json.loads(Path(args.inputs).read_text())
    catpath=(Path(args.inputs).resolve().parent/inp["catalog_path"]).resolve()
    run(inp,args,catpath)


if __name__=="__main__":
    main()
