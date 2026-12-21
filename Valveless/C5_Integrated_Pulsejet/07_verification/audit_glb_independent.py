#!/usr/bin/env python3
"""Standard-library glTF 2.0 binary parser + independent saved-vertex comparison."""
import argparse,collections,gzip,hashlib,json,struct
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

def load_glb(path):
    raw=Path(path).read_bytes();magic,version,total=struct.unpack_from('<III',raw,0)
    assert magic==0x46546c67 and version==2 and total==len(raw),'invalid GLB header'
    at=12;doc=None;blob=None
    while at<len(raw):
        size,kind=struct.unpack_from('<II',raw,at);chunk=raw[at+8:at+8+size];at+=size+8
        if kind==0x4e4f534a:doc=json.loads(chunk)
        elif kind==0x004e4942:blob=chunk
    assert doc is not None and blob is not None
    types={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}
    sizes={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
    def accessor(index):
        a=doc['accessors'][index];v=doc['bufferViews'][a['bufferView']]
        dtype=np.dtype(types[a['componentType']]);width=sizes[a['type']]
        stride=v.get('byteStride',width*dtype.itemsize)
        offset=v.get('byteOffset',0)+a.get('byteOffset',0)
        return np.ndarray((a['count'],width),dtype=dtype,buffer=blob,offset=offset,strides=(stride,dtype.itemsize)).copy()
    def matrix(node):
        if 'matrix' in node:return np.array(node['matrix']).reshape(4,4).T
        m=np.eye(4);x,y,z,w=node.get('rotation',[0,0,0,1])
        m[:3,:3]=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                              [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                              [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])@np.diag(node.get('scale',[1,1,1]))
        m[:3,3]=node.get('translation',[0,0,0]);return m
    meshes=[]
    def visit(i,parent):
        n=doc['nodes'][i];m=parent@matrix(n)
        if 'mesh' in n:
            vs=[];ts=[]
            for p in doc['meshes'][n['mesh']]['primitives']:
                assert p.get('mode',4)==4,'nontriangle primitive'
                v=accessor(p['attributes']['POSITION']).astype(float)
                v=(np.column_stack((v,np.ones(len(v))))@m.T)[:,:3]
                # glTF +Y-up -> native Blender +Z-up; transforms already included above.
                v=np.column_stack((v[:,0],-v[:,2],v[:,1]))
                idx=accessor(p['indices']).ravel() if 'indices' in p else np.arange(len(v))
                ts.extend((idx.reshape(-1,3)+sum(len(x) for x in vs)).tolist());vs.append(v)
            meshes.append(dict(name=n.get('name',str(i)),vertices=np.concatenate(vs),triangles=np.array(ts,dtype=int),extras=n.get('extras',{})))
        for child in n.get('children',[]):visit(child,m)
    for root in doc['scenes'][doc.get('scene',0)]['nodes']:visit(root,np.eye(4))
    return raw,doc,meshes

def topo(v,t):
    # glTF vertex splitting at material/normal boundaries is geometrically welded at 1nm for topology.
    _,ids=np.unique(np.round(v,9),axis=0,return_inverse=True);tt=ids[t]
    edges=collections.Counter(tuple(sorted(e)) for face in tt for e in zip(face,np.roll(face,-1)))
    par=list(range(int(max(ids))+1))
    def root(x):
        while par[x]!=x:par[x]=par[par[x]];x=par[x]
        return x
    for face in tt:
        r=root(int(face[0]))
        for x in face[1:]:par[root(int(x))]=r
    area=.5*np.linalg.norm(np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]),axis=1)
    vol=np.einsum('ij,ij->i',v[t[:,0]],np.cross(v[t[:,1]],v[t[:,2]]))/6
    return dict(vertices=len(v),triangles=len(t),surface_area_m2=float(sum(area)),signed_volume_m3=float(sum(vol)),
                boundary_edges=sum(c==1 for c in edges.values()),nonmanifold_edges=sum(c>2 for c in edges.values()),
                connected_components=len({root(int(x)) for x in ids}),degenerate_triangles=int(sum(area<1e-16)))

def main():
    a=argparse.ArgumentParser();a.add_argument('--blend-dump',required=True);a.add_argument('--glb',required=True);a.add_argument('--out',required=True);a.add_argument('--names-json');args=a.parse_args()
    reference=json.load(gzip.open(args.blend_dump,'rt'));raw,doc,meshes=load_glb(args.glb)
    expected={o['name']:o for o in reference['objects'] if not o['custom_properties'].get('excluded_from_engine_envelope',False)}
    if args.names_json:
        names=json.loads(Path(args.names_json).read_text());expected={k:expected[k] for k in names}
    comparisons=[]
    for m in meshes:
        name=m['name'];g=m['vertices'];row=dict(name=name,topology=topo(g,m['triangles']),extras=m['extras'])
        if name in expected:
            v=np.array(expected[name]['vertices_world_BU'])*reference['unit_scale_m_per_BU']
            distance=max(float(cKDTree(v).query(g)[0].max()),float(cKDTree(g).query(v)[0].max()))
            dimension=max(np.ptp(v,axis=0));tolerance=max(.0001,.001*dimension)
            row.update(max_bidirectional_vertex_distance_m=distance,tolerance_m=tolerance,coordinate_pass=bool(distance<=tolerance),
                       bbox_glb_m=[g.min(axis=0).tolist(),g.max(axis=0).tolist()],bbox_blend_m=[v.min(axis=0).tolist(),v.max(axis=0).tolist()])
        else:row['coordinate_pass']=False
        comparisons.append(row)
    membership=set(expected)=={m['name'] for m in meshes}
    out=dict(glb=str(Path(args.glb).resolve()),glb_sha256=hashlib.sha256(raw).hexdigest(),blend_source=reference['source'],blend_sha256=reference['sha256'],
             gltf_to_blender_coordinate_mapping='(x,y,z)_Blender=(x,-z,y)_glTF; glTF metres',asset=doc['asset'],
             expected_membership=sorted(expected),actual_membership=sorted(m['name'] for m in meshes),membership_pass=membership,
             objects=comparisons,pass_all=membership and all(r['coordinate_pass'] for r in comparisons))
    Path(args.out).write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(json.dumps(dict(glb=args.glb,membership_pass=membership,objects=len(comparisons),pass_all=out['pass_all'])))

if __name__=='__main__':main()
