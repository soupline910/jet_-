#!/usr/bin/env python3
"""Bind independent raw-export results to the frozen source and analytic geometry.

This does not import CAD producer functions or rerun a heavy CAD/Blender job.
It checks current file hashes, all-role membership, unit/provenance fields,
physical mesh geometry against separate analytic references, cone normal walls
from actual STEP surface parameters, and the reviewed chord-report arithmetic.
"""
import hashlib
import json
import math
from pathlib import Path

HERE=Path(__file__).resolve().parent
CAD=HERE.parent/"02_cad"
REPO=HERE.parents[2]


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    mp=HERE.parent/"01_parameters/master.json";m=json.loads(mp.read_text());master_sha=sha(mp)
    rp=HERE/"independent_master_results.json";ref=json.loads(rp.read_text())["analytic_reference"]
    sp=HERE/"independent_step_package_results.json";step=json.loads(sp.read_text())
    vp=CAD/"visual_export_manifest.json";visual=json.loads(vp.read_text())
    cp=CAD/"analytic_chord_bounds.json";chord=json.loads(cp.read_text())
    gatep=HERE/"predeclared_gates.json";gates=json.loads(gatep.read_text())["limits"]
    checks=[];inputs=[mp,rp,sp,vp,cp,gatep]
    def check(id_,actual,expected,tol=0):
        passed=abs(actual-expected)<=tol if isinstance(actual,(int,float)) and isinstance(expected,(int,float)) else actual==expected
        checks.append({"id":id_,"actual":actual,"expected":expected,"tolerance":tol,"status":"PASS" if passed else "FAIL"})
    for name,d in (("step",step),("visual",visual),("chord",chord)):
        check(name+".master_sha",d["master_sha256"],master_sha)
    check("step.status",step["status"],"PASS")
    check("step.code_current",step["code_sha256"],sha(HERE/"audit_step_package.py"))
    check("step.reader_current",step["reader_sha256"],sha(HERE/"independent_step.py"))
    for r in step["files"]:check("current_STEP:"+r["identity"],sha(r["path"]),r["sha256"])
    # The two cones' actual imported surface definitions must preserve normal t.
    for pid in ("P002","P005"):
        record=next(r for r in step["files"] if r["identity"]==pid+".STEP_assembled")
        cones=[f["cone"] for f in record["surface_inventory"] if f["geometry"]=="CONE"]
        check(pid+".exact_two_conical_surfaces",len(cones),2)
        if len(cones)==2:
            angle=abs(cones[0]["semi_angle_rad"])
            check(pid+".equal_surface_angles",abs(cones[1]["semi_angle_rad"]),angle,1e-10)
            normal_t=abs(cones[0]["reference_radius_mm"]-cones[1]["reference_radius_mm"])*math.cos(angle)
            check(pid+".actual_normal_thickness_mm",normal_t,m["fabrication"]["wall_nominal_mm"],1e-4)
    comparisons={};max_corner=0;total_triangles=0
    for role,record in visual["roles"].items():
        bp=HERE/"fresh_blend"/role/"raw.json";raw=json.loads(bp.read_text())
        ap=HERE/("mesh_"+role+"_results.json");audit=json.loads(ap.read_text());inputs.extend((bp,ap))
        check(role+".comparison_status",audit["comparison_status"],"PASS")
        check(role+".GLB_current",audit["glb_sha256"],sha(CAD/record["glb"]))
        check(role+".BLEND_current",raw["source_sha256"],sha(CAD/record["blend"]))
        check(role+".raw_receipt_current",audit["blend_raw_sha256"],sha(bp))
        scene=raw["scene_custom_properties"]
        check(role+".scene_master",scene["master_sha256"],master_sha)
        check(role+".scene_role",scene["model_role"],role)
        check(role+".scene_payload_sha",scene["payload_sha256"],sha(CAD/record["payload"]))
        check(role+".manifest_payload_sha",record["sha256"],sha(CAD/record["payload"]))
        check(role+".scene_coordinate_units",scene["coordinate_units"],"m")
        check(role+".mesh_count",len(audit["parts"]),record["mesh_count"])
        ids=sorted(p["custom_properties"]["part_id"] for p in raw["parts"])
        wanted=sorted(p["id"] for p in m["parts"]) if role in ("physical_full360","presentation_cutaway") else (["F001"] if role=="fluid_full360" else ["F001W","F002","F003"])
        check(role+".expected_exact_membership",ids,wanted)
        for p in raw["parts"]:
            check(role+"."+p["name"]+".master",p["custom_properties"]["master_sha256"],master_sha)
        for c in audit["comparisons"]:
            max_corner=max(max_corner,c["maximum_matched_corner_distance_m"])
        for p in audit["parts"]:
            total_triangles+=p["metrics"]["triangle_count"]
            pid=p["extras"]["part_id"];metrics=p["metrics"]
            if role=="physical_full360":
                expected=ref["parts"][pid]
                check(pid+".mesh_volume_relative",abs(metrics["signed_volume_m3"]*1e9/expected["volume_mm3"]-1),0,gates["mesh_area_volume_relative"])
                check(pid+".mesh_area_relative",abs(metrics["area_m2"]*1e6/expected["area_mm2"]-1),0,gates["mesh_area_volume_relative"])
                for j in range(2):
                    # Analytic-vs-faceted extrema use the declared chord budget;
                    # the separate BLEND/GLB same-mesh comparison uses 1um.
                    for k in range(3):check(pid+f".analytic_vs_faceted_bbox_mm[{j}][{k}]",metrics["bbox_m"][j][k]*1000,expected["bbox_mm"][j][k],gates["mesh_chord_deviation_mm"])
                check(pid+".closed_coordinate_mesh",metrics["edges_with_incidence_not_two"],0)
            elif role=="fluid_full360":
                expected=ref["full_cold_fluid_volume_mm3_with_intruding_stub_and_capped_service"]
                check("F001.mesh_volume_relative",abs(metrics["signed_volume_m3"]*1e9/expected-1),0,gates["mesh_area_volume_relative"])
                check("F001.closed_coordinate_mesh",metrics["edges_with_incidence_not_two"],0)
        comparisons[role]={"parts":len(audit["parts"]),"triangles":sum(p["metrics"]["triangle_count"] for p in audit["parts"]),"status":audit["comparison_status"]}
    check("chord.gates_current",chord["gate_sha256"],sha(gatep))
    check("chord.limit_unchanged",chord["limit_mm"],gates["mesh_chord_deviation_mm"])
    check("chord.finite_trimmed_face_scope",chord["finite_trimmed_face_hausdorff"],"NOT_ASSESSED")
    conservative_recomputed=0
    for role,parts in chord["roles"].items():
        for pid,record in parts.items():
            for face in record["faces"]:
                u=math.radians(face["maximum_circumferential_span_deg"]);v=math.radians(face["maximum_minor_span_deg"])
                check(role+"/"+pid+".angular_spans_le_pi:"+str(face["face_index"]),max(u,v)<=math.pi+1e-12,True)
                r=face["maximum_radius_used_mm"];err=face["maximum_vertex_to_supporting_surface_mm"]
                if face["surface_type"]=="PLANE":upper=err
                elif face["surface_type"] in ("CYLINDER","CONE"):upper=r*(1-math.cos(u/2))+err
                elif face["surface_type"]=="TORUS":upper=(face["major_radius_mm"]+r)*(1-math.cos(u/2))+r*(1-math.cos(v/2))+err
                else:raise ValueError("Unsupported reviewed analytic surface")
                # Maxima may occur in different triangles, so this is deliberately
                # at least as conservative as the per-triangle producer bound.
                conservative_recomputed=max(conservative_recomputed,upper+gates["mesh_export_coordinate_mm"])
                check(role+"/"+pid+".recomputed_face_chord:"+str(face["face_index"]),upper+gates["mesh_export_coordinate_mm"]<=gates["mesh_chord_deviation_mm"],True)
            for socket in record["socket_boundaries"]:
                Rc=socket["chamber_surface_radius_mm"];r=socket["socket_radius_mm"]
                zmin=math.sqrt(Rc*Rc-r*r);M=math.hypot(r,r*r/zmin+r**4/(4*zmin**3))
                recomputed=M*math.radians(socket["maximum_actual_segment_span_deg"])**2/8+socket["maximum_vertex_curve_error_mm"]
                check(role+"/"+pid+f".socket_bound_R{Rc}",recomputed<=gates["mesh_chord_deviation_mm"]-gates["mesh_export_coordinate_mm"],True)
                check(role+"/"+pid+f".socket_closed_R{Rc}",socket["single_closed_cycle"],True)
    result={"schema":"c7_independent_geometry_summary_v1","master_sha256":master_sha,"code_sha256":sha(__file__),
        "inputs":[{"path":str(p.relative_to(REPO)),"sha256":sha(p)} for p in inputs],"checks":checks,
        "mesh_role_summary":comparisons,"total_triangle_comparisons":total_triangles,
        "maximum_matched_corner_distance_m":max_corner,
        "conservative_chord_upper_from_separate_face_maxima_mm":conservative_recomputed,
        "chord_scope":"Reviewed producer bound and independent report arithmetic; supporting surfaces and explicit socket edges. Full finite-trimmed-face Hausdorff NOT_ASSESSED.",
        "status":"PASS" if all(x["status"]=="PASS" for x in checks) else "FAIL"}
    path=HERE/"independent_geometry_summary_results.json";path.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"output":str(path),"checks":len(checks),"failures":sum(x["status"]!="PASS" for x in checks),
        "triangles":total_triangles,"maximum_corner_m":max_corner,"status":result["status"]}))
    return 0 if result["status"]=="PASS" else 1


if __name__=="__main__":raise SystemExit(main())
