"""Render only reopened saved SI meshes, without modifying saved BLEND files."""
import sys,argparse,json,hashlib
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from import_scene import camera

p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--only',help='Optional exact BLEND stem for a presentation preview');a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);root=Path(a.root);records=[]
for source in sorted((root/'candidate').rglob('*.blend')):
 if source.name.endswith('.blend1'):continue
 if a.only and source.stem!=a.only:continue
 if '_closed_' in source.name and '_physical_' not in source.name:continue
 sha=hashlib.sha256(source.read_bytes()).hexdigest();bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False);s=bpy.context.scene;objs=[o for o in s.objects if o.type=='MESH'];camera(objs,s['engine_kind']);s.render.resolution_x=1600;s.render.resolution_y=900;s.eevee.taa_render_samples=16;s.view_settings.view_transform='AgX';s.view_settings.exposure=-.5
 s.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.35,.40,.43,1);s.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.35
 for light in [o for o in s.objects if o.type=='LIGHT']:light.data.energy=35 if light.name=='KEY' else 20
 out=root/'images'/(source.stem+'.png');s.render.filepath=str(out);bpy.ops.render.render(write_still=True);records.append({'source':str(source.relative_to(root)),'source_sha256':sha,'image':str(out.relative_to(root)),'saved_original_unchanged':sha==hashlib.sha256(source.read_bytes()).hexdigest()})
 if s['engine_kind']=='valved' and s['variant']=='acoustic_layout' and s['reed_state']=='lifted' and s['model_role']=='physical_full360':
  for o in objs:o.hide_render=o.get('assembly_stage') in ['shell','fuelcap']
  target=Vector((.095,0,.184));cam=s.camera;cam.location=target+Vector((.13,-.10,.08));cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=.210
  out=root/'images/reed_lifted_hardware_detail.png';s.render.filepath=str(out);bpy.ops.render.render(write_still=True);records.append({'source':str(source.relative_to(root)),'source_sha256':sha,'image':str(out.relative_to(root)),'hardware_only_display':'Shell hidden to inspect prescribed first-mode reeds, clamps and stops. Not a fabrication assembly or FSI state.','saved_original_unchanged':sha==hashlib.sha256(source.read_bytes()).hexdigest()})
 if s['model_role']=='presentation_cutaway':
  for o in objs:
   stage=o.get('assembly_stage');o.location.x+={'reed':.035,'clamp':.065,'stop':.10,'fuelcap':0}.get(stage,0)
   if stage=='fuelcap':o.location.z+=.060
  camera(objs,s['engine_kind'],True);out=root/'images'/(source.stem.replace('presentation_cutaway','exploded_display')+'.png');s.render.filepath=str(out);bpy.ops.render.render(write_still=True);records.append({'source':str(source.relative_to(root)),'source_sha256':sha,'image':str(out.relative_to(root)),'display_only_explosion':True,'saved_original_unchanged':sha==hashlib.sha256(source.read_bytes()).hexdigest()})
if not a.only:(root/'qa/saved_model_render_audit.json').write_text(json.dumps({'saved_mesh_sources':records,'all_sources_unchanged':all(r['saved_original_unchanged'] for r in records),'presentation_render_settings':'AgX, exposure-0.5, 16samples, neutral world0.35strength, KEY35W/FILL20W; saved scenes untouched'},indent=2)+'\n')
print('SAVED_MODELS_RENDERED',len(records))
