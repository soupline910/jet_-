Turbojet C5-R1.3의 저장 raw_point/station 27개를 독립 식으로 재계산했다. frozen shared 및 compressor/diffuser/burner/turbine/nozzle 가정을 공유하므로 이 비교는 실험 검증이 아니다.

고정 저장상태 산술은 PASS, 3개 근접 seed의 국소근 residual 수렴은 PASS이다. strict 좌표 비교는 13/27 FAIL로 역사적 13/27 FAIL을 그대로 재현했다. 최대 상대 좌표차는 2.3175008e-08이며 작은 residual이 이를 PASS로 바꾸지 않는다.

차원 없는 좌표 (m/0.1kg/s, Pt6/1e5Pa) 및 잔차(두 capacity residual/0.1kg/s)의 Jacobian을 중앙차분 1e-5/1e-6/1e-7로 검사했다. 최대 condition number는 817.65047이다. FAIL은 condition number가 약3–20인 경우에도 있어 모두 ill-conditioning 때문이라고 할 수 없다. J 역행렬로 예측한 residual→좌표 보정은 실제 국소 재수렴 차이와 약2e-15 이내에서 일치한다. 이는 동일 단순 국소근 정합성 근거이며 전역 유일성·모든 설계의 근 부재 증명이 아니다.

원시 저장상태 whole-energy 잔차의 최대 절대값은 5.8207661e-11W, gross 절대 항 합으로 나눈 최대값은 3.2977285e-16이다. 역사적 max(|input|,|output|,1W) 분모와 gross 분모를 둘 다 보존했다. 질량·축일·Omega와 토크·station enthalpy도 저장했다.

baseline은 원문 status대로 geometry-only/unassessed의 가상 surrogate 비교이고, minimal_change 및 performance_candidate와 identity를 분리했다. S3 residual swirl이 S4 reservoir로 전달되지 않는 정압 회복 문제도 각 case에 기록했다. 실제 압축기/터빈 map·NGV/터빈·회전 CFD torque·계측이 없어 자립운전, 실물 추력, 허용 rpm, 수명 PASS를 부여하지 않았다.

재현: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python Shared/C6_Verification/independent_checks/turbojet_saved_state_replay.py`

근거: [saved_state_replay.json](saved_state_replay.json).

독립 .inp/.frd/.dat 파서로 synthetic conduction/expansion6개를 해석해와 비교해 PASS를 확인했다. 이는 실제 엔진 열·구조 검증이 아니다. [thermal_coupon_replay.json](thermal_coupon_replay.json).

새 selected baseline100x10 exact·dt/2·outer4의 저장 필드와 native 원문 로그를 독립 파서로 확인했다. 이전 저장 p/T/rho는 모두 양수·finite이며 mesh 체적도 양수다. 그 다음 미저장 step의 thermo iteration은 각각T0=-2.661/-50.363/-27.929K에서 native nonzero abort하여 세 실행 모두 FAILED/FAIL이다. Source 입력21개는 raw manifest8개와 baseline git-tracked13개로 identity를 검증하고 numerical 단일 변경을 확인했다. 원시 manifest 미포함을 처음 FAIL로 분류한 진단본·코드도 보존했다. unique root cause나 최초 비물리 공간 위치는 추정하지 않았다. [negative_temperature_replay.json](negative_temperature_replay.json).
