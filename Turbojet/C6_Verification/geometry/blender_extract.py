#!/usr/bin/env python3
"""Read a saved .blend in a new process; never save/export/heal source geometry.

This C6 implementation imports no C1-C5 model/audit code. Coordinates are
evaluated object-instance world coordinates. Visibility is recorded, then
temporarily enabled in memory so it cannot silently select the physical role.
"""
import argparse
import array
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import bpy
from mathutils.bvhtree import BVHTree


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def plain(value):
    try:
        if hasattr(value, "to_dict"):
            return {k: plain(v) for k, v in value.to_dict().items()}
        if hasattr(value, "to_list"):
            return [plain(v) for v in value.to_list()]
        json.dumps(value)
        return value
    except (TypeError, ValueError):
        return str(value)


def props(obj):
    return {k: plain(obj[k]) for k in obj.keys() if k != "_RNA_UI"}


def enable(layer):
    layer.exclude = False
    layer.hide_viewport = False
    for child in layer.children:
        enable(child)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--source-unit-m", type=float, required=True)
    ap.add_argument("--bvh-audit", action="store_true")
    ap.add_argument("--all-bvh-pairs", action="store_true")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    src, out = Path(args.blend).resolve(), Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if (out / "fresh_blend.json").exists():
        raise RuntimeError("Use a new empty run directory; refusing to replace evidence")
    start = time.monotonic()
    before = sha(src)
    bpy.ops.wm.open_mainfile(filepath=str(src), load_ui=False)
    scene = bpy.context.scene
    visibility = {o.name: {"hide_viewport": o.hide_viewport,
                          "hide_render": o.hide_render, "hide_get": o.hide_get()}
                  for o in scene.objects}
    collection_visibility = [{"name": c.name, "hide_viewport": c.hide_viewport,
                              "hide_render": c.hide_render}
                             for c in bpy.data.collections]
    for c in bpy.data.collections:
        c.hide_viewport = False
    enable(bpy.context.view_layer.layer_collection)
    for o in scene.objects:
        o.hide_viewport = False
        o.hide_set(False)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    records = []
    for inst in depsgraph.object_instances:
        obj = inst.object
        if obj.type not in {"MESH", "CURVE", "SURFACE", "FONT", "META"}:
            continue
        original = obj.original
        mesh = obj.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)
        if mesh is None:
            continue
        mesh.calc_loop_triangles()
        matrix = inst.matrix_world.copy()
        # mathutils.Vector scalar multiplication would round the mm->m scale
        # once more to float32. Preserve evaluated world values, then convert
        # the explicit unit in Python float64 for legacy millimetre files.
        vertices = [tuple(float(q) * args.source_unit_m for q in (matrix @ v.co)) for v in mesh.vertices]
        triangles = [tuple(t.vertices) for t in mesh.loop_triangles]
        index = len(records)
        vpath, tpath = out / f"{index:03d}.vertices.f64", out / f"{index:03d}.triangles.u32"
        va = array.array("d", (v for p in vertices for v in p))
        ta = array.array("I", (v for t in triangles for v in t))
        if sys.byteorder != "little":
            va.byteswap(); ta.byteswap()
        with open(vpath, "wb") as f: va.tofile(f)
        with open(tpath, "wb") as f: ta.tofile(f)
        intersection = {"execution": "PENDING", "numerical": "NOT_ASSESSED",
                        "scope": "No intersection test requested"}
        if args.bvh_audit and triangles:
            tree = BVHTree.FromPolygons(vertices, triangles, all_triangles=True, epsilon=0.0)
            # BVH overlap is a candidate/contact test. Adjacent triangle pairs
            # sharing a source vertex are excluded; no volume/penetration PASS
            # follows from an empty candidate set or from manifold topology.
            pairs = sorted({(a, b) for a, b in tree.overlap(tree)
                            if a < b and not (set(triangles[a]) & set(triangles[b]))})
            intersection = {"execution": "COMPLETED", "numerical": "NOT_ASSESSED",
                            "nonadjacent_BVH_overlap_pairs": len(pairs),
                            "first_100_pairs": pairs[:100],
                            "scope": "BVH candidates only; coplanar contact, crossing and penetration not classified"}
            if args.all_bvh_pairs:intersection['all_pairs']=pairs
        records.append({"object_name": original.name, "evaluated_name": obj.name,
                        "is_instance": inst.is_instance,
                        "persistent_id": list(inst.persistent_id),
                        "object_type": original.type, "object_properties": props(original),
                        "visibility_before": visibility.get(original.name),
                        "collection_membership": [c.name for c in original.users_collection],
                        "matrix_world": [list(row) for row in matrix],
                        "world_transform_determinant": matrix.to_3x3().determinant(),
                        "modifiers": [{"name": m.name, "type": m.type,
                                       "show_viewport": m.show_viewport,
                                       "show_render": m.show_render} for m in original.modifiers],
                        "materials": [m.name if m else None for m in mesh.materials],
                        "polygon_material_indices": sorted(set(p.material_index for p in mesh.polygons)),
                        "vertices": len(vertices), "triangles": len(triangles),
                        "vertices_file": vpath.name, "triangles_file": tpath.name,
                        "vertices_sha256": sha(vpath), "triangles_sha256": sha(tpath),
                        "self_intersection_candidate_check": intersection})
        obj.to_mesh_clear()
    report = {"schema": "C6_fresh_evaluated_world_surface_v1", "pid": os.getpid(),
              "source_blend": str(src), "source_sha256_before": before,
              "source_sha256_after": sha(src), "fresh_open_mainfile": True,
              "blender_version": bpy.app.version_string,
              "blender_binary": bpy.app.binary_path, "blender_build_hash": bpy.app.build_hash.decode(),
              "script_sha256": sha(__file__), "scene_name": scene.name,
              "scene_properties": props(scene), "scene_units": {
                  "system": scene.unit_settings.system,
                  "scale_length": scene.unit_settings.scale_length,
                  "length_unit": scene.unit_settings.length_unit},
              "source_numeric_coordinate_to_m": args.source_unit_m,
              "coordinate_contract": "World evaluated coordinates multiplied only by explicit source-unit-m; scene display unit does not rescale numeric vertices",
              "visibility_policy": "All scene objects and collections enabled only in memory after recording original flags; no visibility-based role inference",
              "collection_visibility_before": collection_visibility,
              "mesh_objects": records, "elapsed_s": time.monotonic() - start,
              "source_file_preserved": before == sha(src),
              "not_assessed": ["solid-solid penetration volume", "fluid-metal complement partition",
                               "manufacturing tolerance", "mesh cell quality", "FE Jacobians"]}
    if not report["source_file_preserved"]:
        raise RuntimeError("Source bytes changed")
    tmp = out / "fresh_blend.json.tmp"
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(out / "fresh_blend.json")
    print(json.dumps({"source": str(src), "objects": len(records),
                      "triangles": sum(r["triangles"] for r in records),
                      "elapsed_s": report["elapsed_s"], "source_preserved": True}))


if __name__ == "__main__":
    main()
