#!/usr/bin/env python3
"""Artifact/lineage validation, no physical solver or re-fit execution."""
import csv
import gzip
import hashlib
import json
import re
from pathlib import Path

HERE=Path(__file__).resolve().parent
OUT=HERE/"results_r1"
checks=[]

def check(name,value,detail=None):
    checks.append({"name":name,"pass":bool(value),"detail":detail})

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))

manifest=json.loads((OUT/"run_manifest.json").read_text())
check("campaign_required_gates",manifest["required_numerical_gates_pass"] and all(manifest["checks"].values()))
for filename,key,frozen in (("input_proposal.json","input_sha256","inputs_frozen.json"),("gates.json","gates_sha256","gates_frozen.json"),("run_feed_screen.py","code_sha256",None)):
    check("live_hash_"+filename,sha(HERE/filename)==manifest[key])
    if frozen:
        check("frozen_copy_"+filename,sha(OUT/frozen)==manifest[key])
receipt=json.loads((HERE.parent/"07_release/jobs/FEED_CAMPAIGN_R1/receipt.json").read_text())
check("root_receipt",receipt["exit_code"]==0 and receipt["status"]=="RUN_COMPLETED")
check("root_receipt_code_hash",receipt["command_file_sha256"][str(HERE/"run_feed_screen.py")]==manifest["code_sha256"])
r0=json.loads((HERE.parent/"07_release/jobs/FEED_PILOT_R0/receipt.json").read_text())
check("failed_R0_code_preserved",sha(HERE/"code_archive/run_feed_screen_R0.py")==r0["command_file_sha256"][str(HERE/"run_feed_screen.py")])
q=rows(OUT/"quasi_summary.csv")
f=json.loads((OUT/"plenum_summary.json").read_text())
check("quasi_three_resolutions",len(q)==144 and all(sum(int(r["steps_per_cycle"])==n for r in q)==48 for n in (400,800,1600)))
check("finite_three_resolutions",len(f)==18 and all(sum(r["steps_per_cycle"]==n for r in f)==6 for n in (400,800,1600)))
check("finite_no_reversal",all(r["domain_valid"] and r["boundary_reversal_count_all_stages"]==0 and r["min_ps_minus_p_Pa_all_stages"]>0 and r["min_p_minus_pb_Pa_all_stages"]>0 for r in f))
check("finite_two_energy_references",all("sensible_energy_independent_simpson_residual" in r and "energy_independent_simpson_residual" in r for r in f))
sizes=rows(HERE/"conditional_normalized_sizing.csv")
unreleased=[r for r in sizes if r["status"].startswith("UNRELEASED")]
check("conditional_area_masks",len(sizes)==48 and len(unreleased)==13 and all(r["conditional_CdA_mm2_per_1g_s_forward_fuel"]=="" for r in unreleased))
check("phase_invalid_nbutane_mask",sum(r["status"]=="UNRELEASED_PHASE_INVALID" for r in sizes)==4)
check("reverse_cases_unreleased",sum(r["status"]=="UNRELEASED_AIR_REVERSAL" for r in sizes)==9)
missing=[]
for doc in (HERE/"REPORT_KO.md",HERE/"MODEL_PLAN_KO.md"):
    for target in re.findall(r"\]\(([^)]+)\)",doc.read_text()):
        if "://" not in target and not (doc.parent/target.split("#")[0]).exists():
            missing.append({"doc":doc.name,"target":target})
check("report_local_links",not missing,missing)
ledger=json.loads((HERE/"source_ledger.json").read_text())
check("source_hashes",all(sha(item["path"])==item["sha256"] for item in ledger["source_files"]))
summary=json.loads((HERE/"result_summary.json").read_text())
review=summary["independent_review"]
audit_path=HERE.parent/review["audit_path"]
audit=json.loads(audit_path.read_text())
check("independent_review_receipt_lineage",review["status"]=="PASS" and audit["pass"] and audit["failure_count"]==0
      and sha(audit_path)==review["audit_sha256"] and sha(HERE.parent/review["report_path"])==review["report_sha256"]
      and all(sha(HERE.parent/path)==expected for path,expected in audit["input_hashes"].items()))
check("independent_three_DOP853_reproductions",review["separate_DOP853_reproductions"]==3
      and all(r["success"] for r in audit["separate_DOP853_reproductions"])
      and review["DOP853_max_p_T_q_waveform_relative_RMS"]<=review["DOP853_waveform_relative_RMS_limit"])
raw=list(OUT.rglob("*.csv.gz"))
check("raw_file_counts",len(list((OUT/"raw_quasi").glob("*.csv.gz")))==147 and len(list((OUT/"raw_plenum").glob("*.csv.gz")))==18)
corrupt=[]
for path in raw:
    try:
        with gzip.open(path,"rb") as fobj:
            while fobj.read(1024*1024):
                pass
    except Exception as exc:
        corrupt.append({"path":str(path),"error":str(exc)})
check("raw_gzip_crc",not corrupt,corrupt)
check("raw_byte_count",sum(p.stat().st_size for p in raw)==manifest["raw_bytes"])
result={"scope":"artifact/lineage/CRC verification only, no solver rerun or new physics validation", "checks":checks,"all_pass":all(r["pass"] for r in checks),"raw_gzip_files":len(raw)}
(HERE/"package_verification.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
print(json.dumps(result,ensure_ascii=False,indent=2))
raise SystemExit(0 if result["all_pass"] else 2)
