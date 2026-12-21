#!/usr/bin/env python3
"""Admitted Blender-BVH sampling of saved evaluated full Pulse assemblies."""
import array
from collections import Counter
import gc
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import argparse
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import bpy

ROOT=Path(__file__).resolve().parents[3]
START=time.monotonic()
OFFSETS=[.5e-6,2e-6,10e-6];SHIFT=1e-6;NEAR=2e-7
DIRECTIONS=[Vector(v).normalized() for v in [[1,.371,.527],[.217,1,.613],[.419,.287,1]]]


def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()


def load(readback,expected):
    path=ROOT/readback;d=json.loads(path.read_text())
    if d['source_sha256_after']!=expected or sha(d['source_blend'])!=expected:raise RuntimeError('Source identity mismatch')
    records=[]
    for r in d['mesh_objects']:
        vp,tp=path.parent/r['vertices_file'],path.parent/r['triangles_file']
        if sha(vp)!=r['vertices_sha256'] or sha(tp)!=r['triangles_sha256']:raise RuntimeError('Raw world-triangle hash mismatch')
        a,b=array.array('d'),array.array('I')
        with open(vp,'rb') as f:a.fromfile(f,r['vertices']*3)
        with open(tp,'rb') as f:b.fromfile(f,r['triangles']*3)
        if sys.byteorder!='little':a.byteswap();b.byteswap()
        v=[Vector(a[i:i+3]) for i in range(0,len(a),3)];t=[tuple(b[i:i+3]) for i in range(0,len(b),3)]
        lo=Vector([min(p[k] for p in v) for k in range(3)]);hi=Vector([max(p[k] for p in v) for k in range(3)])
        records.append({'name':r['object_name'],'v':v,'t':t,'tree':BVHTree.FromPolygons(v,t,all_triangles=True,epsilon=0.),'lo':lo,'hi':hi,
            'diag':(hi-lo).length,'center':(lo+hi)/2,'properties':r['object_properties'],
            'vertices_sha256':r['vertices_sha256'],'triangles_sha256':r['triangles_sha256']})
    return records


def inside(p,part):
    if any(p[k]<part['lo'][k]-NEAR or p[k]>part['hi'][k]+NEAR for k in range(3)):return 0
    nearest=part['tree'].find_nearest(p)
    if nearest[0] is not None and nearest[3]<=NEAR:return 2
    parity=[]
    for direction in DIRECTIONS:
        origin=p.copy();remaining=4*part['diag']+(p-part['center']).length+1;hits=0
        while hits<256:
            location,normal,index,distance=part['tree'].ray_cast(origin,direction,remaining)
            if location is None:break
            hits+=1;origin=location+direction*SHIFT;remaining-=distance+SHIFT
            if remaining<=0:break
        if hits>=256:return 2
        parity.append(hits%2)
    return parity[0] if all(q==parity[0] for q in parity) else 2


def union_state(p,parts):
    classes=[inside(p,r) for r in parts]
    return (1 if 1 in classes else (2 if 2 in classes else 0)),classes


def face_data(part,tri):
    a,b,c=[part['v'][i] for i in tri];n=(b-a).cross(c-a);length=n.length
    if length<=2e-20:return None,None
    return (a+b+c)/3,n/length


def cap_role(part,tri):
    mouths=json.loads(part['properties'].get('boundary_interfaces_json','[]'))
    for mouth in mouths:
        if all(abs(part['v'][i].x-mouth['x_m'])<=1e-7 for i in tri):return mouth['tag']
    return None


def check_deadline(limit):
    if time.monotonic()-START>limit:raise TimeoutError('Bounded geometry-sampling deadline')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--manifest',type=Path,default=ROOT/'Turbojet/C6_Verification/geometry/region_sampling_jobs.json')
    ap.add_argument('--max-wall-s',type=float,default=240);args=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    manifest=json.loads(args.manifest.read_text())
    # Verify parity and float32-safe ray advance on a translated152um slab
    # before any engine sample. This is a geometric algorithm test only.
    unit_v=[Vector(p) for p in [(1.4,0,0),(1.400152,0,0),(1.400152,.001,0),(1.4,.001,0),
        (1.4,0,.001),(1.400152,0,.001),(1.400152,.001,.001),(1.4,.001,.001)]]
    unit_t=[(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),(1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7)]
    lo=Vector([min(p[k] for p in unit_v) for k in range(3)]);hi=Vector([max(p[k] for p in unit_v) for k in range(3)])
    testpart={'tree':BVHTree.FromPolygons(unit_v,unit_t,all_triangles=True),'lo':lo,'hi':hi,'diag':(hi-lo).length,'center':(hi+lo)/2}
    tests=[{'point':[1.400076,.0005,.0005],'expected':1},{'point':[1.399998,.0005,.0005],'expected':0},
        {'point':[1.4000005,.0005,.0005],'expected':1}]
    for t in tests:
        t['actual']=inside(Vector(t['point']),testpart)
        if t['actual']!=t['expected']:raise AssertionError(t)
    for case in manifest['cases']:
        check_deadline(args.max_wall_s);start=time.monotonic();out=ROOT/case['output_directory'];out.mkdir(parents=True,exist_ok=True)
        if any(out.iterdir()):raise RuntimeError('Refusing to replace sampled evidence: '+str(out))
        solids=load(case['physical_readback'],case['physical_source_sha256']);gas=load(case['gas_readback'],case['gas_source_sha256'])
        counts=Counter();part_inside=Counter();part_ambiguous=Counter();findings=[];coverage=[];raw=out/'gas_normal_offset_samples.jsonl.gz'
        with gzip.open(raw,'wt',encoding='utf-8') as f:
            for gi,g in enumerate(gas):
                for ti,tri in enumerate(g['t']):
                    if ti%512==0:check_deadline(args.max_wall_s)
                    center,normal=face_data(g,tri)
                    if center is None:counts['degenerate_gas_faces']+=1;continue
                    cap=cap_role(g,tri)
                    for delta in OFFSETS:
                        minus=center-normal*delta;plus=center+normal*delta
                        gm,_=union_state(minus,gas);gp,_=union_state(plus,gas)
                        _,sm=union_state(minus,solids);_,sp=union_state(plus,solids)
                        mi=[i for i,s in enumerate(sm) if s==1];pi=[i for i,s in enumerate(sp) if s==1]
                        ma=[i for i,s in enumerate(sm) if s==2];pa=[i for i,s in enumerate(sp) if s==2]
                        for i in mi:part_inside[(i,'gas_minus')]+=1
                        for i in pi:part_inside[(i,'gas_plus')]+=1
                        for i in ma:part_ambiguous[(i,'gas_minus')]+=1
                        for i in pa:part_ambiguous[(i,'gas_plus')]+=1
                        codes=[]
                        if gm==1 and mi:codes.append('sampled_gas_metal_overlap')
                        elif mi:codes.append('minus_inside_metal_gas_normal_unconfirmed')
                        if gm!=1:codes.append('minus_not_confirmed_inside_gas')
                        if gp==1:codes.append('plus_still_inside_gas')
                        if ma or pa or gm==2 or gp==2:codes.append('containment_ambiguous')
                        if cap:
                            if pi:codes.append('cap_plus_inside_metal')
                        elif not pi:codes.append('wall_plus_not_confirmed_inside_metal')
                        if not codes:codes=['sample_consistent_with_declared_cap' if cap else 'sample_consistent_with_wall_partition']
                        counts.update(codes);counts['gas_face_offset_samples']+=1
                        row={'gas_object':gi,'triangle':ti,'normal_offset_m':delta,'cap_tag':cap,'minus_gas':gm,'plus_gas':gp,
                            'minus_solid_inside':mi,'plus_solid_inside':pi,'minus_solid_ambiguous':ma,'plus_solid_ambiguous':pa,'classifications':codes}
                        f.write(json.dumps(row,separators=(',',':'))+'\n')
                        if codes not in [['sample_consistent_with_declared_cap'],['sample_consistent_with_wall_partition']] and len(findings)<100:findings.append(row)
        solid_findings=[];solid_counts=Counter()
        for si,solid in enumerate(solids):
            local=Counter()
            for ti,tri in enumerate(solid['t']):
                if ti%512==0:check_deadline(args.max_wall_s)
                center,normal=face_data(solid,tri)
                if center is None:local['degenerate_faces']+=1;continue
                for delta in OFFSETS:
                    p=center-normal*delta;local['inward_samples']+=1;other_inside=[];other_ambiguous=[]
                    for oi,other in enumerate(solids):
                        if oi==si:continue
                        state=inside(p,other)
                        if state==1:other_inside.append(oi)
                        elif state==2:other_ambiguous.append(oi)
                    if other_inside:
                        own=inside(p,solid);code='sampled_solid_overlap' if own==1 else 'other_inside_own_unconfirmed'
                        local[code]+=1
                        if len(solid_findings)<100:solid_findings.append({'source_part':si,'triangle':ti,'offset_m':delta,'own_state':own,'inside_other_parts':other_inside,'classification':code})
                    if other_ambiguous:local['ambiguous_other_containment']+=1
            coverage.append({'part_index':si,'name':solid['name'],'triangles':len(solid['t']),'tested_against_all_other_parts':len(solids)-1,'counts':dict(local)})
            solid_counts.update(local)
        report={'id':case['id'],'execution':'COMPLETED','numerical':'NOT_ASSESSED','model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE',
            'blender_version':bpy.app.version_string,'script_sha256':sha(__file__),'manifest_sha256':sha(args.manifest),'elapsed_s':time.monotonic()-start,
            'synthetic_translated_152um_slab_tests':tests,
            'physical_readback':case['physical_readback'],'gas_readback':case['gas_readback'],
            'physical_source_sha256':case['physical_source_sha256'],'gas_source_sha256':case['gas_source_sha256'],
            'raw_sample_path':str(raw.relative_to(ROOT)),'raw_sample_sha256':sha(raw),
            'state_codes':{'0':'OUTSIDE','1':'INSIDE (all3rays agree)','2':'AMBIGUOUS: boundary-near/ray cap/parity disagreement'},
            'gas_normal_offset_counts':dict(counts),'first100_gas_findings':findings,
            'solid_inward_sample_counts':dict(solid_counts),'all_physical_part_coverage':coverage,'first100_solid_findings':solid_findings,
            'gas_objects':[{'name':p['name'],'triangles':len(p['t']),'vertices_sha256':p['vertices_sha256'],'triangles_sha256':p['triangles_sha256']} for p in gas],
            'solid_objects':[{'name':p['name'],'triangles':len(p['t']),'vertices_sha256':p['vertices_sha256'],'triangles_sha256':p['triangles_sha256'],
                'gas_minus_inside_count':part_inside[(i,'gas_minus')],'gas_plus_inside_count':part_inside[(i,'gas_plus')],
                'gas_minus_ambiguous_count':part_ambiguous[(i,'gas_minus')],'gas_plus_ambiguous_count':part_ambiguous[(i,'gas_plus')]} for i,p in enumerate(solids)],
            'limitations':['Discrete centroid/offset sampling, not complete solid intersection/complement proof','All uncertain tangencies/ray classifications retained; no global geometry PASS','Unresolved BC/material partition requires additional verification, not missing supplied geometry','No healing, union, feature deletion or new hardware']}
        (out/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'id':case['id'],'elapsed_s':report['elapsed_s'],'gas':dict(counts),'solid':dict(solid_counts)}),flush=True)
        del solids,gas;gc.collect()


if __name__=='__main__':main()
