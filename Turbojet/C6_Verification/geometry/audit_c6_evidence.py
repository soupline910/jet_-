#!/usr/bin/env python3
"""C6 evidence integrity/readback check; not independent-agent V&V."""
import json
from pathlib import Path
from independent_glb import sha

ROOT=Path(__file__).resolve().parents[3]
for engine in ['Turbojet','Valveless','Valved']:
    base=ROOT/engine/'C6_Verification/geometry';inv=json.loads((base/'model_inventory.json').read_text());summary=json.loads((base/'geometry_summary.json').read_text())
    checks=[]
    for model in inv['models']:
        item=next(q for q in summary['models'] if q['id']==model['id']);report=json.loads((ROOT/item['report']).read_text())
        checks.append({'name':model['id']+' source BLEND unchanged','status':'PASS' if sha(ROOT/model['blend'])==model['blend_hash_actual'] else 'FAIL'})
        checks.append({'name':model['id']+' source GLB unchanged','status':'PASS' if sha(ROOT/model['path'])==model['glb_hash_actual'] else 'FAIL'})
        freshpath=ROOT/report['fresh_blend_evidence'];fresh=json.loads(freshpath.read_text())
        checks.append({'name':model['id']+' fresh source byte preservation','status':'PASS' if fresh['source_sha256_before']==fresh['source_sha256_after']==model['blend_hash_actual'] else 'FAIL'})
        valid=True
        for obj in fresh['mesh_objects']:
            valid &= sha(freshpath.parent/obj['vertices_file'])==obj['vertices_sha256']
            valid &= sha(freshpath.parent/obj['triangles_file'])==obj['triangles_sha256']
        checks.append({'name':model['id']+' raw evaluated world fields hash','status':'PASS' if valid else 'FAIL'})
        if model['scope']=='C5_P5_candidate':
            checks.append({'name':model['id']+' frozen representation gates','status':'PASS' if all(o['fresh_blend_comparison']['numerical']=='PASS' for o in report['objects']) else 'FAIL'})
            role_ok=(report['scene_role_readback']==model['role_contract'] or (report['scene_role_readback']=='presentation_cutaway_only' and model['role']=='cutaway'))
            checks.append({'name':model['id']+' source role metadata','status':'PASS' if role_ok else 'FAIL'})
    result={'execution':'COMPLETED','numerical':'PASS' if all(c['status']=='PASS' for c in checks) else 'FAIL',
        'model_applicability':'APPLICABLE','experimental_validation':'NOT_APPLICABLE','checks':checks,
        'scope':'Evidence integrity and declared representation-gate checks by the C6 geometry author. Does not replace independent-agent review or physical geometry/model validation.'}
    (base/'evidence_integrity.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(engine,result['numerical'],len(checks))
    if result['numerical']=='FAIL':raise SystemExit(1)
