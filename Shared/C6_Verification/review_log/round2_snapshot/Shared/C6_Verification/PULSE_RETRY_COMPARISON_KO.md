실제로 실행한20ms 냉간 직선화 wedge의 결과다. 물리·격자·초기 외란·경계를 유지했고, dt_half는 시간 간격만 절반으로, outer8은 외부 반복만4→8로 바꿨다. 기존 historical 결과는 수정하지 않았다.

| 엔진 | 변경 | 역사적 장부 오차/A₀ | source-h 장부 오차/A₀ | 음향1% 기준(두 장부) |
|---|---|---:|---:|---|
| Valveless | exact_coarse | 4.966926% | 4.965837% | FAIL / FAIL |
| Valveless | dt_half | 2.569648% | 2.568164% | FAIL / FAIL |
| Valveless | outer8 | 0.034172% | 0.032214% | PASS / PASS |
| Valved | exact_coarse | 12.355430% | 12.354632% | FAIL / FAIL |
| Valved | dt_half | 6.414427% | 6.413148% | FAIL / FAIL |
| Valved | outer8 | 0.083346% | 0.082216% | PASS / PASS |

분모 A₀는 초기 양의 이차 음향 에너지이며, numerator와 joule 단위 값/원시 요약 hash는 [pulse_retry_comparison.json](pulse_retry_comparison.json)에 있다. source-h는 실제 설치 방정식에 맞춘 별도 장부다. 두 정의의 값을 하나로 대체하지 않는다.

외부 반복에 대한 민감도는 압력–속도–열역학 결합 반복의 영향을 지지한다. 이것만으로 오차의 유일한 원인을 확정하거나 실제 face/substep 보존을 증명하지 않는다. 새 coarse 사례의 통과는 기존 다른 격자 FAIL을 바꾸지 않으며, 세 격자·시간·반복·경계 수렴/GCI가 성립했다는 결론도 아니다. 실제 유로/외부 방사/리드/연소는 제외된 조건부 모델이다.

[Valveless 독립 검산](../../Valveless/C6_Verification/independent_checks/REPORT_KO.md) · [Valved 독립 검산](../../Valved/C6_Verification/independent_checks/REPORT_KO.md)
