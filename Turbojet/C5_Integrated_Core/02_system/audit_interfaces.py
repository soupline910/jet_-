#!/usr/bin/env python3
"""Audit saved scalar handoffs without changing inputs or solved roots.

No new deswirler, recovery, or loss is inserted into the operating calculation.
The optional fixed-static de-swirl calculation is a diagnostic scale only.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path,rows):
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for row in rows:
            w.writerow({k:("NULL" if v is None else json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v) for k,v in row.items()})


def swirl_audit(case,shared,index,group):
    s=case["summary"];u=case["raw_point"]["up"];c=u["diffuser"]
    dr=case["raw_point"]["burner"]["component_result"]
    cout=c["outlet"];dp=dr["network"]["plenum"]
    cp=shared["system"]["properties"]["cp_air_J_kg_K"]
    gas_r=shared["system"]["properties"]["R_J_kg_K"]
    cm,ct=cout["Cr3_m_s"],cout["Ctheta3_m_s"]
    vd=dp["velocity_m_s"];mass=u["mdot"]
    ke_c=.5*(cm*cm+ct*ct);ke_d=.5*vd*vd
    pt,tt=u["pt3"],u["tt3"]
    # A distinct diagnostic: hold C static pressure, remove swirl, keep Tt and
    # mdot at D gross area. This closes only energy/continuity, not momentum or
    # any real de-swirl geometry, and is never fed back into the matched roots.
    p_hold=cout["p_Pa"];area=dp["area_m2"]
    k=mass*gas_r/(p_hold*area)
    t_diag=2*tt/(1+math.sqrt(1+2*k*k*tt/cp))
    v_diag=k*t_diag
    pt_diag=p_hold*(tt/t_diag)**(cp/gas_r)
    liner=dr["network"].get("equivalent_liner_static_pressure_Pa")
    row=dict(case_id=s["case_id"],variant=s["variant"],group=group,mode=s["mode"],
        N_rpm=s["N_rpm"],TIT_K=s["TIT_K"],mdot_air_kg_s=mass,
        C_Pt3_Pa=u["pt3"],D_Pt4_Pa=u["pt4"],scalar_Pt_delta_Pa=u["pt4"]-u["pt3"],
        C_Tt3_K=u["tt3"],D_Tt4_K=u["tt4"],scalar_Tt_delta_K=u["tt4"]-u["tt3"],
        C_outlet_Ps_Pa=cout["p_Pa"],C_outlet_Ts_K=cout["T_K"],
        C_axial_velocity_from_legacy_Cr3_m_s=cm,C_tangential_velocity_m_s=ct,
        C_outlet_density_kg_m3=cout["rho_kg_m3"],C_effective_area_m2=c["areas"]["plenum_effective_m2"],
        D_gross_area_m2=area,D_zero_swirl_reservoir_Ps_Pa=dp["p_Pa"],
        D_zero_swirl_reservoir_Ts_K=dp["T_K"],D_axial_velocity_m_s=vd,
        D_assumed_tangential_velocity_m_s=0.0,
        implied_static_pressure_rise_Pa=dp["p_Pa"]-cout["p_Pa"],
        implied_static_temperature_rise_K=dp["T_K"]-cout["T_K"],
        implied_fraction_of_remaining_total_minus_static_recovered=(dp["p_Pa"]-cout["p_Pa"])/(pt-cout["p_Pa"]),
        retained_tangential_kinetic_head_J_kg=.5*ct*ct,
        retained_tangential_dynamic_pressure_scale_Pa=.5*cout["rho_kg_m3"]*ct*ct,
        retained_tangential_kinetic_power_W=mass*.5*ct*ct,
        total_kinetic_head_reduction_implied_J_kg=ke_c-ke_d,
        total_kinetic_power_reduction_implied_W=mass*(ke_c-ke_d),
        D_nominal_equivalent_liner_static_Pa=liner,
        C_static_minus_D_nominal_liner_Pa=None if liner is None else cout["p_Pa"]-liner,
        fixed_C_static_zero_swirl_diagnostic_Ts_K=t_diag,
        fixed_C_static_zero_swirl_diagnostic_Vax_m_s=v_diag,
        fixed_C_static_zero_swirl_diagnostic_Pt_Pa=pt_diag,
        fixed_C_static_zero_swirl_diagnostic_Pt_deficit_Pa=pt-pt_diag,
        fixed_C_static_zero_swirl_diagnostic_Pt_deficit_fraction=(pt-pt_diag)/pt,
        scalar_Pt_Tt_handoff_status="PASS" if u["pt4"]==u["pt3"] and u["tt4"]==u["tt3"] else "REVIEW_EXPLICIT_DUCT_LOSS",
        integrated_momentum_static_feed_adequacy="INSUFFICIENT",
        integrated_momentum_compatibility_pass=False,
        D_internal_component_compatible=case["summary"]["component_compatible"],
        D_internal_component_compatible_scope="D internal parallel-port and necessary pressure check only; not C-to-D momentum compatibility",
        zero_swirl_recovery_device_or_field_validated=False,
        diagnostic_scenario_is_operating_point=False,
        source_case_pointer=f"/{group}/{index}",
        C_source_suffix="/raw_point/up/diffuser/outlet",
        D_source_suffix="/raw_point/burner/component_result/network/plenum")
    return row


def packet(case,shared,index):
    s=case["summary"];name=s["variant"];u=case["raw_point"]["up"]
    b=u["compressor"];c=u["diffuser"];burn=case["raw_point"]["burner"]
    dr=burn["component_result"];network=dr["network"];pl=network["plenum"];s5=dr["S5_static"]
    g=shared["geometry"]["variants"][name];gc=g["compressor"];gd=g["diffuser"];gb=g["combustor"]
    prefix=f"/cases/{index}/raw_point"
    common=dict(case_id=s["case_id"],variant=name,N_rpm=s["N_rpm"],commanded_TIT_K=s["TIT_K"],
        length_units="m",pressure_units="Pa absolute",temperature_units="K",velocity_units="m/s",
        absolute_frame="stationary cylindrical (x,r,theta), +x downstream, +r outward, theta follows rotor",
        averaging_definition="uniform/equivalent 0D/1D section state; no measured, CFD-resolved or mapped spatial profile",
        source_status="uncalibrated saved reduced-order primitive, NOT validated engine boundary",
        centerline_y_m=shared["coordinate_system"]["centerline_y_m"],
        centerline_z_m=shared["coordinate_system"]["centerline_z_m"],
        R_J_kg_K=shared["system"]["properties"]["R_J_kg_K"],
        cp_J_kg_K=shared["system"]["properties"]["cp_air_J_kg_K"],
        relative_Pt_Pa=None,relative_Tt_K=None,relative_Vx_m_s=None,relative_Vr_m_s=None,relative_Vtheta_m_s=None,
        measured_or_resolved_profile=None)
    rows=[]
    def add(st,definition,**kw):
        rows.append({**common,"station_id":st,"plane_definition":definition,**kw})
    add("S1","axial annular rotor-eye plane; normal +x",x_plane_m=gc["eye_x_m"],x_min_m=gc["eye_x_m"],x_max_m=gc["eye_x_m"],
        r_inner_m=gc["eye_hub_radius_m"],r_outer_m=gc["eye_tip_radius_m"],
        area_geometric_m2=b["A_eye_geometric_m2"],area_metal_open_m2=b["eye_strip_metal_projection_m2"],
        area_effective_m2=b["A_eye_effective_assumed_m2"],mdot_kg_s=u["mdot"],
        Pt_Pa=b["Pt1_Pa"],Ps_Pa=b["Ps1_Pa"],Tt_K=b["Tt1_K"],Ts_K=b["Ts1_K"],
        rho_kg_m3=b["rho1_kg_m3"],model_absolute_Mach=b["Mach_axial_eye"],model_scalar_speed_m_s=b["Cax1_m_s"],
        Vx_m_s=b["Cax1_m_s"],Vr_m_s=0.0,Vtheta_m_s=0.0,
        velocity_component_status="B 1D axial and explicit zero prewhirl assumptions; radial/circumferential distribution unknown",
        relative_Mach_tip_diagnostic=b["Mach_relative_eye_tip"],relative_Mach_section_diagnostic=None,
        source_pointer=prefix+"/up/compressor",coordinate_source=f"/geometry/variants/{name}/compressor/eye_x_m")
    add("S2","radial cylindrical impeller-exit surface at fixed r2; normal +r, NOT axial disk",x_plane_m=None,
        x_min_m=gc["exit_front_x_m"],x_max_m=gc["exit_back_x_m"],r_inner_m=gc["exit_radius_m"],r_outer_m=gc["exit_radius_m"],
        area_geometric_m2=b["A2_geometric_m2"],area_metal_open_m2=b["A2_metal_open_m2"],area_effective_m2=b["A2_effective_m2"],
        mdot_kg_s=u["mdot"],Pt_Pa=b["Pt2_Pa"],Ps_Pa=b["Ps2_Pa"],Tt_K=b["Tt2_K"],Ts_K=b["Ts2_K"],
        rho_kg_m3=b["rho2_kg_m3"],model_absolute_Mach=b["Mach_absolute_exit"],model_scalar_speed_m_s=math.hypot(b["Cr2_m_s"],b["Ctheta2_m_s"]),
        Vx_m_s=0.0,Vr_m_s=b["Cr2_m_s"],Vtheta_m_s=b["Ctheta2_m_s"],
        velocity_component_status="B uniform pure-radial meridional exit assumption plus Euler tangential velocity; axial component implicit zero, not measured",
        relative_Mach_tip_diagnostic=None,relative_Mach_section_diagnostic=b["Mach_relative_exit"],
        source_pointer=prefix+"/up/compressor",coordinate_source=f"/geometry/variants/{name}/compressor/exit_*_m")
    co=c["outlet"];x3=gd["inner_wall_xr_m"][-1][0]
    add("S3","axial annular return/plenum exit; C legacy Cr3 means normal/axial velocity here, NOT radial velocity",x_plane_m=x3,x_min_m=x3,x_max_m=x3,
        r_inner_m=gd["inner_wall_xr_m"][-1][1],r_outer_m=gd["outer_wall_xr_m"][-1][1],
        area_geometric_m2=c["areas"]["plenum_gross_m2"],area_metal_open_m2=None,area_effective_m2=c["areas"]["plenum_effective_m2"],
        mdot_kg_s=u["mdot"],Pt_Pa=u["pt3"],Ps_Pa=co["p_Pa"],Tt_K=u["tt3"],Ts_K=co["T_K"],
        rho_kg_m3=co["rho_kg_m3"],model_absolute_Mach=co["Mach"],model_scalar_speed_m_s=math.hypot(co["Cr3_m_s"],co["Ctheta3_m_s"]),
        Vx_m_s=co["Cr3_m_s"],Vr_m_s=0.0,Vtheta_m_s=co["Ctheta3_m_s"],
        velocity_component_status="C equivalent axial-plane mapping of legacy Cr3; swirl retained; no validated profile or de-swirl row",
        relative_Mach_tip_diagnostic=None,relative_Mach_section_diagnostic=None,
        source_pointer=prefix+"/up/diffuser/outlet",coordinate_source=f"/geometry/variants/{name}/diffuser/*_wall_xr_m[-1]")
    x4=gb["dome_x0_m"]
    add("S4","D equivalent axial inlet/plenum reservoir just before dome; nominally same plane as S3; no resolved transition",x_plane_m=x4,x_min_m=x4,x_max_m=x4,
        r_inner_m=gb["plenum_inner_radius_m"],r_outer_m=gb["plenum_outer_radius_m"],
        area_geometric_m2=pl["area_m2"],area_metal_open_m2=None,area_effective_m2=None,
        mdot_kg_s=u["mdot"]-burn["bypass_mdot_kg_s"],Pt_Pa=u["pt4"],Ps_Pa=pl["p_Pa"],Tt_K=u["tt4"],Ts_K=pl["T_K"],
        rho_kg_m3=pl["rho_kg_m3"],model_absolute_Mach=pl["Mach"],model_scalar_speed_m_s=pl["velocity_m_s"],
        Vx_m_s=pl["velocity_m_s"],Vr_m_s=0.0,Vtheta_m_s=0.0,
        velocity_component_status="D zero-swirl axial reservoir assumption; NOT transferred C velocity/momentum; static pressure jump is unresolved",
        relative_Mach_tip_diagnostic=None,relative_Mach_section_diagnostic=None,
        source_pointer=prefix+"/burner/component_result/network/plenum",coordinate_source=f"/geometry/variants/{name}/combustor/dome_x0_m")
    x5=gb["liner_end_x_m"]
    add("S5","D equivalent axial annular combustor-outlet / turbine-inlet plane; no temperature or swirl profile",x_plane_m=x5,x_min_m=x5,x_max_m=x5,
        r_inner_m=gb["inner_liner_outer_radius_m"],r_outer_m=gb["outer_liner_inner_radius_m"],
        area_geometric_m2=s5.get("area_m2"),area_metal_open_m2=None,area_effective_m2=None,
        mdot_kg_s=burn["hot_mdot_kg_s"],Pt_Pa=burn["Pt5_Pa"],Ps_Pa=s5.get("p_Pa"),Tt_K=burn["Tt5_K"],Ts_K=s5.get("T_K"),
        cp_J_kg_K=burn["cp_hot"],rho_kg_m3=s5.get("rho_kg_m3"),model_absolute_Mach=s5.get("Mach"),model_scalar_speed_m_s=s5.get("velocity_m_s"),
        Vx_m_s=s5.get("velocity_m_s"),Vr_m_s=None,Vtheta_m_s=None,
        velocity_component_status="D scalar normal speed mapped to axial bulk velocity; actual radial/tangential velocity and temperature pattern unknown, NULL",
        relative_Mach_tip_diagnostic=None,relative_Mach_section_diagnostic=None,
        source_pointer=prefix+"/burner/component_result/S5_static",coordinate_source=f"/geometry/variants/{name}/combustor/liner_end_x_m")
    return rows


def main():
    p=argparse.ArgumentParser();p.add_argument("--results",type=Path,default=Path(__file__).parent/"results/results.json")
    args=p.parse_args();source=args.results;raw=source.read_bytes();j=json.loads(raw);shared=j["shared_inputs"];out=source.parent
    rows=[]
    for group in ("cases","sensitivity_cases"):
        rows.extend(swirl_audit(c,shared,i,group) for i,c in enumerate(j[group]))
    reps=[];pack=[]
    for variant in ("minimal_change","performance_candidate"):
        nref=shared["variants"][variant]["compressor"]["N_ref_rpm"]
        i,c=next((i,c) for i,c in enumerate(j["cases"]) if c["summary"]["variant"]==variant and c["summary"]["N_rpm"]==nref and c["summary"]["mode"]=="hot_conditional" and c["summary"]["TIT_K"]==1100)
        reps.append(next(r for r in rows if r["group"]=="cases" and r["case_id"]==c["summary"]["case_id"]))
        pack.extend(packet(c,shared,i))
    common=dict(source_results_path=str(source.resolve()),source_results_sha256=hashlib.sha256(raw).hexdigest(),
        shared_input_sha256=j["shared_input_sha256"],shared_revision=shared["revision"],
        nominal_roots_modified=False,frozen_inputs_modified=False)
    audit={**common,"schema":"c5.interface_swirl_static_audit.v1",
        "scalar_Pt_Tt_handoff_status":"PASS","integrated_momentum_static_feed_adequacy":"INSUFFICIENT",
        "integrated_momentum_compatibility_pass":False,
        "component_compatible_scope":"Existing component_compatible is D internal orifice/pressure necessary check only, not full C-to-D compatibility.",
        "finding":"C retains tangential kinetic energy and lower local static pressure; D reconstructs a zero-swirl reservoir at the same Pt/Tt and essentially same plane. No validated recovery, de-swirl device, torque or mixed-out loss closure connects them.",
        "diagnostic_scenario_limit":"Fixed-C-static, zero-swirl scenario closes only energy and continuity. It is a loss scale, not a momentum solution, physical lower/upper bound, design recommendation, fitted pressure loss or replacement operating point.",
        "actual_transition_total_pressure_loss_Pa":None,"actual_transition_wall_torque_N_m":None,
        "actual_static_recovery_Pa":None,"gate_has_new_performance_threshold":False,
        "rows":rows,"representative_rows":reps}
    (out/"C_to_D_swirl_static_audit.json").write_text(json.dumps(audit,indent=2,ensure_ascii=False)+"\n")
    write_csv(out/"C_to_D_swirl_static_audit.csv",rows)
    pkt={**common,"schema":"c5.common_interface_state_packet.v1","units":"SI; all pressure absolute",
        "NULL_policy":"JSON null and CSV literal NULL mean unknown/not defined; zero is only used where the source 1D model explicitly assumes zero.",
        "station_geometry_source":"Shared geometry candidate dimensions; not surveyed hardware or validated flow surfaces",
        "integrated_momentum_static_feed_adequacy":"INSUFFICIENT","rows":pack}
    (out/"common_interface_state_packet.json").write_text(json.dumps(pkt,indent=2,ensure_ascii=False)+"\n")
    write_csv(out/"common_interface_state_packet.csv",pack)
    identities=[]
    for r in pack:
        area=r["area_effective_m2"] if r["area_effective_m2"] is not None else r["area_geometric_m2"]
        normal=r["Vr_m_s"] if r["station_id"]=="S2" else r["Vx_m_s"]
        mdot=r["rho_kg_m3"]*area*normal
        t_rebuilt=r["Ts_K"]+r["model_scalar_speed_m_s"]**2/(2*r["cp_J_kg_K"])
        p_rebuilt=r["Ps_Pa"]*(r["Tt_K"]/r["Ts_K"])**(r["cp_J_kg_K"]/r["R_J_kg_K"])
        identities.append(dict(case_id=r["case_id"],station_id=r["station_id"],
            mass_relative=abs(mdot-r["mdot_kg_s"])/r["mdot_kg_s"],
            Tt_relative=abs(t_rebuilt-r["Tt_K"])/r["Tt_K"],
            Pt_relative=abs(p_rebuilt-r["Pt_Pa"])/r["Pt_Pa"]))
    maxima={k:max(r[k] for r in identities) for k in ("mass_relative","Tt_relative","Pt_relative")}
    num=shared["system"]["numerics"]
    scalar_pass=(maxima["mass_relative"]<=num["mass_relative_tolerance"] and
        maxima["Tt_relative"]<=num["energy_relative_tolerance"] and
        maxima["Pt_relative"]<=num["pressure_relative_tolerance"])
    (out/"common_interface_packet_checks.json").write_text(json.dumps({
        "scope":"Saved section-state continuity and thermodynamic identities only, not C-to-D momentum compatibility",
        "checks":identities,"max_relative_residuals":maxima,
        "existing_shared_numerical_tolerances":num,"scalar_identity_pass":scalar_pass,
        "integrated_momentum_static_feed_adequacy":"INSUFFICIENT",
        "nominal_results_sha256":common["source_results_sha256"]},indent=2)+"\n")
    assert scalar_pass,"Saved packet identities must meet pre-existing numerical gates"
    table=[]
    for r in reps:
        table.append(f"| {r['case_id']} / {r['variant']} | {r['C_tangential_velocity_m_s']:.3f} | {r['C_outlet_Ps_Pa']/1000:.3f} | {r['D_zero_swirl_reservoir_Ps_Pa']/1000:.3f} | {r['implied_static_pressure_rise_Pa']/1000:.3f} | {r['retained_tangential_kinetic_head_J_kg']/1000:.3f} | {r['retained_tangential_kinetic_power_W']/1000:.3f} |")
    text=f'''# C→D 스월·국부 정압 인터페이스 감사

**Pt/Tt 숫자 전달은 일치하지만, 운동량과 구멍 공급 정압을 연결하는 모델의 적합성은 INSUFFICIENT다.** 기존 `component_compatible=true`는 D 내부의 병렬 구멍·필요 압력 호환성만 뜻하며 전체 C→D 인터페이스 합격이 아니다. 입력·명목 근·추력·축일 숫자를 바꾸지 않고 저장된 원시 상태를 감사했다. 원시 결과 SHA-256: `{common['source_results_sha256']}`, 공유 입력: `{j['shared_input_sha256']}`.

| 대표 해 | C 출구 Cθ m/s | C 정압 kPa | D 무스월 정압 kPa | 암묵적 정압 상승 kPa | 잔류 .5Cθ² kJ/kg | 잔류 스월 운동에너지 flux kW |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(table)}

최소변경 52krpm/1100K에서는 C가 Cθ144.459m/s와 Ps184079.192Pa, Ts393.378K를 남기는 반면, D는 같은 Pt201695.827Pa/Tt403.780K에서 Cθ=0인 Ps201669.902Pa/Ts403.765K의 저장조를 사용한다. S3와 S4는 후보 CAD상 같은 돔 앞 축방향 평면이다. 선택된 vaneless 형상에는 이 사이에 검증된 de-swirl·정압 회복 행이 없다. C의 `Cr3`라는 옛 변수명은 이 출구에서 **축방향/법선 속도**이고 실제 반경 속도를 뜻하지 않는다. 유효면적과 D의 gross 면적도 다르다.

잔류 스월의 감속에는 운동에너지를 정압으로 회복하거나 손실로 처리하는 실제 유동·토크·혼합 과정이 필요하다. D의 재구성 정압은 남아 있는 `Pt−Ps`의 거의 전부를 회복한 상태를 요구한다. 에너지 장부는 총엔탈피로 닫혀도 그 과정의 운동량·전압 손실·국부 공급 정압은 닫히지 않는다. C의 앞선 가정 mixing 손실을 이 잔류 스월에 대한 새 손실로 임의 재배정하거나 lossless deswirler를 넣지 않았다.

CSV/JSON에는 별도 진단값도 있다. C 정압을 그대로 두고 스월을 0으로 만들며 D 면적·같은 유량/총온을 적용한 단순 에너지·연속식에서 전압을 다시 계산했다. 이때의 전압 감소는 **가능한 손실 규모를 보여주는 가정 시나리오**이며 운동량 해, 실제 손실의 경계, 설계값이나 새 운전점이 아니다. 실제 정압 회복과 전압 손실, 벽 토크는 NULL로 남겼다. 새 성능 문턱이나 합격 임계값은 만들지 않았다.

또한 D의 명목 등가 liner 정압은 대표 두 해 모두 C의 출구 정압보다 높다. C 정압을 그대로 D의 횡방향 구멍 저장조로 사용하면서 명목 liner 정압까지 고정하면 그 수동 오리피스 가정으로는 양의 순방향 차압이 없다. 실제 3D crossflow의 부분 전압 회복, 축방향 압력장과 구멍 접근 유동은 미해결이므로 실제 역류·유량을 이 차이만으로 확정하지 않는다. D 담당의 별도 C-static 공급 진단과 함께 본다.

[공통 인터페이스 CSV](common_interface_state_packet.csv)와 [JSON](common_interface_state_packet.json)은 최소변경 N52k/성능후보 N48k의 S1–S5 좌표·면적·전/정상태·속도 성분·출처를 담았다. S2는 반경방향 원통면이고 S3/S4는 축방향 평면이다. JSON null 및 CSV `NULL`은 미확보/미정 값이며, 0은 출처의 1D 가정에만 썼다. 0D 균일 등가 상태를 측정/CFD 평균 프로파일로 부르지 않는다.

완료에 필요한 증거는 C 출구의 축/접선 속도와 국부 전/정압·온도 분포, 동일한 S3/S4 평면 및 평균 정의, 실제 vaneless 전이와 구멍 공급 유동의 운동량·혼합/전압 손실, 각 구멍의 실제 plenum–liner 정압차다. 현재 조건부 용량 근은 이 인터페이스까지 일관된 엔진 운전점으로 승격되지 않는다.
'''
    (out/"interface_audit_KO.md").write_text(text,encoding="utf-8")
    assert source.read_bytes()==raw,"Audit must not change saved nominal results"
    print(json.dumps({"audited_nominal_cases":len(j["cases"]),"audited_sensitivity_cases":len(j["sensitivity_cases"]),
        "packet_rows":len(pack),"nominal_results_byte_identical":True,
        "integrated_momentum_static_feed_adequacy":"INSUFFICIENT",
        "representative_rows":reps},indent=2))


if __name__=="__main__":
    main()
