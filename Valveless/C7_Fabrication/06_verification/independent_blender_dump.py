"""Run only in a fresh Blender process, on the root's resource queue.

blender -b FILE.blend --python independent_blender_dump.py -- --out DIR
No producer module is imported; saved files are not altered. The mesh arrays are
world-space saved/evaluated Blender coordinates, with scene units only recorded.
"""
import argparse
import array
import hashlib
import json
import sys
from pathlib import Path

import bpy


def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):
            h.update(b)
    return h.hexdigest()


args=argparse.ArgumentParser()
args.add_argument("--out",required=True,type=Path)
argv=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
opt=args.parse_args(argv)
opt.out.mkdir(parents=True,exist_ok=True)
depsgraph=bpy.context.evaluated_depsgraph_get()
parts=[]
for obj in sorted(bpy.context.scene.objects,key=lambda o:o.name):
    if obj.type!="MESH":
        continue
    evaluated=obj.evaluated_get(depsgraph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    matrix=obj.matrix_world
    verts=array.array("d")
    for vert in mesh.vertices:
        p=matrix@vert.co
        verts.extend((p.x,p.y,p.z))
    tris=array.array("I")
    for tri in mesh.loop_triangles:
        tris.extend(tri.vertices)
    if sys.byteorder!="little":
        verts.byteswap();tris.byteswap()
    prefix=f"{len(parts):03d}"
    vp=opt.out/(prefix+".vertices.f64")
    tp=opt.out/(prefix+".triangles.u32")
    vp.write_bytes(verts.tobytes());tp.write_bytes(tris.tobytes())
    props={}
    for key in obj.keys():
        try:
            json.dumps(obj[key]);props[key]=obj[key]
        except (TypeError,ValueError):
            props[key]=str(obj[key])
    parts.append({"name":obj.name,"custom_properties":props,
                  "hide_viewport":obj.hide_viewport,"hide_render":obj.hide_render,
                  "hide_get":obj.hide_get(),"matrix_world":[list(row) for row in matrix],
                  "matrix_determinant":matrix.to_3x3().determinant(),
                  "modifiers":[{"name":m.name,"type":m.type} for m in obj.modifiers],
                  "vertex_count":len(mesh.vertices),"triangle_count":len(mesh.loop_triangles),
                  "vertices_path":vp.name,"triangles_path":tp.name,
                  "vertices_sha256":sha(vp),"triangles_sha256":sha(tp)})
    evaluated.to_mesh_clear()
source=Path(bpy.data.filepath)
result={"schema":"c7_independent_blender_raw_v1","source":str(source),
        "source_sha256":sha(source),"reader_sha256":sha(Path(__file__)),
        "blender_version":bpy.app.version_string,
        "units":{"system":bpy.context.scene.unit_settings.system,
                 "scale_length":bpy.context.scene.unit_settings.scale_length,
                 "length_unit":bpy.context.scene.unit_settings.length_unit,
                 "coordinate_assumption":"saved Blender coordinates in metres; no implicit scale applied"},
        "scene_custom_properties":{k:str(bpy.context.scene[k]) for k in bpy.context.scene.keys()},
        "parts":parts}
(opt.out/"raw.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps({"independent_dump":str(opt.out/"raw.json"),"parts":len(parts)}))
