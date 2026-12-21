Valved의 독립 검산은 기존 제작 설계의 작동 판정이 아니라 저장된 cold fixed-open straight-wedge 결과의 수치 검산이다. 별도 ASCII 파서와 cell-local 삼각분할 체적 적분을 사용했으며 producer/checker 함수를 import하지 않았다.

후보는 frozen cold_cfd.selected_candidate=minimum_change이다. acoustic_layout 및 baseline_proxy를 이 CFD 결과로 대신 평가하지 않았고, baseline_proxy를 원래 완성 제작본으로 승격하지 않았다.

| case | 질량 잔차/gross % | 일반 에너지/gross % | 역사적 G_R/A0 % | 직접 h형 G_h/A0 % | 음향 규모 판정 |
|---|---:|---:|---:|---:|---|
| coarse | 0.004418715 | 0.004347818 | 12.35543 | 12.35463 | FAIL |
| medium | 0.004148036 | 0.004084882 | 11.22021 | 11.21897 | FAIL |
| fine | 0.005210719 | 0.005146885 | 11.48333 | 11.48214 | FAIL |
| medium_half_dt | 0.004111541 | 0.004080431 | 5.51711 | 5.515707 | FAIL |

각 case 401개 저장시각, 0–20ms를 모두 읽었다. 소비 8,049개 파일(951,070,988 bytes)은 모두 원본 manifest SHA256와 일치했다. 저장 scalar 및 history 산술도 모두 사전 rtol1e-8/atol1e-9 기준 내였다. 이 checker에서 compressed archive part 자체를 다시 검증했다고 주장하지 않는다.

1% acoustic-scale FAIL은 gross total-enthalpy 에너지 PASS와 구분해 보존했다. G_R=E−h0M+constant와 양의 이차 음향 에너지 A는 일반적으로 같지 않다. h형 저장항은 설치 EEqn의 rho*h−p를 직접 써 nominal R 치환 영향을 분리했다. 초기 rho는 원시에 없어 p/(nominal R*T)로 유도했다고 명시했으며, 실제 설치 R source 재구성과도 구분했다.

이상적 unrounded 초기 p′와 .14g 저장값의 strict 비교는 모든 case에서 FAIL이다. 실제 .14g 직렬화 재구성은 p/T 모두 exact PASS이다. 양자화 약5e-9Pa를 새로운 1e-9Pa 허용값으로 바꾸지 않았다.

50us 저장 endpoint 사다리꼴 적분은 backward solver의 실제 substep/implicit face flux 수지를 입증하지 않는다. 초기 finite pulse, 1–2 cycle, fixed wedge 및 보존 실패로 GCI를 주장하지 않는다. 대형 total enthalpy로 작은 음향 오차를 가리지 않았다.

재현: 저장소 루트에서 `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python Shared/C6_Verification/independent_checks/raw_field_replay.py --engine Valved`, 이어 `python Shared/C6_Verification/independent_checks/source_matched_energy.py`, `python Shared/C6_Verification/independent_checks/source_h_storage.py`를 실행한다. 원본 C5는 읽기만 하며 결과는 이 independent_checks에 쓴다.

근거: [raw_replay.json](raw_replay.json), [source_h_storage.json](source_h_storage.json), [consumed_files.csv](consumed_files.csv).

새 exact_coarse의 필수 원시2,003개와 effective input은 이전 독립 검산 원본과 바이트 일치하고 actual10,000step/exit0/20ms를 확인했다. 실행 재현과 음향 규모 FAIL을 분리해 보존했다. [exact_execution_replay.json](exact_execution_replay.json).

별도 ZIP/NPY row-stream parser로 기존 one-way handoff gross ratio0.0004738465와 relativeL2~1.00000684를 재현했다. Seat-cell linear acoustic compliance/half-inertance 장부의 작은 잔차는 threshold 부재로 INSUFFICIENT이며 실제 thermodynamic valve/FSI가 아니다. [oneway_storage_replay.json](oneway_storage_replay.json).

원래 minimum_change closed physical GLB의 stop6개만 독립 GLB transform·solid-angle winding 분할로 검산했다. 인접4쌍의 교집합 합2.7912066922567368e-8m³와 개별 체적을 재현했다. 다른 후보·상태 전체의 독립 검증은 아니며, source common-part·용접·접촉 의도가 불명확해 물리 적용성은 UNDETERMINED다. [stop_overlap_replay.json](stop_overlap_replay.json).

새 minimum_change fixed_open 저차 모델만 raw C/M/R/B와 초기·최종 상태에서 검산했다. Dense full eigen·100Hz solve 및12000단계 Cayley binary matrix-power의 최종 상태가 고정 rtol1e-8/atol1e-9 기준 내로 일치한다. 중간 full-state 미저장, producer in-process 실행 manifest만 있는 범위와 다른 후보·closed 미검증을 명시했다. [low_order_endpoint_replay.json](low_order_endpoint_replay.json).

새 dt_half 전체401 저장시각을 독립 재계산했다. 역사적 G_R/A0=6.41442729%, source-h 에너지는 원시 replay JSON에 별도 보존했으며 같은1% 기준 판정을 유지했다. [dt_half replay](new_cases/dt_half/replay.json).

새 outer8 전체401 저장시각을 독립 재계산했다. 역사적 G_R/A0=0.083345585%, source-h 에너지는 원시 replay JSON에 별도 보존했으며 같은1% 기준 판정을 유지했다. [outer8 replay](new_cases/outer8/replay.json).
