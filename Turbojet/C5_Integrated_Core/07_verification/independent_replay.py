#!/usr/bin/env python3
"""Independent verifier: no imports from C2/C3/C5 design or analysis code.

Reads ASCII OpenFOAM primitive/face-flux files and mesh polygon vertices.
Reconstructs C2-A directly from its explicit input snapshot and elementary
perfect-gas energy/isentropic/nozzle equations. This verifies arithmetic and
saved fields, not physical adequacy, CFD re-solution, or a working engine.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re

NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def clean(text):
    return re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)

def balanced(text, start, opening="(", closing=")"):
    assert text[start] == opening
    depth = 0
    for i in range(start, len(text)):
        if text[i] == opening:
            depth += 1
        elif text[i] == closing:
            depth -= 1
            if depth == 0:
                return text[start+1:i], i+1
    raise ValueError("Unclosed block")

def outer_list(path):
    txt = clean(Path(path).read_text())
    m = re.search(r"\b(\d+)\s*\(", txt)
    if not m:
        raise ValueError(f"No counted mesh list: {path}")
    body, _ = balanced(txt, txt.index("(", m.start()))
    return int(m.group(1)), body

def blocks(txt):
    result = {}
    pos = 0
    while (m := re.search(r'([\w.\-]+|"[^"]+")\s*\{', txt[pos:])):
        key = m.group(1).strip('"')
        first = pos + m.end() - 1
        body, pos = balanced(txt, first, "{", "}")
        result[key] = body
    return result

def boundary(path):
    _, txt = outer_list(path)
    result = {}
    for name, body in blocks(txt).items():
        result[name] = {
            "count": int(re.search(r"\bnFaces\s+(\d+)", body).group(1)),
            "start": int(re.search(r"\bstartFace\s+(\d+)", body).group(1)),
            "type": re.search(r"\btype\s+(\w+)", body).group(1),
        }
    return result

def value_from(body, count, vector=False, key="value"):
    m = re.search(rf"\b{key}\s+(uniform|nonuniform)\s+", body)
    if not m:
        raise ValueError(f"No explicit {key}")
    rem = body[m.end():]
    if m.group(1) == "uniform":
        expression = rem[:rem.index(";")]
        vals = [float(s) for s in re.findall(NUMBER, expression)]
        val = vals if vector else vals[0]
        return [val[:] if vector else val for _ in range(count)]
    lst = re.match(r"List<\w+>\s+(\d+)\s*\(", rem)
    if not lst:
        raise ValueError("Unsupported nonuniform format")
    assert int(lst.group(1)) == count, (int(lst.group(1)), count)
    content, _ = balanced(rem, rem.index("(", lst.start()))
    vals = [float(s) for s in re.findall(NUMBER, content)]
    if vector:
        assert len(vals) == count*3
        return [vals[j:j+3] for j in range(0, len(vals), 3)]
    assert len(vals) == count
    return vals

def field_boundaries(path, patches, vector=False):
    path=Path(path)
    txt = clean(Path(path).read_text())
    start = txt.index("{", txt.index("boundaryField"))
    outer, _ = balanced(txt, start, "{", "}")
    raw = blocks(outer)
    out={}
    for patch in ("inlet", "outlet"):
        body=raw[patch]
        if re.search(r"\bvalue\s+(uniform|nonuniform)\s+",body):
            out[patch]=value_from(body,patches[patch]["count"],vector)
        elif re.search(r"\btype\s+zeroGradient\s*;",body):
            _,ownerbody=outer_list(path.parent.parent/"constant/polyMesh/owner")
            owner=[int(v) for v in ownerbody.split()]
            internal=value_from(txt,max(owner)+1,vector,key="internalField")
            a=patches[patch]["start"]
            out[patch]=[internal[owner[i]] for i in range(a,a+patches[patch]["count"])]
        else:
            raise ValueError(f"No explicit value and unsupported derived BC: {path}:{patch}")
    return out

def cross(a, b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]

def dot(a, b):
    return sum(x*y for x,y in zip(a,b))

def magnitude(a):
    return math.sqrt(dot(a,a))

def area_vectors(points_path, faces_path):
    npts, body = outer_list(points_path)
    vals = [float(x) for x in re.findall(NUMBER, body)]
    assert len(vals) == 3*npts
    pts = [vals[i:i+3] for i in range(0,len(vals),3)]
    nf, body = outer_list(faces_path)
    faces=[]
    for m in re.finditer(r"(\d+)\s*\(([^()]*)\)",body):
        f=[int(i) for i in m.group(2).split()]
        assert len(f) == int(m.group(1))
        faces.append(f)
    assert len(faces) == nf
    areas=[]
    for f in faces:
        vec=[0.0,0.0,0.0]
        for i,j in zip(f, f[1:]+f[:1]):
            c=cross(pts[i],pts[j])
            vec=[v+0.5*w for v,w in zip(vec,c)]
        areas.append(vec)
    return areas

def replay_case(case, time="2500", cp=1150.0, gas_R=287.0):
    case = Path(case)
    mesh=case/"constant/polyMesh"
    patches=boundary(mesh/"boundary")
    areas=area_vectors(mesh/"points",mesh/"faces")
    fld={k:field_boundaries(case/time/k,patches,k=="U") for k in ("phi","p","T","U","rho")}
    expected_dimensions={"phi":[1,0,-1,0,0,0,0],"p":[1,-1,-2,0,0,0,0],"T":[0,0,0,1,0,0,0],"U":[0,1,-1,0,0,0,0],"rho":[1,-3,0,0,0,0,0]}
    for name,dim in expected_dimensions.items():
        txt=clean((case/time/name).read_text());actual=[int(x) for x in re.search(r"dimensions\s*\[([^]]+)\]",txt).group(1).split()]
        if actual!=dim:raise ValueError(f"Unexpected field dimensions {name}: {actual}")
    result={"case":str(case),"time":time,"cp_J_kgK":cp,"R_J_kgK":gas_R,"boundary":{}}
    for patch in ("inlet","outlet"):
        phi=fld["phi"][patch]
        p,T,U,rho=(fld[k][patch] for k in ("p","T","U","rho"))
        sf=areas[patches[patch]["start"]:patches[patch]["start"]+patches[patch]["count"]]
        mass=sum(phi)
        h0=[cp*t+0.5*dot(u,u) for t,u in zip(T,U)]
        t0=[h/cp for h in h0]
        p0=[pp*(tt/t)**(cp/gas_R) for pp,t,tt in zip(p,T,t0)]
        prim=[r*dot(u,s) for r,u,s in zip(rho,U,sf)]
        avg=lambda a:sum(w*x for w,x in zip(phi,a))/mass
        avgabs=lambda a:sum(abs(w)*x for w,x in zip(phi,a))/sum(abs(w) for w in phi)
        wedge_scale=2*math.pi/math.sin(math.radians(5))
        result["boundary"][patch]={
            "face_count":len(phi),"area_mesh_m2":sum(magnitude(s) for s in sf),
            "average_definition":"signed conserved-phi-weighted local absolute totals; backflow separately reported",
            "reverse_flow_face_count":sum(w>0 for w in phi) if patch=="inlet" else sum(w<0 for w in phi),
            "reverse_flux_fraction_of_absolute_flux":sum(abs(w) for w in phi if (w>0 if patch=="inlet" else w<0))/sum(abs(w) for w in phi),
            "signed_mass_mesh_kg_s":mass,
            "signed_mass_round360_kg_s":mass*wedge_scale,
            "signed_primitive_mass_mesh_kg_s":sum(prim),
            "primitive_minus_flux_relative":sum(prim)/mass-1,
            "convective_total_enthalpy_mesh_W":sum(w*h for w,h in zip(phi,h0)),
            "T_massweighted_K":avg(T),"Tt_abs_massweighted_K":avg(t0),
            "Pt_abs_massweighted_Pa":avg(p0),
            "Pt_absolute_fluxweighted_Pa":avgabs(p0),
            "Tt_absolute_fluxweighted_K":avgabs(t0),
            "EOS_observed_R_massweighted_J_kgK":avg([pp/r/t for pp,r,t in zip(p,rho,T)]),
            "speed_massweighted_m_s":avg([magnitude(u) for u in U]),
            "Ux_massweighted_m_s":avg([u[0] for u in U]),
            "Mach_abs_massweighted":avg([magnitude(u)/math.sqrt(cp/(cp-gas_R)*gas_R*t) for u,t in zip(U,T)])}
    a,b=(result["boundary"][k] for k in ("inlet","outlet"))
    result["relative_mass_imbalance"]=(a["signed_mass_mesh_kg_s"]+b["signed_mass_mesh_kg_s"])/abs(a["signed_mass_mesh_kg_s"])
    result["relative_convective_total_enthalpy_imbalance"]=(a["convective_total_enthalpy_mesh_W"]+b["convective_total_enthalpy_mesh_W"])/abs(a["convective_total_enthalpy_mesh_W"])
    result["source_sha256"]={str(p.relative_to(case)):sha(p) for p in [mesh/"boundary",mesh/"points",mesh/"faces",mesh/"owner",*(case/time/k for k in fld)]}
    result["round360_scale"]=2*math.pi/math.sin(math.radians(5))
    result["screening"]={
        "mass_balance":"PASS" if abs(result["relative_mass_imbalance"])<=1e-4 else "FAIL",
        "convective_enthalpy_balance":"PASS" if abs(result["relative_convective_total_enthalpy_imbalance"])<=1e-3 else "FAIL",
        "primitive_flux_consistency":"PASS" if abs(b["primitive_minus_flux_relative"])<=.01 else "FAIL",
        "torque_or_rotating_core":"INSUFFICIENT: nonrotating downstream-only model; no wall torque or shaft model",
        "physical_or_bench_validation":"INSUFFICIENT"}
    return result

def cycle_direct(x, speed, thrust, tit=None):
    ca,cg,R=x["air_cp_J_kgK"],x["gas_cp_J_kgK"],x["gas_constant_J_kgK"]
    pa,ta=x["ambient_static_pressure_Pa"],x["ambient_static_temperature_K"]
    tref=x["enthalpy_reference_temperature_K"]
    tt2=ta+speed**2/(2*ca)
    pt2=pa*x["intake_total_pressure_recovery"]*(tt2/ta)**(ca/R)
    pi=x["compressor_pressure_ratio"]
    tt3=tt2*(1+(pi**(R/ca)-1)/x["compressor_tt_efficiency"])
    pt3=pi*pt2
    t4=x["turbine_inlet_total_temperature_K"] if tit is None else tit
    f=(cg*(t4-tref)-ca*(tt3-tref))/(x["combustor_efficiency"]*x["fuel_LHV_J_kg"]-cg*(t4-tref))
    wc=ca*(tt3-tt2)
    dt=(wc+x["auxiliary_shaft_work_J_per_kg_air"])/(x["mechanical_efficiency"]*(1+f)*cg)
    t5=t4-dt
    t5s=t4-dt/x["turbine_tt_efficiency"]
    pt4=pt3*(1-x["combustor_total_pressure_loss_fraction"])
    if t5s<=0:
        return {"Pt7_Pa":0.0}
    pt5=pt4*(t5s/t4)**(cg/R)
    pt7=pt5*x["exhaust_total_pressure_recovery"]
    out={"Tt2_K":tt2,"Pt2_Pa":pt2,"Tt3_K":tt3,"Pt3_Pa":pt3,"Tt4_K":t4,"Pt4_Pa":pt4,"fuel_air_ratio":f,"Tt5_K":t5,"Tt5s_K":t5s,"Pt5_Pa":pt5,"Pt7_Pa":pt7,"compressor_work_J_per_kg_air":wc}
    if pt7<=pa:
        return out
    gamma=cg/(cg-R)
    critical=((gamma+1)/2)**(gamma/(gamma-1))
    pe=max(pa,pt7/critical)
    te=t5*(pe/pt7)**(R/cg)
    ve=math.sqrt(2*cg*(t5-te))
    rho=pe/(R*te)
    area_per_air=(1+f)/(rho*ve)
    specific=(1+f)*ve-speed+(pe-pa)*area_per_air
    if specific<=0:
        out["positive_net_thrust_for_sizing"]=False
        return out
    ma=thrust/specific
    mg=(1+f)*ma
    mf=f*ma
    area=area_per_air*ma
    out.update({"exit_static_pressure_Pa":pe,"exit_static_temperature_K":te,"exit_velocity_m_s":ve,"exit_Mach":ve/math.sqrt(gamma*R*te),"air_mass_flow_kg_s":ma,"hot_gas_mass_flow_kg_s":mg,"fuel_mass_flow_kg_s":mf,"fuel_mass_600s_kg":600*mf,"compressor_power_W":ma*wc,"turbine_gas_power_W":mg*cg*(t4-t5),"nozzle_exit_area_m2":area,"nozzle_equivalent_round_diameter_mm":2000*math.sqrt(area/math.pi),"net_thrust_N":ma*specific,
      "independent_residuals":{"combustion_W":ma*ca*(tt3-tref)+mf*x["combustor_efficiency"]*x["fuel_LHV_J_kg"]-mg*cg*(t4-tref),"shaft_W":x["mechanical_efficiency"]*mg*cg*(t4-t5)-ma*(wc+x["auxiliary_shaft_work_J_per_kg_air"]),"nozzle_mass_kg_s":rho*ve*area-mg}})
    return out

def replay_c2(path):
    saved=json.loads(Path(path).read_text())
    x=saved["inputs"]
    rows=[]
    for p in saved["points"]:
        own=cycle_direct(x,p["speed_m_s"],p["target_net_thrust_N"])
        delta={k:own[k]-p[k] for k in own if k in p and isinstance(own[k],(float,int))}
        fail={k:d for k,d in delta.items() if abs(d)>max(1e-9,1e-8*abs(p[k]))}
        rows.append({"target_N":p["target_net_thrust_N"],"independent":own,"minus_saved":delta,"comparison":"FAIL" if fail else "PASS","out_of_tolerance":fail})
    low,high=500.0,2500.0
    for _ in range(90):
        mid=.5*(low+high)
        value=cycle_direct(x,15,47.22975,tit=mid)["Pt7_Pa"]-x["ambient_static_pressure_Pa"]
        if value>0:high=mid
        else:low=mid
    root=.5*(low+high)
    return {"input_sha256":sha(path),"points":rows,"positive_discharge_TIT_root_K_independent_bisection":root,"root_minus_saved_K":root-saved["necessary_TIT_for_positive_discharge_K"],"physical_or_map_validation":"INSUFFICIENT: same assumed constant properties, PR/efficiencies/TIT and losses; no maps or bench data"}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--repo",type=Path,default=Path(__file__).resolve().parents[3])
    ap.add_argument("--out",type=Path,default=Path(__file__).with_name("baseline_replay.json"))
    args=ap.parse_args()
    repo=args.repo
    files=["Turbojet/README.md","Turbojet/C2_Engineering/02_cycle/report_KO.md","Turbojet/C2_Engineering/04_combustion_fuel/report_KO.md","Turbojet/C3_Simulation/02_cfd/report_KO.md","Turbojet/C4_Airflow_Review/README_KO.md","Shared/Blender/generate_concepts.py","Turbojet/C3_Simulation/01_geometry/corrected_variant/C3_local_fuel_clearance.blend"]
    out={"executed_UTC":datetime.now(timezone.utc).isoformat(),"verifier":"F independent; no design/analysis imports","source_sha256":{p:sha(repo/p) for p in files},"c2":replay_c2(repo/"Turbojet/C2_Engineering/02_cycle/conditional_case_A.json"),"c3":[]}
    case_root=repo/"Turbojet/C3_Simulation/02_cfd/cases"
    for variant in ("C1_downstream_D102","hypothetical_D33"):
        for grid in ("20x6","30x9","40x12"):
            case=case_root/variant/grid
            if case.exists():out["c3"].append(replay_case(case))
    out["limitations"]=["No solver re-run in this replay.","No raw rotating CFD torque data in C3 downstream cases.","Wedge-to-round360 conversion is the explicitly assumed smooth axisymmetric reconstruction, not original half-cutaway CAD volume.","Enthalpy check includes convective flux only, without a full decomposition of conductive and viscous terms.","No formal GCI or physical/bench validation is inferred."]
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"output":str(args.out),"C3_cases":len(out["c3"]),"C2_comparisons":[p["comparison"] for p in out["c2"]["points"]],"TIT_root_K":out["c2"]["positive_discharge_TIT_root_K_independent_bisection"]}))

if __name__=="__main__":main()
