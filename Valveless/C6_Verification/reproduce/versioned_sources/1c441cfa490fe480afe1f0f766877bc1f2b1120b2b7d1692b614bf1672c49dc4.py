#!/usr/bin/env python3
"""Build pulse reports from persisted C6 evidence; never invent missing results."""
from pathlib import Path
import hashlib
import json

REPO = Path(__file__).resolve().parents[3]


def read(p):
    return json.loads(Path(p).read_text())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write(engine):
    out = REPO / engine / 'C6_Verification'
    post = out / 'postprocess'
    raw = read(post / 'coarse_raw_replay_summary.json')
    source = read(post / 'source_h_form_v2/coarse_raw_replay_summary.json')
    serial = read(post / 'initialization_serialization_replay.json')
    run = read(post / 'execution_manifest.json')
    low = run['low_order_recompute']
    thermal = read(post / 'thermal_full_p5_recomputed/summary.json')
    nodes = []

    def node(id, numerical, applicability, evidence, execution='COMPLETED', experiment='NOT_AVAILABLE', reason='', reason_type=None):
        nodes.append({'run_id': engine.upper() + '_' + id, 'execution': execution,
            'numerical': numerical, 'model_applicability': applicability,
            'experimental_validation': experiment, 'evidence': evidence, 'reason': reason,
            'dependencies': ['baseline_4074f119', 'pulse_contract_v1'],
            'input_hashes': {'parameters': sha(REPO / engine / 'C5_Integrated_Pulsejet/shared/parameters.json')},
            'command_source': 'reproduce/COMMANDS_KO.md',
            'expected_outputs': [evidence],
            'resource_deadline_s': 1800 if id in ['EXACT_COARSE', 'DT_HALF', 'OUTER8'] else None,
            'resource_scope': 'root sequential supervisor records native heavy job costs; light replay process costs in execution_manifest',
            'numerical_gate': 'qoi_contracts/pulse_contract_v1.json and declared addenda; threshold null gives no engineering PASS',
            'model_validity_gate': applicability,
            'reason_type': reason_type})

    node('SAVED_COARSE_REPLAY', raw['historical_gate'], 'CONDITIONAL',
         'postprocess/coarse_raw_replay_summary.json', reason='401 saved snapshots; primary producer parser; historical 1% FAIL preserved')
    node('SOURCE_H_FORM_REPLAY', source['source_matched_gate_same_threshold'], 'CONDITIONAL',
         'postprocess/source_h_form_v2/coarse_raw_replay_summary.json', reason='h-form G and source-matched flux; no historical replacement')
    node('IDEAL_GAUSSIAN_STRICT', 'FAIL' if serial['ideal_pprime_strict_fail_cells'] else 'PASS', 'APPLICABLE',
         'postprocess/initialization_serialization_replay.json', experiment='NOT_APPLICABLE', reason='ideal pprime versus .14g absolute p; original 1e-9Pa floor')
    node('EXACT_14G_READBACK', 'PASS' if serial['saved_p_matches_exact_14g_cells'] == serial['nCells'] else 'FAIL',
         'APPLICABLE', 'postprocess/initialization_serialization_replay.json', experiment='NOT_APPLICABLE')
    node('LOW_ORDER_REEXECUTION', 'PASS' if low['mode_transfer_status_counts']['FAIL'] == 0 and low['analytic_all_pass'] else 'FAIL',
         'CONDITIONAL', 'postprocess/low_order/', reason='original frozen model functions actually executed; zero-mean acoustic volume flow, not mean gas transport')
    node('THERMAL_SCENARIOS_REEXECUTION', 'PASS' if thermal['scalar_numerical_gate_pass'] else 'FAIL', 'CONDITIONAL',
         'postprocess/thermal_full_p5_recomputed/', reason='243 chemical +729 wall scenarios; baseline_proxy explicitly included as nominal chamber proxy')
    matched_path = post / 'matched_cold_1d/execution_manifest.json'
    if matched_path.exists():
        matched = read(matched_path)
        node('MATCHED_COLD_1D', matched['numerical'], matched['model_applicability'],
             'postprocess/matched_cold_1d/execution_manifest.json', reason=matched['reason'])
    node('ACTUAL_FLUID_DOMAIN_AUDIT', 'INSUFFICIENT', 'UNDETERMINED', 'geometry/mesh_readiness.json',
         reason='supplied CAD exists and was audited; complete independent gas-metal complement/source-face partition and target-mesh quality proof remain incomplete',
         reason_type='prerequisite_verification_missing')
    node('ACTUAL_TARGET_MESH', 'NOT_ASSESSED', 'UNDETERMINED', 'geometry/mesh_readiness.json',
         execution='TOOL_BLOCKED', reason='production native tool path not adopted; completed domain audit has unresolved prerequisite verification, not absent supplied CAD',
         reason_type=['production_tool_blocked', 'prerequisite_verification_missing'])
    node('ACTUAL_3D_COLD', 'NOT_ASSESSED', 'UNDETERMINED', '../../Shared/C6_Verification/tool_lock.json',
         execution='TOOL_BLOCKED', reason='v2512 production path not adopted; actual full gas topology/mesh approval separately unresolved. v1912 only historical/analytic diagnosis')
    node('HOT_AUTONOMOUS', 'NOT_ASSESSED', 'UNDETERMINED', 'input_ledger.json', execution='MISSING_INPUT',
         reason='actual fuel/injector/flame response/heat boundary absent; no autonomous combustion calculation',
         reason_type='physical_input_missing')
    node('THRUST_LIFE', 'NOT_ASSESSED', 'UNDETERMINED', 'input_ledger.json', execution='MISSING_INPUT',
         reason='no actual hot full-CV momentum or ' + ('metal/reed' if engine == 'Valved' else 'metal') + ' load/temperature/fatigue measurements; historical mission not current gate',
         reason_type='physical_measurement_missing')
    if engine == 'Valved':
        node('LINEAR_REED_AT_STOP', 'PASS', 'FAIL', 'postprocess/valve_modal_recomputed.json',
             reason='beam coefficients recomputed; stop tip/L0.10 exceeds model0.05 limit')
        node('ONEWAY_HANDOFF', 'INSUFFICIENT', 'CONDITIONAL', 'postprocess/handoff_and_bank_storage_replay.json',
             reason='matched pressure input is one-way; gross throughput ratio0.0004738465 does not close coupling')
        node('ACTUAL_TWOWAY_FSI', 'NOT_ASSESSED', 'UNDETERMINED', 'ENERGY_AND_COUPLING_AUDIT_KO.md',
             execution='MISSING_INPUT', reason='physical reed/contact calibration absent; actual moving-surface adapter/GCL/coupled restart verification not performed',
             reason_type=['physical_calibration_missing', 'prerequisite_verification_missing'])
    else:
        node('REED_FSI_APPLICABILITY', 'NOT_APPLICABLE', 'NOT_APPLICABLE', 'input_ledger.json',
             experiment='NOT_APPLICABLE', reason='Valveless has no reed; C5 boilerplate excluded without editing original')
    for case in ['exact_coarse', 'dt_half', 'outer8']:
        p = post / case / 'coarse_raw_replay_summary.json'
        if p.exists():
            s = read(p)
            node(case.upper(), s['source_matched_gate_same_threshold'], 'CONDITIONAL',
                 'postprocess/' + case + '/', reason='source-h saved-endpoint energy gate only; strict ideal14g initialization FAIL remains separate; ' + ('exact unchanged original coarse input' if case == 'exact_coarse' else 'only declared one-change variant'))
        else:
            node(case.upper(), 'NOT_ASSESSED', 'CONDITIONAL', 'cases/' + case + '/c6_preparation_manifest.json',
                 execution='READY', reason='prepared input-only case; root sequential queue owns launch/admission')
    if engine == 'Valveless':
        for p in sorted((post / 'native_tube').glob('*_summary.json')):
            # Preserve the uncorrected first-segment artifact as evidence, but
            # report only its explicitly scoped correction, never as restart PASS.
            if p.name == 'tube_simplewave_n100_restart_summary.json' and (p.parent / 'tube_simplewave_n100_segment1_waveform_summary.json').exists():
                continue
            s = read(p)
            node(s.get('result_identity', p.stem).upper(), s['numerical'], s['model_applicability'], str(p.relative_to(out)),
                 execution=s['execution'], experiment=s['experimental_validation'], reason=s.get('claim_scope', s.get('scope', '')))
        p = post / 'native_tube/restart_comparison.json'
        if p.exists():
            s = read(p)
            node('NATIVE_RESTART', s['numerical'], s['model_applicability'], str(p.relative_to(out)),
                 experiment=s['experimental_validation'], reason=s['scope'])
    (out / 'status_table.json').write_text(json.dumps(nodes, ensure_ascii=False, indent=2) + '\n')
    lines = [f'# {engine} C6 재평가', '',
        f'기준 commit `4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`. 기존 coarse의 20 ms 원시 장부는 다시 **FAIL**이다. 과거 R/Cv 장부 {raw["historical_G_relative_initial_Ea"]*100:.6f}%, source h-form 장부 {source["source_EEqn_h_form_G_relative_initial_Ea"]*100:.6f}%로 1%를 넘는다. 큰 총엔탈피 분모의 통과는 이를 대체하지 않는다.', '',
        '## 범위와 4종 상태', '',
        '| 분기 | execution | numerical | model applicability | experimental validation | 근거 |',
        '|---|---|---|---|---|---|']
    for n in nodes:
        lines.append(f'| {n["run_id"]} | {n["execution"]} | {n["numerical"]} | {n["model_applicability"]} | {n["experimental_validation"]} | [{n["evidence"]}]({n["evidence"]}) |')
    lines += ['', '`COMPLETED`는 실행/범위 완료이며 엔진 검증 통과를 뜻하지 않는다. native 관의 APPLICABLE은 명시한 수학 문제에 한정한다. 상태 문자열로 집계하며 bool/잔차를 PASS 개수로 세지 않는다.', '',
        '## 실제 수행한 저비용 계산', '',
        f'원래 입력과 producer 함수를 사용해 analytic 관/밀폐 질량·에너지 검사, 후보별 고유값·100 Hz 전달함수 {low["mode_transfer_rows"]}개 비교, minimum_change fixed_open의 0.12 s/12,000 midpoint 단계를 새로 실행했다. 비교 상태는 {low["mode_transfer_status_counts"]}다. 새 CSV와 초기/최종 NPZ는 [low_order](postprocess/low_order/)에 있다. 이 재실행은 본 담당의 주 계산이며 독립 검산이라고 부르지 않는다. 별도 담당의 원시 parser 검사는 [independent_checks](independent_checks/)를 참조한다.', '',
        f'본 경량 재계산의 경과시간은 {run["elapsed_s"]:.3f} s, 프로세스 peak RSS는 {run["process_peak_RSS_KiB"]/1024:.2f} MiB였다. 이후 source-h-form 재검산과 thermal CLI 재실행은 별도 manifest/로그로 남겼다. heavy 실행 시간·메모리는 총괄의 [공통 큐 기록](../../Shared/C6_Verification/resource_pilot/jobs/)이 권위다.', '',
        f'원래 thermal CLI를 새 폴더에 실행하여 화학 {thermal["row_counts"]["chemical"]}행, 벽 {thermal["row_counts"]["thermal"]}행, 에너지 조합 {thermal["row_counts"]["thermal_source_budget"]}행을 다시 계산했다. 음의 잔여 현열 조합 {thermal["thermal_source_budget_negative_remaining_rows"]}행도 보존했다. 앞선 2개 실제 후보만의 부분 재계산은 thermal_conditional에 보존하고, baseline_proxy까지 포함한 원래 범위는 [thermal_full_p5_recomputed](postprocess/thermal_full_p5_recomputed/)로 구분했다. 이 온도/연료 시나리오는 실제 운전점 또는 수명이 아니다.', '',
        '동일한 직선 냉간 BC의 원래1D equivalent network도20 ms, dt2/1 µs로 새 실행했다. [matched_cold_1d](postprocess/matched_cold_1d/execution_manifest.json)의 압력·부호 있는 mouth 질량유량 상대L2는 401 CFD 저장 시점의 직접 차이며 자유 위상/진폭 맞춤이 없다. CFD 에너지 장부가 FAIL이고 새 engineering threshold가 없어 numerical은 INSUFFICIENT다. 실제 U/sixport 모델이나 검증 통과로 승격하지 않는다.', '',
        '초기0.12 s 저차 실행의 독립 검산은 [endpoint replay](independent_checks/low_order_endpoint_replay.json)에 있다. 별도 graph/eigen/100 Hz/Cayley endpoint 계산은 minimum_change fixed_open의 초기/최종 상태에 한정하며, 전체 후보의 독립 중간 필드 적분이라고 쓰지 않는다. 전체 thermal CLI의 정확한 process timer는 남지 않아 두 CLI에 한 번만 적용하는 [보수적 비용 상한](logs/thermal_cli_joint_cost_receipt.json)으로 기록했다. 같은 시간창을 엔진마다 중복 합산하지 않는다.', '',
        '## 에너지·표현·시간창', '',
        f'coarse {raw["nCells"]}셀의 401시점/0–20 ms를 스트리밍했다. 소비한 필드 {raw["archive_fields_checked"]}개는 archive manifest SHA와 일치했다. G는 E−h0M 장부이고 Ea는 양의 quadratic norm이다. 최종 G={raw["G_final_J"]:.9g} J, Ea={raw["Ea_final_J"]:.9g} J, T0∫rho*s′={raw["entropy_term_final_J"]:.9g} J로 두 값을 동일시할 수 없다.', '',
        f'초기 이상 p′ strict 비교는 {serial["ideal_pprime_strict_fail_cells"]}/{serial["nCells"]}셀에서 FAIL이며 최대 차이는 {serial["ideal_pprime_max_error_Pa"]:.9g} Pa다. 반면 정확한 `.14g` 저장 재구성은 모든 p/T 셀과 일치한다. 오프라인 `.17g` double round-trip은 저장 방식의 새 진단이며 과거 FAIL을 삭제하지 않는다.', '',
        '20 ms RMS/100 Hz projection은 [고정 시간창 결과](postprocess/finite_window_contract_consistent_v2.csv)에 있다. C=(1/T)∫p′exp(−iωt)dt와 one-sided projected amplitude2|C|를 구분했다. 초기 C6 표의 real/imag가2C였던 표현 불일치는 [정규화 감사](postprocess/finite_window_normalization_audit.json)에 보존·교정했으며 RMS/위상/상대 변화와 에너지 판정은 영향이 없다. 자유 위상 이동/진폭 맞춤은 없다. 짧은 기록의 mode/decay·정밀 주파수, 실제 hot 평균 추력, GCI는 적격성이 없다. source EEqn의 h/K/p 항, viscous-work 누락, 실제 RR와 입력 반올림 차이, BDF2/끝점 적분의 범위는 [에너지·연결 감사](ENERGY_AND_COUPLING_AUDIT_KO.md)에 유도했다.', '',
        '## 형상·물리·미정 입력', '',
        '기존 CFD는 minimum_change의 직선화 5° wedge 냉간 대리다. 실제 유로 geometry/mesh는 별도 담당의 [geometry](geometry/) 자료에 연결한다. 실제 U-bend·mouth 방향·방사/벽 손실 또는 실제 6port/reed 상태를 포함한 유동으로 승격하지 않는다. 기준 production v2512 도구 경로는 차단되어 v1912는 역사적 재현과 analytic 검증에만 사용했다.', '',
        '[입력·가정·측정 요청 대장](input_ledger.json)에 실제 연료/분사기/화염 응답/열경계와 계측 불확실성 요청을 분리했다. 실제 연료를 임의 기체 연료로 치환하지 않았다. 평균 연료 공급·진화된 열방출/압력·손실·금속 열 drift가 닫힌 자립 hot cycle은 계산하지 않았다. 실제 점화·운전 시험도 수행하지 않았다.', '',
        '## 보존과 재현', '',
        '입력→기하/mesh→equation/BC→raw→QOI 연결은 [source ledger](postprocess/source_ledger.json), 각 execution_manifest 및 copied-case manifest에 SHA로 남겼다. [과거 gate](historical_gates/c5_integrated_gate_results.json)와 새 [4종 상태 표](status_table.json)는 분리했다. C1–C5/ThreeJS/archive를 stage·commit·push하지 않았다.', '',
        '[정확한 명령과 재개 범위](reproduce/COMMANDS_KO.md). 새 native 결과가 추가되면 `python Valveless/C6_Verification/reproduce/write_reports.py`로 이 표를 갱신한다. 임의 while-not-PASS 실행은 없다.', '']
    shared_native = 'postprocess/' if engine == 'Valveless' else '../../Valveless/C6_Verification/postprocess/'
    retry_path = post / 'retry_finite_window_comparison.json'
    if retry_path.exists():
        retry = read(retry_path)
        lines += ['## 한 항목 변형의 실제 수치', '',
            '| 새 case | 과거식 G 잔차/Ea0 [%] | source h식 잔차/Ea0 [%] | source h 1% gate | chamber p 이력 상대L2 변화 [%] |',
            '|---|---:|---:|---|---:|']
        for r in retry['results']:
            lines.append(f'| {r["case"]} | {100*r["historical_energy_relative_initial_Ea"]:.6f} | {100*r["source_h_energy_relative_initial_Ea"]:.6f} | {r["source_h_energy_gate"]} | {100*r["pch_gauge_Pa_relative_L2_change"]:.6f} |')
        lines += ['', '각 행은 같은 minimum_change 직선 wedge의0–20 ms/401 저장 시점이다. dt_half는 dt2→1 µs, outer8은 outer corrector4→8만 바꾸었다. pressure 상대L2는 새 exact_coarse를 기준으로 하며 자유 위상/진폭 맞춤이 없다. PASS는 이 source h식의 저장 끝점 에너지 기준에 한정한다. 이상 Gaussian strict 직렬화 FAIL, 실제 기하/실험/자립 hot/FSI 한계는 별도다. dt 또는 outer 반복 민감도는 해당 수치 항의 기여를 뒷받침하지만 유일한 원인이나 모든 native 내부 단계 수지 폐쇄를 입증하지 않는다. 원래 FAIL은 보존한다.', '',
            '[정량 시간창 비교](postprocess/retry_finite_window_comparison.json) · [원인 가설과 식별 한계](hypothesis_ledger.json). prep manifest의200-step pilot 문구는 준비 시점 계획이다. 실제 실행은 작은 관 pilot 뒤 총괄이 승인한 연속20 ms로, step 수·wall·checkpoint 범위는 공통 job record가 권위다.', '']
    lines += ['## 수학 관 검증·재시작의 실제 결과', '',
        '일관된 exact isentropic simple wave의 50/100/200 axial-cell 파형 오차는 p가0.2050/0.05478/0.01603%, U가0.25995/0.06847/0.01876%였다. 0.4 ms의 직접 analytic 비교이며 위상/진폭 맞춤은 없다. N100의 dt 절반도 통과했다. source h-form energy의 공간 변화는 단조 감소하지 않아 에너지 GCI는 부적격이다. 이 고정 관 검증은 실제 U/6port 유로 또는 GCL/ALE 검증이 아니다.', '',
        f'[계산한 관 정련 그림]({shared_native}figures/native_refinement.png) · [G/Ea 차이 그림]({shared_native}figures/G_vs_Ea_cold_surrogates.png) · [그림 입력·출력 SHA]({shared_native}figures/figure_manifest.json). 그림의 단위/시간/대리는 각 축과 caption에 표시했다. G와 Ea가 가까운 구간도 일반적인 동일성의 증거가 아니다.', '',
        'SEGMENT1_WAVEFORM의 PASS는 101 저장 시점인0–0.2 ms 첫 구간의 파형·표본 저장항에 한정한다. 원래 summary의0.4 ms 문구는 감사 이력으로 보존하고 명시적 정정본에 연결했다. 연속200과100+100 재시작은0.4 ms primitive/phi 동등성 **FAIL**이다. 최대 p 차이0.000770384 Pa는 사전1e-6 Pa 한계를 넘었고 U/T/rho/phi도 실패했다. 최종 G 차이만 작다는 사실은 이를 대체하지 않는다. checkpoint는 U_0/p_0/rho_0/phi_0와 시간 index100을 보유하지만 h_0/T_0는 없었다. 정확한 원인은 추가 oldTime/auxiliary source 추적이 필요하며, 이 결과에서 장기 또는 coupled 재시작 동등성을 주장하지 않는다. 각 엔진의 새20 ms는 중간 재시작 없이 연속 실행했다.', '']
    if engine == 'Valved':
        v = read(post / 'valve_modal_recomputed.json')
        h = read(post / 'handoff_and_bank_storage_replay.json')
        lines += ['## Valved 연결의 별도 한계', '',
            f'3 mm/30 mm={v["stop_tip_over_L"]:.2f}는 선형 한계0.05 밖이다. 리드의 소하중 계수 계산이 맞아도 3 mm 응답의 선형 모델 적용성은 FAIL이다. 모달 힘 면적과 전체 잎 swept 면적의 비율은 {v["whole_leaf_to_force_area_ratio"]:.9f}다. 주 음향망과 one-way 리드의 gross 수송 비율은 {h["reed_to_network_ratio"]:.10g}, L2 불일치는 {h["relative_L2_flow_mismatch"]:.9f}다.', '',
            '형상 담당의 [정확한 stop 중첩 계산](geometry/stop_overlap_exact.json)은 4개 후보/상태 각각 인접4쌍의 양의 중첩을 확인했다. 20 mm 폭/19 mm pitch가1 mm 공통 band를 만들며 상태당 총2.7912e-8 m³다. 공통 부품/용접 의도는 미정이므로 분리된 조립체라는 주장을 차단한다. 이것을 전체 엔진의 물리 FAIL이나 확인되지 않은 gas-metal 교차로 확대하지 않는다. 임의 union/healing으로 없애지 않았다.', '',
            '명시적 bank cell의 두 port 유량 차이는 저장 질량·에너지 및 손실과 닫힌다. 이것은 공유 interface의 equal/opposite 교환과 모순되지 않는다. massless connector와 finite-storage valve의 조건을 구별했으며, 이 선형 acoustic cell 진단을 교정된 thermodynamic valve 또는 3D FSI라고 부르지 않는다. Cd/leakage/damping/phase·nonlinear contact·actual surface/ALE/GCL·coupled restart 검증이 없어 hot/FSI 주장은 보류한다.', '']
    (out / 'REPORT_KO.md').write_text('\n'.join(lines))
    return len(nodes)


if __name__ == '__main__':
    for e in ['Valveless', 'Valved']:
        print(e, write(e))
