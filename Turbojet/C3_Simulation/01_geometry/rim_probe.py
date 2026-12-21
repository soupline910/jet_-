import bpy,bmesh,json,argparse,sys
from mathutils import Vector
from pathlib import Path
parser=argparse.ArgumentParser()
parser.add_argument('--blend',required=True)
parser.add_argument('--out',required=True)
options=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
bpy.ops.wm.open_mainfile(filepath=str(Path(options.blend).resolve()))
results={}
for name in ['Front_full_envelope_rim','Rear_full_envelope_rim']:
 o=bpy.data.objects[name]
 records=[]
 for tol in [1e-6,1e-5,1e-4,1e-3]:
  bm=bmesh.new();bm.from_mesh(o.data)
  grouped={}
  for v in bm.verts:grouped.setdefault(tuple(v.co),[]).append(v.index)
  duplicates=[(k,v) for k,v in grouped.items() if len(v)>1]
  bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=tol)
  records.append({'tol_mm':tol,'vertices':len(bm.verts),'boundary_edges':sum(e.is_boundary for e in bm.edges),'exact_duplicate_groups':duplicates,'boundary_coords':[[list(v.co) for v in e.verts] for e in bm.edges if e.is_boundary]})
  bm.free()
 results[name]=records
print(json.dumps(results,indent=2))
Path(options.out).write_text(json.dumps(results,indent=2))
