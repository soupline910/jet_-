#!/usr/bin/env python3
"""Stream sample raw fields to verify aggregation and complete face coverage.

This does not rerun ray casting and is explicitly not an independent geometric
containment validation. It provides a small replay target for another checker.
"""
from collections import Counter
import gzip
import json
from pathlib import Path
from independent_glb import sha

ROOT=Path(__file__).resolve().parents[3]
for engine in ['Valveless','Valved']:
    base=ROOT/engine/'C6_Verification/geometry';results=[]
    for path in sorted((base/'region_sampling').glob('*/results.json')) if (base/'region_sampling').exists() else []:
        d=json.loads(path.read_text());raw=ROOT/d['raw_sample_path'];counts=Counter();seen=set();valid=True;rows=0
        with gzip.open(raw,'rt') as f:
            for line in f:
                row=json.loads(line);rows+=1;key=(row['gas_object'],row['triangle'],row['normal_offset_m'])
                if key in seen:valid=False
                seen.add(key)
                valid &= row['gas_object']<len(d['gas_objects']) and row['triangle']<d['gas_objects'][row['gas_object']]['triangles']
                valid &= row['normal_offset_m'] in [.5e-6,2e-6,10e-6]
                gm,gp=row['minus_gas'],row['plus_gas'];mi,pi=row['minus_solid_inside'],row['plus_solid_inside'];ma,pa=row['minus_solid_ambiguous'],row['plus_solid_ambiguous'];codes=[]
                if gm==1 and mi:codes.append('sampled_gas_metal_overlap')
                elif mi:codes.append('minus_inside_metal_gas_normal_unconfirmed')
                if gm!=1:codes.append('minus_not_confirmed_inside_gas')
                if gp==1:codes.append('plus_still_inside_gas')
                if ma or pa or gm==2 or gp==2:codes.append('containment_ambiguous')
                if row['cap_tag']:
                    if pi:codes.append('cap_plus_inside_metal')
                elif not pi:codes.append('wall_plus_not_confirmed_inside_metal')
                if not codes:codes=['sample_consistent_with_declared_cap' if row['cap_tag'] else 'sample_consistent_with_wall_partition']
                valid &= codes==row['classifications'];counts.update(codes);counts['gas_face_offset_samples']+=1
        expected=3*sum(g['triangles'] for g in d['gas_objects'])
        allparts=(len(d['all_physical_part_coverage'])==len(d['solid_objects']) and all(p['tested_against_all_other_parts']==len(d['solid_objects'])-1 for p in d['all_physical_part_coverage']))
        passed=valid and dict(counts)==d['gas_normal_offset_counts'] and rows==expected and allparts and sha(raw)==d['raw_sample_sha256']
        results.append({'id':d['id'],'raw_rows':rows,'expected_all_face_offset_rows':expected,'all_part_coverage':allparts,
            'aggregation_matches':dict(counts)==d['gas_normal_offset_counts'],'numerical':'PASS' if passed else 'FAIL',
            'raw_sha256':sha(raw),'report_sha256':sha(path)})
    report={'execution':'COMPLETED' if results else 'PENDING','numerical':'PASS' if results and all(r['numerical']=='PASS' for r in results) else ('FAIL' if results else 'NOT_ASSESSED'),
        'model_applicability':'APPLICABLE','experimental_validation':'NOT_APPLICABLE','cases':results,'checker_sha256':sha(__file__),
        'scope':'Raw hash, every face/offset uniqueness/coverage and aggregation only. No independent ray-cast recomputation, global overlap/complement/contact PASS or measured physical validation.'}
    (base/'region_sampling_raw_replay.json').write_text(json.dumps(report,indent=2)+'\n');print(engine,report['execution'],report['numerical'],len(results))
