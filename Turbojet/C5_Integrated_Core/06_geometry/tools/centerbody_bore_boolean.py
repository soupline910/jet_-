"""Stationary blind bore and its real air cavity, derived from frozen shaft/gap."""
import json,sys
from pathlib import Path
try:import manifold3d as md
except ImportError:sys.path.insert(0,'/workspace/work/c5/e/deps');import manifold3d as md
from solid_boolean import make
p=json.loads(Path(sys.argv[1]).read_text());body=make(p['centerbody']);shaft=make(p['shaft']);bore=make(p['bore']);result=body-bore;air=(bore^body)-shaft
assert result.status()==air.status()==md.Error.NoError and result.volume()>0 and air.volume()>0
out={}
for key,solid in [('body',result),('air_cavity',air)]:
 m=solid.to_mesh64();out[key]={'vertices_m':m.vert_properties[:,:3].tolist(),'triangles':m.tri_verts.tolist(),'volume_m3':solid.volume()}
out['audit']={'parameters_sha256':p['parameters_sha256'],'derived_dimensions':p['derived_dimensions'],'rule':'r_bore=shared shaft.radius+shared compressor.tip_clearance; x0=shared turbine_interface.x1; x1=shared shaft.x1+same gap, ONLY when x0<shaft.x1','clearance_status':'Conditional nominal assembly placeholder; NOT validated hot-shaft clearance','air_scope':'Actual blind bore minus actual rotating shaft. Separate hot cavity domain outside C core CFD, capped upstream annular support/seal interface is computational only.','remaining_shaft_body_intersection_volume_m3':(result^shaft).volume(),'body_volume_before_m3':body.volume(),'body_volume_after_m3':result.volume(),'air_volume_m3':air.volume()}
Path(sys.argv[2]).write_text(json.dumps(out,separators=(',',':'))+'\n')
