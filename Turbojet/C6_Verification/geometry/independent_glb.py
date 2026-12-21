#!/usr/bin/env python3
"""C6 independent GLB 2.0 parser and triangle metrics, standard library only.

No Blender, trimesh, prior geometry kernel, producer checker or exporter imports.
glTF scene node TRS/matrix transforms precede the inverse [x,y,z]glTF ->
[x,-z,y]Blender conversion. Coordinate units in GLTF 2.0 are metres.
"""
from collections import Counter, defaultdict
import array
import hashlib
import json
import math
from pathlib import Path
import struct
import sys


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def matmul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


IDENTITY = [[float(i == j) for j in range(4)] for i in range(4)]


def node_matrix(node):
    if "matrix" in node:
        return [[node["matrix"][j * 4 + i] for j in range(4)] for i in range(4)]
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    rot = [[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w), 0],
           [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w), 0],
           [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y), 0], [0,0,0,1]]
    scale, trans = node.get("scale", [1,1,1]), node.get("translation", [0,0,0])
    for i in range(3):
        for j in range(3): rot[i][j] *= scale[j]
        rot[i][3] = trans[i]
    return rot


def parse_glb(path):
    raw = Path(path).read_bytes()
    if len(raw) < 20 or struct.unpack_from("<III", raw, 0) != (0x46546C67, 2, len(raw)):
        raise ValueError("Invalid GLB header/version/length")
    offset, document, binary = 12, None, None
    while offset < len(raw):
        length, kind = struct.unpack_from("<II", raw, offset); offset += 8
        chunk = raw[offset:offset + length]; offset += length
        if len(chunk) != length: raise ValueError("Truncated GLB chunk")
        if kind == 0x4E4F534A: document = json.loads(chunk)
        elif kind == 0x004E4942: binary = chunk
    if document is None or binary is None or document["asset"]["version"] != "2.0":
        raise ValueError("Only GLB2 with embedded binary is supported")
    if any("uri" in b for b in document.get("buffers", [])):
        raise ValueError("External buffers not allowed by this evidence parser")
    component = {5120: ("b",1), 5121:("B",1), 5122:("h",2), 5123:("H",2),
                 5125:("I",4), 5126:("f",4)}
    sizes = {"SCALAR":1, "VEC2":2, "VEC3":3, "VEC4":4, "MAT4":16}
    def access(index):
        a = document["accessors"][index]
        if "sparse" in a or a.get("normalized"):
            raise ValueError("Sparse/normalized accessor requires an explicit new parser path")
        bv = document["bufferViews"][a["bufferView"]]
        fmt, width = component[a["componentType"]]; n = sizes[a["type"]]
        start = bv.get("byteOffset",0) + a.get("byteOffset",0)
        stride = bv.get("byteStride",width*n)
        if stride < width*n or start + max(0,a["count"]-1)*stride + width*n > len(binary):
            raise ValueError("Accessor bounds/stride invalid")
        return [struct.unpack_from("<" + fmt*n, binary, start+i*stride) for i in range(a["count"])]
    records = []
    def walk(index, parent, ancestors):
        if index in ancestors: raise ValueError("Scene node cycle")
        node = document["nodes"][index]; matrix = matmul(parent, node_matrix(node))
        if "mesh" in node:
            positions, triangles, primitive_materials = [], [], []
            for prim in document["meshes"][node["mesh"]]["primitives"]:
                if prim.get("mode",4) != 4: raise ValueError("Only explicit triangles admitted")
                pos = access(prim["attributes"]["POSITION"]); base = len(positions)
                for p in pos:
                    p4 = [*p,1]
                    q = [sum(matrix[i][k]*p4[k] for k in range(4)) for i in range(3)]
                    positions.append((q[0],-q[2],q[1]))
                indices = [p[0] for p in access(prim["indices"])] if "indices" in prim else list(range(len(pos)))
                if len(indices)%3: raise ValueError("Non-triangle index count")
                if any(i < 0 or i >= len(pos) for i in indices): raise ValueError("Invalid index")
                triangles.extend(tuple(base+indices[i+k] for k in range(3)) for i in range(0,len(indices),3))
                primitive_materials.append(prim.get("material"))
            records.append({"name":node.get("name",f"node_{index}"),"node_index":index,
                            "extras":node.get("extras",{}), "matrix_gltf_world":matrix,
                            "primitive_materials":primitive_materials,
                            "vertices":positions,"triangles":triangles})
        for child in node.get("children",[]): walk(child,matrix,ancestors|{index})
    scene_index = document.get("scene",0)
    for node in document["scenes"][scene_index]["nodes"]: walk(node,IDENTITY,set())
    return document, records


def read_world(record, directory):
    vertices, triangles = array.array("d"), array.array("I")
    with open(Path(directory)/record["vertices_file"],"rb") as f: vertices.fromfile(f,3*record["vertices"])
    with open(Path(directory)/record["triangles_file"],"rb") as f: triangles.fromfile(f,3*record["triangles"])
    if sys.byteorder != "little": vertices.byteswap(); triangles.byteswap()
    return [tuple(vertices[i:i+3]) for i in range(0,len(vertices),3)], [tuple(triangles[i:i+3]) for i in range(0,len(triangles),3)]


def metrics(vertices, triangles):
    if not vertices: raise ValueError("Empty mesh")
    if any(not math.isfinite(q) for v in vertices for q in v): raise ValueError("Nonfinite geometry")
    lo = [min(v[k] for v in vertices) for k in range(3)]
    hi = [max(v[k] for v in vertices) for k in range(3)]
    # Exact-coordinate weld is a topological readback, not a geometric healing:
    # no source coordinate/index is changed or written back.
    ids, welded = [], {}
    for p in vertices:
        if p not in welded: welded[p] = len(welded)
        ids.append(welded[p])
    edges, faces, directed = Counter(), Counter(), Counter()
    parent = list(range(len(welded)))
    def find(v):
        while v != parent[v]: parent[v] = parent[parent[v]]; v = parent[v]
        return v
    def union(a,b):
        a,b = find(a),find(b)
        if a != b: parent[b] = a
    areas, vols, net, cent = [], [], [0.,0.,0.], [0.,0.,0.]
    degenerate = 0
    oriented_hashes = []
    for tri in triangles:
        a,b,c = [vertices[i] for i in tri]
        u,v = [b[k]-a[k] for k in range(3)],[c[k]-a[k] for k in range(3)]
        cross = (u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
        area = .5*math.sqrt(sum(q*q for q in cross)); areas.append(area)
        if area <= 1e-20: degenerate += 1
        vols.append((a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6)
        for k in range(3): net[k] += cross[k]/2; cent[k] += area*(a[k]+b[k]+c[k])/3
        t = tuple(ids[i] for i in tri); faces[tuple(sorted(t))] += 1
        for x,y in [(t[0],t[1]),(t[1],t[2]),(t[2],t[0])]:
            edges[tuple(sorted((x,y)))] += 1; directed[(x,y)] += 1; union(x,y)
        # Cyclically canonical orientation, quantized to 1nm solely for export
        # membership hashing; this is far below the 0.1um comparison threshold.
        qs = [tuple(round(x/1e-9) for x in p) for p in (a,b,c)]
        canonical = min(tuple(qs[i:]+qs[:i]) for i in range(3))
        oriented_hashes.append(hashlib.sha256(repr(canonical).encode()).digest())
    area = math.fsum(areas)
    component_volumes=defaultdict(list)
    for tri,volume in zip(triangles,vols):component_volumes[find(ids[tri[0]])].append(volume)
    digest = hashlib.sha256(b"".join(sorted(oriented_hashes))).hexdigest()
    return {"vertices_raw":len(vertices),"vertices_exact_coordinate_welded":len(welded),
            "triangles":len(triangles),"bbox_m":{"min":lo,"max":hi,"size":[hi[k]-lo[k] for k in range(3)]},
            "surface_area_m2":area,"signed_volume_m3":math.fsum(vols),
            "area_centroid_m":[v/area if area else None for v in cent],
            "oriented_area_sum_m2":net,"connected_vertex_components":len({find(i) for i in range(len(parent))}),
            "component_signed_volumes_m3":sorted([math.fsum(q) for q in component_volumes.values()]),
            "boundary_edges":sum(v==1 for v in edges.values()),
            "nonmanifold_edges":sum(v>2 for v in edges.values()),
            "nonmanifold_nonzero_coordinate_edges":sum(v>2 for (a,b),v in edges.items() if a!=b),
            "collapsed_zero_length_edge_occurrences":sum(v for (a,b),v in edges.items() if a==b),
            "inconsistent_edge_orientation":sum(1 for (x,y),n in edges.items()
                                                  if n==2 and directed[(x,y)]!=directed[(y,x)]),
            "degenerate_faces_area_le_1e_20_m2":degenerate,
            "duplicate_faces":sum(v-1 for v in faces.values() if v>1),
            "oriented_triangle_membership_sha256_at_1nm":digest,
            "outward_normals_status":"NOT_ASSESSED: signed positive volume and edge orientation do not establish every local outward normal",
            "self_intersection":"NOT_ASSESSED", "solid_overlap":"NOT_ASSESSED"}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("glb"); args = ap.parse_args()
    doc, rows = parse_glb(args.glb)
    print(json.dumps({"glb_sha256":sha(args.glb),"asset":doc["asset"],
                      "objects":[{"name":r["name"],"extras":r["extras"],
                                  "metrics":metrics(r["vertices"],r["triangles"])} for r in rows]},indent=2))
