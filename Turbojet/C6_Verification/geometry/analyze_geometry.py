#!/usr/bin/env python3
"""Independent C6 GLB metrics; optionally compare frozen fresh Blender fields."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import time

from independent_glb import metrics, parse_glb, read_world, sha


ROOT=Path(__file__).resolve().parents[3]


def correspondence(source_v,source_t,target_v,target_t):
    def keys(vertices,triangles):
        result=[]
        for t in triangles:
            pts=[vertices[i] for i in t]
            q=[tuple(round(x/1e-9) for x in p) for p in pts]
            start=min(range(3),key=lambda i:tuple(q[i:]+q[:i]))
            result.append((tuple(q[start:]+q[:start]),tuple(pts[start:]+pts[:start])))
        result.sort(key=lambda r:r[0]);return result
    a,b=keys(source_v,source_t),keys(target_v,target_t)
    same_hash=(len(a)==len(b) and all(x[0]==y[0] for x,y in zip(a,b)))
    if same_hash:
        upper=max((math.dist(p,q) for x,y in zip(a,b) for p,q in zip(x[1],y[1])),default=0.)
    else:
        # Quantization can put points 1nm apart in different bins. Fall back to
        # a bounded geometric mapping under the PREDECLARED 0.1um coordinate
        # gate, then require the complete oriented triangle multiset to agree.
        # No post-result tolerance increase or free alignment is performed.
        ids={};points=[];source_ids=[];buckets=defaultdict(list);tol=1e-7
        for p in source_v:
            if p not in ids:
                ids[p]=len(points);points.append(p);buckets[tuple(math.floor(x/tol) for x in p)].append(ids[p])
            source_ids.append(ids[p])
        target_ids=[];upper=0.;unmatched=0
        for p in target_v:
            cell=tuple(math.floor(x/tol) for x in p);best=None;distance=float("inf")
            for dx in [-1,0,1]:
                for dy in [-1,0,1]:
                    for dz in [-1,0,1]:
                        for i in buckets.get((cell[0]+dx,cell[1]+dy,cell[2]+dz),[]):
                            d=math.dist(p,points[i])
                            if d<distance:best,distance=i,d
            if distance>tol:unmatched+=1;target_ids.append(-1)
            else:target_ids.append(best);upper=max(upper,distance)
        def canonical(t):return min(t[i:]+t[:i] for i in range(3))
        a_faces=Counter(canonical(tuple(source_ids[i] for i in t)) for t in source_t)
        b_faces=Counter(canonical(tuple(target_ids[i] for i in t)) for t in target_t)
        if unmatched or a_faces!=b_faces:
            return {"numerical":"NOT_ASSESSED","method":"oriented triangle/corner bijection unavailable under frozen 0.1um gate",
                    "source_triangles":len(a),"target_triangles":len(b),"unmatched_target_vertices":unmatched,
                    "oriented_source_only_triangles":sum((a_faces-b_faces).values()),
                    "oriented_target_only_triangles":sum((b_faces-a_faces).values()),
                    "bidirectional_surface_distance_upper_bound_m":None}
    return {"numerical":"PASS" if upper<=1e-7 else "FAIL",
            "method":"Complete oriented triangle bijection; convex barycentric interpolation bounds both surface-distance directions by maximum corner displacement",
            "source_triangles":len(a),"target_triangles":len(b),
            "bidirectional_surface_distance_upper_bound_m":upper,
            "same_oriented_membership_at_1nm":same_hash}


def triangle_geometry(vertices,tri):
    a,b,c=[vertices[i] for i in tri]
    u,v=[b[k]-a[k] for k in range(3)],[c[k]-a[k] for k in range(3)]
    n=[(u[1]*v[2]-u[2]*v[1])/2,(u[2]*v[0]-u[0]*v[2])/2,(u[0]*v[1]-u[1]*v[0])/2]
    area=math.sqrt(sum(x*x for x in n))
    return area,[(a[k]+b[k]+c[k])/3 for k in range(3)],n


def patch_record(row,tag,selected,source_hash,expected_normal=None):
    area=0.;cent=[0.,0.,0.];net=[0.,0.,0.]
    for i in selected:
        a,c,n=triangle_geometry(row["vertices"],row["triangles"][i]);area+=a
        for k in range(3):cent[k]+=a*c[k];net[k]+=n[k]
    return {"tag":tag,"object":row["name"],"source_glb_sha256":source_hash,
            "source_face_indices":selected,"source_face_index_sha256":hashlib.sha256(json.dumps(selected,separators=(",",":")).encode()).hexdigest(),
            "area_m2":area,"centroid_m":[x/area if area else None for x in cent],
            "oriented_area_vector_m2":net,"declared_outward_normal":expected_normal,
            "adjacent_regions":[row["name"],"external_or_downstream_not_meshed"],
            "role":"computational_opening_cap","cap_is_metal_wall":False,
            "BC":{"type":"MISSING_INPUT_actual_target_dictionary","pressure":"absolute/gauge must be explicit; no engine pressure load assigned here",
                  "units":{"pressure":"Pa","velocity":"m/s","temperature":"K"},"frame":"stationary absolute"},
            "support_contact_weld":"NOT_APPLICABLE_to_gas_cap"}


def boundary_patches(model,rows,params,root):
    if model["role"]!="fluid" or model["scope"]!="C5_P5_candidate":return []
    out=[];tol=1e-7
    if model["engine"]!="turbojet":
        for row in rows:
            interfaces=json.loads(row["extras"].get("boundary_interfaces_json","[]"))
            for mouth in interfaces:
                selected=[i for i,t in enumerate(row["triangles"]) if all(abs(row["vertices"][j][0]-mouth["x_m"])<=tol for j in t)]
                if selected:out.append(patch_record(row,mouth["tag"],selected,model["glb_hash_actual"],mouth["normal"]))
    else:
        g=params["geometry"]["variants"][model["variant"]];c=g["compressor"];b=g["combustor"]
        for row in rows:
            if "hot_centerbody" in row["name"]:continue
            for tag,rule,normal in [
                ("S2_radial_inlet",lambda p:abs(math.hypot(p[1],p[2])-c["exit_radius_m"])<=tol and c["exit_front_x_m"]-tol<=p[0]<=c["exit_back_x_m"]+tol,"inward radial; normal varies around circumference"),
                ("combustor_liner_exit",lambda p:abs(p[0]-b["liner_end_x_m"])<=tol and b["inner_liner_inner_radius_m"]-tol<=math.hypot(p[1],p[2])<=b["outer_liner_inner_radius_m"]+tol,[1,0,0]),
                ("unresolved_shaft_seal_port",lambda p:abs(math.hypot(p[1],p[2])-g["backface_cavity"]["seal_interface"]["radius_m"])<=tol and g["backface_cavity"]["seal_interface"]["x0_m"]-tol<=p[0]<=g["backface_cavity"]["seal_interface"]["x1_m"]+tol,"inward radial; actual seal/bearing unresolved")]:
                selected=[i for i,t in enumerate(row["triangles"]) if all(rule(row["vertices"][j]) for j in t)]
                out.append(patch_record(row,tag,selected,model["glb_hash_actual"],normal))
    return out


def reed_feature(row):
    if row["extras"].get("assembly_stage")!="reed":return None
    stations=defaultdict(list)
    for x,y,z in row["vertices"]:stations[(round(y/1e-9),round(z/1e-9))].append(x)
    spans=[max(v)-min(v) for v in stations.values() if max(v)>min(v)+1e-8]
    return {"name":row["name"],"stored_thickness_nominal_m":.000152,
            "actual_x_extrusion_thickness_min_m":min(spans) if spans else None,
            "actual_x_extrusion_thickness_max_m":max(spans) if spans else None,
            "maximum_thickness_error_m":max(abs(s-.000152) for s in spans) if spans else None,
            "representation_numerical":"PASS" if spans and max(abs(s-.000152) for s in spans)<=.00000152 else "FAIL",
            "construction_scope":"Thickness is a fixed +X extrusion in stored construction; lifted surface is first EB mode, not geometrically exact normal-thickness/contact deformation",
            "prescribed_tip_lift_m":row["extras"].get("lift_tip_m"),
            "free_length_m":.03,"linear_tip_over_length_limit":.05,
            "linear_model_gate":"FAIL" if row["extras"].get("lift_tip_m",0)/.03>.05 else "NOT_APPLICABLE_no_dynamic_linear_model_asserted"}


def analyze(engine,root):
    directory=root/engine/"C6_Verification/geometry";inventory=json.loads((directory/"model_inventory.json").read_text())
    params=json.loads((root/inventory["parameters_path"]).read_text());reports=[];start=time.monotonic()
    for model in inventory["models"]:
        doc,rows=parse_glb(root/model["path"]);freshpath=root/model["run_directory"]/"fresh_blend.json"
        legacy_double=freshpath.parent.with_name(freshpath.parent.name+"_double_unit_scale")/"fresh_blend.json"
        if model["scope"]=="retained_original" and legacy_double.exists():freshpath=legacy_double
        all_pairs=(root/model['run_directory']).with_name(Path(model['run_directory']).name+'_all_bvh_pairs')/'fresh_blend.json'
        if model['scope']=='C5_P5_candidate' and all_pairs.exists():freshpath=all_pairs
        fresh=json.loads(freshpath.read_text()) if freshpath.exists() else None
        source_by_name=defaultdict(list)
        if fresh:
            for source in fresh["mesh_objects"]:source_by_name[source["object_name"]].append(source)
        objects=[]
        for row in rows:
            m=metrics(row["vertices"],row["triangles"])
            comparison={"execution":"NOT_RUN_RESOURCE","numerical":"NOT_ASSESSED","reason":"Fresh saved Blender readback not present"}
            sources=source_by_name.get(row["name"],[])
            if fresh and len(sources)==1:
                source=sources[0];sv,st=read_world(source,freshpath.parent);sm=metrics(sv,st)
                comparison=correspondence(sv,st,row["vertices"],row["triangles"])
                comparison.update({"execution":"COMPLETED","source_metrics":sm,
                    "source_vertices_sha256":source["vertices_sha256"],"source_triangles_sha256":source["triangles_sha256"],
                    "bbox_max_absolute_difference_m":max(abs(sm["bbox_m"][e][k]-m["bbox_m"][e][k]) for e in ["min","max"] for k in range(3)),
                    "area_relative_difference":abs(sm["surface_area_m2"]-m["surface_area_m2"])/max(sm["surface_area_m2"],1e-30),
                    "volume_relative_difference":abs(sm["signed_volume_m3"]-m["signed_volume_m3"])/max(abs(sm["signed_volume_m3"]),1e-30),
                    "source_object_properties":source["object_properties"],
                    "self_intersection_candidate_check":source["self_intersection_candidate_check"]})
                comparison["numerical_gates"]={
                    "complete_oriented_triangle_surface_correspondence":comparison["numerical"],
                    "bbox_absolute_1e_7_m":"PASS" if comparison["bbox_max_absolute_difference_m"]<=1e-7 else "FAIL",
                    "surface_area_relative_1e_5":"PASS" if comparison["area_relative_difference"]<=1e-5 else "FAIL",
                    "signed_volume_relative_1e_5":"PASS" if comparison["volume_relative_difference"]<=1e-5 else "FAIL"}
                if any(v=="FAIL" for v in comparison["numerical_gates"].values()):comparison["numerical"]="FAIL"
            elif fresh:comparison={"execution":"COMPLETED","numerical":"INSUFFICIENT","reason":"Object-name instance correspondence absent/ambiguous","matching_sources":len(sources)}
            objects.append({"name":row["name"],"extras":row["extras"],"glb_metrics":m,"fresh_blend_comparison":comparison,"reed_feature":reed_feature(row)})
        glb_names={r["name"] for r in rows};srcnames=set(source_by_name)
        report={"id":model["id"],"scope":model["scope"],"role_contract":model["role_contract"],"glb_path":model["path"],
            "glb_sha256":sha(root/model["path"]),"blend_path":model["blend"],"blend_sha256":sha(root/model["blend"]),
            "baseline_manifest_hash_match":model["manifest_hash_match"],"glb_asset":doc["asset"],
            "axes_units":"glTF world SI metres inverse rotation [x,-z,y] to Blender world SI metres; no data-dependent fit/scaling",
            "fresh_blend_evidence":str(freshpath.relative_to(root)) if fresh else None,
            "scene_role_readback":fresh["scene_properties"].get("model_role") if fresh else None,
            "scene_role_contract_match":(fresh["scene_properties"].get("model_role")==model["role_contract"]) if fresh and model["role_contract"] else None,
            "scene_role_semantic_alias":"presentation_cutaway_only is the explicit Turbojet display-only role from derive_cutaway.py, equivalent to the cutaway manifest category" if fresh and fresh["scene_properties"].get("model_role")=="presentation_cutaway_only" and model["role"]=="cutaway" else None,
            "object_membership":{"glb_count":len(rows),"fresh_count":len(fresh["mesh_objects"]) if fresh else None,
                "source_only":sorted(srcnames-glb_names) if fresh else None,"glb_only":sorted(glb_names-srcnames) if fresh else None,
                "note":"Legacy frame/helper membership preserved and separately disclosed; it is not evidence of physical/fluid completeness"},
            "objects":objects,"boundary_patches":boundary_patches(model,rows,params,root),
            "execution":"COMPLETED","numerical":"NOT_ASSESSED","model_applicability":"CONDITIONAL" if model["scope"]=="C5_P5_candidate" else "UNDETERMINED",
            "experimental_validation":"NOT_AVAILABLE",
            "not_assessed":["complete solid-solid overlap volume","exact global minimum surface gap","fluid-metal complement/region leakage","unclassified BVH candidate intersections","CFD volume mesh quality/layers/y+","FE material/elset/Jacobian/contact/support readback","hot hardware clearance and life"]}
        dest=directory/"independent_glb"/(Path(model["blend"]).stem+".json");dest.parent.mkdir(exist_ok=True)
        dest.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n");reports.append({"id":model["id"],"report":str(dest.relative_to(root)),
            "objects":len(objects),"triangles":sum(o["glb_metrics"]["triangles"] for o in objects),
            "source_compared_objects":sum(o["fresh_blend_comparison"]["execution"]=="COMPLETED" for o in objects),
            "coordinate_pass_objects":sum(o["fresh_blend_comparison"]["numerical"]=="PASS" for o in objects),
            "boundary_edges":sum(o["glb_metrics"]["boundary_edges"] for o in objects),
            "nonmanifold_edges":sum(o["glb_metrics"]["nonmanifold_edges"] for o in objects),
            "degenerate_faces":sum(o["glb_metrics"]["degenerate_faces_area_le_1e_20_m2"] for o in objects)})
        print(engine,model["id"],len(objects),reports[-1]["coordinate_pass_objects"],flush=True)
    summary={"engine":engine,"models":reports,"script_sha256":sha(__file__),"independent_parser_sha256":sha(Path(__file__).with_name("independent_glb.py")),
             "elapsed_s":time.monotonic()-start,"scope":"Independent mathematical replay by geometry author; separate parser from C5 producer, not independent-agent verification"}
    (directory/"geometry_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n")


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--root",type=Path,default=ROOT);ap.add_argument("--engine",choices=["Turbojet","Valveless","Valved"]);args=ap.parse_args()
    for engine in ([args.engine] if args.engine else ["Turbojet","Valveless","Valved"]):analyze(engine,args.root.resolve())
