"""Read-only audit of the derived local fuel-wall clearance edit."""
from pathlib import Path
import hashlib
import json
import sys
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(OUT))
from audit_paths import find_repo
ORIGINAL=find_repo(OUT.parent)/'Turbojet/03_turbojet_concept.blend'
VARIANT=OUT.parent/'01_geometry/corrected_variant/C3_local_fuel_clearance.blend'
original_hash=hashlib.sha256(ORIGINAL.read_bytes()).hexdigest()


def snapshot(path):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    fingerprints={};bvh={}
    for obj in bpy.context.scene.objects:
        entry={'type':obj.type,'matrix_world':[list(row) for row in obj.matrix_world]}
        if obj.type=='MESH':
            mesh=obj.data
            entry.update({'vertices':[list(v.co) for v in mesh.vertices],'edges':[list(e.vertices) for e in mesh.edges],'polygons':[list(p.vertices) for p in mesh.polygons]})
            if obj.name in ('Fuel_connected_manifold_branches_and_inlet','Radial_diffuser_return_path_outer'):
                mesh.calc_loop_triangles()
                bvh[obj.name]=BVHTree.FromPolygons([obj.matrix_world@v.co for v in mesh.vertices],[q.vertices for q in mesh.loop_triangles],all_triangles=True)
        fingerprints[obj.name]=hashlib.sha256(json.dumps(entry,sort_keys=True).encode()).hexdigest()
    probes=[]
    for y in (.5,0.,-.5):
        start=Vector((214,y,172));direction=Vector((0,0,1));hits={}
        for name,tree in bvh.items():
            origin=start.copy();positions=[]
            for _ in range(20):
                remaining=8-(origin-start).length
                if remaining<=0:break
                hit,normal,index,distance=tree.ray_cast(origin,direction,remaining)
                if hit is None:break
                positions.append(list(hit));origin=hit+direction*.001
            hits[name]=positions
        probes.append({'y_mm':y,'segment_start_mm':list(start),'segment_end_mm':[214,y,180],'hits':hits})
    return {'object_fingerprints':fingerprints,'probes':probes,'scene_scope':dict(bpy.context.scene.items()).get('scope')}


original=snapshot(ORIGINAL);variant=snapshot(VARIANT)
changed=[name for name in original['object_fingerprints'] if original['object_fingerprints'][name]!=variant['object_fingerprints'].get(name)]
same_names=set(original['object_fingerprints'])==set(variant['object_fingerprints'])
count=lambda data,y,name:len(next(p for p in data['probes'] if p['y_mm']==y)['hits'][name])
wall='Radial_diffuser_return_path_outer';fuel='Fuel_connected_manifold_branches_and_inlet'
checks={'same_68_object_names':same_names and len(original['object_fingerprints'])==68,
 'only_return_shroud_geometry_changed':changed==[wall],
 'original_off_seam_wall_two_hits':count(original,.5,wall)==2,
 'variant_off_seam_wall_clear':count(variant,.5,wall)==0,
 'fuel_bore_segment_remains_clear_of_own_wall':count(original,.5,fuel)==count(variant,.5,fuel)==0,
 'original_blend_unmodified':original_hash==hashlib.sha256(ORIGINAL.read_bytes()).hexdigest()}
result={'scope':'Local derived geometry clearance only, not compressor/combustion/fuel performance or original requirements verification',
 'original':str(ORIGINAL),'variant':str(VARIANT),'original_sha256':original_hash,'variant_sha256':hashlib.sha256(VARIANT.read_bytes()).hexdigest(),
 'changed_geometry_objects':changed,'checks':checks,'all_local_checks_true':all(checks.values()),'original_snapshot':original,'variant_snapshot':variant,
 'seam_limit':'Original y=0 ray is coplanar with cutaway seam; a zero count there is a false-negative for off-seam clearance'}
(OUT/'independent_variant.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'checks':checks,'changed_geometry_objects':changed,'all_local_checks_true':all(checks.values())},ensure_ascii=False,indent=2))
if not all(checks.values()):raise SystemExit(1)
