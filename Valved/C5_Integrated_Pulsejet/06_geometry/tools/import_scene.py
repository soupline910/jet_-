"""Save a newly built SI physical/cutaway/gas payload as an editable Blender scene."""
import sys,json,math,argparse,hashlib
from pathlib import Path
import bpy,bmesh
from mathutils import Vector

def camera(objects,engine_kind,exploded=False):
 pts=[o.matrix_world@v.co for o in objects for v in o.data.vertices]
 lo=Vector([min(p[i] for p in pts) for i in range(3)]);hi=Vector([max(p[i] for p in pts) for i in range(3)]);center=(lo+hi)/2;L=(hi-lo).x
 if bpy.context.scene.camera:
  cam=bpy.context.scene.camera
 else:
  bpy.ops.object.camera_add();cam=bpy.context.object;cam.name='CAMERA_LOCAL_REVIEW';bpy.context.scene.camera=cam
 cam.location=center+Vector((-.12*L,-.8*L,.65*L));cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=max(L*1.12,.2);cam.data.clip_start=.001;cam.data.clip_end=10
 for area in bpy.context.screen.areas:
  if area.type=='VIEW_3D':area.spaces.active.region_3d.view_location=center;area.spaces.active.region_3d.view_distance=L*1.3
 return center,L

def main():
 p=argparse.ArgumentParser();p.add_argument('--payload',required=True);p.add_argument('--blend',required=True);p.add_argument('--render');a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
 payload=Path(a.payload);d=json.loads(payload.read_bytes());out=Path(a.blend)
 bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene;s.unit_settings.system='METRIC';s.unit_settings.scale_length=1;s.unit_settings.length_unit='MILLIMETERS'
 for k in ['parameters_sha256','revision','variant','engine_kind','reed_state','model_role','coordinate_units','scope']:s[k]=d[k]
 s['source_original_coordinate_transform']=d['source_original_coordinate_transform'];s['payload_sha256']=hashlib.sha256(payload.read_bytes()).hexdigest();s['boundary_interface_tags_json']=json.dumps(d['interface'])
 colors={'shell':(.38,.44,.49,1),'fuelcap':(.08,.62,.31,1),'reed':(.91,.65,.19,1),'clamp':(.20,.24,.27,1),'stop':(.12,.45,.63,1),'gas':(.07,.58,.76,1)};materials={}
 for stage,col in colors.items():
  m=bpy.data.materials.new(stage);m.diffuse_color=col;m.use_nodes=True;bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=col;bs.inputs['Metallic'].default_value=.7 if stage=='shell' else .3;bs.inputs['Roughness'].default_value=.34;materials[stage]=m
 c=bpy.data.collections.new(d['model_role']);s.collection.children.link(c);objects=[]
 for row in d['meshes']:
  m=bpy.data.meshes.new(row['name']+'_mesh');m.from_pydata(row['vertices_m'],[],row['triangles']);m.update();o=bpy.data.objects.new(row['name'],m);c.objects.link(o);m.materials.append(materials[row['stage']]);o['model_role']=row['role'];o['geometry_units']='m';o['assembly_stage']=row['stage'];o['parameters_sha256']=d['parameters_sha256'];o['reed_state']=d['reed_state'];o['source_mesh_volume_m3']=row['volume_m3'];o['boundary_interfaces_json']=json.dumps(d['interface']['mouths']);o['physical_scope']='Conditional CAD; no working engine validation'
  for k,v in row['extras'].items():o[k]=v
  for poly in m.polygons:poly.use_smooth=False
  objects.append(o)
 center,L=camera(objects,d['engine_kind'])
 s.render.engine='BLENDER_EEVEE_NEXT';s.render.resolution_x=1800;s.render.resolution_y=1000;s.render.resolution_percentage=100;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.render.film_transparent=False;s.world=bpy.data.worlds.new('Neutral_review_world');s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.82,.87,.89,1);s.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.65;s.view_settings.view_transform='Standard'
 for name,offset,energy,size in [('KEY',(-.2,-.5,.8),180,L*.7),('FILL',(.6,.5,.4),100,L*.6)]:
  bpy.ops.object.light_add(type='AREA',location=center+Vector(offset)*L);o=bpy.context.object;o.name=name;o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler();o.data.energy=energy;o.data.shape='DISK';o.data.size=size
 bpy.ops.object.select_all(action='DESELECT')
 for o in objects:o.select_set(True)
 bpy.context.view_layer.objects.active=objects[0]
 out.parent.mkdir(parents=True,exist_ok=True);bpy.ops.wm.save_as_mainfile(filepath=str(out))
 if a.render:s.render.filepath=str(Path(a.render));bpy.ops.render.render(write_still=True)
 print('C5_SI_BLEND_SAVED',out,len(objects))

if __name__=='__main__':main()
