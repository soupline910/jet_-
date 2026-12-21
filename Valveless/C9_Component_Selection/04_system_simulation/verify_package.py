#!/usr/bin/env python3
"""Fast read-only consistency check, then write this folder's hash manifest.

This verifies artefact integrity and truthful masks. It does not rerun physical
models, turn preserved FAIL into PASS, or independently validate the solver.
"""
import csv
import gzip
import hashlib
import json
import re
from datetime import datetime,timezone
from pathlib import Path

P=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def readj(p):return json.loads(Path(p).read_text())
def readc(p):return list(csv.DictReader(Path(p).open()))
checks=[]
def check(name,condition,detail=None):checks.append({"name":name,"pass":bool(condition),"detail":detail})

main=sha(P/"run_coupled_screen.py");inp=sha(P/"input_proposal.json");gates=sha(P/"gates.json")
r0=readj(P/"pilot_r0/run_manifest.json");r1=readj(P/"pilot_r1/run_manifest.json")
campaign=readj(P/"results_r0/run_manifest.json");post=readj(P/"postprocess_r0/postprocess_manifest.json")
hose=readj(P/"hose_supplement_r0/run_manifest.json")
check("old_pilot_exact_code_restored",sha(P/"history/run_coupled_screen_R0_pilot.py")==r0["code_sha256"])
check("current_code_has_new_pilot_and_campaign",main==r1["code_sha256"]==campaign["code_sha256"]==hose["primary_code_sha256"])
check("frozen_inputs_unchanged",all(x["input_sha256"]==inp for x in [r0,r1,campaign]) and hose["primary_input_sha256"]==inp)
check("frozen_gates_unchanged",all(x["gates_sha256"]==gates for x in [r0,r1,campaign]))
check("catalog_current_matches_run",sha(P.parent/"01_injector_catalog/air_curves.json")==campaign["catalog_sha256"]==hose["catalog_sha256"])
check("postprocess_script_matches_executed",sha(P/"postprocess_coupled.py")==post["script_sha256"])
check("hose_script_and_inputs_match_executed",sha(P/"run_hose_supplement.py")==hose["script_sha256"] and sha(P/"hose_supplement_inputs.json")==hose["input_sha256"])
check("source_capacity_current_matches_join",sha(post["source_capacity_path"])==post["source_capacity_sha256"])
check("postprocess_original_results_unchanged",sha(P/"results_r0/verification.json")==post["original_verification_sha256"])
for name,digest in post["outputs"].items():check("postprocess_hash_"+name,sha(P/"postprocess_r0"/name)==digest)
ver=readj(P/"results_r0/verification.json")
check("S03_FAIL_preserved",ver["checks"]["S03_catalog_holdout"] is False and ver["all_required_pass"] is False)
check("other_primary_numerical_scope_checks_pass",all(v for k,v in ver["checks"].items() if k!="S03_catalog_holdout"))
cat=readj(P/"results_r0/catalog_models.json")
check("B20_both_failures_preserved",all(r["constant_10pct_gate"]=="FAIL" and r["interpolation_5pct_gate"]=="FAIL" for r in cat if r["sku"]=="B-20-SS"))
check("four_other_SKUs_interpolation_gate",all(r["interpolation_5pct_gate"]=="PASS" and r["interpolation_heldout_max_relative_error"]<=.05 for r in cat if r["sku"]!="B-20-SS"))
kit=readj(P/"results_r0/kit_selection.json");partial=readj(P/"postprocess_r0/secondary_partial_coverage.json")
check("original_envelope_failure_preserved",kit["minimum_SKU_count"] is None and not partial["original_envelope_pass"])
check("secondary_partial_scope_and_unique_minimum",partial["secondary_does_not_replace_original_gate"] and partial["secondary_minimum_count"]==3 and len(partial["secondary_minimum_subsets"])==1 and partial["secondary_minimum_subsets"][0]["skus"]=="B-28-SS+B-39-SS+B-55-SS")
phase=readj(P/"postprocess_r0/phase_diagnostic_summary.json")
check("sampled_phase_diagnostic",phase["all_diagnosed_internal_paths_vapor_side"] and phase["maximum_p_over_dew"]<1 and all(phase["dew_monotonic_over_used_T"].values()))
join=readj(P/"postprocess_r0/supply_join_method.json")
check("source_join_no_interpolation_and_order",not join["interpolation_used"] and not join["DK_transfer_allowed"] and join["order_inconsistent_groups"]==0)
hs=readj(P/"hose_supplement_r0/summary.json")
check("named_hose_supplement_checks",hs["all_checks_pass"] and hs["rows"]==192 and hs["interior_roots"]==90)
target=P.parent/"03_supply_limits/results/targeted_r0"
target_checks=readj(target/"checks.json")
tr=[r for r in readc(target/"outcomes_dt0p5.csv") if r["group_id"].startswith("GOK0450200")]
check("targeted_source_refinement_reported_pass",target_checks["status"]=="PASS")
check("targeted_point_candidate_flip",len(tr)==2 and {r["sku"]:r["conditional_600s_source_pass"] for r in tr}=={"B-47-SS":"False","B-55-SS":"True"})
check("primary_table_rowcounts",len(readc(P/"results_r0/operating_map.csv"))==200 and len(readc(P/"results_r0/minimum_pressure_nominal.csv"))==840 and len(readc(P/"results_r0/minimum_pressure_uncertainty.csv"))==540)
raws=sorted((P/"results_r0/raw_phase").glob("*.csv.gz"))
check("raw_trace_count",len(raws)==193)
bad=[]
for path in raws:
    match=re.search(r"_n(\d+)\.csv\.gz$",path.name);expected=int(match.group(1)) if match else 1600
    with gzip.open(path,"rt") as f:
        header=f.readline();count=sum(1 for _ in f)
    if count!=expected or "mdot_kg_s" not in header:bad.append(path.name)
check("all_raw_trace_lengths_and_headers",not bad,bad)
report=(P/"REPORT_KO.md").read_text()
broken=[];local_count=0
for link in re.findall(r"\[[^\]]+\]\(([^)]+)\)",report):
    if link.startswith(("https://","http://")):continue
    local_count+=1
    if not (P/link).resolve().exists():broken.append(link)
check("all_report_local_links_exist",not broken,{"checked":local_count,"broken":broken})
check("report_retains_quasisteady_and_finite_scenario_limits",all(s in report for s in ["각 위상의 결합 정상 경계 지도","유한 표본 시나리오","실제 열교환","원래 전 범위 피복은 FAIL","정확 호스의 모든72개 시나리오를 다시 계산한 구간으로 바꿔 부르지 않는다"]))
badjson=[]
for path in P.rglob("*.json"):
    try:readj(path)
    except Exception:badjson.append(str(path.relative_to(P)))
check("all_JSON_parse",not badjson,badjson)
files=[p for p in P.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name not in ["artifact_manifest.json","package_verification.json"]]
total=sum(p.stat().st_size for p in files)
check("own_artifacts_within_declared150MB_budget",total<150000000,{"bytes":total,"files":len(files)})
result={"schema":"C9_04_package_integrity_v1","utc":datetime.now(timezone.utc).isoformat(),
        "all_integrity_checks_pass":all(r["pass"] for r in checks),"check_count":len(checks),"checks":checks,
        "interpretation":"Integrity PASS preserves primary S03 FAIL and original-envelope FAIL; no actual engine/hardware operating release"}
(P/"package_verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
manifest={"schema":"C9_04_artifact_hashes_v1","utc":datetime.now(timezone.utc).isoformat(),
          "files":{str(p.relative_to(P)):sha(p) for p in sorted(files)},
          "package_verification_sha256":sha(P/"package_verification.json"),"exclusions":["__pycache__","artifact_manifest.json self hash"]}
(P/"artifact_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"integrity_pass":result["all_integrity_checks_pass"],"checks":len(checks),
                  "failures":[r for r in checks if not r["pass"]],"bytes":total,"files":len(files)},ensure_ascii=False))
raise SystemExit(0 if result["all_integrity_checks_pass"] else 1)
