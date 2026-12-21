"""Check audit artifact consistency; this does not validate engine performance."""
import argparse,hashlib,json,re,sys
from pathlib import Path
parser=argparse.ArgumentParser()
parser.add_argument('--blend',required=True,help='Unmodified original source blend')
parser.add_argument('--audit-dir',default=str(Path(__file__).resolve().parent))
args=parser.parse_args()
p=Path(args.audit_dir)
def read(name):return json.loads((p/name).read_text())
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
a=read('realmesh_audit.json');s=read('sections.json');f=read('turbojet_flow_audit_recheck.json')
change=read('corrected_variant/variant_change_audit.json')
red=read('corrected_variant/regression_original_expected_fail.json')
green=read('corrected_variant/regression_corrected_pass.json')
old17=read('corrected_variant/existing17_corrected.json')
variant=read('corrected_variant/mesh_audit/realmesh_audit.json')
expected='20171bf2b3982580f6c5fe375a4c48379092454b7496aa902ffa1aa78c0937fc'
checks={}
checks['source_hash']=digest(args.blend)==expected==a['source_blend_sha256_before']==a['source_blend_sha256_after']==f['source_blend_sha256']==change['source_sha256_before']==change['source_sha256_after']
meshes=[o for o in a['objects'] if o['type']=='MESH']
physical=[o for o in meshes if o['physical_concept_scope']]
checks['counts']=len(meshes)==65 and len(physical)==49 and len(a['objects'])==68
checks['raw_closed']=sum(o['evaluated_raw']['closed_two_manifold_topology'] for o in meshes)==63
checks['analysis_weld_closed']=all(o['welded_analysis_copy']['closed_two_manifold_topology'] for o in meshes)
checks['negative24']=sum(o['evaluated_raw']['signed_tetrahedral_volume_mm3']<0 for o in meshes)==24
checks['self_candidates_zero']=all(o['self_intersection_screen']['nonadjacent_triangle_overlap_candidates']==0 for o in meshes)
checks['cone_cap550']=s['550']['Exhaust_central_cone']['coplanar_triangles']==120
checks['no_centercone551']='Exhaust_central_cone' not in s['551'] and 'Common_shaft_LINKS_COMPRESSOR_TO_TURBINE' not in s['551']
checks['radius_agreement']=all(abs(r['probe_inner_error_mm'])<1e-5 for r in a['duct_radius_checks'])
checks['known_overlap_witnesses']=all(x['inside_both_by_all_three_directions'] for x in a['sample_material_overlap_witnesses'])
probe=a['fuel_lumen_obstruction_probe']
checks['original_fuel_lumen_intrusion']=all(x['outside_fuel_solid_all_three_directions'] and x['inside_return_shroud_all_three_directions'] for x in probe['samples'][:3])
checks['coplanar_ray_false_clearance']=len(probe['segments'][0]['return_shroud_hits'])==2 and not probe['segments'][1]['return_shroud_hits']
checks['existing17_original']=len(f['checks'])==17 and f['pass'] and all(x['pass'] for x in f['checks'].values())
checks['source_copies']=all(digest(p/'original_source'/name)==h for name,h in [('generate_concepts.py','fe0cc9c762a2fa815a8d6fca2de2c7c2056befeb8aaf947f7b76b6172e5dd64b'),('verify_turbojet_flow.py','432cbcba5af6ff1bff5cf4f67dd57a7dbe06badcc48ef49b18608b15be6b550a')])
checks['stl_counts']=sum('facet normal' in line for line in (p/'backplate_original_world_mm.stl').read_text().splitlines())==252 and sum('facet normal' in line for line in (p/'exhaust_duct_original_half_cutaway_world_mm.stl').read_text().splitlines())==484
checks['derived_file_hash']=digest(p/'corrected_variant/C3_local_fuel_clearance.blend')==change['derived_blend_sha256']==variant['source_blend_sha256_before']==variant['source_blend_sha256_after']==green['blend_sha256']==old17['source_blend_sha256']
checks['only_requested_variant_object_changed']=change['pass'] and change['changed_objects']==['Radial_diffuser_return_path_outer'] and all(change['checks'].values())
checks['new_regression_original_expected_failure']=not red['pass'] and [k for k,v in red['checks'].items() if not v]==['three_lumen_points_clear_of_fuel_and_shroud','off_seam_feed_segment_no_shroud_intersections']
checks['new_regression_corrected8']=green['pass'] and len(green['checks'])==8 and all(green['checks'].values())
checks['existing17_corrected']=old17['pass'] and len(old17['checks'])==17 and all(x['pass'] for x in old17['checks'].values())
checks['variant_retains24_inward_symbolic_blades']=sum(o['evaluated_raw']['signed_tetrahedral_volume_mm3']<0 for o in variant['objects'] if o['type']=='MESH')==24
checks['variant_scope_label']=variant['scene']['custom_properties'].get('c3_local_repair_scope')=='C3 local fuel clearance repair ONLY; not whole-engine verification'
links=[]
for name in ['report_KO.md','sources.md']:
 for target in re.findall(r'\]\(([^)]+)\)',(p/name).read_text()):
  if not target.startswith(('http://','https://')):
   links.append({'source':name,'target':target,'exists':(p/target.split('#')[0]).exists()})
checks['local_markdown_links']=all(x['exists'] for x in links)
checks['saved_mesh_read_log']='Read blend:' in (p/'blender_audit.log').read_text() and 'AUDIT_COMPLETE' in (p/'blender_audit.log').read_text()
result={'checks':checks,'all_pass':all(checks.values()),'links':links,
 'limit':'Audit bundle consistency and local fuel clearance only, not engine safety or performance.'}
(p/'bundle_verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps({'checks':checks,'all_pass':result['all_pass']},ensure_ascii=False,indent=2))
if not result['all_pass']:sys.exit(1)
