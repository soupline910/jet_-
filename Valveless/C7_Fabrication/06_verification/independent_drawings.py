#!/usr/bin/env python3
"""Independent drawing-ledger arithmetic and actual PDF vector/scale audit.

No drawing producer is imported. All 75 ledger dimensions are separately
recomputed from the master. Cutting-page PDF paths, not just their labels or SVG
sources, are measured at physical PDF points. Native PDF cubic arc approximation
is explicitly checked against the analytic circle; no free scale fit is used.
"""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path

import fitz
from svgpathtools import CubicBezier

from independent_master import analytic

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
DRAW=HERE.parent/"03_drawings"
MM=25.4/72
NET=(19/255,91/255,132/255)
TRIM=(160/255,74/255,18/255)


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def expected_dimensions(m):
    t=m["fabrication"]["wall_nominal_mm"];k=m["fabrication"]["neutral_fraction"];a=m["fabrication"]["trim_allowance_mm"]
    out={}
    for key,g in m["gaspath"].items():
        p=g["part_id"];d={}
        if key=="return_bend":
            d={"CLR":g["centerline_radius_mm"],"ANG":g["angle_deg"],
               "SPAN":2*g["centerline_radius_mm"],"ARC":math.radians(g["angle_deg"])*g["centerline_radius_mm"],
               "ID":g["inner_diameter_mm"],"OD":g["inner_diameter_mm"]+2*t,"T":t}
        else:
            h=g["x1_mm"]-g["x0_mm"]
            d={"L":h,"X0":g["x0_mm"],"X1":g["x1_mm"],"T":t}
            if "inner_diameter_mm" in g:
                D=g["inner_diameter_mm"];circ=math.pi*(D+2*k*t)
                d.update({"WRAP":circ,"BLANK-L":h+2*a,"BLANK-W":circ+2*a,"ID":D,"OD":D+2*t})
            else:
                r0=g["inner_diameter_x0_mm"]/2;r1=g["inner_diameter_x1_mm"]/2;dr=abs(r1-r0)
                s=math.hypot(h,dr);rad=t*s/h;mi=min(r0,r1)+k*rad;ma=max(r0,r1)+k*rad
                d.update({"S":s,"DR":rad,"STEP":rad-t,"RIN":mi*s/dr,"ROUT":ma*s/dr,
                          "THETA":360*dr/s,"ID0":2*r0,"ID1":2*r1,"OD0":2*(r0+rad),"OD1":2*(r1+rad)})
        out.update({"D-"+p+"-"+key:value for key,value in d.items()})
    for key in ("axis_x_mm","axis_y_mm","tip_z_mm","end_z_mm","cap_z0_mm","cap_z1_mm",
                "outer_diameter_mm","inner_diameter_mm","cap_diameter_mm","nominal_chamber_hole_diameter_mm"):
        out["D-SVC-"+key]=m["service_interface"][key]
    bounds=analytic(m)["assembly_bbox_mm"]
    for i,axis in enumerate("XYZ"):out["D-GA-"+axis]=bounds[1][i]-bounds[0][i]
    return out


def same_color(actual,expected):
    return actual is not None and max(abs(a-b) for a,b in zip(actual,expected))<1e-5


def pdf_curve_samples(item):
    if item[0]=="l":return [complex(item[1].x*MM,item[1].y*MM),complex(item[2].x*MM,item[2].y*MM)]
    if item[0]=="c":
        curve=CubicBezier(*(complex(p.x*MM,p.y*MM) for p in item[1:]))
        return [curve.point(i/200) for i in range(201)]
    if item[0]=="re":
        r=item[1]
        return [complex(x*MM,y*MM) for x,y in ((r.x0,r.y0),(r.x1,r.y0),(r.x1,r.y1),(r.x0,r.y1))]
    raise ValueError("Unsupported PDF drawing item: "+item[0])


def main():
    mp=HERE.parent/"01_parameters/master.json";m=json.loads(mp.read_text());master_sha=sha(mp)
    expected=expected_dimensions(m)
    lp=DRAW/"dimension_ledger.json";ledger=json.loads(lp.read_text())
    ip=DRAW/"sheet_index.json";index=json.loads(ip.read_text())
    fp=DRAW/"flat_pattern_geometry.json";flat=json.loads(fp.read_text())
    sp=DRAW/"source_manifest.json";manifest=json.loads(sp.read_text())
    checks=[];pages=[];inputs=[mp,lp,ip,fp,sp]
    def check(id_,actual,exp,tol=0):
        passed=abs(actual-exp)<=tol if isinstance(actual,(int,float)) and isinstance(exp,(int,float)) else actual==exp
        checks.append({"id":id_,"actual":actual,"expected":exp,"tolerance":tol,"status":"PASS" if passed else "FAIL"})
    for name,d in (("ledger",ledger),("index",index),("manifest",manifest)):
        check(name+".master_sha",d["master_sha256"],master_sha)
    check("dimension_members_exact",sorted(x["id"] for x in ledger["dimensions"]),sorted(expected))
    for row in ledger["dimensions"]:
        eid=row["id"];check(eid,row["value"],expected[eid],max(abs(expected[eid])*1e-10,1e-7))
        check(eid+".master_sha",row["master_sha256"],master_sha)
        check(eid+".nominal_provenance",row["status"] in {"NOMINAL_NOT_MEASURED","PROPOSED_STOCK_NOT_STRUCTURAL_MINIMUM","NOMINAL_GEOMETRY_ATTACHMENT_SEAL_HOLD"},True)
        for ref in row["master_refs"]:
            value=m
            for key in ref.split("."):value=value[key]
    for item in manifest["files"]:
        path=REPO/item["path"]
        if not path.exists():path=REPO/"Valveless"/item["path"]
        check("source_sha:"+item["path"],sha(path),item["sha256"])
    combined=DRAW/"C7_Valveless_Fabrication_Review_KO.pdf";inputs.append(combined)
    with fitz.open(combined) as doc:
        check("combined_page_count",len(doc),index["sheet_count"])
        for number,item in enumerate(index["sheets"]):
            p=doc[number];h=p.rect.height*MM;w=p.rect.width*MM;text=p.get_text()
            check(f"page{number+1}.width_mm",w,item["paper_mm"][0],0.1)
            check(f"page{number+1}.height_mm",h,item["paper_mm"][1],0.1)
            check(f"page{number+1}.revision",m["revision"] in text,True)
            check(f"page{number+1}.nominal_not_asbuilt","NOT AS BUILT" in text,True)
            check(f"page{number+1}.unreleased","HOT RELEASE = FALSE" in text,True)
            check(f"page{number+1}.no_replacement_glyph","\ufffd" in text,False)
            bad=[];used_font_names=set()
            for block in p.get_text("dict")["blocks"]:
                for line in block.get("lines",[]):
                    for span in line["spans"]:
                        used_font_names.add(span["font"])
                        x0,y0,x1,y1=span["bbox"]
                        if min(x0,y0)<-0.1/MM or x1>p.rect.width+0.1/MM or y1>p.rect.height+0.1/MM:
                            bad.append({"text":span["text"],"bbox_mm":[v*MM for v in span["bbox"]]})
            check(f"page{number+1}.text_outside_canvas_count",len(bad),0)
            font_status=[]
            for font in p.get_fonts(full=True):
                data=doc.extract_font(font[0])
                used=font[3].split("+")[-1] in used_font_names
                font_status.append({"name":font[3],"embedded_bytes":len(data[3]),"used_in_text_spans":used})
                if used:check(f"page{number+1}.used_font_embedded:{font[3]}",len(data[3])>0,True)
            with fitz.open(DRAW/item["pdf"]) as one:
                check(f"page{number+1}.individual_text_matches_combined",one[0].get_text(),text)
            pages.append({"sheet":number+1,"size_mm":[w,h],"text_outside_canvas":bad,"fonts":font_status})
        for pid,shape in flat.items():
            p=doc[shape["sheet_number"]-1];height=p.rect.height*MM
            check(pid+".flat_master_sha",shape["master_sha256"],master_sha)
            curves=p.get_drawings();tx,ty=shape["paper_translation_mm"]
            geometry=[]
            for label,color in (("net",NET),("trim",TRIM)):
                candidates=[d for d in curves if same_color(d.get("color"),color)]
                if shape["type"]=="rectangle":
                    rects=[it[1] for d in candidates for it in d["items"] if it[0]=="re"]
                    check(pid+"."+label+".rectangle_count",len(rects),1)
                    if len(rects)!=1:continue
                    r=rects[0];v=shape[label]
                    ref=[tx+v["x0"],height-ty-v["y1"],tx+v["x1"],height-ty-v["y0"]]
                    for i in range(4):check(pid+f".{label}.rectangle_corner[{i}]_mm",r[i]*MM,ref[i],0.1)
                    samples=[z for d in candidates for item in d["items"] if item[0]=="re" for z in pdf_curve_samples(item)]
                    geometry.extend(samples)
                else:
                    radius_expected=[shape[label]["ri"],shape[label]["ro"]]
                    paths=[d for d in candidates if any(item[0]=="c" for item in d["items"])]
                    check(pid+"."+label+".arc_count",len(paths),2)
                    for i,path in enumerate(sorted(paths,key=lambda d:d["rect"].width)):
                        points=[z for item in path["items"] for z in pdf_curve_samples(item)]
                        chart=[complex(z.real-tx,height-z.imag-ty) for z in points]
                        deviations=[abs(abs(z)-radius_expected[i]) for z in chart]
                        check(pid+f".{label}.arc[{i}].maximum_circle_deviation_mm",max(deviations),0,0.1)
                        geometry.extend(points)
                    for d in candidates:
                        if len(d["items"])==1 and d["items"][0][0]=="l":geometry.extend(pdf_curve_samples(d["items"][0]))
                if geometry:
                    check(pid+f".{label}.pattern_above_footer",max(z.imag for z in geometry)<=height-33-0.1,True)
                    check(pid+f".{label}.pattern_below_header",min(z.imag for z in geometry)>=24+0.1,True)
            # Actual horizontal 100mm vector, identified by two vertical end ticks.
            bars=[]
            for d in curves:
                if len(d["items"])==1 and d["items"][0][0]=="l" and d.get("fill") is None:
                    a,b=d["items"][0][1:]
                    length=math.dist(a,b)*MM
                    if abs(a.y-b.y)*MM<0.001 and abs(length-100)<0.1:bars.append(length)
            check(pid+".100mm_scale_bar_present",len(bars)>0,True)
            for i,bar in enumerate(bars):check(pid+f".scale_bar[{i}]_mm",bar,100,0.1)
            pages[shape["sheet_number"]-1]["cut_pattern_physical_geometry_checked"]=True
    result={"schema":"c7_independent_drawing_audit_v1","master_sha256":master_sha,"code_sha256":sha(__file__),
            "inputs":[{"path":str(p.relative_to(REPO)),"sha256":sha(p)} for p in inputs],
            "scope":"All ledger arithmetic/source binding; actual PDF page/text/font and cutting-path/scale checks. Visual section/view/BOM review is separately documented.",
            "checks":checks,"pages":pages,"status":"PASS" if all(x["status"]=="PASS" for x in checks) else "FAIL"}
    out=HERE/"independent_drawings_results.json"
    if out.exists():
        history=HERE/"history";history.mkdir(exist_ok=True)
        prior=history/(out.stem+"_"+sha(out)[:16]+".json")
        if not prior.exists():prior.write_bytes(out.read_bytes())
    out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"output":str(out),"checks":len(checks),"failures":sum(x["status"]!="PASS" for x in checks),"status":result["status"]}))
    return 0 if result["status"]=="PASS" else 1


if __name__=="__main__":raise SystemExit(main())
