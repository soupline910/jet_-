"""Independent GLB accessor/membership/bounds/oriented triangle comparison."""
import sys,json,math,hashlib,argparse
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from glb_reader import GLB,bounds,close_bounds

def key(tri):
 # Preserve orientation while accepting cyclic start-index changes and float32.
 q=[tuple(round(v/1e-7) for v in p) for p in tri]
 return min(tuple(q[i:]+q[:i]) for i in range(3))
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);a=p.parse_args();root=Path(a.root);reports=[]
 for reopen in sorted((root/'candidate').rglob('*_reopen.json')):
  r=json.loads(reopen.read_bytes());glb=reopen.parent/r['glb'];g=GLB(glb);geometry=g.geometry();source=json.loads((reopen.parent/(glb.stem+'_source_triangles.json')).read_bytes());assert set(geometry)==set(source['triangles_blender_m']),('membership',glb)
  allpoints=[];checks=[]
  for name,d in geometry.items():
   actual=Counter(key(t) for t in d['triangles']);expected=Counter(key([[p[0],p[2],-p[1]] for p in t]) for t in source['triangles_blender_m'][name]);assert actual==expected,('oriented_triangles',glb,name,len(actual-expected),len(expected-actual))
   extras=g.nodes[d['index']].get('extras',{});assert extras['parameters_sha256']==r['parameters_sha256'];assert extras['model_role']==r['model_role'];assert extras['geometry_units']=='m';allpoints.extend(d['points']);checks.append({'name':name,'triangles':len(d['triangles']),'exact_membership':True,'oriented_triangle_comparison_pass':True,'export_extras':extras})
  b=bounds(allpoints);assert close_bounds(b,r['expected_bounds_gltf_m'],2e-7),(glb,b,r['expected_bounds_gltf_m'])
  report={'glb':glb.name,'glb_sha256':hashlib.sha256(glb.read_bytes()).hexdigest(),'parameters_sha256':r['parameters_sha256'],'model_role':r['model_role'],'variant':r['variant'],'reed_state':r['reed_state'],'self_contained_one_binary_buffer':True,'mesh_names_match_saved_blend':True,'all_oriented_triangle_coordinates_match':True,'triangle_coordinate_quantization_m':1e-7,'bounds_tolerance_m':2e-7,'actual_bounds_gltf_m':b,'mesh_count':len(checks),'meshes':checks,'pass':True}
  (reopen.parent/(glb.stem+'_glb_validation.json')).write_text(json.dumps(report,indent=2)+'\n');reports.append({k:report[k] for k in ['glb','glb_sha256','parameters_sha256','variant','reed_state','model_role','mesh_count','pass']})
 (root/'qa/export_validation_summary.json').write_text(json.dumps({'models':reports,'all_pass':all(r['pass'] for r in reports)},indent=2)+'\n');print('ALL_GLB_VALIDATED',len(reports))
if __name__=='__main__':main()
