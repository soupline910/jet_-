독립 V&V는 원래 baseline 4074f119b0a5ab248ac49bd7eab3a0234c9f9a41의 저장 필드·상태를 별도 파서/식으로 검산했다. C1–C5·ThreeJS·archive는 수정하지 않았으며 stage/commit/push를 하지 않았다. 계산 전에 CHECK_CONTRACTS와 각 addendum의 SHA256를 고정했고, 방법 변경 사유와 기존 결과를 보존했다.

| 엔진/범위 | case | execution | numerical | model_applicability | experimental_validation |
|---|---|---|---|---|---|
| Valveless | coarse | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE |
| Valveless | medium | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE |
| Valveless | fine | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE |
| Valveless | medium_half_dt | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE |
| Valved | coarse | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE |
| Valved | medium | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE |
| Valved | fine | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE |
| Valved | medium_half_dt | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE |
| native tube | tube_simplewave_n100_half_dt | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| native tube | tube_simplewave_n100 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| native tube | tube_simplewave_n200 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| native tube | tube_simplewave_n50 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| native tube | tube_uniform_n50 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| thermal coupon | C6_conduction_n16 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| thermal coupon | C6_conduction_n4 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| thermal coupon | C6_conduction_n8 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| thermal coupon | C6_expansion_n16 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| thermal coupon | C6_expansion_n4 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| thermal coupon | C6_expansion_n8 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |
| Valveless | restart_replay | COMPLETED | FAIL | APPLICABLE | NOT_APPLICABLE |
| Valveless | exact_execution_replay | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE |
| Valved | oneway_storage_replay | COMPLETED | INSUFFICIENT | CONDITIONAL | NOT_AVAILABLE |
| Valved | exact_execution_replay | COMPLETED | FAIL | CONDITIONAL | NOT_AVAILABLE |

Turbojet 저장상태 산술 및 국소 residual 수렴은 PASS이고, strict root coordinate는 역사적 13/27 FAIL을 재현했다. Jacobian 보정은 residual이 허용하는 좌표 차이를 설명하며 역사적 기준을 낮추지 않았다. [Turbojet 독립 보고](../../../Turbojet/C6_Verification/independent_checks/REPORT_KO.md)를 참조한다.

Pulsejet 8개 원시 case는 일반 질량/total-enthalpy 장부 PASS와 음향 규모 FAIL을 분리했다. nominal R형, source h형, 양의 이차 음향 에너지를 혼동하지 않았다. 초기 ideal-Gaussian strict FAIL과 executed .14g exact PASS도 별도다. [Valveless](../../../Valveless/C6_Verification/independent_checks/REPORT_KO.md), [Valved](../../../Valved/C6_Verification/independent_checks/REPORT_KO.md)에 원시 수치·재현 명령이 있다.

Native 주기 관 검증은 설치 v1912의 고정 격자 수학적 문제이다. 자체 characteristic Brent 해와 Gauss16 conservative cell mean으로 비교했으며 producer analytic CSV를 참값으로 삼지 않았다. GCL/ALE, actual engine, 실험 검증으로 승격하지 않았다. 저장 corrected-state BDF 합계도 모든 PIMPLE stage 및 실제 face interpolation의 보존 증명과 구분했다.

Native 최종 표의 에너지는 literal Cp와 rho*h−p 저장항을 직접 쓰는 별도 frozen addendum 기준이다. nominal R형의 이전 계산·FAIL도 원문 파일에 보존했다. 특히 half-dt의 nominal R형 에너지 FAIL을 숨기지 않았으며, source h형은 같은1% 기준을 적용했다. [native_source_h_assessment.json](../../../Valveless/C6_Verification/independent_checks/native_source_h_assessment.json)에 두 방법 상태가 함께 있다.

100+100-step restart는 p/T/U/rho/phi 모두 사전 동등성 기준을 위반해 FAIL이다. G_h 차이 기준 PASS로 이를 대체하지 않았다. 보존된 checkpoint의 p_0/rho_0/U_0/phi_0는 있으나 h_0/T_0는 없어 thermal oldTime 재구성·사용의 충분성이 입증되지 않았다. 긴 continuation 주장은 차단한다.

6개 CalculiX synthetic conduction/expansion coupon은 독립 .inp/.frd/.dat 파서와 해석해로 PASS다. 출력 node/element connectivity·양의 Gauss Jacobian도 확인했다. 이는 실제 엔진 열부하·재료·지지·수명 검증이 아니다. Valved one-way/raw seat-cell 장부는 별도 NPZ row-stream parser로 재계산했으며 threshold 부재로 INSUFFICIENT다. 작은 acoustic storage residual을 실제 finite-storage thermodynamic valve나 FSI closure로 승격하지 않았다.

원본 fingerprint 3개와 선택 20개 입력/manifest/result의 baseline bytes 일치를 확인했다. Pulse raw 총16,098개 소비 파일은 원본 manifest와 SHA 일치했고 h형 재검산의 중복 원시 파일 hash도 일치한다. 압축 part 자체의 재검증은 이 checker의 범위가 아니다.

자원은 최초 total memory.current가12GiB 상한을 넘어 heavy admission이 불가능했던 점을 확인했다. 프로젝트 regular file의 clean cache advisory 후 실제 사용량을 다시 측정한 방식은 cgroup 우회가 아니다. 사용량에서 cache를 차감하지 않았다. 가능한 job 기록의 memory/disk admission과 live sample을 별도 재계산했다. 이전 supervisor의 일부 최종시각 메타데이터 오류는 원문 보존+correction receipt로 남아 있다. [resource_audit.json](resource_audit.json)에 현 code 점검 범위와 검증하지 못한 제어 경로가 명시된다.

재현 요약: 각 엔진 독립 보고의 명령을 실행한 뒤 `python Shared/C6_Verification/independent_checks/summarize_independent.py`로 보고서를 갱신한다. 모든 raw hash 경로와 4종 상태는 [independent_summary.json](independent_summary.json), 사전 계약은 이 디렉터리의 `*_CONTRACT*.json` 및 addendum에 있다. 실제 연료·화염·열경계·재료·구조 지지·measured map·동일 제작본 계측의 부재는 원시 산술 일치로 해소되지 않는다.
