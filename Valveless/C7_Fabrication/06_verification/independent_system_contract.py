#!/usr/bin/env python3
"""Independent source/branch/unknown/release checks for the complete-system ledger."""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
SYS=HERE.parent/"05_systems"


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    files={"master":HERE.parent/"01_parameters/master.json",
           "readiness":SYS/"requirements_readiness.json",
           "components":SYS/"complete_system_components.json",
           "load":SYS/"load_and_budget_contract.json",
           "sources":SYS/"source_ledger.json",
           "cost":HERE.parent/"04_manufacturing/procurement_cost_summary.json"}
    docs={k:json.loads(v.read_text()) for k,v in files.items()}
    m,r,c,l,s,cost=(docs[k] for k in ("master","readiness","components","load","sources","cost"))
    checks=[]
    def equivalent(a,b):
        if isinstance(a,(int,float)) and isinstance(b,(int,float)):
            return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-8)
        if isinstance(a,list) and isinstance(b,list):
            return len(a)==len(b) and all(equivalent(x,y) for x,y in zip(a,b))
        return a==b
    def check(id_,actual,expected):
        passed=equivalent(actual,expected)
        checks.append({"id":id_,"actual":actual,"expected":expected,"status":"PASS" if passed else "FAIL"})
    check("readiness.master_sha",r["basis"]["C7_master_sha256"],sha(files["master"]))
    check("components.master_sha",c["master_sha256"],sha(files["master"]))
    for name,d in (("components",c),("load",l)):
        check(name+".revision",d["master_revision"],m["revision"])
    check("readiness.revision",r["basis"]["C7_master_revision"],m["revision"])
    check("parts.exact",c["assembly_parts_nominal"],m["parts"])
    wanted=["B-G01","B-G02"]+[f"B-F{i:02d}" for i in range(1,14)]+["B-E01","B-E02"]+[f"B-I{i:02d}" for i in range(1,9)]+["B-M01","B-M02","B-T01"]
    check("component_membership_unique",sorted(x["id"] for x in c["components"]),sorted(wanted))
    check("component_count",c["component_count"],len(wanted))
    check("readiness_BOM_members",sorted(x["id"] for x in r["bom"]),sorted(wanted))
    check("fuel_is_undecided",c["fuel_selection"],"UNDECIDED_BY_USER")
    by_id={x["id"]:x for x in c["components"]}
    for id_ in ("B-F01","B-F02"):check(id_+".gas_branch",by_id[id_]["branch"],"gas_vapour")
    for id_ in ("B-F03","B-F04"):check(id_+".liquid_branch",by_id[id_]["branch"],"liquid")
    for item in c["components"]:
        check(item["id"]+".operating_release",item["operating_engine_released"],False)
        for key in ("manufacturer","model_or_part_number","unit_cost_KRW","price_evidence",
                    "actual_flow_kg_s","actual_pressure_Pa_abs","actual_orifice_diameter_m","calibration_certificate"):
            check(item["id"]+".unknown_"+key,item[key],None)
    for holder,name in ((r["basis"]["active_user_goals"],"readiness"),(l["current_user_goals"],"load")):
        for key,expected in (("total_cart_mass_kg",30),("speed_m_s",15),("duration_s",600),("budget_target_KRW",500000),("fuel_identity",None)):
            check(name+".user_"+key,holder[key],expected)
    check("C7_material",r["basis"]["C7_material_candidate"].split(";")[0],m["fabrication"]["material_candidate"])
    check("C7_wall",r["basis"]["wall_thickness_C7_nominal_normal_m"],m["fabrication"]["wall_nominal_mm"]/1000)
    top=m["gaspath"]["chamber"]["z_mm"]+m["gaspath"]["chamber"]["inner_diameter_mm"]/2+m["fabrication"]["wall_nominal_mm"]
    check("service_exterior_standoff",r["basis"]["C7_service_exterior_standoff_m"],(m["service_interface"]["end_z_mm"]-top)/1000)
    for key in ("actual_candidate_physical_tests_performed","full_CFD_run_by_this_package"):
        check("no_test_claim."+key,r["basis"][key],False)
    for key in ("assumed_acceleration_time_s","required_thrust_N","fuel_mass_for600s_kg","fuel_flow_kg_s","full_system_cost_KRW","budget_target_met"):
        check("no_invented_load_or_cost."+key,l[key],None)
    mass=m["user_requirements"]["confirmed_total_cart_mass_kg"];speed=m["user_requirements"]["confirmed_speed_m_s"]
    check("mission_kinetic_energy_J",l["kinetic_energy_0_to15mps_J"],mass*speed**2/2)
    check("mission_momentum_kg_m_s",l["momentum_change_0_to15mps_kg_m_s"],mass*speed)
    check("body_cost_sha",l["body_cost_source_sha256"],sha(files["cost"]))
    check("body_cost_exVAT",l["body_planning_exVAT_range_KRW"],cost["net_VAT_exclusive_low_high_KRW"])
    check("body_cost_VAT",l["body_ifVAT10pct_range_KRW"],cost["if_VAT_10pct_total_low_high_KRW"])
    check("low_body_headroom_KRW",l["remaining_after_low_body_scenario_KRW"],500000-cost["if_VAT_10pct_total_low_high_KRW"][0])
    check("high_body_excess_KRW",l["high_body_scenario_already_over_target_KRW"],cost["if_VAT_10pct_total_low_high_KRW"][1]-500000)
    check("cost_scope_complete_system_unknown",cost["complete_functional_system_cost_known"],False)
    check("cost_quotes_unknown",cost["stock_and_leadtime_verified"],False)
    check("excluded_costs_transcribed",l["excluded_costs"],cost["excluded"])
    for gate in r["verification_gates"]:
        if gate["id"].startswith("G-H"):check(gate["id"]+".not_operating_pass",gate["status"],"NOT_VALIDATED")
    check("sustained_engine_not_validated",r["readiness"]["self_sustaining_combustion_thrust_endurance"]["status"],"NOT_VALIDATED")
    for record in s["primary_read_records"]+s["internal_read_records"]:
        check("source_sha:"+record["path"],sha(REPO/record["path"]),record["sha256"])
    out={"schema":"c7_independent_system_contract_v1","code_sha256":sha(__file__),
         "inputs":[{"path":str(v.relative_to(REPO)),"sha256":sha(v)} for v in files.values()],
         "scope":"Current source, coverage and release-semantics contradiction check; not supplier data, physical test or operational approval",
         "checks":checks,"status":"PASS" if all(x["status"]=="PASS" for x in checks) else "FAIL"}
    path=HERE/"independent_system_contract_results.json";path.write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps({"output":str(path),"checks":len(checks),"failures":sum(x["status"]!="PASS" for x in checks)}))
    return 0 if out["status"]=="PASS" else 1


if __name__=="__main__":raise SystemExit(main())
