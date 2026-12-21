#!/usr/bin/env python3
"""F comparison of retained R1.2 evidence with actual R1.3 artifacts."""
import hashlib
import gzip
import json
from pathlib import Path

here=Path(__file__).resolve().parent;core=here.parent
old=here/'prior_revisions/C5-R1.2';scratch=Path('/workspace/work/c5/f')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(gzip.decompress(Path(p).read_bytes()) if str(p).endswith('.gz') else Path(p).read_text())
o=load(core/'00_audit/parameters_C5_R1_2_historical.json');n=load(core/'shared/parameters.json')
old_manifest=load(old/'verification_manifest.json')
checks={'historical_parameters_match_F_retained_sha':sha(core/'00_audit/parameters_C5_R1_2_historical.json')==old_manifest['shared_sha256'],
        'all_numerical_variants_unchanged':o['variants']==n['variants'],
        'all_geometry_variants_unchanged':o['geometry']['variants']==n['geometry']['variants'],
        'existing_common_CFD_values_unchanged':all(n['system']['cold_CFD_common_comparison'][k]==v for k,v in o['system']['cold_CFD_common_comparison'].items()),
        'new_pressure_amplitude_matches_prior_actual_case_assumption':n['system']['cold_CFD_common_comparison']['inlet_total_pressure_amplitude_fraction']==load(old/'cfd_contract_audit.json')['cases'][0]['actual_saved_input_contract']['pressure_amplitude_fraction_case_assumption']}
os=load(old/'system_replay.json');ns=load(here/'system_replay.json')
checks['F_independent_nominal_point_values_unchanged']=[r['independent'] for r in os['cases']]==[r['independent'] for r in ns['cases']]
checks['F_local_root_values_and_strict_failures_unchanged']=[r['local_independent_root'] for r in os['cases']]==[r['local_independent_root'] for r in ns['cases']]
checks['F_sensitivity_checks_unchanged']=os['sensitivity_replay']==ns['sensitivity_replay']
oc=load(old/'component_replay.json');nc=load(here/'component_replay.json')
checks['component_numeric_CSV_bytes_unchanged']=oc['sweep']['source_sha256']==nc['sweep']['source_sha256']
ocfd=load(old/'cfd_replay.json');ncfd=load(here/'cfd_replay.json')
oldcases={Path(r['case']).parts[-2:]:r for r in ocfd['cases']};fieldrows=[]
for r in ncfd['cases']:
    key=Path(r['case']).parts[-2:];p=oldcases[key]
    fields={q['time']:q['source_sha256'] for q in r['snapshots']};prior={q['time']:q['source_sha256'] for q in p['snapshots']}
    stored={q['time']:q['storage'] for q in r['snapshots']};prior_stored={q['time']:q['storage'] for q in p['snapshots']}
    fieldrows.append({'variant':key[0],'grid':key[1],'last_written_times_equal':r['raw_times']==p['raw_times'],
                      'all_F_replayed_snapshot_field_and_mesh_bytes_equal':fields==prior,
                      'independent_stored_mass_energy_equal':stored==prior_stored,
                      'numerical_status_unchanged':r['numerical_status']==p['numerical_status']})
checks['all_nine_raw_replay_snapshot_and_storage_results_unchanged']=len(fieldrows)==9 and all(all(v for k,v in r.items() if k not in ('variant','grid')) for r in fieldrows)
meshrows=[]
for variant in ('minimal_change','performance_candidate'):
    for role in ('physical_full360','presentation_cutaway','fluid_full_annulus'):
        stem=f'{variant}_{role}';a=load(old/'raw_mesh_dumps'/f'{stem}_final_dump.json.gz');b=load(scratch/f'{stem}_final_dump.json')
        keys=('name','role','vertices_world_mm','polygon_count','triangle_count','nonmanifold_edge_count','signed_volume_m3')
        meshrows.append({'variant':variant,'role':role,'same_unit_scale':a['unit_scale_m']==b['unit_scale_m'],
                         'same_vertex_arrays_mesh_counts_closure_and_volume':[{k:r[k] for k in keys} for r in a['objects']]==[{k:r[k] for k in keys} for r in b['objects']],
                         'prior_blend_sha256':a['sha256_before'],'current_blend_sha256':b['sha256_before']})
checks['all_six_F_saved_geometry_numeric_summaries_unchanged']=all(r['same_unit_scale'] and r['same_vertex_arrays_mesh_counts_closure_and_volume'] for r in meshrows)
out={'schema':'c5.independent_revision_invariance.v1','prior_revision':'C5-R1.2','current_revision':n['revision'],
     'prior_shared_sha256':old_manifest['shared_sha256'],'current_shared_sha256':sha(core/'shared/parameters.json'),
     'method':'Actual historical JSON checked against F prior hash; independent saved numerical/field SHA/vertex-array artifacts compared without primary design imports',
     'checks':checks,'raw_CFD_comparisons':fieldrows,'saved_geometry_comparisons':meshrows,
     'status':'PASS' if all(checks.values()) else 'FAIL',
     'limits':['F raw CFD comparison covers its retained last-three written snapshots (or available fewer), not all transient solver steps.',
               'F retained mesh dumps contain actual vertex arrays/counts/closure/net-volume, not face connectivity arrays; unchanged topology byte arrays are separately claimed by E and not independently reconstructed from the old BLEND by this comparison.',
               'Metadata and hashes are expected to change. Numeric invariance is not physical validation and does not remove coordinate/CFD/model-sufficiency failures.']}
(here/'R1_2_to_R1_3_independent_invariance.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({'status':out['status'],'checks':checks}))
