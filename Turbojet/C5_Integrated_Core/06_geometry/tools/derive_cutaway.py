"""Read-only source full360 → separate robust display cutaway .blend."""
import sys,json,argparse,hashlib,subprocess,shutil
from pathlib import Path
import bpy
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from generate_geometry import ROOT,save
p=argparse.ArgumentParser();p.add_argument('--variant',required=True);a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
raw=(ROOT.parent/'shared/parameters.json').read_bytes();d=json.loads(raw);sha=hashlib.sha256(raw).hexdigest();out=ROOT/'candidate'/a.variant;full=out/(a.variant+'_physical_full360.blend');bpy.ops.wm.open_mainfile(filepath=str(full),load_ui=False)
parts=[o for o in bpy.context.scene.objects if o.type=='MESH'];records=[]
for o in parts:
    o.data.calc_loop_triangles();records.append({'name':o.name,'vertices_m':[list(o.matrix_world@v.co) for v in o.data.vertices],'triangles':[list(t.vertices) for t in o.data.loop_triangles]})
work=ROOT/'qa'/'boolean_work';work.mkdir(exist_ok=True);src=work/(a.variant+'_cut_input.json');dest=work/(a.variant+'_cut_output.json')
src.write_text(json.dumps({'parameters_sha256':sha,'length_m':d['geometry']['variants'][a.variant]['case']['x1_m'],'metal':records},separators=(',',':')))
x=subprocess.run([shutil.which('python'),str(Path(__file__).with_name('cutaway_boolean.py')),str(src),str(dest)],capture_output=True,text=True);(out/'cutaway_boolean_worker.log').write_text(x.stdout+x.stderr)
if x.returncode:raise RuntimeError(x.stderr)
res=json.loads(dest.read_text());rows={r['name']:r for r in res['parts']};selected=[]
for o in parts:
    if o.name not in rows:bpy.data.objects.remove(o,do_unlink=True);continue
    row=rows[o.name];dat=bpy.data.meshes.new(o.name+'_display_cutaway_mesh');dat.from_pydata(row['vertices_m'],[],row['triangles']);dat.update()
    for material in o.data.materials:dat.materials.append(material)
    o.data=dat;o.matrix_world=Matrix.Identity(4);o['cutaway_source']=full.name;selected.append(o)
save(out/(a.variant+'_presentation_cutaway.blend'),'presentation_cutaway_only',selected)
(out/'cutaway_build_audit.json').write_text(json.dumps(res['audit'],indent=2)+'\n');src.unlink();dest.unlink();print('C5_CUTAWAY_DERIVED',a.variant,len(selected))
