#!/usr/bin/env python3
"""Conditional 1D diffuser/return loss ledger, SI; not a compressor map.

API is intentionally independent of CFD.  Assumed K values are not calibrated
to NASA HECC/CC3 or to the C3 illustration.  S2 is an impeller-only station;
S3 is the plenum exit before combustor ports.  No combustor loss is included.
"""
from __future__ import annotations
import argparse, csv, json, math, pathlib

ROOT = pathlib.Path(__file__).resolve().parent
CP, R = 1005.0, 287.0
GAMMA = CP / (CP-R)

def _get(d, names, default=None):
    for n in names:
        if n in d and d[n] is not None:
            return float(d[n])
    return default

def static_from_total(Pt, Tt, velocity):
    T = Tt - velocity*velocity/(2*CP)
    if T <= 0:
        raise ValueError("Velocity exceeds positive-temperature total-state limit")
    p = Pt*(T/Tt)**(CP/R)
    return {"p_Pa":p,"T_K":T,"rho_kg_m3":p/(R*T),"Mach":velocity/math.sqrt(GAMMA*R*T)}

def solve_meridional(mdot, Pt, Tt, area, ctheta):
    """Subsonic low-Cr root; imposes flow for ROM only, not for CFD BCs."""
    maxv = math.sqrt(max(0,2*CP*Tt-ctheta*ctheta))*.999
    def flux(cr):
        s=static_from_total(Pt,Tt,math.hypot(cr,ctheta))
        return area*s["rho_kg_m3"]*cr
    # A finite choked maximum brackets the lower meridional root.
    samples=[maxv*i/1000 for i in range(1,1000)]
    last=0.
    for cr in samples:
        if flux(cr)>=mdot:
            lo,hi=last,cr
            for _ in range(65):
                mid=(lo+hi)/2
                if flux(mid)<mdot:lo=mid
                else:hi=mid
            cr=(lo+hi)/2
            return cr,static_from_total(Pt,Tt,math.hypot(cr,ctheta))
        last=cr
    raise ValueError("No subsonic meridional capacity at requested flow/area/swirl")

def evaluate(mdot_air_kg_s, Pt2_Pa, Tt2_K, compressor_result=None, config=None):
    """Return S3 and losses for A integration; all K assumptions are exposed.

    compressor_result accepts Ctheta2_m_s/Ctheta2_mps/Ctheta2 and A2_eff_m2.
    config is one variant geometry; N only scales supplied swirl if explicitly
    requested by upstream B. This function adds no Euler work or total heat.
    """
    c=dict(config or {})
    b=dict(compressor_result or {})
    m,pt,tt=map(float,(mdot_air_kg_s,Pt2_Pa,Tt2_K))
    if min(m,pt,tt)<=0:raise ValueError("positive mdot/Pt/Tt required")
    r2=float(c.get("r2_m",.070)); b2=float(c.get("b2_m",.008))
    r3=float(c.get("r3_m",.078)); b3=float(c.get("b3_m",b2))
    if r3<=r2:raise ValueError("radial diffuser exit must exceed r2")
    a2=_get(b,["A2_effective_m2","A2_eff_m2"],float(c.get("impeller_exit_effective_area_m2",2*math.pi*r2*b2*.94)))
    ct2=_get(b,["Ctheta2_m_s","Ctheta2_mps","Ctheta2","Ctheta_2_m_s"],float(c.get("swirl_Ctheta_m_s",301.2238)))
    cr2,s2=solve_meridional(m,pt,tt,a2,ct2)
    v2=math.hypot(cr2,ct2); q2=.5*s2["rho_kg_m3"]*v2*v2
    qtotal=pt-s2["p_Pa"]
    kind=c.get("kind","vaneless")
    retention=float(c.get("swirl_retention",.35 if kind=="vaned" else .96))
    ct3=ct2*r2/r3*retention
    vane_block=float(c.get("vane_count_assumed",12))*float(c.get("vane_thickness_m",.001))/(2*math.pi*r3) if kind=="vaned" else 0.
    a3=2*math.pi*r3*b3*(1-vane_block)
    # Local q evaluated at entry Pt to keep the assumed losses explicit, with
    # the final exit state solved again at the computed reduced Pt.
    cr3,srad=solve_meridional(m,pt,tt,a3,ct3)
    v3=math.hypot(cr3,ct3)
    alpha=math.atan2(cr2,abs(ct2))
    darcy=float(c.get("Darcy_f",.024))
    length=(r3-r2)/max(math.sin(alpha),.05)
    dh=2*b2
    kfr=darcy*length/dh*((v2+v3)/(2*v2))**2
    cov=float(c.get("inlet_velocity_COV",.20))
    kmix=cov*cov
    ar=a3/a2
    ksep=float(c.get("diffuser_separation_K",.04+max(0.,ar-1.35)**2*.15))
    kloss=[("radial_wall_friction",kfr*q2,q2,kfr),
           ("inlet_nonuniform_mixing",kmix*q2,q2,kmix),
           ("radial_separation_allowance",ksep*q2,q2,ksep)]
    if kind=="vaned":
        incidence=math.degrees(alpha)-float(c.get("vane_design_inlet_angle_from_tangent_deg",7.4))
        kvane=float(c.get("vane_profile_K",.10))+float(c.get("vane_incidence_K_per_deg2",.002))*incidence*incidence
        kloss.append(("vane_profile_incidence",kvane*q2,q2,kvane))
    else:incidence=None
    ri=float(c.get("return_Ri_m",.078));ro=float(c.get("return_Ro_m",.084))
    aret=math.pi*(ro*ro-ri*ri)
    if aret<=0:raise ValueError("negative return throat area")
    # Meridional q drives 90-degree turn; tangential drag gets its own ledger.
    rhoret=srad["rho_kg_m3"]
    vret=m/(rhoret*aret)
    qret=.5*rhoret*vret*vret
    kbend=float(c.get("bend_K",.65 if c.get("name","baseline")=="baseline" else .35))
    kloss.append(("return_meridional_turn",kbend*qret,qret,kbend))
    return_swirl_k=float(c.get("return_swirl_drag_K",.12 if kind=="vaneless" else .08))
    qswirl=.5*rhoret*ct3*ct3
    kloss.append(("return_secondary_swirl_allowance",return_swirl_k*qswirl,qswirl,return_swirl_k))
    pri=float(c.get("plenum_Ri_m",.041));pro=float(c.get("plenum_Ro_m",.084))
    apl=math.pi*(pro*pro-pri*pri)
    beta=1-float(c.get("fuel_projected_blockage_fraction",.16))
    aeff=apl*beta
    if not (0<beta<=1):raise ValueError("fuel blockage must be in [0,1)")
    kexpand=(1-min(1,aret/apl))**2
    kloss.append(("return_to_plenum_meridional_expansion",kexpand*qret,qret,kexpand))
    vpl=m/(rhoret*apl);qpl=.5*rhoret*vpl*vpl
    kfuel=(1/beta-1)**2+float(c.get("fuel_drag_Cd",1.1))*(1-beta)/(beta*beta)
    kloss.append(("fuel_manifold_branches_obstruction",kfuel*qpl,qpl,kfuel))
    # Tangential velocity decays only by the declared plenum mixing factor.
    plenum_swirl_mix=float(c.get("plenum_swirl_mix_fraction",.35))
    kloss.append(("plenum_swirl_mixing",plenum_swirl_mix*qswirl,qswirl,plenum_swirl_mix))
    loss=sum(x[1] for x in kloss)
    pt3=pt-loss
    validity=[]
    if kind=="vaned":validity.append("Vane throat, profile and incidence K uncalibrated; explicit vane design is absent")
    if s2["Mach"]>.8:validity.append("Inlet absolute Mach near/above .8: shocks/compressibility may invalidate low-order K assumptions")
    if math.degrees(alpha)<7:validity.append("Small inlet radial flow angle: vaneless stall/separation risk; no surge boundary modeled")
    if pt3<=0:raise ValueError("Assumed loss exceeds available Pt")
    # A mass-weighted effective plenum swirl cannot follow a single free vortex
    # radius; use an exposed factor and do not call this a radial profile.
    ct_exit=ct3*float(c.get("plenum_exit_swirl_factor",.55))
    cr_exit,s3=solve_meridional(m,pt3,tt,aeff,ct_exit)
    validity.append("Screening ROM: all friction/separation/mixing/obstruction coefficients require cold-flow calibration")
    return {"scope":"S2_impeller_exit_to_S3_plenum","pressure_scope":"impeller_only_required_upstream", "Pt3_Pa":pt3,"Tt3_K":tt,"p3_Pa":s3["p_Pa"],"T3_K":s3["T_K"],"loss_Pa":loss,"loss_fraction_Pt2":loss/pt,"Cp":(s3["p_Pa"]-s2["p_Pa"])/qtotal,"omega_qtotal":loss/qtotal,"inlet":{"Cr2_m_s":cr2,"Ctheta2_m_s":ct2,"speed_m_s":v2,"angle_from_tangent_deg":math.degrees(alpha),"dynamic_pressure_Pa":q2,"total_minus_static_Pa":qtotal,**s2},"outlet":{"Cr3_m_s":cr_exit,"Ctheta3_m_s":ct_exit,**s3},"radial_exit":{"Cr_m_s":cr3,"Ctheta_m_s":ct3},"areas":{"impeller_effective_m2":a2,"radial_exit_effective_m2":a3,"return_throat_gross_m2":aret,"plenum_gross_m2":apl,"plenum_effective_m2":aeff},"components":[{"name":n,"delta_Pt_Pa":dp,"local_q_Pa":q,"K_local":k} for n,dp,q,k in kloss],"validity":validity,"vane_incidence_deg":incidence,"assumptions":c}

def main():
    # CLI always reads the root frozen contract; evaluate() remains callable.
    from compare_losses import main as compare_main
    compare_main()

if __name__=="__main__":main()
