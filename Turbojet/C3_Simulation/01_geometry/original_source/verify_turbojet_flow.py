"""Reopen the saved concept and trace actual empty space; this is not CFD."""
import json
import hashlib
import math
import os
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from concept_paths import engine_path

bpy.ops.wm.open_mainfile(filepath=engine_path('03_turbojet_concept', '.blend'))
bpy.context.view_layer.update()
trees = []
for o in bpy.context.scene.objects:
    if o.type != 'MESH' or o.get('excluded_from_engine_envelope') or o.get('flow_annotation'):
        continue
    verts = [o.matrix_world @ v.co for v in o.data.vertices]
    tree = BVHTree.FromPolygons(verts, [list(p.vertices) for p in o.data.polygons])
    trees.append((o.name, tree))

def point(x, r, angle=15):
    a = math.radians(angle)
    return Vector((x, r*math.cos(a), 90+r*math.sin(a)))

def hits(start, end, name_filter=None):
    start, end = Vector(start), Vector(end)
    delta = end-start
    length = delta.length
    found = []
    for name, tree in trees:
        if name_filter and not name_filter(name):
            continue
        location, normal, index, distance = tree.ray_cast(start, delta.normalized(), length)
        if location is not None and 1e-4 < distance < length-1e-4:
            found.append({'object':name, 'distance_mm':round(distance,5)})
    return found

checks = {}
def clear(label, points):
    collisions = []
    for i,(a,b) in enumerate(zip(points,points[1:])):
        for hit in hits(a,b):
            collisions.append(dict(segment=i, **hit))
    checks[label] = {'pass':not collisions, 'collisions':collisions}

def wall(label, a, b, prefix):
    found = hits(a,b,lambda name:name.startswith(prefix))
    checks[label] = {'pass':bool(found), 'hits':found}

# Air passes beside the injector branch tubes, not through their metal walls.
clear('radial_outlet_and_return_are_open', [point(138,70.5,18),point(138,80,18),point(174,80,18),point(222,61,18),point(224,61)])
clear('primary_air_passes_real_dome_opening', [point(224,61),point(245,61)])
clear('outer_liner_primary_opening', [point(280,80),point(280,61)])
clear('inner_liner_primary_opening', [point(285,38),point(285,54)])
clear('outer_liner_dilution_opening', [point(350,80),point(350,61)])
clear('hot_gas_exit_between_symbolic_blades', [point(245,61),point(380,61),point(400,52),point(460,52),point(640,42)])
clear('continuous_primary_air_to_exhaust',[point(138,70.5,18),point(138,80,18),point(174,80,18),point(222,61,18),point(224,61),point(245,61),point(380,61),point(400,52),point(460,52),point(640,42)])
wall('impeller_backplate_remains_solid',point(138,50),point(154,50),'Centrifugal_impeller_backplate')
wall('dome_material_between_ports_retained',point(224,61,37.5),point(240,61,37.5),'Annular_combustor_perforated_dome')
wall('liner_material_between_ports_retained',point(280,80,37.5),point(280,61,37.5),'Annular_combustor_outer_liner')

fuel = bpy.data.objects.get('Fuel_connected_manifold_branches_and_inlet')
checks['fuel_network_present'] = {'pass':fuel is not None}
if fuel is not None:
    clear('fuel_feed_through_case_and_manifold',[(214,0,196),(214,0,170)])
    arc = [point(214,80,a) for a in range(90,14,-5)]
    clear('fuel_ring_lumen_connected',arc)
    clear('fuel_branch_and_nozzle_lumen_connected',[point(214,80),point(218,58),point(244,58)])
    wall('fuel_pipe_has_a_real_wall',(214,0,189),(220,0,189),'Fuel_connected_manifold')
    branch_root=point(214,80)
    branch_direction=(point(218,58)-branch_root).normalized()
    wall('fuel_branch_tee_opposite_wall_retained',branch_root,branch_root-branch_direction*4,'Fuel_connected_manifold')
    wall('fuel_feed_tee_opposite_wall_retained',(214,0,170),(214,0,166),'Fuel_connected_manifold')

result = {
    'scope':'Static mesh line-segment clearance only; NOT pressure, atomization, combustion, CFD or performance validation',
    'source_file':os.path.basename(bpy.data.filepath),
    'source_blend_sha256':hashlib.sha256(open(bpy.data.filepath,'rb').read()).hexdigest(),
    'checks':checks,
    'pass':all(c['pass'] for c in checks.values()),
}
dest = os.environ.get('TURBOJET_FLOW_AUDIT', os.path.join(HERE,'turbojet_flow_audit.json'))
with open(dest,'w',encoding='utf-8') as f:
    json.dump(result,f,ensure_ascii=False,indent=2)
print('TURBOJET_GEOMETRY_FLOW_AUDIT',json.dumps(result,ensure_ascii=False))
if not result['pass']:
    raise RuntimeError('Saved turbojet contains blocked or missing modeled passages; see '+dest)
