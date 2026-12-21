#!/usr/bin/env python3
"""Analytic cube verification of independent GLB transforms/topology/integrals."""
import json
import math
from pathlib import Path
import struct
from independent_glb import metrics,parse_glb,sha

out=Path(__file__).with_name("math_verification");out.mkdir(exist_ok=True)
v=[(0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1)]
t=[(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),(1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7)]
binary=b"".join(struct.pack("<3f",*p) for p in v)+b"".join(struct.pack("<3H",*p) for p in t)
d={"asset":{"version":"2.0"},"buffers":[{"byteLength":len(binary)}],
   "bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":96},{"buffer":0,"byteOffset":96,"byteLength":72}],
   "accessors":[{"bufferView":0,"componentType":5126,"type":"VEC3","count":8},{"bufferView":1,"componentType":5123,"type":"SCALAR","count":36}],
   "meshes":[{"primitives":[{"attributes":{"POSITION":0},"indices":1}]}],
   "nodes":[{"translation":[2,3,4],"children":[1]},{"mesh":0,"translation":[1,2,3],"scale":[2,3,-4],"rotation":[0,0,math.sqrt(.5),math.sqrt(.5)]}],
   "scene":0,"scenes":[{"nodes":[0]}]}
j=json.dumps(d).encode();j+=b" "*((-len(j))%4);binary+=b"\0"*((-len(binary))%4)
raw=struct.pack("<III",0x46546C67,2,12+8+len(j)+8+len(binary))+struct.pack("<II",len(j),0x4E4F534A)+j+struct.pack("<II",len(binary),0x004E4942)+binary
path=out/"synthetic_transformed_cube.glb";path.write_bytes(raw)
_,r=parse_glb(path);m=metrics(r[0]["vertices"],r[0]["triangles"])
expected={"bbox_min_m":[0,-7,5],"bbox_max_m":[3,-3,7],"surface_area_m2":52.,"signed_volume_m3":-24.}
errors={"bbox_m":max(abs(m['bbox_m'][e][k]-expected['bbox_'+e+'_m'][k]) for e in ['min','max'] for k in range(3)),
        "area_m2":abs(m['surface_area_m2']-52),"volume_m3":abs(m['signed_volume_m3']+24)}
passed=all(q<=1e-12 for q in errors.values()) and m['boundary_edges']==0 and m['nonmanifold_edges']==0 and m['degenerate_faces_area_le_1e_20_m2']==0
report={"schema":"C6_independent_geometry_math_verification_v1","execution":"COMPLETED","numerical":"PASS" if passed else "FAIL",
        "model_applicability":"APPLICABLE","experimental_validation":"NOT_APPLICABLE","predeclared_analytic_error_max":1e-12,
        "case":"unit cube, parent+child translations, quaternion rotation, nonuniform negative scale, glTF->Blender inverse axis transform",
        "expected":expected,"actual":m,"errors":errors,"glb_sha256":sha(path),"parser_sha256":sha(Path(__file__).with_name('independent_glb.py')),
        "scope":"Parser/integration arithmetic verification only; does not verify original engine geometry or a mesher"}
(out/"results.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({"numerical":report["numerical"],"errors":errors}))
if not passed:raise SystemExit(1)
