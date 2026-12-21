#!/usr/bin/env python3
"""Freeze bounded full-Pulse-assembly sampling before any sample results."""
import json
from pathlib import Path
from independent_glb import sha

ROOT=Path(__file__).resolve().parents[3]
cases=[]
for engine in ['Valveless','Valved']:
    base=ROOT/engine/'C6_Verification/geometry';inv=json.loads((base/'model_inventory.json').read_text())
    local=[]
    for physical in inv['models']:
        if physical['scope']!='C5_P5_candidate' or physical['role']!='physical':continue
        gas=next(g for g in inv['models'] if g['role']=='fluid' and g['variant']==physical['variant'] and g['state']==physical['state'])
        case={'id':engine+'_'+physical['variant']+'_'+physical['state'],'engine':engine,
            'physical_readback':physical['run_directory']+'/fresh_blend.json','gas_readback':gas['run_directory']+'/fresh_blend.json',
            'physical_source_sha256':physical['blend_hash_actual'],'gas_source_sha256':gas['blend_hash_actual'],
            'output_directory':str((base/'region_sampling'/(physical['variant']+'_'+physical['state'])).relative_to(ROOT))}
        local.append(case);cases.append(case)
    declaration={'schema':'C6_normal_offset_sampling_v1','declared_before_sample_results':True,
        'source':'Previously fresh-evaluated world triangles; binary/hash membership verified again before BVH construction',
        'length_unit':'m','normal_offsets_m':[.5e-6,2e-6,10e-6],'ray_origin_shift_m':1e-6,'near_surface_ambiguous_distance_m':2e-7,
        'float32_BVH_precision_scope':'1um ray advance avoids returning the same float32 face near x=1.4m; it is<1% of0.152mm reed. Submicrometre gaps/tangencies remain unresolved, not removed.',
        'directions_before_normalization':[[1,.371,.527],[.217,1,.613],[.419,.287,1]],'max_ray_intersections':256,
        'containment':'All3 deterministic ray parities must agree; any boundary-near sample/ray cap/disagreement is AMBIGUOUS, no majority PASS',
        'gas_surface_sampling':'Every gas triangle centroid at each ±normal offset, across ALL physical parts; mouth caps identified from explicit source boundary interface coordinates, not visibility',
        'solid_overlap_sampling':'Every physical triangle centroid at each inward offset, checked against every other physical part; own-volume containment corroborated if another part contains the sample',
        'raw_output':'All gas-face/offset classes in gzipped JSONL with face IDs and inside/ambiguous part indices; all physical face coverage and positive/ambiguous findings retained',
        'numerical_PASS_for_global_overlap_or_complement':False,
        'limitations':['Finite centroid normal offsets do not bound subface sliver overlaps, minimum gap, tangential contact or all volumetric pockets/leaks',
            'Positive point containment is a sampled geometric finding, not a validated contact/FSI law','No geometry healing, deletion, union or replacement is performed'],
        'resource_estimate':{'incremental_RAM_bytes':536870912,'output_peak_bytes':104857600,'deadline_s':300},'cases':local}
    dest=base/'region_sampling_predeclared.json'
    if dest.exists() and json.loads(dest.read_text())!=declaration:raise RuntimeError('Refusing to replace declaration')
    dest.write_text(json.dumps(declaration,ensure_ascii=False,indent=2)+'\n')
manifest={'cases':cases,'declarations':[{'path':e+'/C6_Verification/geometry/region_sampling_predeclared.json','sha256':sha(ROOT/e/'C6_Verification/geometry/region_sampling_predeclared.json')} for e in ['Valveless','Valved']]}
dest=ROOT/'Turbojet/C6_Verification/geometry/region_sampling_jobs.json';dest.write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'cases':len(cases),'manifest':str(dest)}))
