"""F read-only saved-solid membership, interface dimensions and real-port probes.

Reads frozen SI parameters and saved evaluated triangles. No geometry generation
or primary inspection code imported. Passing probes do not size or validate flow.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ap=argparse.ArgumentParser();ap.add_argument("--blend",type=Path,required=True);ap.add_argument("--parameters",type=Path,required=True);ap.add_argument("--out",type=Path,required=True)
a=ap.parse_args(sys.argv[sys.argv.index("--")+1:]);raw=a.parameters.read_bytes();p=json.loads(raw);ph=hashlib.sha256(raw).hexdigest();before=hashlib.sha256(a.blend.read_bytes()).hexdigest()
bpy.ops.wm.open_mainfile(filepath=str(a.blend));variant=bpy.context.scene["variant"];g=p["geometry"]["variants"][variant];unit=bpy.context.scene.unit_settings.scale_length;dg=bpy.context.evaluated_depsgraph_get()
actual={};trees={};dimension=[]
for o in bpy.context.scene.objects:
    if o.type!="MESH":continue
    e=o.evaluated_get(dg);m=e.to_mesh();points=[e.matrix_world@v.co for v in m.vertices];m.calc_loop_triangles()
    tris=[list(t.vertices) for t in m.loop_triangles]
    trees[o.name]=BVHTree.FromPolygons(points,tris,all_triangles=True,epsilon=0)
    actual[o.name]={"min_m":[min(v[i] for v in points)*unit for i in range(3)],"max_m":[max(v[i] for v in points)*unit for i in range(3)]}
    e.to_mesh_clear()
expected=["Common_shaft_conditional","Compressor_hub_and_solid_backplate","Inlet_and_impeller_shroud","Diffuser_return_front_outer_wall","Diffuser_return_back_inner_wall","Inner_plenum_pressure_wall","Combustor_dome_real_perforations","Combustor_inner_liner_real_perforations","Combustor_outer_liner_real_perforations","Conditional_aft_plenum_inner_closure","Conditional_aft_plenum_outer_closure","Turbine_interface_outer_duct_BOUNDARY_ONLY","Turbine_interface_inner_duct_BOUNDARY_ONLY","Conditional_fixed_area_exhaust_wall","Conditional_exhaust_centerbody"]
expected += ["Packaging_case_segment_"+str(i+1) for i in range(len(g["case"]["breaks_x_m"])-1)]
expected += ["Compressor_main_blade_"+str(i+1).zfill(2) for i in range(g["compressor"]["blade_count"])]
expected += ["Compressor_splitter_blade_"+str(i+1).zfill(2) for i in range(g["compressor"]["splitter_count"])]
expected += ["Fuel_injector_position_hollow_stem_"+str(i+1).zfill(2) for i in range(g["combustor"]["injectors"]["count"])]
if g["case"]["inner_radius_m"]>g["combustor"]["plenum_outer_radius_m"]+1e-8:expected.append("Outer_plenum_pressure_wall")
if "backface_cavity" in g:expected.append("Conditional_backface_stationary_rear_cover")
def check(name,coordinate,edge,target):
    got=actual[name][edge+"_m"][coordinate]
    dimension.append({"object":name,"axis":"xyz"[coordinate],"edge":edge,"actual_m":got,"expected_m":target,"error_m":got-target,"pass":abs(got-target)<=2e-7})
for i,(x0,x1) in enumerate(zip(g["case"]["breaks_x_m"],g["case"]["breaks_x_m"][1:])):
    name="Packaging_case_segment_"+str(i+1);check(name,0,"min",x0);check(name,0,"max",x1)
    ro=g["case"]["inner_radius_m"]+g["case"]["wall_thickness_m"]
    for axis in [1,2]:check(name,axis,"min",-ro);check(name,axis,"max",ro)
for name,x0,x1 in [("Combustor_dome_real_perforations",g["combustor"]["dome_x0_m"],g["combustor"]["dome_x1_m"]),("Combustor_inner_liner_real_perforations",g["combustor"]["dome_x1_m"],g["combustor"]["liner_end_x_m"]),("Combustor_outer_liner_real_perforations",g["combustor"]["dome_x1_m"],g["combustor"]["liner_end_x_m"])]:check(name,0,"min",x0);check(name,0,"max",x1)
if "backface_cavity" in g:
    cavity=g["backface_cavity"];name="Conditional_backface_stationary_rear_cover"
    check(name,0,"min",cavity["rear_cover_x0_m"]);check(name,0,"max",cavity["rear_cover_x1_m"])
    for axis in [1,2]:check(name,axis,"min",-cavity["rear_cover_outer_radius_m"]);check(name,axis,"max",cavity["rear_cover_outer_radius_m"])
def hit(name,start,end):
    start,end=Vector(start)/unit,Vector(end)/unit;delta=end-start
    loc,normal,index,distance=trees[name].ray_cast(start,delta.normalized(),delta.length)
    return loc is not None
probes=[]
bore=None
center_x=g["exhaust"]["centerbody_xr_m"][0][0]
if g["shaft"]["x1_m"]>center_x:
    nominal_gap=g["compressor"]["tip_clearance_m"]
    radius=g["shaft"]["radius_m"]+nominal_gap;endx=g["shaft"]["x1_m"]+nominal_gap
    body=trees["Conditional_exhaust_centerbody"]
    loc,_,_,_=body.ray_cast(Vector((center_x-.001,0,0))/unit,Vector((1,0,0)),(endx-center_x+.01)/unit)
    axial_hit=None if loc is None else loc.x*unit
    loc,_,_,_=body.ray_cast(Vector(((center_x+g["shaft"]["x1_m"])/2,0,0))/unit,Vector((0,1,0)),(radius+.01)/unit)
    radial_hit=None if loc is None else math.hypot(loc.y,loc.z)*unit
    loc,_,_,_=body.ray_cast(Vector((center_x-.001,radius+.0002,0))/unit,Vector((1,0,0)),.01/unit)
    control=None if loc is None else loc.x*unit
    bore={"derivation":"Stationary blind bore from existing shared shaft extent/radius and existing nominal clearance; no free scalar added by verifier","x0_m":center_x,"expected_blind_end_x_m":endx,"expected_nominal_radius_m":radius,"axial_first_hit_x_m":axial_hit,"radial_first_hit_radius_m":radial_hit,"outside_radius_control_first_hit_x_m":control,"pass":axial_hit is not None and radial_hit is not None and control is not None and abs(axial_hit-endx)<2e-7 and abs(radial_hit-radius)<2e-7 and abs(control-center_x)<2e-7,"limit":"Cold geometric gap only; cap/support/seal and hot running clearance remain unresolved."}
b=g["combustor"]
for row in b["hole_rows"]:
    surface=row["surface"];name={"dome":"Combustor_dome_real_perforations","inner":"Combustor_inner_liner_real_perforations","outer":"Combustor_outer_liner_real_perforations"}[surface]
    for j in range(row["count"]):
        theta=math.radians(row["phase_deg"]+360*j/row["count"]);co,si=math.cos(theta),math.sin(theta);d=row["diameter_m"]
        results=[]
        for fraction in [.45,.55]:
            if surface=="dome":
                r=row["center_radius_m"];y,z=r*co-fraction*d*si,r*si+fraction*d*co
                start=(b["dome_x0_m"]-.001,y,z);end=(b["dome_x1_m"]+.001,y,z)
            else:
                x=row["x_m"]+fraction*d;r0=b[surface+"_liner_inner_radius_m"]-.001;r1=b[surface+"_liner_outer_radius_m"]+.001
                start=(x,r0*co,r0*si);end=(x,r1*co,r1*si)
            results.append(hit(name,start,end))
        probes.append({"row":row["name"],"port":j+1,"surface":surface,"expected_center_x_m":row["x_m"],"inner_90_percent_radius_line_hits_metal":results[0],"outer_110_percent_radius_control_hits_metal":results[1],"pass":not results[0] and results[1]})
out={"source":str(a.blend),"source_sha256":before,"source_unchanged":before==hashlib.sha256(a.blend.read_bytes()).hexdigest(),"parameter_sha256":ph,"scene_parameter_sha256":bpy.context.scene.get("parameters_sha256"),"parameter_version_match":ph==bpy.context.scene.get("parameters_sha256"),"variant":variant,"role":bpy.context.scene.get("model_role"),"membership_missing":sorted(set(expected)-set(actual)),"membership_extra":sorted(set(actual)-set(expected)),"dimension_checks":dimension,"shaft_tip_bore_check":bore,"specified_port_checks":probes,"specified_ports_checked":len(probes),"port_probe_failures":sum(not r["pass"] for r in probes),"status":"PASS" if not set(expected)-set(actual) and not set(actual)-set(expected) and all(d["pass"] for d in dimension) and all(r["pass"] for r in probes) and (bore is None or bore["pass"]) and ph==bpy.context.scene.get("parameters_sha256") else "FAIL","limits":["Specified center/90%-radius paths and 110%-radius wall controls test saved openings; they do not exclude arbitrary extra holes, establish exact Cd, or validate massflow.","Eight hollow stems are injector positions; no manifold/pump/spray/swirl/flameholding is established.","Turbine geometry is a boundary duct only; no aerodynamic NGV/turbine blade is included.","This contract check is distinct from rotor-wall clearance and connected fluid-domain adequacy."]}
a.out.write_text(json.dumps(out,indent=2)+"\n");print("F_GEOMETRY_CONTRACT",variant,out["status"],len(actual),len(probes),out["port_probe_failures"])
