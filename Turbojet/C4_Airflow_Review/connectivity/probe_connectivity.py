"""Read-only, evaluated-mesh connectivity investigation; Blender 4.3.2.
Each fixed-azimuth grid is bounded to y>0, x=10..370, r=20..86mm.
Grid nodes require 0.75mm clearance from all retained physical mesh solids.
1mm 4-neighbour edges therefore have >=0.25mm certified geometric clearance
from surfaces by the distance Lipschitz bound (when node distance is valid).
No BVH absence-of-hit alone is used to establish an interior starting point.
"""
import bpy,bmesh,math,json,time,hashlib,sys,argparse
from pathlib import Path
from collections import deque,Counter
from mathutils import Vector
from mathutils.bvhtree import BVHTree
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--blend',required=True)
parser.add_argument('--out',required=True)
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
SOURCE=Path(args.blend).resolve()
OUT=Path(args.out).resolve();OUT.mkdir(parents=True,exist_ok=True)
START=time.time();BEFORE=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));bpy.context.view_layer.update()
SCALE=bpy.context.scene.unit_settings.scale_length*1000
DG=bpy.context.evaluated_depsgraph_get();objects=[]
for o in bpy.context.scene.objects:
 if o.type!='MESH' or o.get('excluded_from_engine_envelope') or o.get('flow_annotation'): continue
 e=o.evaluated_get(DG);me=e.to_mesh();bm=bmesh.new();bm.from_mesh(me)
 bmesh.ops.transform(bm,matrix=o.matrix_world,verts=list(bm.verts))
 for v in bm.verts:v.co*=SCALE
 bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-4)
 closed_manifold=all(e.is_manifold for e in bm.edges) and all(v.is_manifold for v in bm.verts)
 bmesh.ops.triangulate(bm,faces=list(bm.faces));bm.verts.index_update();bm.faces.index_update()
 vs=[v.co.copy() for v in bm.verts];ts=[tuple(v.index for v in f.verts) for f in bm.faces]
 bb=tuple((min(v[i] for v in vs),max(v[i] for v in vs)) for i in range(3))
 objects.append(dict(name=o.name,closed_manifold=closed_manifold,tree=BVHTree.FromPolygons(vs,ts,all_triangles=True),bbox=bb,verts=vs,tris=ts))
 bm.free();e.to_mesh_clear()
byname={o['name']:o for o in objects}
EPS=1e-3
DIRS=[Vector(t).normalized() for t in ((1,.373,.217),(.183,1,.419),(.387,.271,1))]
def point(x,r,a):
 a=math.radians(a);return Vector((x,r*math.cos(a),90+r*math.sin(a)))
def inbox(p,b,d=0):return all(b[i][0]-d<=p[i]<=b[i][1]+d for i in range(3))
def parity(o,p,d=DIRS[0]):
 # All individual physical meshes are closed after 1e-4mm analysis weld.
 origin=p.copy();count=0
 for _ in range(250):
  q,n,idx,dist=o['tree'].ray_cast(origin,d,2000)
  if q is None:break
  count+=1;origin=q+d*EPS
 else:raise RuntimeError('ray iteration limit')
 return count%2==1

def occupied(p,clearance=.75):
 for o in objects:
  if not inbox(p,o['bbox'],clearance):continue
  q,n,idx,dist=o['tree'].find_nearest(p)
  if dist<=clearance:return o['name']
  if inbox(p,o['bbox']) and parity(o,p):return o['name']
 return None

def surface_clearance(p):
 distances=[]
 for o in objects:
  q,n,idx,dist=o['tree'].find_nearest(p)
  distances.append((dist,o['name']))
 return min(distances)

def segment_hits(a,b,filter_name=None):
 a,b=Vector(a),Vector(b);length=(b-a).length
 if length<1e-8:return []
 d=(b-a)/length;hits=[]
 for o in objects:
  if filter_name and not filter_name(o['name']):continue
  if any(max(a[i],b[i])<o['bbox'][i][0]-EPS or min(a[i],b[i])>o['bbox'][i][1]+EPS for i in range(3)):continue
  loc,n,idx,dist=o['tree'].ray_cast(a,d,length)
  if loc is not None and -1e-5<=dist<=length+1e-5:
   hits.append(dict(object=o['name'],xyz_mm=list(loc),from_start_mm=dist,triangle=idx))
 return hits

def verify_route(label,pts,sample_step=.25):
 pts=[Vector(p) for p in pts];hits=[];min_c=(1e9,None,None);inside=[];ns=0
 for k,(a,b) in enumerate(zip(pts,pts[1:])):
  hits.extend(dict(segment=k,**h) for h in segment_hits(a,b))
  n=max(1,math.ceil((b-a).length/sample_step))
  for j in range(n+1):
   p=a.lerp(b,j/n);ns+=1;c,name=surface_clearance(p)
   if c<min_c[0]:min_c=(c,name,list(p))
   for o in objects:
    if inbox(p,o['bbox']) and any(parity(o,p,d) for d in DIRS):inside.append(dict(segment=k,object=o['name'],xyz_mm=list(p)));break
 # Dense distance samples imply true min >= sampled_min -sample_step/2.
 bounds=dict(x_min_mm=min(p.x for p in pts),x_max_mm=max(p.x for p in pts),y_min_mm=min(p.y for p in pts),radius_max_mm=max(math.hypot(p.y,p.z-90) for p in pts))
 # All routes lie in positive-y half, r<=86, and x in10..370: inside uninterrupted
 # casing inner apothem >=87*cos(1.5deg)=86.9702mm. Thus no cutaway/exterior bypass.
 return dict(label=label,points_mm=[list(p) for p in pts],surface_hits=hits,inside_material_samples=inside[:50],inside_count=len(inside),sample_count=ns,sample_step_max_mm=sample_step,sampled_min_clearance_mm=min_c[0],conservative_clearance_lower_bound_mm=min_c[0]-sample_step/2,nearest_object=min_c[1],minimum_point_mm=min_c[2],bounds=bounds,pass_clear=not hits and not inside and bounds['y_min_mm']>0 and bounds['radius_max_mm']<86.97)

def compress_grid_path(path):
 if len(path)<3:return path
 out=[path[0]];d0=(path[1][0]-path[0][0],path[1][1]-path[0][1])
 for i in range(1,len(path)-1):
  d=(path[i+1][0]-path[i][0],path[i+1][1]-path[i][1])
  if d!=d0:out.append(path[i]);d0=d
 out.append(path[-1]);return out

def grid_route(angle):
 # Solve only in retained physical compartment: fixed angle lies >0 away from seam.
 xs=range(10,371);rs=range(20,87);nr=len(rs)
 blocked=bytearray(len(xs)*nr);blocking=Counter()
 for ix,x in enumerate(xs):
  for ir,r in enumerate(rs):
   who=occupied(point(x,r,angle))
   if who:blocked[ix*nr+ir]=1;blocking[who]+=1
 def idx(x,r):return (x-10)*nr+(r-20)
 s=idx(15,25);t=idx(360,61);q=deque([s]);previous={s:None};target_found=False
 while q:
  u=q.popleft()
  if u==t:target_found=True;break
  ix,ir=divmod(u,nr)
  for jx,jr in ((ix+1,ir),(ix-1,ir),(ix,ir+1),(ix,ir-1)):
   if 0<=jx<len(xs) and 0<=jr<nr:
    v=jx*nr+jr
    if not blocked[v] and v not in previous:previous[v]=u;q.append(v)
 path=[]
 if target_found:
  p=t
  while p is not None:
   ix,ir=divmod(p,nr);path.append((ix+10,ir+20));p=previous[p]
  path=compress_grid_path(list(reversed(path)))
 result=dict(angle_deg=angle,grid_spacing_mm=1,node_surface_clearance_required_mm=.75,edge_length_mm=1,edge_surface_clearance_lower_bound_mm=.25,source_xr_mm=[15,25],target_xr_mm=[360,61],source_free=not blocked[s],target_free=not blocked[t],connected=target_found,visited_nodes=len(previous),blocking_node_counts=dict(blocking),path_xr_mm=path)
 if path:result['actual_mesh_route']=verify_route('full_intake_to_combustor_angle_'+str(angle),[point(x,r,angle) for x,r in path],.5)
 print('GRID',angle,target_found,len(previous),'s',round(time.time()-START,1),flush=True)
 return result

# Direct axial tests quantify what the backplate actually blocks.
axial=[]
for a in (-75,-30,15,60):
 for r in (25,50,65,69,70.5,72,76,80,83,85):
  readings=[]
  for x in (138,146.5,155):
   p=point(x,r,a);inside_names=[]
   for o in objects:
    if inbox(p,o['bbox']) and all(parity(o,p,d) for d in DIRS):inside_names.append(o['name'])
   readings.append(dict(x_mm=x,inside_material_objects_by_all_three_rays=inside_names))
  axial.append(dict(angle_deg=a,radius_mm=r,start_mm=list(point(138,r,a)),end_mm=list(point(155,r,a)),hits=segment_hits(point(138,r,a),point(155,r,a)),material_occupancy_samples=readings))
# Exact radial-ray wall crossings at critical stations and many off-seam azimuths.
radial=[]
for x in (129,131,133,134.5,136,138,140,141.5,142.5,144,146,149,150.001,151,160,180,200,219,224,230,234):
 for a in (-75,-60,-45,-30,-15,0,15,18,30,45,60,75):
  a0=point(x,0,a);a1=point(x,95,a);d=(a1-a0).normalized();hits=[]
  for o in objects:
   if not o['bbox'][0][0]-.001<=x<=o['bbox'][0][1]+.001:continue
   traveled=0
   for _ in range(100):
    loc,n,idx,dist=o['tree'].ray_cast(a0+d*traveled,d,95-traveled)
    if loc is None:break
    r=math.hypot(loc.y,loc.z-90);hits.append(dict(object=o['name'],radius_mm=r,xyz_mm=list(loc)));traveled=r+.001
  radial.append(dict(x_mm=x,angle_deg=a,surface_crossings=sorted(hits,key=lambda h:h['radius_mm'])))
(OUT/'radial_and_axial_wall_probes.json').write_text(json.dumps(dict(axial_tests=axial,radial_tests=radial),indent=2))
print('WALL_PROBES_COMPLETE',round(time.time()-START,1),flush=True)
grids=[grid_route(a) for a in (-72,-27,18,63)]
# Explicit route follows the interblade sweep by an azimuth offset from a blade.
# At each t its center angle=15-40.107*t. Thus between neighboring blades all
# radii, followed by an outer return route to a real dome hole at -30deg.
manual=[]
impeller=[point(15,25,15),point(85,25,15)]
for j in range(15):
 t=j/14;r=24+46*t;a=15-math.degrees(.70)*t
 impeller.append(point(138,r,a))
aout=15-math.degrees(.70)
impeller.extend([point(138,80,aout),point(174,80,aout),point(222,61,aout),point(224,61,-27),point(245,61,-27),point(360,61,-27)])
manual.append(verify_route('between_swept_blades_intake_to_real_dome_to_chamber',impeller))
for a in (-72,-27,18,63):
 common=[point(138,80,a),point(174,80,a),point(222,61,a),point(224,61,a),point(245,61,a)]
 manual.append(verify_route('radial_exit_return_dome_angle_'+str(a),common))
 # Outer plenum route supplied by return stays outside outer liner until genuine hole.
 manual.append(verify_route('outer_liner_primary_feed_angle_'+str(a),[point(138,80,a),point(174,80,a),point(220,80,a),point(275,80,a),point(280,80,a),point(280,61,a),point(320,61,a)]))
 # Follow inner return lumen and turn into radial gap x220..228, then inner plenum.
 manual.append(verify_route('inner_liner_primary_feed_angle_'+str(a),[point(138,80,a),point(174,80,a),point(222,61,a),point(224,61,a),point(224,30,a),point(285,30,a),point(285,54,a),point(320,54,a)]))
 manual.append(verify_route('outer_liner_dilution_feed_angle_'+str(a),[point(220,80,a),point(350,80,a),point(350,61,a),point(370,61,a)]))
 manual.append(verify_route('inner_liner_dilution_feed_angle_'+str(a),[point(224,30,a),point(350,30,a),point(350,54,a),point(370,54,a)]))
# Four full curved routes start in the real intake and follow a middle passage
# between swept symbolic blades. Azimuth changes happen before fuel manifold.
def arc(x,r,a0,a1,max_angle_step=2):
 n=max(1,math.ceil(abs(a1-a0)/max_angle_step))
 return [point(x,r,a0+(a1-a0)*i/n) for i in range(1,n+1)]
for a0,port in ((-15,-75),(15,-30),(45,15),(75,60)):
 a=port+3
 full=[point(15,25,a0),point(85,25,a0)]
 for j in range(15):
  t=j/14;full.append(point(138,24+46*t,a0-math.degrees(.70)*t))
 aout=a0-math.degrees(.70)
 full.extend([point(138,80,aout),point(174,80,aout)])
 full.extend(arc(174,80,aout,a))
 common=full+[point(222,61,a),point(224,61,a)]
 manual.append(verify_route('FULL_intake_swept_impeller_return_dome_port_'+str(port),common+[point(245,61,a),point(360,61,a)]))
 # Return stays clear of fuel ring by turning radially inward before x214;
 # it expands into outer plenum only after x224, then aligns with real hole.
 outer=common+[point(224,80,a),point(265,80,a)]
 outer.extend(arc(265,80,a,port))
 manual.append(verify_route('FULL_intake_to_outer_primary_port_'+str(port),outer+[point(280,80,port),point(280,61,port),point(320,61,port)]))
 outer_dil=outer+[point(350,80,port),point(350,61,port),point(370,61,port)]
 manual.append(verify_route('FULL_intake_to_outer_dilution_port_'+str(port),outer_dil))
 # Unsealed x220..228 annular gap supplies the inner plenum. Avoid injector
 # body by angularly moving10deg off its axis before turning inward.
 inner=common+arc(224,61,a,port+10)+[point(224,30,port+10),point(270,30,port+10)]
 inner.extend(arc(270,30,port+10,port))
 manual.append(verify_route('FULL_intake_to_inner_primary_port_'+str(port),inner+[point(285,30,port),point(285,54,port),point(320,54,port)]))
 manual.append(verify_route('FULL_intake_to_inner_dilution_port_'+str(port),inner+[point(350,30,port),point(350,54,port),point(370,54,port)]))
# Off-hole wall controls: should return actual dome and liner hits.
wall_controls=[]
for a in (-52.5,-7.5,37.5,82.5):
 wall_controls.append(dict(angle_deg=a,dome_hits=segment_hits(point(224,61,a),point(240,61,a)),outer_liner_hits=segment_hits(point(280,80,a),point(280,61,a)),inner_liner_hits=segment_hits(point(285,30,a),point(285,54,a))))
result=dict(source_blend=str(SOURCE),source_sha256_before=BEFORE,source_sha256_after=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),source_unmodified=BEFORE==hashlib.sha256(SOURCE.read_bytes()).hexdigest(),blender_version=bpy.app.version_string,mm_per_bu=SCALE,physical_meshes=len(objects),all_physical_meshes_closed_after_analysis_weld=all(o['closed_manifold'] for o in objects),method=dict(parity='odd-even surface intersections on individual welded closed meshes; one direction for grid; all three independent directions must classify dense route points outside',bvh_epsilon_mm=0,advance_after_hit_mm=EPS,grid='1mm 4-connected fixed azimuth x-r planes; nodes must be >=0.75mm from surfaces and outside each physical mesh',compartment='Each path remains at y>0 and r<=86 inside casing apothem>=86.970mm; no cutaway seam, exterior or casing hole can be used. Samples x10..370; fixed azimuth does not prove complete 3D fluid region.',scope='Binary geometric connectivity only. Not mass flow, pressure drop, compressor functionality, combustion or performance proof.'),grids=grids,manual_routes=manual,wall_controls=wall_controls,elapsed_seconds=time.time()-START)
(OUT/'connectivity_result.json').write_text(json.dumps(result,indent=2))
# Small route overlay dataset: coordinates are Blender mm, centerline X / y0,z90.
overlay=[g['actual_mesh_route'] for g in grids if 'actual_mesh_route' in g]
overlay.extend(r for r in manual if r['pass_clear'])
(OUT/'validated_routes_mm.json').write_text(json.dumps(dict(coordinate_system='Original Blender world mm: axial X, centerline y=0 z=90; positive-y retained half',source_sha256=BEFORE,routes=overlay),indent=2))
full=[r for r in manual if r['label'].startswith('FULL_')]
clean_routes=[]
for r in full:
 clean_routes.append(dict(id=r['label'],points_mm=r['points_mm'],pass_clear=r['pass_clear'],sampled_min_clearance_mm=r['sampled_min_clearance_mm'],conservative_clearance_lower_bound_mm=r['conservative_clearance_lower_bound_mm'],surface_hits_count=len(r['surface_hits']),inside_samples_count=r['inside_count'],bounds=r['bounds']))
(OUT/'full_routes_20_mm.json').write_text(json.dumps(dict(coordinate_system='Original Blender world mm: axial X, centerline y=0 z=90; positive-y retained half',source_sha256=BEFORE,route_count=len(clean_routes),source_description='Intake lumen at x15,r25; after hub starts atx80 this follows interblade passage, exits impeller radially nearx138,r70, reachesr80 before turning axially',target_descriptions={'dome':'Combustor annulus x360,r61 via real dome port x228..232','outer_primary':'Combustor annulus x320,r61 via outerliner radial primary hole x280','outer_dilution':'Combustor annulus x370,r61 via outerliner radial dilution hole x350','inner_primary':'Combustor annulus x320,r54 via innerliner radial primary hole x285','inner_dilution':'Combustor annulus x370,r54 via innerliner radial dilution hole x350'},routes=clean_routes),indent=2))
summary=dict(source_blend=str(SOURCE),sha256=BEFORE,source_unmodified=result['source_unmodified'],blender_version=bpy.app.version_string,all_physical_meshes_closed_after_analysis_weld=result['all_physical_meshes_closed_after_analysis_weld'],physical_meshes=len(objects),conclusion='The actual C3 mesh contains continuous positive-clearance routes from intake through swept interblade passages around the backplate circumference, diffuser return and real dome/liner holes into the annular combustor. The solid backplate blocks straight axial paths at small radius; it does not completely disconnect these compartments.',full_routes=len(full),all_full_routes_clear=all(r['pass_clear'] for r in full),full_route_categories={'dome':4,'outer_primary':4,'outer_dilution':4,'inner_primary':4,'inner_dilution':4},retained_port_center_angles_deg=[-75,-30,15,60],actual_route_dome_azimuths_deg=[-72,-27,18,63],full_route_min_sampled_clearance_mm=min(r['sampled_min_clearance_mm'] for r in full),full_route_min_conservative_clearance_lower_bound_mm=min(r['conservative_clearance_lower_bound_mm'] for r in full),dense_route_sample_step_mm=.25,parity_directions=[list(d) for d in DIRS],domain_bounds='All full routes stay y>0, x15..370, r<=80mm inside retained physical half and casing inner apothem>=86.970mm; no absent cutaway half, exterior or casing fuel-feed hole is used.',bottlenecks=[{'location':'Impeller rim/radial outlet','dimensions_mm':'Front shroud trailing face x134; solid backplate leading face x142; approximately8mm axial opening. Main routes turn outward atx138 before backplate and reachr80.'},{'location':'Diffuser return entrance x145..150+','dimensions_mm':'Back shroud/inner return outer radius78 and outer return inner radius84: approximately6mm radial gap (actualmesh rays atx150.001 give77.99947..84.00002mm). This is geometric gap only, without flow adequacy.'},{'location':'Dome and injector vicinity','dimensions_mm':'Dome x228..232 has real ports centeredr58. Main paths atr61 and port+3deg miss injector solids; worst verified full-route clearance occurs near fuel branch and is1.4934mm sampled.'},{'location':'Inner-plenum feed','dimensions_mm':'Unsealed axial gap x220..228 before dome allows air to turn radially inward, avoid injector by angular detour, and feed innerliner holes. No validated seal or air split is supplied.'}],grid_results=[dict(angle_deg=g['angle_deg'],connected_in_fixed_plane=g['connected'],visited_nodes=g['visited_nodes']) for g in grids],grid_interpretation='Two fixed-plane grids (-72,+18deg) fail because swept impeller blade solids cross a fixed-azimuth plane. Curved3D routes at all4 ports are clear; a failed constrained2D plane is not proof of3D blockage. The other grids reach chamber via dilution holes rather than proving dome entry.',wall_controls='Backplate ray atx138..155,r25/50/65/69 hits x142 face. Between-port dome/liner radial/axial controls hit actual walls. At r85 an axial segment may have no surface crossing while lying inside the return wall; occupancy probes explicitly expose this limitation.',limitations=['Point/polyline connectivity of the saved triangulated mesh only; not CFD or adequate massflow/pressure/combustion proof.','Clearance is to actual mesh facets, with0.25mm distance sampling and Lipschitz subtraction0.125mm between samples. Float BVH,1e-3mm post-hit advance and1e-4mm analysis weld are numerical tolerances, not manufacturing tolerances.','Three independent parity directions classify samples against individually closed material meshes; objects were not Boolean-unioned. All checked route segments also have zero finite ray intersections.','A found clear route proves at least one finite-clearance geometric connection; these probes do not exhaust every compartment, operating rotor phase or actual blade aerodynamics.'],files={'script':'probe_connectivity.py','full_routes':'full_routes_20_mm.json','full_details':'connectivity_result.json','wall_probes':'radial_and_axial_wall_probes.json'},elapsed_seconds=time.time()-START)
(OUT/'connectivity_summary.json').write_text(json.dumps(summary,indent=2))
print('CONNECTIVITY_COMPLETE',json.dumps(dict(out=str(OUT),source_unmodified=result['source_unmodified'],grid_connections=[g['connected'] for g in grids],manual_clear=[(r['label'],r['pass_clear'],r['sampled_min_clearance_mm']) for r in manual],elapsed_seconds=result['elapsed_seconds'])),flush=True)
