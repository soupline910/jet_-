"""Remove frozen rotor clearance exclusion from stationary return-inner wall."""
import json,sys
from pathlib import Path
try:import manifold3d as md
except ImportError:sys.path.insert(0,'/workspace/work/c5/e/deps');import manifold3d as md
from solid_boolean import make
p=json.loads(Path(sys.argv[1]).read_text());original=make(p['stationary']);cut=make(p['clearance_exclusion']);trimmed=original-cut
assert trimmed.status()==md.Error.NoError and trimmed.volume()>0
m=trimmed.to_mesh64();Path(sys.argv[2]).write_text(json.dumps({'vertices_m':m.vert_properties[:,:3].tolist(),'triangles':m.tri_verts.tolist(),'audit':{'parameters_sha256':p['parameters_sha256'],'operation':'stationary return-inner wall minus frozen rotor-backplate clearance exclusion','before_volume_m3':original.volume(),'after_volume_m3':trimmed.volume(),'removed_volume_m3':original.volume()-trimmed.volume(),'remaining_exclusion_intersection_volume_m3':(trimmed^cut).volume(),'cavity_is_explicit_in_full_fluid':True}},separators=(',',':'))+'\n')
