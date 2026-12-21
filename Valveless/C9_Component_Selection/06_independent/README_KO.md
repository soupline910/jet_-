# C9 독립 검토

최종 판정은 [REPORT_KO.md](REPORT_KO.md), 사전 기준은 [PRE_RUN_REVIEW_KO.md](PRE_RUN_REVIEW_KO.md)와 [gates.json](gates.json), 발견·처리 원장은 [findings.json](findings.json)을 따른다. 주 작성자의 함수는 import/호출/복사하지 않는다. 동일 HEOS 물성·원시 카탈로그를 공유하는 알고리즘/장부 검산이며 독립 실물 시험은 아니다.

| 파일 | 검토 역할 |
|---|---|
| `audit_catalog_sources.py` | 보존 원문70개 공기표 값·원장 해시, 구경별50psig fit/holdout와 고정8점→6점 보간 검사 |
| `independent_math.py` | 출구 Mach→밀도×속도 노즐식, 2미지수 `(m,p_static)` 공급계 해법 |
| `demand_counterexample.py` | 미측정 요구량이 바뀌면 최저압 SKU/압력이 바뀌는 수치 반례 |
| `independent_tank.py` | 직접 HEOS 포화/기체 상태와 암시적 내부에너지 수지, 주 T,m RK4/PCHIP 미사용 |
| `audit_tank_outputs.py` | 전 용기 raw 질량/에너지 장부 재적분, 직접 EOS 및 별도 암시적 해 비교 |
| `audit_coupled_outputs.py` | 전체 저장 위상 유량·압력·배관 잔차·초크 재구성과 별도 scalar/kit 피복 검산 |
| `audit_mixture_phase.py` | 혼합물 PhaseSI 메타데이터 충돌, 직접 dew와 등엔트로피 경로 확인 |
| `audit_hardware_lineage.py` | 저장 출처/기기 산출물 해시·정확 품목 근거·압력 산술·C7/C8 기준 보존 |
| `audit_run_lineage.py` | 유효 동결 파일·주 코드 개정·별도 보충/정확압력 실행과 handoff 설명문 수정 계보 |
| `audit_supplements.py` | 위상별 dew 표본·1728개 보수적 공급 교차표·지정 호스 치수 검산 |
| `audit_targeted_supply.py` | q1.2g/s 한 물리 궤적의 복제 열·네 정확 압력 문턱과 별도 암시적 해 대조 |
| `build_independent_report.py` | 완료된 감사 영수증으로 최종 보고서·발견 원장·판정·파일 manifest 작성 |

`raw/`는 실제 검토 영수증과 선택 원시 이력이다. `history/`는 이전 검사 코드·입력이다. 실패 영수증은 보존하며 수정된 별도 실행의 통과가 원 실패를 지우지 않는다. 특히 B20의 상수CdA10% 및 보간5% FAIL, 선언한 임의 수요범위의 피복 실패, 실제 C7/600초 자료 부족은 서로 다른 판정이다.
