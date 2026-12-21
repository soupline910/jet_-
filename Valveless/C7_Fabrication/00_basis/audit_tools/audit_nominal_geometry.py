#!/usr/bin/env python3
"""Replay Valveless nominal dimensions and C6 saved evaluated world triangles.

Run from any directory; reads C5/C6 only and writes the five named C7 basis files.
Uses independent elementary geometry and tetrahedron sums, not C5/C6 audit code.
No Blender invocation, geometry change, manufacturing tolerance, or fuel selection.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[4]
DEFAULT_OUT = Path(__file__).resolve().parents[1]
PARAMETERS = Path("Valveless/C5_Integrated_Pulsejet/shared/parameters.json")
EXPECTED_PARAMETER_SHA = "abb802ff587a17f38d548d365171625064bcc04f59b475b85d60a0306cccaafa"
SOURCE_GEOMETRY = Path("Valveless/C5_Integrated_Pulsejet/06_geometry")
C6_GEOMETRY = Path("Valveless/C6_Verification/geometry")
MM = 1000.0
MM2 = 1e6
MM3 = 1e9


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def bbox(lo, hi):
    return {"min_mm": list(lo), "max_mm": list(hi), "size_mm": [b - a for a, b in zip(lo, hi)]}


def union_bbox(boxes):
    return bbox([min(b["min_mm"][k] for b in boxes) for k in range(3)],
                [max(b["max_mm"][k] for b in boxes) for k in range(3)])


def cylinder_volume(length, radius):
    return math.pi * radius**2 * length


def frustum_volume(length, a, b):
    return math.pi * length * (a*a + a*b + b*b) / 3.0


def source_mm(obj):
    """Convert dimension names ending _m to _mm; retain all other source fields."""
    if isinstance(obj, dict):
        return {(k[:-2] + "_mm" if k.endswith("_m") else k):
                (v * MM if k.endswith("_m") and isinstance(v, (int, float)) else source_mm(v))
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [source_mm(x) for x in obj]
    return obj


def disk_sphere_height_integral(a: float, radius: float, order: int = 64) -> float:
    """Integral over disk u²+v²<=a² of sqrt(radius²-v²) dA, in SI.

    After v=a*sin(theta), evaluate the smooth one-dimensional exact integral by
    Gauss-Legendre quadrature. 32/64 order agreement is reported, not assumed.
    """
    x, w = np.polynomial.legendre.leggauss(order)
    theta = x * math.pi / 2.0
    integrand = 2*a*a*np.cos(theta)**2*np.sqrt(radius*radius-a*a*np.sin(theta)**2)
    return float(np.dot(w, integrand) * math.pi / 2.0)


def service_corrections(c, f, order=64):
    a, b = f["outer_radius_m"], f["inner_radius_m"]
    A, B = math.pi*a*a, math.pi*b*b
    start = c["z_m"] + c["inner_radius_m"] - f["intrusion_m"]
    end = c["z_m"] + c["outer_radius_m"] + f["external_length_m"]
    Ii = disk_sphere_height_integral(a, c["inner_radius_m"], order)
    Io = disk_sphere_height_integral(a, c["outer_radius_m"], order)
    # Pipe annulus is added; all original chamber wall under OD disk is removed
    # from this additive tally to avoid double-counting union intersection.
    wall_delta = (end-start)*(A-B) - (Io-Ii)
    # Outside-chamber lumen addition minus the pipe annulus inside the chamber.
    gas_delta = end*B + start*(A-B) - (c["z_m"]*A + Ii)
    cap_volume = A*f["cold_cap_thickness_m"]
    return dict(wall_stub_net_delta_m3=wall_delta, gas_net_delta_m3=gas_delta,
                physical_cold_cap_volume_m3=cap_volume)


def component(name, kind, p0, p1, ri0, ri1, ro0, ro1, length, source_ref, R=None):
    """SI input, drawing-mm output, smooth primitive volumes in SI."""
    vi = frustum_volume(length, ri0, ri1)
    vo = frustum_volume(length, ro0, ro1)
    if kind == "semicircular_torus":
        vi, vo = cylinder_volume(length, ri0), cylinder_volume(length, ro0)
    wall = vo-vi
    d = dict(id=name, primitive=kind, source_ref=source_ref,
             centerline_start_mm=[x*MM for x in p0], centerline_end_mm=[x*MM for x in p1],
             axial_or_centerline_length_mm=length*MM,
             inside_diameter_start_mm=2*ri0*MM, inside_diameter_end_mm=2*ri1*MM,
             outside_diameter_start_mm=2*ro0*MM, outside_diameter_end_mm=2*ro1*MM,
             radial_wall_start_mm=(ro0-ri0)*MM, radial_wall_end_mm=(ro1-ri1)*MM,
             inside_section_start_mm2=math.pi*ri0*ri0*MM2,
             inside_section_end_mm2=math.pi*ri1*ri1*MM2,
             outside_section_start_mm2=math.pi*ro0*ro0*MM2,
             outside_section_end_mm2=math.pi*ro1*ro1*MM2,
             wall_section_start_mm2=math.pi*(ro0*ro0-ri0*ri0)*MM2,
             wall_section_end_mm2=math.pi*(ro1*ro1-ri1*ri1)*MM2,
             inside_circumference_start_mm=2*math.pi*ri0*MM,
             inside_circumference_end_mm=2*math.pi*ri1*MM,
             outside_circumference_start_mm=2*math.pi*ro0*MM,
             outside_circumference_end_mm=2*math.pi*ro1*MM,
             gas_volume_smooth_m3=vi, outer_envelope_volume_smooth_m3=vo,
             wall_volume_smooth_m3=wall,
             mass_kg_at_rho7900=7900*wall, mass_kg_at_rho8000=8000*wall,
             manufacturing_tolerance_mm=None, manufacturing_part_split=None)
    if kind == "conical_frustum":
        ai, ao = math.atan(abs(ri1-ri0)/length), math.atan(abs(ro1-ro0)/length)
        d.update(inside_half_angle_deg=math.degrees(ai), outside_half_angle_deg=math.degrees(ao),
                 inside_included_angle_deg=2*math.degrees(ai), outside_included_angle_deg=2*math.degrees(ao),
                 inside_slant_length_mm=math.hypot(length,ri1-ri0)*MM,
                 outside_slant_length_mm=math.hypot(length,ro1-ro0)*MM,
                 constant_normal_sheet_thickness=False,
                 wall_note="Source defines different inner/outer slopes and varying radial thickness; no flat blank or sheet gauge is implied.")
    if kind == "semicircular_torus":
        d.update(sweep_deg=180.0, centerline_radius_mm=R*MM,
                 outside_intrados_radius_mm=(R-ro0)*MM,
                 outside_extrados_radius_mm=(R+ro0)*MM,
                 inside_intrados_radius_mm=(R-ri0)*MM,
                 inside_extrados_radius_mm=(R+ri0)*MM,
                 centerline_radius_to_outside_diameter=R/(2*ro0),
                 pipe_normal_wall_mm=(ro0-ri0)*MM,
                 geometry_note="Ideal circular torus; forming thinning, ovalization and springback are unspecified.")
    return d


def build_variant(name, g):
    c, i, t, r, u, f = [g[k] for k in ["chamber", "inlet", "tail", "rear_transition", "return_bend", "fuel_placeholder"]]
    yc, z, yt = c["y_m"], c["z_m"], t["y_m"]
    base_ref = f"geometry.variants.{name}."
    Ls = [i["mouth_x_m"]-i["transition_x1_m"],
          i["transition_x1_m"]-i["transition_x0_m"], c["x1_m"]-c["x0_m"],
          r["x1_m"]-r["x0_m"], math.pi*u["centerline_radius_m"], t["mouth_x_m"]-t["x0_m"]]
    comps = [
        component("inlet_straight", "cylinder", [i["mouth_x_m"],yc,z], [i["transition_x1_m"],yc,z], i["inner_radius_m"],i["inner_radius_m"],i["outer_radius_m"],i["outer_radius_m"],Ls[0],base_ref+"inlet"),
        component("inlet_transition", "conical_frustum", [i["transition_x1_m"],yc,z], [c["x1_m"],yc,z], i["inner_radius_m"],c["inner_radius_m"],i["outer_radius_m"],c["outer_radius_m"],Ls[1],base_ref+"inlet + chamber"),
        component("chamber", "cylinder", [c["x1_m"],yc,z], [c["x0_m"],yc,z], c["inner_radius_m"],c["inner_radius_m"],c["outer_radius_m"],c["outer_radius_m"],Ls[2],base_ref+"chamber"),
        component("rear_transition", "conical_frustum", [r["x1_m"],yc,z], [r["x0_m"],yc,z], r["inner_radius_end_m"],r["inner_radius_start_m"],r["outer_radius_end_m"],r["outer_radius_start_m"],Ls[3],base_ref+"rear_transition"),
        component("return_bend", "semicircular_torus", [u["junction_x_m"],yc,z], [u["junction_x_m"],yt,z],u["inner_radius_m"],u["inner_radius_m"],u["outer_radius_m"],u["outer_radius_m"],Ls[4],base_ref+"return_bend",u["centerline_radius_m"]),
        component("tail_straight", "cylinder", [t["x0_m"],yt,z], [t["mouth_x_m"],yt,z],t["inner_radius_m"],t["inner_radius_m"],t["outer_radius_m"],t["outer_radius_m"],Ls[5],base_ref+"tail"),
    ]
    for q in comps:
        if q["primitive"] == "semicircular_torus":
            q["bbox_outer_mm"] = bbox([(u["junction_x_m"]-u["centerline_radius_m"]-u["outer_radius_m"])*MM,
                                       (u["center_y_m"]-u["centerline_radius_m"]-u["outer_radius_m"])*MM,(z-u["outer_radius_m"])*MM],
                                      [u["junction_x_m"]*MM,(u["center_y_m"]+u["centerline_radius_m"]+u["outer_radius_m"])*MM,(z+u["outer_radius_m"])*MM])
            q["bbox_gas_mm"] = bbox([(u["junction_x_m"]-u["centerline_radius_m"]-u["inner_radius_m"])*MM,
                                     (u["center_y_m"]-u["centerline_radius_m"]-u["inner_radius_m"])*MM,(z-u["inner_radius_m"])*MM],
                                    [u["junction_x_m"]*MM,(u["center_y_m"]+u["centerline_radius_m"]+u["inner_radius_m"])*MM,(z+u["inner_radius_m"])*MM])
        else:
            a,b=q["centerline_start_mm"],q["centerline_end_mm"]
            for label,radkey in [("outer","outside"),("gas","inside")]:
                rad=max(q[f"{radkey}_diameter_start_mm"],q[f"{radkey}_diameter_end_mm"])/2
                q[f"bbox_{label}_mm"]=bbox([min(a[0],b[0]),a[1]-rad,a[2]-rad],[max(a[0],b[0]),a[1]+rad,a[2]+rad])
    xf=c["x0_m"]+(c["x1_m"]-c["x0_m"])*f["axial_fraction"]
    z0=z+c["inner_radius_m"]-f["intrusion_m"]
    z1=z+c["outer_radius_m"]+f["external_length_m"]
    rf=f["outer_radius_m"]
    stub_box=bbox([(xf-rf)*MM,(yc-rf)*MM,z0*MM],[(xf+rf)*MM,(yc+rf)*MM,z1*MM])
    cap_box=bbox([(xf-rf)*MM,(yc-rf)*MM,z1*MM],[(xf+rf)*MM,(yc+rf)*MM,(z1+f["cold_cap_thickness_m"])*MM])
    lumen_box=bbox([(xf-f["inner_radius_m"])*MM,(yc-f["inner_radius_m"])*MM,z0*MM],[(xf+f["inner_radius_m"])*MM,(yc+f["inner_radius_m"])*MM,z1*MM])
    service=dict(status=f["status"], axis_direction=[0,0,1], axis_start_mm=[xf*MM,yc*MM,z0*MM],axis_end_mm=[xf*MM,yc*MM,z1*MM],
                 centerline_length_mm=(z1-z0)*MM, outside_diameter_mm=2*rf*MM,inside_diameter_mm=2*f["inner_radius_m"]*MM,
                 radial_wall_mm=(rf-f["inner_radius_m"])*MM,intrusion_mm=f["intrusion_m"]*MM,
                 exposed_length_above_outer_crown_mm=f["external_length_m"]*MM,
                 axial_offset_from_chamber_x0_mm=(xf-c["x0_m"])*MM,azimuth_deg=f["azimuth_deg"],
                 bbox_outer_mm=stub_box,cap_bbox_mm=cap_box,cap_thickness_mm=f["cold_cap_thickness_m"]*MM,
                 physical_cap_fitted=f["cold_cap_fitted"],
                 inlet_cap_attachment=None,sealing_and_retention=None,thread=None,injector=None,
                 hole_note="Ideal vertical lumen OD/ID from source only; chamber intersection is curved. No fitting or shop hole tolerance is specified.")
    stations=[]
    ss=0.0
    starts=[("inlet_mouth",comps[0]["centerline_start_mm"]),
            ("inlet_straight_transition",comps[1]["centerline_start_mm"]),
            ("inlet_transition_chamber",comps[2]["centerline_start_mm"]),
            ("chamber_rear_transition",comps[3]["centerline_start_mm"]),
            ("rear_transition_bend_lower",comps[4]["centerline_start_mm"]),
            ("bend_tail_upper",comps[5]["centerline_start_mm"]),
            ("tail_mouth",comps[5]["centerline_end_mm"])]
    for k,(tag,point) in enumerate(starts):
        stations.append(dict(id=tag,s_from_inlet_mouth_mm=ss*MM,center_mm=point,station_plane_normal=[1,0,0]))
        if k<6:ss+=Ls[k]
    corrections=service_corrections(c,f)
    check32=service_corrections(c,f,32)
    vi=sum(q["gas_volume_smooth_m3"] for q in comps)
    vw=sum(q["wall_volume_smooth_m3"] for q in comps)
    vol=dict(main_path_gas_smooth_closed_form_m3=vi,main_path_wall_smooth_closed_form_m3=vw,
             main_path_outer_smooth_closed_form_m3=vi+vw,
             **corrections,
             total_gas_smooth_with_service_m3=vi+corrections["gas_net_delta_m3"],
             total_physical_smooth_with_service_cap_m3=vw+corrections["wall_stub_net_delta_m3"]+corrections["physical_cold_cap_volume_m3"],
             smooth_service_quadrature_32_to_64_max_absolute_m3=max(abs(corrections[k]-check32[k]) for k in corrections),
             scope="Main path: exact smooth cylinder/frustum/half-torus formulas. Service corrections: explicit curved-surface intersection integrals, 64-point Gauss-Legendre evaluated. Not faceted mesh or as-built hardware.")
    vol["total_smooth_mass_kg_at_rho7900"]=vol["total_physical_smooth_with_service_cap_m3"]*7900
    vol["total_smooth_mass_kg_at_rho8000"]=vol["total_physical_smooth_with_service_cap_m3"]*8000
    n,m=g["mesh"]["circumferential_segments"],g["mesh"]["bend_segments"]
    fac=math.sin(2*math.pi/n)/(2*math.pi/n)
    bfac=math.sin(math.pi/m)/(math.pi/m)
    vol["circumferential_polygon_to_circle_area_factor"]=fac
    vol["bend_sin_step_to_step_factor"]=bfac
    vol["main_path_gas_faceted_closed_form_m3"]=fac*(vi+(bfac-1)*comps[4]["gas_volume_smooth_m3"])
    vol["main_path_wall_faceted_closed_form_m3"]=fac*(vw+(bfac-1)*comps[4]["wall_volume_smooth_m3"])
    mouths=[dict(id="inlet_mouth",center_mm=[i["mouth_x_m"]*MM,yc*MM,z*MM],outward_normal=[1,0,0],
                 gas_diameter_mm=2*i["inner_radius_m"]*MM,outer_diameter_mm=2*i["outer_radius_m"]*MM,
                 smooth_open_area_mm2=math.pi*i["inner_radius_m"]**2*MM2),
            dict(id="tail_mouth",center_mm=[t["mouth_x_m"]*MM,yt*MM,z*MM],outward_normal=[1,0,0],
                 gas_diameter_mm=2*t["inner_radius_m"]*MM,outer_diameter_mm=2*t["outer_radius_m"]*MM,
                 smooth_open_area_mm2=math.pi*t["inner_radius_m"]**2*MM2)]
    return dict(source_geometry_mm=source_mm(g),components_in_path_order=comps,stations=stations,mouths=mouths,
                service_placeholder=service,analytic_volumes=vol,
                assembly=dict(physical_bbox_mm=union_bbox([q["bbox_outer_mm"] for q in comps]+[stub_box,cap_box]),
                              gas_bbox_mm=union_bbox([q["bbox_gas_mm"] for q in comps]+[lumen_box]),
                              parallel_centerline_separation_mm=(yt-yc)*MM,
                              centerline_total_length_mm=sum(Ls)*MM,
                              branch_from_chamber_front_to_inlet_mm=sum(Ls[:2])*MM,
                              branch_from_chamber_rear_to_tail_mm=sum(Ls[3:])*MM,
                              parallel_chamber_tail_outer_gap_mm=((yt-yc)-c["outer_radius_m"]-t["outer_radius_m"])*MM,
                              parallel_inlet_tail_outer_gap_mm=((yt-yc)-i["outer_radius_m"]-t["outer_radius_m"])*MM,
                              gap_scope="Analytic parallel straight-envelope gaps only, not complete minimum-distance or hot-clearance verification.",
                              no_physical_supports_in_candidate_CAD=True),
                bend_parameterization=dict(parameter="theta in [0,pi]; centerline-only ordering from lower to upper arm, not a one-way operating-flow claim",
                    x_mm=f"{u['junction_x_m']*MM:g} - {u['centerline_radius_m']*MM:g}*sin(theta)",
                    y_mm=f"{u['center_y_m']*MM:g} - {u['centerline_radius_m']*MM:g}*cos(theta)",z_mm=z*MM,
                    center_mm=[u["junction_x_m"]*MM,u["center_y_m"]*MM,u["center_z_m"]*MM],
                    apex_center_mm=[(u["junction_x_m"]-u["centerline_radius_m"])*MM,u["center_y_m"]*MM,z*MM],
                    tangent_at_lower=[-1,0,0],tangent_at_upper=[1,0,0]),
                junctions=dict(profile_stations_x_mm=[r["x0_m"]*MM,c["x0_m"]*MM,c["x1_m"]*MM,i["transition_x1_m"]*MM],
                               nominal_profile_join_geometry="Piecewise straight cylinders/cones, tangent torus at x125; no added blend segment",
                               modeled_cone_cylinder_edge_fillet_radius_mm=0.0,
                               shop_transition_radius_mm=None, weld_prep_and_joint_geometry=None))


def mesh_metrics(vertices, faces):
    tri=vertices[faces]
    cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    areas=np.linalg.norm(cross,axis=1)/2
    vv=np.einsum("ij,ij->i",tri[:,0],np.cross(tri[:,1],tri[:,2]))/6
    v=float(vv.sum())
    assert v>0, "Nonpositive signed mesh volume"
    centroid=(vv[:,None]*tri.sum(axis=1)/4).sum(axis=0)/v
    return dict(vertices=len(vertices),triangles=len(faces),
                bbox_mm=bbox((vertices.min(axis=0)*MM).tolist(),(vertices.max(axis=0)*MM).tolist()),
                signed_volume_m3=v,surface_area_m2=float(areas.sum()),
                signed_volume_centroid_mm=(centroid*MM).tolist(),
                oriented_surface_area_vector_m2=(cross.sum(axis=0)/2).tolist(),
                degenerate_triangles_area_le_1e_20_m2=int(np.count_nonzero(areas<=1e-20)))


def readback(name, role, variant, add_source):
    directory=ROOT/C6_GEOMETRY/"fresh_blend"/f"{name}_open_{role}_full360"
    meta=read_json(directory/"fresh_blend.json")
    add_source(directory/"fresh_blend.json","C6 saved fresh evaluated world-surface metadata; reused, no new Blender execution")
    blend=ROOT/Path(meta["source_blend"]).relative_to(ROOT)
    assert meta["source_sha256_before"]==meta["source_sha256_after"]==digest(blend)
    add_source(blend,"Primary saved full360 BLEND; read only for identity hash in this replay")
    assert meta["scene_properties"]["parameters_sha256"]==EXPECTED_PARAMETER_SHA
    assert meta["scene_properties"]["model_role"]==role+"_full360"
    assert meta["source_numeric_coordinate_to_m"]==1.0
    objects=[]
    points=[]
    cent=np.zeros(3)
    total_v=0.0
    mouth_readback=[]
    for obj in meta["mesh_objects"]:
        vp,tp=directory/obj["vertices_file"],directory/obj["triangles_file"]
        assert digest(vp)==obj["vertices_sha256"] and digest(tp)==obj["triangles_sha256"]
        add_source(vp,"C6 evaluated world SI metre vertices, little-endian float64")
        add_source(tp,"C6 evaluated triangle indices, little-endian uint32")
        vertices=np.fromfile(vp,dtype="<f8").reshape(-1,3)
        faces=np.fromfile(tp,dtype="<u4").reshape(-1,3)
        assert len(vertices)==obj["vertices"] and len(faces)==obj["triangles"]
        assert np.isfinite(vertices).all() and int(faces.max())<len(vertices)
        metrics=mesh_metrics(vertices,faces)
        refpath=ROOT/C6_GEOMETRY/"independent_glb"/f"{name}_open_{role}_full360.json"
        ref=read_json(refpath)
        reference=next(q for q in ref["objects"] if q["name"]==obj["object_name"])["fresh_blend_comparison"]["source_metrics"]
        assert math.isclose(metrics["signed_volume_m3"],reference["signed_volume_m3"],rel_tol=2e-12,abs_tol=2e-17)
        assert math.isclose(metrics["surface_area_m2"],reference["surface_area_m2"],rel_tol=2e-12,abs_tol=2e-17)
        add_source(refpath,"Independent C6 report, used only as reference cross-check after new binary replay")
        assert metrics["degenerate_triangles_area_le_1e_20_m2"]==0
        points.append(metrics["bbox_mm"])
        total_v+=metrics["signed_volume_m3"]
        cent+=metrics["signed_volume_m3"]*np.array(metrics["signed_volume_centroid_mm"])
        objects.append(dict(name=obj["object_name"],metrics=metrics,
                            source_vertices=str(vp.relative_to(ROOT)),source_triangles=str(tp.relative_to(ROOT)),
                            raw_to_C6_reference_volume_area_match=True))
        if role=="fluid":
            tri=vertices[faces]
            for mouth in variant["mouths"]:
                center=np.array(mouth["center_mm"])/MM
                chosen=np.all(np.abs(tri[:,:,0]-center[0])<=1e-7,axis=1)
                select=tri[chosen]
                assert len(select)>0
                vec=np.cross(select[:,1]-select[:,0],select[:,2]-select[:,0])/2
                area=float(np.linalg.norm(vec,axis=1).sum())
                area_vec=vec.sum(axis=0)
                expected=mouth["smooth_open_area_mm2"]/MM2*variant["analytic_volumes"]["circumferential_polygon_to_circle_area_factor"]
                assert np.allclose(area_vec,[area,0,0],rtol=2e-7,atol=1e-13)
                assert math.isclose(area,expected,rel_tol=3e-6)
                mouth_readback.append(dict(id=mouth["id"],triangles_selected=len(select),area_mm2=area*MM2,
                                           area_vector_m2=area_vec.tolist(),
                                           normal=[1,0,0],max_plane_displacement_mm=float(np.max(np.abs(select[:,:,0]-center[0]))*MM),
                                           smooth_circle_area_mm2=mouth["smooth_open_area_mm2"],
                                           relative_to_128gon_analytic=area/expected-1,
                                           role="Computational closure face of fluid domain, not a physical metal cap"))
    out=dict(role=role+"_full360",source_blend=str(blend.relative_to(ROOT)),source_blend_sha256=digest(blend),
             metadata=str((directory/"fresh_blend.json").relative_to(ROOT)),objects=objects,
             assembly_bbox_mm=union_bbox(points),part_signed_volume_sum_m3=total_v,
             uniform_density_volume_centroid_mm=(cent/total_v).tolist(),
             mesh_scope="Saved C6 evaluated world triangles re-read by new NumPy tetrahedron/area sums. No new Blender run, no new global solid-union or boundary-partition proof.")
    if role=="physical":
        out.update(uniform_density_mass_kg_at_rho7900=7900*total_v,uniform_density_mass_kg_at_rho8000=8000*total_v,
                   mass_scope="Sum of signed part volumes at explicitly uniform density; no as-built weighing, certified materials, fittings, weld metal, supports, fuel system, or accessories.")
    if mouth_readback:out["computational_mouth_face_readback"]=mouth_readback
    return out


def flat_rows(inventory):
    rows=[]
    def rec(value,path,variant,component,source):
        if isinstance(value,dict):
            for k,v in value.items():rec(v,path+[k],variant,component,source)
        elif isinstance(value,list):
            for k,v in enumerate(value):rec(v,path+[str(k)],variant,component,source)
        elif isinstance(value,(int,float)) and not isinstance(value,bool):
            key=next((q for q in reversed(path) if not q.isdigit()),"")
            unit="mm2" if "mm2" in key else "mm3" if "mm3" in key else "mm" if "mm" in key else "m3" if "m3" in key else "kg" if "mass_kg" in key else "deg" if "deg" in key else "dimensionless"
            rows.append(dict(variant=variant,component=component,quantity=".".join(path),nominal=value,unit=unit,
                             provenance="NOMINAL_CAD_OR_DERIVED_NO_AS_BUILT_MEASUREMENT",source_ref=source,
                             manufacturing_tolerance="UNSPECIFIED",acceptance_status="REFERENCE_ONLY_NOT_BUILD_RELEASE"))
    for name,v in inventory["variants"].items():
        for comp in v["components_in_path_order"]:
            rec(comp,[comp["id"]],name,comp["id"],comp["source_ref"])
        for key in ["source_geometry_mm","assembly","stations","mouths","service_placeholder","analytic_volumes","bend_parameterization","junctions"]:
            rec(v[key],[key],name,key,f"geometry.variants.{name}; elementary formulas in audit script")
    return rows


DEFICIENCIES=[
    dict(id="M01",issue="실측·제작 공차 없음",detail="모든 수치는 저장 CAD의 명목값 또는 그 수학적 파생값이다. 측정 대상 실물, 기기, 교정, 측정 불확도, 공차/GD&T와 검사 합격값이 없다."),
    dict(id="M02",issue="제작 부품 분할·용접 설계 없음",detail="연속 union 셸과 별도 cold cap만 있다. 용접선, 맞대기 형상, bevel/root gap, 수축 보정, 검사, WPS 및 부품 공차가 지정되지 않았다."),
    dict(id="M03",issue="원뿔부는 일정 판두께가 아님",detail="내·외측 원뿔 기울기가 다르고 반경방향 두께가3~4mm로 변한다. 단일 판두께의 전개도/절단 치수로 바로 바꿀 수 없다. 중립면·성형·이음 여유가 없다."),
    dict(id="M04",issue="곡관 제작성 미정",detail="중심선R90mm, OD65mm의 이상 반원 토러스다. R/OD=1.384615…이나 성형 공법, thinning, ovalization, springback 및 심/용접 구조가 없다."),
    dict(id="M05",issue="천이부 모서리·응력상세 미정",detail="CAD 원통/원뿔 경계는 추가 blend 없는 이상 날모서리다. 실제 모서리 반경, 용접 toe/root, 보강 및 열응력 상세가 없다."),
    dict(id="M06",issue="재료와 온도/하중 미확정",detail="rho7900은 문헌304L/4307 screening 참조, rho8000은 별도 열모델 시나리오다. 구매 재료/lot, cap 재료, 고온 허용값·수명·실제 압력/금속 온도/외력이 없다."),
    dict(id="M07",issue="서비스 스텁은 작동 연료장치가 아님",detail="OD6/ID3mm +Z 스텁과1mm cold cap은 보존된 placeholder다. cap 체결/기밀/보유, 실제 fitting/분사기·연료·공급계가 지정되지 않았다."),
    dict(id="M08",issue="현재 physical CAD에 지지대 없음",detail="기존 구조 screen의 x308/952mm 지지 위치는 참조 시나리오다. 현재 후보의 브래킷·프레임·패스너·접촉/마찰/열팽창 여유 치수가 아니다."),
    dict(id="M09",issue="완전 공차 누적/간섭·열간 최소간극 미검증",detail="본 보고의 평행 직관 간격87.5/125mm는 명목 외피의 단순 기하값이다. 모든 접합부 최소간극, 부품 관통/누설 및 열간 간극 검증으로 부르지 않는다."),
    dict(id="M10",issue="수치 표현 검증과 운전 검증 구분",detail="C6 source/GLB 대응, 냉간 에너지 장부 또는0.0322% 수치 게이트는 실제 엔진의 추력·자력 운전·연소 안정·수명·제작 적합성 검증이 아니다."),
]


def make_markdown(inventory,audit):
    m=["# Valveless 원본 CAD 명목 치수 목록", "", "**상태: 참조용 / 제작 출도 미승인. 실물 실측값이 아니다.** 길이mm, 면적mm². 공차 미기재는0공차를 뜻하지 않는다.", "",
       "좌표는 오른손 Blender world: X=직관 축 방향, Y=평면 내 두 유로 사이 방향, Z=위쪽. 원점은 원본 CAD 좌표를 그대로 유지했다. 유로 평면은Z200이며 하부/상부 축은Y−90/+90이다. 이는 제안한 검사 datum 체계가 아니다.", "",
       "| 구간 | 중심선/축 길이 | 내경 시작→끝 | 외경 시작→끝 | 반경방향 두께 시작→끝 |", "|---|---:|---:|---:|---:|"]
    for q in inventory["variants"]["minimum_change"]["components_in_path_order"]:
        m.append(f"| {q['id']} | {q['axial_or_centerline_length_mm']:.6f} | {q['inside_diameter_start_mm']:g}→{q['inside_diameter_end_mm']:g} | {q['outside_diameter_start_mm']:g}→{q['outside_diameter_end_mm']:g} | {q['radial_wall_start_mm']:g}→{q['radial_wall_end_mm']:g} |")
    m += ["", "표의 시작→끝 순서는 입구에서U곡관을 거쳐 tail로 나아가는 좌표 매개화 순서이며 실제 평균 유동 방향을 뜻하지 않는다. `acoustic_layout`은 inlet straight만180→300mm, 입구X720→840mm다. 나머지 명목 치수는 같다.", "",
          "| 천이부 | 축 길이 | 내면 반각 | 외면 반각 | 내면 모선 | 외면 모선 |", "|---|---:|---:|---:|---:|---:|"]
    for q in inventory["variants"]["minimum_change"]["components_in_path_order"]:
        if q["primitive"]=="conical_frustum":m.append(f"| {q['id']} | {q['axial_or_centerline_length_mm']:g} | {q['inside_half_angle_deg']:.8f}° | {q['outside_half_angle_deg']:.8f}° | {q['inside_slant_length_mm']:.6f} | {q['outside_slant_length_mm']:.6f} |")
    m += ["", "원뿔 반각은X축과 모선 사이 각도다. 내·외면 각도가 다르므로 일정 normal 판두께를 의미하지 않는다. 전개판 절단 치수와 seam/가공 여유는 이 목록에서 정의하지 않는다.", "",
          "| 단면 | 기체 단면적mm² | 외원 단면적mm² | 금속 환형 단면적mm² |", "|---|---:|---:|---:|"]
    for name in ["inlet_straight","chamber","tail_straight"]:
        q=next(x for x in inventory["variants"]["minimum_change"]["components_in_path_order"] if x["id"]==name)
        m.append(f"| {name} | {q['inside_section_start_mm2']:.9f} | {q['outside_section_start_mm2']:.9f} | {q['wall_section_start_mm2']:.9f} |")
    m += ["", "| station | X,Y,Zmm | 입구에서 경로거리: minimum_change | 입구에서 경로거리: acoustic_layout |", "|---|---|---:|---:|"]
    va=inventory["variants"]["acoustic_layout"]
    for q,r in zip(inventory["variants"]["minimum_change"]["stations"],va["stations"]):
        pos=", ".join(f"{x:g}" for x in q["center_mm"])
        if q["id"]=="inlet_mouth":pos+=" (acoustic X840)"
        m.append(f"| {q['id']} | {pos} | {q['s_from_inlet_mouth_mm']:.6f} | {r['s_from_inlet_mouth_mm']:.6f} |")
    m += ["", "U곡관 중심=(125,0,200), 중심선R90, sweep180°. 중심선은X=125−90sinθ, Y=−90cosθ, Z=200 (0≤θ≤π)다. 곡관 꼭짓점 축은(35,0,200), 외피 intrados/extrados 반경57.5/122.5, 기체 내면 반경60.5/119.5mm다.",
          "", "두 mouth는 모두 바깥 법선+X다. minimum_change 입구=(720,−90,200), acoustic_layout=(840,−90,200); tail=(1400,+90,200). 기체 입구 면을 닫는 CAD/CFD 계산면은 실제 금속 마개가 아니다.",
          "", "전체 physical 외피는 두 후보 모두 X2.5~1400, Y−150~122.5, Z140~281mm = **1397.5×272.5×141mm**다. 마지막1mm는cold cap이다. 기체 bbox는X5.5~1400, Y−146~119.5, Z144~280mm다. 같은X 구간의 chamber-tail 외피 간격87.5mm, inlet-tail 간격125mm는 평행 원통 명목값이다.",
          "", "서비스 스텁 축=(245,−90,Z254~280), OD6/ID3, 전체 길이26, 내부 돌출2, 외부 crown 위 길이20, cap OD6×1 (Z280~281)mm다. azimuth90°는생성 코드에서+Z로 구현된다. 서비스 스텁은연료 분사기로 선택되거나 검증되지 않았다.",
          "", "모든 component의 bbox·원주·기체/금속 면적·모선·질량·각도 및 원본 scalar는 [dimension_inventory.json](dimension_inventory.json), 평탄화 목록은[dimension_inventory.csv](dimension_inventory.csv)에 있다.",
          "", "## 도면에서 미정으로 남겨야 하는 항목", ""]
    m += [f"- **{q['issue']}**: {q['detail']}" for q in DEFICIENCIES]
    m += ["", "## 재현", "", "```bash", "python Valveless/C7_Fabrication/00_basis/audit_tools/audit_nominal_geometry.py", "```", "", "원본C5/C6/ThreeJS를 수정하거나 Blender를 실행하지 않는다. 출력은C7/00_basis의 `dimension_inventory*`, `geometry_audit*`만 갱신한다. 최종 자릿수는CAD 수치 정밀도이며 제조 공차가 아니다."]

    a=["# Valveless 명목 형상·계량 감사", "", "**상태: 기존 저장 모델의 독립 재계산. 실측/제작·운전 승인 아님.**", "",
       f"매개변수 SHA256: `{EXPECTED_PARAMETER_SHA}`. 기준 commit `{inventory['baseline_commit']}`. C5/P5-R1 SI 좌표와C6의 fresh evaluated world triangle binary를읽었다. 이번 작업에서 Blender를새로 실행하지 않았다.", "",
       "| 후보 | 매끄러운 주유로 기체m³ | 매끄러운 주유로 금속m³ | 서비스+cap 포함 매끄러운 금속m³ | C6삼각형 기체m³ | C6삼각형 금속 합m³ |", "|---|---:|---:|---:|---:|---:|"]
    for name,v in inventory["variants"].items():
        z=v["analytic_volumes"];r=audit["variants"][name]
        a.append(f"| {name} | {z['main_path_gas_smooth_closed_form_m3']:.15g} | {z['main_path_wall_smooth_closed_form_m3']:.15g} | {z['total_physical_smooth_with_service_cap_m3']:.15g} | {r['fluid']['part_signed_volume_sum_m3']:.15g} | {r['physical']['part_signed_volume_sum_m3']:.15g} |")
    a += ["", "주유로는 원통πr²L, 원뿔대πL(r₀²+r₀r₁+r₁²)/3, 반토러스πr²·πR의합이다. 금속은각 외피 체적에서기체 체적을뺀다. 스텁 교차부는 원통 crown 곡면의 명시적 적분으로 중복 체적을제거했고64점Gauss-Legendre로평가했다(32점과차이는JSON에표시). 이 적분의수치 수렴은구조·운전 검증이 아니다.", "",
          "삼각형CAD는 둘레128분할, 곡관96분할이다. 둘레 polygon/circle 면적계수0.9995984531496791, 곡관 sin(π/96)/(π/96)계수0.999821522787608이다. 매끄러운 수학 형상과 faceted CAD의체적 차이를편집해 없애지 않았다. 스텁/마개는64분할이며 서비스관은기체 dead leg와 내부 돌출을포함한다.", "",
          "| 후보 | C6체적×rho7900kg/m³ | C6체적×rho8000kg/m³ | 균일밀도 중심X,Y,Zmm |", "|---|---:|---:|---|"]
    for name,r in audit["variants"].items():
        p=r["physical"];pos=", ".join(f"{x:.6f}" for x in p["uniform_density_volume_centroid_mm"])
        a.append(f"| {name} | {p['uniform_density_mass_kg_at_rho7900']:.9f}kg | {p['uniform_density_mass_kg_at_rho8000']:.9f}kg | {pos} |")
    a += ["", "rho7900은C5구조 입력의문헌304L/4307 reference이며 구매 lot/실제 전부품 재료지정이 아니다. rho8000은공유 thermal 입력의시나리오 상수다. 표는cap에도같은밀도를가정했다. 두 값은측정 질량이아니며 용접금속·브래킷·프레임·피팅·연료계·센서·차량을포함하지 않는다.", "",
          "## 재계산 범위", "", "- 각 C6raw binary의SHA256과source BLEND before/after 해시, parameter SHA/역할/단위를검사했다.",
          "- vertex/triangle 수, bbox,삼각형 면적, 부호 체적,체적중심을다시 계산하고C6독립 report와비교했다.",
          "- 실제 gas triangle에서mouth 계산면을선택해 면적과+X법선을재계산했다. polygon 면적을수학적 원형 면적과구분했다.",
          "- 전체gas-metal Boolean partition,실물 누설·간섭·최소두께·고온변형/강도·FE/실제3D CFD는이감사의검증 대상이 아니다. C6한계는보존한다.",
          "- 0.0322% 냉간 수치 에너지게이트는실제엔진의연소·자력운전·추력·열수명에대한실험 검증이 아니다.",
          "", "원본별해시·원시binary 경로·정확한값·차이와모든미정항목은[geometry_audit.json](geometry_audit.json)에있다. 상세치수는[dimension_inventory_KO.md](dimension_inventory_KO.md)를참조한다."]
    return "\n".join(m)+"\n","\n".join(a)+"\n"


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=DEFAULT_OUT)
    args=parser.parse_args()
    out=args.out.resolve()
    assert out.is_relative_to(ROOT/"Valveless/C7_Fabrication"), "Output must stay within C7_Fabrication"
    out.mkdir(parents=True,exist_ok=True)
    p=read_json(ROOT/PARAMETERS)
    assert digest(ROOT/PARAMETERS)==EXPECTED_PARAMETER_SHA
    sources={}
    def add_source(path,use):
        path=path.resolve()
        rel=str(path.relative_to(ROOT))
        sources[rel]=dict(path=rel,sha256=digest(path),bytes=path.stat().st_size,use=use)
    add_source(ROOT/PARAMETERS,"Authoritative frozen source nominal SI geometry")
    for path,use in [(SOURCE_GEOMETRY/"normalized_geometry.json","C5 normalization identity cross-check"),
                     (SOURCE_GEOMETRY/"tools/solid_model.py","Primary source geometry construction semantics; not imported or executed"),
                     (Path("Valveless/C5_Integrated_Pulsejet/04_valve_structure/inputs/structure_model.json"),"rho7900 source reference, not selected purchased material"),
                     (C6_GEOMETRY/"REPORT_KO.md","C6 scope and unresolved verification limitations"),
                     (C6_GEOMETRY/"feature_gap_checks.json","C6 no complete gap/tolerance assessment"),
                     (C6_GEOMETRY/"structure/material_support_load_ledger.json","Material/support/load unknowns")]:
        add_source(ROOT/path,use)
    normalized=read_json(ROOT/SOURCE_GEOMETRY/"normalized_geometry.json")
    assert normalized["parameters_sha256"]==EXPECTED_PARAMETER_SHA
    density_source=read_json(ROOT/"Valveless/C5_Integrated_Pulsejet/04_valve_structure/inputs/structure_model.json")
    assert density_source["material"]["rho_kg_m3"]==7900.0
    assert p["combustion_thermal"]["thermal"]["material_rho_kg_m3"]==8000
    variants={name:build_variant(name,g) for name,g in p["geometry"]["variants"].items()}
    inv=dict(schema="C7_nominal_source_dimension_inventory_v1",baseline_commit="4074f119b0a5ab248ac49bd7eab3a0234c9f9a41",
             source_parameter_path=str(PARAMETERS),source_parameter_sha256=EXPECTED_PARAMETER_SHA,source_revision=p["revision"],
             scope="NOMINAL_CAD_REFERENCE_ONLY_NO_AS_BUILT_MEASUREMENTS_NO_MANUFACTURING_OR_HOT_TEST_RELEASE",
             coordinates=dict(frame="right-handed Blender evaluated world",numeric_CAD_unit="m",drawing_length_unit="mm",drawing_area_unit="mm2",
                 X="along straight assembly axes; both open-mouth outward normals +X",Y="lateral in common U plane",Z="up",
                 original_concept_numeric_to_m=0.001,current_candidate_numeric_to_m=1.0,
                 gltf_world_to_Blender_world="[x,-z,y] after node transforms; GLB axis order is not drawing axis order",
                 CAD_origin_is_not_a_new_manufacturing_datum=True),
             measurement_status=dict(as_built_measurements_supplied=False,measurement_instrument=None,calibration=None,uncertainty=None,
                                     manufacturing_tolerance=None,semantic_rule="Nominal CAD or mathematically derived values must not be called measured/as-built dimensions."),
             density_scenarios=[dict(rho_kg_m3=7900,source="Valveless/C5_Integrated_Pulsejet/04_valve_structure/inputs/structure_model.json: material.rho_kg_m3",meaning="Literature304L/4307 screening reference; not purchased lot or per-part assignment"),
                                dict(rho_kg_m3=8000,source=str(PARAMETERS)+": combustion_thermal.thermal.material_rho_kg_m3",meaning="Separate thermal scenario, not certified material")],
             variants=variants,manufacturing_deficiencies=DEFICIENCIES)
    audit=dict(schema="C7_independent_nominal_geometry_metrology_replay_v1",execution="COMPLETED",numerical="PASS_WITHIN_DECLARED_SCOPE",
               engineering_release="NOT_GRANTED",experimental_validation="NOT_AVAILABLE",
               method="Independent elementary geometry and NumPy surface/tetrahedron sums; does not import C5/C6 producer/audit routines",
               new_Blender_process_executed=False,variants={},manufacturing_deficiencies=DEFICIENCIES)
    for name,v in variants.items():
        physical=readback(name,"physical",v,add_source)
        fluid=readback(name,"fluid",v,add_source)
        expected_box=v["assembly"]["physical_bbox_mm"]
        max_box_error=max(abs(physical["assembly_bbox_mm"][end][k]-expected_box[end][k]) for end in ["min_mm","max_mm"] for k in range(3))
        assert max_box_error<=1e-4
        z=v["analytic_volumes"]
        cg=read_json(ROOT/SOURCE_GEOMETRY/"candidate"/name/f"{name}_open_solid_audit.json")
        add_source(ROOT/SOURCE_GEOMETRY/"candidate"/name/f"{name}_open_solid_audit.json","C5 stored main-bore analytic faceting cross-check, not manufacturing proof")
        faceted_rel=z["main_path_gas_faceted_closed_form_m3"]/cg["interface"]["main_bore"]["volume_m3"]-1
        wall_faceted_rel=z["main_path_wall_faceted_closed_form_m3"]/(cg["interface"]["outer_envelope"]["volume_m3"]-cg["interface"]["main_bore"]["volume_m3"])-1
        assert abs(faceted_rel)<2e-12 and abs(wall_faceted_rel)<2e-12
        assert z["smooth_service_quadrature_32_to_64_max_absolute_m3"]<1e-18
        audit["variants"][name]=dict(physical=physical,fluid=fluid,
           analytic_volumes=z,checks=dict(raw_hashes_role_parameter_units="PASS",raw_volume_area_vs_C6_reference="PASS",nominal_outer_bbox_vs_raw_max_absolute_mm=max_box_error,
               faceted_main_gas_analytic_vs_C5_relative=faceted_rel,faceted_main_wall_analytic_vs_C5_relative=wall_faceted_rel,
               gas_raw_vs_smooth_service_total_relative=fluid["part_signed_volume_sum_m3"]/z["total_gas_smooth_with_service_m3"]-1,
               physical_raw_vs_smooth_service_total_relative=physical["part_signed_volume_sum_m3"]/z["total_physical_smooth_with_service_cap_m3"]-1),
           limitations=["Part signed-volume sum, not a new global solid-union calculation","No new all-face gas-metal partition proof","No as-built metrology or manufacturing tolerance acceptance","No actual-engine CFD/FE/combustion/thrust/hot-life validation"])
    add_source(Path(__file__),"Reproducible new C7 independent source audit script")
    audit["sources"]=list(sources.values())
    inv["sources"]=list(sources.values())
    rows=flat_rows(inv)
    inv["dimension_csv_rows"]=len(rows)
    md,audit_md=make_markdown(inv,audit)
    write_json(out/"dimension_inventory.json",inv)
    write_json(out/"geometry_audit.json",audit)
    with (out/"dimension_inventory.csv").open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    (out/"dimension_inventory_KO.md").write_text(md,encoding="utf-8")
    (out/"geometry_audit_KO.md").write_text(audit_md,encoding="utf-8")
    print(json.dumps(dict(status="PASS_WITHIN_DECLARED_SCOPE",dimension_csv_rows=len(rows),sources=len(sources),
                          output_directory=str(out),variants={name:{"gas_m3":a["fluid"]["part_signed_volume_sum_m3"],
                                                                   "physical_m3":a["physical"]["part_signed_volume_sum_m3"],
                                                                   "mass_kg_at_rho7900":a["physical"]["uniform_density_mass_kg_at_rho7900"]}
                                                            for name,a in audit["variants"].items()}),indent=2))


if __name__=="__main__":
    main()
