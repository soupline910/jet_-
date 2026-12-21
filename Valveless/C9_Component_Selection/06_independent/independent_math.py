"""Independent C9 audit primitives; no primary model is imported.

The nozzle is evaluated as exit density times velocity using a Mach inversion,
not the primary pressure-ratio flux implementation. Property data remain shared.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def nozzle_mach(CdA: float, p0: float, T0: float, pd: float,
                R: float, gamma: float) -> float:
    """Positive one-way ideal-gas nozzle mass flow [kg/s]."""
    if min(p0, T0, pd, R) <= 0 or gamma <= 1 or CdA < 0:
        raise ValueError("nonphysical nozzle input")
    if pd >= p0 or CdA == 0:
        return 0.0
    critical = (2.0/(gamma+1.0))**(gamma/(gamma-1.0))
    ratio = max(pd/p0, critical)
    M = math.sqrt(max(0.0, 2.0/(gamma-1.0) *
                           (ratio**(-(gamma-1.0)/gamma)-1.0)))
    T_exit = T0/(1.0+0.5*(gamma-1.0)*M*M)
    rho_exit = p0*ratio/(R*T_exit)
    speed = M*math.sqrt(gamma*R*T_exit)
    return CdA*rho_exit*speed


def signed_nozzle(CdA: float, p_left: float, p_right: float,
                  left: dict, right: dict) -> float:
    if p_left == p_right:
        return 0.0
    donor, pu, pd, sign = ((left, p_left, p_right, 1) if p_left > p_right
                           else (right, p_right, p_left, -1))
    return sign*nozzle_mach(CdA, pu, donor['T_K'], pd,
                           donor['R_J_kgK'], donor['gamma'])


def pressure_ratio_flux(CdA: float, p0: float, T0: float, pd: float,
                        R: float, gamma: float) -> float:
    """Textbook comparison only, independently transcribed for limit checks."""
    if pd >= p0:
        return 0.0
    r = pd/p0
    rc = (2/(gamma+1))**(gamma/(gamma-1))
    if r <= rc:
        coeff = math.sqrt(gamma)*(2/(gamma+1))**((gamma+1)/(2*(gamma-1)))
    else:
        coeff = math.sqrt(2*gamma/(gamma-1)*(r**(2/gamma)-r**((gamma+1)/gamma)))
    return CdA*p0/math.sqrt(R*T0)*coeff


def churchill(Re: float, relative_roughness: float) -> float:
    """Darcy friction factor; independently evaluated in logarithms."""
    if Re <= 0:
        return 0.0
    if Re < 1e-4:
        return 64/Re
    aa = (-2.457*math.log((7/Re)**0.9+0.27*relative_roughness))**16
    bb = (37530/Re)**16
    return 8*((8/Re)**12+(aa+bb)**(-1.5))**(1/12)


def static_to_stagnation(p: float, T: float, m: float, A: float,
                          R: float, gamma: float) -> tuple[float,float,float]:
    M = m*math.sqrt(R*T)/(A*p*math.sqrt(gamma))
    fac = 1+0.5*(gamma-1)*M*M
    return p*fac**(gamma/(gamma-1)), T*fac, M


def scalar_line_solve(p_entry: float, pb: float, T: float, R: float,
                      gamma: float, mu: float, diameter: float,
                      length: float, K: float, roughness: float,
                      cda_at_p0) -> dict:
    """Simultaneous mass/exit-static solve; unlike primary nested pressure root.

    Scipy least_squares has independent unknowns (mass,p_static). Its two
    equations are the integrated line momentum balance and Mach nozzle balance.
    The line is isothermal; local K is the primary's declared low-Mach model.
    """
    from scipy.optimize import least_squares
    A = math.pi*diameter*diameter/4
    if p_entry <= pb:
        return {'valid':False, 'reason':'reverse requires another model'}
    mscale = max(1e-8, nozzle_mach(cda_at_p0(p_entry),p_entry,T,pb,R,gamma))
    def eq(x):
        mass, pexit = x[0]*mscale, x[1]*p_entry
        p0,T0,M = static_to_stagnation(pexit,T,mass,A,R,gamma)
        model_mass = nozzle_mach(cda_at_p0(p0),p0,T0,pb,R,gamma)
        Re = 4*mass/(math.pi*diameter*mu)
        f = churchill(Re,roughness/diameter)
        loss = (mass/A)**2*R*T*(f*length/diameter+K+2*math.log(p_entry/pexit))
        return [(p_entry*p_entry-pexit*pexit-loss)/(p_entry*p_entry),
                (mass-model_mass)/mscale]
    sol=least_squares(eq,[0.95,max(pb/p_entry+1e-6,.97)],
                      bounds=([1e-10,max(pb/p_entry,1e-6)], [2,1]),
                      xtol=1e-13,ftol=1e-13,gtol=1e-13,max_nfev=1000)
    mass,pexit=sol.x[0]*mscale,sol.x[1]*p_entry
    p0,T0,M=static_to_stagnation(pexit,T,mass,A,R,gamma)
    return {'valid':bool(sol.success), 'mass_kg_s':mass,
            'tip_static_Pa':pexit,'tip_stagnation_Pa':p0,
            'tip_stagnation_T_K':T0,'Mach':M,
            'scaled_equations':eq(sol.x),'nfev':sol.nfev}
