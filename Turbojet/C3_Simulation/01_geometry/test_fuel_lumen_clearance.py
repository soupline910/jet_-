"""Independent saved-file regression check for local fuel-lumen clearance only."""
import argparse,hashlib,json,sys
from pathlib import Path
import bpy,bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

parser=argparse.ArgumentParser()
parser.add_argument('--blend',required=True)
parser.add_argument('--out',required=True)
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
source=Path(args.blend).resolve()
before=hashlib.sha256(source.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(source))
bpy.context.view_layer.update()
fuel='Fuel_connected_manifold_branches_and_inlet'
shroud='Radial_diffuser_return_path_outer'
trees={}
for name in [fuel,shroud]:
 o=bpy.data.objects[name]
 trees[name]=BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[list(p.vertices) for p in o.data.polygons])

def parity(name,point):
 result=[]
 for vector in [(1,.373,.217),(.183,1,.419),(.387,.271,1)]:
  direction=Vector(vector).normalized();origin=Vector(point);hits=0
  for _ in range(200):
   hit,normal,index,distance=trees[name].ray_cast(origin,direction,10000)
   if hit is None:break
   hits+=1;origin=hit+direction*.001
  result.append({'direction':vector,'intersections':hits,'inside':bool(hits%2)})
 return result

def hits(name,start,end):
 start,end=Vector(start),Vector(end);length=(end-start).length
 direction=(end-start).normalized();travel=0.;result=[]
 for _ in range(200):
  if travel>=length:break
  hit,normal,index,distance=trees[name].ray_cast(start+direction*travel,direction,length-travel)
  if hit is None:break
  travel=(hit-start).dot(direction)
  result.append({'xyz_mm':list(hit),'distance_mm':travel})
  travel+=.001
 return result

points=[]
for z in [174.8,175,175.2]:
 point=(214,.5,z)
 readings={name:parity(name,point) for name in [fuel,shroud]}
 points.append({'point_mm':point,'readings':readings,
  'fuel_lumen_clear':all(not r['inside'] for values in readings.values() for r in values)})
segments={name:hits(name,(214,.5,172),(214,.5,180)) for name in [fuel,shroud]}
wall_point=(214,2,190)
wall=parity(fuel,wall_point)
remaining_point=(214,4,175)
remaining=parity(shroud,remaining_point)
radial=hits(fuel,(214,.5,190),(224,.5,190))
bm=bmesh.new();bm.from_mesh(bpy.data.objects[shroud].data)
topology={'vertices':len(bm.verts),'polygons':len(bm.faces),
 'boundary_edges':sum(e.is_boundary for e in bm.edges),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges),
 'nonmanifold_vertices':sum(not v.is_manifold for v in bm.verts)}
bm.free()
checks={
 'three_lumen_points_clear_of_fuel_and_shroud':all(p['fuel_lumen_clear'] for p in points),
 'off_seam_feed_segment_no_shroud_intersections':not segments[shroud],
 'off_seam_feed_segment_no_fuel_wall_intersections':not segments[fuel],
 'fuel_pipe_wall_retained_away_from_repair':all(r['inside'] for r in wall),
 'fuel_bore_and_outer_wall_retained_away_from_repair':len(radial)==2,
 'shroud_material_retained_beside_local_hole':all(r['inside'] for r in remaining),
 'shroud_closed_two_manifold':not topology['nonmanifold_edges'] and not topology['nonmanifold_vertices'],
 'input_file_unchanged':hashlib.sha256(source.read_bytes()).hexdigest()==before,
}
result={'scope':'Local C3 fuel clearance regression only; not whole-engine flow or fabrication verification',
 'blend':str(source),'blend_sha256':before,'points':points,'segments':segments,
 'fuel_wall_point_mm':wall_point,'fuel_wall_parity':wall,'fuel_radial_wall_hits':radial,
 'remaining_shroud_point_mm':remaining_point,'remaining_shroud_parity':remaining,
 'shroud_topology':topology,'checks':checks,'pass':all(checks.values())}
dest=Path(args.out);dest.parent.mkdir(parents=True,exist_ok=True)
dest.write_text(json.dumps(result,ensure_ascii=False,indent=2))
print('LOCAL_FUEL_CLEARANCE_REGRESSION',json.dumps({'checks':checks,'pass':result['pass']}))
if not result['pass']:
 raise AssertionError('Local fuel-lumen clearance not satisfied; see '+str(dest))
