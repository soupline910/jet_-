"""Read-only, independently sampled airflow geometry audit of saved C3.

Usage: blender -b -t 2 --factory-startup --python inspect_air_path.py
No file save or geometry mutation. All rays use evaluated world-space triangles.
"""
import bpy
import hashlib
import json
import math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import argparse, sys
HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--blend', type=Path, default=HERE.parent.parent/'C3_Simulation/01_geometry/corrected_variant/C3_local_fuel_clearance.blend')
parser.add_argument('--out', type=Path, default=HERE/'rerun')
args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
SOURCE = args.blend.resolve()
OUT = args.out.resolve()
OUT.mkdir(parents=True, exist_ok=True)
before = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
bpy.context.view_layer.update()
mm = bpy.context.scene.unit_settings.scale_length * 1000
dg = bpy.context.evaluated_depsgraph_get()
parts = {}
summary = []

def radial(x, radius, angle):
    a = math.radians(angle)
    return Vector((x, radius*math.cos(a), 90+radius*math.sin(a)))

def xyz(v):
    return [round(float(x), 8) for x in v]

for o in sorted(bpy.context.scene.objects, key=lambda o: o.name):
    if o.type != 'MESH' or o.get('flow_annotation') or o.get('excluded_from_engine_envelope'):
        continue
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    vs = [o.matrix_world @ v.co * mm for v in me.vertices]
    ts = [tuple(t.vertices) for t in me.loop_triangles]
    tree = BVHTree.FromPolygons(vs, ts, all_triangles=True, epsilon=0)
    parts[o.name] = {'vertices': vs, 'triangles': ts, 'tree': tree}
    rs = [math.hypot(v.y, v.z-90) for v in vs]
    summary.append({
        'name': o.name,
        'bbox_min_mm': xyz(Vector([min(v[k] for v in vs) for k in range(3)])),
        'bbox_max_mm': xyz(Vector([max(v[k] for v in vs) for k in range(3)])),
        'vertex_radial_extrema_mm': [min(rs), max(rs)],
        'vertices': len(vs), 'triangles': len(ts),
        'modifiers': [m.type for m in o.modifiers],
    })
    ev.to_mesh_clear()

def hits(name, start, end):
    start, end = Vector(start), Vector(end)
    delta = end-start
    length = delta.length
    direction = delta.normalized()
    traveled = 0.0
    found = []
    for _ in range(1000):
        if traveled > length:
            break
        p, n, i, d = parts[name]['tree'].ray_cast(start+direction*traveled, direction, length-traveled)
        if p is None:
            break
        dist = (p-start).dot(direction)
        found.append({'xyz_mm': xyz(p), 'distance_mm': dist, 'triangle': i})
        traveled = dist+1e-4
    return found

def all_hits(start, end):
    return {n: h for n in parts if (h := hits(n, start, end))}

def inside(name, point):
    """Three parity directions; interpret only individually closed material meshes."""
    readings = []
    for d in [Vector((1,.367,.217)), Vector((.173,1,.419)), Vector((.387,.271,1))]:
        h = hits(name, point, Vector(point)+d.normalized()*10000)
        readings.append(len(h)%2 == 1)
    return readings

def inside_any(point):
    return {name: vals for name in parts if any(vals := inside(name, point))}

def path(name, points):
    result = {'name': name, 'waypoints_xyz_mm': [xyz(p) for p in points], 'segments': []}
    for a,b in zip(points,points[1:]):
        result['segments'].append({'start_mm': xyz(a), 'end_mm': xyz(b), 'hits': all_hits(a,b)})
    result['waypoint_inside_material'] = [inside_any(p) for p in points]
    result['clear_sampled_segments'] = not any(s['hits'] for s in result['segments']) and not any(result['waypoint_inside_material'])
    return result

def clearance_lower_bound(points, step=0.25):
    """Surface-distance lower bound for each linear segment by Lipschitz sampling.

    Distance to any closed surface is 1-Lipschitz. Every point lies within
    half of a sample interval of an included sample. Subtract that half-step
    from the smallest evaluated nearest-triangle distance in the segment.
    This is a geometry witness with numerical tolerance, not exact arithmetic.
    """
    witnesses=[]
    overall=float('inf')
    for a,b in zip(points,points[1:]):
        a,b=Vector(a),Vector(b)
        length=(b-a).length
        count=max(1,math.ceil(length/step))
        interval=length/count
        minimum=float('inf')
        limiting=None
        for i in range(count+1):
            p=a.lerp(b,i/count)
            for name,info in parts.items():
                q,n,tid,d=info['tree'].find_nearest(p)
                if d is not None and d<minimum:
                    minimum=d
                    limiting={'object':name,'point_mm':xyz(p),'nearest_surface_mm':xyz(q),'triangle':tid}
        bound=minimum-interval/2-1e-4
        overall=min(overall,bound)
        witnesses.append({'sample_count':count+1,'sample_interval_mm':interval,'minimum_sampled_surface_distance_mm':minimum,'surface_clearance_lower_bound_mm':bound,'limiting':limiting})
    return {'all_surface_clearance_lower_bound_mm':overall,'method':'Nearest evaluated mesh triangles sampled at <=0.25mm; subtract half interval and 1e-4mm numeric guard, using 1-Lipschitz distance bound; assumes original geometry and endpoints outside material.','segments':witnesses}

# Follow a static interblade passage with angular offset from blade centerline.
intake = [radial(76,25,15), radial(100,25,15)]
intake += [radial(100+38*t,25+45*t,15-math.degrees(.70)*t) for t in [i/30 for i in range(1,31)]]
intake += [radial(138,81,15-math.degrees(.70)), radial(156,81,15-math.degrees(.70))]
intake += [radial(156,81,a) for a in (-20,-10,0,10,18)]
intake += [radial(208,64,18),radial(224,58,18),radial(236,58,18),radial(378,58,18)]

tests = [path('inlet_to_combustor_chamber_through_radial_outlet_and_dome_port', intake)]
tests.append(path('incorrect_straight_axial_route_through_backplate_EXPECT_BLOCKED', [radial(138,58,18),radial(156,58,18)]))
tests.append(path('dome_port_off_axis_from_injector', [radial(224,58,18),radial(236,58,18)]))
tests.append(path('dome_between_ports_EXPECT_BLOCKED', [radial(224,58,37.5),radial(236,58,37.5)]))
tests.append(path('outer_liner_primary_air_hole', [radial(280,81,16),radial(280,62,16)]))
tests.append(path('outer_liner_between_rows_EXPECT_BLOCKED', [radial(315,81,18),radial(315,62,18)]))
tests.append(path('inner_liner_primary_air_hole', [radial(285,36,18),radial(285,52,18)]))
tests.append(path('inner_liner_between_rows_EXPECT_BLOCKED', [radial(315,36,18),radial(315,52,18)]))
# At the aft edge of the tapered return's inner shroud, the plenum can
# communicate with the intended inner annulus, but via an undivided head gap.
tests.append(path('plenum_to_inner_annulus_around_front_of_dome', [radial(216,50,0),radial(224,38,0),radial(280,36,0)]))
tests.append(path('outer_plenum_bypass_to_aft_of_combustor', [radial(240,81,18),radial(398,81,18)]))
tests.append(path('inner_annulus_bypass_to_aft_of_combustor', [radial(240,36,18),radial(398,36,18)]))

# Four actual dome ports exist in the retained y>=0 half. Their other halves
# are intentionally absent in the visualization, so those cannot prove flow.
for center in (-75,-30,15,60):
    a=center+3
    points=[radial(138,68,a),radial(138,81,a),radial(156,81,a),radial(208,64,a),radial(224,58,a),radial(236,58,a),radial(378,58,a)]
    tests.append(path('radial_discharge_to_dome_port_center_'+str(center)+'deg',points))
    a=center+1
    for liner,x,r_start,r_end in [('outer_primary',280,81,62),('inner_primary',285,36,52),('outer_dilution',350,81,62),('inner_dilution',350,36,52)]:
        tests.append(path(liner+'_port_center_'+str(center)+'deg',[radial(x,r_start,a),radial(x,r_end,a)]))

tests.append(path('return_plenum_to_outer_secondary_air_annulus',[radial(208,72,18),radial(224,81,18),radial(240,81,18),radial(280,81,18),radial(350,81,18)]))
tests.append(path('return_plenum_to_inner_secondary_air_annulus',[radial(216,50,0),radial(224,38,0),radial(240,36,0),radial(285,36,0),radial(350,36,0)]))
tests.append(path('straight_r81_return_EXPECT_BLOCKED_BY_FUEL_RING',[radial(208,81,18),radial(224,81,18)]))

# These demonstrate a positive-width route, not a single zero-width ray.
for p in tests:
    if p['clear_sampled_segments']:
        p['clearance_bound']=clearance_lower_bound(p['waypoints_xyz_mm'])

expected_blocked={
    'incorrect_straight_axial_route_through_backplate_EXPECT_BLOCKED':'Centrifugal_impeller_backplate_D140',
    'dome_between_ports_EXPECT_BLOCKED':'Annular_combustor_perforated_dome',
    'outer_liner_between_rows_EXPECT_BLOCKED':'Annular_combustor_outer_liner_cutaway',
    'inner_liner_between_rows_EXPECT_BLOCKED':'Annular_combustor_inner_liner_cutaway',
    'straight_r81_return_EXPECT_BLOCKED_BY_FUEL_RING':'Fuel_connected_manifold_branches_and_inlet',
}
assertions=[]
for p in tests:
    blocked=p['name'] in expected_blocked
    hit_objects=sorted(set(n for s in p['segments'] for n in s['hits']))
    passed=(not p['clear_sampled_segments'] and expected_blocked[p['name']] in hit_objects) if blocked else (p['clear_sampled_segments'] and p['clearance_bound']['all_surface_clearance_lower_bound_mm']>0)
    assertions.append({'test':p['name'],'expected':'blocked by '+expected_blocked[p['name']] if blocked else 'positive-clearance material-free route','passed':passed})

# Independently clip actual blade triangles against the intake-eye x range.
# Radial norm is convex on the resulting polygon, so its maximum is at a
# clipped vertex; compare against the eye's faceted inner-radius lower bound.
def clip_x(poly, x, keep_less):
    result=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        da=(a.x-x)*(1 if keep_less else -1)
        db=(b.x-x)*(1 if keep_less else -1)
        if da<=1e-7: result.append(a)
        if (da<0 and db>0) or (da>0 and db<0): result.append(a.lerp(b,-da/(db-da)))
    return result

eye='Central_axial_intake_eye'
blade_eye=[]
for name,info in parts.items():
    if not name.startswith('Centrifugal_radial_swept_symbolic_blade_'): continue
    clipped=[]
    for tri in info['triangles']:
        ps=clip_x([info['vertices'][i] for i in tri],100,True)
        ps=clip_x(ps,75,False) if ps else []
        clipped.extend(ps)
    rmax=max(math.hypot(p.y,p.z-90) for p in clipped) if clipped else None
    # Saved eye has 3-degree facets; this conservative all-angle inner apothem
    # is smaller than the true eye radius at each blade's actual angle.
    lower=32*math.cos(math.radians(1.5))
    blade_eye.append({'blade':name,'triangle_surface_overlap_candidates_with_eye':len(info['tree'].overlap(parts[eye]['tree'])),'max_radius_of_actual_triangles_clipped_to_75_le_x_le_100_mm':rmax,'eye_inner_apothem_mm':lower,'conservative_radial_separation_mm':lower-rmax if rmax else None})

stations = []
important = [s['name'] for s in summary if any(k in s['name'] for k in ['Centrifugal_impeller_backplate','Radial_diffuser','Annular_combustor'])]
for x in (133,134.01,138,141.99,142.01,146,149.99,150.01,180,210,219.99,220.01,224,229,232.01,260,280,285,350,389.99,390.01):
    for angle in (0,15,18,37.5,60):
        readings = {n:h for n in important if (h:=hits(n,radial(x,0,angle),radial(x,100,angle)))}
        stations.append({'x_mm':x,'angle_deg':angle,'object_radial_intersections':readings})

# Mesh triangles in the meridional plane y=2mm, away from the cutaway seam.
segments = []
for name in important:
    info = parts[name]
    for tri in info['triangles']:
        ps = [info['vertices'][i] for i in tri]
        ds = [p.y-2.0 for p in ps]
        if min(ds)>1e-7 or max(ds)<-1e-7:
            continue
        pts=[]
        for i,j in [(0,1),(1,2),(2,0)]:
            if abs(ds[i])<1e-7:
                pts.append(ps[i])
            if ds[i]*ds[j]<0:
                pts.append(ps[i].lerp(ps[j],-ds[i]/(ds[j]-ds[i])))
        unique=[]
        for p in pts:
            if not any((p-q).length<1e-6 for q in unique): unique.append(p)
        if len(unique)==2:
            segments.append({'name':name,'segment_mm':[xyz(p) for p in unique]})

result = {
    'source': str(SOURCE), 'sha256_before': before,
    'sha256_after': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    'blender_version':bpy.app.version_string,
    'units':{'scene_scale_length':bpy.context.scene.unit_settings.scale_length,'mm_per_Blend_unit':mm,'axis':'X','center_yz_mm':[0,90]},
    'method':'Evaluated world-space saved triangles; finite-segment BVH intersections; three-direction parity at waypoints; all physical meshes included, annotations/frame excluded. No save operator called.',
    'scope':'Static sampled geometry connectivity and obstruction witnesses, not full fluid connectivity or CFD/aero/combustion/operating-engine validation. Intentional half-cutaway means unused half cannot certify a flow route.',
    'objects': summary, 'paths': tests, 'radial_sections': stations,'blade_intake_eye_interference_check':blade_eye,'assertions':assertions,
}
(OUT/'airflow_inspection.json').write_text(json.dumps(result,indent=2))
(OUT/'meridional_y2_sections.json').write_text(json.dumps(segments,indent=2))
for p in tests:
    print('AIR_PATH',p['name'],'CLEAR',p['clear_sampled_segments'],'HIT_OBJECTS',sorted(set(n for s in p['segments'] for n in s['hits'])),'INSIDE',sorted(set(n for w in p['waypoint_inside_material'] for n in w)),flush=True)
print('SOURCE_HASH_UNCHANGED',before==result['sha256_after'],flush=True)
print('OUT',OUT,flush=True)
assert all(a['passed'] for a in assertions), 'One or more physical route/negative-control assertions failed'
assert before==result['sha256_after'], 'Source blend was changed'
assert all(b['triangle_surface_overlap_candidates_with_eye']==0 and b['conservative_radial_separation_mm']>0 for b in blade_eye), 'Eye/blade interference check failed'
print('ALL_ASSERTIONS_PASS',len(assertions),'routes/controls plus twelve eye/blade checks and source hash',flush=True)
