#!/usr/bin/env python3
"""Oriented triangle/plane section area from saved GLB coordinates.

Selected interior planes avoid treating rendering caps as physical walls. No
remesh/heal/union is used. Open/branching traces remain invalid section claims.
"""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from independent_glb import parse_glb,sha

ROOT=Path(__file__).resolve().parents[3]


def section(vertices,triangles,x,selection=None):
    segments=[];faces=[];coplanar=0
    for index,tri in enumerate(triangles):
        p=[vertices[i] for i in tri];f=[q[0]-x for q in p]
        if max(abs(q) for q in f)<=1e-12:coplanar+=1;continue
        if min(f)>1e-12 or max(f)<-1e-12:continue
        points=[]
        for i in range(3):
            a,b=p[i],p[(i+1)%3];fa,fb=f[i],f[(i+1)%3]
            if abs(fa)<=1e-12:points.append(a)
            if fa*fb<0:
                fraction=fa/(fa-fb);points.append(tuple(a[k]+fraction*(b[k]-a[k]) for k in range(3)))
        unique=[]
        for q in points:
            if all(math.dist(q,r)>1e-12 for r in unique):unique.append(q)
        if len(unique)!=2:continue
        a,b=unique
        if selection and not selection([(a[k]+b[k])/2 for k in range(3)]):continue
        ab=[p[1][k]-p[0][k] for k in range(3)];ac=[p[2][k]-p[0][k] for k in range(3)]
        ny=ab[2]*ac[0]-ab[0]*ac[2];nz=ab[0]*ac[1]-ab[1]*ac[0]
        # +X plane normal cross surface normal -> oriented section tangent.
        tangent=(0,-nz,ny)
        if sum((b[k]-a[k])*tangent[k] for k in range(3))<0:a,b=b,a
        segments.append((a,b));faces.append(index)
    area=math.fsum((a[1]*b[2]-b[1]*a[2])/2 for a,b in segments)
    degree=Counter()
    for a,b in segments:
        degree[tuple(round(q/1e-9) for q in a)]+=1;degree[tuple(round(q/1e-9) for q in b)]+=1
    bad=sum(v!=2 for v in degree.values())
    return {'plane_x_m':x,'normal':[1,0,0],'oriented_area_m2':area,'area_m2':abs(area),
        'segments':len(segments),'endpoint_vertices_degree_not_two_at_1nm':bad,'coplanar_triangles_not_integrated':coplanar,
        'source_face_indices':faces,'source_face_index_sha256':hashlib.sha256(json.dumps(faces,separators=(',',':')).encode()).hexdigest(),
        'closed_trace_gate':'PASS' if segments and bad==0 and coplanar==0 else 'INSUFFICIENT',
        'scope':'Area from oriented crossing segments; all loops/void boundaries in the declared spatial selector retained. Trace closure does not establish entire solid/fluid validity.'}


def main():
    # Analytic cube check, different implementation/quantity than volume audit.
    v=[(0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1)]
    t=[(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),(1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7)]
    test=section(v,t,.5)
    if abs(test['area_m2']-1)>1e-12 or test['closed_trace_gate']!='PASS':raise AssertionError(test)
    for engine,package in [('Turbojet','C5_Integrated_Core'),('Valveless','C5_Integrated_Pulsejet'),('Valved','C5_Integrated_Pulsejet')]:
        base=ROOT/engine/'C6_Verification/geometry';inv=json.loads((base/'model_inventory.json').read_text());params=json.loads((ROOT/inv['parameters_path']).read_text());results=[]
        for model in inv['models']:
            if model['role']!='fluid' or model['scope']!='C5_P5_candidate':continue
            g=params['geometry']['variants'][model['variant']];_,rows=parse_glb(ROOT/model['path']);contracts=[]
            if engine=='Turbojet':
                b=g['combustor'];x=b['dome_x1_m']+.37*(b['liner_end_x_m']-b['dome_x1_m'])
                contracts=[('complete_core_annulus_after_dome',x,None,None)]
            elif engine=='Valveless':
                c=g['chamber'];x=c['x0_m']+.37*(c['x1_m']-c['x0_m'])
                contracts=[('lower_chamber_only',x,lambda p:p[1]<0,math.pi*c['inner_radius_m']**2),
                           ('upper_tail_at_chamber_plane',x,lambda p:p[1]>0,math.pi*g['tail']['inner_radius_m']**2)]
            else:
                c=g['chamber'];x=c['x0_m']+.37*(c['x1_m']-c['x0_m'])
                contracts=[('chamber_after_seat_pocket',x,None,math.pi*c['inner_radius_m']**2),
                    ('actual_six_port_seat_midplane',params['valve']['cad_layout_m']['seat_center_x'],None,6*.012*.024)]
            for name,x,selector,analytic in contracts:
                pieces=[]
                for row in rows:
                    if engine=='Turbojet' and 'hot_centerbody' in row['name']:continue
                    q=section(row['vertices'],row['triangles'],x,selector)
                    if q['segments']:pieces.append({'object':row['name'],**q})
                actual=sum(p['area_m2'] for p in pieces)
                results.append({'model':model['id'],'section_name':name,'source_glb_sha256':sha(ROOT/model['path']),
                    'plane_x_m':x,'area_sum_m2':actual,'reference_analytic_area_m2':analytic,
                    'CAD_minus_analytic_relative':(actual/analytic-1) if analytic else None,
                    'reference_scope':'Circle versus faceted polygon difference retained; no area engineering threshold assigned' if analytic else 'No analytic target for complete perforated/fuel-excluded core section',
                    'pieces':pieces})
        save={'execution':'COMPLETED','numerical':'NOT_ASSESSED','model_applicability':'CONDITIONAL','experimental_validation':'NOT_APPLICABLE',
            'method':'Oriented surface crossing segments plus planar shoelace sum; endpoint-degree closure diagnostic at1nm, no geometry modification',
            'analytic_cube_verification':test,'sections':results,'script_sha256':sha(__file__)}
        (base/'actual_section_checks.json').write_text(json.dumps(save,ensure_ascii=False,indent=2)+'\n');print(engine,[(r['section_name'],r['area_sum_m2']) for r in results])


if __name__=='__main__':main()
