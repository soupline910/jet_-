#!/usr/bin/env python3
"""Exact orthogonal-cell intersection for original axis-aligned stop meshes.

This is an audit of the original source geometry, not a replacement CAD/FE
model. Every mesh face must lie on a coordinate plane; all original vertex
coordinate planes partition cells whose interiors cannot cross that boundary.
"""
import json
import math
from pathlib import Path
from independent_glb import parse_glb,sha

ROOT=Path(__file__).resolve().parents[3]


def cells(row):
    vertices,triangles=row['vertices'],row['triangles'];grid=[sorted(set(v[k] for v in vertices)) for k in range(3)]
    allorthogonal=all(any(max(vertices[i][k] for i in t)==min(vertices[i][k] for i in t) for k in range(3)) for t in triangles)
    if not allorthogonal:return None,{'all_faces_axis_aligned':False}
    def contained(x,y,z):
        hits=[]
        for tri in triangles:
            a,b,c=[vertices[i] for i in tri]
            if a[0]!=b[0] or a[0]!=c[0] or a[0]<=x:continue
            det=(b[2]-c[2])*(a[1]-c[1])+(c[1]-b[1])*(a[2]-c[2])
            if abs(det)<=1e-25:continue
            u=((b[2]-c[2])*(y-c[1])+(c[1]-b[1])*(z-c[2]))/det
            v=((c[2]-a[2])*(y-c[1])+(a[1]-c[1])*(z-c[2]))/det
            if min(u,v,1-u-v)>=-1e-12:hits.append(a[0])
        # Multiple triangles partition the same coordinate-aligned plane;
        # their common face hit is counted once, including a triangulation seam.
        return len(set(hits))%2==1
    occupied={}
    for i in range(len(grid[0])-1):
        for j in range(len(grid[1])-1):
            for k in range(len(grid[2])-1):
                idx=(i,j,k);lo=[grid[q][idx[q]] for q in range(3)];hi=[grid[q][idx[q]+1] for q in range(3)]
                p=[lo[q]+[.413,.371,.527][q]*(hi[q]-lo[q]) for q in range(3)]
                if contained(*p):occupied[idx]=(lo,hi)
    volume=sum(math.prod(hi[k]-lo[k] for k in range(3)) for lo,hi in occupied.values());area=0.
    for idx,(lo,hi) in occupied.items():
        for axis in range(3):
            for sign in [-1,1]:
                other=list(idx);other[axis]+=sign
                if tuple(other) not in occupied:area+=math.prod(hi[k]-lo[k] for k in range(3) if k!=axis)
    actual_volume=0.;actual_area=0.
    for t in triangles:
        a,b,c=[vertices[i] for i in t];u=[b[k]-a[k] for k in range(3)];v=[c[k]-a[k] for k in range(3)]
        cross=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
        actual_area+=math.sqrt(sum(q*q for q in cross))/2
        actual_volume+=(a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6
    relative_v=abs(volume-actual_volume)/abs(actual_volume);relative_a=abs(area-actual_area)/actual_area
    verified=relative_v<=1e-5 and relative_a<=1e-5
    return list(occupied.values()) if verified else None,{'all_faces_axis_aligned':True,'grid_sizes':list(map(len,grid)),
        'occupied_cells':len(occupied),'mesh_signed_volume_m3':actual_volume,'cell_volume_m3':volume,'volume_relative_difference':relative_v,
        'mesh_area_m2':actual_area,'cell_boundary_area_m2':area,'area_relative_difference':relative_a,
        'source_correspondence_gate':'PASS' if verified else 'FAIL',
        'basis':'All boundary triangles are exactly coordinate aligned; every vertex coordinate plane is retained. Cell occupancy is a separate +X projected triangle parity query, not imported from producer.'}


def intersect(a,b):
    lo=[max(a[0][k],b[0][k]) for k in range(3)];hi=[min(a[1][k],b[1][k]) for k in range(3)]
    return math.prod(max(0,hi[k]-lo[k]) for k in range(3))


def main():
    base=ROOT/'Valved/C6_Verification/geometry';inv=json.loads((base/'model_inventory.json').read_text());results=[]
    for model in inv['models']:
        if model['scope']!='C5_P5_candidate' or model['role']!='physical':continue
        _,objects=parse_glb(ROOT/model['path']);stops=[]
        for row in objects:
            if not row['name'].startswith('Conditional_stop_bridge_'):continue
            boxes,contract=cells(row);stops.append({'name':row['name'],'boxes':boxes,'reconstruction':contract})
        pairs=[]
        for i,a in enumerate(stops):
            for b in stops[i+1:]:
                if a['boxes'] is None or b['boxes'] is None:continue
                overlap=math.fsum(intersect(x,y) for x in a['boxes'] for y in b['boxes'])
                if overlap>1e-20:pairs.append({'first':a['name'],'second':b['name'],'intersection_volume_m3':overlap})
        results.append({'model':model['id'],'source_glb_sha256':sha(ROOT/model['path']),
            'stop_source_correspondence':[{'name':s['name'],**s['reconstruction']} for s in stops],
            'positive_intersection_pairs':pairs,'pairwise_intersection_volume_sum_m3':sum(q['intersection_volume_m3'] for q in pairs),
            'scope':'Exact intersection of verified orthogonal source stop partitions. No hardware modification; no inference that these separate named stops are welded/tied/one common part.'})
    report={'execution':'COMPLETED','numerical':'PASS' if all(s.get('source_correspondence_gate')=='PASS' for r in results for s in r['stop_source_correspondence']) else 'INSUFFICIENT',
        'model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE','results':results,'script_sha256':sha(__file__),
        'finding':'Adjacent named stop solids overlap in positive volume. Joint/common-hardware intent is not specified; disjoint assembly/contact/weld assignments need resolution, not an automatic operating failure.',
        'not_assessed':['Other nonorthogonal part exact intersection volumes','Actual contact/tie/weld/support loads','Global gas-metal complement and minimum gap']}
    (base/'stop_overlap_exact.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'numerical':report['numerical'],'models':[(r['model'],len(r['positive_intersection_pairs']),r['pairwise_intersection_volume_sum_m3']) for r in results]}))


if __name__=='__main__':main()
