"""Trim actual blade solids to a normal-clearance shroud envelope."""
import json,sys
from pathlib import Path
try:import manifold3d as md
except ImportError:sys.path.insert(0,'/workspace/work/c5/e/deps');import manifold3d as md
from solid_boolean import make
p=json.loads(Path(sys.argv[1]).read_text());envelope=make(p['clearance_envelope']);rows=[];changes=[]
for row in p['blades']:
    original=make(row);trimmed=original^envelope
    assert trimmed.status()==md.Error.NoError and trimmed.volume()>0,row['name']
    dat=trimmed.to_mesh64();rows.append({'name':row['name'],'vertices_m':dat.vert_properties[:,:3].tolist(),'triangles':dat.tri_verts.tolist()})
    changes.append({'name':row['name'],'before_m3':original.volume(),'after_m3':trimmed.volume(),'removed_m3':original.volume()-trimmed.volume()})
Path(sys.argv[2]).write_text(json.dumps({'parts':rows,'audit':{'parameters_sha256':p['parameters_sha256'],'normal_gap_target_m':p['normal_gap_target_m'],'facet_margin_m':p['facet_margin_m'],'method':'Blade solid INTERSECT inward normal offset of actual shroud+front-diffuser profile; explicit N-facet sagitta margin','changes':changes}},separators=(',',':'))+'\n')
