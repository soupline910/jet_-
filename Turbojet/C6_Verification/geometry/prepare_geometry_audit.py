#!/usr/bin/env python3
"""Freeze C6 geometry inventory/tolerances without starting Blender or a solver."""
import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
ENGINES = {"Turbojet":"C5_Integrated_Core", "Valveless":"C5_Integrated_Pulsejet", "Valved":"C5_Integrated_Pulsejet"}


def sha(path):
    h = hashlib.sha256()
    with open(path,"rb") as f:
        for b in iter(lambda:f.read(1048576),b""): h.update(b)
    return h.hexdigest()


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--root",type=Path,default=ROOT); args=ap.parse_args()
    root=args.root.resolve(); catalog=json.loads((root/"ThreeJS/assets/engine_catalog.json").read_text())
    tolerances={"schema":"C6_geometry_gates_v1", "declared_before_C6_coordinate_results":True,
        "length_unit":"m", "coordinate_export_absolute_m":1e-7,"bbox_absolute_m":1e-7,
        "area_relative":1e-5,"signed_volume_relative":1e-5,
        "triangle_area_degenerate_m2":1e-20,"coordinate_membership_quantum_m":1e-9,
        "minimum_feature_contracts":[
            {"name":"Valved reed thickness","nominal_m":0.000152,"feature_error_max_m":0.00000152,
             "basis":"1% of stored nominal thickness; export coordinate gate is stricter at 0.1um"},
            {"name":"Turbojet nominal cold assembly gap","nominal_m":0.0003,"feature_error_max_m":0.000003,
             "basis":"1% of stored gap; this is representation preservation, not a released physical clearance"}],
        "bidirectional_surface_distance_method":"When all oriented triangles have a one-to-one cyclic corner correspondence, maximum matched corner displacement bounds both complete triangle-surface Hausdorff directions. Otherwise NOT_ASSESSED; vertex-only proximity is not promoted to full-surface distance.",
        "topology":"Exact-coordinate readback weld only for incidence metrics; no saved vertex change/healing/union",
        "engineering_geometry_PASS":"Not issued from manifoldness/export agreement alone. Self intersection, overlap, complement, openings and source role are distinct prerequisites.",
        "section_patch_plane_tolerance_m":1e-7,"closed_volume_floor_m3":1e-18,
        "self_intersection":"Optional Blender BVH reports candidate contacts only; true intersection/volume penetration remains NOT_ASSESSED until classified",
        "global_healing_permitted":False}
    allmodels=[]
    for engine,package in ENGINES.items():
        out=root/engine/"C6_Verification/geometry";out.mkdir(parents=True,exist_ok=True)
        gp=root/engine/package/"06_geometry"
        selected=[]
        for mid,row in catalog["models"].items():
            if row["engine"]!=engine.lower() or row["variant"]=="c3":continue
            model=dict(row);model["scope"]="C5_P5_candidate";model["source_unit_m"]=1.0
            model["role_contract"]={"physical":"physical_full360","cutaway":"presentation_cutaway","fluid":"fluid_full360"}[row["role"]]
            model["blend_hash_actual"]=sha(root/row["blend"]);model["glb_hash_actual"]=sha(root/row["path"])
            model["manifest_hash_match"]=(model["blend_hash_actual"]==row["blend_sha256"] and model["glb_hash_actual"]==row["sha256"])
            model["run_directory"]=str((out/"fresh_blend"/Path(row["blend"]).stem).relative_to(root))
            selected.append(model)
        discovered={str(p.relative_to(root)) for p in (gp/"candidate").rglob("*.blend")}
        if discovered!={r["blend"] for r in selected}: raise ValueError(f"Uncatalogued/missing candidate in {engine}")
        params=root/engine/package/"shared/parameters.json";d=json.loads(params.read_text());base=d["baseline"]
        legacy_blend=base.get("blend_path",base.get("path"))
        legacy_glb=("ThreeJS/assets/C3_local_fuel_clearance.glb" if engine=="Turbojet"
                    else str((gp/"baseline"/(engine.lower()+"_saved_original_display.glb")).relative_to(root)))
        legacy={"id":f"{engine.lower()}::legacy_saved_display", "engine":engine.lower(), "variant":"legacy_saved_display",
            "state":"static","role":"legacy_display_only","role_contract":None,"scope":"retained_original",
            "blend":legacy_blend,"path":legacy_glb,"source_unit_m":.001,
            "blend_hash_actual":sha(root/legacy_blend),"glb_hash_actual":sha(root/legacy_glb),
            "manifest_hash_match":sha(root/legacy_blend)==base.get("blend_sha256",base.get("sha256")),
            "run_directory":str((out/"fresh_blend"/"legacy_saved_display").relative_to(root)),
            "comparison_exclusion":"Only explicit excluded_from_engine_envelope metadata may separate retained support/frame helpers; original roles are not completed or inferred from visibility"}
        selected.append(legacy)
        inventory={"baseline_commit":"4074f119b0a5ab248ac49bd7eab3a0234c9f9a41","engine":engine,
            "parameters_path":str(params.relative_to(root)),"parameters_sha256":sha(params),
            "candidate_count":len(selected)-1,"retained_original_count":1,"all_candidate_blends_in_manifest":True,
            "source_catalog":"ThreeJS/assets/engine_catalog.json","catalog_sha256":sha(root/"ThreeJS/assets/engine_catalog.json"),
            "models":selected,"preservation":"No C1-C5/ThreeJS source edited, no export/reconstruction/healing performed"}
        for name,data in [("predeclared_gates.json",tolerances),("model_inventory.json",inventory)]:
            dest=out/name
            if dest.exists():
                if json.loads(dest.read_text())!=data: raise ValueError("Refusing to change frozen declaration: "+str(dest))
            else:dest.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
        allmodels.extend(selected)
        print(engine,"candidates",len(selected)-1,"parameter",sha(params),"manifest_hashes",all(r["manifest_hash_match"] for r in selected))


if __name__=="__main__":main()
