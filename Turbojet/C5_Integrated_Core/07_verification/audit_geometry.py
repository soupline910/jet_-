#!/usr/bin/env python3
"""Independent binary GLB/Blender-dump membership, units and vertex audit.

No geometry generator/exporter/primary-validator imports. scipy KDTree is used
only to compare actual saved vertex sets, after reading GLB binary accessors.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import numpy as np
from scipy.spatial import cKDTree

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def local_matrix(node):
    if "matrix" in node:return np.array(node["matrix"]).reshape(4,4).T
    x,y,z,w=node.get("rotation",[0,0,0,1])
    r=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    mat=np.eye(4);mat[:3,:3]=r@np.diag(node.get("scale",[1,1,1]));mat[:3,3]=node.get("translation",[0,0,0])
    return mat

def read_glb(path):
    b=Path(path).read_bytes()
    magic,version,length=struct.unpack_from("<III",b)
    assert magic==0x46546c67 and version==2 and length==len(b)
    pos=12;j=None;binary=None
    while pos<len(b):
        size,kind=struct.unpack_from("<II",b,pos);pos+=8
        data=b[pos:pos+size];pos+=size
        if kind==0x4e4f534a:j=json.loads(data)
        elif kind==0x004e4942:binary=data
    assert j is not None and binary is not None
    def accessor(i):
        a=j["accessors"][i];v=j["bufferViews"][a["bufferView"]]
        assert a["componentType"]==5126 and a["type"]=="VEC3"
        start=v.get("byteOffset",0)+a.get("byteOffset",0)
        return np.ndarray((a["count"],3),dtype="<f4",buffer=binary,offset=start,strides=(v.get("byteStride",12),4)).astype(float)
    rows={}
    def visit(i,parent):
        node=j["nodes"][i];world=parent@local_matrix(node)
        if "mesh" in node:
            points=np.concatenate([accessor(p["attributes"]["POSITION"]) for p in j["meshes"][node["mesh"]]["primitives"]])
            points=(np.c_[points,np.ones(len(points))]@world.T)[:,:3]
            rows[node.get("name",f"node_{i}")]={"points_m":points,"extras":node.get("extras",{})}
        for child in node.get("children",[]):visit(child,world)
    for root in j["scenes"][j.get("scene",0)]["nodes"]:visit(root,np.eye(4))
    return rows

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--blend-dump",type=Path,required=True);ap.add_argument("--glb",type=Path,required=True);ap.add_argument("--out",type=Path,required=True);o=ap.parse_args()
    src=json.loads(o.blend_dump.read_text());g=read_glb(o.glb)
    expected={r["name"]:r for r in src["objects"] if r["role"]!="excluded"}
    missing=sorted(set(expected)-set(g));extra=sorted(set(g)-set(expected))
    results=[];bboxpoints=[]
    for name in sorted(set(expected)&set(g)):
        s=expected[name];p=np.asarray(s["vertices_world_mm"])
        target=p[:,[0,2,1]]*.001;target[:,2]*=-1
        actual=g[name]["points_m"]
        source_to_glb=float(cKDTree(actual).query(target)[0].max())
        glb_to_source=float(cKDTree(target).query(actual)[0].max())
        if s["role"] in ("physical","fluid"):bboxpoints.append(actual)
        results.append({"name":name,"role":s["role"],"source_vertex_count":len(target),"glb_vertex_count_including_normal_splits":len(actual),"max_bidirectional_vertex_error_m":max(source_to_glb,glb_to_source),"pass":max(source_to_glb,glb_to_source)<=2e-7})
    allp=np.concatenate(bboxpoints)
    bounds={"min_m":allp.min(axis=0).tolist(),"max_m":allp.max(axis=0).tolist(),"size_m":np.ptp(allp,axis=0).tolist()}
    out={"method":"Independent GLB binary buffer/scene transform reader against separate read-only Blender evaluated-mesh extraction; unordered bidirectional nearest vertex distances","blend_sha256":src["sha256_before"],"blend_unchanged":src["sha256_before"]==src["sha256_after"],"blend_dump_sha256":digest(o.blend_dump),"glb_sha256":digest(o.glb),"source_unit_scale_m":src["unit_scale_m"],"source_scene_role":src.get("scene_properties",{}).get("model_role","baseline_cutaway_display"),"membership_missing":missing,"membership_extra":extra,"physical_bbox_gltf_yup":bounds,"objects":results,"status":"PASS" if not missing and not extra and all(r["pass"] for r in results) else "FAIL","limitations":["Vertex/membership audit does not prove watertight full360 fluid boundary, physical clearance, aerodynamic performance or topology equivalence.","Triangle winding is not compared by this independent script.","Existing half-cutaway source is preserved as a display model."]}
    o.out.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({k:out[k] for k in ["status","blend_unchanged","glb_sha256","membership_missing","membership_extra","physical_bbox_gltf_yup"]}))

if __name__=="__main__":main()
