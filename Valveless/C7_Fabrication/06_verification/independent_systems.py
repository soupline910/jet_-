#!/usr/bin/env python3
"""Re-evaluate exported system tables without importing their producer.

Thermal states are substituted into all four heat-transfer balances, not replayed
through the producer root finder. This checks their arithmetic/model consistency,
not the validity of the scenario as a real engine operating point.
"""
from __future__ import annotations
import csv
import hashlib
import json
import math
from pathlib import Path

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
SYSTEMS=HERE.parent/"05_systems"


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def table(path):
    with Path(path).open(newline="") as f:return list(csv.DictReader(f))


def main():
    params=REPO/"Valveless/C5_Integrated_Pulsejet/shared/parameters.json"
    material=REPO/"Valveless/C6_Verification/geometry/structure/material_support_load_ledger.json"
    p=json.loads(params.read_text());mat=json.loads(material.read_text())
    th=p["combustion_thermal"]["thermal"]
    chamber=p["geometry"]["variants"]["minimum_change"]["chamber"]
    ri=chamber["inner_radius_m"];length=chamber["x1_m"]-chamber["x0_m"]
    checks=[];inputs=[params,material]
    def check(name,actual,expected,absolute_floor=1e-13,relative=1e-10):
        tol=max(absolute_floor,abs(expected)*relative)
        checks.append({"id":name,"actual":actual,"expected":expected,"tolerance":tol,
                       "status":"PASS" if math.isfinite(actual) and abs(actual-expected)<=tol else "FAIL"})
    manifest_path=SYSTEMS/"results/calculation_manifest.json"
    manifest=json.loads(manifest_path.read_text());inputs.append(manifest_path)
    for group in ("inputs","outputs"):
        for record in manifest[group]:
            path=REPO/record["path"]
            checks.append({"id":f"manifest_{group}:{record['path']}","expected_sha256":record["sha256"],
                           "actual_sha256":sha(path),"status":"PASS" if sha(path)==record["sha256"] else "FAIL"})
    capacity_path=SYSTEMS/"results/wall_capacity_sensitivity.csv";inputs.append(capacity_path)
    for i,row in enumerate(table(capacity_path)):
        f=lambda k:float(row[k]);t=f("wall_thickness_m");ro=ri+t
        rho,cp,k=(th[n] for n in ("material_rho_kg_m3","material_cp_J_kgK","material_k_W_mK"))
        mass=math.pi*length*t*(2*ri+t)*rho
        values={"chamber_inner_radius_m":ri,"chamber_outer_radius_m":ro,
                "chamber_wall_mass_kg":mass,"chamber_wall_heat_capacity_J_K":mass*cp,
                "areal_heat_capacity_J_m2K":rho*cp*t,"diffusivity_m2_s":k/rho/cp,
                "thickness_diffusion_time_proxy_s":t*t*rho*cp/k,
                "harmonic_penetration_250Hz_m":math.sqrt(k/(rho*cp*math.pi*250))}
        for key,expected in values.items():check(f"capacity[{i}].{key}",f(key),expected)
    thermal_path=SYSTEMS/"results/thermal_wall_sensitivity.csv";inputs.append(thermal_path)
    sigma=5.670374419e-8
    for i,row in enumerate(table(thermal_path)):
        f=lambda k:float(row[k]);ro=ri+f("wall_thickness_m");rs=ro+f("insulation_m")
        ti,to,ts,q=(f(k) for k in ("inner_metal_K","outer_metal_K","insulation_outer_K","heat_to_environment_W"))
        tg,ta=f("local_gas_K"),f("ambient_K")
        ai=2*math.pi*ri*length;ao=2*math.pi*rs*length
        qin=ai*(f("gas_h_W_m2K")*(tg-ti)+f("hot_effective_emissivity")*sigma*(tg**4-ti**4))
        qout=ao*(f("external_h_W_m2K")*(ts-ta)+f("outer_emissivity")*sigma*(ts**4-ta**4))
        rwall=math.log1p((ro-ri)/ri)/(2*math.pi*f("wall_k_W_mK")*length)
        rins=math.log1p((rs-ro)/ro)/(2*math.pi*f("insulation_k_W_mK")*length)
        check(f"thermal[{i}].hot_flux_balance_W_m2",(qin-q)/ai,0,absolute_floor=1e-4,relative=0)
        check(f"thermal[{i}].cold_flux_balance_W_m2",(qout-q)/ao,0,absolute_floor=1e-4,relative=0)
        check(f"thermal[{i}].metal_conduction_temperature_balance_K",ti-to-q*rwall,0,absolute_floor=1e-7,relative=0)
        check(f"thermal[{i}].insulation_conduction_temperature_balance_K",to-ts-q*rins,0,absolute_floor=1e-7,relative=0)
        check(f"thermal[{i}].metal_resistance_K_W",f("metal_resistance_K_W"),rwall)
        check(f"thermal[{i}].insulation_resistance_K_W",f("insulation_resistance_K_W"),rins)
        check(f"thermal[{i}].wall_drop_K",f("wall_temperature_drop_K"),ti-to)
        checks.append({"id":f"thermal[{i}].temperature_order", "status":"PASS" if ta<=ts<=to<=ti<=tg else "FAIL"})
    acoustic_path=SYSTEMS/"results/uniform_temperature_acoustic_check.csv";inputs.append(acoustic_path)
    acoustic=table(acoustic_path)
    t0=p["system"]["ambient"]["T0_K"]
    f0=next(float(r["archived_passive_frequency_Hz"]) for r in acoustic if float(r["uniform_gas_temperature_K"])==t0)
    for i,r in enumerate(acoustic):
        pred=f0*math.sqrt(float(r["uniform_gas_temperature_K"])/t0)
        for key in ("archived_passive_frequency_Hz","ideal_sqrt_T_scaling_Hz"):
            check(f"acoustic[{i}].{key}",float(r[key]),pred)
    expansion_path=SYSTEMS/"results/sourced_temperature_endpoint_free_expansion.csv";inputs.append(expansion_path)
    ref=mat["support_contact_weld_ledger"]["reference_source_only"]
    material_ref=mat["material_ledger"]["tube_screen_reference"]
    for i,r in enumerate(table(expansion_path)):
        t=float(r["uniform_metal_temperature_C"])
        alpha=material_ref[{100.:"alpha_mean_20_100C_K_inv",400.:"alpha_mean_20_400C_K_inv"}[t]]
        l=ref["support_pair_separation_m"] if r["feature"]=="support_separation_reference" else ref["exit_x_m"]-ref["fixed_station_x_m"]
        check(f"expansion[{i}].length_m",float(r["length_m"]),l)
        check(f"expansion[{i}].alpha_per_K",float(r["mean_secant_alpha_per_K"]),alpha)
        check(f"expansion[{i}].free_growth_m",float(r["free_growth_m"]),l*alpha*(t-20))
    result={"schema":"c7_independent_system_table_audit_v1","code_sha256":sha(__file__),
            "inputs":[{"path":str(f.relative_to(REPO)),"sha256":sha(f)} for f in inputs],
            "independence":"No producer imports; independent algebra and direct substitution into heat balances",
            "scope":"Specified nominal/scenario arithmetic only; no fuel, operating cycle, hot-material, fabrication or life acceptance",
            "limits_source":"Predeclared NUM-10 arithmetic plus inherited C5 thermal residual/temperature tolerances",
            "checks":checks,"status":"PASS" if all(c["status"]=="PASS" for c in checks) else "FAIL"}
    out=HERE/"independent_systems_results.json"
    out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"output":str(out),"checks":len(checks),"failures":sum(c["status"]!="PASS" for c in checks),"status":result["status"]}))
    return 0 if result["status"]=="PASS" else 1


if __name__=="__main__":raise SystemExit(main())
