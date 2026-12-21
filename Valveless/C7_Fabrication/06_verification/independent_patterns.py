#!/usr/bin/env python3
"""Read actual DXF/SVG paths and compare with separate neutral-surface formulas.

No manufacturing producer code is imported. DXF arcs/lines are independently
joined and integrated by Green's theorem. SVG text bounds are queried in a
temporary copy with generated IDs; no producer file is modified.
"""
from __future__ import annotations
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from svgpathtools import parse_path

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
MFG=HERE.parent/"04_manufacturing"


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dxf_entities(path):
    lines=Path(path).read_text().splitlines()
    if len(lines)%2:raise ValueError("Odd DXF group-code line count")
    pairs=[(int(lines[i].strip()),lines[i+1].strip()) for i in range(0,len(lines),2)]
    units=None
    for i,(code,value) in enumerate(pairs):
        if code==9 and value=="$INSUNITS":units=pairs[i+1][1]
    entities=[];inside=False;current=None
    for i,(code,value) in enumerate(pairs):
        if code==2 and value=="ENTITIES":inside=True;continue
        if inside and code==0:
            if current:entities.append(current)
            if value=="ENDSEC":break
            current={"kind":value,"groups":{}}
        elif inside and current:
            current["groups"].setdefault(code,[]).append(value)
    return units,entities


def curve(entity):
    g=entity["groups"]
    f=lambda n:float(g[n][0])
    if entity["kind"]=="LINE":
        a=(f(10),f(20));b=(f(11),f(21))
        return {"kind":"line","start":a,"end":b,"length":math.dist(a,b),"g":g}
    if entity["kind"]=="ARC":
        cx,cy,r=f(10),f(20),f(40)
        a0=math.radians(f(50));delta=math.radians((f(51)-f(50))%360)
        a1=a0+delta
        return {"kind":"arc","center":(cx,cy),"radius":r,"a0":a0,"delta":delta,
                "start":(cx+r*math.cos(a0),cy+r*math.sin(a0)),
                "end":(cx+r*math.cos(a1),cy+r*math.sin(a1)),"length":r*delta,"g":g}
    raise ValueError(entity["kind"])


def green_integral(c,reverse):
    if c["kind"]=="line":
        a,b=(c["end"],c["start"]) if reverse else (c["start"],c["end"])
        return (a[0]*b[1]-a[1]*b[0])/2
    a0=c["a0"]+c["delta"] if reverse else c["a0"]
    delta=-c["delta"] if reverse else c["delta"]
    a1=a0+delta;cx,cy=c["center"];r=c["radius"]
    return (r*r*delta+cx*r*(math.sin(a1)-math.sin(a0))-cy*r*(math.cos(a1)-math.cos(a0)))/2


def loop_metrics(curves):
    if not curves:raise ValueError("Empty contour")
    unused=set(range(1,len(curves)));end=curves[0]["end"];start=curves[0]["start"]
    integral=green_integral(curves[0],False);gaps=[]
    while unused:
        options=[]
        for i in unused:
            options.append((math.dist(end,curves[i]["start"]),i,False))
            options.append((math.dist(end,curves[i]["end"]),i,True))
        distance,i,reverse=min(options)
        if distance>1e-4:raise ValueError(f"Contour not closed; nearest gap {distance} mm")
        gaps.append(distance);integral+=green_integral(curves[i],reverse)
        end=curves[i]["start"] if reverse else curves[i]["end"];unused.remove(i)
    gaps.append(math.dist(end,start))
    return {"curve_count":len(curves),"area_mm2":abs(integral),
            "perimeter_mm":sum(c["length"] for c in curves),"maximum_endpoint_gap_mm":max(gaps)}


def svg_text_bounds(path):
    root=ET.parse(path).getroot();ids=[]
    for i,node in enumerate(root.iter()):
        if node.tag.rsplit("}",1)[-1]=="text":
            node.attrib["id"]=f"iv_text_{i}";ids.append((node.attrib["id"],"".join(node.itertext())))
    with tempfile.TemporaryDirectory(prefix="c7_iv_svg_") as td:
        temp=Path(td)/"query.svg";ET.ElementTree(root).write(temp,encoding="utf-8",xml_declaration=True)
        process=subprocess.run(["inkscape",str(temp),"--query-all"],text=True,capture_output=True,check=True)
        box={}
        for line in process.stdout.splitlines():
            fields=line.split(",")
            if len(fields)==5:
                try:box[fields[0]]=list(map(float,fields[1:]))
                except ValueError:pass
    w=float(root.attrib["width"].removesuffix("mm"))*96/25.4
    h=float(root.attrib["height"].removesuffix("mm"))*96/25.4
    results=[]
    for id_,text in ids:
        if id_ not in box:
            results.append({"text":text,"status":"NOT_ASSESSED"});continue
        x,y,bw,bh=box[id_]
        clip=max(-x,-y,x+bw-w,y+bh-h,0)
        results.append({"text":text,"bbox_px":[x,y,bw,bh],"clip_outside_page_mm":clip*25.4/96,
                        "status":"PASS" if clip<=1e-3 else "CLIPPED"})
    return results


def main():
    ppath=REPO/"Valveless/C5_Integrated_Pulsejet/shared/parameters.json"
    p=json.loads(ppath.read_text());g=p["geometry"]["variants"]["minimum_change"]
    proposal_path=MFG/"manufacturing_proposal.json";prop=json.loads(proposal_path.read_text())
    master_path=HERE.parent/"01_parameters/master.json";master=json.loads(master_path.read_text())
    t=master["fabrication"]["wall_nominal_mm"]
    allowance=master["fabrication"]["trim_allowance_mm"]
    expected={}
    for name,rad,length in (("chamber",g["chamber"]["inner_radius_m"],g["chamber"]["x1_m"]-g["chamber"]["x0_m"]),
                            ("inlet",g["inlet"]["inner_radius_m"],g["inlet"]["mouth_x_m"]-g["inlet"]["transition_x1_m"]),
                            ("tail",g["tail"]["inner_radius_m"],g["tail"]["mouth_x_m"]-g["tail"]["x0_m"])):
        l=length*1000;c=2*math.pi*(rad*1000+t/2)
        expected[name]={"kind":"rectangle","net_lengths_mm":[l,l,c,c],
                        "net_area_mm2":l*c,"net_perimeter_mm":2*(l+c),
                        "blank_area_mm2":(l+2*allowance)*(c+2*allowance)}
    for name,r0,r1,h in (("inlet_cone",g["chamber"]["inner_radius_m"],g["inlet"]["inner_radius_m"],g["inlet"]["transition_x1_m"]-g["inlet"]["transition_x0_m"]),
                          ("rear_cone",g["rear_transition"]["inner_radius_start_m"],g["rear_transition"]["inner_radius_end_m"],g["rear_transition"]["x1_m"]-g["rear_transition"]["x0_m"])):
        r0,r1=sorted((r0*1000,r1*1000));h*=1000;delta=r1-r0;s=math.hypot(h,delta)
        q=t*s/(2*h);small=(r0+q)*s/delta;large=(r1+q)*s/delta;theta=2*math.pi*delta/s
        expected[name]={"kind":"sector","net_radii_mm":[small,large],"net_angle_deg":math.degrees(theta),
                        "net_lengths_mm":[s,s,small*theta,large*theta],
                        "net_area_mm2":math.pi*(r0+r1+2*q)*s,"net_perimeter_mm":2*s+(small+large)*theta}
    checks=[];records=[];inputs=[ppath,proposal_path,master_path]
    def check(name,actual,nominal,tol):
        checks.append({"id":name,"actual":actual,"expected":nominal,"tolerance":tol,
                       "status":"PASS" if abs(actual-nominal)<=tol else "FAIL"})
    for name,e in expected.items():
        dx=MFG/"patterns"/(name+".dxf");sv=MFG/"patterns"/(name+".svg");inputs.extend((dx,sv))
        units,ents=dxf_entities(dx)
        check(name+".DXF_INSUNITS",int(units or -1),4,0)
        layers={}
        for entity in ents:
            if entity["kind"] in ("LINE","ARC"):
                layer=entity["groups"].get(8,[""])[0]
                layers.setdefault(layer,[]).append(curve(entity))
        if not set(layers)<=set(master["fabrication"]["flat_pattern_layers"]):
            raise ValueError("Raw DXF geometry layers disagree with frozen master")
        net=loop_metrics(layers["NET_GEOMETRY"]);blank=loop_metrics(layers["TRIM_ALLOWANCE"])
        check(name+".net_perimeter_mm",net["perimeter_mm"],e["net_perimeter_mm"],0.1)
        # Area tolerance is perimeter times path tolerance, not an arbitrary %.
        check(name+".net_area_mm2",net["area_mm2"],e["net_area_mm2"],e["net_perimeter_mm"]*0.1)
        for i,(a,b) in enumerate(zip(sorted(c["length"] for c in layers["NET_GEOMETRY"]),sorted(e["net_lengths_mm"]))):
            check(f"{name}.net_edge_length[{i}]_mm",a,b,0.1)
        if e["kind"]=="sector":
            arcs=sorted((c for c in layers["NET_GEOMETRY"] if c["kind"]=="arc"),key=lambda c:c["radius"])
            for i,c in enumerate(arcs):
                check(f"{name}.sector_radius[{i}]_mm",c["radius"],e["net_radii_mm"][i],0.1)
                check(f"{name}.sector_angle[{i}]_deg",math.degrees(c["delta"]),e["net_angle_deg"],0.01)
        else:check(name+".blank_area_mm2",blank["area_mm2"],e["blank_area_mm2"],blank["perimeter_mm"]*0.1)
        root=ET.parse(sv).getroot();vw=list(map(float,root.attrib["viewBox"].split()))
        width=float(root.attrib["width"].removesuffix("mm"));height=float(root.attrib["height"].removesuffix("mm"))
        check(name+".svg_x_mm_per_viewbox_unit",width/vw[2],1,0.001)
        check(name+".svg_y_mm_per_viewbox_unit",height/vw[3],1,0.001)
        svg_shapes=[]
        for group in root:
            if group.tag.rsplit("}",1)[-1]!="g":continue
            transform=group.attrib.get("transform","")
            if not re.fullmatch(r"translate\([-+\d.eE]+ [-+\d.eE]+\) scale\(1 -1\)",transform):
                raise ValueError("New SVG transform requires explicit independent support: "+transform)
            for node in group:
                tag=node.tag.rsplit("}",1)[-1]
                if tag=="path":
                    path=parse_path(node.attrib["d"])
                    svg_shapes.append({"stroke":node.attrib.get("stroke"),"perimeter_mm":path.length(error=1e-11),"closed":path.isclosed()})
                elif tag=="rect":
                    svg_shapes.append({"stroke":node.attrib.get("stroke"),"perimeter_mm":2*(float(node.attrib["width"])+float(node.attrib["height"])),"closed":True})
        for s in svg_shapes:
            match=net if s["stroke"]=="black" else blank
            check(name+f".svg_dxf_perimeter_{s['stroke']}_mm",s["perimeter_mm"],match["perimeter_mm"],0.1)
            check(name+f".svg_closed_{s['stroke']}",int(s["closed"]),1,0)
        texts=svg_text_bounds(sv)
        records.append({"part":name,"expected":e,"net_DXF":net,"blank_DXF":blank,
                        "SVG_shapes":svg_shapes,"SVG_text_bounds":texts})
    result={"schema":"c7_independent_pattern_audit_v1","code_sha256":sha(__file__),
            "source_status":"Root frozen master controls thickness/trim; inherited C5 main gas dimensions independently establish neutral pattern references",
            "root_master_sha256":sha(master_path),
            "inputs":[{"path":str(f.relative_to(REPO)),"sha256":sha(f)} for f in inputs],
            "checks":checks,"parts":records,
            "geometry_status":"PASS" if all(c["status"]=="PASS" for c in checks) else "FAIL",
            "text_clipping_count":sum(t["status"]=="CLIPPED" for p in records for t in p["SVG_text_bounds"]),
            "scope":"Digital path/scale arithmetic; process, kerf, shrinkage and plastic forming remain uncalibrated"}
    out=HERE/"independent_patterns_results.json"
    if out.exists():
        history=HERE/"history";history.mkdir(exist_ok=True)
        prior=history/(out.stem+"_"+sha(out)[:16]+".json")
        if not prior.exists():prior.write_bytes(out.read_bytes())
    out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"output":str(out),"geometry_checks":len(checks),"failures":sum(c["status"]!="PASS" for c in checks),"text_clipping_count":result["text_clipping_count"]}))
    return 0 if result["geometry_status"]=="PASS" and not result["text_clipping_count"] else 1


if __name__=="__main__":raise SystemExit(main())
