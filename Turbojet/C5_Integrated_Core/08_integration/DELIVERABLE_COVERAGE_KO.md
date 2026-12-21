# 요청 사항과 실제 산출물의 대응

이 표는 검토 자료의 위치를 안내합니다. 파일 제공 완료와 물리 성능의 통과는 서로 다른 판정입니다. 품질 상태는 통합/독립 게이트 장부를 따릅니다.

| 사용자 범위 | 실제 위치·증거 | 판정의 한계 |
|---|---|---|
| 기존 자료·AGENTS·HEAD·기준 해시 감사/보존 | `00_audit/baseline_audit.json`, `preexisting_files_sha256.json`, `final_preservation_audit.json` | 지정 BLEND 일치, 기존1432파일/HEAD 재대조. 이전 보고서의 성공 문구와 분리 |
| 총괄+전문6명·소유권·확인 가능한 설정 | `TEAM_KO.md` | 실제 호출의 요청 설정만 기록. 백엔드 미공개 모델 ID/별도 자율 서비스 주장 없음 |
| 과거 목표/요구/가정/미정 입력 | `01_requirements/REQUIREMENTS_KO.md` | 30kg/15m/s/600s/50만원 현재 요구로 재확정하지 않음 |
| 1차 근거·위치·조건·한계 | `03_compressor/sources/`, `04_diffuser/sources.md`, `05_combustor/sources/`, `07_verification/SOURCE_AUDIT_KO.md`, `EVIDENCE_INDEX_KO.md` | 본문 추출/공식 위치 확인; NASA archive 바이너리/그래프 수치 digitize를 했다고 주장하지 않음 |
| 공통 값·측정면·좌표·단위·평균·출처 | `shared/parameters.json`, `parameter_provenance.csv`, `INTERFACES_KO.md`; `02_system/results/common_interface_state_packet.json/.csv` | 같은 전압/전온 전달과 실제 선회/정압 공급의 부족을 구분. 미정은null |
| 압축기/디퓨저/연소실 대안·수지·범위 | 각 `02_system`–`05_combustor/report_KO.md`, 원시 JSON/CSV·계산 코드; `ALTERNATIVES_KO.md` | 맵/계수 가정, 기계·분무·열 미검증. 실제 자립 운전점 아님 |
| 반복 연결·하류 터빈/노즐 제약 | `02_system/integrated_solver.py`, `results/results.json`, `iteration_log.csv`, `infeasible_branches.csv` | Pt/Tt/질량·축일·용량 반복 근. C→D 운동량/정압 회복 부족 별도 공개 |
| full360/표시 절개/유체·재생성 코드 | `06_geometry/candidate/`, `tools/`, `README_KO.md`, `FINAL_GEOMETRY_VERIFICATION.json` | 조건부 물리 메시. 실제 NGV/터빈/베어링/씰/atomizer 미완료 |
| 치수 단면·분해·공기 분배 | `06_geometry/images/dimensions_and_sections.png`, `performance_candidate_exploded.png`, `air_distribution.png`, `backface_cavity_sections.png` | 실제 저장 메시 기반 치수와 가정 분배 목표를 구별 |
| 새 Blender 프로세스 재열기·변환 단위/부품/경계 | E `qa/`, 각 후보 `*_reopen.json`; F `*_export_audit.json`, `*geometry_contract.json`, `*rotor_clearance_screen.json` | 냉간 형상/닫힘/간섭·변환 한정. 밀봉/지지/열간간극·유량 입증 아님 |
| 실제 해석 입력/원시 결과/로그/오차·실패 | `04_diffuser/cfd/cases/`, `failed_attempts/`, `numerical_validation.json`, `cfd_gates_predeclared.json` | 실제9건 모두 실패. GCI/정상 성능/반응·분무·회전 CFD 없음 |
| 독립 식·근·원시 후처리·출처/형상 검토 | `07_verification/README_KO.md`, `report_KO.md`, `gate_results.json`, `run_independent_checks.sh` | 저장 수치 산술PASS와 사전 근 좌표13/27FAIL을 구분. 해 부재/실물 맵 입증 아님 |
| 변경표·남은 측정·실험 계획 | `changes_vs_C3.csv`, `UNRESOLVED_AND_TESTS_KO.md`, `interface_gap_review.json` | 미실행 시험은 다음 작업으로 표시 |
| 재현·로컬 표시/다운로드·문서 | 루트 `reproduce.py`, `REPRODUCE_KO.md`, `DESIGN_REVIEW_KO.md/.html/.pdf`; `06_geometry/viewer/dist/index.html` | 재현PASS는 실패 판정까지 재현한 뜻. 외부 게시 없이 로컬 검토 |
| 해시·버전·종료 감사 | 루트 `SHA256SUMS`, `08_integration/version.json`, 부품 manifest | 검토 묶음 해시 검증. 커밋·push 없음 |

R1.1/R1.2 감사 스냅샷과 철회한 초기 좌표 수용기준은 별도 historical/prior 디렉터리에 남깁니다. 활성 입력·최종 판정과 섞지 않습니다.
