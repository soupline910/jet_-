# Valveless C6 재평가

기준 commit `4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`. 기존 coarse의 20 ms 원시 장부는 다시 **FAIL**이다. 과거 R/Cv 장부 4.966926%, source h-form 장부 4.965837%로 1%를 넘는다. 큰 총엔탈피 분모의 통과는 이를 대체하지 않는다.

## 범위와 4종 상태

| 분기 | execution | numerical | model applicability | experimental validation | 근거 |
|---|---|---|---|---|---|
| VALVELESS_SAVED_COARSE_REPLAY | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE | [postprocess/coarse_raw_replay_summary.json](postprocess/coarse_raw_replay_summary.json) |
| VALVELESS_SOURCE_H_FORM_REPLAY | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE | [postprocess/source_h_form_v2/coarse_raw_replay_summary.json](postprocess/source_h_form_v2/coarse_raw_replay_summary.json) |
| VALVELESS_IDEAL_GAUSSIAN_STRICT | COMPLETED | FAIL | APPLICABLE | NOT_APPLICABLE | [postprocess/initialization_serialization_replay.json](postprocess/initialization_serialization_replay.json) |
| VALVELESS_EXACT_14G_READBACK | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE | [postprocess/initialization_serialization_replay.json](postprocess/initialization_serialization_replay.json) |
| VALVELESS_LOW_ORDER_REEXECUTION | COMPLETED | PASS | CONDITIONAL | NOT_AVAILABLE | [postprocess/low_order/](postprocess/low_order/) |
| VALVELESS_THERMAL_SCENARIOS_REEXECUTION | COMPLETED | PASS | CONDITIONAL | NOT_AVAILABLE | [postprocess/thermal_full_p5_recomputed/](postprocess/thermal_full_p5_recomputed/) |
| VALVELESS_ACTUAL_FLUID_DOMAIN_AUDIT | COMPLETED | INSUFFICIENT | UNDETERMINED | NOT_AVAILABLE | [geometry/mesh_readiness.json](geometry/mesh_readiness.json) |
| VALVELESS_ACTUAL_TARGET_MESH | TOOL_BLOCKED | NOT_ASSESSED | UNDETERMINED | NOT_AVAILABLE | [geometry/mesh_readiness.json](geometry/mesh_readiness.json) |
| VALVELESS_ACTUAL_3D_COLD | TOOL_BLOCKED | NOT_ASSESSED | UNDETERMINED | NOT_AVAILABLE | [../../Shared/C6_Verification/tool_lock.json](../../Shared/C6_Verification/tool_lock.json) |
| VALVELESS_HOT_AUTONOMOUS | MISSING_INPUT | NOT_ASSESSED | UNDETERMINED | NOT_AVAILABLE | [input_ledger.json](input_ledger.json) |
| VALVELESS_THRUST_LIFE | MISSING_INPUT | NOT_ASSESSED | UNDETERMINED | NOT_AVAILABLE | [input_ledger.json](input_ledger.json) |
| VALVELESS_REED_FSI_APPLICABILITY | COMPLETED | NOT_APPLICABLE | NOT_APPLICABLE | NOT_APPLICABLE | [input_ledger.json](input_ledger.json) |
| VALVELESS_EXACT_COARSE | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE | [postprocess/exact_coarse/](postprocess/exact_coarse/) |
| VALVELESS_DT_HALF | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE | [postprocess/dt_half/](postprocess/dt_half/) |
| VALVELESS_OUTER8 | READY | NOT_ASSESSED | CONDITIONAL | NOT_AVAILABLE | [cases/outer8/c6_preparation_manifest.json](cases/outer8/c6_preparation_manifest.json) |
| VALVELESS_REFINEMENT_SUMMARY | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE | [postprocess/native_tube/refinement_summary.json](postprocess/native_tube/refinement_summary.json) |
| VALVELESS_TUBE_SIMPLEWAVE_N100_HALF_DT_SUMMARY | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE | [postprocess/native_tube/tube_simplewave_n100_half_dt_summary.json](postprocess/native_tube/tube_simplewave_n100_half_dt_summary.json) |
| VALVELESS_TUBE_SIMPLEWAVE_N100_RESTART_SUMMARY | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE | [postprocess/native_tube/tube_simplewave_n100_restart_summary.json](postprocess/native_tube/tube_simplewave_n100_restart_summary.json) |
| VALVELESS_TUBE_SIMPLEWAVE_N100_SUMMARY | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE | [postprocess/native_tube/tube_simplewave_n100_summary.json](postprocess/native_tube/tube_simplewave_n100_summary.json) |
| VALVELESS_TUBE_SIMPLEWAVE_N200_SUMMARY | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE | [postprocess/native_tube/tube_simplewave_n200_summary.json](postprocess/native_tube/tube_simplewave_n200_summary.json) |
| VALVELESS_TUBE_SIMPLEWAVE_N50_SUMMARY | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE | [postprocess/native_tube/tube_simplewave_n50_summary.json](postprocess/native_tube/tube_simplewave_n50_summary.json) |
| VALVELESS_TUBE_UNIFORM_N50_SUMMARY | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE | [postprocess/native_tube/tube_uniform_n50_summary.json](postprocess/native_tube/tube_uniform_n50_summary.json) |
| VALVELESS_NATIVE_RESTART | COMPLETED | FAIL | APPLICABLE | NOT_APPLICABLE | [postprocess/native_tube/restart_comparison.json](postprocess/native_tube/restart_comparison.json) |

`COMPLETED`는 실행/범위 완료이며 엔진 검증 통과를 뜻하지 않는다. native 관의 APPLICABLE은 명시한 수학 문제에 한정한다. 상태 문자열로 집계하며 bool/잔차를 PASS 개수로 세지 않는다.

## 실제 수행한 저비용 계산

원래 입력과 producer 함수를 사용해 analytic 관/밀폐 질량·에너지 검사, 후보별 고유값·100 Hz 전달함수 15개 비교, minimum_change fixed_open의 0.12 s/12,000 midpoint 단계를 새로 실행했다. 비교 상태는 {'PASS': 15, 'FAIL': 0}다. 새 CSV와 초기/최종 NPZ는 [low_order](postprocess/low_order/)에 있다. 이 재실행은 본 담당의 주 계산이며 독립 검산이라고 부르지 않는다. 별도 담당의 원시 parser 검사는 [independent_checks](independent_checks/)를 참조한다.

본 경량 재계산의 경과시간은 20.915 s, 프로세스 peak RSS는 104.49 MiB였다. 이후 source-h-form 재검산과 thermal CLI 재실행은 별도 manifest/로그로 남겼다. heavy 실행 시간·메모리는 총괄의 [공통 큐 기록](../../Shared/C6_Verification/resource_pilot/jobs/)이 권위다.

원래 thermal CLI를 새 폴더에 실행하여 화학 243행, 벽 729행, 에너지 조합 6561행을 다시 계산했다. 음의 잔여 현열 조합 2406행도 보존했다. 앞선 2개 실제 후보만의 부분 재계산은 thermal_conditional에 보존하고, baseline_proxy까지 포함한 원래 범위는 [thermal_full_p5_recomputed](postprocess/thermal_full_p5_recomputed/)로 구분했다. 이 온도/연료 시나리오는 실제 운전점 또는 수명이 아니다.

## 에너지·표현·시간창

coarse 1728셀의 401시점/0–20 ms를 스트리밍했다. 소비한 필드 2003개는 archive manifest SHA와 일치했다. G는 E−h0M 장부이고 Ea는 양의 quadratic norm이다. 최종 G=3.21012123e-05 J, Ea=2.51777313e-05 J, T0∫rho*s′=6.9249628e-06 J로 두 값을 동일시할 수 없다.

초기 이상 p′ strict 비교는 232/1728셀에서 FAIL이며 최대 차이는 4.93609531e-09 Pa다. 반면 정확한 `.14g` 저장 재구성은 모든 p/T 셀과 일치한다. 오프라인 `.17g` double round-trip은 저장 방식의 새 진단이며 과거 FAIL을 삭제하지 않는다.

20 ms RMS/100 Hz projection은 [고정 시간창 결과](postprocess/finite_window_contract_consistent_v2.csv)에 있다. C=(1/T)∫p′exp(−iωt)dt와 one-sided projected amplitude2|C|를 구분했다. 초기 C6 표의 real/imag가2C였던 표현 불일치는 [정규화 감사](postprocess/finite_window_normalization_audit.json)에 보존·교정했으며 RMS/위상/상대 변화와 에너지 판정은 영향이 없다. 자유 위상 이동/진폭 맞춤은 없다. 짧은 기록의 mode/decay·정밀 주파수, 실제 hot 평균 추력, GCI는 적격성이 없다. source EEqn의 h/K/p 항, viscous-work 누락, 실제 RR와 입력 반올림 차이, BDF2/끝점 적분의 범위는 [에너지·연결 감사](ENERGY_AND_COUPLING_AUDIT_KO.md)에 유도했다.

## 형상·물리·미정 입력

기존 CFD는 minimum_change의 직선화 5° wedge 냉간 대리다. 실제 유로 geometry/mesh는 별도 담당의 [geometry](geometry/) 자료에 연결한다. 실제 U-bend·mouth 방향·방사/벽 손실 또는 실제 6port/reed 상태를 포함한 유동으로 승격하지 않는다. 기준 production v2512 도구 경로는 차단되어 v1912는 역사적 재현과 analytic 검증에만 사용했다.

[입력·가정·측정 요청 대장](input_ledger.json)에 실제 연료/분사기/화염 응답/열경계와 계측 불확실성 요청을 분리했다. 실제 연료를 임의 기체 연료로 치환하지 않았다. 평균 연료 공급·진화된 열방출/압력·손실·금속 열 drift가 닫힌 자립 hot cycle은 계산하지 않았다. 실제 점화·운전 시험도 수행하지 않았다.

## 보존과 재현

입력→기하/mesh→equation/BC→raw→QOI 연결은 [source ledger](postprocess/source_ledger.json), 각 execution_manifest 및 copied-case manifest에 SHA로 남겼다. [과거 gate](historical_gates/c5_integrated_gate_results.json)와 새 [4종 상태 표](status_table.json)는 분리했다. C1–C5/ThreeJS/archive를 stage·commit·push하지 않았다.

[정확한 명령과 재개 범위](reproduce/COMMANDS_KO.md). 새 native 결과가 추가되면 `python Valveless/C6_Verification/reproduce/write_reports.py`로 이 표를 갱신한다. 임의 while-not-PASS 실행은 없다.

## 수학 관 검증·재시작의 실제 결과

일관된 exact isentropic simple wave의 50/100/200 axial-cell 파형 오차는 p가0.2050/0.05478/0.01603%, U가0.25995/0.06847/0.01876%였다. 0.4 ms의 직접 analytic 비교이며 위상/진폭 맞춤은 없다. N100의 dt 절반도 통과했다. source h-form energy의 공간 변화는 단조 감소하지 않아 에너지 GCI는 부적격이다. 이 고정 관 검증은 실제 U/6port 유로 또는 GCL/ALE 검증이 아니다.

[계산한 관 정련 그림](postprocess/figures/native_refinement.png) · [G/Ea 차이 그림](postprocess/figures/G_vs_Ea_cold_surrogates.png) · [그림 입력·출력 SHA](postprocess/figures/figure_manifest.json). 그림의 단위/시간/대리는 각 축과 caption에 표시했다. G와 Ea가 가까운 구간도 일반적인 동일성의 증거가 아니다.

연속200과100+100 재시작은 primitive/phi 동등성 **FAIL**이다. 최대 p 차이0.000770384 Pa는 사전1e-6 Pa 한계를 넘었고 U/T/rho/phi도 실패했다. 최종 G 차이만 작다는 사실은 이를 대체하지 않는다. checkpoint는 U_0/p_0/rho_0/phi_0와 시간 index100을 보유하지만 h_0/T_0는 없었다. 정확한 원인은 추가 oldTime/auxiliary source 추적이 필요하며, 이 결과에서 장기 또는 coupled 재시작 동등성을 주장하지 않는다. 각 엔진의 새20 ms는 중간 재시작 없이 연속 실행했다.
