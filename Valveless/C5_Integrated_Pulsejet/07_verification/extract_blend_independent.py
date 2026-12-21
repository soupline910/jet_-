#!/usr/bin/env python3
"""Read-only extraction from a separately loaded saved Blender file; no design imports."""
import bpy, json, gzip, sys, hashlib, collections, math
from pathlib import Path

args=sys.argv[sys.argv.index('--')+1:]
out=Path(args[0]); out.parent.mkdir(parents=True,exist_ok=True)
source=Path(bpy.data.filepath)
unit=bpy.context.scene.unit_settings.scale_length
records=[]
for obj in sorted(bpy.context.scene.objects,key=lambda o:o.name):
    if obj.type!='MESH': continue
    evaluated=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    vertices=[[float(x) for x in obj.matrix_world@v.co] for v in mesh.vertices]
    polygons=[list(p.vertices) for p in mesh.polygons]
    # Preserve raw vertices and connectivity. Also expose coincident seams without mutating source.
    weld={}; ids=[]
    for p in vertices:
        key=tuple(round(x,7) for x in p)
        if key not in weld: weld[key]=len(weld)
        ids.append(weld[key])
    def edge_count(mapping):
        counts=collections.Counter()
        for face in polygons:
            for a,b in zip(face,face[1:]+face[:1]):
                a,b=mapping[a],mapping[b]
                if a!=b:counts[tuple(sorted((a,b)))]+=1
        return dict(boundary=sum(n==1 for n in counts.values()),nonmanifold=sum(n>2 for n in counts.values()))
    lo=[min(v[k] for v in vertices) for k in range(3)] if vertices else [0]*3
    hi=[max(v[k] for v in vertices) for k in range(3)] if vertices else [0]*3
    props={}
    for k in obj.keys():
        try:json.dumps(obj[k]);props[k]=obj[k]
        except (TypeError,ValueError):props[k]=str(obj[k])
    records.append(dict(name=obj.name,collections=[c.name for c in obj.users_collection],vertices_world_BU=vertices,
                        faces=polygons,matrix_world=[list(r) for r in obj.matrix_world],bbox_min_BU=lo,bbox_max_BU=hi,
                        size_m=[(hi[k]-lo[k])*unit for k in range(3)],custom_properties=props,
                        hide_render=obj.hide_render,hide_viewport=obj.hide_viewport,
                        raw_edges=edge_count(list(range(len(vertices)))),coincident_weld_edges=edge_count(ids)))
    evaluated.to_mesh_clear()
payload=dict(source=str(source),sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
             blender_version=bpy.app.version_string,unit_scale_m_per_BU=unit,
             scene_custom_properties={k:str(bpy.context.scene[k]) for k in bpy.context.scene.keys()},objects=records)
with out.open('wb') as raw:
    with gzip.GzipFile(fileobj=raw,filename='',mode='wb',mtime=0) as f:f.write(json.dumps(payload,separators=(',',':')).encode())
print(json.dumps(dict(source=str(source),out=str(out),unit_scale_m_per_BU=unit,mesh_objects=len(records))))
