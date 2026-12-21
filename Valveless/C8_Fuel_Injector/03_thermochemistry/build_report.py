#!/usr/bin/env python3
"""Read saved results and render the Korean thermochemistry report; no solvers."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read_csv(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def build(run):
    receipt = json.loads((run / "run_receipt.json").read_text())
    states = [json.loads(line) for line in (run / "equilibrium_states.jsonl").read_text().splitlines()]
    valid_states = [r for r in states if "equilibrium_temperature_K" in r]
    refs = json.loads((run / "fuel_properties.json").read_text())
    saturation = read_csv(run / "saturation_properties.csv")
    heating = read_csv(run / "heating_vaporization.csv")
    sens = read_csv(run / "sensitivity_comparison.csv")
    vle = json.loads((run / "binary_propane_nbutane_VLE.json").read_text())
    inputs = json.loads((run / "inputs_frozen_copy.json").read_text())
    gates = json.loads((run / "gates_frozen_copy.json").read_text())
    independent_path = HERE.parent / "06_independent/raw/thermo_campaign_audit.json"
    independent = json.loads(independent_path.read_text()) if independent_path.is_file() else None
    rel = str(run.relative_to(HERE))
    primary = [r for r in valid_states if r["basis_variant"] == "phase_correct" and r["sensitivity_variant"] == "base"]
    checkpoints = [r for r in primary if r["phi"] == 1 and r["air_temperature_K"] == 300 and r["pressure_Pa"] == 100000]
    maxima = {key: max(abs(r["checks"][key]) for r in valid_states) for key in [
        "mass_fraction_sum_absolute_error", "element_mass_fraction_absolute_error",
        "element_kmol_per_kg_absolute_error", "energy_residual_J_kg", "energy_residual_scaled",
        "pressure_relative_error", "stationarity_mu_RT_projection_residual"]}
    sensitivity_summary = {}
    for variant in inputs["sensitivity"]["variants"]:
        selected = [r for r in sens if r["variant"] == variant]
        sensitivity_summary[variant] = {
            "count": len(selected),
            "maximum_temperature_difference_K": max(float(r["absolute_temperature_change_K"]) for r in selected),
            "maximum_major_species_X_difference": max(float(r["major_species_mole_fraction_absolute_change"]) for r in selected),
            "all_pass": all(r["sensitivity_gate_pass"] == "True" for r in selected)}
    phase_changes = []
    for reference in refs:
        fid = reference["fuel_id"]
        liq = next(r for r in checkpoints if r["fuel_id"] == fid)
        gas = next(r for r in valid_states if r["fuel_id"] == fid and r["phi"] == 1
                   and r["air_temperature_K"] == 300 and r["pressure_Pa"] == 100000
                   and r["basis_variant"] == "all_gas_ideal" and r["sensitivity_variant"] == "base")
        phase_changes.append({"fuel_id": fid, "phase_correct_T_K": liq["equilibrium_temperature_K"],
                              "all_gas_T_K": gas["equilibrium_temperature_K"],
                              "temperature_change_phase_minus_gas_K": liq["equilibrium_temperature_K"] - gas["equilibrium_temperature_K"]})
    summary = {"results_directory": str(run), "results_receipt_sha256": hashlib.sha256((run / "run_receipt.json").read_bytes()).hexdigest(),
        "numerical_gate_pass": receipt["numerical_and_sensitivity_gate_pass"],
        "failed_gate_count": receipt["failed_gate_count"], "maximum_numerical_residuals": maxima,
        "sensitivity": sensitivity_summary, "reference_checkpoints": phase_changes,
        "phase_correct_grid_temperature_min_K": min(r["equilibrium_temperature_K"] for r in primary),
        "phase_correct_grid_temperature_max_K": max(r["equilibrium_temperature_K"] for r in primary),
        "fuel_properties": refs, "binary_VLE_all_pass": receipt["binary_VLE_all_pass"],
        "independent_verification": "See ../06_independent; not the same as this author-side report."}
    if independent is not None:
        summary["independent_raw_audit_pass"] = independent["pass"]
        summary["independent_raw_audit_sha256"] = hashlib.sha256(independent_path.read_bytes()).hexdigest()
        summary["independent_separate_HP_maximum_temperature_error_K"] = independent["maxima"]["separate_solve_temperature_K"]["value"]
    (HERE / "analysis_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    lines = [
        "# C8 연료 열역학·기화 실제 계산 보고서", "",
        "순수 프로판·n-부탄·에탄올·n-도데케인·메탄을 실제 CoolProp 물성 계산과 Cantera HP 평형 계산으로 비교했다. **연료와 분사 방식의 선별 자료**이며 C7 엔진의 자율 연소·분무·추력·600초 성능을 입증하는 계산은 아니다. 이 결과는 프로판 계열 기상 취출의 제작상 이점과 부탄의 저온 공급 제약을 정량 비교하게 한다. 최종 연료·부품 선정은 [통합 선정 보고서](../05_selection/REPORT_KO.md)의 조성·공급계·예산 근거와 함께 판단한다.", "",
        "## 1. 실제 실행과 공통 가정", "",
        f"Cantera {receipt['cantera_version']}, CoolProp {receipt['coolprop_version']}, Python {receipt['python'].split()[0]} 환경에서 주 격자 {receipt['baseline_state_count']}개와 민감도 {receipt['sensitivity_state_count']}개, 총 {receipt['total_state_count']}개 평형 상태를 계산했다. 순수 유체 상온 물성 20행 중 포화 상태가 물리적으로 존재하는 15행을 계산하고 나머지 5행을 미지원 상 조건으로 기록했다. 가정 이원 혼합물 VLE 16점도 계산했다.", "",
        "연료는 항상 300 K이며, 공기는 별도로 300/450/600 K다. 단순 건조 공기는 O₂:N₂=1:3.76 몰비다. 당량비 φ=0.7/0.85/1/1.15/1.3, 최종 압력 0.8/1.0/1.2 bar 절대압을 공통 선별 격자로 정했다. 이는 실제 공급 압력, 흡입 공기 온도, 연료 유량 또는 C7 운전 설정이 아니다. 외부와 열·일 교환이 없는 완전 혼합 정압 평형을 계산하며, 유한 반응 속도·열손실·체류시간·분무 액적은 없다.", "",
        f"[동결 입력]({rel}/inputs_frozen_copy.json)과 [사전 수치 기준]({rel}/gates_frozen_copy.json), [실행 결과 영수증]({rel}/run_receipt.json), [원시 상태]({rel}/equilibrium_states.jsonl)을 보관했다. 이 실행의 작성자 수치·민감도 판정은 **{'PASS' if receipt['numerical_and_sensitivity_gate_pass'] else 'FAIL'}**, 실패 기준 수는 {receipt['failed_gate_count']}개다. 작성자 판정과 [별도 독립 검산](../06_independent/REPORT_KO.md)은 서로 다른 증거다.", "",
        "## 2. 상을 일치시킨 발열량과 화학양론", "",
        "모든 발열량은 **300 K, 101325 Pa 참조**다. 도데케인 연료 NASA7의 유효 하한이 300 K이므로 298.15 K로 외삽하지 않았고, 표준 298.15 K 발열량으로 부르지 않는다. LHV 생성물은 이상기체 CO₂/H₂O이며 HHV는 같은 온도의 액체 물 기준이다. 다음 표의 기상 연료 LHV는 저장 용기 액체 기준과 구별한다.", "",
        "| 순수 연료/입구 기준 | LHV (MJ/kg) | HHV (MJ/kg) | 화학양론 공기/연료 질량비 | 1 atm 끓는점 (°C) |", "|---|---:|---:|---:|---:|"]
    for r in refs:
        phase = "액체" if r["selected_initial_phase"] == "liquid" else "이상기체"
        lines.append(f"| {r['label_ko']} / {phase} | {r['LHV_phase_correct_MJ_kg']:.4f} | {r['HHV_phase_correct_MJ_kg']:.4f} | {r['stoichiometric_dry_air_fuel_mass_ratio']:.5f} | {r['normal_boiling_temperature_K'] - 273.15:.2f} |")
    lines += ["", "액체 초기 엔탈피는 `NASA 이상기체 h + CoolProp(동일 온도 액체 h − 이상기체 h)`의 몰 기준 차이로 연결했다. CoolProp의 절대 엔탈피를 NASA 절대 엔탈피와 혼합하지 않았다. CP의 J/mol을 J/kmol로 바꾸고 Cantera 분자량으로 질량 기준을 얻으므로 두 라이브러리의 미세한 분자량 차이도 추적 가능하다.", ""]
    for r in refs:
        if r["selected_initial_phase"] == "liquid":
            lines.append(f"- {r['label_ko']}: 연료 자체의 상 보정 {r['fuel_phase_bridge_J_kg'] / 1000:.3f} kJ/kg. 전기체 가정 LHV {r['LHV_all_gas_ideal_MJ_kg']:.4f} → 액체 기준 {r['LHV_phase_correct_MJ_kg']:.4f} MJ/kg.")
    lines += ["", f"계산에 쓴 CP 액체/이상기체 몰 엔탈피, 각 분자량, 선택 상 및 보정량은 [원시 연료 물성]({rel}/fuel_properties.json)에 있다. 액체 참조 압력은 101325 Pa이며 펌프 일은 포함하지 않았다. 기화 에너지가 LHV에서 차지하는 비율만으로 실제 시동·화염 안정성을 판단하지 않는다.", "",
              "![발열량의 초기 상 비교](report_figures/calorific_phase_comparison.png)", "",
              "## 3. 상온 포화·기화 부담", "",
              "아래 값은 순수 성분 평형 포화압이다. 모두 절대압이며 레귤레이터의 권장 설정이 아니다. 기상 취출에서 사용 가능한 차압은 용기 온도·실제 조성·취출량·전열·레귤레이터 손실에 의존한다.", "",
              "| 순수 유체 | −20°C | 0°C | 20°C | 40°C |", "|---|---:|---:|---:|---:|"]
    for r in refs:
        ss = [s for s in saturation if s["fuel_id"] == r["fuel_id"]]
        vals = [f"{float(s['saturation_pressure_bar_abs']):.6g}" if s["status"] == "ok" else
                ("삼중점 이하" if "triple" in s["status"] else "임계온도 초과") for s in ss]
        lines.append("| " + r["label_ko"] + " | " + " | ".join(vals) + " |")
    lines += ["", "포화압 단위: bar 절대압. 순수 n-부탄은 0°C에서 약 1.03 bar여서 대기압 대비 여유가 작고 −20°C에서는 대기압보다 낮다. 순수 프로판은 저온에서도 더 큰 포화압을 갖지만, 이 표는 요구 유량을 600초 동안 공급할 수 있다는 검증이 아니다. 메탄의 임계온도는 약 −82.59°C여서 이 상온 범위에서는 압력만 높여 액화할 수 없다. 순수 도데케인의 삼중점은 약 −9.55°C여서 −20°C 액체 모델을 실행하지 않았다. 이는 실제 등유의 저온 특성과 동일하지 않다.", "",
              "20°C의 서로 다른 기화 지표는 다음과 같다. 포화 잠열은 같은 온도의 포화 액체→포화 증기 차이다. 대기압 가열 부담은 20°C 액체→1 atm 끓는점의 포화 증기까지의 현열+잠열로, 분무 증발시간이나 엔진 내 완전 기화를 계산한 값이 아니다.", "",
              "| 순수 유체 | 20°C 포화 잠열 (kJ/kg) | 20°C 액체→1 atm 포화증기 가열 (kJ/kg) |", "|---|---:|---:|"]
    for r in refs:
        s = next(s for s in saturation if s["fuel_id"] == r["fuel_id"] and abs(float(s["temperature_K"]) - 293.15) < 1e-6)
        h = next(h for h in heating if h["fuel_id"] == r["fuel_id"] and abs(float(h["ambient_temperature_K"]) - 293.15) < 1e-6)
        latent = f"{float(s['saturation_latent_heat_J_kg']) / 1000:.3f}" if s["status"] == "ok" else "상온 포화상 없음"
        burden = f"{float(h['total_heating_vaporization_J_kg']) / 1000:.3f}" if h["status"].startswith("ok_") else "해당 대기압 액체상 없음"
        lines.append(f"| {r['label_ko']} | {latent} | {burden} |")
    lines += ["", "![순수 유체 포화압](report_figures/saturation_pressure.png)", "",
              "## 4. 혼합 LPG 조성 민감도", "",
              "순수 n-부탄을 시판 LPG로 취급하지 않기 위해 프로판/n-부탄 이원 혼합물을 추가 계산했다. 액체 프로판 몰분율 0.05/0.30/0.80/0.95와 −20/0/20/40°C의 16점이다. 이는 실제 제품 등급·로트 조성을 재현하지 않으며, 이소부탄과 펜탄도 제외한다. 주어진 액체 x의 bubble 압력·공존 증기 y와, 별도로 같은 숫자의 증기 z에 대한 dew 압력을 구별한다.", "",
              "| 주어진 액체 프로판 x | 온도 (°C) | Bubble 압력 (bar abs) | Bubble에서 공존 증기 프로판 y |", "|---:|---:|---:|---:|"]
    for r in vle:
        if r["status"] == "ok" and r["temperature_K"] in [253.15, 293.15]:
            lines.append(f"| {r['nominal_propane_mole_fraction']:.2f} | {r['temperature_C']:.0f} | {r['bubble_pressure_Pa_abs_given_liquid_x'] / 1e5:.5f} | {r['bubble_vapor_y_propane']:.5f} |")
    lines += ["", f"16점 수치 기준은 **{'PASS' if receipt['binary_VLE_all_pass'] else 'FAIL/미지원 포함'}**다. 증기는 액체보다 프로판에 농축되어 있으므로 기상 취출 조성은 액체 조성과 같지 않다. 이 계산만으로 인출 중 조성 변화·탱크 냉각·최종 압력·용기 크기·600초 공급을 예측하지 않는다. [전체 VLE 원자료]({rel}/binary_propane_nbutane_VLE.json)에 별도의 dew 압력과 각 상 조성을 보관했다.", "",
              "## 5. HP 평형 결과와 초기 상 영향", "",
              "다음은 φ=1, 공기/연료 300 K, 최종 1 bar의 비교점이다. 상 일치 기준에서 프로판·n-부탄·메탄은 이상기체 입구, 에탄올·도데케인은 액체 입구다. 최종 생성물 모델은 모두 이상기체다.", "",
              "| 순수 연료 | 상 일치 T (K) | 전기체 초기 가정 T (K) | 상 보정 영향 (K) |", "|---|---:|---:|---:|"]
    names = {r["fuel_id"]: r["label_ko"] for r in refs}
    for r in phase_changes:
        lines.append(f"| {names[r['fuel_id']]} | {r['phase_correct_T_K']:.3f} | {r['all_gas_T_K']:.3f} | {r['temperature_change_phase_minus_gas_K']:.3f} |")
    lines += ["", f"상 일치 주 격자의 계산 온도 범위는 {summary['phase_correct_grid_temperature_min_K']:.2f}–{summary['phase_correct_grid_temperature_max_K']:.2f} K다. 450/600 K 공기 조건은 가열 민감도이며 실제 예열 장치나 그 온도의 흡입을 가정한 설계 확정이 아니다. 단열 평형 온도 차이를 실제 추진 성능·연소 속도·시동성의 순위로 바꾸지 않는다. 원시 CO/NO 몰분율도 반응 시간·냉각·배출 후 반응을 포함한 실제 배출량이 아니다.", "",
              "![당량비에 따른 열역학 평형 온도](report_figures/equilibrium_temperature.png)", "",
              "## 6. 보존·해법·종 목록 검증", "",
              "1 kg 반응물 기준 모든 초기/최종 종 몰수, 질량·몰분율, 원소량 및 엔탈피를 저장했다. 에너지 오차의 분모는 `max(|입력 h|, 1 MJ/kg)`다. μ/RT 정지 조건은 X≥1e−8인 종에 대해 원소 행렬에 투영한 최대 잔차다. 이는 작성자 측 평형 해법의 수치 검사다.", "",
              "| 수치 검사 | 계산 최댓값 | 사전 기준 |", "|---|---:|---:|"]
    mapping = [
        ("질량분율 합 오차", "mass_fraction_sum_absolute_error", "mass_fraction_sum_absolute_error_max"),
        ("원소 질량분율 차", "element_mass_fraction_absolute_error", "element_mass_fraction_absolute_error_max"),
        ("원소 kmol/kg 차", "element_kmol_per_kg_absolute_error", "element_kmol_per_kg_absolute_error_max"),
        ("스케일된 에너지 오차", "energy_residual_scaled", "energy_residual_scaled_max"),
        ("압력 상대오차", "pressure_relative_error", "pressure_relative_error_max"),
        ("μ/RT 정지 조건 투영 잔차", "stationarity_mu_RT_projection_residual", "stationarity_mu_RT_projection_residual_max")]
    for label, key, limit in mapping:
        lines.append(f"| {label} | {maxima[key]:.6g} | {gates['numerical'][limit]:.6g} |")
    lines += ["", f"엔탈피 절대 잔차의 최댓값은 {maxima['energy_residual_J_kg']:.6g} J/kg이다. 모든 사용 종의 온도 유효범위도 확인했다. 단위 질량 분율 합 검사는 모델의 정규화와 관련되며 독립적인 실측 질량 유량 검증으로 부르지 않는다.", "",
              "민감도는 각 연료 φ=0.7/1/1.3, 공기 300/600 K, 1 bar의 30기준점에서 수행했다. 주 모델은 연료별 22개 또는 23개 종, 확장 모델은 146개 또는 147개 중성 CHON 기체 종이다. 기준 모델의 CH₄가 연료인 경우 중복 추가하지 않는다. 정확한 종 목록은 원자료에 있다.", "",
              "| 비교 | 점 수 | 최대 ΔT (K) | 주요 종 최대 ΔX | 판정 |", "|---|---:|---:|---:|---|"]
    for variant, r in sensitivity_summary.items():
        lines.append(f"| {variant} | {r['count']} | {r['maximum_temperature_difference_K']:.6g} | {r['maximum_major_species_X_difference']:.6g} | {'PASS' if r['all_pass'] else 'FAIL'} |")
    if independent is not None:
        lines += ["", f"독립 담당은 작성자 함수를 가져오지 않고 {independent['state_count']}개 원시 상태를 명시적 NASA7 적분·원소량·h/cp/ρ·정지 조건으로 재계산해 **{'PASS' if independent['pass'] else 'FAIL'}**로 판정했다. 별도 원소 퍼텐셜 HP 해법 {len(independent['separate_HP_reproductions'])}개 비교점의 최대 온도 차이는 {independent['maxima']['separate_solve_temperature_K']['value']:.6g} K다. [독립 원시 검산](../06_independent/raw/thermo_campaign_audit.json)은 동일 NASA 데이터 및 NumPy/SciPy 수치 의존성을 공유하므로 물성 모델 독립·실험 검증으로 부르지 않는다."]
    lines += ["", "주요 종은 두 해 중 어느 한쪽에서 X≥1e−4인 종의 합집합이다. 허용오차 강화와 VCS 해법 차이는 ΔT≤0.1 K·ΔX≤1e−5, 종 확장은 ΔT≤10 K·ΔX≤0.01로 사전 기준을 정했다. 이 비교는 수치적 강건성 점검이며 현실의 화학 반응·수송·연소기 검증을 대체하지 않는다. 평형 모델에는 공간 격자·시간 적분이 없으므로 CFD 격자 수렴이나 시간 간격 수렴을 했다고 표시하지 않는다.", "",
              "최초 pilot에서 146종 에탄올의 Gibbs TP 초기화가 2000회 이내에 수렴하지 않았다. 원래 실패 로그·입력·코드를 보존했고, 동일 종·압력·온도·허용오차에서 원반응물 시작은 실패, 기완료 기준 생성물 시작과 VCS 시작은 수렴함을 재현했다. [진단 원자료](results/expanded_seed_diagnostic.json) 및 [R1 초기화 변경 기록](SEED_POLICY_R1.json)에 따라 확장 종 계산의 시작 조성만 기준 생성물로 변경했다. 허용 기준을 완화하지 않았다. 수정 pilot 25점이 통과한 뒤 본 격자를 실행했다. 모든 상태의 개별 실패를 보존하고 전체 계산을 실패 판정하도록 구현했다.", "",
              "## 7. 데이터 계보와 적용 한계", "",
              "- NASA 기체 데이터: McBride, Gordon, Reno, NASA TM-4513 (1993), [원문 식별자](https://ntrs.nasa.gov/citations/19940013151). Cantera 배포 `nasa_gas.yaml`의 종별 계수를 사용했다. 프로판·n-부탄·에탄올·메탄 연료 계수는 200–6000 K다.",
              "- 도데케인: Wang, Ra, Jia, Reitz, Fuel 136 (2014) 25–36, [DOI](https://doi.org/10.1016/j.fuel.2014.07.028). Cantera `nDodecane_Reitz.yaml`의 c12h26 연료 NASA7 **열역학 계수만** 사용했다(300–5000 K). 해당 논문의 432개 반응이나 Redlich–Kwong 모델을 이 계산에서 실행하지 않았다. 공통 생성물은 NASA 파일을 썼다.",
              "- CoolProp HEOS: 배포 버전·Git 리비전과 Propane/n-Butane/Ethanol/n-Dodecane/Methane/Water의 원문 유체 JSON 및 SHA256을 보관했다. EOS 및 증기압 입력은 각 유체 JSON의 문헌 식별자를 따른다. [CoolProp 유체 자료](https://coolprop.org/fluid_properties/PurePseudoPure.html), [Cantera 평형 API](https://cantera.org/3.2/cython/thermo.html#cantera.ThermoPhase.equilibrate).",
              "- 이원 혼합물 EOS의 실제 배포 상호작용 파라미터·문헌 키(Kunz-JCED-2012, GeneralizedAlkane)와 계산 라이브러리 바이너리 해시는 [추가 데이터 계보](data_provenance_supplement.json)에 보존했다. 이 자료는 별도 제품 조성 인증이나 이 모델의 물성 정확도 보증이 아니다.",
              f"- 재검산 자료: [NASA7 계수·분자량·원소 구성·참조압·종 목록]({rel}/models_metadata.json), [저장 모델/원문 데이터]({rel}/data/), [해시 목록]({rel}/artifact_manifest.json). [연료 근거 자료](../01_fuels/REPORT_KO.md)의 NIST·국내 제품 조성 원문과도 상/온도 조건을 구별한다.", "",
              "GRI의 제한된 프로판/에탄올 반응을 검증된 연료 최적화 근거로 사용하지 않았다. 전 연료에 적합하고 검증 범위가 명시된 반응 속도 모델, 실제 유로/경계·체류시간이 없는 상태에서 일부 연료만 반응 속도로 순위 매기지 않았다. 유한 반응 속도 0D/1D 계산은 이번에 실행하지 않았다. 고체 탄소/그을음과 액상 생성물도 제외했으므로 연료 과농 조건의 침적·배출을 예측하지 않는다.", "",
              "재현 명령과 자원 운용은 [README_KO.md](README_KO.md)를 따른다. 결과 영수증에 실제 명령·입력/코드 해시가 있고, 총괄의 [실행 작업 대장](../07_release/jobs/)에 시간·메모리·표준출력·오류를 보관했다. C7 치수·캡·구멍과 기존 CAD는 이 모듈에서 변경하지 않았다.", ""]
    (HERE / "REPORT_KO.md").write_text("\n".join(lines))
    print(json.dumps({"report": str(HERE / "REPORT_KO.md"), "summary": str(HERE / "analysis_summary.json"),
                      "state_count": receipt["total_state_count"], "gate_pass": receipt["numerical_and_sensitivity_gate_pass"]}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--results", type=Path, required=True)
    build(p.parse_args().results.resolve())
