"""Read-only audit of the stored Blender mesh, not an engine validation.

Run: OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 blender -b -t 2 --factory-startup
  --python audit.py -- --blend /path/03_turbojet_concept.blend --out /scratch
No bpy save operator is called. Analysis copies may be welded in memory only.
"""
import argparse
import csv
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import sys
import time

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
parser = argparse.ArgumentParser()
parser.add_argument('--blend', required=True)
parser.add_argument('--out', required=True)
options = parser.parse_args(args)
out = Path(options.out)
out.mkdir(parents=True, exist_ok=True)
source = Path(options.blend).resolve()
def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
before_hash = sha256(source)
bpy.ops.wm.open_mainfile(filepath=str(source))
bpy.context.scene.render.threads_mode = 'FIXED'
bpy.context.scene.render.threads = 2
bpy.context.view_layer.update()
scene = bpy.context.scene
mm_per_bu = scene.unit_settings.scale_length * 1000
WELD_MM = 1e-4
TOL_MM = 1e-4
start_time = time.time()

def serial(value):
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if hasattr(value, 'to_list'):
        return serial(value.to_list())
    if hasattr(value, 'items'):
        return {str(k):serial(v) for k,v in value.items()}
    if hasattr(value, '__iter__'):
        return [serial(v) for v in value]
    return str(value)

def component_sizes(bm):
    bm.verts.ensure_lookup_table()
    unseen = set(range(len(bm.verts)))
    sizes = []
    while unseen:
        seed = unseen.pop()
        stack, count = [seed], 0
        while stack:
            index = stack.pop()
            count += 1
            for edge in bm.verts[index].link_edges:
                other = edge.other_vert(bm.verts[index]).index
                if other in unseen:
                    unseen.remove(other)
                    stack.append(other)
        sizes.append(count)
    return sorted(sizes, reverse=True)

def boundary_components(bm):
    edges = [e for e in bm.edges if e.is_boundary]
    adjacency = {}
    for e in edges:
        a,b = [v.index for v in e.verts]
        adjacency.setdefault(a,set()).add(b)
        adjacency.setdefault(b,set()).add(a)
    unseen = set(adjacency)
    groups = []
    while unseen:
        seed = unseen.pop()
        stack, group = [seed], [seed]
        while stack:
            for other in adjacency[stack.pop()]:
                if other in unseen:
                    unseen.remove(other)
                    stack.append(other)
                    group.append(other)
        groups.append({'vertices':len(group),'all_degrees_two':all(len(adjacency[v])==2 for v in group)})
    return groups

def topology(bm):
    bm.verts.index_update()
    bm.edges.index_update()
    bm.faces.index_update()
    counts = {
        'vertices':len(bm.verts),'edges':len(bm.edges),'polygons':len(bm.faces),
        'boundary_edges':sum(e.is_boundary for e in bm.edges),
        'nonmanifold_edges_including_boundary':sum(not e.is_manifold for e in bm.edges),
        'wire_edges':sum(e.is_wire for e in bm.edges),
        'nonmanifold_vertices':sum(not v.is_manifold for v in bm.verts),
        'isolated_vertices':sum(not v.link_edges for v in bm.verts),
        'edges_with_more_than_two_faces':sum(len(e.link_faces)>2 for e in bm.edges),
        'noncontiguous_two_face_edges':sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
        'zero_length_edges_1e_7mm':sum(e.calc_length()<1e-7 for e in bm.edges),
        'degenerate_faces_below_1e_10mm2':sum(f.calc_area()<1e-10 for f in bm.faces),
        'surface_area_mm2':sum(f.calc_area() for f in bm.faces),
        'euler_vertices_minus_edges_plus_faces':len(bm.verts)-len(bm.edges)+len(bm.faces),
        'signed_tetrahedral_volume_mm3':bm.calc_volume(signed=True),
    }
    sizes = component_sizes(bm)
    counts['vertex_edge_components'] = len(sizes)
    counts['component_vertex_counts'] = sizes
    counts['boundary_components'] = boundary_components(bm)
    counts['closed_two_manifold_topology'] = (
        not counts['nonmanifold_edges_including_boundary'] and not counts['wire_edges'] and not counts['nonmanifold_vertices'])
    counts['volume_interpretation'] = ('closed boundary integral; not material mass; check intersections and orientation'
        if counts['closed_two_manifold_topology'] else 'not a validated solid volume: mesh has open/nonmanifold topology')
    return counts

def triangles_from_bmesh(bm):
    tri_bm = bm.copy()
    bmesh.ops.triangulate(tri_bm, faces=list(tri_bm.faces))
    tri_bm.verts.index_update()
    tri_bm.faces.index_update()
    coords = [v.co.copy() for v in tri_bm.verts]
    tris = [tuple(v.index for v in face.verts) for face in tri_bm.faces]
    tri_bm.free()
    tree = BVHTree.FromPolygons(coords, tris, all_triangles=True, epsilon=0.0) if tris else None
    return coords, tris, tree

def self_screen(coords, tris, tree):
    if tree is None:
        return {'nonadjacent_triangle_overlap_candidates':0,'examples':[]}
    candidates = []
    for a,b in tree.overlap(tree):
        if a >= b or set(tris[a]).intersection(tris[b]):
            continue
        candidates.append((a,b))
    return {'nonadjacent_triangle_overlap_candidates':len(candidates),
        'examples':candidates[:20],
        'method':f'BVHTree.overlap at epsilon=0 after {WELD_MM} mm weld; exclude triangles sharing a vertex. Candidates only, not robust exact self-intersection certification.'}

def bbox(coords):
    if not coords:
        return None
    lo = [min(v[i] for v in coords) for i in range(3)]
    hi = [max(v[i] for v in coords) for i in range(3)]
    return {'min_mm':lo,'max_mm':hi,'size_mm':[hi[i]-lo[i] for i in range(3)]}

objects, internal = [], {}
depsgraph = bpy.context.evaluated_depsgraph_get()
for o in sorted(scene.objects, key=lambda o:o.name):
    entry = {
        'name':o.name,'type':o.type,'collections':[c.name for c in o.users_collection],
        'hide_render':o.hide_render,'hide_viewport':o.hide_viewport,
        'custom_properties':serial(dict(o.items())),
        'modifiers':[{'name':m.name,'type':m.type,'show_viewport':m.show_viewport,'show_render':m.show_render} for m in o.modifiers],
    }
    if o.type != 'MESH':
        objects.append(entry)
        continue
    excluded = bool(o.get('excluded_from_engine_envelope') or o.get('flow_annotation'))
    entry['physical_concept_scope'] = not excluded
    evaluated = o.evaluated_get(depsgraph)
    me = evaluated.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.transform(bm, matrix=o.matrix_world, verts=list(bm.verts))
    if mm_per_bu != 1:
        for v in bm.verts:
            v.co *= mm_per_bu
    entry['saved_mesh_counts'] = {'vertices':len(o.data.vertices),'edges':len(o.data.edges),'polygons':len(o.data.polygons)}
    entry['mesh_attributes'] = [{'name':a.name,'domain':a.domain,'data_type':a.data_type} for a in o.data.attributes]
    entry['vertex_groups'] = [g.name for g in o.vertex_groups]
    entry['evaluated_raw'] = topology(bm)
    exact_groups = {}
    for v in bm.verts:
        exact_groups.setdefault(tuple(v.co), []).append(v.index)
    entry['exact_duplicate_vertex_groups'] = [{'xyz_mm':xyz,'vertex_ids':ids} for xyz,ids in exact_groups.items() if len(ids)>1]
    entry['world_bbox'] = bbox([v.co for v in bm.verts])
    entry['materials'] = [m.name for m in me.materials if m]
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=WELD_MM)
    entry['welded_analysis_copy'] = topology(bm)
    coords,tris,tree = triangles_from_bmesh(bm)
    entry['welded_analysis_copy']['triangles'] = len(tris)
    entry['self_intersection_screen'] = self_screen(coords,tris,tree)
    internal[o.name] = {'coords':coords,'tris':tris,'tree':tree,'bbox':entry['world_bbox'],'excluded':excluded}
    bm.free()
    evaluated.to_mesh_clear()
    objects.append(entry)
    print('MESH_AUDIT',o.name,entry['evaluated_raw']['vertices'],entry['evaluated_raw']['polygons'],flush=True)

def section(info,x):
    pts, segments, coplanar = [], [], []
    coords,tris = info['coords'],info['tris']
    for tid,tri in enumerate(tris):
        vs = [coords[i] for i in tri]
        ds = [v.x-x for v in vs]
        if min(ds)>TOL_MM or max(ds)<-TOL_MM:
            continue
        if all(abs(d)<=TOL_MM for d in ds):
            coplanar.append(tid)
            pts.extend(vs)
            continue
        hit = []
        for i,j in [(0,1),(1,2),(2,0)]:
            if abs(ds[i])<=TOL_MM:
                hit.append(vs[i])
            if ds[i]*ds[j]<0:
                t=-ds[i]/(ds[j]-ds[i])
                hit.append(vs[i].lerp(vs[j],t))
        unique = []
        for p in hit:
            if not any((p-q).length<TOL_MM for q in unique):
                unique.append(p)
        pts.extend(unique)
        if len(unique)==2:
            segments.append([[float(v) for v in p] for p in unique])
    radii = [math.hypot(v.y,v.z-90) for v in pts]
    return {'x_mm':x,'intersected':bool(pts),'coplanar_triangles':len(coplanar),
        'radius_min_of_sampled_section_points_mm':min(radii) if radii else None,
        'radius_max_of_sampled_section_points_mm':max(radii) if radii else None,
        'segments_mm':segments,
        'coplanar_triangle_ids':coplanar}

def radial_hits(info,x,angle):
    tree=info['tree']
    a=math.radians(angle)
    direction=Vector((0,math.cos(a),math.sin(a)))
    origin=Vector((x,0,90))
    hits=[]
    distance=0.0
    for _ in range(20):
        hit,normal,index,delta=tree.ray_cast(origin+direction*distance,direction,200-distance)
        if hit is None:
            break
        radius=math.hypot(hit.y,hit.z-90)
        hits.append({'radius_mm':radius,'triangle_id':index})
        distance=radius+1e-3
    return hits

stations=[142,146,150,214,460,485,549.999,550,550.001,551,552,600,644,650]
sections = {}
for x in stations:
    selected = {}
    for name,info in internal.items():
        if info['excluded']:
            continue
        b=info['bbox']
        if b['min_mm'][0]-TOL_MM<=x<=b['max_mm'][0]+TOL_MM:
            s=section(info,x)
            if s['intersected']:
                s['radial_ray_hits']={str(a):radial_hits(info,x,a) for a in (0,15,16.5,45,89)}
                selected[name]=s
    sections[str(x)]=selected

radius_checks=[]
duct=internal['Exhaust_duct_illustrative']
for x in (485,550,551,552,600,650):
    expected_inner=74+(51-74)*(x-460)/190
    expected_outer=78+(55-78)*(x-460)/190
    hits=radial_hits(duct,x,15)
    # At axial cap planes, rays can lie on triangles: compare to nearby plane too.
    probe_x=x if x<650 else x-1e-3
    probe=radial_hits(duct,probe_x,15)
    expect_probe=74-23*(probe_x-460)/190
    radius_checks.append({'x_mm':x,'source_inner_radius_mm':expected_inner,'source_outer_radius_mm':expected_outer,
        'saved_mesh_node_angle_deg':15,'saved_mesh_ray_hits_at_station':hits,
        'probe_x_mm':probe_x,'saved_mesh_probe_hits':probe,
        'probe_inner_error_mm':probe[0]['radius_mm']-expect_probe if probe else None,
        'circular_section_facet_apothem_radius_mm':expected_inner*math.cos(math.radians(1.5))})

pair_candidates=[]
physical=[(name,info) for name,info in internal.items() if not info['excluded']]
for (na,a),(nb,b) in itertools.combinations(physical,2):
    ba,bb=a['bbox'],b['bbox']
    if any(ba['max_mm'][i]<bb['min_mm'][i]-TOL_MM or bb['max_mm'][i]<ba['min_mm'][i]-TOL_MM for i in range(3)):
        continue
    pairs=a['tree'].overlap(b['tree'])
    if pairs:
        pair_candidates.append({'object_a':na,'object_b':nb,'surface_triangle_overlap_candidates':len(pairs),'examples':pairs[:5]})

def write_stl(name,filename):
    # ASCII STL stores world mm explicitly in filename; format has no unit field.
    info=internal[name]
    with (out/filename).open('w') as f:
        f.write('solid original_saved_mesh_mm\n')
        for tri in info['tris']:
            vs=[info['coords'][i] for i in tri]
            normal=(vs[1]-vs[0]).cross(vs[2]-vs[0]).normalized()
            f.write('  facet normal '+' '.join(f'{x:.12g}' for x in normal)+'\n    outer loop\n')
            for v in vs:
                f.write('      vertex '+' '.join(f'{x:.12g}' for x in v)+'\n')
            f.write('    endloop\n  endfacet\n')
        f.write('endsolid original_saved_mesh_mm\n')

write_stl('Centrifugal_impeller_backplate_D140','backplate_original_world_mm.stl')
write_stl('Exhaust_duct_illustrative','exhaust_duct_original_half_cutaway_world_mm.stl')

def inside_parity(info,point):
    values=[]
    for vector in [(1,.373,.217),(.183,1,.419),(.387,.271,1)]:
        direction=Vector(vector).normalized()
        origin=Vector(point)
        hits=0
        for _ in range(200):
            location,normal,index,distance=info['tree'].ray_cast(origin,direction,10000)
            if location is None:
                break
            hits+=1
            origin=location+direction*1e-3
        values.append({'direction':vector,'intersections':hits,'odd_inside':hits%2==1})
    return values

witnesses=[]
for point,names in [
    ((146,2,90),('Centrifugal_impeller_backplate_D140','Common_shaft_LINKS_COMPRESSOR_TO_TURBINE')),
    ((214,2,175),('Fuel_connected_manifold_branches_and_inlet','Radial_diffuser_return_path_outer')),
]:
    readings={name:inside_parity(internal[name],point) for name in names}
    witnesses.append({'point_mm':point,'objects':names,'ray_parity':readings,
        'inside_both_by_all_three_directions':all(r['odd_inside'] for rs in readings.values() for r in rs),
        'method_limit':'Three-direction odd/even ray parity on individually closed meshes; sample witness only, not overlap volume calculation or manufacturing assembly judgement.'})

def finite_segment_hits(info,start,end):
    start,end=Vector(start),Vector(end)
    length=(end-start).length
    direction=(end-start).normalized()
    distance=0.0
    readings=[]
    for _ in range(200):
        if distance>=length:
            break
        location,normal,index,delta=info['tree'].ray_cast(start+direction*distance,direction,length-distance)
        if location is None:
            break
        travelled=(location-start).dot(direction)
        readings.append({'xyz_mm':list(location),'distance_from_start_mm':travelled,'triangle_id':index})
        distance=travelled+1e-3
    return readings

fuel_name='Fuel_connected_manifold_branches_and_inlet'
return_name='Radial_diffuser_return_path_outer'
fuel_lumen_points=[]
for y,z in [(.5,174.8),(.5,175),(.5,175.2),(-.5,175)]:
    point=(214,y,z)
    readings={name:inside_parity(internal[name],point) for name in (fuel_name,return_name)}
    fuel_lumen_points.append({'point_mm':point,
        'distance_from_vertical_feed_axis_mm':abs(y),
        'source_feed_bore_radius_mm':1.3,'source_feed_axial_z_range_mm':[170,198],
        'ray_parity':readings,
        'outside_fuel_solid_all_three_directions':all(not r['odd_inside'] for r in readings[fuel_name]),
        'inside_return_shroud_all_three_directions':all(r['odd_inside'] for r in readings[return_name])})
fuel_feed_segments=[]
for y in (.5,0,-.5):
    start,end=(214,y,172),(214,y,180)
    hits={name:finite_segment_hits(info,start,end) for name,info in physical}
    fuel_feed_segments.append({'start_mm':start,'end_mm':end,
        'nonempty_object_hits':{name:values for name,values in hits.items() if values},
        'fuel_solid_hits':hits[fuel_name],
        'return_shroud_hits':hits[return_name],
        'interpretation':('cutaway seam is coplanar; absence of ray hits is not evidence of clearance' if y==0 else 'off-seam segment in source feed bore')})
fuel_probe={'samples':fuel_lumen_points,'segments':fuel_feed_segments,
    'fuel_radial_wall_probe':{'start_mm':[214,.5,175],'end_mm':[224,.5,175],
        'fuel_surface_hits':finite_segment_hits(internal[fuel_name],(214,.5,175),(224,.5,175))},
    'scope':'Local intrusion of the retained positive-y shroud half into the fuel lumen. Negative-y control is in the visual cutaway. This is not a calculation of total passage blockage, leakage, pressure loss or fuel flow. Source geometry is unmodified.'}

by_name={o['name']:o for o in objects}
physical_boxes=[o['world_bbox'] for o in objects if o.get('physical_concept_scope')]
envelope={'min_mm':[min(b['min_mm'][i] for b in physical_boxes) for i in range(3)],
          'max_mm':[max(b['max_mm'][i] for b in physical_boxes) for i in range(3)]}
envelope['size_mm']=[envelope['max_mm'][i]-envelope['min_mm'][i] for i in range(3)]
result={
    'scope':'Saved mesh geometry only; not CFD/FEA, pressure, material, combustion, atomization, thrust, operating RPM, mission, cost or fabrication verification.',
    'source_blend':str(source),'source_blend_sha256_before':before_hash,
    'source_blend_sha256_after':sha256(source),'source_unmodified':before_hash==sha256(source),
    'software':{'blender_version':bpy.app.version_string,'blender_build_hash':str(bpy.app.build_hash),'blender_binary':bpy.app.binary_path,'python_version':sys.version,
        'license':'GNU GPL, Blender overall GPL-3.0-or-later; bundled components vary',
        'license_url':'https://www.blender.org/about/license/',
        'source_url':'https://projects.blender.org/blender/blender/src/tag/v4.3.2',
        'audit_source':str(Path(__file__).resolve())},
    'scene':{'unit_system':scene.unit_settings.system,'scale_length_m_per_bu':scene.unit_settings.scale_length,
        'length_unit':scene.unit_settings.length_unit,'mm_per_blender_unit':mm_per_bu,
        'custom_properties':serial(dict(scene.items())),'objects':len(objects),
        'mesh_objects':len(internal),'physical_concept_mesh_objects':len(physical),'physical_concept_envelope':envelope},
    'method':{'weld_analysis_only_mm':WELD_MM,'section_tolerance_mm':TOL_MM,
        'volume':'BMesh boundary tetrahedral integral after world transform, mm3; signed orientation reported; never a mass estimate.',
        'components':'Per-object vertex-edge connectivity, before and after analysis-only weld. Separate objects are not Boolean-unioned.',
        'intersections':'BVHTree surface-overlap candidates only. Coplanar contact and tangency may be candidates; containment without surface crossing can be missed. Not an exact watertight union or robust self-intersection certificate.',
        'cutaway':'Half-sector shells represent intentional visualization. Their absent half is not evidence that a real manufactured engine leaks.',
        'annotations':'flow_annotation/excluded_from_engine_envelope meshes excluded from physical envelope, pair audit and fluid section audit.',
        'no_save':'Source blend opened read-only in effect; no save operator; original SHA256 checked before and after.',
        'stl':'Selected objects exported from saved mesh triangulation, world coordinates in mm. STL itself has no unit field. No CFD inlet/outlet patches or new fluid domain are implied.'},
    'objects':objects,'duct_radius_checks':radius_checks,
    'inter_object_surface_overlap_candidates':pair_candidates,
    'sample_material_overlap_witnesses':witnesses,
    'fuel_lumen_obstruction_probe':fuel_probe,
    'axial_sections_file':'sections.json','elapsed_seconds':time.time()-start_time,
}
(out/'realmesh_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
(out/'sections.json').write_text(json.dumps(sections,ensure_ascii=False,indent=2),encoding='utf-8')
(out/'fuel_lumen_obstruction_probe.json').write_text(json.dumps(fuel_probe,ensure_ascii=False,indent=2),encoding='utf-8')
csv_columns=['name','physical_concept_scope','vertices','edges','polygons','triangles','boundary_edges','nonmanifold_edges','components','welded_boundary_edges','welded_nonmanifold_edges','welded_components','signed_volume_mm3','area_mm2','self_overlap_candidates','x_min_mm','x_max_mm','size_x_mm','size_y_mm','size_z_mm']
with (out/'realmesh_objects.csv').open('w',newline='',encoding='utf-8-sig') as f:
    writer=csv.DictWriter(f,fieldnames=csv_columns)
    writer.writeheader()
    for o in objects:
        if o['type']!='MESH': continue
        r,w=o['evaluated_raw'],o['welded_analysis_copy']
        writer.writerow({'name':o['name'],'physical_concept_scope':o['physical_concept_scope'],
            'vertices':r['vertices'],'edges':r['edges'],'polygons':r['polygons'],'triangles':w['triangles'],
            'boundary_edges':r['boundary_edges'],'nonmanifold_edges':r['nonmanifold_edges_including_boundary'],
            'components':r['vertex_edge_components'],'welded_boundary_edges':w['boundary_edges'],
            'welded_nonmanifold_edges':w['nonmanifold_edges_including_boundary'],'welded_components':w['vertex_edge_components'],
            'signed_volume_mm3':r['signed_tetrahedral_volume_mm3'],'area_mm2':r['surface_area_mm2'],
            'self_overlap_candidates':o['self_intersection_screen']['nonadjacent_triangle_overlap_candidates'],
            'x_min_mm':o['world_bbox']['min_mm'][0],'x_max_mm':o['world_bbox']['max_mm'][0],
            **dict(zip(('size_x_mm','size_y_mm','size_z_mm'),o['world_bbox']['size_mm']))})
print('AUDIT_COMPLETE',json.dumps({'objects':len(objects),'meshes':len(internal),'physical_meshes':len(physical),'source_unmodified':result['source_unmodified'],'out':str(out),'seconds':result['elapsed_seconds']}),flush=True)
