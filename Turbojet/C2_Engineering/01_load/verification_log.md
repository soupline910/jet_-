**실행한 검증과 범위**

`python ./01_load/reproduce.py --check`를 마지막 산출물 생성 시 실행했고 exit0을 확인했다.

```text
CALCULATION_CHECKS_PASS; no physical cart or engine validation performed
hold_N: 47.22975
30s_endpoint_N: 62.22975
distance_hold_m: 9000.0
mass_budget_status: UNPROVEN
```

별도 Python 읽기 검증에서 다음을 확인했다. 이 검증은 계산 산출물의 일관성 검증이며 하드웨어의 성능·강도·연속 운전 시험을 포함하지 않는다.

| 확인 대상 | 실행 결과 |
|---|---|
| results.json / source_evidence.json / decision_inputs_template.json | `json.loads`로 세 파일 모두 파싱 성공 |
| reproduce.py | `ast.parse` 성공 |
| load_sensitivity.csv | 25행, 모든 숫자와 상태가 results.json과 일치 |
| wind_sensitivity.csv | 4행, JSON과 일치 |
| acceleration_sensitivity.csv | 5행, JSON과 일치 |
| mass_burn_sensitivity.csv | 5행, JSON과 일치 |
| wheel_kinematics.csv | 4행, JSON과 일치 |
| braking_sensitivity.csv | 3행, JSON과 일치 |
| interface_fuel_examples.csv | 4행, JSON과 일치 |
| 빈 질량 대장 | 20개 항목, 60개 질량 칸 누락 검출; `UNPROVEN` 유지 |
| 고정 질량의 정속 견인/코스트다운 환산 | 기준47.22975N으로 산술 일관성 확인 |
| 왕복 평균 바람² 잔여항 | 5m/s 예시에서4.59375N 잔여항 확인 |
| 바퀴 rpm×시간과 회전 수 | 네 지름 예시 모두 일치 |

재현 가능한 주요 검증 명령은 report_KO.md 끝에 기재했다. 빈칸을 가상의 측정값으로 채우지 않았으며, 실제 순추력·주행·질량·가격의 충족 판정은 모두 해당 근거가 추가될 때까지 미입증이다.
