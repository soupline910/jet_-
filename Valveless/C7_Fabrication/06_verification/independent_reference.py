#!/usr/bin/env python3
"""Independent C5 nominal geometry arithmetic and immutable-input receipt.

No producer module is imported. Output excludes the service lumen unless it can
be independently integrated; no partial body volume is labelled a full volume.
Run from any working directory. This is a verifier, not the manufacturing source.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def cylinder_mm(radius: float, length: float) -> dict:
    return {"volume_mm3": math.pi * radius**2 * length,
            "lateral_area_mm2": 2 * math.pi * radius * length}


def frustum_mm(r0: float, r1: float, height: float) -> dict:
    slant = math.hypot(height, r1 - r0)
    return {"volume_mm3": math.pi * height * (r0*r0+r0*r1+r1*r1)/3,
            "lateral_area_mm2": math.pi * (r0+r1) * slant,
            "slant_mm": slant,
            "dr_dx": (r1-r0)/height}


def sector_development_mm(r0: float, r1: float, height: float) -> dict:
    """Ideal developable neutral cone, without allowances or forming validation."""
    inner, outer = sorted((r0, r1))
    delta = outer-inner
    if delta == 0:
        return {"kind": "cylinder", "width_mm": 2*math.pi*inner,
                "length_mm": height, "allowances_included": False}
    slant = math.hypot(height, delta)
    large = slant * outer/delta
    small = slant * inner/delta
    theta = 2*math.pi*delta/slant
    return {"kind": "annular_sector", "outer_sector_radius_mm": large,
            "inner_sector_radius_mm": small,
            "sector_angle_rad": theta, "sector_angle_deg": math.degrees(theta),
            "large_arc_length_mm": large*theta,
            "small_arc_length_mm": small*theta,
            "slant_mm": slant,
            "neutral_surface_area_mm2": theta*(large*large-small*small)/2,
            "allowances_included": False}


def half_torus_mm(path_radius: float, tube_radius: float) -> dict:
    length = math.pi*path_radius
    return {"centerline_length_mm": length,
            "volume_mm3": math.pi*tube_radius**2*length,
            "lateral_area_mm2": 2*math.pi*tube_radius*length,
            "developability": "nondevelopable; no exact strain-free single flat sheet"}


def arithmetic_selfcheck() -> list[dict]:
    checks = []
    def check(name: str, measured: float, expected: float) -> None:
        tol = max(abs(expected)*1e-10, 1e-7)
        checks.append({"id": name, "actual": measured, "expected": expected,
                       "absolute_difference": abs(measured-expected), "tolerance": tol,
                       "status": "PASS" if abs(measured-expected) <= tol else "FAIL"})
    c = cylinder_mm(2, 3)
    check("cylinder_known_volume", c["volume_mm3"], 12*math.pi)
    f = frustum_mm(1, 3, 4)
    check("frustum_known_volume", f["volume_mm3"], 52*math.pi/3)
    for r0, r1, h in ((1,3,4), (56,19.5,70), (29.5,56,45)):
        d = sector_development_mm(r0,r1,h)
        tag = f"frustum_{r0}_{r1}_{h}"
        check(tag+"_large_arc", d["large_arc_length_mm"], 2*math.pi*max(r0,r1))
        check(tag+"_small_arc", d["small_arc_length_mm"], 2*math.pi*min(r0,r1))
        check(tag+"_area", d["neutral_surface_area_mm2"], frustum_mm(r0,r1,h)["lateral_area_mm2"])
    check("half_torus_pappus", half_torus_mm(3,1)["volume_mm3"], 3*math.pi**2)
    return checks


def reference(parameters: dict) -> dict:
    g = parameters["geometry"]["variants"]["minimum_change"]
    mm = lambda x: 1000*x
    ch, inlet, rear, tail, bend = (g[k] for k in ("chamber","inlet","rear_transition","tail","return_bend"))
    rch, rin, rt = (mm(d["inner_radius_m"]) for d in (ch,inlet,tail))
    lengths = {
        "inlet_straight": mm(inlet["mouth_x_m"]-inlet["transition_x1_m"]),
        "inlet_transition": mm(inlet["transition_x1_m"]-inlet["transition_x0_m"]),
        "chamber": mm(ch["x1_m"]-ch["x0_m"]),
        "rear_transition": mm(rear["x1_m"]-rear["x0_m"]),
        "return_bend": math.pi*mm(bend["centerline_radius_m"]),
        "tail_straight": mm(tail["mouth_x_m"]-tail["x0_m"])
    }
    parts = {
        "inlet_straight": cylinder_mm(rin,lengths["inlet_straight"]),
        "inlet_transition": frustum_mm(rch,rin,lengths["inlet_transition"]),
        "chamber": cylinder_mm(rch,lengths["chamber"]),
        "rear_transition": frustum_mm(rt,rch,lengths["rear_transition"]),
        "return_bend": half_torus_mm(mm(bend["centerline_radius_m"]),rt),
        "tail_straight": cylinder_mm(rt,lengths["tail_straight"])
    }
    cones = {}
    for name, r0, r1 in (("inlet_transition",rch,rin),("rear_transition",rt,rch)):
        h = lengths[name]
        slope = (r1-r0)/h
        factor = math.hypot(1,slope)
        cones[name] = {
            "inner_surface_development_only": sector_development_mm(r0,r1,h),
            "normal_thickness_from_1mm_radial_offset_mm": 1/factor,
            "radial_offset_for_1mm_normal_sheet_mm": factor,
            "neutral_radial_offset_for_1mm_normal_sheet_K0p5_mm": 0.5*factor,
            "neutral_development_for_1mm_normal_sheet_K0p5": sector_development_mm(r0+0.5*factor,r1+0.5*factor,h),
            "note": "K=0.5 is an explicit ideal mid-surface assumption, not an experimentally calibrated bend allowance; junction trims are not included"
        }
    gas_volume = sum(p["volume_mm3"] for p in parts.values())
    return {
        "identity": "C5.minimum_change ideal analytic nominal gas path",
        "not_measurements": True,
        "provenance": "C5 parameters design choice; exact analytic integration of six regular segments",
        "lengths_mm": lengths,
        "inlet_mouth_to_tail_mouth_centerline_mm": sum(lengths.values()),
        "gas_diameters_mm": {"chamber":2*rch,"inlet":2*rin,"tail":2*rt},
        "mouth_outward_normals": {"inlet":[1,0,0],"tail":[1,0,0]},
        "parts": parts,
        "main_gaspath_volume_excluding_service_mm3": gas_volume,
        "main_gaspath_volume_excluding_service_m3": gas_volume/1e9,
        "main_gas_wall_area_excluding_ports_and_mouths_mm2": sum(p["lateral_area_mm2"] for p in parts.values()),
        "cone_thickness_and_ideal_development": cones,
        "excluded": ["service-lumen Boolean union and cap", "wall mass", "actual measured geometry", "weld beads", "fabrication allowances", "hot deformation"]
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,default=HERE/"independent_reference_results.json")
    args = ap.parse_args()
    baseline_path = HERE.parent/"00_basis/BASELINE.json"
    parameters_path = REPO/"Valveless/C5_Integrated_Pulsejet/shared/parameters.json"
    baseline = json.loads(baseline_path.read_text())
    preserve=[]
    for item in baseline["files"]:
        path=REPO/item["path"]
        actual=digest(path) if path.exists() else None
        preserve.append({"path":item["path"],"expected_sha256":item["sha256"],
                         "actual_sha256":actual,"status":"PASS" if actual==item["sha256"] else "FAIL"})
    selftests=arithmetic_selfcheck()
    out={"schema":"c7_independent_reference_results_v1",
         "created_utc":datetime.now(timezone.utc).isoformat(),
         "code_sha256":digest(Path(__file__)),
         "input_sha256":{str(parameters_path.relative_to(REPO)):digest(parameters_path),
                         str(baseline_path.relative_to(REPO)):digest(baseline_path)},
         "independence":"Python standard library only; no C5/C6/C7 producer modules imported",
         "baseline_preservation":preserve,"arithmetic_selfchecks":selftests,
         "nominal_reference":reference(json.loads(parameters_path.read_text())),
         "hot_engine_release":"MISSING_INPUT; not assessed by these geometry calculations"}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n")
    passed=all(x["status"]=="PASS" for x in preserve+selftests)
    print(json.dumps({"output":str(args.out),"baseline_checks":len(preserve),
                      "arithmetic_checks":len(selftests),"status":"PASS" if passed else "FAIL",
                      "gaspath_centerline_mm":out["nominal_reference"]["inlet_mouth_to_tail_mouth_centerline_mm"],
                      "gaspath_volume_m3_excluding_service":out["nominal_reference"]["main_gaspath_volume_excluding_service_m3"]}))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
