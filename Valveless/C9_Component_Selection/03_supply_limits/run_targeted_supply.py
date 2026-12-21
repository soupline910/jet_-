#!/usr/bin/env python3
"""Link exact04 pressure roots to equal-demand03 source trajectories.

Preserves campaign_r0. Parent serial runner executes this after input/gate freeze.
Source demand after a pressure crossing is a diagnostic, not delivered flow.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
import run_supply_limits as primary

HERE=Path(__file__).resolve().parent
C9=HERE.parent


def validate_sources(inp):
    assert primary.sha(HERE/"run_supply_limits.py")==inp["base_primary_code_sha256"]
    assert primary.sha(HERE/inp["base_frozen_inputs_path"])==inp["base_frozen_inputs_sha256"]
    assert primary.sha(HERE/inp["base_gates_path"])==inp["base_gates_sha256"]
    records=[]
    for group in inp["root_groups"]:
        csvpath=C9/group["root_source_csv_path_from_C9"]
        assert primary.sha(csvpath)==group["root_source_csv_sha256"]
        man=json.loads((C9/group["root_source_manifest_path_from_C9"]).read_text())
        assert man.get("code_sha256",man.get("script_sha256"))==group["root_source_code_sha256"]
        if "root_source_primary_code_sha256" in group:
            assert man["primary_code_sha256"]==group["root_source_primary_code_sha256"]
        # Original campaign uses input_sha256; supplements may call it inputs_sha256.
        assert man.get("input_sha256",man.get("inputs_sha256"))==group["root_source_input_sha256"]
        with csvpath.open(newline="") as f:
            rows=list(csv.DictReader(f))
        for root in group["roots"]:
            row=rows[root["root_row_line_1based"]-2]
            assert row==root["source_row_snapshot"],f"Root row changed: {group['group_id']} {root['sku']}"
            assert abs(float(row["demand_g_s"])/1000-group["q_kg_s"])<1e-14
            assert abs(float(row["minimum_setpoint_Pa_g"])-root["outlet_setpoint_Pa_g_assumed"])<1e-6
            assert abs(float(row["cylinder_min_Pa_abs"])-root["required_cylinder_pressure_Pa_abs"])<1e-6
            headroom=root["outlet_setpoint_Pa_g_assumed"]+inp["atmosphere_Pa"]+inp["GOK_minimum_inlet_above_outlet_Pa"]
            records.append({"group_id":group["group_id"],"sku":root["sku"],"source_csv_sha256":primary.sha(csvpath),
                            "row_line_1based":root["root_row_line_1based"],"headroom_arithmetic_error_Pa":abs(headroom-root["required_cylinder_pressure_Pa_abs"])})
    return records


def make_cases(inp,table):
    vessel=inp["vessel_case"]
    V,fill,T=vessel["V_m3"],vessel["liquid_volume_fraction"],vessel["Tamb_K"]
    d=table.at(np.array([T]))
    ml0=float(fill*V*d["rl"][0]);mv0=float((1-fill)*V*d["rg"][0])
    return [{"case_id":g["group_id"],"vessel_id":vessel["vessel_id"],"V_m3":V,
             "liquid_volume_fraction":fill,"Tamb_K":T,"Cwall_J_K":vessel["Cwall_J_K"],
             "UA_W_K":vessel["UA_W_K_assumed"],"q_kg_s":g["q_kg_s"],
             "m0_kg":ml0+mv0,"ml0_kg":ml0,"mv0_kg":mv0} for g in inp["root_groups"]]


def outcomes(inp,cases,raw,dt):
    rows=[]
    for j,(group,case) in enumerate(zip(inp["root_groups"],cases)):
        valid=np.flatnonzero(np.isfinite(raw["p_Pa"][:,j]))
        last=int(valid[-1]);full=raw["time_s"][last]>=inp["duration_s"]
        for root in group["roots"]:
            pmin=root["required_cylinder_pressure_Pa_abs"]
            cross=primary.crossing(raw["time_s"],raw["p_Pa"][:,j],pmin)
            rows.append({"group_id":group["group_id"],"sku":root["sku"],"bore_mm":root["bore_mm"],
                         "dt_s":dt,"q_g_s":case["q_kg_s"]*1000,
                         "outlet_setpoint_bar_g_assumed":root["outlet_setpoint_Pa_g_assumed"]/1e5,
                         "required_cylinder_bar_abs":pmin/1e5,"first_pressure_crossing_s":cross,
                         "conditional_600s_source_pass":bool(full and cross is None and np.nanmin(raw["p_Pa"][:,j])>=pmin),
                         "last_model_time_s":float(raw["time_s"][last]),
                         "P600_bar_abs":float(raw["p_Pa"][-1,j]/1e5) if full else None,
                         "P600_margin_bar":float((raw["p_Pa"][-1,j]-pmin)/1e5) if full else None,
                         "T600_K":float(raw["T_K"][-1,j]) if full else None,
                         "m0_kg":case["m0_kg"],"retailer_nominal_fuel_label_kg":inp["vessel_case"]["retailer_nominal_fuel_label_kg"],
                         "initial_mass_within_nominal_label":case["m0_kg"]<=inp["vessel_case"]["retailer_nominal_fuel_label_kg"],
                         "m600_kg":float(raw["m_kg"][-1,j]) if full else None,
                         "ml600_kg":float(raw["ml_kg"][-1,j]) if full else None,
                         "mv600_kg":float(raw["mv_kg"][-1,j]) if full else None,
                         "commanded_600s_withdrawal_kg":case["q_kg_s"]*inp["duration_s"],
                         "Qin600_J":float(raw["Qin_J"][-1,j]) if full else None,
                         "Hout600_J":float(raw["Hout_J"][-1,j]) if full else None,
                         "deltaU600_J":float(raw["U_J"][-1,j]-raw["U_J"][0,j]) if full else None,
                         "pressure_root_source_row_line_1based":root["root_row_line_1based"]})
    return rows


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--inputs",type=Path,required=True)
    ap.add_argument("--gates",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args();beg=time.time()
    a.out.mkdir(parents=True,exist_ok=False)
    inp=json.loads(a.inputs.read_text());gates=json.loads(a.gates.read_text())
    primary.write_json(a.out/"inputs_frozen.json",inp);primary.write_json(a.out/"gates_frozen.json",gates)
    primary.write_json(a.out/"started.json",{"command":sys.argv,"code_sha256":primary.sha(__file__),"inputs_sha256":primary.sha(a.inputs),"gates_sha256":primary.sha(a.gates)})
    try:
        provenance=validate_sources(inp)
        cfg=json.loads((HERE/inp["base_frozen_inputs_path"]).read_text())
        cfg["duration_s"]=inp["duration_s"]
        table=primary.Saturation(cfg["saturation_table"],cfg["saturation_table"]["base_spacing_K"])
        cases=make_cases(inp,table)
        primary.write_csv(a.out/"case_index.csv",cases)
        runs={};rows=[];metrics={};tests=[]
        def check(name,value,bound):
            tests.append({"name":name,"value":value,"bound":bound,"pass":bool(value<=bound)})
        for dt in inp["timesteps_s"]:
            # Continue prescribed-demand diagnostics to600s; root-specific crossing recorded separately.
            raw=primary.integrate(cfg,table,cases,dt,stop_pressure=np.zeros(len(cases)))
            runs[dt]=raw
            tag=f"dt{dt:g}".replace(".","p")
            np.savez_compressed(a.out/f"raw_{tag}.npz",**{k:v for k,v in raw.items() if k!="end_reason"})
            group_rows=outcomes(inp,cases,raw,dt);rows.extend(group_rows)
            primary.write_csv(a.out/f"outcomes_{tag}.csv",group_rows)
            metrics[tag]=primary.raw_checks(cfg,raw,cases)
            for key in ("mass_balance_absolute_kg_max","dynamic_energy_closure_relative_max",
                        "reference_shift_energy_closure_difference_J_max","two_phase_volume_residual_relative_max"):
                check(tag+"_"+key,metrics[tag][key],gates["unchanged_reused_limits"][key])
            check(tag+"_negative_minimum_thermal_capacity",-metrics[tag]["minimum_total_thermal_capacity_J_K"],0)
        coarse,fine=inp["timesteps_s"]
        rc,rf=runs[coarse],runs[fine]
        rat=round(coarse/fine)
        ref={"T_max_K":float(np.nanmax(abs(rc["T_K"]-rf["T_K"][::rat]))),
             "p_relative_max":float(np.nanmax(abs(rc["p_Pa"]-rf["p_Pa"][::rat])/rf["p_Pa"][::rat])),
             "liquid_mass_over_initial_max":float(np.nanmax(abs(rc["ml_kg"]-rf["ml_kg"][::rat])/np.array([c["m0_kg"] for c in cases])))}
        for metric,key in [("T_max_K","time_refinement_2s_vs_1s_common_states_T_max_K"),
                           ("p_relative_max","time_refinement_2s_vs_1s_common_states_p_relative_max"),
                           ("liquid_mass_over_initial_max","time_refinement_2s_vs_1s_liquid_mass_over_initial_mass_max")]:
            check("dt1_vs_dt0p5_"+metric,ref[metric],gates["unchanged_reused_limits"][key])
        crossdiff=[]
        for x,y in zip(outcomes(inp,cases,rc,coarse),outcomes(inp,cases,rf,fine)):
            if x["first_pressure_crossing_s"] is not None and y["first_pressure_crossing_s"] is not None:
                crossdiff.append(abs(x["first_pressure_crossing_s"]-y["first_pressure_crossing_s"]))
            check("same600sclassification_"+x["group_id"]+"_"+x["sku"],int(x["conditional_600s_source_pass"]!=y["conditional_600s_source_pass"]),0)
        ref["pressure_crossing_time_max_s"]=max(crossdiff,default=0)
        check("pressure_crossing_time_delta",ref["pressure_crossing_time_max_s"],gates["unchanged_reused_limits"]["time_refinement_2s_vs_1s_pressure_crossing_time_max_s"])
        check("headroom_arithmetic_error_Pa",max(x["headroom_arithmetic_error_Pa"] for x in provenance),gates["headroom_arithmetic_error_Pa_max"])
        check("initial_mass_above_nominal_label_kg",max(0,max(c["m0_kg"]-inp["vessel_case"]["retailer_nominal_fuel_label_kg"] for c in cases)),gates["nominal_label_excess_allowed_kg"])
        status="PASS" if all(x["pass"] for x in tests) else "FAIL"
        primary.write_json(a.out/"checks.json",{"status":status,"metrics":metrics,"time_refinement":ref,"tests":tests,"root_source_provenance":provenance,
                                              "physical_status":"CONDITIONAL_SOURCE_HEADROOM_ONLY; actualUA,fullwallparticipation,composition,regulatorandtipTresponseunqualified"})
        # Fine trace CSV is readable without NumPy or the author's functions.
        for j,c in enumerate(cases):
            primary.write_csv(a.out/(c["case_id"]+"_dt0p5.csv"),[{"time_s":float(t),**{k:float(rf[k][i,j]) for k in primary.FIELDS}}
                                                                for i,t in enumerate(rf["time_s"]) if np.isfinite(rf["T_K"][i,j])])
        primary.write_json(a.out/"run_manifest.json",{"status":status,"command":sys.argv,"wall_time_s":time.time()-beg,"code_sha256":primary.sha(__file__),
                           "inputs_sha256":primary.sha(a.inputs),"gates_sha256":primary.sha(a.gates),"base_primary_code_sha256":inp["base_primary_code_sha256"],
                           "original_campaign_modified":False,"output_bytes_before_manifest":sum(p.stat().st_size for p in a.out.rglob("*") if p.is_file())})
        print(json.dumps({"status":status,"roots":len(rows)//2,"wall_time_s":time.time()-beg,"fine_outcomes":outcomes(inp,cases,rf,fine)}),flush=True)
        return 0 if status=="PASS" else 2
    except Exception as e:
        import traceback
        primary.write_json(a.out/"failure.json",{"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc(),"wall_time_s":time.time()-beg})
        traceback.print_exc();return 1


if __name__=="__main__":
    raise SystemExit(main())
