#!/usr/bin/env python3
"""F independent raw replay of new CFD, including transient storage limits.

Uses only F's ASCII reader; primary case generator/analyzer is never imported.
No failed/unsteady snapshot is promoted to a stationary performance result.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import math
from pathlib import Path
import re
from independent_replay import (outer_list,value_from,clean,replay_case,cross,dot)

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def cell_volumes(case):
    mesh=case/"constant/polyMesh"
    _,body=outer_list(mesh/"points");v=[float(s) for s in re.findall(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?",body)];points=[v[i:i+3] for i in range(0,len(v),3)]
    _,body=outer_list(mesh/"faces");faces=[[int(x) for x in m.group(2).split()] for m in re.finditer(r"(\d+)\s*\(([^()]*)\)",body)]
    _,body=outer_list(mesh/"owner");owner=[int(x) for x in body.split()]
    _,body=outer_list(mesh/"neighbour");neighbour=[int(x) for x in body.split()]
    volume=[0.]*(max(owner+neighbour)+1)
    for i,face in enumerate(faces):
        a=points[face[0]]
        vf=sum(dot(a,cross(points[face[j]],points[face[j+1]]))/6 for j in range(1,len(face)-1))
        volume[owner[i]]+=vf
        if i<len(neighbour):volume[neighbour[i]]-=vf
    if min(volume)<=0:raise ValueError("nonpositive independently reconstructed cell volume")
    return volume

def stored(case,t,volume,cp):
    n=len(volume);fields={}
    for k in ("rho","p","T","U"):
        fields[k]=value_from(clean((case/t/k).read_text()),n,k=="U",key="internalField")
    mass=sum(v*r for v,r in zip(volume,fields["rho"]))
    # rho E = rho(h+K)-p, so the actual saved EOS is retained.
    energy=sum(v*(rho*(cp*temp+.5*dot(u,u))-p) for v,rho,temp,u,p in zip(volume,fields["rho"],fields["T"],fields["U"],fields["p"]))
    return {"gas_mass_mesh_kg":mass,"meanflow_total_internal_plus_kinetic_energy_mesh_J":energy}

def audit_case(case):
    meta_path=case/"case_metadata.json";meta=json.loads(meta_path.read_text())
    cp=meta.get("CP_J_kgK",meta.get("Cp_J_kgK",1005.))
    times=sorted([p.name for p in case.iterdir() if p.is_dir() and re.fullmatch(r"\d+(?:\.\d*)?(?:e[-+]?\d+)?",p.name) and all((p/k).exists() for k in ("phi","rho","p","T","U"))],key=float)
    logpaths=sorted(case.glob("log.rho*Foam"));logs={str(p.name):p.read_text(errors="replace") for p in logpaths}
    failure=any("FOAM FATAL" in tx or "Floating point exception" in tx for tx in logs.values())
    ended=any(re.search(r"(?m)^End\s*$",tx) for tx in logs.values())
    out={"case":str(case),"metadata_sha256":sha(meta_path),"shared_sha256_claim":meta.get("parameter_source_sha256"),"scope":meta.get("scope"),"solver_logs_sha256":{str(p.name):sha(p) for p in logpaths},"solver_ended":ended,"solver_failed":failure,"raw_times":times,"snapshots":[]}
    if not times:
        out.update({"numerical_status":"INSUFFICIENT","reason":"No written set of primitive fields and conserved phi"});return out
    volume=cell_volumes(case)
    # Last three stored writes suffice for a bounded replay; they do not prove
    # statistical stationarity or integrate all intervening flux history.
    for t in times[-3:]:
        q=replay_case(case,t,cp,meta.get("R_J_kgK",287.));q["storage"]=stored(case,t,volume,cp)
        q["screening"]["mass_balance"]="SNAPSHOT_DIAGNOSTIC_ONLY_FOR_TRANSIENT"
        q["screening"]["convective_enthalpy_balance"]="SNAPSHOT_DIAGNOSTIC_ONLY_FOR_TRANSIENT"
        q["screening"]["torque_or_rotating_core"]="INSUFFICIENT: stationary S2-to-S3 region has no rotor/shaft wall torque"
        out["snapshots"].append(q)
    out["mesh"]={"cells":len(volume),"min_cell_volume_m3":min(volume),"sum_mesh_volume_m3":sum(volume),"round360_volume_m3":sum(volume)*2*math.pi/math.sin(math.radians(meta["wedge_angle_deg"]))}
    if len(out["snapshots"])>=2:
        a,b=out["snapshots"][-2:];dt=float(b["time"])-float(a["time"])
        derivative_m=(b["storage"]["gas_mass_mesh_kg"]-a["storage"]["gas_mass_mesh_kg"])/dt
        derivative_e=(b["storage"]["meanflow_total_internal_plus_kinetic_energy_mesh_J"]-a["storage"]["meanflow_total_internal_plus_kinetic_energy_mesh_J"])/dt
        net=lambda q,key:sum(q["boundary"][name][key] for name in ("inlet","outlet"))
        flow_m=.5*(net(a,"signed_mass_mesh_kg_s")+net(b,"signed_mass_mesh_kg_s"))
        flow_e=.5*(net(a,"convective_total_enthalpy_mesh_W")+net(b,"convective_total_enthalpy_mesh_W"))
        out["finite_write_interval_diagnostic"]={"dt_s":dt,"dM_dt_kg_s":derivative_m,"endpoint_trapezoid_net_mass_flux_kg_s":flow_m,"approx_mass_residual_kg_s":derivative_m+flow_m,"dE_dt_W":derivative_e,"endpoint_trapezoid_net_convective_enthalpy_W":flow_e,"approx_energy_residual_W":derivative_e+flow_e,"limit":"Only stored endpoints; not exact stepwise temporal balance. Does not include decomposed turbulent/viscous/conductive wall fluxes. Not a steady energy or temporal convergence certificate."}
        denom=max(abs(b["boundary"]["outlet"]["signed_mass_mesh_kg_s"]),1e-20)
        out["last_two_write_outlet_mass_relative_change"]=(b["boundary"]["outlet"]["signed_mass_mesh_kg_s"]-a["boundary"]["outlet"]["signed_mass_mesh_kg_s"])/denom
    out["numerical_status"]="FAIL" if failure else "INSUFFICIENT"
    out["reason"]="Failed solver fields are diagnostic only" if failure else "Stationarity, full flux balance and temporal/grid convergence require separate evidence; raw replay alone does not establish them"
    out["GCI_status"]="INSUFFICIENT: no automatic GCI from short/transient/failed snapshots"
    return out

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--cases-root",type=Path,required=True);ap.add_argument("--out",type=Path,default=Path(__file__).with_name("cfd_replay.json"));a=ap.parse_args()
    rows=[]
    for p in sorted(a.cases_root.rglob("case_metadata.json")):
        try:rows.append(audit_case(p.parent))
        except (ValueError,KeyError,OverflowError,ZeroDivisionError) as e:rows.append({"case":str(p.parent),"numerical_status":"FAIL","independent_reader_error":str(e)})
    out={"executed_UTC":datetime.now(timezone.utc).isoformat(),"method":"Independent ASCII primitives/conserved phi + mesh polygon/owner/neighbour geometry; no primary postprocessor imports","cases":rows,"limits":["Axisymmetric wedge represented as smooth round360 by 2pi/sin(angle), not actual 360 CFD.","Short transient/failed fields do not validate steady recovery, full-core matching, combustion, torque or lifetime.","An independently reproduced number is not an independently sufficient physical model."],"GCI_status":"INSUFFICIENT unless all declared grid/iteration/stationarity/model-consistency requirements are separately demonstrated"}
    primary=a.cases_root.parent/"results.json"
    if primary.exists():
        data=json.loads(primary.read_text());lookup={str(Path(r["case"]).resolve()):r for r in data["results"]};comparisons=[]
        for row in rows:
            key=str(Path(row["case"]).resolve())
            if key not in lookup or not row.get("snapshots"):continue
            own=row["snapshots"][-1];saved=lookup[key];b=own["boundary"]["outlet"];scale=own["round360_scale"]
            comparisons.append({"case":row["case"],"time_difference_s":float(own["time"])-saved["iteration"],"outlet_mass_flow_minus_primary_kg_s":b["signed_mass_round360_kg_s"]-saved["mdot_kg_s"],"outlet_absolute_fluxweighted_Pt_minus_primary_Pa":b["Pt_absolute_fluxweighted_Pa"]-saved["sections"]["outlet"]["Pt_Pa"],"outlet_convective_enthalpy_minus_primary_W":b["convective_total_enthalpy_mesh_W"]*scale-saved["sections"]["outlet"]["total_enthalpy_flux_W"],"stored_mass_relative_difference":own["storage"]["gas_mass_mesh_kg"]*scale/saved["stored_mass_kg"]-1,"stored_energy_relative_difference_EOS_vs_target_R":own["storage"]["meanflow_total_internal_plus_kinetic_energy_mesh_J"]*scale/saved["stored_internal_plus_kinetic_energy_J"]-1})
        out["primary_comparison"]={"source_sha256":sha(primary),"cases":comparisons,"energy_definition_note":"F uses rho*(cp*T+K)-p from actual saved EOS. The current primary uses the same definition. The earlier R1.1 target-R form differed by approximately 3e-7; neither definition turns failed transient fields into a converged energy result."}
    a.out.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"cases":len(rows),"status":[r["numerical_status"] for r in rows]}))

if __name__=="__main__":main()
