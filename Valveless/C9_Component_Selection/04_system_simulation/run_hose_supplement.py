#!/usr/bin/env python3
"""Root-serialized named-product comparison; reuses explicitly frozen model.

This is a geometry-sensitivity supplement, not an independent audit and not an
alteration of R0 inputs, source curves,5% held-out gate or coverage criterion.
"""
import argparse
import csv
import hashlib
import importlib.util
import itertools
import json
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def writejson(p,o):Path(p).write_text(json.dumps(o,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
def table(p,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with Path(p).open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)


def main():
    ap=argparse.ArgumentParser();ap.add_argument("--out",required=True)
    ap.add_argument("--inputs",default=str(HERE/"hose_supplement_inputs.json"))
    a=ap.parse_args();start=time.monotonic()
    sinp=json.loads(Path(a.inputs).read_text());primary=HERE/"run_coupled_screen.py"
    baseinput=HERE/"input_proposal.json"
    if sha(primary)!=sinp["primary_code_sha256"]:raise RuntimeError("Primary code hash mismatch")
    if sha(baseinput)!=sinp["primary_input_sha256"]:raise RuntimeError("Primary input hash mismatch")
    spec=importlib.util.spec_from_file_location("frozen_C9_primary",primary)
    mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
    inp=json.loads(baseinput.read_text())
    catalog=(baseinput.parent/inp["catalog_path"]).resolve()
    models,_,_,_=mod.catalogue(inp,catalog)
    gases,_=mod.properties(inp);gas=gases[sinp["gas"]]
    out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=False)
    writejson(out/"inputs_frozen_copy.json",sinp)
    skus=sinp["selected_SKUs_for_secondary_partial_union"]+sinp["comparison_only_not_added_to_purchase_kit"]
    rows=[];baselines={}
    for sku,q,amp,droop,K in itertools.product(skus,sinp["demand_g_s"],sinp["amplitudes_over_atm"],
                                              sinp["droop_fraction"],sinp["K_lumped_assumed"]):
        key=(sku,q,amp,droop)
        if key not in baselines:
            baselines[key]=mod.minimum_pressure(inp,q/1000,amp,gas,models[sku],inp["line_base"],
                                               inp["regulator_primary"],droop=droop,n=sinp["phase_points"])
        base=baselines[key]
        line={"ID_m":sinp["hose"]["id_m"],"L_m":sinp["hose"]["length_m"],"K":K,
              "roughness_m":sinp["hose"]["roughness_m_assumed"]}
        r=mod.minimum_pressure(inp,q/1000,amp,gas,models[sku],line,inp["regulator_primary"],
                               droop=droop,multiplier=sinp["Cd_transfer_multiplier"],n=sinp["phase_points"])
        row=dict(sku=sku,purchase_kit_role=("secondary_partial_union" if sku in sinp["selected_SKUs_for_secondary_partial_union"] else "comparison_only"),
                 demand_g_s=q,a=amp,droop=droop,K=K,hose_ID_m=line["ID_m"],hose_L_m=line["L_m"],
                 baseline_classification=base["classification"],
                 baseline_setpoint_Pa_g=base.get("minimum_setpoint_Pa_g"),**r)
        if r["classification"]=="INTERIOR_ROOT":
            _,s=mod.evaluate(inp,r["minimum_setpoint_Pa_g"],droop,amp,gas,models[sku],line,
                             n=sinp["phase_points"])
            row.update({"line_residual_max":s["line_residual_max"],
                        "nozzle_residual_max":s["nozzle_residual_max"],
                        "stagnation_correction_max_fraction":s["stagnation_correction_max_fraction"],
                        "line_pressure_loss_max_Pa":s["line_pressure_loss_max_Pa"],
                        "p20_min_Pa_abs":s["p20_min_Pa_abs"],
                        "model_status":s["status"]})
            if base["classification"]=="INTERIOR_ROOT":
                delta=r["minimum_setpoint_Pa_g"]-base["minimum_setpoint_Pa_g"]
                row["named_hose_minus_generic_setting_Pa"]=delta
                row["relative_setting_change"]=delta/base["minimum_setpoint_Pa_g"]
        rows.append(row)
    table(out/"named_hose_minimum_pressure.csv",rows)
    interior=[r for r in rows if r["classification"]=="INTERIOR_ROOT"]
    comparison=[r for r in interior if "relative_setting_change" in r]
    limits=sinp["acceptance"]
    checks={"pressure_roots":all(r["normalized_flow_root_residual"]<=limits["interior_root_relative_flow_residual_max"] for r in interior),
            "line_roots":all(r["line_residual_max"]<=limits["line_root_relative_residual_max"] for r in interior),
            "node_mass_residual":all(r["nozzle_residual_max"]<=limits["node_nozzle_mass_residual_max"] for r in interior),
            "domain":all(r["model_status"]=="VALID_MODEL_DOMAIN" and r["Mach_max"]<=limits["pipe_Mach_max"] for r in interior),
            "original_full_envelope_failure_retained":True}
    summary={"checks":checks,"all_checks_pass":all(checks.values()),"rows":len(rows),"interior_roots":len(interior),
             "max_absolute_relative_setting_change":max((abs(r["relative_setting_change"]) for r in comparison),default=None),
             "changes_above_0.5percent":sum(abs(r["relative_setting_change"])>.005 for r in comparison),
             "actual_hardware_assembly_released":False,"actual_engine_optimum_identified":False,
             "scope":"Named hose geometry,K sensitivity; actual roughness,valve gas curve,regulator droop,assembly connections and hot qualification remain unresolved"}
    writejson(out/"summary.json",summary)
    writejson(out/"run_manifest.json",{"script_sha256":sha(__file__),"primary_code_sha256":sha(primary),
              "input_sha256":sha(a.inputs),"primary_input_sha256":sha(baseinput),"catalog_sha256":sha(catalog),
              "frozen_hardware_handoff_sha256":sha(HERE.parent/"02_supply_hardware/supply_bom_candidates.json"),
              "model_reuse_is_not_independent_verification":True,"wall_s":time.monotonic()-start})
    print(json.dumps({"event":"hose_supplement_complete","summary":summary,"wall_s":time.monotonic()-start},ensure_ascii=False),flush=True)


if __name__=="__main__":main()
