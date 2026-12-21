#!/usr/bin/env python3
"""Independent bounded GLB stop overlap via solid-angle orthogonal cells."""
from datetime import datetime,timezone
import hashlib
import itertools
import json
import math
from pathlib import Path
import struct
import subprocess
import numpy as np

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
OUT=REPO/'Valved/C6_Verification/independent_checks'
REL='Valved/C5_Integrated_Pulsejet/06_geometry/candidate/minimum_change/minimum_change_closed_physical_full360.glb'

def sha(data):return hashlib.sha256(data).hexdigest()

def load_glb(path):
    data=path.read_bytes();magic,version,length=struct.unpack_from('<III',data)
    assert magic==0x46546c67 and version==2 and length==len(data)
    chunks={};offset=12
    while offset<len(data):
        size,kind=struct.unpack_from('<II',data,offset);offset+=8
        chunks[kind]=data[offset:offset+size];offset+=size
    meta=json.loads(chunks[0x4e4f534a]);binary=chunks[0x004e4942]
    def accessor(index):
        a=meta['accessors'][index];view=meta['bufferViews'][a['bufferView']]
        assert not a.get('sparse') and not a.get('normalized',False)
        dtype={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        width={'SCALAR':1,'VEC3':3,'VEC2':2,'VEC4':4}[a['type']]
        stride=view.get('byteStride',np.dtype(dtype).itemsize*width)
        offset=view.get('byteOffset',0)+a.get('byteOffset',0)
        return np.ndarray((a['count'],width),dtype=dtype,buffer=binary,offset=offset,strides=(stride,np.dtype(dtype).itemsize)).copy()
    def transform(node):
        if 'matrix'in node:return np.array(node['matrix']).reshape(4,4,order='F')
        x,y,z,w=node.get('rotation',[0,0,0,1])
        rot=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                      [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                      [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
        mat=np.eye(4);mat[:3,:3]=rot@np.diag(node.get('scale',[1,1,1]));mat[:3,3]=node.get('translation',[0,0,0]);return mat
    objects={}
    def visit(index,parent):
        node=meta['nodes'][index];world=parent@transform(node)
        if node.get('name','').startswith('Conditional_stop_bridge_') and 'mesh'in node:
            vertices=[];faces=[]
            for primitive in meta['meshes'][node['mesh']]['primitives']:
                assert primitive.get('mode',4)==4
                p=accessor(primitive['attributes']['POSITION']).astype(float)
                p=(np.column_stack([p,np.ones(len(p))])@world.T)[:,:3]
                p=p[:,[0,2,1]]*np.array([1,-1,1])
                f=accessor(primitive['indices']).reshape(-1,3).astype(int)+sum(len(x)for x in vertices)
                vertices.append(p);faces.append(f)
            objects[node['name']]=(np.concatenate(vertices),np.concatenate(faces))
        for child in node.get('children',[]):visit(child,world)
    for root in meta['scenes'][meta.get('scene',0)]['nodes']:visit(root,np.eye(4))
    assert len(objects)==6
    return data,objects

def winding(points,vertices,faces):
    triangles=vertices[faces]
    a=triangles[None,:,0]-points[:,None,:]
    b=triangles[None,:,1]-points[:,None,:]
    c=triangles[None,:,2]-points[:,None,:]
    la=np.linalg.norm(a,axis=2);lb=np.linalg.norm(b,axis=2);lc=np.linalg.norm(c,axis=2)
    numerator=np.einsum('...i,...i->...',a,np.cross(b,c))
    denominator=la*lb*lc+np.einsum('...i,...i->...',a,b)*lc+np.einsum('...i,...i->...',b,c)*la+np.einsum('...i,...i->...',c,a)*lb
    return np.abs(np.sum(2*np.arctan2(numerator,denominator),axis=1))/(4*np.pi)

def cells(planes):
    pairs=[np.column_stack([p[:-1],p[1:]]) for p in planes]
    entries=list(itertools.product(*pairs))
    if not entries:return np.empty((0,3)),np.empty(0)
    boxes=np.asarray(entries)
    return boxes.mean(axis=2),np.prod(boxes[:,:,1]-boxes[:,:,0],axis=1)

def analyze_object(vertices,faces):
    tris=vertices[faces];normal=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
    norm=np.linalg.norm(normal,axis=1);nondeg=norm>1e-24
    sortedcomp=np.sort(abs(normal[nondeg]),axis=1)
    axiserror=float(np.max(sortedcomp[:,1]/sortedcomp[:,2]))
    assert axiserror<=1e-10
    planes=[np.unique(vertices[:,axis])for axis in range(3)]
    points,vol=cells(planes);number=winding(points,vertices,faces);inside=number>.5
    q=vertices.mean(axis=0);a,b,c=tris[:,0]-q,tris[:,1]-q,tris[:,2]-q
    source=abs(float(np.sum(np.einsum('ij,ij->i',a,np.cross(b,c)))/6))
    occupied=float(np.sum(vol[inside]))
    return {'coordinate_plane_counts':[len(p)for p in planes],'occupied_cells':int(sum(inside)),
            'axis_alignment_relative_error':axiserror,'triangle_volume_m3':source,'winding_cell_volume_m3':occupied,
            'volume_difference_m3':occupied-source,'minimum_winding_distance_from_half':float(min(abs(number-.5))),
            'reconstruction_gate':'PASS'if abs(occupied-source)<=max(1e-15,1e-8*source)else'FAIL'}

def main():
    assert sha((HERE/'STOP_OVERLAP_CONTRACT.json').read_bytes())==(HERE/'STOP_OVERLAP_CONTRACT.sha256').read_text().split()[0]
    data,objects=load_glb(REPO/REL)
    reconstruction={name:analyze_object(*mesh)for name,mesh in objects.items()}
    overlaps=[]
    for first,second in itertools.combinations(objects,2):
        va,fa=objects[first];vb,fb=objects[second]
        lo=np.maximum(va.min(axis=0),vb.min(axis=0));hi=np.minimum(va.max(axis=0),vb.max(axis=0))
        if np.any(hi<=lo):continue
        planes=[]
        for axis in range(3):
            p=np.unique(np.r_[va[:,axis],vb[:,axis],lo[axis],hi[axis]])
            planes.append(p[(p>=lo[axis])&(p<=hi[axis])])
        points,vol=cells(planes);inside=(winding(points,va,fa)>.5)&(winding(points,vb,fb)>.5)
        volume=float(np.sum(vol[inside]))
        if volume>0:overlaps.append({'first':first,'second':second,'intersection_volume_m3':volume,'positive_partition_cells':int(sum(inside))})
    baseline=subprocess.run(['git','show','4074f119b0a5ab248ac49bd7eab3a0234c9f9a41:'+REL],cwd=REPO,check=True,capture_output=True).stdout
    original_match=data==baseline
    result={'schema':'C6-independent-stop-overlap-v1','utc':datetime.now(timezone.utc).isoformat(),
            'four_statuses':{'execution':'COMPLETED','numerical':'PASS'if original_match and all(x['reconstruction_gate']=='PASS'for x in reconstruction.values())else'FAIL',
                             'model_applicability':'UNDETERMINED','experimental_validation':'NOT_AVAILABLE'},
            'source':REL,'source_sha256':sha(data),'baseline_git_blob_content_sha256':sha(baseline),'baseline_bytes_match':original_match,
            'objects':reconstruction,'positive_intersection_pairs':overlaps,'pairwise_intersection_sum_m3':sum(x['intersection_volume_m3']for x in overlaps),
            'code_sha256':sha(Path(__file__).read_bytes()),'contract_sha256':sha((HERE/'STOP_OVERLAP_CONTRACT.json').read_bytes()),
            'scope':'Only minimum_change closed physical source GLB; no other candidate/state or whole-assembly overlap claim from this independent sample',
            'interpretation':'Positive volume overlap of named stop source meshes. Common-part/weld/tie/contact intent is unknown, so actual manufactured interference or operating failure is not inferred.',
            'independence':'Own GLB world-transform parser and oriented-solid-angle partition classification, distinct from primary +X ray parity; no source geometry changed.'}
    (OUT/'stop_overlap_replay.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'four_statuses':result['four_statuses'],'pairs':overlaps,'sum_m3':result['pairwise_intersection_sum_m3']}))

if __name__=='__main__':main()
