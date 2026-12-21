# GOK M50의 pd 참조값 — 추가 원문 해석 기록

검토: 2026-10-30 UTC. 원문 H04·원시 도구 응답·기존 물리 입력은 수정하지 않았다.

**판정: UNRESOLVED.** 현재 확보한 제조사 설명서는 입구 조건 `p_in ≥ pd +1.5 bar`의 `pd`가 **기준 유량에서 정한 명목 조정 설정압**인지 **그 순간 부하가 걸린 실제 출구압**인지 명시적으로 정의하지 않는다. 이 둘을 임의로 같다고 놓을 수 없다.

원문은 [GOK M50 설명서](https://www.gok.de/media/9b/71/1e/1714740522/0157350_DRG_DE.pdf?ts=1777339637), Article01 573 50b, issue08.2015다. 보존본은 `evidence/pages/H04.md`; SHA256 **428f63214e0e45cef473adc8fa467f64a8a83755f0bd5bb07c187b923393a77d**다.

## 실제 문맥

| 설명서 절 | 확인한 영문 표기 | 해석 범위 |
|---|---|---|
| TECHNICAL DATA | “Inlet pressure p pd + 1.5 bar to 16.0 bar” | 출구에 더하는1.5bar는 확인. 해당pd의 유량/설정 기준은 이 행에 없음 |
| TECHNICAL DATA | “Outlet pressure pd fixed”; “Outlet pressure pd adjustable”; “pressure range between 0.5 to 4 bar” | pd는 출구압 기호이며 fixed/adjustable 변형에 쓰임. 명목 설정과 실제 부하출구의 구분을 정의하지 않음 |
| ADJUSTABLE PRESSURE REGULATOR OPTION | “The outlet pressure is adjusted by turning the twistgrip with wings until you see the required outlet pressure on the pressure gauge or on the pressure adjustment scale.” | 압력계 또는 설정스케일을 보고 조정한다는 설명. 그때의 유량, 무부하 설정인지 부하 조정인지, headroom식의pd에 어느 값을 넣는지는 없음 |
| GENERAL | “The product keeps the specified outlet pressure constant within defined limits regardless of fluctuations in the inlet pressure (cylinder pressure) and changes in flow and temperature.” | 일정 범위 안의 조압 설명. 수치 droop와 기준 유량은 회수문에 없음 |
| TROUBLESHOOTING | “Compare the nominal outlet pressure with the nominal connection pressure”; “Measure the outlet pressure” | 명목압과 측정압을 구별하는 문맥은 있지만, 이것이 headroom식의pd 정의를 확정하지 않음 |

문장은 다국어 표의 **영문열을 연결해 읽은 인용**이다. 원래의 표·열 배열은 보존본과 raw에 남아 있다. 설명서에 시동 시 소비측 차단구를 닫는 문장이 있어도, 그것은 시동 설명이며 pd 설정 보정유량의 정의로 확대하지 않았다.

## 동결 모델에 대한 영향

04 모델이 `Pset`을 게이지압 설정값, `d`를 가정 droop라 두어 다음처럼 계산한다면:

`p_loaded_abs = p_atm + Pset × (1−d)`

가능한 두 문서 해석은 다음과 같다.

| 해석 | 입구 최소압 모델 | Pset2.435495bar_g, d0.10, p_atm1.01325bar인 사례 |
|---|---|---:|
| A: pd를 명목 설정압으로 해석 | `p_atm + Pset +1.5bar` | **4.948745bar_abs** |
| B: pd를 실제 부하 출구압으로 해석 | `p_loaded_abs +1.5bar` | **4.7051955bar_abs ≈4.705196bar_abs** |

이 사례의 실제 부하 게이지압 모델은 **2.1919455bar_g**이고, 두 최소압 모델 차이는 **0.2435495bar =24.35495kPa**다. 이는 새 조압기 시험 결과가 아닌 주 계산 담당이 제시한 수치 사례의 산술이다.

양수 droop에서는 A가 B보다 높은 입구압을 요구하므로, A는 두 해석 사이에서 더 엄격한 **모델 수락 경계**다. A와B 사이의 용기/조절기 입구압은 **pd 해석에 따라 모델 판정이 바뀌는 영역**이다. 이를 제조사가 확인한 실제 하드웨어 실패라고 표현하지 않는다. 두 식을 모두 만족해도 실제 조절기의 용량·동특성·온도·최소 제어압·계통 적합성이 보증되는 것은 아니다.

현재 판단 문구는 “**명목 설정압을 pd로 해석한 모델 게이트에서 미달**” 또는 “**pd 해석에 민감한 조건부 결과**”가 정확하다. “GOK가 실제로 공급에 실패” 또는 “실제600초 공급 불가 확정”은 이 원문만으로 뒷받침되지 않는다.

기존 GOK `bar`의 게이지/절대압 기준도 명시적으로 회수되지 않았다는 별도 한계는 유지한다. 필요한 후속 확인은 제조사 정의의 pd와 설정 보정유량·허용 droop 조건을 확보하거나, 실제 공급원·설정·부하·온도에서 입출구압과 유량을 함께 측정하는 것이다.

