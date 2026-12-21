"""Intersect each saved physical part with display halfspace using manifold3d."""
import sys,json,hashlib
from pathlib import Path
try:import manifold3d as md
except ImportError:sys.path.insert(0,'/workspace/work/c5/e/deps');import manifold3d as md
from solid_boolean import make
p=json.loads(Path(sys.argv[1]).read_text());L=p['length_m'];clip=md.Manifold.cube((L*8,L*8,L*8),True).translate((L/2,L*4,0));rows=[];deleted=[]
for row in p['metal']:
    solid=make(row)^clip
    if solid.volume()<=L**3*1e-14:deleted.append(row['name']);continue
    assert solid.status()==md.Error.NoError,row['name'];m=solid.to_mesh64()
    rows.append({'name':row['name'],'vertices_m':m.vert_properties[:,:3].tolist(),'triangles':m.tri_verts.tolist(),'volume_m3':solid.volume()})
Path(sys.argv[2]).write_text(json.dumps({'parts':rows,'audit':{'backend':'manifold3d3.5.1','display_operation':'physical solid INTERSECT Y>=0','parameters_sha256':p['parameters_sha256'],'input_parts':len(p['metal']),'remaining_parts':len(rows),'deleted_negative_half_parts':deleted}},separators=(',',':'))+'\n')
