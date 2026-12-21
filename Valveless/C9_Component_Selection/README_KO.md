# C9 · 구경, 공급압, 제품 조합 선정

**조건부 조사·교정 후보: 프로판 기상 공급 + GOK M50-V 01 542 16 + O’Keefe B-28-SS / B-39-SS / B-55-SS 교체 세트.** 실제 C7 엔진의 단일 최적 구경·운전 압력은 요구 연료량·후압·열 조건이 없어 아직 식별되지 않았다. 수치 검산의 통과와 실제 분사 조립체의 사용 승인을 구분한다.

[PDF 7쪽](07_release/C9_Component_Selection_KO.pdf) · [읽기용 요약 ZIP](07_release/C9_Component_Selection_Summary.zip) · [코드·원시 자료 포함 전체 ZIP](07_release/C9_Component_Selection_Full.zip) · [다운로드 SHA-256](07_release/DOWNLOAD_SHA256.txt)

## 읽는 순서

1. [총괄 한국어 보고서](REPORT_KO.md) — 선택, 압력 계산, 600초 공급, 한계.
2. [PDF 요약](07_release/C9_Component_Selection_KO.pdf) — 표와 그림을 한 파일로 읽기.
3. [정확 부품·비용·연결 결정](05_selection/REPORT_KO.md), [BOM](05_selection/kit_bom.csv), [결정 JSON](05_selection/selection_decision.json).
4. [구경별 제조사 근거](01_injector_catalog/REPORT_KO.md), [조압·차단·호스·용기 근거](02_supply_hardware/REPORT_KO.md).
5. [용기 기화·600초 계산](03_supply_limits/REPORT_KO.md), [구경–압력–배관 계산](04_system_simulation/REPORT_KO.md).
6. [독립 검산](06_independent/REPORT_KO.md), [재현 방법](07_release/REPRODUCE_KO.md), [실행/판정 상태](07_release/RELEASE_STATUS.json).

## 이번에 실행한 범위

- 5개 정확 구경의 자체 공기 유량표, 5개 정확 조압기와 공급 부품을 조사했다.
- 용기 864조건, 구경·배압 운전표 200행, 명목 요구량/최소압 840행, 입력 민감도 540행을 계산했다. 864조건 모두가 600초를 완주한 것은 아니다.
- 실제 GOK 04 502 00 호스 규격을 넣은 별도 192조건과, 두 구경의 정확 압력을 적용한 600초 사례를 추가했다.
- 별도 내부에너지 적분과 별도 유량·압력 방정식으로 원시 결과를 검산했다. 냉간 기체/열역학 모형이며 실제 연소·추력·화염 유지 시험은 포함하지 않는다.

**보존한 실패:** B-20-SS의 카탈로그 재현 오차, 원래 진단 범위 0.15–1.5 g/s의 전체 피복 실패. 선택한 세 구경은 검토한 적격 후보들의 계산상 합집합을 같은 범위로 유지하는 최소 세트다. 실제 엔진 수요를 새로 정한 것이 아니다.

## 파일 배치

| 폴더 | 내용 |
|---|---|
| `00_basis` | 시작 HEAD/작업트리/자원·해시, 실제 에이전트, 사전 입력 동결 |
| `01_injector_catalog` | 구경별 제조사 곡선·제품·보존 출처 |
| `02_supply_hardware` | 공급 부품 정격·접속·가격과 출처 수정 이력 |
| `03_supply_limits` | 용기 보존식·코드·조건·원시 이력·600초 경계 |
| `04_system_simulation` | 유량/배관 결합·원시 위상별 상태·정확 호스 비교 |
| `05_selection` | 최소 세트·BOM·비용·공급계 도식·미발송 문의 초안 |
| `06_independent` | 독립 구현·원시 수지/출처/선정 검토·지적 처리 |
| `07_release` | PDF·실행 영수증·최종 검토·해시·배포 ZIP |

기준 저장소 HEAD는 `4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`이다. C7/C8 및 과거 실패 기록은 별도 기준 자료로 보존했다. 50만원은 계속 비용 제약으로 다루고, 엔진 질량은 최적화 목표에서 제외했다. 확인되지 않은 공급 부품·계측·용기를 무료로 가정하지 않았다.
