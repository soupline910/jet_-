#!/usr/bin/env python3
"""Independent F replay of reported C5 thermodynamic roots and saved states.

Imports ONLY F's independently implemented component equations, not A/B/C/D
design code. Re-solves each reported local root with scipy hybr, without
claiming an independent global search, measured maps or engine validation.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
from scipy.optimize import brentq, root
from independent_components import impeller, diffuser, static, compare

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def throat(pt,tt,pback,area,cp,R):
    if pt<=pback:return {"mdot_kg_s":0.,"p_static_Pa":pback,"T_static_K":tt,"velocity_m_s":0.,"Mach":0.,"choked":False}
    gam=cp/(cp-R);pe=max(pback,pt*(2/(gam+1))**(gam/(gam-1)))
    ts=tt*(pe/pt)**(R/cp)
    vel=math.sqrt(2*cp*(tt-ts));rho=pe/(R*ts)
    return {"mdot_kg_s":rho*vel*area,"p_static_Pa":pe,"T_static_K":ts,"velocity_m_s":vel,"Mach":vel/math.sqrt(gam*R*ts),"choked":pe>pback}

def plain_subsonic(m,pt,tt,area,cp,R):
    gam=cp/(cp-R);sonic=math.sqrt(2*cp*tt*(gam-1)/(gam+1))
    fn=lambda v:static(pt,tt,v,cp,R)[2]*v*area-m
    if fn(sonic)<0:raise ValueError("plane exceeds sonic capacity")
    v=brentq(fn,0,sonic,xtol=1e-12,rtol=1e-13)
    p,t,rho=static(pt,tt,v,cp,R)
    return {"p_Pa":p,"T_K":t,"rho_kg_m3":rho,"velocity_m_s":v}

def local_orifice_flux(p,t,pdown,cp,R):
    return throat(p,t,pdown,1.,cp,R)["mdot_kg_s"]

def port_compatibility(m,pt4,tt4,pt5,tt5,mh,c,ca,cg,R):
    g=c["geometry"]
    inletarea=g.get("plenum_inlet_area_m2",math.pi*(g["plenum_inlet_outer_radius_m"]**2-g["plenum_inlet_inner_radius_m"]**2))
    pl=plain_subsonic(m,pt4,tt4,inletarea,ca,R)
    cda=sum(h.get("Cd",c.get("Cd_nominal",.65))*h["count"]*math.pi/4*(h["diameter_m"]**2-h.get("blockage_diameter_m",0.)**2) for h in g["hole_rows"])
    target=m*(1-c.get("seal_overboard_fraction",.02))
    capacity=cda*local_orifice_flux(pl["p_Pa"],pl["T_K"],0,ca,R)
    if target>capacity:return {"admissible":False,"reason":"ports_exceed_choked_capacity","capacity_kg_s":capacity,"target_kg_s":target}
    pressure=brentq(lambda pd:cda*local_orifice_flux(pl["p_Pa"],pl["T_K"],pd,ca,R)-target,0,pl["p_Pa"],xtol=1e-8)
    gasarea=math.pi*(g["outer_liner_inner_radius_m"]**2-g["inner_liner_outer_radius_m"]**2)
    out=plain_subsonic(mh,pt5,tt5,gasarea,cg,R)
    drop=pressure-out["p_Pa"]
    return {"admissible":drop>=0,"equivalent_liner_static_pressure_Pa":pressure,"S5_static_pressure_Pa":out["p_Pa"],"required_axial_static_drop_Pa":drop,"total_CdA_m2":cda}

def point(p,name,n,m,p6,tit,cold=False,with_ports=False):
    sys=p["system"];prop=sys["properties"];c=p["variants"][name]
    ca,cg,R,tr=(prop[k] for k in ["cp_air_J_kg_K","cp_gas_J_kg_K","R_J_kg_K","enthalpy_reference_K"])
    cp=ca if cold else cg
    a=sys["ambient"];pa,ta,vel=(a[k] for k in ["pressure_Pa","temperature_K","flight_velocity_m_s"])
    tt1=ta+vel**2/(2*ca);pt0=pa*(tt1/ta)**(ca/R);pt1=pt0*sys["inlet_total_pressure_recovery"]
    b=impeller(m,n,pt1,tt1,c["compressor"])
    if not b["within_declared_screening_envelope"]:raise ValueError("independent compressor screening envelope excluded")
    d=diffuser(m,b["Pt2_Pa"],b["Tt2_K"],b,c["diffuser"])
    pt4=d["Pt3_Pa"]*c.get("combustor_inlet_total_pressure_recovery",1.);tt4=d["Tt3_K"]
    cfg=dict(sys["burner"]);cfg.update(c["combustor"])
    bypass=m*sys["turbine_bypass_cooling_fraction_compressor_air"];m4=m-bypass
    leak=m4*cfg.get("seal_overboard_fraction",.02);mb=m4-leak
    ref=cfg.get("design_reference",{})
    mref=cfg.get("mdot_ref_kg_s",ref.get("mdot_air_kg_s",.20));pref=cfg.get("Pt_ref_Pa",ref.get("Pt4_Pa",220000.));tref=cfg.get("Tt_ref_K",ref.get("Tt4_K",400.))
    loss=cfg.get("total_pressure_loss_fraction_ref",cfg.get("pressure_loss_fraction",.06))*(m4/mref)**2*(tt4/tref)*(pref/pt4)**2
    pt5=pt4*(1-loss);tt5=tt4 if cold else tit
    eta=cfg.get("eta_combustion",.97);lhv=cfg.get("fuel",{}).get("LHV_J_kg",cfg.get("LHV_J_kg",43e6))
    wallfrac=0. if cold else cfg.get("heat_loss_fraction_of_released_heat_ref",.02)
    ha,hg=ca*(tt4-tr),cp*(tt5-tr)
    mf=0. if cold else mb*(hg-ha)/(eta*lhv*(1-wallfrac)-hg)
    mh=mb+mf;qwall=wallfrac*mf*eta*lhv
    tc=sys["turbine"];nref=tc["N_ref_rpm"]
    etat=tc["eta_tt_assumed"]*(1-tc.get("eta_speed_coefficient",0)*(n/nref-1)**2)
    if not 0<p6<pt5:raise ValueError("turbine p6 outside forward expansion interval")
    tt6c=tt5*(1-etat*(1-(p6/pt5)**(R/cp)))
    mixed=mh+bypass;cpm=(mh*cp+bypass*ca)/mixed
    tt6=tr+(mh*cp*(tt6c-tr)+bypass*ca*(tt4-tr))/(mixed*cpm)
    pt6=p6*tc.get("cooling_mix_total_pressure_recovery",1);pt7=pt6*sys["exhaust_total_pressure_recovery"]
    nc=dict(sys["nozzle"]);nc.update(c["nozzle"])
    area=nc.get("exit_area_m2",math.pi*nc["exit_diameter_m"]**2/4);ae=area*nc["discharge_coefficient"]
    noz=throat(pt7,tt6,pa,ae,cpm,R)
    turbine_area=tc["effective_CdA_m2"]*(1+tc.get("capacity_speed_coefficient",0)*(n/nref-1))
    capacity=throat(pt5,tt5,p6,turbine_area,cp,R)["mdot_kg_s"]
    pc=m*b["dh_J_kg_air"];pg=mh*cp*(tt5-tt6c);ps=pg*sys["mechanical_efficiency"]
    external=pc+sys["shaft_aux_power_W"]-ps
    out={"mdot_air_kg_s":m,"Pt1_Pa":pt1,"Tt1_K":tt1,"Pt2_Pa":b["Pt2_Pa"],"Tt2_K":b["Tt2_K"],"Pt3_Pa":d["Pt3_Pa"],"Tt3_K":d["Tt3_K"],"Pt4_Pa":pt4,"Tt4_K":tt4,"Pt5_Pa":pt5,"Tt5_K":tt5,"Pt6_core_Pa":p6,"Tt6_core_K":tt6c,"Pt6_Pa":pt6,"Tt6_K":tt6,"Pt7_Pa":pt7,"fuel_kg_s":mf,"leak_kg_s":leak,"hot_mdot_kg_s":mh,"bypass_cooling_kg_s":bypass,"heat_loss_W":qwall,"cp_mix":cpm,"compressor_power_W":pc,"turbine_gas_power_W":pg,"turbine_shaft_power_W":ps,"external_shaft_required_W":external,"conditional_net_thrust_N":mixed*noz["velocity_m_s"]-m*vel+(noz["p_static_Pa"]-pa)*ae,"nozzle":noz,"compressor":b,"diffuser":d,
         "residual_turbine_capacity_kg_s":capacity-mh,"residual_nozzle_capacity_kg_s":noz["mdot_kg_s"]-mixed,"residual_mass_kg_s":m+mf-mixed-leak,"residual_burner_energy_W":mb*ha+mf*eta*lhv-mh*hg-qwall}
    if with_ports:
        try:out["port_compatibility"]=port_compatibility(m4,pt4,tt4,pt5,tt5,mh,cfg,ca,cp,R)
        except ValueError as e:out["port_compatibility"]={"admissible":False,"reason":str(e)}
    return out

def verify_case(p,c):
    raw=c["raw_point"];u,b,d=raw["up"],raw["burner"],raw["down"]
    name=c["summary"]["variant"];n=u["speed"];m=u["mdot"];p6=d["Pt6_core_Pa"];tit=b["Tt5_K"]
    cold=raw["mode"]=="cold_external_drive";zero=raw["mode"]=="hot_conditional_zero_external_shaft"
    q=point(p,name,n,m,p6,tit,cold,True)
    saved={**c["summary"],"Pt1_Pa":u["pt1"],"Tt1_K":u["tt0"],"Pt2_Pa":u["compressor"]["Pt2_Pa"],"Tt2_K":u["compressor"]["Tt2_K"],"Pt3_Pa":u["pt3"],"Tt3_K":u["tt3"],"Pt4_Pa":u["pt4"],"Tt4_K":u["tt4"],"Pt5_Pa":b["Pt5_Pa"],"Tt5_K":b["Tt5_K"],"hot_mdot_kg_s":b["hot_mdot_kg_s"],"heat_loss_W":b["heat_loss_W"],**{k:d[k] for k in ["Pt6_core_Pa","Tt6_core_K","Pt6_Pa","Tt6_K","Pt7_Pa","cp_mix","turbine_gas_power_W"]}}
    cmp=compare(q,saved,rtol=1e-8,atol=1e-9)
    # Input values come from the saved point only as a local initial guess.
    # The root equations are independently evaluated from frozen geometry.
    def residual(z):
        mm,pp=z[0]*.1,z[1]*1e5;tt=z[2]*1000 if zero else tit
        try:
            w=point(p,name,n,mm,pp,tt,cold)
            res=[w["residual_turbine_capacity_kg_s"]/.1,w["residual_nozzle_capacity_kg_s"]/.1]
            if zero:res.append(w["external_shaft_required_W"]/1e4)
            return res
        except (ValueError,OverflowError,ZeroDivisionError):return [1e4+abs(float(v)) for v in z]
    seed=[m/.1*.997,p6/1e5*1.003]+([tit/1000*1.001] if zero else [])
    sol=root(residual,seed,method="hybr",options={"xtol":1e-10})
    root_result={"method":"scipy.optimize.root(hybr), perturbed local initial guess","solver_success":bool(sol.success),"solver_message":str(sol.message),"residual_scaled":[float(x) for x in sol.fun],"mdot_kg_s":float(sol.x[0]*.1),"Pt6_core_Pa":float(sol.x[1]*1e5),"mdot_relative_minus_primary":float(sol.x[0]*.1/m-1),"Pt6_relative_minus_primary":float(sol.x[1]*1e5/p6-1)}
    if zero:root_result.update({"TIT_K":float(sol.x[2]*1000),"TIT_relative_minus_primary":float(sol.x[2]*1000/tit-1)})
    root_result["acceptance_definition"]={"scaled_equation_residual_max":1e-7,"coordinate_comparison_rtol":1e-8,"coordinate_comparison_atol":1e-9,"fixed_saved_state_equation_comparison_rtol":1e-8,"fixed_saved_state_equation_comparison_atol":1e-9,"tolerance_provenance":"ACCEPTANCE_KO.md predeclared machine comparison. Earlier code used 1e-5 for the local-coordinate check without separately preserved pre-replay declaration; that looser value is diagnostic only and is not accepted as a gate."}
    root_result["coordinate_relative_agreement_1e_8"]=max(abs(root_result[k]) for k in ("mdot_relative_minus_primary","Pt6_relative_minus_primary"))<=1e-8 and (not zero or abs(root_result["TIT_relative_minus_primary"])<=1e-8)
    coordinate_fields={"mdot_kg_s":m,"Pt6_core_Pa":p6}
    if zero:coordinate_fields["TIT_K"]=tit
    root_result["coordinate_mismatches_predeclared_tolerance"]={k:{"independent_minus_primary":root_result[k]-v,"allowed_absolute_difference":max(1e-9,abs(v)*1e-8)} for k,v in coordinate_fields.items() if abs(root_result[k]-v)>max(1e-9,abs(v)*1e-8)}
    root_result["coordinate_gate"]="FAIL" if root_result["coordinate_mismatches_predeclared_tolerance"] else "PASS"
    root_result["convergence_pass"]=bool(sol.success and max(abs(float(x)) for x in sol.fun)<1e-7)
    root_result["relative_1e_5_diagnostic_only"]=max(abs(root_result[k]) for k in ("mdot_relative_minus_primary","Pt6_relative_minus_primary"))<1e-5 and (not zero or abs(root_result["TIT_relative_minus_primary"])<1e-5)
    root_result["pass"]=root_result["convergence_pass"] and root_result["coordinate_gate"]=="PASS"
    station_issues=[]
    for st in c["stations"]:
        ref=p["system"]["properties"]["enthalpy_reference_K"]
        h=st["mdot_kg_s"]*st["cp_J_kg_K"]*(st["Tt_K"]-ref)
        if abs(h-st["enthalpy_flux_W"])>max(1e-8,1e-8*abs(h)):station_issues.append(st["station_id"])
    component=b.get("component_result",{})
    expected=component.get("admissible")
    gate_saved=c.get("gates",{}).get("component_compatibility_pass")
    sys=p["system"];pr=sys["properties"];ca=pr["cp_air_J_kg_K"];tr=pr["enthalpy_reference_K"]
    cfg=dict(sys["burner"]);cfg.update(p["variants"][name]["combustor"])
    eta=cfg["eta_combustion"];lhv=cfg["fuel"]["LHV_J_kg"]
    fuel=b["fuel_kg_s"];outmass=b["hot_mdot_kg_s"]+b["bypass_mdot_kg_s"]
    energy_in=m*ca*(u["tt0"]-tr)+fuel*lhv+d["external_shaft_required_W"]
    energy_out=(outmass*(d["cp_mix"]*(d["nozzle"]["T_static_K"]-tr)+.5*d["nozzle"]["velocity_m_s"]**2)+b["leak_mdot_kg_s"]*ca*(u["tt4"]-tr)+b["heat_loss_W"]+fuel*(1-eta)*lhv+d["mechanical_loss_W"]+d["shaft_aux_power_W"])
    whole={"input_W":energy_in,"output_W":energy_out,"residual_W":energy_in-energy_out,"relative":abs(energy_in-energy_out)/max(abs(energy_in),abs(energy_out),1.)}
    omega=n*math.pi/30
    torque={"compressor_model_N_m":m*u["dh"]/omega,"turbine_model_N_m":d["turbine_shaft_power_W"]/omega,"external_model_N_m":d["external_shaft_required_W"]/omega,"same_actual_N":d["turbine_actual_N_rpm"]==n,"raw_rotating_wall_torque_validation":"INSUFFICIENT: no rotating flow/stress data"}
    torque["max_difference_vs_primary_N_m"]=max(abs(torque[own]-d[saved]) for own,saved in [("compressor_model_N_m","compressor_shaft_torque_N_m"),("turbine_model_N_m","turbine_shaft_torque_N_m"),("external_model_N_m","external_shaft_torque_required_N_m")])
    saved_state_pass=(cmp["status"]=="PASS" and not station_issues and whole["relative"]<=sys["numerics"]["energy_relative_tolerance"] and torque["same_actual_N"] and torque["max_difference_vs_primary_N_m"]<1e-8)
    passed=saved_state_pass and root_result["pass"]
    return {"case_id":c["summary"]["case_id"],"variant":name,"mode":raw["mode"],"same_actual_N_rpm":n,"independent":q,"comparison":cmp,"saved_state_arithmetic_gate":"PASS" if saved_state_pass else "FAIL","local_independent_root":root_result,"whole_energy_from_saved_states":whole,"torque_from_saved_states":torque,"station_enthalpy_issues":station_issues,"component_compatibility_primary":gate_saved,"component_compatibility_independent":q["port_compatibility"]["admissible"],"component_compatibility_matches":gate_saved==q["port_compatibility"]["admissible"],"status":"PASS" if passed else "FAIL","model_sufficiency":"INSUFFICIENT: no measured compressor/turbine map or calibrated losses/combustion/thermal model"}

def sensitivity_check(p,rows):
    checks=[];unmatched=0
    for i,row in enumerate(rows):
        if not row.get("mdot_air_kg_s"):
            unmatched+=1;continue
        pp=copy.deepcopy(p);name=row["variant"]
        overrides=json.loads(row["overrides_json"])
        for section,values in overrides.items():
            if section in ("turbine",):pp["system"][section].update(values)
            else:pp["variants"][name][section].update(values)
        sys=pp["system"];recovery=sys["exhaust_total_pressure_recovery"]*sys["turbine"].get("cooling_mix_total_pressure_recovery",1.)
        p6=row["Pt7_over_ambient"]*sys["ambient"]["pressure_Pa"]/recovery
        try:
            q=point(pp,name,row["N_rpm"],row["mdot_air_kg_s"],p6,row["TIT_K"],False)
            cmp=compare(q,row,rtol=1e-8,atol=1e-9)
            capacity=max(abs(q["residual_turbine_capacity_kg_s"])/q["hot_mdot_kg_s"],abs(q["residual_nozzle_capacity_kg_s"])/(q["hot_mdot_kg_s"]+q["bypass_cooling_kg_s"]))
            checks.append({"row":i,"variant":name,"scenario":row["scenario"],"comparison":cmp,"capacity_residual_relative":capacity,"status":"PASS" if cmp["status"]=="PASS" and capacity<=sys["numerics"]["capacity_relative_tolerance"] else "FAIL"})
        except (ValueError,KeyError,OverflowError,ZeroDivisionError) as e:checks.append({"row":i,"status":"FAIL","error":str(e)})
    return {"reported_scenarios":len(rows),"matched_scenarios_recomputed":len(checks),"unmatched_scenarios_without_raw_root":unmatched,"checks":checks,"status":"PASS" if checks and all(r["status"]=="PASS" for r in checks) else "FAIL","limit":"Checks reported matched cases only; does not independently prove absence in no-root scenarios."}

def equal_coefficient_check(p,path):
    saved=json.loads(path.read_text());study=p["system"]["geometry_only_equal_coefficients"]
    prop=p["system"]["properties"];ca,R=prop["cp_air_J_kg_K"],prop["R_J_kg_K"]
    ambient=p["system"]["ambient"];ta,pa,vel=(ambient[k] for k in ["temperature_K","pressure_Pa","flight_velocity_m_s"])
    tt1=ta+vel*vel/(2*ca);pt1=pa*(tt1/ta)**(ca/R)*p["system"]["inlet_total_pressure_recovery"]
    m,n=study["mdot_air_kg_s"],study["N_rpm"];target=study["compressor"]["eta_tt_impeller_ref"]
    rows=[]
    for row in saved["rows"]:
        name=row["variant"];cfg=copy.deepcopy(p["variants"][name]);c=cfg["compressor"]
        theta,delta=tt1/c["reference_Tt_K"],pt1/c["reference_Pt_Pa"]
        ratio=m/(c["mdot_ref_kg_s"]*(n/c["N_ref_rpm"])*delta/theta)
        reference=target+c["eta_penalty_quadratic"]*(ratio-1)**2
        c.update(study["compressor"]);c["eta_tt_impeller_ref"]=reference
        cfg["diffuser"].update(study["diffuser"])
        b=impeller(m,n,pt1,tt1,c);d=diffuser(m,b["Pt2_Pa"],b["Tt2_K"],b,cfg["diffuser"])
        own={"N_rpm":n,"mdot_air_kg_s":m,"eta_actual_shared_target":target,"eta_ref_compensated_for_study":reference,"flow_ratio_q":ratio,"slip_input":c["slip_factor"],"eta_tt_impeller_actual":b["eta_tt_impeller"],"PR_impeller":b["Pt2_Pa"]/pt1,"PR_system":d["Pt3_Pa"]/pt1,"eta_tt_system_derived":tt1*((d["Pt3_Pa"]/pt1)**(R/ca)-1)/(d["Tt3_K"]-tt1),"Euler_head_J_kg":b["dh_J_kg_air"],"compressor_power_W":b["power_W"],"Pt2_Pa":b["Pt2_Pa"],"Tt2_K":b["Tt2_K"],"Pt3_Pa":d["Pt3_Pa"],"diffuser_loss_Pa":d["loss_Pa"],"exit_radial_velocity_m_s":b["Cr2_m_s"],"exit_tangential_velocity_m_s":b["Ctheta2_m_s"]}
        rows.append({"variant":name,"independent":own,"comparison":compare(own,row),"actual_core_operating_point":False})
    return {"source_sha256":sha(path),"same_N_rpm":n,"same_mdot_air_kg_s":m,"same_inlet_total_Pa_K":[pt1,tt1],"same_actual_eta_target":target,"same_slip":study["compressor"]["slip_factor"],"explicit_intervention":"Reference eta adjusted per point to compensate the flow penalty and hold actual eta equal; this is study normalization, not a measured improvement or changed frozen design.","rows":rows,"status":"PASS" if all(r["comparison"]["status"]=="PASS" for r in rows) else "FAIL","scope":"Fair component comparison under equal exposed coefficients; it is not full-core matching or physical performance proof."}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--root",type=Path,default=Path(__file__).resolve().parent.parent);ap.add_argument("--results",type=Path);ap.add_argument("--out",type=Path,default=Path(__file__).with_name("system_replay.json"));a=ap.parse_args()
    shared=a.root/"shared/parameters.json";results=a.results or a.root/"02_system/results/results.json"
    p=json.loads(shared.read_text());r=json.loads(results.read_text())
    hashchecks={"shared_input":sha(shared)==r["shared_input_sha256"],"system_code":sha(a.root/"02_system/integrated_solver.py")==r["code_sha256"]}
    for k,h in r["component_sha256"].items():hashchecks[k]=sha(r["component_paths"][k])==h
    rows=[]
    for c in r["cases"]:
        try:rows.append(verify_case(p,c))
        except (ValueError,KeyError,OverflowError,ZeroDivisionError) as e:rows.append({"case_id":c["summary"]["case_id"],"status":"FAIL","error":str(e)})
    out={"method":"No primary design code imports; independent component equations and local nonlinear re-solve","shared_sha256":sha(shared),"results_sha256":sha(results),"source_results_path":str(results),"version_checks":hashchecks,"cases":rows,"status":"PASS" if all(hashchecks.values()) and rows and all(v["status"]=="PASS" for v in rows) else "FAIL","limitations":["Only reported roots are locally re-solved; absence of unreported roots is not independently proven.","Same uncalibrated model assumptions; code arithmetic verification cannot establish model adequacy or a working engine.","The equivalent turbine capacity curve is not a measured NGV/turbine map.","Nominal nozzle Cd=1; sensitivity uses explicitly labelled effective nozzle area.","Model torque is shaft power divided by omega, not a raw rotating CFD wall-stress integral."]}
    out["saved_state_arithmetic_gate"]="PASS" if rows and all(v.get("saved_state_arithmetic_gate")=="PASS" for v in rows) else "FAIL"
    out["local_root_convergence_gate"]="PASS" if rows and all(v.get("local_independent_root",{}).get("convergence_pass") for v in rows) else "FAIL"
    out["local_root_coordinate_gate"]="PASS" if rows and all(v.get("local_independent_root",{}).get("coordinate_gate")=="PASS" for v in rows) else "FAIL"
    out["local_root_agreement_summary"]={"relative_1e_8_exceedances":[v["case_id"] for v in rows if v.get("local_independent_root",{}).get("coordinate_relative_agreement_1e_8") is False],"predeclared_rtol_1e_8_atol_1e_9_mismatches":[v["case_id"] for v in rows if v.get("local_independent_root",{}).get("coordinate_gate")=="FAIL"],"interpretation":"Small coordinate differences from nonlinear stopping still fail the predeclared coordinate agreement gate. Saved-state arithmetic replay and local-root convergence have separate statuses; 1e-5 remains diagnostic only."}
    equal=results.with_name("geometry_only_equal_coefficients.json")
    if equal.exists():
        out["equal_coefficient_comparison"]=equal_coefficient_check(p,equal)
        if out["equal_coefficient_comparison"]["status"]!="PASS":out["status"]="FAIL"
    out["sensitivity_replay"]=sensitivity_check(p,r["sensitivities"])
    if out["sensitivity_replay"]["status"]!="PASS":out["status"]="FAIL"
    a.out.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"status":out["status"],"cases":len(rows),"failed":[v["case_id"] for v in rows if v["status"]!="PASS"],"version_checks":hashchecks}))

if __name__=="__main__":main()
