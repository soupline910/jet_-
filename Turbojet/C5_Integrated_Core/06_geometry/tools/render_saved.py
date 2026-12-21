"""Read-only saved-model renders in an independent Blender process."""
import sys,argparse,json
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from generate_geometry import camera,ROOT

p=argparse.ArgumentParser();p.add_argument('--variant',required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
for suffix,label in [('physical_full360','physical_full360'),('presentation_cutaway','cutaway'),('fluid_full_annulus','fluid_full_annulus')]:
    source=ROOT/'candidate'/a.variant/(a.variant+'_'+suffix+'.blend');bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    objects=[o for o in bpy.context.scene.objects if o.type=='MESH'];camera(objects)
    s=bpy.context.scene;s.render.filepath=str(ROOT/'images'/(a.variant+'_'+label+'.png'));bpy.ops.render.render(write_still=True)
    if suffix=='presentation_cutaway':
        for o in objects:
            stage=o.get('assembly_stage');o.location.x+={'case':0,'compressor':-.072,'diffuser':0,'combustor':.085,'fuel':.085,'hot_interface':.15,'exhaust':.20}.get(stage,0)
            if stage=='case':o.location.z+=.34
        camera(objects,True);s.render.filepath=str(ROOT/'images'/(a.variant+'_exploded.png'));bpy.ops.render.render(write_still=True)
print('C5_SAVED_MODELS_RENDERED',a.variant)
