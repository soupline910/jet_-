# Turbojet C6 실행·실패 진단

원본 C5의 **저차 수치와 작은 CFD 실패를 실제 재현했으며 전체 엔진 성능은 미입증**이다. C5-R1.3 입력·명목27근·민감도37근은 새 C6 계산과 정확히 일치한다. 원본 최소 CFD는 같은 시점·같은 음의 온도로 실패했고, dt 절반/PIMPLE outer4 두 시험도 실패했다. 최소/확대 후보의 명목1100K 축동력 부족은 각각4.486/9.715kW다. S3 잔류선회와 S4 저속저장소 사이17.59/13.05kPa 정압 회복은 여전히 입증되지 않았다. 기존 독립 root-coordinate strict13/27 FAIL과9건 negative-T CFD FAIL을 그대로 보존한다.

기준은 `4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`; 공유 입력 SHA256는 `4efaf0a9392704611e7d11cc54700beeff8bbe1e4c341bf5e0fe0059f56ce2da`다. 작업 범위·소유권은 [OWNERSHIP_KO.md](OWNERSHIP_KO.md), 사전 기준은 [qoi_contracts.json](qoi_contracts.json), [root_diagnostic_contract.json](root_diagnostic_contract.json)이다. 원본 C1–C5/ThreeJS/원시 archive를 수정하지 않고 이 C6 경로에만 새 Turbojet 결과를 작성했다. 공통 자원/큐·독립 V&V·형상/구조는 각각 담당 증거를 따른다.

| 분기/후보 | execution | numerical | model_applicability | experimental_validation | 범위·근거 |
|---|---|---|---|---|---|
| 기존 matching 새 실행, baseline/minimal_change/performance_candidate | COMPLETED | PASS | CONDITIONAL | NOT_AVAILABLE | 동일 producer 산술 재현.27 nominal,63 sensitivity 중37근. [비교](postprocess/matching_replay_comparison.json), [raw](raw/matching/results.json) |
| nozzle 방정식/초크 분기 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE | 임의 수학 fixture, 최대 상대오차5.21e-16. [결과](postprocess/nozzle_algebra_check.json) |
| 원래 strict 근 좌표 기준 | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE |13/27 FAIL 보존; 독립 국소근과 저장근의 별도 정확도. [진단](postprocess/root_diagnostics.json), [역사 대장](historical_gates.json) |
| S3→S4 feed, 최소/확대 | COMPLETED | INSUFFICIENT | CONDITIONAL | NOT_AVAILABLE | 속도·정압·각운동량 closure 없음. [feed](postprocess/S3_to_S4_feed_diagnostics.json) |
| 원본1,000셀 raw/source forensic | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE |2338번째 attempted step 음의 old-T 인수. [감사](postprocess/negative_T_forensics.json) |
| 최소 CFD 원본 정확 재현 | FAILED | FAIL | CONDITIONAL | NOT_AVAILABLE | 동일2338번째 attempted step·−2.661K. [실행/원시 대조](postprocess/retry_execution_summary.json) |
| 같은 baseline mesh·dt 절반 | FAILED | FAIL | CONDITIONAL | NOT_AVAILABLE |14.187805µs·−50.363K, 해소 안 됨. [job](../../Shared/C6_Verification/resource_pilot/jobs/C6_T_NEGT_DT_HALF.json) |
| 같은 baseline mesh·outer2→4 | FAILED | FAIL | CONDITIONAL | NOT_AVAILABLE |10.565387µs·−27.929K, 해소 안 됨. [job](../../Shared/C6_Verification/resource_pilot/jobs/C6_T_NEGT_OUTER4.json) |
| actual maps/회전단/전체 추력 | MISSING_INPUT | NOT_ASSESSED | UNDETERMINED | NOT_AVAILABLE | 실제 map/NGV/load/씰 자료 미확보. 공급된 CAD 누락을 뜻하지 않음; 미준비 production/mesh 경로도 별도 의존성 |
| 실제 연료/분무/화염·열간수명 | MISSING_INPUT | NOT_ASSESSED | UNDETERMINED | NOT_AVAILABLE | 실제 fuel/injector/heat/material 입력 필요 |
| CFD GCI 적격성 감사 | COMPLETED | INSUFFICIENT | CONDITIONAL | NOT_AVAILABLE | 실패한 upstream 수치해를 감사해 GCI_INELIGIBLE로 판정. 새 refinement/GCI 추정은 미실행. [적격성 근거](postprocess/GCI_eligibility.json) |
| sliding/deforming/GCL_ALE | TOOL_BLOCKED | NOT_ASSESSED | UNDETERMINED | NOT_APPLICABLE | 채택 생산 도구/이동 검증 deck·discrete flux 검산 경로가 미준비여서 미실행. CAD/하드웨어 입력 누락이나 자원 거절을 뜻하지 않음 |

COMPLETED는 해당 실행/coverage의 종료이며 physical PASS가 아니다. 수치값·bool을 gate 개수로 집계하지 않는다. 모든 producer node는 실행 종료 또는 종류를 구분한 blocker/의존성을 갖는다. 실제 연료·map·재료 자료의 `MISSING_INPUT`과, 해석자가 생성하지 못한 검증 deck/field를 구분한다.

GCI 감사는 기존3개 새 실행이 모두 실패했고 역사적3격자/각 후보에도 수용 가능한 해가 없음을 확인해 완료했다. 양의 보존해·분리된 iterative/time 오차·유효한 systematic spatial sequence가 없으므로 observed order/GCI 추정값은 null이다. 이것은 필요한 사용자 CAD가 없다는 뜻이 아니라 upstream 계산이 생성하지 못한 수치 전제조건이다. 이동격자 GCL 검증은 별도 수학 fixture로 준비/실행하지 않았다. [공통 production 도구 경로](../../Shared/C6_Verification/tool_lock.json)의 v2512 배포 요청은 proxy403이었고 채택할 지원 대안의 설치·회귀/이동 fixture·discrete swept-flux 출력 경로도 준비되지 않았다. 이 초기 stationary/history campaign에서 남은 해석자 작업으로 기록하며, 자원 admission 거절·예산 소진이나 공급 CAD 누락을 이유로 제시하지 않는다. 재개 의존성/typed blocker는 [완료 manifest](completion_manifest.json)에 있다.

저차 계산은 원래 Python stdlib solver를 새 출력으로 실행했다.25.2954초, 직렬 child maxRSS49,152KiB였다. source numeric blocks의 `cases`, `attempts`, `sensitivities`, `sensitivity_cases`, `geometry_only_equal_coefficients`가 원본과 정확히 같다. 새 결과 파일 SHA256는 timestamp/path 때문에 원본과 다르며 동일 파일이라고 부르지 않는다. `--quick`을 쓰지 않아 실제65개 matching 시도와13개 TIT-shaft 탐색을 실행했다.13개 모두 명목 탐색영역의 zero-external-shaft 근이 없다. 이는 전 영역의 물리적 불가능 증명이 아니다. `/usr/bin/time`가 없어 첫 launcher만127로 실패했고, 설치 없이 subprocess/resource 방식으로 실행했다. [실행 비용](logs/matching_execution.json), [실패 launcher](logs/matching_launcher_failed.json)에 보존했다.

|1100K 대표 조건부 근 | actual N rpm | 공기 kg/s | compressor kW | turbine shaft kW | 외부 shaft kW |
|---|---:|---:|---:|---:|---:|
| minimal_change |52000|0.160398784|18.639669|14.303780|4.485889|
| performance_candidate |48000|0.164905291|21.929203|12.364555|9.714648|

같은 N/기하의 성능 비교가 아니라 각 후보 원래 기준 회전수의 조건부 연결 근이다. η/slip/loss/CdA는 미교정이다. 수지 폐합·nozzle algebra 검사는 실제 맵·자립·실물 추력·운전 rpm의 근거가 아니다. 모든 종래 엔진 수치는 [원시 CSV/JSON](raw/matching/run_summary.json)에 남겨 source-to-result를 추적할 수 있다.

근 좌표 차이는 다음처럼 분리했다. 원래 F의 별도 식을 이용한 국소 진단이므로 **새 독립 checker라고 부르지 않는다**. 각27근에서 상대±0.3%/±1%를 포함한5개 seed를 새로 풀었다. 총135시도 중128개가 scaled residual≤1e-9를 충족했고,7개는 모델 범위/내부 bracket에서 제외됐다. SciPy success flag는125개이며, 나머지3개는 작은 residual과 solver flag를 분리해 기록했다. 각27근마다 유효 수렴값은 한 국소 cluster로 모였다. 두 capacity residual을.1kg/s, mdot를.1kg/s, p6를100kPa로 스케일한 Jacobian의2-norm condition은3.209–825.475였다. 세 중심차분 간격에서 비특이 Jacobian을 얻었다. local simple-root 근거이며 전역 multiple/tangent root 부재의 증명이 아니다.

저장근의 scaled capacity residual은 최대1.092e-7였고, `−J⁻¹F`가 새 국소근 이동을 상대6.66e-7 이내로 설명했다. 원래 nested bisection은 capacity residual에서 먼저 멈추며, residual tolerance와 strict 좌표 tolerance가 서로 다른 계약이다. 현재 불일치는 그 stopping/잔차 전파와 일관된다. JSON에 저장된 binary64 mdot/p6는 정확히 roundtrip된다. 가상 `.14g` p6 손실은 최대4.86e-9Pa로, 이 root의 원래 상대 좌표 허용치보다 훨씬 작다. pulse acoustic p′의1e-9Pa strict serialization FAIL과 혼동하지 않는다. 기존13/27 FAIL은 새 풀이의 수렴으로 삭제하지 않았다.

S3→S4에는 새 회복률·장치·총압손을 넣지 않았다. [actual saved-state packet](raw/matching/common_interface_state_packet.json)은 S1–S5의 기하·단위·프레임·면적과 unknown/null을 남긴다. 두 대표근의 C 잔류 Uθ는144.459/124.719m/s이며 잔류 선회 운동에너지 flux는1.674/1.283kW다. D는 같은 Pt/Tt에서 Uθ=0의 저장소를 쓴다. 암묵 정압 회복률은 남은 total−static head의99.853%/99.967%다. mass/total enthalpy 수지가 작아도 각운동량/벽토크/혼합손실 closure가 생기지 않는다.

실제 C의 p/T를 원래 transverse reservoir 오리피스 식에 넣으면 nominal liner 정압보다13.980/10.940kPa 낮다. 그 법칙은 downstream≥upstream이면 forward flow를0으로 반환하므로 실제0유량/역류를 예측했다고 쓰지 않았다. 같은 flow를 맞춰 liner 정압을 다시 풀어도 nominal S5보다11.876/9.499kPa 낮다. 이것은 접속 가정의 부족을 드러내는 민감도이며 새 matching point·물리적 상하한·수정안이 아니다. source scalar swirl은 r분포가 없어 실제 ∫ρUn rUθdA와 벽토크를 null로 남긴다.

CFD의 정확한 작은 사례는 원래9건 중 공통 최소 크기1,000셀의 `baseline/100x10`을 골랐다. baseline은 원본 개념의 S2→S3 대체 부분영역이다. [원시71개 member](postprocess/raw_source_hash_checks.json)는 모두 archive manifest의 크기/SHA256와 일치했다. 필요 raw가 이미 원래 경로에 있어 중복 복원하지 않았다. 최대 비직교성83.7888°/skew2.7467은 mesh 통과와 별도로 기록했다. 총괄 queue에서 native uniform/관 검증 pilot 뒤, 미리 준비한0/constant/system/mesh를 재생성 없이 사용했다. 각 job 시작 때 총 cgroup 약3.73–3.76GiB와 보수적 증가256MiB는12GiB admission 상한 안이었다.

| C6 새 native run | 바꾼 인자 | 완료 step | fatal attempted time µs | fatal old-T K | wall s | sampled process-group peak MiB |
|---|---|---:|---:|---:|---:|---:|
| EXACT_RUN1 | 원본 그대로 |2337|11.762797|−2.661033|13.9833|97.05|
| DT_HALF | dt/2 |5639|14.187805|−50.363240|35.5219|96.52|
| OUTER4 | nOuterCorrectors2→4 |2099|10.565387|−27.928537|24.1261|97.48|

세 job 모두 solver abort이며 수치 FAIL이다. exact 재현은5개 saved 시간의45개 수치 field 파일이 원본과 바이트 단위로 같고, fatal 온도/step/time도 같다. 새 두 variant는 각각 한 수치 인자만 바뀌었고 실행 뒤 모든0/constant/system/metadata hash가 사전 manifest와 일치했다. dt/2가 실패 시점을 늦추고 outer4는 앞당겼지만 어느 쪽도 양의 해를 만들지 못했다. 이3점으로 시간 수렴·단일 원인·최적 수치법을 확정하지 않았다. 원본1회+variant2회 한도를 사용했으며 추가 retry는 하지 않았다.

첫 queue launcher는 축약 ID만 전달되어 solver 시작 전2로 끝났다. 올바른 전체 상대 경로의 RUN1은 원래 launcher에서도 지원됐으므로 이 preflight는 CFD 재현 횟수로 세지 않는다. 이력은 [metadata correction](../../Shared/C6_Verification/resource_pilot/metadata_corrections.json), [launcher 원본/현재 hash](reproduce/launcher_versions.json)에 있다. 그 뒤 추가한 절대 경로 prefix 정규화는 실행 adapter 변경이며 CFD case-input 변경과 구별한다. source/mesh/input의 정확 복사 hash와 post-run 대조는 [case manifest](postprocess/reproduction_cases_manifest.json), [retry 결과](postprocess/retry_execution_summary.json)가 연결한다.

초기 내부장에는 음의 T가 없고 Tt 복원 오차는6.48e-11K, 등엔트로피 p 복원 오차는1.33e-7Pa 이하였다. 저장된 다섯 후속장도 p/rho/T가 양수다. 그러나 cold402.511K total-inlet 사례에서 마지막 saved10.001899µs 장의 Tmin223.447K/Tmax891.090K·최고속도678.760m/s로 악화됐다. 고온 셀의 vertex-average 위치는 x149.24mm/r78.18mm로 급격한 굽힘 근처다. 실제 cell-volume centroid라고 부르지 않는다. 출구는 모든 saved 시간에서10면 중8면이 reverse flux다. 초기 static field와 fixed outlet의 불일치가 transient를 일으킬 수 있으나 이것만으로 수치 붕괴의 단일 원인이라고 확정하지 않았다.

2337개 완료 step 뒤11.762797µs의2338번째 attempted step, 첫 PIMPLE outer의 h solve 직후 old-temperature 인수−2.661K로 abort했다. 마지막 h linear residual은3.83e-12다. [v1912 source](source_evidence/EEqn.H)는 h+explicit K−dpdt 방정식을 풀고 pressure corrector 전에 thermo.correct를 호출한다. [thermoI.H](source_evidence/thermoI.H)의 `Negative initial temperature T0`는 time0 초기장이 아니라 역산기에 넘긴 기존 T를 뜻한다. hConst `limit(T)`는 T를 그대로 반환하므로, 이전 역산이 negative T를 반환한 뒤 다음 호출에서 탐지될 수 있다. 원래 raw에는 fatal 셀/경계와 매-step Tmin이 없어 **최초 비물리 셀·정확한 생성 시점은 unknown**이다. 이 위치를 임의로 특정하지 않았다.

saved rho/p/T의 effective R은287.0002571로 공유 intent287과 약8.96e-7 상대차가 있다. 이 작은 상수 convention 차이와 급격한 온도 붕괴를 분리했다. 현재 근거는 높은 비직교성·강한 선회·kinetic/pressure-work coupling/초기-출구 transient의 결합 문제를 가리키지만 단일 원인은 아직 미확정이다. 실제 두 retry는 시간오차/결합 지연만으로 실패를 해소하지 못함을 보였다. 물리 경계·mesh·모델을 바꾸거나 T를 clip하지 않았다.

이 source는 verified1912.200626 upstream tar와 실제 역사 binary1912 patch200626에 연결된다. [tool/source lock](source_evidence/tool_source_lock.json)은 tar·dsc·deb·binary hash를 보존한다. Debian patch/컴파일러/ABI까지 source-to-binary 재현을 했다고 주장하지 않는다. v1912는 실패 재현용이다. v2512 주 기준 후보의 설치/회귀 여부는 [공통 tool ledger](../../Shared/C6_Verification/tool_lock_initial.json)와 구별한다.

후속 cold 성능/GCI는 uniform/duct 수치 검증→radial diffuser→return 분해→양의 상태/보존·정상성→dt와3공간격자의 순서로만 재개한다. 현재9개 failed grid에서 order/GCI나 정상 압력회복을 계산하지 않는다. 저장 endpoint로 substep 에너지 수지를 증명하지 않으며 raw rotating CFD torque도 없다. 실제 제작본 map·S3/S4/홀 crossflow·seal/injector/fuel/material/heat 정보는 [MISSING_INPUT_KO.md](MISSING_INPUT_KO.md)에 연결했다. 30kg/15m/s/600초/50만원은 현재 요구가 재확정되지 않아 별도 null/역사 요구로 유지한다.

재현/재개 명령과 자원 조건은 [REPRODUCE_KO.md](reproduce/REPRODUCE_KO.md), geometry/mesh/BC/원시 provenance는 [대응표](boundary_model_correspondence_KO.md), 원본 gate는 [historical_gates.json](historical_gates.json)에 있다. [새 gate](new_execution_gates.json)와 [완료 manifest](completion_manifest.json)는 독립 V&V·형상 담당의 결과와 구별한다. `independent_checks/`의 별도 담당 검산과 최종 Astra-high 검토/해소 여부는 총괄 review ledger를 따른다.

ASTRA-R1-001의 상태 의미 지적을 반영한 변경 전/후와 보호된 계산 결과 hash 대조는 [담당 응답](review/ASTRA-R1-001_response.json)에 보존했다. 이 수정은 상태·blocker·의존성 보고만 바꿨고 solver를 다시 실행하거나 원시 수치 FAIL을 변경하지 않았다. reviewer의 해소 재판정은 별도다.
