# 통합 계통 계산

[전체 보고서](report_KO.md) · [사전 수치 문턱](NUMERICAL_GATES_KO.md) · [근거](sources.md) · [최종 입력](../shared/parameters.json)

고정 회전수와 총온에서 압축기→디퓨저→연소기→조건부 터빈→고정 면적 노즐의 질량·압력·엔탈피/축일을 실제 이중/삼중 반복으로 연결한다. 맵이 없는 기본 형상과 후보 모두 조건부이며 실제 자립·추력·허용 운전은 입증하지 않는다.

C 출구의 잔류 스월·정압과 D 무스월 저장조 사이의 운동량/정압 연결은 **INSUFFICIENT**다. Pt/Tt 전달과 수치 수지 통과, D 내부 `component_compatible`를 전체 인터페이스의 적합성으로 확장하지 않는다. [감사](results/interface_audit_KO.md)는 명목 숫자를 보정하지 않고 이 한계를 정량화한다.

```bash
bash Turbojet/C5_Integrated_Core/02_system/run.sh
```

계산·방정식 검사는 Python 표준 라이브러리만 필요하다. 그림과 한국어 보고서 재생성에는 Matplotlib이 필요하다. 공유 JSON과 B/C/D 모델은 읽기만 하며 입력·소스 해시를 결과에 남긴다.

- `results/results.json`: 전체 공유 입력 스냅샷, 코드/성분 경로·해시, 근/근 없음, 원시 성분 결과, 반복 기록, 수지, 민감도.
- `results/case_summary.csv`, `station_states.csv`, `balances.csv`, `iteration_log.csv`: 표와 독립 검산용 원시 숫자.
- `results/infeasible_branches.csv`: 선언한 영역에서 근을 찾지 못한 시도. 실제 물리적 불가능 판정과 다르다.
- `results/sensitivities.csv`: 공유 입력 범위의 미교정 계수 민감도. 확률적 신뢰구간이 아니다.
- `results/geometry_only_equal_coefficients.*`: 같은 N/유량 및 실제 η/슬립의 성분 형상 비교. 결합 운전점이 아니다.
- `results/coupled_matching.png`, `.svg`, `figure_data.csv`: 결과에서 직접 생성한 그림과 원시 점.
- `results/equation_verification.json`: 수렴 노즐 방정식·분기 검산. 실험 검증이 아니다.
- `results/reference_component_states.json`, `common_state_for_D.json`: 다른 담당에게 넘긴 정확한 조건부 상태. 주 결과에서 생성한 파생본이다.
- `results/C_to_D_swirl_static_audit.*`, `interface_audit_KO.md`: 27개 주 근/37개 민감도 근의 스월·정압 전달 한계와 명시적 모델 적합성 gate.
- `results/common_interface_state_packet.*`: 최소변경52k/성능후보48k/1100K 대표 근의 S1–S5 실제 저장 프리미티브·좌표·면적·프레임·NULL·출처.

`proposed_parameters.json`은 공유 입력 동결 전의 **초기 제안**이다. 최종 계산은 이를 읽지 않고 `../shared/parameters.json`만 읽는다. `results/early_cold_matching.json`도 B/C 인터페이스 정정 전후의 초기 전달 기록이며 최종 수치로 사용하지 않는다.
