# C8 — 무밸브 엔진 연료·분사기 선정

**1차 제작 후보는 성분과 기상 취출 적합성을 확인한 프로판 계열 연료 + 조압 공급 + 교체형 연속 단공 기체 제트다.** 질량 최소화 대신 제작 부담과 공급 재현성을 우선했다. 연료·분사 방식의 선택이며, 실제 유량·분사구경·공급압·상용 단품의 확정이나 작동 성능 보증과 구별한다.

## 먼저 열기

1. [통합 선정 보고서](REPORT_KO.md) — 선택 이유, 실제 계산 결과, 남은 입력.
2. [한국어 요약 PDF](07_release/C8_Fuel_Injector_Selection_KO.pdf) — 표·그래프·계통도.
3. [한국어 계통도 PNG](05_selection/architecture_KO.png) — 연료 공급 기능과 C7 인터페이스.
4. [전체 자료 ZIP](07_release/C8_Fuel_Injector_Review_Package.zip) — 출처·코드·원시 출력·검산·로그.
5. [가벼운 검토 ZIP](07_release/C8_Fuel_Injector_Light_Review.zip) — 큰 시간 이력을 제외한 빠른 열람본. [포함 범위](07_release/ARCHIVE_CONTENTS_KO.md).

## 근거와 재현

| 폴더 | 내용 |
|---|---|
| [00_basis](00_basis/) | C7/커밋 기준, 팀, 실행 범위, 계산 전 기준 동결 |
| [01_fuels](01_fuels/REPORT_KO.md) | NIST·DOE·RegO·국내 공급자 자료와 연료 비교 |
| [02_injectors](02_injectors/INJECTOR_SELECTION_KO.md) | 실제 제조사 분사/계량 후보와 성능표 |
| [03_thermochemistry](03_thermochemistry/REPORT_KO.md) | Cantera/CoolProp 열역학·기화·상평형 계산 |
| [04_feed_dynamics](04_feed_dynamics/REPORT_KO.md) | 맥동 후압·역류·초크·공급 저장량 시뮬레이션 |
| [05_selection](05_selection/) | 선정 기준, 조달 수락표, C7 개조 검토, 계통도 |
| [06_independent](06_independent/) | 별도 코드 검산, 출처 감사, 발견사항 |
| [07_release](07_release/) | [재현 명령](07_release/REPRODUCE_KO.md), 도구 버전, 자원·실행 로그, 해시 |

C7 `C7-VL-MC-S15-R1`은 보존했다. P007/P008은 밀봉된 냉간 서비스관이며 운전 분사기로 바꾸지 않았다. 이 작업은 열역학 평형 및 저차 공급 모델을 실제 실행했으며, 실제 U유로의 반응 CFD·점화·추력·600초 운전 시험은 수행하지 않았다.
