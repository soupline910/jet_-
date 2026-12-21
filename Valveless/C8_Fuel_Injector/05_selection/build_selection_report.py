#!/usr/bin/env python3
"""Connect actual C8 screening outputs to a qualitative engineering selection.

No solver is run here. No weighted score, invented part price, or operating
setpoint is created. Read-only inputs and selected rows are hashed for review.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
C8 = HERE.parent
THERMO = C8 / "03_thermochemistry/results/campaign_r1"
FEED = C8 / "04_feed_dynamics/results_r1"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(p: Path):
    return json.loads(p.read_text())


def rows(p: Path):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_json(name: str, data: object) -> None:
    (HERE / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--independent-evidence", action="append", default=[], help="Paths of completed independent reviews, relative to C8 or absolute")
    ap.add_argument("--independent-status", choices=["pending", "passed", "qualified"], default="pending")
    args = ap.parse_args()
    if args.independent_status != "pending" and not args.independent_evidence:
        raise SystemExit("A completed independent status requires actual evidence files")
    tr = load(THERMO / "run_receipt.json")
    fr = load(FEED / "run_manifest.json")
    if not (tr["numerical_and_sensitivity_gate_pass"] and fr["required_numerical_gates_pass"]):
        raise SystemExit("Read actual completed author checks before writing selection")
    criteria = load(HERE / "decision_criteria.json")
    fuel_sources = load(C8 / "01_fuels/source_ledger.json")
    injector_sources = load(C8 / "02_injectors/SOURCE_LEDGER.json")
    props = rows(THERMO / "fuel_properties.csv")
    eq = rows(THERMO / "equilibrium_summary.csv")
    heat = rows(THERMO / "heating_vaporization.csv")
    vapour = rows(C8 / "01_fuels/vapor_pressure_reference.csv")
    quasi = rows(FEED / "quasi_summary.csv")
    vle = rows(THERMO / "binary_propane_nbutane_VLE.csv")
    analytic = load(FEED / "analytic_checks.json")
    comparisons = []
    labels = {"propane": "프로판 기체", "n_butane": "순수 n-부탄 기체", "ethanol": "순수 에탄올 액체", "n_dodecane": "n-도데케인 액체 대리물", "methane": "메탄 기체(보조 비교)"}
    for p in props:
        f = p["fuel_id"]
        ref = next(r for r in eq if r["fuel_id"] == f and r["phi"] == "1.0" and r["air_temperature_K"] == "300.0" and r["pressure_Pa"] == "100000.0" and r["basis_variant"] == "phase_correct" and r["sensitivity_variant"] == "base")
        gas_ref = next(r for r in eq if r["fuel_id"] == f and r["phi"] == "1.0" and r["air_temperature_K"] == "300.0" and r["pressure_Pa"] == "100000.0" and r["basis_variant"] == "all_gas_ideal" and r["sensitivity_variant"] == "base")
        comparisons.append({"fuel_id": f, "label_ko": labels[f], "initial_phase": p["selected_initial_phase"], "LHV_300K_MJ_kg": float(p["LHV_phase_correct_MJ_kg"]), "stoichiometric_air_fuel_kg_kg": float(p["stoichiometric_dry_air_fuel_mass_ratio"]), "LHV_per_stoichiometric_air_MJ_kg_air": float(p["LHV_phase_correct_MJ_kg"]) / float(p["stoichiometric_dry_air_fuel_mass_ratio"]), "HP_equilibrium_phase_correct_K": float(ref["equilibrium_temperature_K"]), "HP_equilibrium_all_gas_ideal_K": float(gas_ref["equilibrium_temperature_K"]), "phase_bridge_J_kg": float(p["fuel_phase_bridge_J_kg"]), "equilibrium_state_id": ref["state_id"]})
    qsel = [r for r in quasi if r["gas"] == "propane" and r["steps_per_cycle"] == "1600" and r["amplitude"] == "0.6"]
    vle_example = next(r for r in vle if r["nominal_propane_mole_fraction"] == "0.3" and r["temperature_K"] == "253.15")
    heat_example = [r for r in heat if r["ambient_temperature_K"] == "293.15" and r["fuel_id"] in {"ethanol", "n_dodecane"}]
    review_evidence = []
    for raw in args.independent_evidence:
        p = Path(raw)
        if not p.is_absolute():
            p = C8 / p
        evidence_data = load(p) if p.suffix == ".json" else None
        actual_pass = evidence_data.get("pass") if isinstance(evidence_data, dict) else None
        if args.independent_status == "passed" and actual_pass is not True:
            raise SystemExit(f"Independent review did not explicitly pass: {p}")
        review_evidence.append({"path": str(p.relative_to(C8)), "sha256": sha(p), "explicit_pass": actual_pass})
    source_files = [THERMO / n for n in ["run_receipt.json", "fuel_properties.csv", "equilibrium_summary.csv", "heating_vaporization.csv", "binary_propane_nbutane_VLE.csv", "saturation_properties.csv", "property_checks.json"]]
    source_files += [FEED / n for n in ["run_manifest.json", "quasi_summary.csv", "analytic_checks.json", "manufacturer_holdout.csv", "plenum_summary.csv", "plenum_refinement.csv", "quasi_refinement.csv"]]
    source_files += [C8 / "04_feed_dynamics/conditional_normalized_sizing.csv"]
    source_files += [C8 / "01_fuels/source_ledger.json", C8 / "01_fuels/vapor_pressure_reference.csv", C8 / "02_injectors/SOURCE_LEDGER.json", C8 / "02_injectors/procurement_spec.json", HERE / "decision_criteria.json", HERE / "selection_inputs.json"]
    write_json("selection_evidence_snapshot.json", {
        "created_utc": datetime.now(timezone.utc).isoformat(), "criteria_frozen_utc": criteria["frozen_utc"],
        "selection_written_after_actual_run_completions": {"thermo": tr["completed_utc"], "feed": fr["utc"]},
        "author_checks": {"thermo": tr["numerical_and_sensitivity_gate_pass"], "feed": fr["required_numerical_gates_pass"]},
        "independent_review_status": args.independent_status, "independent_evidence": review_evidence,
        "sources": [{"path": str(p.relative_to(C8)), "sha256": sha(p)} for p in source_files],
        "fuel_comparison": comparisons, "propane_quasi_selected_raw_rows": qsel,
        "hypothetical_binary_VLE_example": vle_example, "liquid_heating_examples": heat_example,
        "run_physical_test": False, "operating_point_is_measured_C7": False,
    })
    with (HERE / "thermodynamic_comparison.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=comparisons[0].keys()); w.writeheader(); w.writerows(comparisons)
    candidate_rows = [
        {"candidate": "조성이 확인된 프로판 기상 + 인증 조압 공급 + 교체형 연속 단일 제트", "fabrication_basis": "연료의 챔버 내 액적 분무/기화, 펌프, 보조공기, 전자 위상제어가 없는 초기 기준 계통", "supply_performance_basis": "순수물질의 저온 증기압 여유와 signed 기체 공급 계산이 개발 경로를 지지; 용기 기화/조압/혼합은 실측 확인", "cost_basis": "전체 계통 견적 null; 최저가라는 증거 없음", "decision": "현재 제약의 1차 개발 아키텍처로 선정", "can_reverse_choice_if": "실제 용기/조성/조압·후압/온도·혼합 또는 전체 견적이 요구범위를 못 맞춤"},
        {"candidate": "부탄 또는 혼합 LPG 기상 + 조압 기체 제트", "fabrication_basis": "기체 제트의 기본 기능 부담은 유사; 실제 제품/용기 접속은 별도 확인", "supply_performance_basis": "순수 n-부탄 저온 공급 여유가 작고 혼합 조성/취출상 조성이 다름; 가정 이성분 VLE로 상용품 대체 불가", "cost_basis": "국내 실제 연료·용기·계통 원가 미검증", "decision": "실제 조성과 최저온도 연속 인출능력 자료가 맞을 때 대안", "can_reverse_choice_if": "더 유리한 검증 공급·가격과 동등 이상 실제 임무 성능 확보"},
        {"candidate": "에탄올 액체 + 압력식 분무", "fabrication_basis": "연료 적합 탱크/펌프/압력 제한·실제 액체 분무 교정/열관리 추가", "supply_performance_basis": "상 일관 액체 열량·기화 부하는 계산; 입경/벽 젖음/혼합/시동 미검증; kerosene 전용 노즐의 전용 근거 없음", "cost_basis": "연료·펌프·호환 분무기·전체 전원/계측 가격 null", "decision": "상용 에탄올 적합 분무계와 실제 시험 근거 확보 후 비교", "can_reverse_choice_if": "허용 비용·제작 부담에서 더 나은 실제 시동/혼합/추력/임무 성능 확인"},
        {"candidate": "등유 계열 액체 + 압력식 분무", "fabrication_basis": "실제 등유용 상용 노즐 가족은 존재; 펌프/필터/압력 제한·분무/열관리 필요", "supply_performance_basis": "n-도데케인은 단일성분 열역학 대리물; 실제 증류/점도/입경/벽 젖음과 응답을 대표하지 않음", "cost_basis": "실제 연료와 전체 펌프/분무계 원가 미검증", "decision": "충분한 분무/열관리 자료가 있는 후속 액체 대안", "can_reverse_choice_if": "실제 연료·노즐 조합이 허용 비용에서 더 나은 임무 성능을 입증"},
    ]
    write_json("candidate_comparison.json", {"method": "qualitative predeclared priorities; no weighted score", "rows": candidate_rows})
    with (HERE / "candidate_comparison.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w=csv.DictWriter(f,fieldnames=candidate_rows[0].keys()); w.writeheader(); w.writerows(candidate_rows)

    decision = {
        "schema": "C8_fuel_injector_engineering_selection_v1", "created_utc": datetime.now(timezone.utc).isoformat(),
        "state": "ENGINEERING_ARCHITECTURE_SELECTED_PART_RELEASE_CONDITIONAL",
        "fuel_choice": "composition-verified propane, vapour withdrawal",
        "reference_calculation_fuel": "pure C3H8; actual domestic product composition not yet certified",
        "injector_architecture": "replaceable continuous single gas jet; supplier-qualified pressure-containing train",
        "source_architecture": "approved vapour-draw cylinder/source; LPG-vapour regulation; manual isolation; de-energized-closed shutoff; filter; rated line/fittings; calibrated consumption; applicable reverse-flow/flame provisions",
        "rationale": "Fabrication-first engineering choice supported by actual thermodynamic/phase/feed screening and primary sources; no demonstrated engine-performance or cash-cost optimum",
        "engine_mass_is_objective": False, "weighted_score_used": False,
        "criteria_file": "decision_criteria.json", "evidence_snapshot": "selection_evidence_snapshot.json",
        "author_numerical_gates_pass": True, "independent_review_status": args.independent_status, "independent_evidence": review_evidence,
        "actual_product": None, "exact_injector_SKU": None, "orifice_m": None, "Cd": None,
        "actual_supply_setpoint_Pa_abs": None, "actual_fuel_demand_kg_s": None,
        "new_fuel_port_thread": None, "new_fuel_port_location": None,
        "full_system_cost_KRW": None, "budget_target_met": None,
        "C7_geometry_modified": False, "C7_capped_stub_repurposed": False,
        "self_sustained_hot_operation_validated": False, "thrust_validated": False, "mission_600s_validated": False,
        "reversal_conditions": criteria["reversal_conditions"],
    }
    write_json("selection_decision.json", decision)

    def ref(path: str, locator: str) -> dict:
        p = C8 / path
        return {"path": path, "sha256": sha(p), "locator": locator}

    fidx = {s["id"]: s for s in fuel_sources["sources"]}
    iidx = {s["source_id"]: s for s in injector_sources["sources"]}
    claims = [
        {"id":"SC01", "claim":"엔진 질량 최적화 제외; 제작/성능 및 약500000원 선호; 실제 요구추력/소비량 미정", "type":"user_and_C7_requirement", "evidence":[ref("05_selection/selection_inputs.json","user_priority; budget; actual_operating_inputs; C7-M/C7-L")], "limitation":"속도/기간은 목표이며 실제 카트 하중/추력/소비량 측정값 아님"},
        {"id":"SC02", "claim":"기상 프로판+교체형 연속 단일 제트를 현재 1차 개발 아키텍처로 선택", "type":"engineering_judgment", "evidence":[ref("05_selection/decision_criteria.json","P1–P4 and reversal_conditions"),ref("05_selection/candidate_comparison.json","all four candidates")], "limitation":"실험으로 증명된 추력·효율·수명·최저원가 최적 아님"},
        {"id":"SC03", "claim":"기준300K에서 상 일관 LHV/AFR와 화학양론 공기당 열량을 비교; 열량/평형온도로 단독 순위화하지 않음", "type":"calculated_thermodynamic_screen", "evidence":[ref("03_thermochemistry/results/campaign_r1/fuel_properties.csv","all five fuel_id rows; LHV_phase_correct_MJ_kg; stoichiometric_dry_air_fuel_mass_ratio"),ref("05_selection/thermodynamic_comparison.csv","LHV_per_stoichiometric_air_MJ_kg_air")], "limitation":"간략 O2:N2=1:3.76 공기; 실제 공기량/연소효율/추력 미계산"},
        {"id":"SC04", "claim":"상 일관 액체 초기 상태는 all-gas 초기화와 다름; 액체 공급의 기화/분무 변수는 남음", "type":"calculated_phase_screen", "evidence":[ref("03_thermochemistry/results/campaign_r1/equilibrium_summary.csv","fuel=ethanol/n_dodecane, phi=1, Ta=300K,P=100000Pa,base,phase_correct vs all_gas_ideal"),ref("03_thermochemistry/results/campaign_r1/heating_vaporization.csv","Ta=293.15K, ethanol/n_dodecane total_heating_vaporization_J_kg")], "limitation":"대기압 bulk 액체→포화증기의 에너지 장부; 실제 액적 증발시간/금속온도 아님; 기화에너지를 LHV에서 두 번 공제하지 않음"},
        {"id":"SC05", "claim":"순수 프로판은 순수 n-부탄보다 비교 저온에서 평형 증기압 여유가 큼", "type":"primary_property_and_calculation", "external_sources":[{"id":x,"url":fidx[x]["url"],"locator":fidx[x]["source_location"]} for x in ["F01","F02"]], "evidence":[ref("01_fuels/vapor_pressure_reference.csv","T_C=-10/0/20 rows, valid_source_fit=True")], "limitation":"실제 상용 LPG 조성·용기 냉각/잔량·연속 인출능력·조압 설정 아님"},
        {"id":"SC06", "claim":"국내 부탄 제품은 순수 n-부탄과 다를 수 있고, 액상/기상 조성도 다름", "type":"primary_supplier_and_hypothetical_VLE", "external_sources":[{"id":x,"url":fidx[x].get("url",fidx[x].get("urls")),"locator":fidx[x]["source_location"]} for x in ["F07","F08"]], "evidence":[ref("01_fuels/source_ledger.json","F07 section3 excerpt; F08 mixture-identity excerpt"),ref("03_thermochemistry/results/campaign_r1/binary_propane_nbutane_VLE.csv","nominal_propane_mole_fraction=0.3,T=253.15K")], "limitation":"가정 이성분 VLE는 실제 로트·시간별 취출 조성·iso-butane/pentane 포함 모델 아님"},
        {"id":"SC07", "claim":"기상 취출도 용기 내부 기화열·외기 열공급·젖은 면적·잔량의 영향을 받음", "type":"primary_manufacturer", "external_sources":[{"id":"F06","url":fidx["F06"]["url"],"locator":"printed p5; p7 cylinder table"}], "evidence":[ref("01_fuels/sources/rego_manual_v1.md","Propane Storage Vessels and 100 LB. Cylinders")], "limitation":"US 예시를 실제 한국 용기나600초 인출량으로 축소 대입하지 않음"},
        {"id":"SC08", "claim":"맥동 후압에서 공급/후압 상대관계가 역류·choke·유량변동을 바꿈", "type":"actual_signed_feed_screen", "evidence":[ref("04_feed_dynamics/results_r1/quasi_summary.csv","gas=propane,amplitude=0.6,steps_per_cycle=1600,supply_p_over_pref=1.15/1.4/2/3")], "limitation":"가정 압력비/정규화면적; 상류 저장 없는 모델; 역방향 donor는600K 비반응 건조공기 대리물; C7 압력/유량 아님"},
        {"id":"SC09", "claim":"같은 총CdA와 국소 상태를 강제로 같게 둔1공/4공의 공급량은 동등; 혼합 우열은 미판정", "type":"actual_model_consistency_check", "evidence":[ref("04_feed_dynamics/results_r1/analytic_checks.json","details.ports_error_max=0")], "limitation":"실제 다공 분배압력/Cd/열/위치/막힘/혼합이 같다는 증거 아님"},
        {"id":"SC10", "claim":"공개 공기표의1점 적합 후 별도6점 최대상대편차 약2.601%", "type":"conditional_manufacturer_curve_benchmark", "external_sources":[{"id":"I01","url":iidx["I01"]["url"],"locator":"Air Flow Notes; Flow Data Status; SLPM table"}], "evidence":[ref("04_feed_dynamics/results_r1/manufacturer_holdout.csv","50psig FIT_ONLY,6otherpoints HELD_OUT"),ref("04_feed_dynamics/results_r1/analytic_checks.json","manufacturer_benchmark")], "limitation":"generic air catalog; 실품/프로판/다른구멍/열간동특성 검증 아님; 논란14.7psig rotameter문장 제외"},
        {"id":"SC11", "claim":"액체 압력분무/공기보조/펄스 기체 제품은 존재하지만 조건·추가 계통 부담이 있음", "type":"primary_manufacturer_comparison", "external_sources":[{"id":x,"url":iidx[x]["url"],"locator":iidx[x]["locations"]} for x in ["I05","I06","I07","I08","I09","I10"]], "evidence":[ref("02_injectors/candidate_comparison.json","G3/L1/L2"),ref("02_injectors/INJECTOR_SELECTION_KO.md","1차 제조사 후보와 사양 경계")], "limitation":"압력기준/시험유체/기준체적/온도/연료적합의 미확정 항목 유지; 에탄올에 등유노즐 전용 보증 없음"},
        {"id":"SC12", "claim":"완성계50만원 충족 미확정; 정확 SKU/orifice/setting 미정; P007/P008 보존", "type":"integration_acceptance_state", "evidence":[ref("05_selection/selection_inputs.json","budget; C7_physical_baseline.service_interface"),ref("05_selection/procurement_acceptance_matrix.json","22rows, all exact SKU/orifice/unit_price null"),ref("05_selection/C7_RETROFIT_CHANGE_PLAN_KO.md","기존 형상의 유지")], "limitation":"부분 본체 계획가정을 실견적/완성계 가격으로 바꾸지 않음; 새 운전형상 개정 필요"},
    ]
    write_json("source_to_claim_map.json", {"schema":"C8_selection_claim_evidence_map_v1", "created_utc":datetime.now(timezone.utc).isoformat(), "claims":claims, "independent_review_status":args.independent_status, "independent_evidence":review_evidence})

    thermo_table = "\n".join(f"| {r['label_ko']} | {r['LHV_300K_MJ_kg']:.3f} | {r['stoichiometric_air_fuel_kg_kg']:.3f} | {r['LHV_per_stoichiometric_air_MJ_kg_air']:.3f} | {r['HP_equilibrium_phase_correct_K']:.1f} |" for r in comparisons)
    q_table = "\n".join(f"| {float(r['supply_p_over_pref']):g} | {100*float(r['reverse_duration_fraction']):.2f}% | {100*float(r['choked_duration_fraction']):.2f}% | {100*float(r['flow_AC_rms_over_qref']):.2f}% |" for r in qsel)
    status = {"pending":"독립 검산은 진행 중이다. 이 개정은 작업자 수치 검사와 실제 원시 출력을 연결한 선정이며 독립 판정 완료를 주장하지 않는다.", "passed":"독립 검산의 해당 범위도 통과했다. 실제 판정 범위와 원시 비교는 아래의 독립 검산 자료를 따른다.", "qualified":"독립 검산을 반영했다. 통과한 범위와 남은 제한은 아래의 독립 검산 자료를 따른다."}[args.independent_status]
    links = "\n".join(f"- [{e['path']}](../{e['path']})" for e in review_evidence) if review_evidence else "- 독립 검산 최종 파일 연결 대기."
    report = f'''# C8 연료·분사기 통합 선정

**현재 C7의 1차 개발 연료는 조성이 확인된 프로판의 기상 취출, 분사 방식은 상용 인증 조압 공급과 연결한 교체형 연속 단일 기체 제트로 선정한다.** 액적 분무·펌프·보조공기·전자 위상제어의 추가 변수를 줄여 제작과 공급 특성 확인을 먼저 닫는 공학적 선택이다. 실제 계산과1차 자료가 이 경로를 지지하지만, 최고 추력/효율·600초 유지·최저 원가가 실험으로 증명된 최적이라는 결론은 아니다. 정확 연료 제품/배치·분사기 SKU·구멍·공급 설정은 아래 조건에 연결해 미정으로 남긴다.

선정 기준은 **{criteria['frozen_utc']}**에 결과 열람 전에 고정했다. [사전 기준](DECISION_CRITERIA_KO.md)은 제작성→실제 공급 가능성→상 일관 물성과 공급 계산→전체 추가 지출을 방향 비교하며 임의 가중 점수를 사용하지 않는다. 엔진 질량은 선정 목표에서 제외한다. 실제 완성 카트의 관성/주행 하중을 무시하는 뜻은 아니다.

![프로판 기상 공급과 새 운전 인터페이스의 기능 구성](architecture_KO.png)

[확대 가능한 한국어 SVG](architecture_KO.svg) · [영문 SVG](architecture.svg) · [기계 판독 선정 상태](selection_decision.json)

## 선택을 지지한 실제 결과

열역학 캠페인은 **450개 기본 상태+90개 민감도 상태**와16행 가정 이성분 VLE를 실제 실행했고 작업자 사전 수치 검사를 통과했다. 공급 캠페인도 signed 압축성 유량·시간간격 세분·유한 저장량의 질량/에너지·주기 창 검사를 실행했다. {status}

초기 pilot의 solver 초기화 실패와 진단·수정은 [열역학 기록](../03_thermochemistry/REPORT_KO.md)과 원시 로그에 보존했다. 이후 통과한 캠페인으로 실패 기록을 대체하지 않는다.

{links}

### 연료 열량과 공기 요구량

기준온도는 **300K**이며298.15K 표준값으로 표기하지 않는다. 프로판/n-부탄/메탄은 이상 기체, 에탄올/n-도데케인은 액체 초기상이다. 공기는 O₂:N₂=1:3.76의 간략 건조 공기다. 마지막 온도 열은 연료/공기300K, φ=1,100000Pa의 균질 단열 정압 평형이며 실제 C7 운전점이 아니다.

| 계산 기준물질/초기상 | LHV MJ/kg연료 | 화학양론 공기/연료 kg/kg | LHV/화학양론공기 MJ/kg공기 | 대표 평형온도 K |
|---|---:|---:|---:|---:|
{thermo_table}

연료 질량당 열량은 다르지만 동일 정의의 화학양론 공기당 열량은 주 비교4종에서 약2.957~2.998MJ/kg공기로 가깝다. 따라서 “LHV가 높다” 또는 “평형온도가 가장 높다”만으로 추력/효율 우열을 만들지 않는다. 실제 신선 공기량·혼합·열방출 위상·손실·양 개구의 재흡입/배출이 빠져 있다. 메탄도 질량당 열량 때문에 자동 채택하지 않으며 실제 저장/공급 기반이 미확인이다.

액체 상태를 이상 기체로 잘못 초기화하면 대표 에탄올 평형온도는2236.7K에서 상 일관2195.3K로, n-도데케인은2277.2K에서2267.3K로 달라진다. 별도의20°C·1atm bulk 액체→정상 비등점 포화증기 에너지 장부는 에탄올 약**1.004MJ/kg**, n-도데케인 약**0.760MJ/kg**이다. 이 수치는 액적 증발시간·필요 실제 예열기 출력이나 금속온도가 아니다. 상 보정한 LHV에서 같은 기화에너지를 다시 빼지 않는다.

기상 프로판을 쓰면 엔진에 들어간 액적의 분무·증발 단계는 줄지만 **용기 내부의 기화열/냉각은 남는다**. RegO1차 매뉴얼의 젖은 면적·외기온도·잔량에 따른 기화능력 제한을 실제 선택 용기의 자료로 확인해야 한다 [SC07].

### 저온 기상 공급과 혼합 LPG

NIST의 유효 온도구간 Antoine 식을 재대입한 **순수물질** 비교에서 −10°C 프로판은3.557bar_abs, n-부탄은0.696bar_abs다.0°C에는 각각4.887/1.045bar_abs다. 이 차이는 초기 기상 공급 후보를 프로판 쪽으로 정하는 근거다. 포화압은 조압기 출구 설정이나 연속 인출능력의 보증이 아니다 [SC05].

국내 공식 SDS는 상용 부탄에 n/iso 이성질체·프로판 등이 포함될 수 있음을 보여 준다. SK Gas 부탄제품의 계절 mol% 범위를 특정 부탄캔이나 국내 상업용 프로판 순도로 이전하지 않는다. **이번 근거에는 국내 프로판의90%/95% 같은 보증 순도 기준, 실제 로트 조성/가격이 없다.**

실제 계산한 가정 프로판/n-부탄 이성분 예에서 액상 프로판30mol%,−20°C의 bubble압은1.029bar_abs이고 공존 기상은 프로판68.37mol%였다. 이는 액상/기상 조성이 같지 않을 수 있다는 설명이며 실제 판매 등급·기화능력·시간별 취출 조성의 예측이 아니다. 이성질체/펜탄을 생략한16행 평형 계산을 상용품 규격으로 쓰지 않는다 [SC06].

### 맥동 후압과 분사 방식

다음은 공급 모델에서 `p_tip/p_ref=1+0.6sin(2πft)`를 **가정**한 프로판 예다.1600step/주기의 원시 결과를 전사했으며 비교 입력의 압력비·정규화 CdA·50/100/200Hz는 실제 C7 측정값이나 공급 설정이 아니다.

| 가정 p_supply/p_ref | 역류 시간 비율 | choke 시간 비율 | 유량 AC-RMS/같은 공급의 일정후압 유량 |
|---:|---:|---:|---:|
{q_table}

상류가 후압을 충분히 이기지 못하면 연료 공급이 끊기거나 역방향 donor가 들어오는 구간이 생겼다. 역류를0으로 잘라 일정유량으로 만들지 않았고 정방향 연료와 역방향600K 건조공기 대리 질량을 따로 기록했다. 충분한 차압에서 choke가 후압 민감도를 낮추는 경향은 있지만, 이 표로 높은 공급압을 지정하거나 실제 조압기·체크밸브·화염방지 기능을 승인하지 않는다. 실제 압력범위·열노출·용기/조압기의 응답을 먼저 맞춰야 한다.

이 보고서는 실제 구멍이나 추천 CdA를 산정하지 않는다. 공급 결과의 조건부 정규화 면적을 볼 때는 [상·역류 판정을 반영한 표](../04_feed_dynamics/conditional_normalized_sizing.csv)를 따른다. 예컨대 n-부탄300K·3bar는 단상 기체 적용 범위 밖이라 사용 가능한 기체 제트 규격으로 채택하지 않았고, 역류하는 경우에도 면적을 추천하지 않는다.

같은 총CdA와 같은 국소 상태를 부여한1공/4공 계산 차이는0이었다. 이는 모형의 대수적 일관성이며 **다공화의 분포/혼합/추력 개선 증거는 아니다**. 현재는 교체형 단일 제트로 교정·교체·열관리를 단순화하고, 실제 혼합 한계가 관측되면 다공화를 비교한다. 펄스 인젝터는 실제 지연/유량/duty/열/호스 저장량과 열방출 위상을 먼저 확인할 추가 제어 대상이라 초기안에서 후순위다.

유한 플레넘 계산은 순수 프로판·양방향 경계역전이 없는 제한된 조건에서 질량/에너지와 시간간격을 검증했다. 조압기 응답·배관 관성/파동·열전달·공기 역류 뒤 조성 변화를 모델링하지 않았다. 저장이 없는 준정상 모형의 주파수 불변성은 모형 가정의 결과이며 실제 주파수별 공급능력 증거가 아니다.

공개 generic 공기표는50psig 한 점으로 유효CdA를 맞춘 뒤 나머지6점을 별도 비교해 최대상대편차**2.601%**였다. 공기 압축성 모형의 조건부 비교 근거이며 실품 프로판 교정, 다른 구멍의 Cd 또는 열간 맥동 운전의 보증으로 이전하지 않는다. 원문에서 충돌하는 rotameter14.7psig 문장은 제외했고 제품의14.7psia·70°F 기준을 명시했다 [SC10].

## 네 가지 연료계의 현재 판정

| 후보 | 제작/공급에서 추가로 닫을 항목 | 현재 판단 |
|---|---|---|
| **프로판 기상+조압+교체형 연속 단일 제트** | 인증 공급원/실제 조성·기화능력·조압/차단·정격 라인·제트 교정·혼합/열 영향 | **1차 개발 연료·아키텍처로 선정**. 액체 분무·펌프·보조공기·전자 위상제어 변수를 줄이는 경로 |
| 부탄/혼합 LPG 기상 | 실제 제품의 상/조성·최저온도·잔량별 기화/인출·접속·후압 대응 | 충분한 공급 증거와 유리한 전체 견적이 있을 때 대안. 순수 n-부탄 계산으로 국내 캔을 승인하지 않음 |
| 에탄올 압력식 분무 | 연료 적합 탱크/펌프/압력제한·분무 입경/벽 젖음/기화·수분/변성제·실 적합 | 현재 추가 제작/교정 부담이 큼. 등유용 상용 노즐의 에탄올 전용 근거 없음. 실품/분무 자료가 있을 때 재비교 |
| 등유 계열 압력식 분무 | 실제 연료 증류/점도·탱크/펌프·분무/팁 열관리·드리블/공급진동 | 실제 등유용 상용 제품군은 확인. n-도데케인은 열역학 대리물이며 실제 등유 분무/시동을 검증하지 않음 |

Danfoss EH/ES 등유 노즐은7bar와8bar의 서로 다른 점도/밀도 시험 기준을 가진다. 최저 카탈로그 정격이 안정 최소 유량이라는 뜻은 아니다. Delavan 공기보조 분무는 공기원·조압·계량·전원 및 챔버 후압과 연료 흡상의 결합을 추가 확인해야 한다. 압력/분무각/명목유량만으로 입경·벽 젖음·혼합을 닫을 수 없다 [SC11]. 이 비교는 검증된 전체 가격순위가 아니다.

## 예산과 실제 부품의 확정 경계

C7의 **부분 본체/기본 상온 지그·검사·배송 계획가정은380,996~1,007,490원**이며 실견적이 아니다. 낮은 가정 뒤50만원까지119,004원만 남고 높은 가정은 이미507,490원 초과다. 여기에 연료/용기·조압/차단/필터/호스/계량·실제 제트·점화/전원/제어·운전 지지/카트·계측/교정/추력대·장소/재작업이 미견적이다. 완성계50만원 충족과 프로판의 최저 원가를 판정할 수 없다.

| 이번에 결정한 것 | 실제 자료와 연결해 남긴 값 |
|---|---|
| 연료 계열/취출상, 조압 연속 기체 공급, 교체형 단일 제트라는 기능 경로 | 실제 연료 제품/조성/용기, 조압기/차단/호스·제트 모델, 정확 구멍/Cd, 목표유량·공급압·팁 후압/온도 |
| 공급원부터 시험장비까지의 전체 조달 범위와 수락 증거 | 실제 단가/재고·부가세/배송/최소주문·보유/대여·중복 없는 총액 |
| C7 기준 보존과 별도 새 운전 인터페이스 변경 계획 | 새 제트/점화 보스·나사/실·위치/침입량·열/기밀·변경 도면과 검사 |

[22행 조달 수락 행렬](procurement_acceptance_matrix.csv)과 [전체 지출 설명](PROCUREMENT_ACCEPTANCE_KO.md)은 정확 SKU·오리피스·설정·가격을 `null`로 보존한다. 미확인 비용/장비를0원으로 합산하지 않는다. 초기 비용 확인은 본체/U벤딩의 실견적, 묶음 연료계 포함 범위, 계측/추력대의 실제 보유·대여 증빙부터 연결한다.

## C7 적용과 추천을 바꿀 조건

[C7 변경 계획](C7_RETROFIT_CHANGE_PLAN_KO.md)은 P001~P006 주유로 기준과 **P007/P008 냉간 밀봉 스텁을 보존**한다. 기존 캡을 제거하거나 ID3 내강을 분사 구멍/연료관으로 전용하지 않는다. 별도 운전용 제트·점화·계측 인터페이스는 실제 부품 도면과 열/유동/구조 심사 후 새 개정으로 발행하며 현재 C7 물리 파일을 변경하지 않았다.

실제 조성/용기/조압기가 요구범위를 공급하지 못하거나, 측정한 C7 유량·후압·열/혼합이 연속 제트의 적합 범위를 벗어나거나, 액체/다공/위상제어 계통이 허용 전체 비용과 제작 부담에서 더 나은 시동·추력·600초 성능을 입증하면 추천을 바꾼다. 반전 조건은 결과 전에 기록했다. 이번 선택으로 실제 자율 연소·추력·600초 임무나 고온 수명 통과를 선언하지 않는다.

정확 부품의 다음 연결은 실제 수요·상류/팁 후압·온도 계측→공급자 정격/기화능력/곡선·접속 확인→최종 조립체의 유량·차단·열 교정→별도 새 인터페이스 도면→실제 엔진 성능 검증이다.30kg·15m/s·600초 목표만으로 연료유량이나 요구추력을 임의 지정하지 않는다.

## 근거와 재현

[source_to_claim_map.json](source_to_claim_map.json)은12개 핵심 주장에 원문 ID/URL/위치 또는 실제 결과행/해시와 한계를 붙인다. [selection_evidence_snapshot.json](selection_evidence_snapshot.json)은 전사한 대표 원시행과 입력 파일 해시를 보존한다.1차 연료 원장은[01](../01_fuels/source_ledger.json), 제조사 원장은[02](../02_injectors/SOURCE_LEDGER.json), 실제 계산과 원시 출력은[열역학](../03_thermochemistry/results/campaign_r1/run_receipt.json)과[공급](../04_feed_dynamics/results_r1/run_manifest.json)에서 확인한다. 과거 C5/C6 값은 실제 C7 연료 측정값으로 재분류하지 않았다.

재생성은 `python Valveless/C8_Fuel_Injector/05_selection/build_selection_assets.py`와 `python Valveless/C8_Fuel_Injector/05_selection/build_selection_report.py`를 사용한다. 첫 스크립트는 조달/도식용 입력과 SVG를 생성하고, 둘째는 완료된 실제03/04 결과를 읽어 표/선정/주장 원장을 생성하며 계산 solver를 다시 실행하지 않는다. 독립 검산 완료 후에는 실제 판정 파일을 `--independent-evidence`로 연결하고 상태를 갱신한다. 사전 기준 파일은 재생성으로 덮어쓰지 않는다.
'''
    (HERE / "SELECTION_INTEGRATION_KO.md").write_text(report)
    print(json.dumps({"choice":decision["fuel_choice"], "architecture":decision["injector_architecture"], "independent_status":args.independent_status, "thermo_rows":len(comparisons), "source_claims":len(claims)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
