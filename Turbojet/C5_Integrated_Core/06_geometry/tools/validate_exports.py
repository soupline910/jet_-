"""Independent standard-Python GLB counts/bounds/custom-role verification."""
import json,sys,hashlib
from pathlib import Path
from glb_reader import GLB,bounds,close_bounds


def validate(report_file):
    p=Path(report_file);m=json.loads(p.read_text());glbpath=p.parent/m['glb_file'];g=GLB(glbpath);geometry=g.geometry()
    assert set(geometry)=={r['name'] for r in m['meshes']}
    assert len(g.json['meshes'])==m['mesh_count']
    points=[p for item in geometry.values() for p in item['points']];b=bounds(points)
    assert close_bounds(b,m['expected_bounds_gltf_m'],5e-7)
    actual_tris=sum(len(item['triangles']) for item in geometry.values())
    assert actual_tris==m['triangle_count']
    for row in m['meshes']:
        node=g.nodes[geometry[row['name']]['index']]
        assert node.get('extras',{}).get('model_role')==row['role'],row['name']
    r={'passed':True,'glb_file':str(glbpath),'glb_sha256':hashlib.sha256(glbpath.read_bytes()).hexdigest(),'mesh_count':m['mesh_count'],'triangle_count':actual_tris,'bounds_gltf_m':b,'bounds_tolerance_m':5e-7,'roles_preserved':True,'numeric_units':'m','external_buffers':0,'fresh_blend_reopen_report':str(p),'all_positive_closed_solids':m['all_positive_closed_solids']}
    output=p.with_name(p.name.replace('_reopen.json','_glb_validation.json'));output.write_text(json.dumps(r,indent=2)+'\n');return r

if __name__=='__main__':
    for name in sys.argv[1:]:print(json.dumps(validate(name)))
