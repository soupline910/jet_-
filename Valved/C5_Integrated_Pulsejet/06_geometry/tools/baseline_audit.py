"""Fresh saved-original audit; never writes the original .blend.

Run Blender -b --python baseline_audit.py -- ENGINE OUTPUT
Source 1 Blender coordinate unit = 1 mm; copied export numeric coordinates = m.
"""
import sys,json,hashlib,math
from pathlib import Path
import bpy,bmesh
from mathutils import Vector

repo=Path(__file__).resolve().parents[4]
engine,out=sys.argv[sys.argv.index('--')+1:]
out=Path(out);out.mkdir(parents=True,exist_ok=True)
source=repo/engine/({'Valveless':'01_valveless_concept.blend','Valved':'02_valved_concept.blend'}[engine])
source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
s=bpy.context.scene
assert math.isclose(s.unit_settings.scale_length,.001,rel_tol=1e-6),s.unit_settings.scale_length
inventory=[];copied=[]
for o in sorted(s.objects,key=lambda o:o.name):
 if o.type!='MESH':continue
 bm=bmesh.new();bm.from_mesh(o.data)
 bm.verts.ensure_lookup_table();bm.edges.ensure_lookup_table()
 nonman=sum(not e.is_manifold for e in bm.edges);boundary=sum(e.is_boundary for e in bm.edges)
 bm.free();o.data.calc_loop_triangles()
 points=[o.matrix_world@v.co for v in o.data.vertices]
 lo=[min(p[i] for p in points) for i in range(3)];hi=[max(p[i] for p in points) for i in range(3)]
 row={'name':o.name,'vertices':len(o.data.vertices),'triangles':len(o.data.loop_triangles),'boundary_edges':boundary,'nonmanifold_edges':nonman,'source_bounds_mm':{'min':lo,'max':hi,'size':[hi[i]-lo[i] for i in range(3)]},'collections':[c.name for c in o.users_collection],'excluded_comparison_frame':bool(o.get('excluded_from_engine_envelope')),'source_is_saved_display_cutaway':('cutaway' in o.name or 'transition' in o.name.lower())}
 inventory.append(row)
 if not o.get('excluded_from_engine_envelope'):
  copied.append({'name':o.name,'vertices_m':[[v*.001 for v in p] for p in points],'faces':[list(p.vertices) for p in o.data.polygons],'triangles':[list(t.vertices) for t in o.data.loop_triangles],'color':list(o.data.materials[0].diffuse_color) if o.data.materials else [.4,.4,.4,1]})
source_scene={'scale_length':s.unit_settings.scale_length,'system':s.unit_settings.system,'length_unit':s.unit_settings.length_unit,'scope':s.get('scope')}
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene;s.unit_settings.system='METRIC';s.unit_settings.scale_length=1;s.unit_settings.length_unit='MILLIMETERS'
for row in copied:
 m=bpy.data.meshes.new(row['name']+'_SI_copy');m.from_pydata(row['vertices_m'],[],row['faces']);m.update()
 o=bpy.data.objects.new(row['name'],m);s.collection.objects.link(o);o['model_role']='baseline_saved_display_geometry';o['source_units_conversion']='source coordinate*0.001 = m';o['not_physical_full360']=True
 mat=bpy.data.materials.new(row['name']+'_material');mat.diffuse_color=row['color'];m.materials.append(mat)
 o.select_set(True)
bpy.context.view_layer.objects.active=o
glb=out/(engine.lower()+'_saved_original_display.glb')
bpy.ops.export_scene.gltf(filepath=str(glb),check_existing=False,export_format='GLB',use_selection=True,export_extras=True,export_cameras=False,export_lights=False,export_texcoords=False,export_animations=False,export_skins=False,export_morph=False,will_save_settings=False)
report={'engine':engine,'original_blend':str(source.relative_to(repo)),'original_sha256_before':source_hash,'original_sha256_after':hashlib.sha256(source.read_bytes()).hexdigest(),'reopened_in_fresh_blender_process':True,'blender_version':bpy.app.version_string,'source_scene':source_scene,'source_coordinate_to_m':.001,'export_numeric_coordinates':'m','source_saved_mesh_inventory':inventory,'exported_mesh_count':len(copied),'hidden_comparison_frame_exported':False,'source_is_educational_display_geometry':True,'physical_fluid_domain_from_original':'NOT defined; half shells, bore steps and symbolic cassette are preserved, not filled or treated as physical walls','baseline_glb':glb.name,'glb_sha256':hashlib.sha256(glb.read_bytes()).hexdigest()}
assert report['original_sha256_before']==report['original_sha256_after']
(out/'saved_original_audit.json').write_text(json.dumps(report,indent=2)+'\n')
(out/'saved_original_meshes_m.json').write_text(json.dumps({'source_sha256':source_hash,'coordinate_units':'m','meshes':copied},separators=(',',':'))+'\n')
print('SAVED_ORIGINAL_AUDIT',engine,len(copied),source_hash)
