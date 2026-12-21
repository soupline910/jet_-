#!/usr/bin/env python3
"""Audit frozen C7 source and derive separate analytic BRep expectations.

The only geometry dependency is the JSON input, not a producer builder or
validator. Circular service-hole intersections are integrated numerically with
an independent one-dimensional area integral. No CAD kernel is imported.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path

from scipy.integrate import quad

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
MASTER=HERE.parent/"01_parameters/master.json"
ROOT_FROZEN_SHA="8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146"  # C7-VL-MC-S15-R1


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def disk_integral(radius,fn):
    # x-width times dy; y=a*sin(theta) removes the circular endpoint singularity.
    value,error=quad(lambda th:2*radius*radius*math.cos(th)**2*fn(radius*math.sin(th)),
                     -math.pi/2,math.pi/2,epsabs=1e-8,epsrel=1e-12)
    return value,error


def radial_shell(r0,r1,h,t):
    slant=math.hypot(h,r1-r0);dr=t*slant/h
    volume=math.pi*h*dr*(r0+r1+dr)
    lateral=2*math.pi*(r0+r1+dr)*slant
    ends=2*math.pi*dr*(r0+r1+dr)
    return volume,lateral+ends,dr


def cylinder(r,h,t):
    return math.pi*t*(2*r+t)*h,2*math.pi*(2*r+t)*h+2*math.pi*t*(2*r+t)


def analytic(m):
    g=m["gaspath"];t=m["fabrication"]["wall_nominal_mm"]
    parts={}
    for key in ("chamber","tail","intake_straight"):
        s=g[key];r=s["inner_diameter_mm"]/2;h=s["x1_mm"]-s["x0_mm"]
        v,a=cylinder(r,h,t);ro=r+t
        parts[s["part_id"]]={"name":key,"volume_mm3":v,"area_mm2":a,
            "bbox_mm":[[s["x0_mm"],s["y_mm"]-ro,s["z_mm"]-ro],
                       [s["x1_mm"],s["y_mm"]+ro,s["z_mm"]+ro]],
            "solid_count":1,"normal_thickness_mm":t}
    for key in ("rear_transition","intake_transition"):
        s=g[key];r0=s["inner_diameter_x0_mm"]/2;r1=s["inner_diameter_x1_mm"]/2;h=s["x1_mm"]-s["x0_mm"]
        v,a,dr=radial_shell(r0,r1,h,t);ro=max(r0,r1)+dr
        parts[s["part_id"]]={"name":key,"volume_mm3":v,"area_mm2":a,
            "bbox_mm":[[s["x0_mm"],s["y_mm"]-ro,s["z_mm"]-ro],
                       [s["x1_mm"],s["y_mm"]+ro,s["z_mm"]+ro]],
            "solid_count":1,"normal_thickness_mm":t,"radial_increment_mm":dr,
            "outer_rim_step_to_straight_mm":dr-t}
    b=g["return_bend"];r=b["inner_diameter_mm"]/2;ro=r+t;R=b["centerline_radius_mm"]
    length=R*math.radians(b["angle_deg"])
    if b["angle_deg"]!=180:raise ValueError("Reference currently contracts exact 180 degree return")
    v=math.pi*t*(2*r+t)*length
    a=2*math.pi*(2*r+t)*length+2*math.pi*t*(2*r+t)
    parts[b["part_id"]]={"name":"return_bend","volume_mm3":v,"area_mm2":a,
       "bbox_mm":[[b["junction_x_mm"]-R-ro,b["center_y_mm"]-R-ro,b["center_z_mm"]-ro],
                  [b["junction_x_mm"],b["center_y_mm"]+R+ro,b["center_z_mm"]+ro]],
       "solid_count":1,"normal_thickness_mm":t}
    ch=g["chamber"];service=m["service_interface"]
    if service["axis_y_mm"]!=ch["y_mm"] or service["axis"]!="+Z":
        raise ValueError("Service axis moved; circular central-hole integral must be extended explicitly")
    rch=ch["inner_diameter_mm"]/2;roch=rch+t;aout=service["outer_diameter_mm"]/2;ain=service["inner_diameter_mm"]/2
    def dz(y):return (roch*roch-rch*rch)/(math.sqrt(roch*roch-y*y)+math.sqrt(rch*rch-y*y))
    hole_v,hole_err=disk_integral(aout,dz)
    outer_patch,_=disk_integral(aout,lambda y:roch/math.sqrt(roch*roch-y*y))
    inner_patch,_=disk_integral(aout,lambda y:rch/math.sqrt(rch*rch-y*y))
    side,side_err=quad(lambda ph:aout*dz(aout*math.sin(ph)),0,2*math.pi,epsabs=1e-8,epsrel=1e-12)
    parts[ch["part_id"]]["volume_mm3"]-=hole_v
    parts[ch["part_id"]]["area_mm2"]+=side-outer_patch-inner_patch
    parts[ch["part_id"]]["service_hole_removed_volume_mm3"]=hole_v
    parts[ch["part_id"]]["service_hole_quadrature_error_mm3"]=hole_err
    stub_length=service["end_z_mm"]-service["tip_z_mm"]
    stub_v,stub_a=cylinder(ain,stub_length,aout-ain)
    sx,sy=service["axis_x_mm"],service["axis_y_mm"]
    parts[service["stub_part_id"]]={"name":"cold_service_stub","volume_mm3":stub_v,"area_mm2":stub_a,
        "bbox_mm":[[sx-aout,sy-aout,service["tip_z_mm"]],[sx+aout,sy+aout,service["end_z_mm"]]],
        "solid_count":1,"normal_thickness_mm":aout-ain}
    cap_r=service["cap_diameter_mm"]/2;cap_t=service["cap_z1_mm"]-service["cap_z0_mm"]
    parts[service["cap_part_id"]]={"name":"cold_service_cap","volume_mm3":math.pi*cap_r*cap_r*cap_t,
        "area_mm2":2*math.pi*cap_r*(cap_r+cap_t),
        "bbox_mm":[[sx-cap_r,sy-cap_r,service["cap_z0_mm"]],[sx+cap_r,sy+cap_r,service["cap_z1_mm"]]],
        "solid_count":1,"normal_thickness_mm":cap_t}
    density=m["fabrication"]["material_density_kg_m3_at_20C"]
    for p in parts.values():p["nominal_mass_kg"]=p["volume_mm3"]*density/1e9
    main_gas=0
    for key in ("chamber","tail","intake_straight"):
        s=g[key];main_gas+=math.pi*(s["inner_diameter_mm"]/2)**2*(s["x1_mm"]-s["x0_mm"])
    for key in ("rear_transition","intake_transition"):
        s=g[key];r0=s["inner_diameter_x0_mm"]/2;r1=s["inner_diameter_x1_mm"]/2
        main_gas+=math.pi*(s["x1_mm"]-s["x0_mm"])*(r0*r0+r0*r1+r1*r1)/3
    main_gas+=math.pi*r*r*length
    intruded_outer, intrusion_err=disk_integral(aout,lambda y:ch["z_mm"]+math.sqrt(rch*rch-y*y)-service["tip_z_mm"])
    gas=main_gas-intruded_outer+math.pi*ain*ain*stub_length
    metal_volume=sum(p["volume_mm3"] for p in parts.values())
    bbox=[[min(p["bbox_mm"][0][k] for p in parts.values()) for k in range(3)],
          [max(p["bbox_mm"][1][k] for p in parts.values()) for k in range(3)]]
    return {"parts":parts,"assembly_sum_part_volume_mm3":metal_volume,
        "assembly_nominal_mass_kg":metal_volume*density/1e9,"assembly_bbox_mm":bbox,
        "main_gaspath_volume_mm3_excluding_service":main_gas,
        "full_cold_fluid_volume_mm3_with_intruding_stub_and_capped_service":gas,
        "service_intruded_outer_displacement_mm3":intruded_outer,
        "service_intrusion_quadrature_error_mm3":intrusion_err,
        "formula_provenance":"Separate cylindrical/conical/Pappus formulas plus circular-hole cross-section quadrature; no CAD kernel or producer modules",
        "volume_scope":"Part-sum metal; union/contact proof remains a separate STEP audit; no weld beads or allowances"}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--expected-sha",default=ROOT_FROZEN_SHA)
    ap.add_argument("--out",type=Path,default=HERE/"independent_master_results.json")
    args=ap.parse_args()
    m=json.loads(MASTER.read_text());pfile=REPO/m["source"]["parameters_path"];p=json.loads(pfile.read_text())
    old=p["geometry"]["variants"]["minimum_change"];g=m["gaspath"]
    checks=[]
    def check(id_,a,e,tol=1e-4):
        passed=(abs(a-e)<=tol) if isinstance(a,(int,float)) and isinstance(e,(int,float)) else a==e
        checks.append({"id":id_,"actual":a,"expected":e,"tolerance_mm_if_numeric":tol,
                       "status":"PASS" if passed else "FAIL"})
    check("root_frozen_sha",sha(MASTER),args.expected_sha)
    check("C5_input_sha",sha(pfile),m["source"]["parameters_sha256"])
    for new_key,old_key,field_map in (
        ("chamber","chamber",{"inner_diameter_mm":("inner_radius_m",2000),"x0_mm":("x0_m",1000),"x1_mm":("x1_m",1000),"y_mm":("y_m",1000),"z_mm":("z_m",1000)}),
        ("rear_transition","rear_transition",{"inner_diameter_x0_mm":("inner_radius_start_m",2000),"inner_diameter_x1_mm":("inner_radius_end_m",2000),"x0_mm":("x0_m",1000),"x1_mm":("x1_m",1000)}),
        ("tail","tail",{"inner_diameter_mm":("inner_radius_m",2000),"x0_mm":("x0_m",1000),"x1_mm":("mouth_x_m",1000),"y_mm":("y_m",1000),"z_mm":("z_m",1000)}),
        ("return_bend","return_bend",{"inner_diameter_mm":("inner_radius_m",2000),"centerline_radius_mm":("centerline_radius_m",1000),"junction_x_mm":("junction_x_m",1000),"center_y_mm":("center_y_m",1000),"center_z_mm":("center_z_m",1000)}),
        ("intake_straight","inlet",{"inner_diameter_mm":("inner_radius_m",2000),"x0_mm":("transition_x1_m",1000),"x1_mm":("mouth_x_m",1000)}),
        ("intake_transition","inlet",{"x0_mm":("transition_x0_m",1000),"x1_mm":("transition_x1_m",1000)})):
        for nf,(of,scale) in field_map.items():check(new_key+"."+nf,g[new_key][nf],old[old_key][of]*scale)
    check("intake_transition.start_diameter",g["intake_transition"]["inner_diameter_x0_mm"],old["chamber"]["inner_radius_m"]*2000)
    check("intake_transition.end_diameter",g["intake_transition"]["inner_diameter_x1_mm"],old["inlet"]["inner_radius_m"]*2000)
    for key in ("rear_transition","intake_transition","intake_straight"):
        for axis in ("y","z"):check(key+"."+axis,g[key][axis+"_mm"],g["chamber"][axis+"_mm"])
    check("U_leg_spacing",g["return_bend"]["endpoint_y_mm"],[g["chamber"]["y_mm"],g["tail"]["y_mm"]])
    check("U_angle",g["return_bend"]["angle_deg"],180)
    s=m["service_interface"];fuel=old["fuel_placeholder"]
    for key,value in {"outer_diameter_mm":fuel["outer_radius_m"]*2000,"inner_diameter_mm":fuel["inner_radius_m"]*2000,
                      "axis_x_mm":1000*(old["chamber"]["x0_m"]+fuel["axial_fraction"]*(old["chamber"]["x1_m"]-old["chamber"]["x0_m"])),
                      "axis_y_mm":old["chamber"]["y_m"]*1000,"tip_z_mm":254,"end_z_mm":280,"cap_z0_mm":280,"cap_z1_mm":281}.items():
        check("service."+key,s[key],value)
    check("service.cap_contacts_end",s["cap_z0_mm"],s["end_z_mm"])
    check("service.hole_matches_stub",s["nominal_chamber_hole_diameter_mm"],s["outer_diameter_mm"])
    check("parts.exact_unique_members",sorted(x["id"] for x in m["parts"]),sorted([g[k]["part_id"] for k in g]+[s["stub_part_id"],s["cap_part_id"]]))
    check("parts.count",len(m["parts"]),8,0)
    for r in m["parts"]:check(r["id"]+".quantity",r["quantity"],1,0)
    for key,val in (("confirmed_total_cart_mass_kg",30),("confirmed_speed_m_s",15),("confirmed_duration_s",600),("budget_target_KRW",500000)):
        check("current_user."+key,m["user_requirements"][key],val,0)
    check("fuel_remains_undecided",m["user_requirements"]["fuel_identity"],None)
    for key in ("physical_build_guaranteed","fabrication_process_released","functional_hot_engine_released","as_built_measurements_available"):
        check("release."+key,m["release"][key],False)
    a=analytic(m)
    result={"schema":"c7_independent_master_audit_v1","master_path":str(MASTER.relative_to(REPO)),
            "master_sha256":sha(MASTER),"master_revision":m["revision"],"code_sha256":sha(__file__),
            "checks":checks,"source_contract_status":"PASS" if all(c["status"]=="PASS" for c in checks) else "FAIL",
            "analytic_reference":a,"pending":"STEP/drawing/BOM/flat pattern source binding and process/hot release are separate gates"}
    if args.out.exists():
        history=HERE/"history";history.mkdir(exist_ok=True)
        prior=history/(args.out.stem+"_"+sha(args.out)[:16]+".json")
        if not prior.exists():prior.write_bytes(args.out.read_bytes())
    args.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"output":str(args.out),"checks":len(checks),"failures":sum(c["status"]!="PASS" for c in checks),
                      "master_sha256":sha(MASTER),"analytic_metal_mass_kg":a["assembly_nominal_mass_kg"],
                      "analytic_cold_fluid_volume_mm3":a["full_cold_fluid_volume_mm3_with_intruding_stub_and_capped_service"]}))
    return 0 if result["source_contract_status"]=="PASS" else 1


if __name__=="__main__":raise SystemExit(main())
