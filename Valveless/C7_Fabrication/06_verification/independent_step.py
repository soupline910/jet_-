#!/usr/bin/env python3
"""Fresh STEP readback through the installed OCC kernel, independently scripted.

No builder, producer validation function or producer module is imported. CadQuery
is used only as an installed OCC reader/API; this is not an independent-kernel
proof. BRep validity and pairwise Boolean/distance checks do not validate hot life.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import tempfile

import cadquery as cq
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp
from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Torus
from OCP.GProp import GProp_GProps

HERE=Path(__file__).resolve().parent


def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):
            h.update(b)
    return h.hexdigest()


def bounds(shape):
    if shape.isNull() or not shape.Vertices():
        return None
    b=shape.BoundingBox()
    return [[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]]


def shape_metrics(shape):
    vp=GProp_GProps();ap=GProp_GProps()
    volume_error=BRepGProp.VolumeProperties_s(shape.wrapped,vp,1e-12,True,False) if shape.Solids() else 0
    area_error=BRepGProp.SurfaceProperties_s(shape.wrapped,ap,1e-12,False)
    return {"valid":shape.isValid(),"solid_count":len(shape.Solids()),
            "shell_count":len(shape.Shells()),"face_count":len(shape.Faces()),
            "shell_closed_flags":[bool(s.wrapped.Closed()) for s in shape.Shells()],
            "area_mm2":ap.Mass(),"volume_mm3":vp.Mass(),
            "integration":{"method":"adaptive OCC Gauss; untriangulated exact surfaces","requested_relative_epsilon":1e-12,
                           "volume_estimated_relative_error":volume_error,"area_estimated_relative_error":area_error},
            "bbox_mm":bounds(shape),
            "face_geometry_counts":dict(Counter(f.geomType() for f in shape.Faces()))}


def surface_inventory(shape):
    def xyz(p):return [p.X(),p.Y(),p.Z()]
    def axis(a):return {"point_mm":xyz(a.Location()),"direction":xyz(a.Direction())}
    result=[]
    for index,face in enumerate(shape.Faces()):
        adaptor=BRepAdaptor_Surface(face.wrapped,True)
        record={"face_index":index,"geometry":face.geomType(),"area_mm2":face.Area(),
                "bbox_mm":bounds(face),"centroid_mm":list(face.Center().toTuple())}
        if adaptor.GetType()==GeomAbs_Plane:
            plane=adaptor.Plane();record["plane"]={"point_mm":xyz(plane.Location()),"normal":xyz(plane.Axis().Direction())}
        elif adaptor.GetType()==GeomAbs_Cylinder:
            c=adaptor.Cylinder();record["cylinder"]={**axis(c.Axis()),"radius_mm":c.Radius()}
        elif adaptor.GetType()==GeomAbs_Cone:
            c=adaptor.Cone();record["cone"]={**axis(c.Axis()),"reference_radius_mm":c.RefRadius(),"semi_angle_rad":c.SemiAngle()}
        elif adaptor.GetType()==GeomAbs_Torus:
            t=adaptor.Torus();record["torus"]={**axis(t.Axis()),"major_radius_mm":t.MajorRadius(),"minor_radius_mm":t.MinorRadius()}
        result.append(record)
    return result


def read_step(path):
    text=Path(path).read_text(errors="replace")
    units=re.findall(r"SI_UNIT\s*\(\s*([^,]*),\s*\.METRE\.\s*\)",text)
    products=re.findall(r"PRODUCT\s*\(\s*'((?:[^']|'')*)'\s*,\s*'((?:[^']|'')*)'",text)
    shape=cq.importers.importStep(str(path)).val()
    return shape,{"path":str(path),"sha256":sha(path),
                  "step_length_unit_prefixes":sorted(set(u.strip() for u in units)),
                  "millimetre_unit_declared":bool(units) and set(u.strip() for u in units)=={".MILLI."},
                  "products":[{"id":a,"name":b} for a,b in products],
                  "metrics":shape_metrics(shape)}


def pair_checks(solids):
    results=[]
    for i,a in enumerate(solids):
        ab=bounds(a)
        for j in range(i+1,len(solids)):
            b=solids[j];bb=bounds(b)
            disjoint_box=any(ab[1][k]<bb[0][k]-1e-4 or bb[1][k]<ab[0][k]-1e-4 for k in range(3))
            distance=a.distance(b)
            common=None;error=None
            if not disjoint_box:
                try:
                    shared=a.intersect(b)
                    common={"volume_mm3":shape_metrics(shared)["volume_mm3"],"face_count":len(shared.Faces()),
                            "solid_count":len(shared.Solids()),"valid":shared.isValid()}
                except Exception as exc:
                    error=f"{type(exc).__name__}: {exc}"
            if error:classification="BOOLEAN_ERROR"
            elif common and common["volume_mm3"]>1e-5:classification="FINITE_COMMON_VOLUME_REQUIRES_DESIGN_CLASSIFICATION"
            elif distance<=1e-4:classification="TOUCH_OR_SUBTOLERANCE_GAP_REQUIRES_EXPECTED_INTERFACE"
            else:classification="SEPARATED"
            results.append({"solid_i":i,"solid_j":j,"distance_mm":distance,
                            "bbox_disjoint_with_linear_tolerance":disjoint_box,
                            "common":common,"error":error,"classification":classification})
    return results


def compare_expected(actual,expected):
    checks=[]
    def add(name,a,e,t):
        checks.append({"quantity":name,"actual":a,"expected":e,"tolerance":t,
                       "status":"PASS" if abs(a-e)<=t else "FAIL"})
    for key in ("solid_count","shell_count","face_count"):
        if key in expected:add(key,actual[key],expected[key],0)
    for key,floor in (("volume_mm3",1e-5),("area_mm2",1e-4)):
        if key in expected:add(key,actual[key],expected[key],max(abs(expected[key])*1e-6,floor))
    if "bbox_mm" in expected:
        for end in range(2):
            for k in range(3):add(f"bbox_mm[{end}][{k}]",actual["bbox_mm"][end][k],expected["bbox_mm"][end][k],1e-4)
    return checks


def selfcheck():
    """Positive readback and failure-sensitive pair/metric cases, in a temp dir."""
    with tempfile.TemporaryDirectory(prefix="c7_iv_step_") as td:
        p=Path(td)/"known_box.step"
        cube=cq.Workplane("XY").box(2,3,4).val()
        cq.exporters.export(cube,str(p))
        shape,receipt=read_step(p)
        checks=compare_expected(receipt["metrics"],{"solid_count":1,"volume_mm3":24,"area_mm2":52,
                                                  "bbox_mm":[[-1,-1.5,-2],[1,1.5,2]]})
        if not all(c["status"]=="PASS" for c in checks) or not receipt["millimetre_unit_declared"]:
            raise AssertionError(receipt)
        overlapping=cube.translate((1,0,0));separated=cube.translate((4,0,0))
        pairs=pair_checks([cube,overlapping,separated])
        if pairs[0]["classification"]!="FINITE_COMMON_VOLUME_REQUIRES_DESIGN_CLASSIFICATION":
            raise AssertionError(pairs)
        if abs(pairs[0]["common"]["volume_mm3"]-12)>1e-8:
            raise AssertionError(pairs)
        if pairs[1]["classification"]!="SEPARATED" or abs(pairs[1]["distance_mm"]-2)>1e-8:
            raise AssertionError(pairs)
    return {"known_box_step_units_bounds_area_volume":"PASS","finite_overlap_detected":"PASS",
            "known_separation_detected":"PASS"}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--step",type=Path,action="append",default=[])
    ap.add_argument("--expected",type=Path,help="Independent expected table keyed by exact path string")
    ap.add_argument("--pairs",action="store_true",help="Check all solids in each file pairwise")
    ap.add_argument("--out",type=Path,default=HERE/"independent_step_results.json")
    opt=ap.parse_args()
    expected=json.loads(opt.expected.read_text()) if opt.expected else {}
    records=[]
    for path in opt.step:
        shape,record=read_step(path)
        record["solids"]=[shape_metrics(s) for s in shape.Solids()]
        record["surface_inventory"]=surface_inventory(shape)
        record["expected_comparisons"]=compare_expected(record["metrics"],expected[str(path)]) if str(path) in expected else []
        if opt.pairs:record["all_solid_pairs"]=pair_checks(shape.Solids())
        record["basic_readback_status"]="PASS" if record["millimetre_unit_declared"] and record["metrics"]["valid"] and record["metrics"]["solid_count"]>0 and all(s["volume_mm3"]>0 and all(s["shell_closed_flags"]) for s in record["solids"]) else "FAIL"
        records.append(record)
    result={"schema":"c7_independent_step_v1","checker_sha256":sha(__file__),
            "kernel_independence":"same installed OCC kernel; independent reader/check code; no producer imports",
            "selfchecks":selfcheck(),"files":records,
            "interpretation":"Basic readback/validity is not full geometry, contact, partition, fabrication or hot release"}
    opt.out.parent.mkdir(parents=True,exist_ok=True)
    opt.out.write_text(json.dumps(result,indent=2)+"\n")
    failed=any(r["basic_readback_status"]!="PASS" or any(c["status"]!="PASS" for c in r["expected_comparisons"]) for r in records)
    print(json.dumps({"output":str(opt.out),"files":len(records),"selfchecks":result["selfchecks"],
                      "basic_readback_status":"FAIL" if failed else ("PASS" if records else "NOT_REQUESTED")}))
    return 1 if failed else 0


if __name__=="__main__":raise SystemExit(main())
