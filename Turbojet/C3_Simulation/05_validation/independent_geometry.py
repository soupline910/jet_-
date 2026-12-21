"""Independent small saved-mesh check; executed inside Blender, without saving."""
from pathlib import Path
import hashlib
import json
import math
import sys
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

out=Path(__file__).resolve().parent
sys.path.insert(0,str(out))
from audit_paths import find_repo
source=find_repo(out.parent)/'Turbojet/03_turbojet_concept.blend'
before=hashlib.sha256(source.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(source))
scale=bpy.context.scene.unit_settings.scale_length*1000
names=('Centrifugal_impeller_backplate_D140','Common_shaft_LINKS_COMPRESSOR_TO_TURBINE','Exhaust_central_cone','Exhaust_duct_illustrative')
objects={}
for name in names:
    obj=bpy.data.objects[name]
    vertices=[tuple(float(a)*scale for a in obj.matrix_world@v.co) for v in obj.data.vertices]
    xmin,xmax=min(v[0] for v in vertices),max(v[0] for v in vertices)
    ends={}
    for x in (xmin,xmax):
        radii=[math.hypot(v[1],v[2]-90) for v in vertices if abs(v[0]-x)<1e-3]
        ends[str(x)]={'vertex_count':len(radii),'radius_min_mm':min(radii),'radius_max_mm':max(radii)}
    objects[name]={'vertices':len(vertices),'polygons':len(obj.data.polygons),'x_range_mm':[xmin,xmax],'ends':ends,'modifiers':len(obj.modifiers)}
disc=objects[names[0]]
n=disc['ends'][str(disc['x_range_mm'][0])]['vertex_count']
polygon_ratio=n*math.sin(2*math.pi/n)/(2*math.pi)
blade_volumes={}
for obj in bpy.context.scene.objects:
    if obj.type!='MESH' or not ('symbolic_blade_' in obj.name or 'symbolic_non-aerodynamic_' in obj.name):continue
    mesh=obj.data;mesh.calc_loop_triangles()
    vertices=[(obj.matrix_world@v.co)*scale for v in mesh.vertices]
    blade_volumes[obj.name]=sum(vertices[t.vertices[0]].dot(vertices[t.vertices[1]].cross(vertices[t.vertices[2]]))/6 for t in mesh.loop_triangles)
witnesses=[]
for point,pair in (((146,2,90),names[:2]),((214,2,175),('Fuel_connected_manifold_branches_and_inlet','Radial_diffuser_return_path_outer'))):
    counts={}
    for name in pair:
        obj=bpy.data.objects[name];mesh=obj.data;mesh.calc_loop_triangles()
        vertices=[(obj.matrix_world@v.co)*scale for v in mesh.vertices]
        tree=BVHTree.FromPolygons(vertices,[t.vertices for t in mesh.loop_triangles],all_triangles=True)
        counts[name]=[]
        for direction in ((1,.173,.217),(.217,1,.173),(.173,.217,1)):
            vec=Vector(direction).normalized();origin=Vector(point);count=0
            for _ in range(100):
                hit,*_=tree.ray_cast(origin,vec,2000)
                if hit is None:break
                # Blender ray-cast float32 re-hit the same shaft triangle after
                # a1e-4mm advance (~2.9e-5mm extra distance).1e-3mm clears this
                # roundoff for these two witnesses, far below their3mm walls.
                count+=1;origin=hit+vec*1e-3
            counts[name].append(count)
    witnesses.append({'point_mm':point,'objects_to_ray_hit_counts':counts,'all_inside_by_odd_parity':all(n%2 for values in counts.values() for n in values)})
outdata={
    'blender_version':bpy.app.version_string,'source':str(source),'source_sha256_before':before,
    'source_sha256_after':hashlib.sha256(source.read_bytes()).hexdigest(),
    'unit_m_per_BU':bpy.context.scene.unit_settings.scale_length,'objects':objects,
    'disc_polygon_sides':n,'disc_polygon_area_to_circle_ratio':polygon_ratio,
    'disc_polygon_volume_mm3_from_regular_polygon':polygon_ratio*math.pi*70**2*8,
    'disc_polygon_area_deficit_pct':(1-polygon_ratio)*100,
    'independent_blade_signed_volumes_mm3':blade_volumes,'negative_blade_volume_count':sum(v<0 for v in blade_volumes.values()),
    'independent_overlap_witnesses':witnesses,
    'ray_advance_mm':.001,
    'duct_r551_from_saved_endpoint_linear_interpolation_mm':(1-(551-460)/190)*objects[names[3]]['ends'][str(objects[names[3]]['x_range_mm'][0])]['radius_min_mm']+((551-460)/190)*objects[names[3]]['ends'][str(objects[names[3]]['x_range_mm'][1])]['radius_min_mm'],
    'scope':'Independent saved-vertex endpoint check only, not watertightness, aerodynamic map or material qualification'}
(out/'independent_geometry.json').write_text(json.dumps(outdata,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(outdata,ensure_ascii=False,indent=2))
