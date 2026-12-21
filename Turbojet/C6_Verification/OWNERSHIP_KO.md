# C6 Turbojet 담당과 실행 계약

- 담당: `/root/c6_turbojet`. 이 경로의 `geometry/`, `independent_checks/`는 각각 형상/구조 담당과 독립 V&V 담당 소유다. `Shared/C6_Verification` 공통 입력·큐는 총괄 소유다.
- 읽기 전용 입력: 기준 commit `4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`의 Turbojet C1–C5, Shared/ReviewData, ThreeJS. 기존 파일을 재생성하거나 덮어쓰지 않는다.
- 자체 출력: `raw/matching`, `postprocess`, `cases`, `logs`, `reproduce`, 이 계약·`REPORT_KO.md`·manifest. 주 계산 작성자의 점검은 독립 검산으로 부르지 않는다.
- 의존성: 동결 공유 입력/코드 → 저차 재실행 → 저장 숫자 비교·매칭 조건수/근 진단 → 별도 V&V. archive 해시 → 원시 실패 감사 → 정확한 v1912 도구·자원 admission → 원본 최소 재현 1회 → 단일 인자 variant 최대2회. 형상/도구/연료/재료 미정은 해당 성능 분기만 차단한다.
- 완료 조건: 실제 실행·원시 출력·명령/해시, 원본 historical FAIL과 새 결과 대장 분리, 4종 상태·재개 방법·누락 입력·적용 한계를 문서화한다. heavy job은 총괄 큐 승인 없이는 기동하지 않는다. stage/commit/push하지 않는다.
