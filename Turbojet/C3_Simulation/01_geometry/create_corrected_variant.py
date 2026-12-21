"""Minimal derived C3 repair: one shroud Boolean, never overwrite input blend.

blender -b -t 2 --python-exit-code 1 --python create_corrected_variant.py --
  --blend original.blend --out corrected_variant
"""
import argparse,hashlib,json,sys
from pathlib import Path
import bpy

TARGET='Radial_diffuser_return_path_outer'
LABEL='C3 local fuel clearance repair ONLY; not whole-engine verification'
parser=argparse.ArgumentParser()
parser.add_argument('--blend',required=True)
parser.add_argument('--out',required=True)
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
source=Path(args.blend).resolve()
dest_arg=Path(args.out).resolve()
dest=dest_arg if dest_arg.suffix=='.blend' else dest_arg/'C3_local_fuel_clearance.blend'
if source==dest:
 raise ValueError('Output must be a derived file, never the input blend')
dest.parent.mkdir(parents=True,exist_ok=True)
def file_hash(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def object_fingerprint(o):
 payload={'type':o.type,'matrix_world':[list(row) for row in o.matrix_world]}
 if o.type=='MESH':
  me=o.data
  payload.update({'vertices':[list(v.co) for v in me.vertices],
   'edges':[list(e.vertices) for e in me.edges],
   'polygons':[list(p.vertices) for p in me.polygons],
   'polygon_material_indices':[p.material_index for p in me.polygons],
   'polygon_smooth':[p.use_smooth for p in me.polygons],
   'polygon_normals':[list(p.normal) for p in me.polygons],
   'vertex_normals':[list(v.normal) for v in me.vertices],
   'materials':[m.name if m else None for m in me.materials],
   'modifiers':[(m.name,m.type) for m in o.modifiers]})
 return hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def snapshot():return {o.name:object_fingerprint(o) for o in bpy.context.scene.objects}
source_before=file_hash(source)
bpy.ops.wm.open_mainfile(filepath=str(source))
bpy.context.view_layer.update()
before=snapshot()
original_selected=[o.name for o in bpy.context.selected_objects]
original_active=bpy.context.view_layer.objects.active.name if bpy.context.view_layer.objects.active else None
target=bpy.data.objects[TARGET]
before_counts={'vertices':len(target.data.vertices),'polygons':len(target.data.polygons)}

# Same 32-sided cutter dimensions as the existing outer-casing feed opening.
bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=3.2,depth=12,location=(214,0,179))
cutter=bpy.context.object
cutter.name='TEMP_C3_local_fuel_clearance_cutter'
bpy.context.view_layer.objects.active=target
modifier=target.modifiers.new('C3_local_feed_clearance_ONLY','BOOLEAN')
modifier.operation='DIFFERENCE';modifier.solver='EXACT';modifier.object=cutter
bpy.ops.object.modifier_apply(modifier=modifier.name)
bpy.data.objects.remove(cutter,do_unlink=True)
for o in bpy.context.scene.objects:o.select_set(o.name in original_selected)
bpy.context.view_layer.objects.active=bpy.data.objects.get(original_active) if original_active else None
bpy.context.scene['c3_local_repair_scope']=LABEL
bpy.context.view_layer.update()
after=snapshot()
changed=sorted(name for name in set(before)|set(after) if before.get(name)!=after.get(name))
if changed!=[TARGET]:raise AssertionError('Unexpected geometry/normal changes: '+repr(changed))
bpy.ops.wm.save_as_mainfile(filepath=str(dest),check_existing=False)

# Verify the artifact as saved, not merely the in-memory Boolean result.
bpy.ops.wm.open_mainfile(filepath=str(dest))
bpy.context.view_layer.update()
saved=snapshot()
saved_changed=sorted(name for name in set(before)|set(saved) if before.get(name)!=saved.get(name))
checks={
 'source_blend_unchanged':file_hash(source)==source_before,
 'only_target_geometry_and_normals_changed':changed==[TARGET] and saved_changed==[TARGET],
 'saved_matches_in_memory_geometry':saved==after,
 'object_names_and_count_unchanged':set(saved)==set(before),
 'scope_label_exact':bpy.context.scene.get('c3_local_repair_scope')==LABEL,
 'derived_file_distinct':dest!=source and file_hash(dest)!=source_before,
}
target=bpy.data.objects[TARGET]
result={'scope':LABEL,'software':bpy.app.version_string,
 'source_blend':str(source),'source_sha256_before':source_before,'source_sha256_after':file_hash(source),
 'derived_blend':str(dest),'derived_blend_sha256':file_hash(dest),
 'single_change':{'target':TARGET,'operation':'EXACT Boolean DIFFERENCE',
  'cutter':{'radius_mm':3.2,'axis_start_mm':[214,0,173],'axis_end_mm':[214,0,185],'vertices':32},
  'before_counts':before_counts,'after_counts':{'vertices':len(target.data.vertices),'polygons':len(target.data.polygons)},
  'other_geometry_or_normals_repaired':False},
 'before_fingerprints':before,'saved_fingerprints':saved,'changed_objects':saved_changed,
 'checks':checks,'pass':all(checks.values())}
(dest.parent/'variant_change_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print('C3_LOCAL_VARIANT_CHANGE_AUDIT',json.dumps({'checks':checks,'pass':result['pass'],'derived':str(dest)}))
if not result['pass']:raise AssertionError('Derived variant invariance checks failed')
