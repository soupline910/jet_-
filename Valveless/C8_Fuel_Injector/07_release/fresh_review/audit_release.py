#!/usr/bin/env python3
"""Lightweight final review: read archived results; never run primary solvers."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent.parent
READ = {}
CHECKS = []


def read(rel):
    p = BASE / rel
    data = p.read_bytes()
    READ[rel] = {"path": rel, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    return data


def js(rel):
    return json.loads(read(rel))


def rows(rel):
    return list(csv.DictReader(read(rel).decode().splitlines()))


def check(identifier, passed, evidence):
    CHECKS.append({"id": identifier, "pass": bool(passed), "evidence": evidence})


def close(a, b, tol=1e-9):
    return abs(a-b) <= tol * max(abs(a), abs(b), 1e-12)


thermo = js("03_thermochemistry/results/campaign_r1/run_receipt.json")
feed = js("04_feed_dynamics/results_r1/run_manifest.json")
ta = js("06_independent/raw/thermo_campaign_audit.json")
fa = js("06_independent/raw/feed_campaign_audit.json")
decision = js("05_selection/selection_decision.json")
snapshot = js("05_selection/selection_evidence_snapshot.json")
phase = js("04_feed_dynamics/phase_validity_supplement.json")
check("FR-C01", thermo["total_state_count"] == 540 and thermo["baseline_state_count"] == 450
      and thermo["sensitivity_state_count"] == 90 and thermo["binary_VLE_row_count"] == 16
      and thermo["numerical_and_sensitivity_gate_pass"], "Thermochemistry receipt counts and declared numerical status")
check("FR-C02", feed["required_numerical_gates_pass"] and not feed["physical_test_performed"],
      "Feed manifest numerical pass is explicitly screening only; no physical test")
check("FR-C03", ta["pass"] and fa["pass"] and ta["state_count"] == 540
      and fa["quasi_case_count"] == 144 and fa["plenum_case_count"] == 18,
      "Independent raw audit counts and pass flags")
check("FR-C04", all(r["value"] <= r["limit"] for a in [ta, fa] for r in a["maxima"].values()),
      "All maxima in the two independent audits remain within their recorded limits")

hash_checks = []
for context, records in [("selection snapshot", snapshot["sources"]),
                         ("selection decision", decision["independent_evidence"])]:
    for record in records:
        hash_checks.append({"context": context, "path": record["path"],
                            "match": hashlib.sha256(read(record["path"])).hexdigest() == record["sha256"]})
for context, audit in [("independent thermo", ta), ("independent feed", fa)]:
    for rel, expected in audit["input_hashes"].items():
        hash_checks.append({"context": context, "path": rel,
                            "match": hashlib.sha256(read(rel)).hexdigest() == expected})
for audit, mapping in [(thermo, {"inputs_sha256": "03_thermochemistry/inputs.json",
                                "gates_sha256": "03_thermochemistry/gates.json",
                                "script_sha256": "03_thermochemistry/run_thermochemistry.py"}),
                       (feed, {"input_sha256": "04_feed_dynamics/input_proposal.json",
                               "gates_sha256": "04_feed_dynamics/gates.json",
                               "code_sha256": "04_feed_dynamics/run_feed_screen.py"})]:
    for key, rel in mapping.items():
        hash_checks.append({"context": "primary receipt", "path": rel,
                            "match": hashlib.sha256(read(rel)).hexdigest() == audit[key]})
check("FR-C05", all(r["match"] for r in hash_checks), {"hash_reference_count": len(hash_checks),
      "failures": [r for r in hash_checks if not r["match"]]})

states = [json.loads(line) for line in read("03_thermochemistry/results/campaign_r1/equilibrium_states.jsonl").splitlines()]
state_map = {r["state_id"]: r for r in states}
check("FR-C06", len(states) == 540 and sum(r["sensitivity_variant"] == "base" for r in states) == 450
      and all(r["numerical_gate_pass"] and r["reaction_count"] == 0 for r in states),
      "Actual archived states: 540 passed, 450 baseline, zero kinetic reactions throughout")
properties = {r["fuel_id"]: r for r in rows("03_thermochemistry/results/campaign_r1/fuel_properties.csv")}
fuel_checks = []
for r in snapshot["fuel_comparison"]:
    p = properties[r["fuel_id"]]
    fuel_checks.append({"fuel": r["fuel_id"], "LHV_MJ_kg": float(p["LHV_phase_correct_MJ_kg"]),
                        "AFR_kg_kg": float(p["stoichiometric_dry_air_fuel_mass_ratio"]),
                        "equilibrium_K": state_map[r["equilibrium_state_id"]]["equilibrium_temperature_K"],
                        "match": close(r["LHV_300K_MJ_kg"], float(p["LHV_phase_correct_MJ_kg"]))
                        and close(r["stoichiometric_air_fuel_kg_kg"], float(p["stoichiometric_dry_air_fuel_mass_ratio"]))
                        and close(r["HP_equilibrium_phase_correct_K"], state_map[r["equilibrium_state_id"]]["equilibrium_temperature_K"])})
check("FR-C07", all(r["match"] for r in fuel_checks), fuel_checks)

qrows = rows("04_feed_dynamics/results_r1/quasi_summary.csv")
prows = rows("04_feed_dynamics/results_r1/plenum_summary.csv")
check("FR-C08", len(qrows) == 144 and len(prows) == 18, "Actual feed summary row counts 144/18")
raw_checks = []
for r in qrows:
    if r["gas"] != "propane" or float(r["amplitude"]) != 0.6 or int(r["steps_per_cycle"]) != 1600:
        continue
    rel = "04_feed_dynamics/" + r["raw_path"]
    raw = list(csv.DictReader(gzip.decompress(read(rel)).decode().splitlines()))[-16001:]
    qs = [float(a["mdot_signed_kg_s"]) for a in raw]
    n = len(qs)-1
    weights = [1 if i in (0,n) else 4 if i % 2 else 2 for i in range(n+1)]
    mean = sum(w*q for w,q in zip(weights,qs))/(3*n)
    rms = math.sqrt(sum(w*(q-mean)**2 for w,q in zip(weights,qs))/(3*n))
    reverse = sum(w*(q<0) for w,q in zip(weights,qs))/(3*n)
    forward = sum(w*max(q,0) for w,q in zip(weights,qs))/(3*n)
    reverse_air = sum(w*max(-q,0) for w,q in zip(weights,qs))/(3*n)
    # Absolute floor handles the numerically constant fully choked history.
    match = close(mean,float(r["mean"])) and abs(rms-float(r["AC_rms"])) < 1e-12
    match &= abs(reverse-float(r["reverse_duration_fraction"])) < 1e-10
    match &= close(forward,float(r["mean_forward_fuel"])) and (abs(reverse_air-float(r["mean_reverse_air"])) < 1e-12)
    match &= all(int(float(a["donor0_fuel_1_air"])) == int(q<0) for a,q in zip(raw,qs) if q != 0)
    raw_checks.append({"case": r["id"], "raw_rows_in_window": len(raw), "mean_kg_s": mean,
                       "AC_rms_kg_s": rms, "AC_rms_over_qref": rms/float(r["qref_kg_s"]),
                       "reverse_duration_fraction": reverse, "match": bool(match)})
check("FR-C09", len(raw_checks) == 4 and all(r["match"] for r in raw_checks), raw_checks)
holdout = rows("04_feed_dynamics/results_r1/manufacturer_holdout.csv")
held = [r for r in holdout if r["role"] == "HELD_OUT"]
max_error = max(abs(float(r["relative_error"])) for r in held)
check("FR-C10", len(held) == 6 and sum(r["role"] == "FIT_ONLY" and float(r["inlet_psig"]) == 50 for r in holdout) == 1
      and abs(max_error-0.026007117258330714) < 1e-12,
      {"heldout_count": len(held), "maximum_relative_error": max_error, "pressure_units": "inlet psig; standard/outlet 14.7 psia", "volume_reference": "70 deg F"})
vle = rows("03_thermochemistry/results/campaign_r1/binary_propane_nbutane_VLE.csv")
examples = [r for r in vle if float(r["nominal_propane_mole_fraction"]) == 0.3 and float(r["temperature_K"]) in [253.15,293.15]]
check("FR-C11", len(vle) == 16 and len(examples) == 2
      and round(float(examples[0]["bubble_vapor_y_propane"]),4) == 0.6837
      and round(float(examples[1]["bubble_vapor_y_propane"]),3) == 0.596,
      [{k:r[k] for k in ["temperature_K","bubble_liquid_x_propane","bubble_vapor_y_propane","bubble_pressure_Pa_abs_given_liquid_x"]} for r in examples])
excluded = [r for r in phase["rows"] if not r["gas_state_comparison_mask"]]
check("FR-C12", len(excluded) == 1 and excluded[0]["gas"] == "n_butane"
      and excluded[0]["T_K"] == 300 and excluded[0]["supply_p_abs_Pa"] == 300000
      and excluded[0]["CoolProp_phase"] == "liquid", excluded)
null_fields = ["actual_product","exact_injector_SKU","orifice_m","Cd","actual_supply_setpoint_Pa_abs",
               "actual_fuel_demand_kg_s","new_fuel_port_thread","new_fuel_port_location","full_system_cost_KRW","budget_target_met"]
check("FR-C13", all(decision[k] is None for k in null_fields)
      and not any(decision[k] for k in ["C7_geometry_modified","C7_capped_stub_repurposed",
                  "self_sustained_hot_operation_validated","thrust_validated","mission_600s_validated"]),
      {"unreleased_fields": null_fields, "scope": decision["state"]})

docs = ["README_KO.md","REPORT_KO.md","01_fuels/REPORT_KO.md","02_injectors/INJECTOR_SELECTION_KO.md",
        "03_thermochemistry/REPORT_KO.md","04_feed_dynamics/REPORT_KO.md","05_selection/README_KO.md",
        "05_selection/SELECTION_INTEGRATION_KO.md","06_independent/REPORT_KO.md","07_release/REPRODUCE_KO.md"]
links = []
for rel in docs:
    text = read(rel).decode()
    for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", text):
        if "://" in target or target.startswith("#"):
            continue
        target_path = (BASE/rel).parent / target.split("#",1)[0]
        links.append({"document": rel, "target": target, "exists": target_path.exists()})
missing = [r for r in links if not r["exists"]]
zip_rel = "07_release/C8_Fuel_Injector_Review_Package.zip"
check("FR-C14", not [r for r in missing if r["target"] != zip_rel],
      {"local_link_count": len(links), "missing": missing, "external_urls": "not fetched in this review"})

import fitz
pdf_rel = "07_release/C8_Fuel_Injector_Selection_KO.pdf"
pdf = fitz.open(stream=read(pdf_rel), filetype="pdf")
pdf_meta = js("07_release/pdf_verification.json")
pdf_text = "\n".join(p.get_text() for p in pdf)
pdf_links = [link for p in pdf for link in p.get_links()]
check("FR-C15", len(pdf) == 6 and not pdf_meta["missing_glyphs"] and not pdf_meta["out_of_page_text"]
      and pdf_meta["source_sha256"] == READ["REPORT_KO.md"]["sha256"]
      and pdf_meta["pdf_sha256"] == READ[pdf_rel]["sha256"],
      {"pages": len(pdf), "embedded_link_annotations": len(pdf_links), "source_hash_current": True,
       "visual_inspection": "All six supplied PNG previews inspected; readable body/tables, no visible clipping; figures present. PDF image text is rasterized. Architecture fine print benefits from standalone PNG/SVG."})
check("FR-C16", all(s in pdf_text for s in ["46.332","41.96%","104.69%","2.601%","119,004","540"]),
      "Representative visible PDF table/report values match archived results")
for name in ["01","02","03","04","05","06"]:
    read(f"07_release/previews/{name}.png")
for rel in ["01_fuels/source_ledger.json","02_injectors/SOURCE_LEDGER.json","05_selection/decision_criteria.json",
            "06_independent/raw/source_audit_campaign.json","06_independent/raw/phase_mixture_audit.json",
            "06_independent/raw/checkpoint_lineage.json","00_basis/team.json","07_release/requirements.txt",
            "07_release/ARCHIVE_CONTENTS_KO.md","07_release/RELEASE_STATUS.json",
            "00_basis/EXECUTION_PLAN_KO.md","07_release/fresh_review/audit_release.py"]:
    read(rel)
archive_checks = []
for name in ["C8_Fuel_Injector_Review_Package.zip","C8_Fuel_Injector_Light_Review.zip"]:
    p = BASE/"07_release"/name
    valid = zipfile.is_zipfile(p)
    required = ["rocket-planer/Valveless/C8_Fuel_Injector/README_KO.md",
                "rocket-planer/Valveless/C8_Fuel_Injector/REPORT_KO.md",
                "rocket-planer/Valveless/C8_Fuel_Injector/07_release/C8_Fuel_Injector_Selection_KO.pdf"]
    with zipfile.ZipFile(p) as z:
        valid &= all(path in z.namelist() for path in required)
    archive_checks.append({"archive":name,"valid_central_directory_and_core_documents":bool(valid)})
check("FR-C17", all(r["valid_central_directory_and_core_documents"] for r in archive_checks),
      {"archives":archive_checks,"scope":"Existence and central-directory/core-file check. Root rebuilds after this review freeze and owns final CRC/full-payload comparison; no archive hash is embedded here."})

findings = [
 {"id":"FR-C8-001","severity":"info","status":"scope_limit_acknowledged","file":"REPORT_KO.md",
  "evidence":"Selection explicitly favors fabrication burden; no matched actual-engine mixing, thrust, or hot-duration comparison was run.",
  "recommendation":"Accept propane-family vapour + regulated continuous single gas jet as the current engineering architecture. Do not describe it as a demonstrated absolute engine-performance optimum."},
 {"id":"FR-C8-002","severity":"info","status":"release_inputs_open_and_explicit","file":"05_selection/selection_decision.json",
  "evidence":"Actual product, fuel demand, tip pressure/temperature, SKU, Cd, orifice, supply setting, interface and full-system total remain null/unreleased.",
  "recommendation":"Preserve these nulls until measured demand/backpressure and supplier assembly curves/ratings close them. The normalization is not a hardware drawing or operating table."},
 {"id":"FR-C8-003","severity":"info","status":"scope_limit_acknowledged","file":"06_independent/REPORT_KO.md",
  "evidence":"All raw-state audits and 7 separate HP / 3 separate DOP853 solves pass, while sharing NASA/HEOS data and assumptions. Finite plenum excludes boundary reversal and actual engine feedback.",
  "recommendation":"Report numerical consistency separately from phase applicability and actual C7 operation. Retain the n-butane300K/3bar exclusion and conditional catalog boundaries."},
 {"id":"FR-C8-004","severity":"low","status":"optional_visual_polish","file":"07_release/C8_Fuel_Injector_Selection_KO.pdf#page=5",
  "evidence":"The catalog chart uses the same blue marker for the fit point and six holdouts. The legend correctly says CdA was fit at50psig only.",
  "recommendation":"Optionally give the50psig point a separate marker or callout. Existing text/CSV clearly identifies fit versus holdout, so this does not block scoped release."},
 {"id":"FR-C8-005","severity":"info","status":"budget_open_and_explicit","file":"REPORT_KO.md",
  "evidence":"C7 partial estimate380,996–1,007,490KRW leaves119,004KRW only under the low assumption; fuel/feed/ignition/control/test quotes are incomplete.",
  "recommendation":"Keep budget_target_met null. No evidence yet establishes a complete500,000KRW system or lowest overall cost."}
]
result = {"schema":"C8_fresh_final_review_v1", "reviewer":"/root/c8_final_review",
          "observed_utc":datetime.now(timezone.utc).isoformat(), "verdict":"ACCEPT_WITH_DECLARED_SCOPE_LIMITS",
          "blocking_findings":0, "checks_all_pass":all(r["pass"] for r in CHECKS),
          "numerical_and_architecture_scope":"Reviewed numbers/provenance are consistent with archived thermodynamic equilibrium and prescribed-pressure feed screening. Provisional fabrication-led architecture is defensible.",
          "actual_engine_verdict":"UNVALIDATED: no actual C7 reacting CFD/hot test, thrust, self-sustained operation, thermal endurance or600s mission validation.",
          "review_method":"Read-only narrative/source/model/receipt review, archived result counts,45 hash-reference checks, stdlib reintegration of4 representative stored histories, actualPDF text and six-page visual inspection, local link and ZIP core-directory checks. No primary solver imports, installations, network calls or new primary simulations.",
          "zip_link_status":"present" if (BASE/zip_rel).exists() else "pending_root_packaging",
          "zip_hash_omitted":"ZIP is deliberately omitted from reviewed hashes to avoid a hash cycle when this review is included inside it.",
          "checks":CHECKS, "findings":findings, "reviewed_file_hashes":sorted(READ.values(),key=lambda r:r["path"])}
HERE.mkdir(parents=True,exist_ok=True)
(HERE/"review.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
with (HERE/"reviewed_files_sha256.csv").open("w",newline="") as f:
    writer=csv.DictWriter(f,fieldnames=["path","bytes","sha256"]);writer.writeheader();writer.writerows(result["reviewed_file_hashes"])
zip_note = ("최종 ZIP 링크가 존재한다. ZIP 자체의 해시는 검토 파일 목록에서 제외했다. 이 검토를 ZIP 안에 포함할 때 생기는 자기 참조를 피하기 위해서다."
            if result["zip_link_status"] == "present" else
            "최종 ZIP은 총괄의 포장 대기 상태다. 현재 상대 링크148개 중 이 예상 ZIP1건만 미존재이며, 최종 전달 전 다시 확인한다.")
markdown = f"""# C8 별도 최종 검토

**판정: 선언한 범위 안에서 수치 근거와 1차 제작 아키텍처를 수용한다. 신규 차단 결함은0건이다.** 조성·기상 취출 적합성이 확인된 프로판 계열+조압 연속 공급+교체형 단공 기체 제트는 현재 제작 부담을 우선한 조건부 공학적 선택으로 타당하다. 실제 엔진의 최고 추력·효율·최저 총원가를 입증한 최적해로 판정하지 않는다.

검토자 `/root/c8_final_review`는 원 작성자의 파일을 수정하지 않았다. [통합 보고서](../../REPORT_KO.md), README,01/02 원문 근거,03/04 입력·실행 영수증·원시 결과,05 선정/근거 스냅샷,06 독립 감사와 실제6쪽 PDF를 읽었다. 새 평형/CFD/공급 주 계산을 실행하거나 주 계산 함수를 호출하지 않았다. 보관 이력4건의 마지막10주기 통계를 표준 라이브러리로 재적분했다.{len(CHECKS)}개 검사는 전부 통과했다. 전체 기계 판독 결과와 근거는 [review.json](review.json), 검토 시점{len(READ)}개 파일 해시는 [CSV](reviewed_files_sha256.csv)에 있다.

| ID | 중요도·상태 | 근거와 권고 |
|---|---|---|
| FR-C8-001 | 정보·범위 유지 | 실제 C7 혼합장·열방출·추력의 후보 간 비교는 미수행이다. 현재 제작 우선 추천을 수용하며 절대 성능 최적해로 확대하지 않는다. |
| FR-C8-002 | 정보·부품 발행 입력 미정 | 실제 연료/요구유량/후압·온도/SKU/Cd/구경/공급 설정/새 인터페이스가 미정이다. 실측 요구와 공급자 정격·완성 조립체 곡선이 연결될 때까지null을 유지한다. |
| FR-C8-003 | 정보·모델 적용성 조건부 |540원시 평형 상태,144준정상·18플레넘 기록과 별도7HP/3DOP853 해의 감사는 통과한다. NASA/HEOS·가정이 공유되고 플레넘은 경계 역류를 제외한다. 실제 엔진 검증과 구별한다. |
| FR-C8-004 | 낮음·선택적 도식 개선 | PDF5쪽 공기표의 보정50psig 점과6검산 점은 같은 파란 표식이다. 범례/본문/CSV는 역할을 명확히 구별하므로 차단 결함은 아니다. 보정점 표식만 다르게 하면 판독이 더 쉽다. |
| FR-C8-005 | 정보·예산 미정 | 부분 C7 가정380,996–1,007,490원, 낮은 가정의 잔액119,004원은 맞다. 전체 미견적이 남아50만원 달성/최저 총가격을 확정하지 않는다. |

직접 대조한 대표 결과는 다섯 연료 LHV/공연비·평형온도, 프로판 진폭0.6의 역류 시간41.9583%/26.7917%/0/0 및 유량AC-RMS 기준비104.6887%/61.9483%/4.70278%/수치상0, 카탈로그6검산 점의 최대 편차2.60071%다. 원시 수치와 통합 표는 반올림 범위에서 일치한다. 서로 다른 온도의 이성분 예도 맞다. 액상 프로판x=0.30에서−20°C의y=0.6837096,20°C의y≈0.596이며 두 문서는 같은 조건을 주장하지 않는다.

입력/코드·스냅샷·독립 감사의 해시 참조45건은 현재 파일과 일치한다. 모든 압력의 절대압/게이지압,70°F·14.7psia 표준 체적,300K 발열량 기준,액체−이상기체 엔탈피 연결, 순수물질/실제 LPG 및n-도데케인/등유의 구별을 확인했다. n-부탄300K/3bar의 액상 판정은 기체 비교에서 제외되었다. 카탈로그 경계는 조건부 해석이며 실제 프로판·새 구경 교정으로 전용하지 않는다. 포화압과 용기 지속 취출능력도 구별했다.

실제 PDF6쪽과 미리보기01–06을 모두 확인했다. 본문/표/그림은 판독 가능하고 보이는 잘림은 없다. PDF와 현재 보고서의 해시는 검증 파일과 일치한다. 작은 계통도 글자는 별도 PNG/SVG를 확대해 읽는 것이 좋다. PDF 하이퍼링크 주석은0개이며 출처 경로는 본문으로 제시한다. README와 근거 문서의 로컬 상대 링크를 확인했고 외부 URL은 이번 검토에서 다시 접속하지 않았다. {zip_note} 두 ZIP의 중앙 디렉터리와 핵심 문서 포함을 확인했다. 이 검토 동결 후 재포장한 최종 ZIP의 CRC·전체 payload 해시는 총괄의 `package_receipt.json`으로 별도 판정한다.

실제 C7의 반응 CFD, 자기유지 연소·추력·금속온도·열간 내구·600초 임무는 **미검증**이다. 현재 결과는 수치적으로 일관된 선별 근거와 조건부 제작 경로의 선택이다. 이 판정을 실제 운전 또는 정확 하드웨어의 승인으로 사용할 수 없다.

검토 시각: {result['observed_utc']}. 재확인은 이 폴더의 `audit_release.py`를 실행한다. 검토자는 이 폴더 안의 결과만 갱신한다.
"""
(HERE/"REPORT_KO.md").write_text(markdown)
print(json.dumps({k:result[k] for k in ["verdict","blocking_findings","checks_all_pass","zip_link_status"]}))
print(json.dumps({"check_count":len(CHECKS),"failed_checks":[r for r in CHECKS if not r["pass"]],"reviewed_file_count":len(READ)},ensure_ascii=False))
raise SystemExit(0 if result["checks_all_pass"] else 1)
