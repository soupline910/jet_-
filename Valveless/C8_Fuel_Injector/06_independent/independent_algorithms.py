"""Independent algebra for C8 review; never imports primary project modules.

NASA7 data will be shared model data, not a model-independent source.  Equilibrium
is solved through element potentials and least squares, not Cantera.equilibrate.
The nozzle calculation is derived through exit Mach/density/velocity, rather
than reusing the primary pressure-ratio mass-flux function.
"""
from __future__ import annotations

import math
from typing import Sequence

import numpy as np
from scipy.optimize import least_squares
from scipy.special import logsumexp

RU = 8314.46261815324  # exact SI gas constant, J/(kmol K)


def nasa7(temperature_K: float, coefficients: Sequence[float]):
    """Return cp/R, h/(RT), s/R for Cantera-style 15-number NASA7 data."""
    if len(coefficients) != 15:
        raise ValueError("Independent evaluator supports NASA7 only")
    t = float(temperature_K)
    if t <= 0:
        raise ValueError("Nonpositive absolute temperature")
    a = coefficients[1:8] if t >= coefficients[0] else coefficients[8:15]
    a1, a2, a3, a4, a5, a6, a7 = a
    cp = a1 + a2*t + a3*t*t + a4*t**3 + a5*t**4
    h = a1 + a2*t/2 + a3*t*t/3 + a4*t**3/4 + a5*t**4/5 + a6/t
    s = a1*math.log(t) + a2*t + a3*t*t/2 + a4*t**3/3 + a5*t**4/4 + a7
    return cp, h, s


def nozzle_via_exit_mach(pa: float, ta: float, gas_a: dict,
                         pb: float, tb: float, gas_b: dict,
                         area_m2: float, cd: float):
    """Signed flow A->B, both reservoirs stagnation states; inviscid ideal gas."""
    if min(pa, pb, ta, tb, area_m2, cd) <= 0:
        raise ValueError("All nozzle states, area, Cd must be strictly positive")
    if pa == pb:
        return {"mdot_kg_s": 0.0, "direction": 0, "choked": False,
                "donor": "none", "massflux_kg_m2_s": 0.0}
    forward = pa > pb
    pu, pd, tu, gas = (pa, pb, ta, gas_a) if forward else (pb, pa, tb, gas_b)
    gamma, rgas = float(gas["gamma"]), float(gas["R_J_kg_K"])
    if gamma <= 1 or rgas <= 0:
        raise ValueError("Nonphysical gas constants")
    ratio = pd/pu
    rcritical = (2/(gamma+1))**(gamma/(gamma-1))
    choked = ratio <= rcritical
    mach = 1.0 if choked else math.sqrt(
        2/(gamma-1)*math.expm1(-(gamma-1)/gamma*math.log(ratio)))
    texit = tu/(1+(gamma-1)*mach*mach/2)
    pexit = pu*(texit/tu)**(gamma/(gamma-1))
    velocity = mach*math.sqrt(gamma*rgas*texit)
    density = pexit/(rgas*texit)
    flux = density*velocity
    cp = gamma*rgas/(gamma-1)
    href = float(gas.get("h_const_J_kg", 0.0))
    h0 = cp*tu+href
    hstatic = cp*texit+href
    sign = 1 if forward else -1
    return {"mdot_kg_s": sign*cd*area_m2*flux,
            "direction": sign, "donor": "A" if forward else "B",
            "choked": choked, "pressure_ratio": ratio,
            "critical_pressure_ratio": rcritical,
            "exit_Mach": mach, "exit_temperature_K": texit,
            "exit_pressure_Pa": pexit, "exit_velocity_m_s": velocity,
            "massflux_kg_m2_s": flux, "donor_h0_J_kg": h0,
            "h_plus_ke_error_J_kg": hstatic+velocity**2/2-h0}


def equilibrium_from_element_potentials(species: list[dict], elements: list[str],
                                        element_kmol_kg: Sequence[float],
                                        target_h_J_kg: float, pressure_Pa: float,
                                        seed_T_K: float = 2200.0):
    """Independent constrained ideal-gas equilibrium/HP solve.

    Unknowns are dimensionless elemental potentials, log total kmol/kg and log T.
    Mole fractions follow the ideal-gas chemical potential stationarity equation.
    Four atomic balances, normalization and enthalpy close the system for CHON.
    No primary output composition is required as a seed. Same NASA7 coefficients
    and allowed species are used, so this is algorithm-independent only.
    """
    b = np.asarray(element_kmol_kg, dtype=float)
    if len(b) != len(elements) or np.any(b <= 0):
        raise ValueError("Each selected element requires a positive atom inventory")
    atoms = np.array([[s["composition"].get(e, 0.0) for e in elements]
                      for s in species], dtype=float)
    mw = np.array([s["molecular_weight"] for s in species], dtype=float)
    pref = np.array([s.get("reference_pressure_Pa", 101325.0) for s in species])
    logp = np.log(pressure_Pa/pref)
    coeff = [s["coeffs"] for s in species]
    logb = np.log(b)

    def props(t):
        vals = np.array([nasa7(t, a) for a in coeff])
        return vals[:, 1], vals[:, 2]

    # A broad stable-product seed fixes numerical scale; no primary solution used.
    major_guess = {"CO2": .10, "H2O": .18, "N2": .70, "O2": .005,
                   "CO": .01, "H2": .005}
    hrt, sr = props(seed_T_K)
    rows, rhs = [], []
    for i, s in enumerate(species):
        if s["name"] in major_guess:
            rows.append(atoms[i])
            rhs.append(hrt[i]-sr[i]+math.log(major_guess[s["name"]])+logp[i])
    lam0 = np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=None)[0]
    n0 = 1/29.0  # kmol/kg initial numerical guess, not an air property assumption
    z0 = np.r_[lam0, math.log(n0), math.log(seed_T_K)]

    def residual(z):
        lam, logn, t = z[:-2], z[-2], math.exp(z[-1])
        hrt, sr = props(t)
        logx = atoms@lam - (hrt-sr) - logp
        norm = logsumexp(logx)
        atomres = [logn + logsumexp(logx[atoms[:, k] > 0] +
                   np.log(atoms[atoms[:, k] > 0, k])) - logb[k]
                   for k in range(len(elements))]
        x = np.exp(logx-norm)
        h = RU*t*np.dot(x, hrt)/np.dot(x, mw)
        return np.r_[norm, atomres, (h-target_h_J_kg)/1e6]

    lower = np.r_[np.full(len(elements), -1000.0), -30.0, math.log(300.0)]
    upper = np.r_[np.full(len(elements), 1000.0), 10.0, math.log(4000.0)]
    result = least_squares(residual, z0, bounds=(lower, upper), method="trf",
                           xtol=1e-12, ftol=1e-12, gtol=1e-12, max_nfev=1000,
                           x_scale="jac")
    lam, t = result.x[:-2], math.exp(result.x[-1])
    hrt, sr = props(t)
    logx = atoms@lam-(hrt-sr)-logp
    x = np.exp(logx-logsumexp(logx))
    y = x*mw/np.dot(x, mw)
    return {"success": bool(result.success), "message": result.message,
            "nfev": int(result.nfev), "temperature_K": t,
            "max_equation_residual": float(np.max(np.abs(residual(result.x)))),
            "element_potentials_RT": lam.tolist(),
            "X": {s["name"]: float(v) for s, v in zip(species, x)},
            "Y": {s["name"]: float(v) for s, v in zip(species, y)}}
