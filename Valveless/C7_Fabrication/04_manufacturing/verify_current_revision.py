#!/usr/bin/env python3
"""Cross-file R1 binding/units/static-note audit; not a hot/process qualification."""
import csv
import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

H=Path(__file__).resolve().parent
mf=H.parent/"01_parameters"/"master.json"
expected="8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146"
m=json.loads(mf.read_text(encoding="utf-8"))
sha=hashlib.sha256(mf.read_bytes()).hexdigest()
checks=[]
def check(name,ok,observed):
 checks.append({"check":name,"status":"PASS" if ok else "FAIL","observed":observed})
def read(name):return json.loads((H/name).read_text(encoding="utf-8"))
def rows(name):
 with (H/name).open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
check("master_revision",sha==expected and m["fabrication"]["wall_nominal_mm"]==1.5,{"revision":m["revision"],"sha":sha,"t":m["fabrication"]["wall_nominal_mm"]})
p=read("manufacturing_proposal.json")
check("supplement_master_binding",p["root_parameter_sha256"]==sha,p["root_parameter_sha256"])
check("purchased_sheet_band",p["material_proposal"]["sheet_incoming_thickness_recording_target"]["proposed_purchase_band"]==[1.4,1.6],p["material_proposal"]["sheet_incoming_thickness_recording_target"])
for name in ["geometric_developments.json","drawing_pattern_catalog.json","arithmetic_verification.json","procurement_cost_summary.json","dxf_native_readback.json","weight_free_comparison.json"]:
 q=read(name)
 check("current_root_binding_"+name,q["root_master_sha256"]==sha,q["root_master_sha256"])
parts={r["part_id"]:r for r in rows("part_list.csv")}
for pid in ["P001","P002","P003","P004","P005","P006","P007"]:
 check("part_wall_"+pid,float(parts[pid]["nominal_normal_t_mm"])==1.5,parts[pid]["nominal_normal_t_mm"])
check("cap_independent1mm",float(parts["P008"]["nominal_normal_t_mm"])==1.0,parts["P008"]["nominal_normal_t_mm"])
ir={r["inspection_id"]:r for r in rows("cold_inspection_sheet.csv")}
check("inspection_incoming_band_R1","1.40to1.60mm" in ir["I02"]["proposed_cold_target"] and "0.90" not in ir["I02"]["proposed_cold_target"],ir["I02"]["proposed_cold_target"])
jr={r["joint_id"]:r for r in rows("joint_map.csv")}
check("rear_cone_joint_R1","0.240769" in jr["JC01"]["prep_proposal"] and "1.740769" in jr["JC01"]["process_qualification_required"],jr["JC01"])
check("intake_cone_joint_R1","0.191670" in jr["JC02"]["prep_proposal"] and "1.691670" in jr["JC02"]["process_qualification_required"],jr["JC02"])
check("service_inner_outer_crown_separate","Z256" in jr["JS01-HOLD"]["assembly_location_mm"] and "Z257.5" in jr["JS01-HOLD"]["assembly_location_mm"],jr["JS01-HOLD"]["assembly_location_mm"])
qr={r["parameter"]:r for r in rows("qualification_parameters.csv")}
check("coupon_mainwall_R1","normal1.5mm" in qr["main_sheet_thickness"]["proposed_candidate_or_required_record"],qr["main_sheet_thickness"])
g=read("geometric_developments.json")
check("current_t_and_OD",g["normal_t_mm"]==1.5 and g["parts"]["return_bend"]["outside_diameter_nominal_mm"]==62,g["parts"]["return_bend"])
c=read("procurement_cost_summary.json")
check("R1_cost_material_mass",abs(c["assumed_sheet_billable_mass_kg"]-7.02)<1e-9,c["assumed_sheet_billable_mass_kg"])
check("R1_cost_range",all(abs(a-b)<1e-6 for a,b in zip(c["if_VAT_10pct_total_low_high_KRW"],[380996,1007490])),c["if_VAT_10pct_total_low_high_KRW"])
fr={r["category"]:r for r in rows("full_system_cost_matrix.csv")}
check("full_system_subtotal_matches",all(abs(float(fr["F03"][k])-v)<1e-6 for k,v in [("cash_low_KRW_incl_assumed10pctVAT",380996),("cash_high_KRW_incl_assumed10pctVAT",1007490)]),fr["F03"])
check("unpriced_functional_system_preserved",all(fr[k]["cash_low_KRW_incl_assumed10pctVAT"]=="UNPRICED" for k in ["F04","F05","F06","F07","F08","F09"]),{k:fr[k]["cash_low_KRW_incl_assumed10pctVAT"] for k in ["F04","F05","F06","F07","F08","F09"]})
w=read("weight_free_comparison.json")
check("weight_zero_and_choice",w["user_priority"]["engine_mass_weight"]==0 and w["recommendation"]["normal_main_shell_mm"]==1.5,w["recommendation"])
check("requested_alternatives_complete",[r["normal_t_mm"] for r in w["thickness_options"]]==[1.0,1.5,2.0,3.0,4.0] and len(w["material_options"])==3 and len(w["U_options"])==2,{"gauges":[r["normal_t_mm"] for r in w["thickness_options"]],"materials":len(w["material_options"]),"U_routes":len(w["U_options"])})
for f in sorted((H/"patterns").glob("*.svg")):
 e=ET.parse(f).getroot();vb=[float(v) for v in e.attrib["viewBox"].split()]
 check("SVG_units_"+f.name,e.attrib["width"].endswith("mm") and e.attrib["height"].endswith("mm") and abs(float(e.attrib["width"][:-2])-vb[2])<1e-7 and abs(float(e.attrib["height"][:-2])-vb[3])<1e-7,e.attrib)
 check("SVG_R1_binding_"+f.name,sha in f.read_text(encoding="utf-8"),sha)
for f in sorted((H/"patterns").glob("*.dxf")):
 check("DXF_R1_binding_"+f.name,sha in f.read_text(encoding="ascii"),sha)
for name in ["REPORT_KO.md","REVISION_DECISION_WEIGHT_FREE_KO.md","U_BEND_RFQ_DRAFT_KO.md"]:
 txt=(H/name).read_text(encoding="utf-8")
 check("current_revision_text_"+name,m["revision"] in txt and "C7-VL-MC-S1-R0" not in txt,m["revision"])
check("no_old_incoming_band_in_active_notes",all("0.90–1.10" not in (H/n).read_text(encoding="utf-8-sig") and "0.90to1.10" not in (H/n).read_text(encoding="utf-8-sig") for n in ["REPORT_KO.md","cold_inspection_sheet.csv","manufacturing_proposal.json"]),"R1 incoming1.40-1.60mm")
sources=read("source_ledger.json")
check("primary_source_snapshot_hashes",all(hashlib.sha256((H/s["snapshot"]).read_bytes()).hexdigest()==s["snapshot_sha256"] for s in sources),[s["id"] for s in sources])
base=json.loads((H.parent/"00_basis"/"BASELINE.json").read_text(encoding="utf-8"))
repo=H.parents[2]
check("C1_C6_baseline_files_untouched",all(hashlib.sha256((repo/s["path"]).read_bytes()).hexdigest()==s["sha256"] for s in base["files"]),len(base["files"]))
out={"scope":"R1_CROSS_FILE_BINDING_UNITS_NOTES_AND_COST_ASSUMPTIONS_ONLY","root_master_revision":m["revision"],"root_master_sha256":sha,"checks":checks,"status":"PASS" if all(r["status"]=="PASS" for r in checks) else "FAIL","hot_test_release":False,"actual_fuel_pressure_temperature_or_life_invented":False}
(H/"revision_consistency_checks.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"status":out["status"],"checks":len(checks),"failures":[r["check"] for r in checks if r["status"]=="FAIL"]}))
if out["status"]!="PASS":raise SystemExit(1)
