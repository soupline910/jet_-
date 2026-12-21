#!/usr/bin/env python3
"""Summarize F's saved-mesh/GLB audits without importing E's generator."""
import hashlib
import json
from pathlib import Path

here=Path(__file__).resolve().parent
core=here.parent
scratch=Path('/workspace/work/c5/f')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
shared=sha(core/'shared/parameters.json')
rows=[]
for variant in ('minimal_change','performance_candidate'):
    for role,scene_role in [('physical_full360','physical_full360'),('presentation_cutaway','presentation_cutaway_only'),('fluid_full_annulus','fluid_full360')]:
        stem=f'{variant}_{role}'
        dump=scratch/f'{stem}_final_dump.json'
        d=json.loads(dump.read_text())
        a=json.loads((here/f'{stem}_export_audit.json').read_text())
        blend=core/'06_geometry/candidate'/variant/f'{stem}.blend'
        glb=blend.with_suffix('.glb')
        physical=[o for o in d['objects'] if o['role'] in ('physical','fluid')]
        checks={'current_blend_matches_readonly_extraction':sha(blend)==d['sha256_before']==d['sha256_after'],
                'current_glb_matches_binary_reader':sha(glb)==a['glb_sha256'],
                'current_dump_matches_binary_audit':sha(dump)==a['blend_dump_sha256'],
                'shared_version':d['scene_properties'].get('parameters_sha256')==shared,
                'scene_role':d['scene_properties'].get('model_role')==scene_role,
                'mesh_edge_incidence_closed':all(o['nonmanifold_edge_count']==0 for o in physical),
                'net_signed_volume_positive':all(o['signed_volume_m3']>0 for o in physical),
                'units_one_native_unit_one_metre':d['unit_scale_m']==1.,
                'GLB_membership_and_vertices':a['status']=='PASS'}
        rows.append({'variant':variant,'role':role,'source_blend':str(blend),'source_glb':str(glb),
                     'blend_sha256':sha(blend),'glb_sha256':sha(glb),'mesh_count':len(d['objects']),
                     'names':[o['name'] for o in d['objects']],
                     'net_signed_volumes_m3':{o['name']:o['signed_volume_m3'] for o in physical},
                     'nonmanifold_edge_count':sum(o['nonmanifold_edge_count'] for o in physical),
                     'max_vertex_error_m':max(o['max_bidirectional_vertex_error_m'] for o in a['objects']),
                     'bbox_gltf_yup':a['physical_bbox_gltf_yup'],'checks':checks,
                     'status':'PASS' if all(checks.values()) else 'FAIL'})
contracts=[]
for variant,short in [('minimal_change','minimal'),('performance_candidate','performance')]:
    blend=core/'06_geometry/candidate'/variant/f'{variant}_physical_full360.blend'
    c=json.loads((here/f'{short}_geometry_contract.json').read_text())
    r=json.loads((here/f'{short}_rotor_clearance_screen.json').read_text())
    interior=sum(x['blade_vertices_inside_wall_confirmed_three_rays']+x['wall_vertices_inside_rotor_confirmed_three_rays'] for x in r['rows'])
    surface=sum(x['triangle_surface_intersection_pairs'] for x in r['rows'])
    hashes_match=c['source_sha256']==r['source_sha256']==sha(blend)
    contracts.append({'variant':variant,'current_blend_hash_matches_both_audits':hashes_match,
                      'dimension_and_specified_port_status':c['status'],'specified_ports_checked':c['specified_ports_checked'],
                      'port_probe_failures':c['port_probe_failures'],'rotor_stator_pairs':len(r['rows']),
                      'any_surface_intersections':r['any_surface_intersections'],
                      'triangle_surface_intersection_pairs':surface,'confirmed_interior_vertices_both_directions':interior,
                      'raw_clearance_audit':f'{short}_rotor_clearance_screen.json',
                      'status':'PASS' if hashes_match and c['status']=='PASS' and r['rows'] and not r['any_surface_intersections'] and surface==0 and interior==0 else 'FAIL'})
baseline=core.parent/'C3_Simulation/01_geometry/corrected_variant/C3_local_fuel_clearance.blend'
oldsha='bdf6aa250309b77f3f68e3e2fbf6dc84f057f31976bced4c83e860defb4cb900'
out={'shared_sha256':shared,'method':'F read-only Blender extraction, independently parsed GLB buffers/transforms, saved triangle BVH and frozen parameter contract; no E generator import',
     'exports':rows,'physical_contracts':contracts,
     'baseline_source_preserved':sha(baseline)==oldsha,'baseline_source_sha256':sha(baseline),
     'status':'PASS' if all(r['status']=='PASS' for r in rows+contracts) and sha(baseline)==oldsha else 'FAIL',
     'limits':['Edge-incidence closure/net volume do not prove absence of every self-intersection, valid meshing or physical wall conditions.',
               'Cutaway is display only even where capped mesh objects are closed. Only full360 physical/fluid roles may be considered as candidate physical domains.',
               'Fluid core excludes upstream rotor passages and downstream turbine/nozzle volume. Minimal hot shaft-bore cavity is a separate second fluid domain.',
               'Mathematical inlet/outlet/seal/support caps are not metal walls or validated seals. Shaft support, hot running clearance, leakage and windage remain unresolved.',
               'No aerodynamic NGV/turbine row, calibrated injector, manifold/pump or manufacturing/mechanical approval is supplied by this geometry audit.']}
(here/'geometry_snapshot_summary.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'status':out['status'],'exports':[(r['variant'],r['role'],r['mesh_count'],r['status']) for r in rows],'contracts':contracts},ensure_ascii=False))
