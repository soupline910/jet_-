"""Read-only saved-mesh rotor/stationary-wall surface intersection screen."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ap=argparse.ArgumentParser();ap.add_argument("--blend",type=Path,required=True);ap.add_argument("--out",type=Path,required=True)
ap.add_argument("--all-stators",action="store_true",help="Treat all non-rotor physical mesh members as stationary for a frame-assumption screen")
a=ap.parse_args(sys.argv[sys.argv.index("--")+1:]);before=hashlib.sha256(a.blend.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(a.blend));dg=bpy.context.evaluated_depsgraph_get();scale=bpy.context.scene.unit_settings.scale_length
def tree(obj):
    e=obj.evaluated_get(dg);m=e.to_mesh();m.calc_loop_triangles()
    points=[e.matrix_world@v.co for v in m.vertices];faces=[list(t.vertices) for t in m.loop_triangles]
    result=BVHTree.FromPolygons(points,faces,all_triangles=True,epsilon=0.)
    e.to_mesh_clear();return result,points
walls=[o for o in bpy.context.scene.objects if o.type=="MESH" and o.name in ["Inlet_and_impeller_shroud","Diffuser_return_front_outer_wall","Diffuser_return_back_inner_wall","Conditional_backface_stationary_rear_cover"]]
blades=[o for o in bpy.context.scene.objects if o.type=="MESH" and ((o.name.startswith("Compressor_") and "_blade_" in o.name) or o.name in ["Compressor_hub_and_solid_backplate","Common_shaft_conditional"])]
if a.all_stators:walls=[o for o in bpy.context.scene.objects if o.type=="MESH" and o not in blades]
rows=[]
directions=[Vector(v).normalized() for v in [(1,.371,.529),(.227,1,.613),(.413,.197,1)]]
def inside(tree,point):
    votes=[]
    for direction in directions:
        origin=point.copy();hits=0
        for _ in range(100):
            location,normal,index,distance=tree.ray_cast(origin,direction,10/scale)
            if location is None:break
            hits+=1;origin=location+direction*(1e-8/scale)
        votes.append(hits%2==1)
    return votes
for wall in walls:
    wt,wallpoints=tree(wall)
    wall_bounds=[(min(q[i] for q in wallpoints),max(q[i] for q in wallpoints)) for i in range(3)]
    for blade in blades:
        bt,points=tree(blade);pairs=wt.overlap(bt)
        rotor_bounds=[(min(q[i] for q in points),max(q[i] for q in points)) for i in range(3)]
        distances=[hit[3]*scale for p in points if (hit:=wt.find_nearest(p)) is not None]
        candidates=[]
        for p in points:
            hit=wt.find_nearest(p)
            in_bounds=all(wall_bounds[i][0]-1e-10<=p[i]<=wall_bounds[i][1]+1e-10 for i in range(3))
            if in_bounds and hit and (p-hit[0]).dot(hit[1])*scale < -1e-7:
                votes=inside(wt,p)
                if all(votes):candidates.append({"world_point_m":[float(x*scale) for x in p],"distance_to_wall_surface_m":hit[3]*scale,"ray_inside_votes":votes})
        reverse=[]
        if pairs:
            for p in wallpoints:
                hit=bt.find_nearest(p)
                in_bounds=all(rotor_bounds[i][0]-1e-10<=p[i]<=rotor_bounds[i][1]+1e-10 for i in range(3))
                if in_bounds and hit and (p-hit[0]).dot(hit[1])*scale < -1e-7 and all(inside(bt,p)):
                    reverse.append({"world_point_m":[float(x*scale) for x in p],"distance_to_rotor_surface_m":hit[3]*scale})
        rows.append({"blade":blade.name,"wall":wall.name,"triangle_surface_intersection_pairs":len(pairs),"minimum_blade_vertex_to_wall_surface_m":min(distances),"blade_vertices_inside_wall_confirmed_three_rays":len(candidates),"wall_vertices_inside_rotor_confirmed_three_rays":len(reverse),"inside_samples":candidates[:3],"reverse_inside_samples":reverse[:3],"interpretation":"Surface intersection and confirmed interior vertices are cold mesh interference screens; nearest vertex distance is not a certified running clearance."})
out={"source":str(a.blend),"source_sha256":before,"source_unchanged":before==hashlib.sha256(a.blend.read_bytes()).hexdigest(),"parameters_sha256":bpy.context.scene.get("parameters_sha256"),"all_non_rotor_members_assumed_stationary":a.all_stators,"rows":rows,"any_surface_intersections":any(r["triangle_surface_intersection_pairs"] for r in rows),"scope":"Actual saved triangles; no design-generator import. Root/backplate attachments are not tested. Cold geometry only, not manufacturing/hot running clearance. The all-stators option exposes any unresolved frame assignments rather than authorizing a frame."}
a.out.write_text(json.dumps(out,indent=2)+"\n");print("F_BVH_SCREEN",out["any_surface_intersections"],sum(r["triangle_surface_intersection_pairs"] for r in rows))
