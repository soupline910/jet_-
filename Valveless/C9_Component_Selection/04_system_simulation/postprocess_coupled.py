#!/usr/bin/env python3
"""Interpret frozen C9 results without changing their model, inputs or gates.

No primary simulation function is imported. This adds a conservative EOS phase
diagnostic, a separately labelled partial-coverage metric, and an order-bound
join to the independently authored C9 600s supply-capacity table.
"""
from __future__ import annotations
import argparse
import csv
import gzip
import hashlib
import itertools
import json
import math
from pathlib import Path
import time

import CoolProp
import CoolProp.CoolProp as CP
import numpy as np

HERE=Path(__file__).resolve().parent


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def readcsv(p):return list(csv.DictReader(Path(p).open()))
def writejson(p,o):Path(p).write_text(json.dumps(o,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
def table(p,rows):
    if not rows:return
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with Path(p).open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)


def merge(intervals):
    ans=[]
    for lo,hi in sorted(intervals):
        if not ans or lo>ans[-1][1]+1e-10:ans.append([lo,hi])
        else:ans[-1][1]=max(ans[-1][1],hi)
    return ans


def subset_partial(rows,original):
    bysku={r["sku"]:[float(r["robust_min_g_s"]),float(r["robust_max_g_s"])]
           for r in rows if r["robust_min_g_s"] and r["robust_max_g_s"]}
    bysku={s:[max(iv[0],original[0]),min(iv[1],original[1])] for s,iv in bysku.items()
           if max(iv[0],original[0])<=min(iv[1],original[1])}
    full=merge(bysku.values())
    allrows=[]
    for n in range(1,len(bysku)+1):
        for subset in itertools.combinations(bysku,n):
            ivs=merge([bysku[s] for s in subset])
            same=len(ivs)==len(full) and all(abs(x-y)<=1e-9 for a,b in zip(ivs,full) for x,y in zip(a,b))
            allrows.append({"skus":"+".join(subset),"count":n,
                            "covers_all_attainable_union":same,"merged_g_s":json.dumps(ivs),
                            "role":"EXPLORATORY_SECONDARY_METRIC; original envelope failure is retained"})
    winners=[r for r in allrows if r["covers_all_attainable_union"]]
    minimum=min((r["count"] for r in winners),default=None)
    original_pass=any(lo<=original[0] and hi>=original[1] for lo,hi in full)
    uncovered=[];cursor=original[0]
    for lo,hi in full:
        if lo>cursor:uncovered.append([cursor,lo])
        cursor=max(cursor,hi)
    if cursor<original[1]:uncovered.append([cursor,original[1]])
    return {"original_envelope_g_s":original,"original_envelope_pass":original_pass,
            "all_admitted_SKUs_attainable_union_g_s":full,
            "original_envelope_uncovered_g_s":uncovered,
            "secondary_minimum_count":minimum,
            "secondary_minimum_subsets":[r for r in winners if r["count"]==minimum],
            "secondary_does_not_replace_original_gate":True},allrows


def phase_diagnostic(results,props):
    cache={}
    def dew(gas,T):
        # Down-rounding gives a conservative lower dew pressure: vapor-side
        # p/Pdew is overestimated, provided dPdew/dT>0, checked below.
        key=(gas,math.floor(T*100)/100)
        if key not in cache:
            cache[key]=float(CP.PropsSI("P","T",key[1],"Q",1.,props[gas]["fluid"]))
        return cache[key]
    rows=[]
    for path in sorted((results/"raw_phase").glob("*.csv.gz")):
        if path.name.startswith("pilot_"):continue
        arr=np.genfromtxt(path,delimiter=",",names=True)
        gas=next((g for g in sorted(props,key=len,reverse=True) if f"_{g}_g" in path.name),None)
        if gas is None:raise ValueError("unknown gas in "+path.name)
        gamma=props[gas]["gamma"]
        p0,T0,pb=arr["p20_stag_Pa_abs"],arr["T20_stag_K"],arr["pb_Pa_abs"]
        rcrit=(2/(gamma+1))**(gamma/(gamma-1))
        rr=np.maximum(pb/p0,rcrit)
        pe=p0*rr;Te=T0*rr**((gamma-1)/gamma)
        # Test the full ideal-gas internal expansion path on17 pressure-ratio
        # stations for each accepted phase, including inlet and modeled exit.
        ratios=[]
        for s in np.linspace(0.,1.,17):
            rp=rr+(1-rr)*s
            pp=p0*rp;tt=T0*rp**((gamma-1)/gamma)
            pd=np.array([dew(gas,float(t)) for t in tt])
            ratios.append(float(np.max(pp/pd)))
        maxratio=max(ratios)
        rows.append({"raw_file":path.name,"gas":gas,
                     "phase_samples":len(p0),"internal_path_stations":17,
                     "exit_T_min_K":float(Te.min()),"exit_T_max_K":float(Te.max()),
                     "exit_p_max_Pa_abs":float(pe.max()),
                     "maximum_p_over_conservative_dew":maxratio,
                     "vapor_side_diagnostic_pass":maxratio<1.,
                     "dew_T_rounding_K":.01,
                     "limits":"Ideal isentropic internal nozzle path only; no external underexpanded jet, metastability, nucleation, real-EOS nozzle or hot reaction solved",
                     "raw_sha256":sha(path)})
    monotonic={}
    for gas in props:
        pairs=sorted((T,p) for (g,T),p in cache.items() if g==gas)
        monotonic[gas]=all(b[1]>a[1] for a,b in zip(pairs,pairs[1:]))
    enum=[]
    for gas,p in props.items():
        for P in [101325.,301325.,501325.]:
            phase=CP.PhaseSI("T",p["T"],"P",P,p["fluid"])
            rho=float(CP.PropsSI("D","T",p["T"],"P",P,p["fluid"]))
            Z=float(CP.PropsSI("Z","T",p["T"],"P",P,p["fluid"]))
            dewP=float(CP.PropsSI("P","T",p["T"],"Q",1.,p["fluid"]))
            enum.append({"gas":gas,"T_K":p["T"],"p_Pa_abs":P,"raw_PhaseSI":phase,
                         "density_kg_m3":rho,"Z":Z,"dew_Pa_abs":dewP,
                         "p_below_dew":P<dewP,
                         "phase_enum_conflict":phase=="liquid" and P<dewP,
                         "interpretation":"Preserve enum conflict; vapor-side classification uses dew boundary and low EOS density, not phase label alone"})
    return rows,enum,{"dew_monotonic_over_used_T":monotonic,
                      "all_diagnosed_internal_paths_vapor_side":all(r["vapor_side_diagnostic_pass"] for r in rows),
                      "maximum_p_over_dew":max(r["maximum_p_over_conservative_dew"] for r in rows),
                      "dew_cache_states":len(cache),"CoolProp":CoolProp.__version__,
                      "interpretation":"Post-model validity diagnostic; original upstream-only masks retained, no primary rerun or gate erasure"}


def supply_join(minrows,source):
    keys=["vessel_id","V_m3","Cwall_J_K","liquid_volume_fraction","ambient_C","UA_W_K_assumed"]
    groups={}
    for r in source:
        groups.setdefault(tuple(r[k] for k in keys),[]).append(r)
    for rr in groups.values():rr.sort(key=lambda r:float(r["outlet_bar_g_assumed"]))
    badgroups=[]
    for key,rr in groups.items():
        if any(float(b["capacity_lower_g_s"])>float(a["capacity_upper_g_s"])+1e-10 for a,b in zip(rr,rr[1:])):
            badgroups.append(key)
    selected=[r for r in minrows if r["regulator"]=="M50-V" and float(r["a"]) in [0.,.3]
              and float(r["demand_g_s"]) in [.15,.5,1.,1.2,1.5,2.,3.,5.]
              and r["classification"]=="INTERIOR_ROOT"]
    rows=[]
    for r in selected:
        P=float(r["minimum_setpoint_Pa_g"])/1e5;q=float(r["demand_g_s"])
        for key,rr in groups.items():
            lower=[s for s in rr if float(s["outlet_bar_g_assumed"])<=P+1e-10]
            upper=[s for s in rr if float(s["outlet_bar_g_assumed"])>=P-1e-10]
            if not lower or not upper:
                status="OUTSIDE_SOURCE_PRESSURE_GRID";qlo=qhi=None;plo=phi=None
            else:
                ll,hh=lower[-1],upper[0]
                plo,phi=float(ll["outlet_bar_g_assumed"]),float(hh["outlet_bar_g_assumed"])
                qlo,qhi=float(hh["capacity_lower_g_s"]),float(ll["capacity_upper_g_s"])
                if key in badgroups:status="INCONSISTENT_SOURCE_ORDER_GRID"
                elif q<=qlo:status="CONDITIONAL_PASS_BOUND"
                elif q>qhi and ll["upper_censored_at_search_max"]!="True":status="CONDITIONAL_FAIL_BOUND"
                else:status="UNRESOLVED_SOURCE_PRESSURE_GRID"
            rows.append(dict(sku=r["sku"],a=float(r["a"]),demand_g_s=q,
                             nozzle_min_setting_bar_g_assumed=P,
                             source_pressure_grid_low_bar_g=plo,source_pressure_grid_high_bar_g=phi,
                             source_capacity_lower_bound_g_s=qlo,source_capacity_upper_bound_g_s=qhi,
                             joint_status=status,**dict(zip(keys,key)),
                             cylinder_min_for_nozzle_Pa_abs=float(r["cylinder_min_Pa_abs"]),
                             interpretation="Pure propane600s mean withdrawal+GOK1.5bar headroom assumptions only; no measured cylinder/UA or regulator dynamic assurance"))
    return rows,{"groups":len(groups),"selected_nozzle_cases":len(selected),
                  "order_inconsistent_groups":len(badgroups),
                  "interpolation_used":False,
                  "method":"For P in[Plo,Phi], capacity_lower(Phi)<=capacity(P)<=capacity_upper(Plo); preserve undecided cases",
                  "DK_transfer_allowed":False,
                  "pulse_limit":"600s mean draw only; instantaneous peak capacity/regulator dynamics remain unvalidated"}


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--results",default=str(HERE/"results_r0"))
    ap.add_argument("--source",default=str(HERE.parent/"03_supply_limits/derived/capacity_600s_nominal_label_not_exceeded.csv"))
    ap.add_argument("--out",required=True)
    args=ap.parse_args();start=time.monotonic()
    res=Path(args.results).resolve();out=Path(args.out).resolve()
    if not (res/"verification.json").exists():raise RuntimeError("Campaign must finish before postprocessing")
    out.mkdir(parents=True,exist_ok=False)
    props=json.loads((res/"properties.json").read_text())
    robust=readcsv(res/"robust_intervals_GOK.csv")
    partial,subsets=subset_partial(robust,[.15,1.5])
    writejson(out/"secondary_partial_coverage.json",partial)
    table(out/"secondary_partial_subset_enumeration.csv",subsets)
    ph,enum,pmeta=phase_diagnostic(res,props)
    table(out/"nozzle_internal_phase_diagnostic.csv",ph)
    table(out/"mixture_phase_enum_conflict.csv",enum)
    writejson(out/"phase_diagnostic_summary.json",pmeta)
    joins,jmeta=supply_join(readcsv(res/"minimum_pressure_nominal.csv"),readcsv(args.source))
    table(out/"nozzle_supply_600s_join.csv",joins)
    writejson(out/"supply_join_method.json",jmeta)
    examples=[r for r in joins if r["vessel_id"]=="V12L" and float(r["liquid_volume_fraction"])==.5
              and float(r["ambient_C"])==20. and float(r["UA_W_K_assumed"])==5.]
    table(out/"joint_example_12L_20C_UA5.csv",examples)
    manifest={"script_sha256":sha(__file__),"results_manifest_sha256":sha(res/"run_manifest.json"),
              "original_verification_sha256":sha(res/"verification.json"),
              "source_capacity_sha256":sha(args.source),"source_capacity_path":str(Path(args.source).resolve()),
              "primary_model_changed":False,"original_gate_failure_erased":False,
              "source_join_rows":len(joins),"phase_diagnostic_files":len(ph),
              "wall_s":time.monotonic()-start,"outputs":{p.name:sha(p) for p in out.iterdir() if p.is_file()}}
    writejson(out/"postprocess_manifest.json",manifest)
    print(json.dumps({"event":"postprocess_complete","wall_s":manifest["wall_s"],
                      "partial":partial,"phase":pmeta,"source_join":jmeta},ensure_ascii=False),flush=True)


if __name__=="__main__":main()
