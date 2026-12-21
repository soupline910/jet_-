# C9 선정 자료 읽기

정본은 [한국어 통합 선정 보고서](REPORT_KO.md)다. 조건부 조사/교정용 정확 부품 후보, 가정 진단 범위의 구경별 유량·압력, 접속/열간 사용·전체 비용의 미완결 항목을 함께 다룬다. 현재 파일 묶음은 구매·점화·열간 운전 승인이 아니다.

| 자료 | 목적 |
|---|---|
| [판정 규칙](DECISION_RULE_KO.md) | 결과 전 정한 순서형 우선순위, 최소 세트 및 실패 범위 처리 |
| [결정 JSON](selection_decision.json) | 정확 선정 SKU/구경·계산 압력범위·상태·반전 조건 |
| [후보 BOM CSV](kit_bom.csv) / [JSON](kit_bom.json) | 정확 모델과 미선정 연결/공급/계량/열간 항목; 누락 비용은0원이 아님 |
| [기능/비용 요구 CSV](requirements.csv) / [JSON](requirements.json) | C8에서 이어받은22개 완성계 기능의 수락 조건 |
| [가격/견적 원장](quote_register.json) | 제조사/판매 표시가와 계획가정의 구분; 실제 견적/재고/통화/국내도착가 상태 |
| [미발송 견적 요청 초안](QUOTE_REQUEST_DRAFT_KO.md) | 정확 SKU·연료/P–T·나사/좌면/실·유량·납기·전체비용의 확인 항목 |
| [구성도 SVG](architecture_KO.svg) / [PNG](architecture_KO.png) | 선정한 후보와 실제 조립·열간 인터페이스의 경계 |
| [주장별 근거](source_to_claim_map.json) / [인용 파일 해시](evidence_snapshot.json) | 출처/원시 계산 경로와 스냅숏 |
| [정합성 확인](verification.json) | 결정/BOM/단가 산술/링크/원시 자료 일치 확인; 하드웨어 인증과 구별 |

`build_bom.py`와 `build_diagram.py`는 기존 완료된 카탈로그/선정 JSON에서 표와 도식을 만든다. 계산 solver를 실행하지 않는다. `render_diagram.py`는 설치된 Playwright/Chromium으로 PNG를 렌더하고 실제 글자 경계의 넘침을 검사한다. `build_evidence_snapshot.py`는 인용한 파일 해시를 기록하고, `verify_selection.py`는 저장한 결정·출처·링크의 정합성만 검사한다. 실제 물리/수치 계산과 독립 검산은 각각 C9의03/04/06 폴더를 따른다. C7 냉간 밀봉 스텁을 열간 분사기로 바꾸지 않았으며 기존 C1–C8/ThreeJS 파일을 수정하지 않는다.
