#!/usr/bin/env python3
"""Independent GLB parser, mesh metrics and full oriented-triangle comparison.

GLB node matrices/TRS are applied in the active scene, then standard Y-up is
converted to Blender Z-up by [x,-z,y]. Units remain metres. No producer code,
free registration, fitted scale or fitted rotation is used. A Blender raw dump
created by this directory's reader is optional.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import itertools
import json
import math
from pathlib import Path
import struct
import tempfile

import numpy as np

HERE=Path(__file__).resolve().parent


def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()


def identity():
    return np.eye(4,dtype=float)


def node_matrix(node):
    if "matrix" in node:
        return np.asarray(node["matrix"],dtype=float).reshape((4,4),order="F")
    x,y,z,w=node.get("rotation",[0,0,0,1])
    qnorm=math.sqrt(x*x+y*y+z*z+w*w)
    if abs(qnorm-1)>1e-6:
        raise ValueError("Non-unit glTF quaternion; no silent normalization")
    r=np.array([[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],
                [2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],
                [2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]])
    m=identity()
    m[:3,:3]=r@np.diag(node.get("scale",[1,1,1]))
    m[:3,3]=node.get("translation",[0,0,0])
    return m


def read_glb(path):
    data=Path(path).read_bytes()
    magic,version,length=struct.unpack_from("<4sII",data)
    if magic!=b"glTF" or version!=2 or length!=len(data):
        raise ValueError("GLB header/version/byte count mismatch")
    cursor=12;jdoc=None;binary=None
    while cursor<len(data):
        n,kind=struct.unpack_from("<II",data,cursor);cursor+=8
        body=data[cursor:cursor+n];cursor+=n
        if len(body)!=n:
            raise ValueError("Truncated GLB chunk")
        if kind==0x4e4f534a:jdoc=json.loads(body)
        elif kind==0x004e4942:binary=body
    if jdoc is None or binary is None:
        raise ValueError("GLB must contain JSON and binary chunks")
    if any("uri" in b for b in jdoc.get("buffers",[])):
        raise ValueError("External GLB buffers are not accepted silently")
    dtypes={5120:"i1",5121:"u1",5122:"<i2",5123:"<u2",5125:"<u4",5126:"<f4"}
    comps={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4,"MAT4":16}
    def accessor(index):
        ac=jdoc["accessors"][index]
        if "sparse" in ac:
            raise ValueError("Sparse accessor requires an explicit reader extension")
        view=jdoc["bufferViews"][ac["bufferView"]]
        if view.get("buffer",0)!=0:
            raise ValueError("Unexpected nonzero buffer")
        dtype=np.dtype(dtypes[ac["componentType"]]);cols=comps[ac["type"]]
        offset=view.get("byteOffset",0)+ac.get("byteOffset",0)
        stride=view.get("byteStride",dtype.itemsize*cols)
        count=ac["count"]
        end=offset+(count-1)*stride+cols*dtype.itemsize if count else offset
        if end>len(binary) or stride<cols*dtype.itemsize:
            raise ValueError("Accessor outside GLB buffer")
        arr=np.ndarray((count,cols),dtype=dtype,buffer=binary,offset=offset,
                       strides=(stride,dtype.itemsize)).copy()
        if ac.get("normalized",False):
            info=np.iinfo(dtype)
            arr=np.maximum(arr.astype(float)/info.max,-1.0)
        return arr
    parts=[]
    active=jdoc.get("scene",0)
    roots=jdoc["scenes"][active]["nodes"]
    def visit(index,parent,ancestors):
        if index in ancestors:raise ValueError("Cycle in glTF node graph")
        node=jdoc["nodes"][index];world=parent@node_matrix(node)
        if "mesh" in node:
            mesh=jdoc["meshes"][node["mesh"]]
            vertices=[];triangles=[];count=0
            for primitive in mesh["primitives"]:
                if primitive.get("mode",4)!=4:
                    raise ValueError("Non-triangle primitive")
                v=accessor(primitive["attributes"]["POSITION"]).astype(float)
                v=(np.c_[v,np.ones(len(v))]@world.T)[:,:3]
                v=v[:,[0,2,1]]*np.array([1,-1,1])
                ix=accessor(primitive["indices"]).ravel() if "indices" in primitive else np.arange(len(v))
                if len(ix)%3:raise ValueError("Invalid triangle index count")
                t=ix.astype(np.int64).reshape(-1,3)
                if len(t) and (t.min()<0 or t.max()>=len(v)):
                    raise ValueError("Triangle index outside POSITION")
                vertices.append(v);triangles.append(t+count);count+=len(v)
            parts.append({"name":node.get("name",mesh.get("name",f"node_{index}")),
                          "extras":node.get("extras",{}),"node_index":index,
                          "world_matrix_gltf":world.tolist(),
                          "world_determinant":float(np.linalg.det(world[:3,:3])),
                          "vertices":np.concatenate(vertices),"triangles":np.concatenate(triangles)})
        for child in node.get("children",[]):visit(child,world,ancestors|{index})
    for root in roots:visit(root,identity(),set())
    return jdoc,parts


def read_blender_dump(path):
    path=Path(path);doc=json.loads(path.read_text());parts=[]
    for p in doc["parts"]:
        vp=path.parent/p["vertices_path"];tp=path.parent/p["triangles_path"]
        if sha(vp)!=p["vertices_sha256"] or sha(tp)!=p["triangles_sha256"]:
            raise ValueError("Raw Blender dump hash mismatch")
        parts.append({"name":p["name"],"extras":p["custom_properties"],
                      "vertices":np.fromfile(vp,dtype="<f8").reshape(-1,3),
                      "triangles":np.fromfile(tp,dtype="<u4").astype(np.int64).reshape(-1,3)})
    return doc,parts


def metrics(vertices,triangles):
    unique,inverse=np.unique(vertices,axis=0,return_inverse=True)
    tr=inverse[triangles]
    xyz=vertices[triangles]
    cr=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
    area=np.linalg.norm(cr,axis=1)/2
    origin=vertices.mean(axis=0)
    vol=np.einsum("ij,ij->i",xyz[:,0]-origin,np.cross(xyz[:,1]-origin,xyz[:,2]-origin))/6
    edges=Counter()
    for a,b,c in tr:
        edges[tuple(sorted((int(a),int(b))))]+=1
        edges[tuple(sorted((int(b),int(c))))]+=1
        edges[tuple(sorted((int(c),int(a))))]+=1
    return {"vertex_count":len(vertices),"exact_coordinate_count":len(unique),
            "triangle_count":len(triangles),"bbox_m":[vertices.min(axis=0).tolist(),vertices.max(axis=0).tolist()],
            "area_m2":math.fsum(area.tolist()),"signed_volume_m3":math.fsum(vol.tolist()),
            "zero_area_triangles":int(np.count_nonzero(area==0)),
            "edges_with_incidence_not_two":sum(n!=2 for n in edges.values()),
            "duplicate_unoriented_triangles":sum(n-1 for n in Counter(tuple(sorted(map(int,t))) for t in tr).values() if n>1)}


def oriented_key(t):
    a,b,c=map(int,t)
    return min((a,b,c),(b,c,a),(c,a,b))


def compare_mesh(source,target,tol_m=1e-6):
    sv,st=source["vertices"],source["triangles"]
    tv,tt=target["vertices"],target["triangles"]
    unique,source_ix=np.unique(sv,axis=0,return_inverse=True)
    grid=defaultdict(list)
    for index,v in enumerate(unique):grid[tuple(np.floor(v/tol_m).astype(np.int64))].append(index)
    mapped=np.full(len(tv),-1,dtype=np.int64);max_d=0.;ambiguous=0
    for index,v in enumerate(tv):
        cell=np.floor(v/tol_m).astype(np.int64);candidates=[]
        for offset in itertools.product((-1,0,1),repeat=3):
            candidates.extend(grid.get(tuple(cell+offset),()))
        if candidates:
            distances=np.linalg.norm(unique[candidates]-v,axis=1)
            order=np.argsort(distances)
            if distances[order[0]]<=tol_m:
                mapped[index]=candidates[order[0]];max_d=max(max_d,float(distances[order[0]]))
                if len(order)>1 and distances[order[1]]<=tol_m:
                    ambiguous+=1
    target_triangles=mapped[tt]
    good=np.all(target_triangles>=0,axis=1)
    source_multiset=Counter(oriented_key(t) for t in source_ix[st])
    target_multiset=Counter(oriented_key(t) for t in target_triangles[good])
    missing=sum((source_multiset-target_multiset).values())
    extra=sum((target_multiset-source_multiset).values())
    result={"source_name":source["name"],"target_name":target["name"],
            "coordinate_tolerance_m":tol_m,"unmapped_target_vertices":int(np.count_nonzero(mapped<0)),
            "multiple_within_tolerance_vertices":ambiguous,"maximum_matched_corner_distance_m":max_d,
            "unmapped_triangles":int(np.count_nonzero(~good)),
            "missing_oriented_triangles":missing,"extra_oriented_triangles":extra,
            "free_registration_performed":False}
    result["status"]="PASS" if not (result["unmapped_target_vertices"] or missing or extra or ambiguous) else "FAIL"
    return result


def selfcheck():
    vertices=np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,0],[0,0,1],[1,0,1],[1,1,1],[0,1,1]],dtype=float)
    triangles=np.array([[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],
                        [1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]])
    p={"name":"known_unit_cube","vertices":vertices,"triangles":triangles}
    metric=metrics(vertices,triangles)
    if abs(metric["area_m2"]-6)>1e-12 or abs(metric["signed_volume_m3"]-1)>1e-12 or metric["edges_with_incidence_not_two"]:
        raise AssertionError(metric)
    q={"name":"split_vertices_cube","vertices":vertices[triangles].reshape(-1,3),"triangles":np.arange(36).reshape(-1,3)}
    if compare_mesh(p,q)["status"]!="PASS":raise AssertionError("Split-vertex mapping failed")
    reversed_q={**q,"triangles":q["triangles"][:,[0,2,1]]}
    if compare_mesh(p,reversed_q)["status"]!="FAIL":raise AssertionError("Winding corruption undetected")
    moved_q={**q,"vertices":q["vertices"]+np.array([0.001,0,0])}
    if compare_mesh(p,moved_q)["status"]!="FAIL":raise AssertionError("Translation corruption undetected")
    # A hand-authored GLB exercises nested matrix/TRS, byte strides, uint16
    # indices, quaternion rotation and the explicit Y-up -> Z-up basis map.
    raw=np.array([[1,0,0,99],[0,1,0,99],[0,0,1,99]],dtype="<f4").tobytes()+struct.pack("<3H",0,1,2)
    document={"asset":{"version":"2.0"},"buffers":[{"byteLength":len(raw)}],
      "bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":48,"byteStride":16},
                     {"buffer":0,"byteOffset":48,"byteLength":6}],
      "accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3"},
                   {"bufferView":1,"componentType":5123,"count":3,"type":"SCALAR"}],
      "meshes":[{"primitives":[{"attributes":{"POSITION":0},"indices":1}]}],
      "nodes":[{"matrix":[2,0,0,0,0,3,0,0,0,0,4,0,4,5,6,1],"children":[1]},
               {"mesh":0,"rotation":[0,0,math.sqrt(.5),math.sqrt(.5)],"translation":[1,0,0]}],
      "scenes":[{"nodes":[0]}],"scene":0}
    jb=json.dumps(document,separators=(",",":")).encode();jb+=b" "*((-len(jb))%4)
    raw+=b"\0"*((-len(raw))%4)
    binary=struct.pack("<4sII",b"glTF",2,12+8+len(jb)+8+len(raw))+struct.pack("<II",len(jb),0x4e4f534a)+jb+struct.pack("<II",len(raw),0x004e4942)+raw
    with tempfile.TemporaryDirectory(prefix="c7_iv_glb_") as td:
        path=Path(td)/"known_transforms.glb";path.write_bytes(binary)
        _,parsed=read_glb(path)
    expected=np.array([[6,-6,8],[4,-6,5],[6,-10,5]],dtype=float)
    if len(parsed)!=1 or not np.allclose(parsed[0]["vertices"],expected,rtol=0,atol=1e-12):
        raise AssertionError("GLB nested transform/stride/basis parsing failed")
    return {"known_cube_area_volume_topology":"PASS","split_vertices":"PASS",
            "reversed_winding_rejected":"PASS","unrequested_translation_rejected":"PASS",
            "hand_authored_GLB_nested_matrix_TRS_stride_indices_basis":"PASS"}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--glb",type=Path)
    ap.add_argument("--blend-raw",type=Path)
    ap.add_argument("--out",type=Path,default=HERE/"independent_mesh_results.json")
    ap.add_argument("--selfcheck",action="store_true")
    args=ap.parse_args()
    result={"schema":"c7_independent_mesh_v1","checker_sha256":sha(__file__),"selfchecks":selfcheck()}
    if args.glb:
        doc,parts=read_glb(args.glb)
        result.update({"glb_path":str(args.glb),"glb_sha256":sha(args.glb),
                       "asset":doc.get("asset"),"parts":[{"name":p["name"],"extras":p["extras"],
                       "world_determinant":p["world_determinant"],"metrics":metrics(p["vertices"],p["triangles"])} for p in parts]})
        if args.blend_raw:
            bd,bparts=read_blender_dump(args.blend_raw)
            result["blend_raw_sha256"]=sha(args.blend_raw)
            result["blend_source_sha256"]=bd["source_sha256"]
            result["blend_units"]=bd["units"]
            result["blend_unit_checks"]={
                "metric_system":bd["units"]["system"]=="METRIC",
                "scale_length_one":abs(bd["units"]["scale_length"]-1)<=1e-12,
                "millimetre_display":bd["units"]["length_unit"]=="MILLIMETERS"}
            sources={p["name"]:p for p in bparts};targets={p["name"]:p for p in parts}
            result["source_part_names"]=sorted(sources);result["target_part_names"]=sorted(targets)
            result["missing_parts"]=sorted(sources.keys()-targets.keys())
            result["extra_parts"]=sorted(targets.keys()-sources.keys())
            result["comparisons"]=[compare_mesh(sources[name],targets[name]) for name in sorted(sources.keys()&targets.keys())]
            result["comparison_status"]="PASS" if not result["missing_parts"] and not result["extra_parts"] and all(x["status"]=="PASS" for x in result["comparisons"]) and all(result["blend_unit_checks"].values()) else "FAIL"
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"output":str(args.out),"selfchecks":result["selfchecks"],"comparison_status":result.get("comparison_status","NOT_REQUESTED"),"parts":len(result.get("parts",[]))}))
    return 1 if result.get("comparison_status")=="FAIL" else 0


if __name__=="__main__":raise SystemExit(main())
