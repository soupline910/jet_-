#!/usr/bin/env python3
"""Queued independent STEP-package audit. Root must schedule execution.

Uses this verifier's reader plus separately derived analytic expectations. It
does not import the producer builder, parameter adapter, or validation functions.
Both exact geometry reads and Booleans use the installed OCC kernel and therefore
do not constitute an independent-kernel verification.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

import cadquery as cq

from independent_step import read_step, shape_metrics, compare_expected, surface_inventory, pair_checks, selfcheck

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
CAD=HERE.parent/"02_cad"


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    master_path=HERE.parent/"01_parameters/master.json";m=json.loads(master_path.read_text())
    ref_path=HERE/"independent_master_results.json";ref=json.loads(ref_path.read_text())
    catalog_path=CAD/"part_catalog.json";cat=json.loads(catalog_path.read_text())
    checks=[];files=[];world={};physical={}
    def check(id_,actual,expected,tol=0):
        ok=abs(actual-expected)<=tol if isinstance(actual,(int,float)) and isinstance(expected,(int,float)) else actual==expected
        checks.append({"id":id_,"actual":actual,"expected":expected,"tolerance":tol,"status":"PASS" if ok else "FAIL"})
    master_sha=sha(master_path)
    check("master_reference_SHA",ref["master_sha256"],master_sha)
    check("catalog_master_SHA",cat["master_sha256"],master_sha)
    check("catalog_exact_part_membership",sorted(cat["parts"]),sorted(p["id"] for p in m["parts"]))
    a=ref["analytic_reference"]
    origins={g["part_id"]:[g.get("x0_mm",g.get("junction_x_mm")),g.get("y_mm",g.get("center_y_mm")),g.get("z_mm",g.get("center_z_mm"))] for g in m["gaspath"].values()}
    s=m["service_interface"]
    origins[s["stub_part_id"]]=[s["axis_x_mm"],s["axis_y_mm"],s["tip_z_mm"]]
    origins[s["cap_part_id"]]=[s["axis_x_mm"],s["axis_y_mm"],s["cap_z0_mm"]]
    def audit_file(path,expected,identity,require_solid=True):
        shape,record=read_step(path)
        record["identity"]=identity
        record["expected_checks"]=compare_expected(record["metrics"],expected)
        record["surface_inventory"]=surface_inventory(shape)
        files.append(record)
        check(identity+".declares_mm",record["millimetre_unit_declared"],True)
        check(identity+".valid_BRep",record["metrics"]["valid"],True)
        for result in record["expected_checks"]:
            check(identity+"."+result["quantity"],result["actual"],result["expected"],result["tolerance"])
        if require_solid:
            check(identity+".positive_volume",record["metrics"]["volume_mm3"]>0,True)
            check(identity+".closed_shells",all(record["metrics"]["shell_closed_flags"]),True)
        return shape
    for pid,expected in a["parts"].items():
        cp=cat["parts"][pid]
        for field,assembled in (("STEP_local",False),("STEP_assembled",True)):
            e={k:expected[k] for k in ("volume_mm3","area_mm2","bbox_mm","solid_count")}
            if not assembled:e["bbox_mm"]=[[row[k]-origins[pid][k] for k in range(3)] for row in e["bbox_mm"]]
            shape=audit_file(CAD/cp["files"][field],e,pid+"."+field)
            if assembled:world[pid]=shape
    assembly=audit_file(CAD/cat["assembly"]["file"],{
        "solid_count":8,"shell_count":8,"volume_mm3":a["assembly_sum_part_volume_mm3"],
        "area_mm2":sum(p["area_mm2"] for p in a["parts"].values()),"bbox_mm":a["assembly_bbox_mm"]},"assembly")
    solids=assembly.Solids();assembly_id=[]
    for i,solid in enumerate(solids):
        metrics=shape_metrics(solid);matches=[]
        for pid,e in a["parts"].items():
            comparisons=compare_expected(metrics,{k:e[k] for k in ("volume_mm3","area_mm2","bbox_mm","solid_count")})
            if all(x["status"]=="PASS" for x in comparisons):matches.append(pid)
        check(f"assembly_solid[{i}].unique_expected_match_count",len(matches),1)
        assembly_id.append(matches[0] if len(matches)==1 else f"UNMAPPED_{i}")
    check("assembly_no_duplicate_part",sorted(assembly_id),sorted(a["parts"]))
    expected_contacts={frozenset(p) for p in (("P003","P002"),("P002","P001"),("P001","P005"),
        ("P005","P006"),("P003","P004"),("P001","P007"),("P007","P008"))}
    pairs=pair_checks(solids)
    for pair in pairs:
        ids=[assembly_id[pair["solid_i"]],assembly_id[pair["solid_j"]]];pair["part_ids"]=ids
        name="contact:"+"/".join(ids)
        check(name+".boolean_error",pair["error"],None)
        v=pair["common"]["volume_mm3"] if pair["common"] else 0
        check(name+".no_finite_common_volume",abs(v)<=1e-5,True)
        if frozenset(ids) in expected_contacts:check(name+".intended_contact_mm",pair["distance_mm"],0,1e-4)
        else:check(name+".intended_separation",pair["distance_mm"]>1e-4,True)
    gas_bbox=[[5.5,-146,144],[1400,119.5,s["end_z_mm"]]]  # preserved C5 main bore + fixed capped lumen
    gas=audit_file(CAD/cat["gas_domains"]["F001"]["file"],{
        "solid_count":1,"shell_count":1,"volume_mm3":a["full_cold_fluid_volume_mm3_with_intruding_stub_and_capped_service"],"bbox_mm":gas_bbox},"F001")
    wall=audit_file(CAD/cat["gas_domains"]["F001W"]["file"],{
        "solid_count":0,"shell_count":1,"bbox_mm":gas_bbox},"F001W",False)
    check("F001W.open_shell",shape_metrics(wall)["shell_closed_flags"],[False])
    gas_metal=[]
    for pid,shape in world.items():
        common=gas.intersect(shape)
        volume=shape_metrics(common)["volume_mm3"]
        gas_metal.append({"part_id":pid,"common_volume_mm3":volume})
        check("gas_metal:"+pid,abs(volume)<=1e-5,True)
    mouth_checks=[]
    for id_,gkey in (("F002","intake_straight"),("F003","tail")):
        g=m["gaspath"][gkey];r=g["inner_diameter_mm"]/2;area=3.141592653589793*r*r
        bbox=[[g["x1_mm"],g["y_mm"]-r,g["z_mm"]-r],[g["x1_mm"],g["y_mm"]+r,g["z_mm"]+r]]
        face=audit_file(CAD/cat["gas_domains"][id_]["file"],{"solid_count":0,"face_count":1,"area_mm2":area,"bbox_mm":bbox},id_,False)
        normal=face.Faces()[0].normalAt().toTuple()
        for i,x in enumerate(normal):check(id_+f".outward_normal[{i}]",x,[1,0,0][i],1e-10)
        common=face.intersect(assembly);common_area=shape_metrics(common)["area_mm2"]
        mouth_checks.append({"id":id_,"metal_common_area_mm2":common_area,"normal":normal})
        check(id_+".no_physical_mouth_endcap",common_area,0,1e-4)
    result={"schema":"c7_independent_step_package_v1","master_sha256":master_sha,"code_sha256":sha(__file__),
        "reader_sha256":sha(HERE/"independent_step.py"),"catalog_sha256":sha(catalog_path),"reference_sha256":sha(ref_path),
        "selfchecks":selfcheck(),"checks":checks,"files":files,"assembly_solid_ids":assembly_id,
        "all_assembly_solid_pairs":pairs,"gas_metal_pairs":gas_metal,"mouth_checks":mouth_checks,
        "status":"PASS" if all(c["status"]=="PASS" for c in checks) else "FAIL",
        "scope":"Exact nominal digital geometry/readback/contact/mouth roles; same OCC kernel; no manufactured-part or process/hot approval"}
    out=HERE/"independent_step_package_results.json"
    if out.exists():
        history=HERE/"history";history.mkdir(exist_ok=True)
        prior=history/(out.stem+"_"+sha(out)[:16]+".json")
        if not prior.exists():prior.write_bytes(out.read_bytes())
    out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"output":str(out),"files":len(files),"checks":len(checks),
        "failures":sum(c["status"]!="PASS" for c in checks),"status":result["status"]}))
    return 0 if result["status"]=="PASS" else 1


if __name__=="__main__":raise SystemExit(main())
