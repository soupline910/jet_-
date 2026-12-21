"""Read-only independent geometry route probes. Output stays in review scratch."""
import bpy, math, json, hashlib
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
source_hash=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
bpy.context.view_layer.update()
trees=[]; objects={}
for o in bpy.context.scene.objects:
    if o.type!='MESH' or o.get('excluded_from_engine_envelope') or o.get('flow_annotation'):
        continue
    verts=[o.matrix_world@v.co for v in o.data.vertices]
    trees.append((o.name,BVHTree.FromPolygons(verts,[list(p.vertices) for p in o.data.polygons])))
    xs=[v.x for v in verts]; rs=[math.hypot(v.y,v.z-90) for v in verts]
    objects[o.name]={'x_mm':[min(xs),max(xs)],'r_mm':[min(rs),max(rs)],'vertices':len(verts),'faces':len(o.data.polygons)}

def p(x,r,a=15):
    t=math.radians(a)
    return Vector((x,r*math.cos(t),90+r*math.sin(t)))

def hits(a,b):
    a,b=Vector(a),Vector(b); d=b-a; L=d.length; u=d.normalized(); out=[]
    for name,tree in trees:
        origin=a.copy(); advanced=0; entry=[]
        for _ in range(100):
            loc,normal,index,dist=tree.ray_cast(origin,u,L-advanced)
            if loc is None:break
            cumulative=advanced+dist
            if 1e-4<cumulative<L-1e-4: entry.append({'distance_mm':cumulative,'xyz_mm':list(loc)})
            advanced=cumulative+.001
            if advanced>=L:break
            origin=a+u*advanced
        if entry:out.append({'object':name,'hits':entry})
    return out

routes={
    'radial_diffuser_return_to_primary': [p(138,70.5,18),p(138,80,18),p(174,80,18),p(222,61,18),p(224,61),p(245,61)],
    'inner_plenum_supply_from_pre_dome': [p(222,61,30),p(224,38,30),p(285,38,30)],
    'inner_plenum_supply_to_primary_hole': [p(222,61,30),p(224,38,30),p(250,38,30),p(251,38,15),p(285,38,15),p(285,54,15)],
    'outer_plenum_supply_to_primary_hole': [p(222,80,15),p(280,80,15),p(280,61,15)],
    'hot_annulus_to_symbolic_turbine_to_outlet': [p(245,61),p(380,61),p(400,52),p(460,52),p(640,42)],
    'central_eye_to_blade_passage_then_outlet': [p(76,28,45),p(94,28,45),p(108,32,38.024),p(125,50,22.33),p(138,70.5,4.89),p(138,80,4.89)],
}
result={'scope':'Read-only static mesh sample routes; no massflow, pressure, CFD, flow-distribution or complete connection certification. Angles avoid half-cut seam.','source':str(SOURCE),'source_sha256_before':source_hash,'unit_scale':bpy.context.scene.unit_settings.scale_length,'scene_props':{k:str(v) for k,v in bpy.context.scene.items()},'objects':objects,'routes':{}}
for name,pts in routes.items():
    seg=[{'start_mm':list(a),'end_mm':list(b),'hits':hits(a,b)} for a,b in zip(pts,pts[1:])]
    result['routes'][name]={'segments':seg,'all_selected_segments_clear':not any(x['hits'] for x in seg)}
result['source_sha256_after']=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
(OUT/'route_probe.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps({'source_sha256':source_hash,'unit_scale':result['unit_scale'],'routes':{k:v['all_selected_segments_clear'] for k,v in result['routes'].items()}},ensure_ascii=False))
