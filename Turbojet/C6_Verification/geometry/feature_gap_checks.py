#!/usr/bin/env python3
"""Targeted measured feature checks; never a global minimum-gap assertion."""
import json
from pathlib import Path
from independent_glb import parse_glb,sha

ROOT=Path(__file__).resolve().parents[3]
for engine in ['Turbojet','Valveless','Valved']:
    base=ROOT/engine/'C6_Verification/geometry';inventory=json.loads((base/'model_inventory.json').read_text());results=[]
    for model in inventory['models']:
        if model['scope']!='C5_P5_candidate' or model['role']!='physical':continue
        _,rows=parse_glb(ROOT/model['path']);byname={r['name']:r for r in rows}
        if engine=='Turbojet':
            rotor=byname['Compressor_hub_and_solid_backplate'];cover=byname['Conditional_backface_stationary_rear_cover']
            xmax=max(p[0] for p in rotor['vertices']);xmin=min(p[0] for p in cover['vertices']);gap=xmin-xmax
            results.append({'model':model['id'],'source_glb_sha256':sha(ROOT/model['path']),
                'feature':'backplate rear plane to conditional rear-cover front plane','axis':'X','unit':'m',
                'rotor_rear_x_m':xmax,'cover_front_x_m':xmin,'axial_plane_separation_m':gap,
                'nominal_gap_m':.0003,'representation_error_m':abs(gap-.0003),'predeclared_feature_error_max_m':.000003,
                'numerical':'PASS' if abs(gap-.0003)<=.000003 else 'FAIL',
                'scope':'Measured axial plane separation only, not global rotor-stator minimum. Conditional cold nominal; bearing/runout/temperature/tolerances unavailable.',
                'global_minimum_gap':'NOT_ASSESSED','hot_clearance':'MISSING_INPUT'})
        elif engine=='Valved':
            for reed in rows:
                if reed['extras'].get('assembly_stage')!='reed':continue
                # Tip is the maximal Z station (free beam direction in saved CAD).
                ztip=max(p[2] for p in reed['vertices']);tip=[p for p in reed['vertices'] if abs(p[2]-ztip)<1e-9]
                ci,ri=reed['name'].split('_')[1:3];stop=byname[f'Conditional_stop_bridge_{ci}_{ri}']
                yc=(min(p[1] for p in reed['vertices'])+max(p[1] for p in reed['vertices']))/2
                bridge_faces=[]
                for tri in stop['triangles']:
                    p=[stop['vertices'][j] for j in tri]
                    if max(q[0] for q in p)-min(q[0] for q in p)<=1e-9 and min(q[1] for q in p)<=yc<=max(q[1] for q in p):
                        bridge_faces.append(p)
                if not bridge_faces:raise RuntimeError('Central stop bridge face selector empty')
                x_tip=max(p[0] for p in tip);x_stop=min(p[0] for face in bridge_faces for p in face);gap=x_stop-x_tip
                results.append({'model':model['id'],'source_glb_sha256':sha(ROOT/model['path']),
                    'feature':reed['name']+' tip to conditional stop bridge','axis':'X','unit':'m',
                    'tip_outer_x_m':x_tip,'stop_inner_x_m':x_stop,'tip_plane_separation_m':gap,
                    'stop_face_selector':'X-planar faces spanning reed center Y; side posts excluded explicitly, not object-wide bbox',
                    'prescribed_lift_m':reed['extras'].get('lift_tip_m'),
                    'scope':'Prescribed static first-mode snapshot; tip contact is not a solved contact/impact state. Other positions along stop and leaf are not represented by this single plane gap.',
                    'global_minimum_gap':'NOT_ASSESSED','nonlinear_contact':'MISSING_INPUT'})
    (base/'feature_gap_checks.json').write_text(json.dumps({'execution':'COMPLETED','numerical':'NOT_ASSESSED',
        'model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE','measurements':results,
        'not_assessed':['complete interpart minimum distance','interference at all physical contacts','manufacturing and thermal tolerance accumulation'],
        'script_sha256':sha(__file__)},ensure_ascii=False,indent=2)+'\n')
    print(engine,len(results))
