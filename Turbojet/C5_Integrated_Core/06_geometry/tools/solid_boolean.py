"""Robust oriented-triangle Boolean worker (Python3.12, manifold3d3.5.1).
Called by Blender with source triangle meshes; emits an actual metal-subtracted
solid volume, operation audit, and remaining metal intersection volume.
"""
import sys,json,hashlib
from pathlib import Path
try:import manifold3d as md
except ImportError:
    sys.path.insert(0,'/workspace/work/c5/e/deps');import manifold3d as md
import numpy as np


def make(row):
    mesh=md.Mesh64(np.asarray(row['vertices_m'],dtype=np.float64),np.asarray(row['triangles'],dtype=np.uint64))
    solid=md.Manifold(mesh)
    if solid.status()!=md.Error.NoError:raise ValueError(row['name']+': '+str(solid.status()))
    if solid.volume()<=0:raise ValueError(row['name']+': nonpositive volume')
    return solid


def run(src,dest):
    raw=Path(src).read_bytes();p=json.loads(raw);envelope=md.Manifold.batch_boolean([make(p['envelope'])]+[make(row) for row in p.get('additional_envelopes',[])],md.OpType.Add);metals=[make(row) for row in p['metal']]
    metal_union=md.Manifold.batch_boolean(metals,md.OpType.Add)
    fluid=envelope-metal_union
    assert fluid.status()==md.Error.NoError and fluid.volume()>0
    remaining=fluid^metal_union
    mesh=fluid.to_mesh64();parts=fluid.decompose()
    audit={'backend':'manifold3d3.5.1','input_sha256':hashlib.sha256(raw).hexdigest(),'parameters_sha256':p['parameters_sha256'],'input_metal_count':len(metals),'envelope_volume_m3':envelope.volume(),'union_metal_volume_m3':metal_union.volume(),'fluid_volume_m3':fluid.volume(),'remaining_metal_intersection_volume_m3':remaining.volume(),'boundary_shell_components':len(parts),'positive_volume_components':sum(q.volume()>fluid.volume()*1e-12 for q in parts),'negative_cavity_shells':sum(q.volume()<-fluid.volume()*1e-12 for q in parts),'numerically_negligible_shells':sum(abs(q.volume())<=fluid.volume()*1e-12 for q in parts),'intersection_relative_tolerance':1e-8,'component_volumes_m3':[q.volume() for q in parts],'status':str(fluid.status()),'triangles':fluid.num_tri(),'finite_vertex_count':len(mesh.vert_properties),'physical_scope':'Topology/solid separation only; no aerodynamic or combustion validation'}
    if abs(remaining.volume())>=max(1e-15,fluid.volume()*1e-8):
        audit['individual_intersections']=[{'metal':row['name'],'intersection_volume_m3':(fluid^solid).volume()} for row,solid in zip(p['metal'],metals)]
    print(json.dumps(audit),flush=True)
    assert abs(remaining.volume())<max(1e-15,fluid.volume()*1e-8)
    output={'vertices_m':mesh.vert_properties[:,:3].tolist(),'triangles':mesh.tri_verts.tolist(),'audit':audit}
    Path(dest).write_text(json.dumps(output,separators=(',',':'))+'\n');print(json.dumps(audit))

if __name__=='__main__':run(sys.argv[1],sys.argv[2])
