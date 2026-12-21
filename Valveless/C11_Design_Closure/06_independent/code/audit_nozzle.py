#!/usr/bin/env python3
"""Independent C11 numerical audit. Does not import main code or Cantera.

NASA7 coefficients and C9 air-derived effective areas are shared input data.
The independent state solver integrates cp and cp/T and uses TOMS748.
"""
from __future__ import annotations

import bisect
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import time

import scipy
from scipy.integrate import quad
from scipy.optimize import toms748, minimize_scalar

HERE = Path(__file__).resolve().parents[1]
C11 = HERE.parent
REPO = C11.parents[1]
PRIMARY = C11 / "02_nozzle_envelope"
RAW = HERE / "raw"


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2,
                                    allow_nan=False) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--revision",choices=["r0","r1"],required=True)
    args=parser.parse_args()
    primary=(PRIMARY/"history/r0") if args.revision=="r0" else PRIMARY
    tag=args.revision
    started = time.perf_counter()
    config = read(HERE / "audit_gates.json")
    primary_gates = read(C11 / "00_basis/gates_prerun.json")["gates"]
    inputs = read(primary / "inputs.json")
    meta = read(primary / "results/property_model.json")
    catalog_path = REPO / inputs["source_effective_area"]
    catalog = {r["sku"]: r for r in read(catalog_path)}
    sonics = read(primary / "results/sonic_states.json")
    with (primary / "results/capacity_envelope.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    summary = read(primary / "results/summary.json")
    receipt = read(primary / "results/run_receipt.json")
    baseline = read(C11 / "00_basis/baseline.json")

    files = [primary / "code/run_envelope.py", primary / "inputs.json",
             C11 / "00_basis/gates_prerun.json", catalog_path]
    files += sorted((primary / "results").glob("*"))
    source_snapshot = [{"path":str(p.relative_to(REPO)), "sha256":sha(p),
                        "bytes":p.stat().st_size} for p in files if p.is_file()]
    save(RAW / f"primary_snapshot_{tag}.json", source_snapshot)

    R = meta["R_universal_J_kmol_K"] / meta["MW_kg_kmol"]
    coeff = meta["thermo_coeffs"]
    Tmid = coeff[0]
    Tmin, Tmax = meta["Tmin_K"], meta["Tmax_K"]

    def coefficients(T):
        if not Tmin <= T <= Tmax:
            raise ValueError(f"NASA7 domain exceeded: {T}")
        return coeff[8:15] if T <= Tmid else coeff[1:8]

    def cp(T):
        a = coefficients(T)
        return R * sum(a[k] * T ** k for k in range(5))

    def h(T):
        a = coefficients(T)
        return R * (sum(a[k] * T ** (k+1) / (k+1) for k in range(5)) + a[5])

    def sref(T):
        a = coefficients(T)
        return R * (a[0] * math.log(T)
                    + sum(a[k] * T ** k / k for k in range(1,5)) + a[6])

    def cp_integral(Tlo, Thi, entropy=False):
        fn = (lambda T: cp(T)/T) if entropy else cp
        points = [Tmid] if Tlo < Tmid < Thi else None
        return quad(fn, Tlo, Thi, epsabs=1e-9 if not entropy else 1e-11,
                    epsrel=2e-13, points=points)[0]

    def state(T, p):
        heat = cp(T)
        cv = heat-R
        a = math.sqrt((heat/cv)*R*T)
        return {"T_K":T, "p_Pa_abs":p, "h_J_kg":h(T),
                "s_J_kg_K":sref(T)-R*math.log(p/meta["p_ref_Pa_abs"]),
                "rho_kg_m3":p/(R*T), "a_m_s":a,
                "cp_J_kg_K":heat,"cv_J_kg_K":cv}

    def solve_sonic(T0,p0):
        # h0-h is integrated independently of the stored absolute enthalpies.
        def residual(T):
            return cp_integral(T,T0) - 0.5*R*T*cp(T)/(cp(T)-R)
        T = toms748(residual,Tmin,T0,xtol=1e-12,rtol=1e-14,k=2)
        ratio = math.exp(-cp_integral(T,T0,entropy=True)/R)
        q = state(T,p0*ratio)
        u = math.sqrt(2*cp_integral(T,T0))
        q.update(u_m_s=u,M=u/q["a_m_s"],G_kg_m2_s=q["rho_kg_m3"]*u,
                 pstar_over_p0=ratio)
        return q

    def solve_forward(T0,p0,pb,critical):
        if pb>=p0:
            return {"regime":"OUT_OF_SCOPE_REVERSE_OR_NO_FORWARD"}
        if pb<=critical["p_Pa_abs"]:
            q = dict(critical)
            q["regime"]="IDEAL_CHOKED"
            return q
        target = -R*math.log(pb/p0)
        T = toms748(lambda t:cp_integral(t,T0,entropy=True)-target,
                    critical["T_K"],T0,xtol=1e-12,rtol=1e-14,k=2)
        q = state(T,pb)
        u = math.sqrt(2*cp_integral(T,T0))
        q.update(u_m_s=u,M=u/q["a_m_s"],G_kg_m2_s=q["rho_kg_m3"]*u,
                 regime="IDEAL_UNCHOKED")
        return q

    def interpolate_cda(sku,p0):
        c = catalog[sku]
        x,y = c["all14_p0_knots_Pa_abs"], c["all14_CdA_knots_m2"]
        if not x[0]<=p0<=x[-1]:
            raise ValueError("CdA extrapolation")
        j = min(max(1,bisect.bisect_right(x,p0)),len(x)-1)
        return y[j-1]+(y[j]-y[j-1])*(p0-x[j-1])/(x[j]-x[j-1])

    metrics={}
    failures=[]
    scalar_checks=[]

    def check(id,value,limit,detail=None):
        passed=bool(math.isfinite(value) and value<=limit)
        rec={"id":id,"value":value,"limit":limit,"pass":passed}
        if detail is not None: rec["detail"]=detail
        scalar_checks.append(rec)
        if not passed: failures.append(rec)
        return passed

    def compare(group,key,got,wanted,case):
        # None of the compared thermodynamic/flow fields has an expected zero.
        error=abs(got-wanted)/abs(wanted) if wanted else abs(got-wanted)
        name=group+":"+key
        if name not in metrics or error>metrics[name]["max_relative_error"]:
            metrics[name]={"max_relative_error":error,"case":case,
                           "primary":got,"independent":wanted}
        return error

    independently_solved={}
    sonic_records=[]
    for raw in sonics:
        T0,p0=raw["reservoir"]["T_K"],raw["reservoir"]["p_Pa_abs"]
        q=solve_sonic(T0,p0)
        independently_solved[(T0,round(p0,6))]=q
        initial=state(T0,p0)
        for k,v in initial.items(): compare("reservoir",k,raw["reservoir"][k],v,raw["id"])
        for k,v in q.items(): compare("sonic",k,raw["critical"][k],v,raw["id"])
        ent=abs(raw["critical"]["s_J_kg_K"]-initial["s_J_kg_K"])/R
        energy=abs(cp_integral(raw["critical"]["T_K"],T0)-raw["critical"]["u_m_s"]**2/2)/max(1.,raw["critical"]["u_m_s"]**2/2)
        check(raw["id"]+":entropy",ent,primary_gates["entropy_relative_error"])
        check(raw["id"]+":energy",energy,primary_gates["enthalpy_kinetic_relative_error"])
        check(raw["id"]+":M",abs(q["M"]-1),primary_gates["sonic_M_abs_error"])
        # Independent maximization in TEMPERATURE rather than pressure ratio.
        def negflux(T):
            p=p0*math.exp(-cp_integral(T,T0,entropy=True)/R)
            return -p/(R*T)*math.sqrt(2*cp_integral(T,T0))
        opt=minimize_scalar(negflux,bounds=(Tmin,T0),method="bounded",options={"xatol":1e-10})
        check(raw["id"]+":maximum_flux",abs(-opt.fun/q["G_kg_m2_s"]-1),primary_gates["max_flux_vs_sonic_relative_error"])
        sonic_records.append({"id":raw["id"],"independent":q,
                              "maximum_flux_T_K":float(opt.x),
                              "maximum_flux_G_kg_m2_s":float(-opt.fun)})

    regimes={}
    row_records=[]
    entropy_violations=[]
    seen=set()
    expected_grid={(sku,T0,inputs["ambient_p_Pa_abs"]+pg*1e5,pb*1e5)
                   for sku in inputs["SKUs"] for T0 in inputs["stagnation_T_K"]
                   for pg in inputs["stagnation_gauge_pressure_bar"]
                   for pb in inputs["backpressure_bar_abs"]}
    keynames=["mdot_kg_s_model","mdot_g_s_model","G_kg_m2_s","exit_T_K",
              "exit_p_Pa_abs","u_m_s","M","entropy_error_over_R",
              "energy_error_over_kinetic"]
    for j,row in enumerate(rows,2):
        T0,p0,pb=[float(row[k]) for k in ["T0_K_assumed","p0_Pa_abs_assumed","pb_Pa_abs_assumed"]]
        key=(row["SKU"],T0,p0,pb)
        check(f"row{j}:unique",int(key in seen),0)
        check(f"row{j}:input_grid",int(key not in expected_grid),0)
        seen.add(key)
        q=independently_solved[(T0,round(p0,6))]
        out=solve_forward(T0,p0,pb,q)
        regimes[out["regime"]]=regimes.get(out["regime"],0)+1
        check(f"row{j}:regime",int(row["regime"]!=out["regime"]),0)
        check(f"row{j}:actual_demand",int(row["actual_demand"]!="False"),0)
        check(f"row{j}:fuel_calibrated",int(row["fuel_calibrated"]!="False"),0)
        cda=interpolate_cda(row["SKU"],p0)
        compare("row","CdA_air_transferred_m2",float(row["CdA_air_transferred_m2"]),cda,j)
        compare("row","critical_ratio",float(row["critical_ratio"]),q["pstar_over_p0"],j)
        compare("row","p_critical_Pa_abs",float(row["p_critical_Pa_abs"]),q["p_Pa_abs"],j)
        compare("row","pb_over_p0",float(row["pb_over_p0"]),pb/p0,j)
        check(f"row{j}:p0_gauge_conversion",abs(p0-(inputs["ambient_p_Pa_abs"]+float(row["p0_bar_gauge_assumed"])*1e5)),1e-8)
        if out["regime"].startswith("OUT_OF_SCOPE"):
            check(f"row{j}:outside_scope_nulls",sum(row[k]!="" for k in keynames),0)
        else:
            mapping={"G_kg_m2_s":"G_kg_m2_s","exit_T_K":"T_K",
                     "exit_p_Pa_abs":"p_Pa_abs","u_m_s":"u_m_s","M":"M"}
            for k,indk in mapping.items(): compare("row",k,float(row[k]),out[indk],j)
            mdot=cda*out["G_kg_m2_s"]
            compare("row","mdot_kg_s_model",float(row["mdot_kg_s_model"]),mdot,j)
            compare("row","mdot_g_s_model",float(row["mdot_g_s_model"]),mdot*1000,j)
            T,p=float(row["exit_T_K"]),float(row["exit_p_Pa_abs"])
            u=float(row["u_m_s"])
            entropy_error=abs(cp_integral(T,T0,entropy=True)+R*math.log(p/p0))/R
            energy_error=abs(cp_integral(T,T0)-u*u/2)/max(1.,u*u/2)
            check(f"row{j}:entropy",entropy_error,primary_gates["entropy_relative_error"])
            check(f"row{j}:energy",energy_error,primary_gates["enthalpy_kinetic_relative_error"])
            check(f"row{j}:Tdomain",int(not Tmin<=T<=Tmax),0)
            check(f"row{j}:forward_nonnegative",int(float(row["mdot_kg_s_model"])<0),0)
            if entropy_error>primary_gates["entropy_relative_error"]:
                entropy_violations.append({"CSV_line":j,"SKU":row["SKU"],"T0_K":T0,
                                            "p0_Pa_abs":p0,"pb_Pa_abs":pb,
                                            "entropy_error_over_R":entropy_error,
                                            "stored_entropy_error_over_R":float(row["entropy_error_over_R"])})
        row_records.append({"CSV_line":j,"key":list(key),"independent":out,"CdA_m2":cda})

    for name,metric in metrics.items():
        check("comparison:"+name,metric["max_relative_error"],config["state_relative_error"])
    independent_nozzle_error=max(metrics[k]["max_relative_error"] for k in metrics
                                 if k.startswith("row:") and k.endswith(("G_kg_m2_s","mdot_kg_s_model")))
    check("primary_gate:independent_NASA_nozzle_relative_error",independent_nozzle_error,
          primary_gates["independent_NASA_nozzle_relative_error"])
    check("states_sonic_count",abs(len(sonics)-len(inputs["stagnation_T_K"])*len(inputs["stagnation_gauge_pressure_bar"])),0)
    check("capacity_case_count",abs(len(rows)-len(inputs["stagnation_T_K"])*len(inputs["stagnation_gauge_pressure_bar"])*len(inputs["backpressure_bar_abs"])*len(inputs["SKUs"])),0)
    check("summary:sonics",abs(summary["states_sonic"]-len(sonics)),0)
    check("summary:capacity",abs(summary["capacity_cases"]-len(rows)),0)
    for skey,rkey in [("choked_cases","IDEAL_CHOKED"),("unchoked_cases","IDEAL_UNCHOKED"),
                      ("reverse_or_no_forward_outside_scope","OUT_OF_SCOPE_REVERSE_OR_NO_FORWARD")]:
        check("summary:"+skey,abs(summary[skey]-regimes.get(rkey,0)),0)
    for field in ["actual_required_fuel_kg_s","actual_backpressure_Pa_abs",
                  "actual_joint_temperature_K","complete_hardware_choice"]:
        check("summary:null:"+field,int(summary[field] is not None),0)

    # Exact ideal-model invariances, including gates absent from the main list.
    additional=[]
    for T0 in inputs["stagnation_T_K"]:
        ref=independently_solved[(T0,round(inputs["ambient_p_Pa_abs"]+inputs["stagnation_gauge_pressure_bar"][0]*1e5,6))]
        for pg in inputs["stagnation_gauge_pressure_bar"]:
            p0=inputs["ambient_p_Pa_abs"]+pg*1e5
            q=independently_solved[(T0,round(p0,6))]
            check(f"independent:pressure_scaling:T{T0}:p{p0}",abs((q["G_kg_m2_s"]/p0)/(ref["G_kg_m2_s"]/ref["p_Pa_abs"]*ref["pstar_over_p0"])-1),primary_gates["pressure_scaling_relative_error"])
            # At the critical pressure and infinitesimally above it, one-sided
            # finite-offset flux error is reported; no claim of exact equality.
            near=solve_forward(T0,p0,p0*inputs["near_ratio_for_continuity"],q)
            above=solve_forward(T0,p0,q["p_Pa_abs"]*(1+1e-6),q)
            additional.append({"T0_K":T0,"p0_Pa_abs":p0,
                               "near_p0_ratio":inputs["near_ratio_for_continuity"],
                               "near_p0_M":near["M"],"near_p0_G":near["G_kg_m2_s"],
                               "critical_above_ratio_offset":1e-6,
                               "critical_above_flux_relative_difference":abs(above["G_kg_m2_s"]/q["G_kg_m2_s"]-1)})
            check(f"independent:continuity:T{T0}:p{p0}",abs(above["G_kg_m2_s"]/q["G_kg_m2_s"]-1),config["continuity_offset_flux_error"])
            for sku in inputs["SKUs"]:
                cda=interpolate_cda(sku,p0)
                m=cda*q["G_kg_m2_s"]
                check(f"independent:mass_flux_scaling:T{T0}:p{p0}:{sku}",abs((2*cda*q["G_kg_m2_s"])/(2*m)-1),primary_gates["mass_flux_scaling_relative_error"])

    analytic=read(primary/"results/constant_cp_analytic.json")
    ai=analytic["initial"]
    gamma=ai["cp_J_kg_K"]/ai["cv_J_kg_K"]
    constR=ai["cp_J_kg_K"]-ai["cv_J_kg_K"]
    analytic_ratio=(2/(gamma+1))**(gamma/(gamma-1))
    analytic_G=ai["p_Pa_abs"]*math.sqrt(gamma/(constR*ai["T_K"]))*((2/(gamma+1))**((gamma+1)/(2*(gamma-1))))
    check("constant_cp:ratio",abs(analytic["critical"]["pstar_over_p0"]/analytic_ratio-1),primary_gates["constant_cp_analytic_critical_ratio_relative_error"])
    check("constant_cp:G",abs(analytic["critical"]["G_kg_m2_s"]/analytic_G-1),primary_gates["constant_cp_analytic_flux_relative_error"])
    check("constant_cp:T",abs(analytic["critical"]["T_K"]/(ai["T_K"]*2/(gamma+1))-1),config["state_relative_error"])

    checks_hash=[]
    for entry in baseline["files"]:
        actual=sha(REPO/entry["path"])
        check("baseline:"+entry["path"],int(actual!=entry["sha256"]),0)
        checks_hash.append({"path":entry["path"],"expected":entry["sha256"],"actual":actual,"unchanged":actual==entry["sha256"]})
    for field,path in [("code_sha256",primary/"code/run_envelope.py"),("input_sha256",primary/"inputs.json"),
                       ("prerun_gates_sha256",C11/"00_basis/gates_prerun.json"),("catalog_source_sha256",catalog_path),
                       ("property_model_sha256",primary/"results/property_model.json")]:
        check("receipt:"+field,int(receipt[field]!=sha(path)),0)
    check("frozen:inputs",int(read(primary/"results/inputs_frozen.json")!=inputs),0)
    check("frozen:gates",int(read(primary/"results/gates_frozen.json")!=read(C11/"00_basis/gates_prerun.json")),0)
    # Snapshot stability protects against concurrent replacement during audit.
    for f in source_snapshot:
        check("snapshot_stable:"+f["path"],int(f["sha256"]!=sha(REPO/f["path"])),0)

    refp=inputs["ambient_p_Pa_abs"]+2e5
    cold=independently_solved[(293.15,round(refp,6))]
    hot=independently_solved[(573.15,round(refp,6))]
    references={"293K_2bar_gauge_assumed":{
        "local_p0_Pa_abs":refp,"critical_ratio":cold["pstar_over_p0"],
        "critical_p_Pa_abs":cold["p_Pa_abs"],"critical_T_K":cold["T_K"],
        "G_kg_m2_s":cold["G_kg_m2_s"],
        "mdot_g_s_model":{sku:1000*interpolate_cda(sku,refp)*cold["G_kg_m2_s"] for sku in inputs["SKUs"]}},
        "temperature_flux_ratio_573_over_293":hot["G_kg_m2_s"]/cold["G_kg_m2_s"]}
    check("summary:temperature_flux_ratio",abs(summary["temperature_flux_ratio_573_over_293_at_2bar_gauge"]/references["temperature_flux_ratio_573_over_293"]-1),config["state_relative_error"])
    save(RAW/f"nozzle_independent_states_{tag}.json",{"sonic":sonic_records,"capacity_rows":row_records,"additional_continuity":additional})
    save(RAW/f"nozzle_audit_{tag}.json",{"status":"RUN_COMPLETED","primary_revision":tag,"numerical_verdict":"PASS" if not failures else "FAIL",
        "states":len(sonics),"rows":len(rows),"regimes":regimes,"checks":len(scalar_checks),
        "failure_count":len(failures),"failures":failures,"metrics":metrics,
        "raw_entropy_gate_violation_rows":entropy_violations,"reference":references,
        "hash_checks":checks_hash,"all_checks":scalar_checks,
        "primary_nozzle_independence_gate_pass":bool(independent_nozzle_error<=primary_gates["independent_NASA_nozzle_relative_error"]),
        "scope":"Conditional local restriction capacity, no engine demand/backpressure/thermal solution; CdA air-to-propane transfer unvalidated"})
    save(RAW/f"audit_receipt_{tag}.json",{"execution_status":"RUN_COMPLETED","wall_s":time.perf_counter()-started,
        "peak_process_RSS_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "python":platform.python_version(),"scipy":scipy.__version__,
        "Cantera_imported":False,"main_code_imported":False,
        "OMP_NUM_THREADS":os.environ.get("OMP_NUM_THREADS"),"OPENBLAS_NUM_THREADS":os.environ.get("OPENBLAS_NUM_THREADS"),
        "code_sha256":sha(Path(__file__)),"audit_gate_sha256":sha(HERE/"audit_gates.json"),
        "shared_inputs":["NASA7 coefficients, molecular weight, gas constant, reference pressure","C9 air-derived CdA knots","primary scenario inputs"],
        "experimental_validation":False})
    print(json.dumps({"failures":len(failures),"entropy_failure_rows":len(entropy_violations),
                      "regimes":regimes,"independent_nozzle_error":independent_nozzle_error,"reference":references},ensure_ascii=False,indent=2))
    if failures: raise SystemExit(2)


if __name__=="__main__": main()
