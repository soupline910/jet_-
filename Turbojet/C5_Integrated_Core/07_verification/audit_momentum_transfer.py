#!/usr/bin/env python3
"""Independent audit of the omitted C->D swirl/static-feed interface.

This is a diagnostic at reported surrogate roots, not a new root or proposed
deswirler design. Nominal numerical-pass status is intentionally not changed.
"""
import hashlib
import json
import math
from pathlib import Path
from scipy.optimize import brentq
from independent_system import point,plain_subsonic,local_orifice_flux

root=Path(__file__).resolve().parent.parent
sp=root/"shared/parameters.json";rp=root/"02_system/results/results.json"
p=json.loads(sp.read_text());primary=json.loads(rp.read_text());rows=[]
ca=p["system"]["properties"]["cp_air_J_kg_K"];R=p["system"]["properties"]["R_J_kg_K"]
for case in primary["cases"]:
    summ=case["summary"];raw=case["raw_point"];u,b,d=raw["up"],raw["burner"],raw["down"]
    name=summ["variant"];m=u["mdot"];cold=raw["mode"]=="cold_external_drive"
    own=point(p,name,u["speed"],m,d["Pt6_core_Pa"],b["Tt5_K"],cold)
    cd=own["diffuser"];cc=cd["Ctheta3_m_s"];cr=cd["Cr3_m_s"]
    cfg=p["variants"][name]["combustor"];g=cfg["geometry"]
    area=g.get("plenum_inlet_area_m2",math.pi*(g["plenum_inlet_outer_radius_m"]**2-g["plenum_inlet_inner_radius_m"]**2))
    m4=m-own["bypass_cooling_kg_s"]
    reservoir=plain_subsonic(m4,own["Pt4_Pa"],own["Tt4_K"],area,ca,R)
    total_cda=sum(r.get("Cd",cfg.get("Cd_nominal",.65))*r["count"]*math.pi/4*(r["diameter_m"]**2-r.get("blockage_diameter_m",0.)**2) for r in g["hole_rows"])
    target=m4*(1-cfg.get("seal_overboard_fraction",.02))
    nominal_network=b["component_result"]["network"]
    liner=nominal_network["equivalent_liner_static_pressure_Pa"]
    fixed_forward=total_cda*local_orifice_flux(cd["p3_Pa"],cd["T3_K"],liner,ca,R)
    maximum=total_cda*local_orifice_flux(cd["p3_Pa"],cd["T3_K"],0.,ca,R)
    new_liner=None
    if maximum>=target:
        new_liner=brentq(lambda pd:total_cda*local_orifice_flux(cd["p3_Pa"],cd["T3_K"],pd,ca,R)-target,0,cd["p3_Pa"],xtol=1e-8)
    gasarea=math.pi*(g["outer_liner_inner_radius_m"]**2-g["inner_liner_outer_radius_m"]**2)
    cp_hot=ca if cold else p["system"]["properties"]["cp_gas_J_kg_K"]
    gas=plain_subsonic(own["hot_mdot_kg_s"],own["Pt5_Pa"],own["Tt5_K"],gasarea,cp_hot,R)
    actual_C=u["diffuser"]["outlet"];actual_D=nominal_network["plenum"]
    delta_p=reservoir["p_Pa"]-cd["p3_Pa"]
    row={"case_id":summ["case_id"],"variant":name,"mode":raw["mode"],"nominal_numerical_pass_unchanged":summ["numerical_pass"],"source_paths":{"C":"raw_point.up.diffuser.outlet","D":"raw_point.burner.component_result.network.plenum","liner":"raw_point.burner.component_result.network.equivalent_liner_static_pressure_Pa"},"C_independent":{"Pt3_Pa":cd["Pt3_Pa"],"Tt3_K":cd["Tt3_K"],"p_static_Pa":cd["p3_Pa"],"T_static_K":cd["T3_K"],"Cr_m_s":cr,"Ctheta_m_s":cc,"effective_plenum_area_m2":cd["plenum_effective_area_m2"]},"D_independent_reservoir":reservoir,"D_gross_plenum_area_m2":area,"required_static_recovery_Pa":delta_p,"required_static_recovery_fraction_of_C_static":delta_p/cd["p3_Pa"],"available_total_minus_static_head_Pa":cd["Pt3_Pa"]-cd["p3_Pa"],"required_fraction_of_remaining_total_minus_static_head":delta_p/(cd["Pt3_Pa"]-cd["p3_Pa"]),"required_static_enthalpy_recovery_J_kg":ca*(reservoir["T_K"]-cd["T3_K"]),"remaining_swirl_kinetic_head_J_kg":cc**2/2,"axial_kinetic_head_difference_J_kg":(cr**2-reservoir["velocity_m_s"]**2)/2,"nominal_liner_pressure_Pa":liner,"C_static_minus_nominal_liner_Pa":cd["p3_Pa"]-liner,"forward_port_flow_if_nominal_liner_fixed_kg_s":fixed_forward,"target_port_air_kg_s":target,"re_solved_C_static_fed_liner_Pa":new_liner,"fixed_nominal_S5_static_Pa":gas["p_Pa"],"C_static_fed_required_axial_drop_Pa":None if new_liner is None else new_liner-gas["p_Pa"],"independent_minus_primary":{"C_p_Pa":cd["p3_Pa"]-actual_C["p_Pa"],"C_T_K":cd["T3_K"]-actual_C["T_K"],"C_Ctheta_m_s":cc-actual_C["Ctheta3_m_s"],"D_p_Pa":reservoir["p_Pa"]-actual_D["p_Pa"],"D_T_K":reservoir["T_K"]-actual_D["T_K"]},"integrated_momentum_static_feed_gate":"INSUFFICIENT / FAIL_model_assumption: implied lossless swirl-to-static recovery is not supplied by the vane-less CAD or a momentum-transfer model","scope":"C and D currently transfer mdot/Pt/Tt, not resolved velocity, swirl, pressure profiles or calibrated crossflow Cd. Static-feed sensitivity keeps the nominal S5 state fixed and is not a new matched solution."}
    rows.append(row)
out={"shared_sha256":hashlib.sha256(sp.read_bytes()).hexdigest(),"primary_results_sha256":hashlib.sha256(rp.read_bytes()).hexdigest(),"method":"Independent component/plane/orifice equations; no primary modules imported","cases":rows,"representative_case_id":"C5A_0015","numerical_arithmetic_gate":"UNCHANGED: use system_replay.json","momentum_static_feed_model_gate":"INSUFFICIENT","limitations":["The kinetic-energy inventory under the no-work assumption is not a realized pressure recovery, physical momentum bound, deswirler performance or added recovery row.","No nominal input, root, geometry or component code is modified.","D's internal component_compatible gate cannot certify the upstream C-to-D momentum/static-feed interface.","The alternative liner-pressure calculation is a fixed-state sensitivity, not an actual cold/hot flow prediction."]}
ap=root/'02_system/results/C_to_D_swirl_static_audit.json'
if ap.exists():
    a=json.loads(ap.read_text());lookup={r['case_id']:r for r in a['rows'] if r['group']=='cases'}
    keys={'required_static_recovery_Pa':'implied_static_pressure_rise_Pa','required_static_enthalpy_recovery_J_kg':'total_kinetic_head_reduction_implied_J_kg','remaining_swirl_kinetic_head_J_kg':'retained_tangential_kinetic_head_J_kg'}
    out['A_diagnostic_comparison']={'source_sha256':hashlib.sha256(ap.read_bytes()).hexdigest(),'shared_input_matches_current':a['shared_input_sha256']==out['shared_sha256'],'source_results_matches_current':a['source_results_sha256']==out['primary_results_sha256'],'reported_nominal_rows':len(lookup),'max_absolute_difference':{k:max(abs(r[k]-lookup[r['case_id']][v]) for r in rows) for k,v in keys.items()},'limit':'Only common nominal state/head fields are compared. A fixed-static zero-swirl energy/continuity scenario is a different diagnostic from the D orifice-reservoir sensitivity.'}
dp=root/'05_combustor/results/C_to_D_swirl_interface_diagnostic.json'
if dp.exists():
    d=json.loads(dp.read_text());own=next(r for r in rows if r['case_id']=='C5A_0015')
    keys={'required_static_recovery_Pa':'assumed_static_recovery_gap_Pa','required_static_enthalpy_recovery_J_kg':'assumed_static_enthalpy_rise_J_kg','re_solved_C_static_fed_liner_Pa':'C_static_feed_resolved_liner_static_Pa','fixed_nominal_S5_static_Pa':'nominal_D_S5_static_Pa','C_static_fed_required_axial_drop_Pa':'C_static_feed_required_axial_static_drop_to_nominal_S5_Pa'}
    out['D_diagnostic_comparison']={'source_sha256':hashlib.sha256(dp.read_bytes()).hexdigest(),'shared_input_matches_current':d['shared_input_sha256']==out['shared_sha256'],'source_results_matches_current':d['source_sha256_at_read']==out['primary_results_sha256'],'independent_minus_primary':{k:own[k]-d[v] for k,v in keys.items()},'limit':'Agreement checks this deliberately limited fixed-state proxy, not physical compatibility.'}
path=Path(__file__).with_name("momentum_transfer_audit.json");path.write_text(json.dumps(out,indent=2)+"\n")
example=next(r for r in rows if r["case_id"]=="C5A_0015")
print(json.dumps({"file":str(path),"case":example["case_id"],"delta_p_Pa":example["required_static_recovery_Pa"],"recovery_head_J_kg":example["required_static_enthalpy_recovery_J_kg"],"swirl_head_J_kg":example["remaining_swirl_kinetic_head_J_kg"],"C_static_fed_liner_Pa":example["re_solved_C_static_fed_liner_Pa"],"axial_drop_Pa":example["C_static_fed_required_axial_drop_Pa"]}))
