"""Read-only Blender extraction for verifier F; never saves the loaded blend."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy

args=sys.argv[sys.argv.index("--")+1:]
ap=argparse.ArgumentParser()
ap.add_argument("--blend",type=Path,required=True)
ap.add_argument("--out",type=Path,required=True)
opt=ap.parse_args(args)
digest=lambda:hashlib.sha256(opt.blend.read_bytes()).hexdigest()
before=digest()
bpy.ops.wm.open_mainfile(filepath=str(opt.blend))
dg=bpy.context.evaluated_depsgraph_get()
unit=float(bpy.context.scene.unit_settings.scale_length)
rows=[]
for obj in sorted(bpy.context.scene.objects,key=lambda x:x.name):
    if obj.type!="MESH":continue
    ev=obj.evaluated_get(dg)
    me=ev.to_mesh()
    world=ev.matrix_world
    native=[world@v.co for v in me.vertices]
    points=[[v*unit*1000 for v in p] for p in native]
    props={k:obj[k] for k in obj.keys() if isinstance(obj[k],(str,int,float,bool))}
    role="annotation" if props.get("flow_annotation") else "excluded" if props.get("excluded_from_engine_envelope") else "physical"
    if props.get("model_role")=="fluid_full360" or bpy.context.scene.get("model_role")=="fluid_full360":role="fluid"
    if obj.name.startswith("Common_comparison_"):role="excluded"
    edges={}
    for face in me.polygons:
        ids=list(face.vertices)
        for i,j in zip(ids,ids[1:]+ids[:1]):
            edge=tuple(sorted((i,j)));edges[edge]=edges.get(edge,0)+1
    me.calc_loop_triangles()
    volume=sum(native[t.vertices[0]].dot(native[t.vertices[1]].cross(native[t.vertices[2]]))/6 for t in me.loop_triangles)*unit**3
    rows.append({"name":obj.name,"role":role,"collection":[c.name for c in obj.users_collection],"properties":props,"vertices_world_mm":points,"polygon_count":len(me.polygons),"triangle_count":len(me.loop_triangles),"nonmanifold_edge_count":sum(v!=2 for v in edges.values()),"signed_volume_m3":volume})
    ev.to_mesh_clear()
out={"source":str(opt.blend),"sha256_before":before,"sha256_after":digest(),"blender_version":bpy.app.version_string,"unit_scale_m":unit,"scene_properties":{k:bpy.context.scene[k] for k in bpy.context.scene.keys() if isinstance(bpy.context.scene[k],(str,int,float,bool))},"objects":rows,"loaded_read_only_no_save":True}
opt.out.parent.mkdir(parents=True,exist_ok=True)
opt.out.write_text(json.dumps(out,ensure_ascii=False,separators=(",",":"))+"\n")
assert out["sha256_before"]==out["sha256_after"]
print("F_READ_ONLY_EXTRACTION",len(rows),out["sha256_before"])
