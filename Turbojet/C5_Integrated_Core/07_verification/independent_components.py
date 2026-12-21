#!/usr/bin/env python3
"""F's independent, same-assumption component arithmetic and root replay.

No design modules imported. scipy's bounded optimization and Brent root solver
are separate numerical methods from the primary fixed scan/bisection code.
This is a checker, not an aerodynamic design program or validated map.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from scipy.optimize import brentq, minimize_scalar

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def static(pt,tt,v,cp=1005.,R=287.):
    temp=tt-v*v/(2*cp)
    if temp<=0:raise ValueError("nonpositive static temperature")
    pressure=pt*(temp/tt)**(cp/R)
    return pressure,temp,pressure/(R*temp)

def fixed_swirl_cr(m,pt,tt,area,ct,cp=1005.,R=287.):
    gam=cp/(cp-R)
    rad=(gam-1)/(gam+1)*(2*cp*tt-ct*ct)
    if rad<=0:raise ValueError("no positive-temperature meridional capacity")
    peak=math.sqrt(rad)
    fn=lambda cr:static(pt,tt,math.hypot(cr,ct),cp,R)[2]*area*cr-m
    if fn(peak)<0:raise ValueError("mass exceeds analytic fixed-swirl capacity")
    return brentq(fn,0,peak,xtol=1e-12,rtol=1e-13)

def impeller(m,n,p1,t1,c):
    cp,R=c["cp_air_J_kgK"],c["R_air_J_kgK"]
    d,b=c["D2_m"],c["b2_m"]
    beta=math.radians(c["beta2_from_tangent_deg"])
    z=c["blade_count_main"]+c["blade_count_splitter"]
    metal_area=(math.pi*d-z*c["thickness_te_m"]/math.sin(beta))*b
    area=metal_area*c["blockage_exit"]
    omega=n*math.pi/30;u=omega*d/2
    theta,delta=t1/c["reference_Tt_K"],p1/c["reference_Pt_Pa"]
    scale=c["mdot_ref_kg_s"]*(n/c["N_ref_rpm"])*delta/theta
    q=m/scale
    eta=c["eta_tt_impeller_ref"]-c["eta_penalty_quadratic"]*(q-1)**2
    if not 0<eta<=1:raise ValueError("efficiency outside (0,1]")
    def point(cr):
        ct=c["slip_factor"]*(u-cr/math.tan(beta))
        dh=u*ct;tt=t1+dh/cp
        if dh<=0:raise ValueError("nonpositive Euler head")
        pt=p1*(1+eta*dh/(cp*t1))**(cp/R)
        ps,ts,rho=static(pt,tt,math.hypot(cr,ct),cp,R)
        return ct,dh,tt,pt,ps,ts,rho,rho*cr*area
    high=min(math.sqrt(2*cp*t1)*.999,u*math.tan(beta)*.999)
    def cap(cr):
        try:return point(cr)[-1]
        except ValueError:return -1e9
    peak=minimize_scalar(lambda cr:-cap(cr),bounds=(0,high),method="bounded",options={"xatol":1e-10}).x
    if cap(peak)<m:raise ValueError("no low-Cr continuity root")
    cr=brentq(lambda cr:point(cr)[-1]-m,0,peak,xtol=1e-12,rtol=1e-13)
    ct,dh,tt,pt,ps,ts,rho,capacity=point(cr)
    rh,rt=c["eye_hub_radius_m"],c["eye_tip_radius_m"];dr=(rt-rh)/200
    bh,bt=math.radians(c["beta1_metal_hub_deg"]),math.radians(c["beta1_metal_tip_deg"])
    projection=sum((2*math.pi*(rh+(i+.5)*dr)-c["blade_count_main"]*c["thickness_le_m"]/math.sin(bh+(bt-bh)*(i+.5)/200))*dr for i in range(200))
    eyearea=projection*c["blockage_eye"];gam=cp/(cp-R)
    sonic=math.sqrt(2*cp*t1*(gam-1)/(gam+1))
    fn=lambda v:static(p1,t1,v,cp,R)[2]*eyearea*v-m
    if fn(sonic)<=0:raise ValueError("eye sonic capacity exceeded")
    c1=brentq(fn,0,sonic,xtol=1e-12,rtol=1e-13);ps1,ts1,rho1=static(p1,t1,c1,cp,R)
    sound1=math.sqrt(gam*R*ts1)
    mrel=math.hypot(c1,omega*rt)/sound1;mexit=math.hypot(cr,ct)/math.sqrt(gam*R*ts)
    nratio=n/math.sqrt(theta)/c["N_ref_rpm"]
    inside=(c["flow_ratio_min"]<=q<=c["flow_ratio_max"] and c["speed_ratio_min"]<=nratio<=c["speed_ratio_max"] and mrel<=c["mach_relative_eye_limit"] and mexit<=c["mach_exit_absolute_limit"])
    out={"Cr2_m_s":cr,"Ctheta2_m_s":ct,"dh_J_kg_air":dh,"Tt2_K":tt,"Pt2_Pa":pt,"Ps2_Pa":ps,"Ts2_K":ts,"rho2_kg_m3":rho,"mass_capacity_kg_s":capacity,"eta_tt_impeller":eta,"PR_impeller":pt/p1,"power_W":m*dh,"torque_N_m":m*dh/omega,"A2_metal_open_m2":metal_area,"A2_effective_m2":area,"flow_ratio_q":q,"Cax1_m_s":c1,"Ps1_Pa":ps1,"Ts1_K":ts1,"rho1_kg_m3":rho1,"A_eye_effective_assumed_m2":eyearea,"Mach_relative_eye_tip":mrel,"Mach_absolute_exit":mexit,"within_declared_screening_envelope":inside}
    visc=c.get("diagnostic_air_viscosity")
    if visc:
        mu=visc["mu_ref_Pa_s"]*(ts1/visc["T_ref_K"])**1.5*(visc["T_ref_K"]+visc["S_K"])/(ts1+visc["S_K"])
        out.update({"mu_inlet_Pa_s":mu,"Re_inlet_rho_U2_D2_over_mu":rho1*u*d/mu})
    return out

def diffuser(m,pt,tt,b,c):
    """Same exposed K ledger, taking the actual B effective exit area."""
    cp,R=1005.,287.
    r2,r3,b2=c["r2_m"],c["r3_m"],c["b2_m"]
    b3=c.get("b3_m",b2);a2=b["A2_effective_m2"];ct2=b["Ctheta2_m_s"]
    cr2=fixed_swirl_cr(m,pt,tt,a2,ct2);v2=math.hypot(cr2,ct2);ps2,ts2,rho2=static(pt,tt,v2)
    q2=.5*rho2*v2*v2;alpha=math.atan2(cr2,abs(ct2))
    vaned=c.get("kind")=="vaned"
    ct3=ct2*r2/r3*c.get("swirl_retention",.35 if vaned else .96)
    blockage=c.get("vane_count_assumed",12)*c.get("vane_thickness_m",.001)/(2*math.pi*r3) if vaned else 0
    a3=2*math.pi*r3*b3*(1-blockage)
    cr3=fixed_swirl_cr(m,pt,tt,a3,ct3);v3=math.hypot(cr3,ct3);ps3,ts3,rho3=static(pt,tt,v3)
    kfr=c.get("Darcy_f",.024)*(r3-r2)/max(math.sin(alpha),.05)/(2*b2)*((v2+v3)/(2*v2))**2
    ksep=c.get("diffuser_separation_K",.04+max(0,a3/a2-1.35)**2*.15)
    losses={"radial_wall_friction":kfr*q2,"inlet_nonuniform_mixing":c.get("inlet_velocity_COV",.2)**2*q2,"radial_separation_allowance":ksep*q2}
    if vaned:
        incidence=math.degrees(alpha)-c.get("vane_design_inlet_angle_from_tangent_deg",7.4)
        losses["vane_profile_incidence"]=(c.get("vane_profile_K",.1)+c.get("vane_incidence_K_per_deg2",.002)*incidence**2)*q2
    aret=math.pi*(c["return_Ro_m"]**2-c["return_Ri_m"]**2)
    apl=math.pi*(c["plenum_Ro_m"]**2-c["plenum_Ri_m"]**2)
    beta=1-c["fuel_projected_blockage_fraction"]
    qret=.5*rho3*(m/(rho3*aret))**2
    qswirl=.5*rho3*ct3**2
    qpl=.5*rho3*(m/(rho3*apl))**2
    losses["return_meridional_turn"]=c.get("bend_K",.65)*qret
    losses["return_secondary_swirl_allowance"]=c.get("return_swirl_drag_K",.12)*qswirl
    losses["return_to_plenum_meridional_expansion"]=(1-min(1,aret/apl))**2*qret
    losses["fuel_manifold_branches_obstruction"]=((1/beta-1)**2+c.get("fuel_drag_Cd",1.1)*(1-beta)/beta**2)*qpl
    losses["plenum_swirl_mixing"]=c.get("plenum_swirl_mix_fraction",.35)*qswirl
    loss=sum(losses.values());pt3=pt-loss
    ct_exit=ct3*c.get("plenum_exit_swirl_factor",.55)
    cr_exit=fixed_swirl_cr(m,pt3,tt,apl*beta,ct_exit)
    p_exit,t_exit,rho_exit=static(pt3,tt,math.hypot(cr_exit,ct_exit))
    return {"Pt3_Pa":pt3,"Tt3_K":tt,"loss_Pa":loss,"components_Pa":losses,"A2_effective_m2":a2,"Cr2_m_s":cr2,"Cr3_m_s":cr_exit,"Ctheta3_m_s":ct_exit,"p3_Pa":p_exit,"T3_K":t_exit,"rho3_kg_m3":rho_exit,"plenum_effective_area_m2":apl*beta}

def compare(own,saved,rtol=1e-8,atol=1e-9):
    delta={k:own[k]-saved[k] for k in own.keys()&saved.keys() if isinstance(own[k],(int,float)) and isinstance(saved[k],(int,float))}
    bad={k:v for k,v in delta.items() if abs(v)>max(atol,rtol*abs(saved[k]))}
    return {"minus_saved":delta,"out_of_tolerance":bad,"status":"FAIL" if bad else "PASS"}

def run(root,out):
    shared=root/"shared/parameters.json";p=json.loads(shared.read_text())
    savedpath=root/"03_compressor/results/results.json";saved=json.loads(savedpath.read_text())
    answer={"method":"Independent equations + scipy bounded optimization/Brent; no design imports","shared_path":str(shared),"shared_sha256":sha(shared),"reported_shared_sha256":saved["config_sha256"],"version_match":sha(shared)==saved["config_sha256"],"compressor_reference":{},"sweep":{},"limitations":["Same uncalibrated Euler/slip/efficiency/K models as under review; numerical consistency only.","No independent turbulence, rotating CFD or measured performance evidence.","No allowed speed, hot clearance or endurance is established."]}
    for name,b in saved["references"].items():
        cfg=dict(p["variants"][name]["compressor"]);cfg["diagnostic_air_viscosity"]=p["system"]["properties"].get("diagnostic_air_viscosity");i=b["inputs"]
        own=impeller(i["mdot_air_kg_s"],i["N_rpm"],i["Pt1_Pa"],i["Tt1_K"],cfg)
        result={"independent":own,"comparison":compare(own,b)}
        try:result["diffuser_independent_from_same_S2"]=diffuser(i["mdot_air_kg_s"],own["Pt2_Pa"],own["Tt2_K"],own,p["variants"][name]["diffuser"])
        except ValueError as e:result["diffuser_independent_error"]=str(e)
        answer["compressor_reference"][name]=result
    csvpath=root/"03_compressor/results/reduced_order_speed_flow_sweep.csv"
    rows=list(csv.DictReader(csvpath.open()));checked=0;bad=[];no_data=0
    worst={}
    for index,row in enumerate(rows):
        if not row.get("Pt2_Pa"):
            no_data+=1;continue
        converted={k:float(v) for k,v in row.items() if k in {"N_rpm","mdot_kg_s","PR_impeller","Pt2_Pa","Tt2_K","eta_tt_impeller","dh_J_kg_air","power_W","Cr2_m_s","Ctheta2_m_s","flow_ratio_q"} and v!=""}
        try:
            own=impeller(converted["mdot_kg_s"],converted["N_rpm"],saved["Pt1_Pa"],saved["Tt1_K"],p["variants"][row["variant"]]["compressor"])
            checked+=1;c=compare(own,converted)
            if c["status"]!="PASS":bad.append({"row_index":index,"variant":row["variant"],**c})
            for k,v in c["minus_saved"].items():worst[k]=max(worst.get(k,0),abs(v)/max(abs(converted[k]),1e-20))
        except ValueError as e:bad.append({"row_index":index,"error":str(e)})
    answer["sweep"]={"source_sha256":sha(csvpath),"total_rows":len(rows),"numeric_rows_replayed":checked,"rows_without_saved_numeric_solution":no_data,"max_relative_difference_by_field":worst,"failures":bad,"status":"FAIL" if bad else "PASS"}
    answer["status"]="PASS" if answer["version_match"] and not bad and all(x["comparison"]["status"]=="PASS" for x in answer["compressor_reference"].values()) else "FAIL"
    out.write_text(json.dumps(answer,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"status":answer["status"],"shared_sha256":answer["shared_sha256"],"sweep":{k:v for k,v in answer["sweep"].items() if k not in ["failures","max_relative_difference_by_field"]},"failures":len(bad)}))

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--root",type=Path,default=Path(__file__).resolve().parent.parent);ap.add_argument("--out",type=Path,default=Path(__file__).with_name("component_replay.json"));a=ap.parse_args();run(a.root,a.out)
