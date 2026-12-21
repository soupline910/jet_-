# C6 기존 설계 검증 캠페인

기준은 `main 4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`이다. 기존 형상·계산을 조사하고 가능한 재실행과 독립 원시 검산을 수행했다. 실제 엔진의 작동·추력·수명은 확정되지 않았다. C1–C5/P5·ThreeJS·원본 archive를 보존하고 **로컬 C6 폴더에만** 새 결과를 만들었다.

읽는 순서:

1. [통합 결과와 한계](REPORT_KO.md)
2. [엔진/분기별 네 가지 상태](STATUS_TABLE_KO.md) · [기계 판독 DAG](progress_state.json)
3. [Turbojet 보고서](../../Turbojet/C6_Verification/REPORT_KO.md) · [Valveless 보고서](../../Valveless/C6_Verification/REPORT_KO.md) · [Valved 보고서](../../Valved/C6_Verification/REPORT_KO.md)
4. [독립 검산](independent_checks/REPORT_KO.md) · [최종 Astra 검토 기록](review_log/README_KO.md)
5. [실측 자원/실행 비용](resource_pilot/REPORT_KO.md) · [재현·재개 방법](REPRODUCE_AND_RESUME_KO.md) · [남은 입력과 측정](NEXT_INPUTS_KO.md)

| 근거 | 위치 |
|---|---|
| 실제 실행 지시 원문 | [input/EXECUTION_PROMPT_KO.txt](input/EXECUTION_PROMPT_KO.txt) |
| 기준 SHA와 원본 보존 | [BASELINE.json](BASELINE.json), [preservation_audit.json](preservation_audit.json) |
| 입력과 과거 목표 | [input_ledger.json](input_ledger.json), [common_interfaces.json](common_interfaces.json) |
| 설치판·바이너리·source | [tool_lock.json](tool_lock.json), [source_ledger.json](source_ledger.json) |
| 사전 판정 계약과 정의 변경 이력 | [qoi_contracts.json](qoi_contracts.json), [predeclared_gates.json](predeclared_gates.json) |
| 기존/새 판정 분리 | [historical_gates.json](historical_gates.json), [new_execution_gates.json](new_execution_gates.json) |
| 실행 명령·원시 로그·자원 표본 | [resource_pilot/jobs](resource_pilot/jobs), [campaign_manifest.json](campaign_manifest.json) |
| 새 자료 파일 해시 | [artifact_manifest.json](artifact_manifest.json), [SHA256SUMS](SHA256SUMS) |

기존 Blender는 각 엔진 보고서의 원본 경로로 연결된다. 이번 작업은 제작 변경 지시가 아니므로 새 엔진 형상·ThreeJS·제작 확정 도면을 만들지 않았다. 대신 저장 Blender를 새 프로세스로 열어 실제 삼각형·단위·특징과 표시/물리/유체 역할을 감사했다. 그림은 실제 계산의 해당 조건만 나타낸다.

`COMPLETED`는 실행 또는 감사가 끝났다는 뜻이다. 수치 `PASS`, 모델 적용성, 동일 제작본 실험 검증은 서로 다른 판정이다. 단순 문제의 통과를 엔진 검증으로 합산한 성공률은 제공하지 않는다.
