# C8 통합 선정 자료

[선정 보고서](SELECTION_INTEGRATION_KO.md)는 **조성이 확인된 프로판 기상 취출+인증 조압 공급+교체형 연속 단일 기체 제트**를 현재 제약의1차 개발안으로 선택한다. 최고 추력/최저 비용의 실험적 최적 판정이나 정확 부품/가공/운전 설정의 승인은 아니다.

- [결과 전 사전 기준](DECISION_CRITERIA_KO.md) · [JSON](decision_criteria.json)
- [한국어 기능 구성도 SVG](architecture_KO.svg) · [PNG](architecture_KO.png) · [영문](architecture.svg)
- [네 후보 비교 CSV](candidate_comparison.csv) · [열역학 비교 CSV](thermodynamic_comparison.csv)
- [22행 전체 조달 수락 행렬](procurement_acceptance_matrix.csv) · [지출 범위/예산](PROCUREMENT_ACCEPTANCE_KO.md)
- [C7 보존과 별도 새 운전 인터페이스 계획](C7_RETROFIT_CHANGE_PLAN_KO.md)
- [기계 판독 선정/미정 상태](selection_decision.json) · [C7 입력/출처 해시](selection_inputs.json)
- [12개 주장과 근거 연결](source_to_claim_map.json) · [대표 실제 결과행/해시](selection_evidence_snapshot.json)
- [이 폴더의 무결성 검증](verification.json)

`build_selection_assets.py`는 읽기 전용 C7 입력, 조달 행렬과 두 언어 SVG를 만든다. PNG는 Inkscape로 렌더했다. `build_selection_report.py`는 실제 완료된03/04 계산 출력을 읽어 표·선정·근거 원장을 만든다. `verify_selection_assets.py`는 C7 원본 해시·null 보존·비용 산술·실제 파일/출처 연결을 확인한다. 어느 스크립트도 엔진 시뮬레이션이나 실제 시험을 실행하지 않는다.

문서에 연결된 독립 검산의 완료 상태/범위는 선정 JSON과 최종 독립 판정 파일을 따른다. 실제 유량/후압/온도·부품 정격·전체 견적이 확보되기 전 정확 SKU/구멍/공급 설정/총액은 `null`이다.

최종 독립 판정 연결을 포함한 보고서 재생성 명령은 다음과 같다. 원시03/04 출력과 아래04개 독립 JSON이 존재해야 한다.

```bash
python Valveless/C8_Fuel_Injector/05_selection/build_selection_report.py \
  --independent-status passed \
  --independent-evidence 06_independent/raw/thermo_campaign_audit.json \
  --independent-evidence 06_independent/raw/feed_campaign_audit.json \
  --independent-evidence 06_independent/raw/phase_mixture_audit.json \
  --independent-evidence 06_independent/raw/source_audit_campaign.json
python Valveless/C8_Fuel_Injector/05_selection/verify_selection_assets.py
```

각 독립 파일의 실제 `pass: true`와 해시를 확인해 상태를 연결한다. 독립 검산이 수치·출처·상/조성 라벨을 확인한 범위를 실제 엔진 실험으로 확대하지 않는다.
