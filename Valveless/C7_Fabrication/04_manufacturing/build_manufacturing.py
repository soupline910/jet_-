#!/usr/bin/env python3
"""Rebuild geometric developments and planning ledgers; no hot-design solver.

Run from any cwd: python /absolute/path/build_manufacturing.py
The JSON is a proposed manufacturing supplement. Root C7 parameters remain
authoritative once frozen; disagreement is an error for release, not permission
to alter the original C5 files. All dimensions are mm and pattern units are mm.
"""
import csv
import hashlib
import json
import math
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROPOSAL = HERE / "manufacturing_proposal.json"
REPO = HERE.parents[2]


def master_adapter(master):
    """Convert only explicit frozen-master fields; no physical fallback values."""
    gp=master["gaspath"]
    result={}
    for outkey,inkey in [("chamber","chamber"),("inlet","intake_straight"),("tail","tail")]:
        q=gp[inkey]
        result[outkey]={"id":q["inner_diameter_mm"],"x0":q["x0_mm"],"x1":q["x1_mm"],"y":q["y_mm"],"z":q["z_mm"],"part_id":q["part_id"]}
    for outkey,inkey in [("inlet_cone","intake_transition"),("rear_cone","rear_transition")]:
        q=gp[inkey]
        result[outkey]={"id_small":min(q["inner_diameter_x0_mm"],q["inner_diameter_x1_mm"]),"id_large":max(q["inner_diameter_x0_mm"],q["inner_diameter_x1_mm"]),"axial_length":q["x1_mm"]-q["x0_mm"],"part_id":q["part_id"]}
    q=gp["return_bend"]
    result["return_bend"]={"id":q["inner_diameter_mm"],"clr":q["centerline_radius_mm"],"angle_deg":q["angle_deg"],"part_id":q["part_id"]}
    return result


def dump(name, data):
    (HERE / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def table(name, rows):
    with (HERE / name).open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def cylinder(D, L, t, rho):
    C = math.pi * (D + t)
    return {"inner_diameter_mm": D, "axial_length_mm": L,
            "normal_t_mm": t, "outer_diameter_mm": D+2*t,
            "net_rectangle_axial_mm": L, "net_rectangle_wrap_mm": C,
            "net_mid_surface_area_mm2": C*L,
            "shell_volume_mm3": math.pi*(D*t+t*t)*L,
            "shell_mass_kg": math.pi*(D*t+t*t)*L*rho/1e9}


def cone(ds, dl, L, t, rho):
    rs, rl = ds/2, dl/2
    delta = rl-rs
    s = math.hypot(L, delta)
    co = L/s
    rms, rml = rs+t/(2*co), rl+t/(2*co)
    theta = 2*math.pi*delta/s
    Rsmall, Rlarge = rms*s/delta, rml*s/delta
    a = .5*theta*(Rlarge*Rlarge-Rsmall*Rsmall)
    dr = t/co
    V = math.pi*L*((rs+rl)*dr+dr*dr)
    return {"inner_diameter_small_mm": ds, "inner_diameter_large_mm": dl,
            "axial_length_mm": L, "normal_t_mm": t,
            "half_angle_deg": math.degrees(math.atan2(delta,L)),
            "cos_half_angle": co, "slant_length_mm": s,
            "mid_radius_small_mm": rms, "mid_radius_large_mm": rml,
            "outer_diameter_small_at_axial_trim_plane_mm": ds+2*dr,
            "outer_diameter_large_at_axial_trim_plane_mm": dl+2*dr,
            "mid_surface_sector_inner_radius_mm": Rsmall,
            "mid_surface_sector_outer_radius_mm": Rlarge,
            "mid_surface_sector_angle_deg": math.degrees(theta),
            "mid_surface_small_arc_mm": Rsmall*theta,
            "mid_surface_large_arc_mm": Rlarge*theta,
            "net_mid_surface_area_mm2": a,
            "shell_volume_mm3": V, "shell_mass_kg": V*rho/1e9,
            "outside_radial_step_to_same_t_cylinder_mm": t*(1/co-1),
            "normal_thickness_if_mistakenly_radial_t_mm": t*co}


def bend(D, R, angle, t, rho):
    ar = math.radians(angle)
    L = R*ar
    V = math.pi*((D/2+t)**2-(D/2)**2)*L
    return {"inner_diameter_mm": D, "normal_t_nominal_mm": t,
            "outside_diameter_nominal_mm": D+2*t, "clr_mm": R,
            "bend_angle_deg": angle, "centerline_arc_mm": L,
            "leg_spacing_mm": 2*R, "CLR_over_OD": R/(D+2*t),
            "OD_over_t": (D+2*t)/t,
            "shell_volume_mm3": V, "shell_mass_kg": V*rho/1e9,
            "flat_development": None,
            "stock_tube_cut_length_mm": None,
            "stock_length_reason": "centerline_arc is finished geometry only; grip, tangent excess, forming elongation and trimming are supplier-process variables"}


def arc_points(R, a0, a1, n=1800):
    return [(R*math.cos(a0+(a1-a0)*i/n), R*math.sin(a0+(a1-a0)*i/n)) for i in range(n+1)]


def sector_profile(ri, ro, angle, offset=0.0):
    """Exact circular arc + offset straight edge profile, using miter joins."""
    half = math.radians(angle)/2
    Ri, Ro = ri-offset, ro+offset
    hi = half+math.asin(offset/Ri)
    ho = half+math.asin(offset/Ro)
    return {"ri": Ri, "ro": Ro, "hi": hi, "ho": ho,
            "outer_start": (Ro*math.cos(-ho),Ro*math.sin(-ho)),
            "outer_end": (Ro*math.cos(ho),Ro*math.sin(ho)),
            "inner_start": (Ri*math.cos(-hi),Ri*math.sin(-hi)),
            "inner_end": (Ri*math.cos(hi),Ri*math.sin(hi))}


def profile_points(p):
    return arc_points(p["ro"],-p["ho"],p["ho"]) + arc_points(p["ri"],p["hi"],-p["hi"])


def polygon_area(pts):
    return abs(sum(x*y1-x1*y for (x,y),(x1,y1) in zip(pts,pts[1:]+pts[:1])))/2


def dxf_line(layer, p0, p1):
    return ["0","LINE","8",layer,"10",f"{p0[0]:.9f}","20",f"{p0[1]:.9f}","30","0","11",f"{p1[0]:.9f}","21",f"{p1[1]:.9f}","31","0"]


def dxf_arc(layer, r, a0, a1):
    return ["0","ARC","8",layer,"10","0","20","0","30","0","40",f"{r:.9f}","50",f"{math.degrees(a0)%360:.9f}","51",f"{math.degrees(a1)%360:.9f}"]


def write_dxf(name, entities, note, note_y, master_sha):
    # AC1015 supports INSUNITS; 4=millimetres. NET_GEOMETRY is geometric net,
    # TRIM_ALLOWANCE is sacrificial stock. No kerf compensation is encoded.
    data=["999",f"Root C7 master SHA256 {master_sha}","999","Nominal reference only; sheet/kerf/weld coupon required","0","SECTION","2","HEADER","9","$ACADVER","1","AC1015","9","$INSUNITS","70","4","9","$MEASUREMENT","70","1","0","ENDSEC","0","SECTION","2","TABLES","0","TABLE","2","LAYER","5","1000","70","5"]
    for layer,color in [("0",7),("NET_GEOMETRY",7),("TRIM_ALLOWANCE",5),("DIMENSIONS",3),("TEXT",7)]:
        data.extend(["0","LAYER","2",layer,"70","0","62",str(color),"6","CONTINUOUS"])
    data.extend(["0","ENDTAB","0","ENDSEC","0","SECTION","2","ENTITIES"])
    for e in entities:data.extend(e)
    data.extend(["0","TEXT","8","TEXT","10","0","20",str(note_y),"30","0","40","3","1",note,"0","ENDSEC","0","EOF"])
    (HERE/"patterns"/(name+".dxf")).write_text("\n".join(data)+"\n", encoding="ascii")


def sector_svg_path(p):
    a,b,c,d=p["outer_start"],p["outer_end"],p["inner_end"],p["inner_start"]
    large_o=int(2*p["ho"]>math.pi)
    large_i=int(2*p["hi"]>math.pi)
    return (f'M {a[0]:.9f} {a[1]:.9f} A {p["ro"]:.9f} {p["ro"]:.9f} 0 {large_o} 1 {b[0]:.9f} {b[1]:.9f} '
            f'L {c[0]:.9f} {c[1]:.9f} A {p["ri"]:.9f} {p["ri"]:.9f} 0 {large_i} 0 {d[0]:.9f} {d[1]:.9f} Z')


def svg_document(name, bounds, geometry, notes, master_sha):
    xmin,ymin,xmax,ymax=bounds
    notes=[line for note in notes for line in textwrap.wrap(note,width=76)]
    width,height=xmax-xmin+40,ymax-ymin+80+max(0,len(notes)-2)*4
    lines=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.9f}mm" height="{height:.9f}mm" viewBox="0 0 {width:.9f} {height:.9f}">',
           f'<metadata>Root C7 master SHA256 {master_sha}; millimetres; nominal reference only.</metadata>',
           '<rect width="100%" height="100%" fill="white"/>',
           f'<text x="10" y="8" font-size="3.2" font-family="sans-serif">{name}: MID-SURFACE PATTERN, mm, SCALE 1:1</text>',
           '<text x="10" y="14" font-size="2.8" font-family="sans-serif">Black: nominal net | Blue: 3 mm trim stock</text>',
           '<text x="10" y="18" font-size="2.8" font-family="sans-serif">PROPOSED: kerf and weld shrinkage UNCALIBRATED</text>',
           f'<g transform="translate({20-xmin:.9f} {28+ymax:.9f}) scale(1 -1)" fill="none" stroke-width="0.20">',geometry,'</g>']
    for i,note in enumerate(notes):
        lines.append(f'<text x="10" y="{height-38-max(0,len(notes)-2)*4+i*4:.9f}" font-size="2.8" font-family="sans-serif">{note}</text>')
    lines.extend([f'<path d="M 10 {height-18:.9f} h 100 m -100 -2 v 4 m 100 -4 v 4" stroke="black" fill="none" stroke-width="0.2"/>',
                  f'<text x="10" y="{height-8:.9f}" font-size="2.8" font-family="sans-serif">100 mm check. Print 100%; no fit-to-page.</text>','</svg>'])
    (HERE/"patterns"/(name+".svg")).write_text("\n".join(lines)+"\n",encoding="utf-8")


def main():
    p=json.loads(PROPOSAL.read_text(encoding="utf-8"))
    mf=REPO/p["root_parameter_path"]
    sha=hashlib.sha256(mf.read_bytes()).hexdigest()
    if sha != p["root_parameter_sha256"]:
        raise ValueError("Root master changed: review this supplement before regeneration")
    master=json.loads(mf.read_text(encoding="utf-8"))
    geom=master_adapter(master)
    t=master["fabrication"]["wall_nominal_mm"]
    rho=master["fabrication"]["material_density_kg_m3_at_20C"]
    allowance=master["fabrication"]["trim_allowance_mm"]
    assert master["fabrication"]["neutral_fraction"] == .5
    assert p["proposed_cold_tolerances"] == master["proposed_cold_tolerances"]
    parts={}
    (HERE/"patterns").mkdir(exist_ok=True)
    for key in ["chamber","inlet","tail"]:
        g=geom[key]
        parts[key]=cylinder(g["id"],g["x1"]-g["x0"],t,rho)
    for key in ["inlet_cone","rear_cone"]:
        g=geom[key]
        parts[key]=cone(g["id_small"],g["id_large"],g["axial_length"],t,rho)
    b=geom["return_bend"]
    parts["return_bend"]=bend(b["id"],b["clr"],b["angle_deg"],t,rho)
    blank_rows=[]
    for key in ["chamber","inlet","tail"]:
        g=parts[key];L,C=g["net_rectangle_axial_mm"],g["net_rectangle_wrap_mm"]
        pts=[(0,0),(L,0),(L,C),(0,C)]
        bpts=[(-allowance,-allowance),(L+allowance,-allowance),(L+allowance,C+allowance),(-allowance,C+allowance)]
        entities=[]
        for layer,q in [("NET_GEOMETRY",pts),("TRIM_ALLOWANCE",bpts)]:
            for a,bb in zip(q,q[1:]+q[:1]):entities.append(dxf_line(layer,a,bb))
        note="PROPOSED NET / 3mm TRIM; NO KERF OR SHRINKAGE RELEASE"
        if key=="chamber":note+="; P001 SERVICE HOLE6 POST-FORM AT X245 TOP; SEE PART DRAWING"
        write_dxf(key,entities,note,C+12,sha)
        svg=(f'<rect x="{-allowance}" y="{-allowance}" width="{L+2*allowance:.9f}" height="{C+2*allowance:.9f}" stroke="#176cc4"/>'
             f'<rect x="0" y="0" width="{L:.9f}" height="{C:.9f}" stroke="black"/>')
        notes=[f'Net axial x wrap = {L:.6f} x {C:.6f}; nominal normal wall {t:.3f}',
               f'Blank axial x wrap = {L+2*allowance:.6f} x {C+2*allowance:.6f}; butt seam, no overlap']
        if key=="chamber":notes.append('P001: drill nominal hole6 AFTER FORMING at X245, top +Z; see part drawing. Final fit from coupon.')
        svg_document(key,(-allowance,-allowance,L+allowance,C+allowance),svg,notes,sha)
        blank_rows.append({"part":key,"pattern_type":"rectangle","net_axial_or_sector_slant_mm":L,"net_wrap_or_angle_deg":C,
                           "net_area_mm2":L*C,"blank_width_mm":L+2*allowance,"blank_height_mm":C+2*allowance,
                           "blank_area_mm2":(L+2*allowance)*(C+2*allowance),"blank_area_method":"exact_rectangle",
                           "kerf_mm":"UNMEASURED","weld_shrinkage_mm":"UNMEASURED"})
    for key in ["inlet_cone","rear_cone"]:
        g=parts[key]
        ri,ro,angle=[g[x] for x in ["mid_surface_sector_inner_radius_mm","mid_surface_sector_outer_radius_mm","mid_surface_sector_angle_deg"]]
        net=sector_profile(ri,ro,angle)
        blank=sector_profile(ri,ro,angle,allowance)
        entities=[]
        for layer,q in [("NET_GEOMETRY",net),("TRIM_ALLOWANCE",blank)]:
            entities.extend([dxf_arc(layer,q["ro"],-q["ho"],q["ho"]),dxf_line(layer,q["outer_end"],q["inner_end"]),dxf_arc(layer,q["ri"],-q["hi"],q["hi"]),dxf_line(layer,q["inner_start"],q["outer_start"])])
        write_dxf(key,entities,"PROPOSED TRUE NORMAL-t CONE; FINISH X-NORMAL END TRIMS",ro+14,sha)
        points=profile_points(blank)
        bounds=(min(x for x,y in points),min(y for x,y in points),max(x for x,y in points),max(y for x,y in points))
        svg=f'<path d="{sector_svg_path(blank)}" stroke="#176cc4"/><path d="{sector_svg_path(net)}" stroke="black"/>'
        svg_document(key,bounds,svg,[f'Net sector Ri {ri:.6f}, Ro {ro:.6f}, angle {angle:.6f} deg',
                                      '3 mm offset blank: trim both seam edges and both axial ends after forming'],sha)
        g["blank_offset_geometry"]=blank
        g["blank_bounding_box_mm"]=bounds
        blank_rows.append({"part":key,"pattern_type":"annular_sector","net_axial_or_sector_slant_mm":g["slant_length_mm"],"net_wrap_or_angle_deg":angle,
                           "net_area_mm2":g["net_mid_surface_area_mm2"],"blank_width_mm":bounds[2]-bounds[0],"blank_height_mm":bounds[3]-bounds[1],
                           "blank_area_mm2":polygon_area(points),"blank_area_method":"1800_chords_per_arc_numerical_polygon_with_exact_arc_DXF",
                           "kerf_mm":"UNMEASURED","weld_shrinkage_mm":"UNMEASURED"})
    table("pattern_net_and_blank.csv",blank_rows)
    sens=[]
    for thick in [.8,1.0,1.2,1.5,2.0,3.0,4.0]:
        for key in ["chamber","inlet","tail"]:
            g=geom[key];q=cylinder(g["id"],g["x1"]-g["x0"],thick,rho)
            sens.append({"part":key,"normal_t_mm":thick,"cylinder_wrap_mm":q["net_rectangle_wrap_mm"],"sector_Rsmall_mm":"","sector_Rlarge_mm":"","sector_angle_deg":"","mass_kg":q["shell_mass_kg"]})
        for key in ["inlet_cone","rear_cone"]:
            g=geom[key];q=cone(g["id_small"],g["id_large"],g["axial_length"],thick,rho)
            sens.append({"part":key,"normal_t_mm":thick,"cylinder_wrap_mm":"","sector_Rsmall_mm":q["mid_surface_sector_inner_radius_mm"],"sector_Rlarge_mm":q["mid_surface_sector_outer_radius_mm"],"sector_angle_deg":q["mid_surface_sector_angle_deg"],"mass_kg":q["shell_mass_kg"]})
        q=bend(b["id"],b["clr"],b["angle_deg"],thick,rho)
        sens.append({"part":"return_bend","normal_t_mm":thick,"cylinder_wrap_mm":"","sector_Rsmall_mm":"","sector_Rlarge_mm":"","sector_angle_deg":"","mass_kg":q["shell_mass_kg"]})
    table("thickness_sensitivity.csv",sens)
    checks=[]
    for key in ["inlet_cone","rear_cone"]:
        q=parts[key]
        theta=math.radians(q["mid_surface_sector_angle_deg"])
        # Independent inverse consistency and Simpson integration of the clipped
        # normal-offset conical shell. This verifies geometry arithmetic only.
        L=q["axial_length_mm"];rs=q["inner_diameter_small_mm"]/2;rl=q["inner_diameter_large_mm"]/2
        dr=t/q["cos_half_angle"]
        n=1000
        def area(x):
            r=rs+(rl-rs)*x/L
            return math.pi*((r+dr)**2-r*r)
        simpson=L/(3*n)*(area(0)+area(L)+sum((4 if i%2 else 2)*area(L*i/n) for i in range(1,n)))
        for label,value,tol in [
            ("small_arc_vs_mid_circumference_mm",abs(q["mid_surface_sector_inner_radius_mm"]*theta-2*math.pi*q["mid_radius_small_mm"]),1e-9),
            ("large_arc_vs_mid_circumference_mm",abs(q["mid_surface_sector_outer_radius_mm"]*theta-2*math.pi*q["mid_radius_large_mm"]),1e-9),
            ("inverse_axial_length_mm",abs((q["mid_surface_sector_outer_radius_mm"]-q["mid_surface_sector_inner_radius_mm"])*q["cos_half_angle"]-L),1e-9),
            ("shell_volume_vs_independent_Simpson_relative",abs(simpson-q["shell_volume_mm3"])/q["shell_volume_mm3"],1e-10)]:
            checks.append({"part":key,"check":label,"error":value,"tolerance":tol,"status":"PASS" if value<tol else "FAIL"})
    if not all(q["status"]=="PASS" for q in checks):raise ArithmeticError(checks)
    total=sum(g["shell_mass_kg"] for g in parts.values())
    svc=master["service_interface"]
    assert svc["axis"]=="+Z" and svc["enabled"] is True
    # The service-hole cut runs through the upper chamber wall only. Integrate
    # its circular XY footprint against the exact two-cylinder height difference.
    # A y=a*sin(theta) substitution removes endpoint square-root singularities.
    chamber=geom["chamber"]
    inner_r=chamber["id"]/2
    hole_r=svc["nominal_chamber_hole_diameter_mm"]/2
    assert svc["axis_y_mm"]==chamber["y"]
    assert svc["tip_z_mm"]<chamber["z"]+inner_r
    assert svc["end_z_mm"]>chamber["z"]+inner_r+t
    N=2000
    step=math.pi/N
    def hole_integrand(theta):
        y=hole_r*math.sin(theta)
        return 2*hole_r**2*math.cos(theta)**2*(math.sqrt((inner_r+t)**2-y*y)-math.sqrt(inner_r**2-y*y))
    hole_volume=step/3*(hole_integrand(-math.pi/2)+hole_integrand(math.pi/2)+sum((4 if i%2 else 2)*hole_integrand(-math.pi/2+i*step) for i in range(1,N)))
    stub_volume=math.pi*((svc["outer_diameter_mm"]/2)**2-(svc["inner_diameter_mm"]/2)**2)*(svc["end_z_mm"]-svc["tip_z_mm"])
    cap_volume=math.pi*(svc["cap_diameter_mm"]/2)**2*(svc["cap_z1_mm"]-svc["cap_z0_mm"])
    mass_scope={"six_unperforated_shells_kg":total,"service_hole_removed_volume_mm3":hole_volume,"service_hole_method":"2000_interval_Simpson_after_y=a_sin_theta_substitution; nominal_geometry_only","P007_full_stub_volume_mm3":stub_volume,"P008_cap_volume_mm3":cap_volume,"P007_radial_wall_mm":(svc["outer_diameter_mm"]-svc["inner_diameter_mm"])/2,"eight_finished_nominal_parts_without_weld_beads_kg":total+(stub_volume+cap_volume-hole_volume)*rho/1e9,"physical_mass_measured":False}
    for key,g in parts.items():g["part_id"]=geom[key]["part_id"]
    dump("geometric_developments.json",{"status":"GEOMETRY_ONLY_NO_HOT_OR_PROCESS_RELEASE","root_master_path":p["root_parameter_path"],"root_master_sha256":sha,"root_master_revision":master["revision"],"proposal_sha256":hashlib.sha256(PROPOSAL.read_bytes()).hexdigest(),"units":"mm","normal_t_mm":t,"rho_kg_m3":rho,"parts":parts,"sum_primary_six_shell_parts_mass_kg":total,"primary_six_mass_scope":"unperforated_primary_shells_before_service_hole_machining; not finished8partCAD mass","mass_scope_detail":mass_scope,"mass_excludes":["service_stub_and_cap_and_service_hole_subtraction_in_primary_six_sum","weld_filler_and_reinforcement","mounts_and_fixtures","fuel_ignition_and_feed_hardware","forming_thinning_and_thickening","trim_and_purchase_scrap"]})
    dump("drawing_pattern_catalog.json",{"root_master_path":p["root_parameter_path"],"root_master_sha256":sha,"units":"mm","scale":"1:1 in DXF modelspace and SVG physical dimensions","layers":master["fabrication"]["flat_pattern_layers"],"status":master["fabrication"]["flat_pattern_release"],"patterns":[{"part_id":geom[key]["part_id"],"name":key,"dxf":f"patterns/{key}.dxf","svg":f"patterns/{key}.svg","dimensions_ref":f"geometric_developments.json#/parts/{key}","post_form_machining":"nominal diameter6 hole at master service-interface axis after forming; see P001 part drawing" if key=="chamber" else None} for key in ["chamber","rear_cone","tail","inlet_cone","inlet"]],"nondevelopable_part":{"part_id":"P003","reason":"true torus cannot be flattened exactly without stretch; procure or form continuous bend"},"other_parts":{"P007":"OD6 ID3 wall1.5 independently from its own OD/ID; lathe/verified tube process","P008":"OD6 axial1mm disk independently from its own end planes; permanent TIG edge-seal cold candidate, process qualification HOLD"}})
    dump("arithmetic_verification.json",{"scope":"GEOMETRIC_DEVELOPMENT_ARITHMETIC_ONLY","root_master_path":p["root_parameter_path"],"root_master_sha256":sha,"root_master_revision":master["revision"],"checks":checks,"hot_structural_or_acoustic_validation":False,"gas_and_metal_temperatures_known":False,"welding_procedure_qualified":False})
    rows=[]
    for Tc,alpha in [(600,18.8e-6),(800,19.4e-6),(1000,20e-6)]:
        for label,L in [("support_station_separation",644),("fixed_station_to_tail_mouth",1092),("U_leg_spacing",180),("tail_straight",1275)]:
            rows.append({"scenario":"uniform_metal_temperature_reference_only_not_actual","reference_C":20,"scenario_metal_C":Tc,"alpha_mean_20_to_T_per_K":alpha,"feature":label,"reference_length_mm":L,"free_growth_mm":alpha*(Tc-20)*L,"source":"S01_Table14","actual_slider_travel_requirement":"UNDETERMINED"})
    table("conditional_free_growth.csv",rows)
    cost=p["cost_model_assumptions"]
    assert cost["sheet_t_mm"]==master["fabrication"]["sheet_nominal_purchased_thickness_mm"]
    sheetmass=cost["sheet_billable_area_m2"]*master["fabrication"]["sheet_nominal_purchased_thickness_mm"]*.001*cost["sheet_density_kg_m3"]
    rows=[]
    q=cost["sheet_unit_KRW_per_kg_low_high"]
    rows.append({"item":"310S_sheet_cut_blanks_and_coupon_stock","quantity_basis":f'{cost["sheet_billable_area_m2"]} m2 x {cost["sheet_t_mm"]} mm = {sheetmass:.3f} kg assumed billable',"low_KRW_ex_VAT":sheetmass*q[0],"high_KRW_ex_VAT":sheetmass*q[1],"basis":"planning_assumption_not_quote_not_availability_evidence"})
    for key in ["U_bend_lump_sum","rolling_outsource","TIG_consumables","fixture_material","inspection","delivery"]:
        q=cost[key+"_KRW_low_high"]
        rows.append({"item":key,"quantity_basis":"one_lot_assumed","low_KRW_ex_VAT":q[0],"high_KRW_ex_VAT":q[1],"basis":"planning_assumption_not_quote_not_availability_evidence"})
    low=sum(r["low_KRW_ex_VAT"] for r in rows);high=sum(r["high_KRW_ex_VAT"] for r in rows)
    table("procurement_cost_assumptions.csv",rows)
    dump("procurement_cost_summary.json",{"status":"PLANNING_ASSUMPTIONS_NOT_VENDOR_QUOTES","root_master_sha256":sha,"root_master_revision":master["revision"],"sheet_nominal_t_mm":cost["sheet_t_mm"],"assumed_sheet_billable_mass_kg":sheetmass,"net_VAT_exclusive_low_high_KRW":[low,high],"if_VAT_10pct_total_low_high_KRW":[low*1.1,high*1.1],"current_user_budget_target_KRW":master["user_requirements"]["budget_target_KRW"],"headroom_below_target_in_low_material_scenario_KRW":master["user_requirements"]["budget_target_KRW"]-low*1.1,"budget_preference":master["user_requirements"]["budget_preference"],"excluded":cost["excluded"],"stock_and_leadtime_verified":False,"complete_functional_system_cost_known":False,"R1_recost_scope":cost["R1_recost_scope"]})
    fullfile=HERE/"full_system_cost_matrix.csv"
    with fullfile.open(encoding="utf-8-sig",newline="") as f:
        matrix=list(csv.DictReader(f))
    primarylow=sum(r["low_KRW_ex_VAT"] for r in rows[:4])*1.1
    primaryhigh=sum(r["high_KRW_ex_VAT"] for r in rows[:4])*1.1
    for r in matrix:
        if r["category"]=="F01":r.update({"cash_low_KRW_incl_assumed10pctVAT":primarylow,"cash_high_KRW_incl_assumed10pctVAT":primaryhigh,"evidence":"R1 t1.5mm 판재질량 재계산; 나머지 외주단가는 미견적 가정 유지"})
        if r["category"]=="F02":r.update({"cash_low_KRW_incl_assumed10pctVAT":low*1.1-primarylow,"cash_high_KRW_incl_assumed10pctVAT":high*1.1-primaryhigh})
        if r["category"]=="F03":r.update({"cash_low_KRW_incl_assumed10pctVAT":low*1.1,"cash_high_KRW_incl_assumed10pctVAT":high*1.1})
    table("full_system_cost_matrix.csv",matrix)
    ledger=[]
    for srcid,name,url,scope in [
        ("S01","S01_outokumpu_therma.md","https://www.outokumpu.com/-/media/files/products/therma/outokumpu_therma_range_datasheet.pdf?revision=93200d98-2917-43cb-928f-031c3b4a53e1&modified=20221122121854","Therma primary datasheet extracted text. Tables1/2/14/16/17 and fabrication; 1050C is air guidance only. No original PDF binary or page-image verification claimed."),
        ("S02","S02_alleima_253ma.md","https://www.alleima.com/en/technical-center/material-datasheets/tube-and-pipe-seamless/alleima-253-ma/","Primary seamless-tube 253MA comparison updated2025-05-09; does not qualify 310S sheet or its weld parameters.")]:
        f=HERE/"sources"/name
        ledger.append({"id":srcid,"url":url,"retrieved_UTC_date":"2026-10-30","snapshot":str(f.relative_to(HERE)),"snapshot_sha256":hashlib.sha256(f.read_bytes()).hexdigest(),"scope":scope,"purchased_lot_certificate":False})
    dump("source_ledger.json",ledger)
    artifacts=[]
    for f in sorted(HERE.rglob("*")):
        if not f.is_file() or f.name=="artifact_manifest.json" or "__pycache__" in f.parts:
            continue
        artifacts.append({"path":str(f.relative_to(HERE)),"sha256":hashlib.sha256(f.read_bytes()).hexdigest(),"bytes":f.stat().st_size})
    dump("artifact_manifest.json",{"root_master_path":p["root_parameter_path"],"root_master_sha256":sha,"generator":"build_manufacturing.py","release":"NOMINAL_COLD_GEOMETRY_AND_PROCESS_PROPOSALS_ONLY","artifacts":artifacts})
    print(json.dumps({"status":"rebuilt_geometric_developments_and_planning_ledgers","normal_t_mm":t,"six_shell_parts_mass_kg":total,"arithmetic_checks":len(checks),"arithmetic_result":"PASS","hot_release":False,"cost_assumptions_incl_VAT_low_high_KRW":[low*1.1,high*1.1]},ensure_ascii=False))


if __name__ == "__main__":
    main()
