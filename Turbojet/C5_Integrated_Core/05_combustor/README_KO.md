# C5 연소기·연료·열 검토

고정된 실제 홀 개수·순개구면적과 압축성 오리피스 식으로 공기분배를 계산하는 조건부 검토 모듈이다. 새 라이너/냉각 공기 경로를 검토 가능하게 만들었지만 **실제 분사기·스월러·화염보유·착화·벽온도·수명이 검증된 제작 사양은 아니다.**

**C→D 유동 연결도 보류다.** 대표 C 출구는 스월144.459m/s를 남기지만 D는 스월0의 저속 플리넘을 가정하며 정압이17.591kPa 높다. 실제 정류/회복 장치나 근거가 없어 [인터페이스 진단](results/C_to_D_swirl_interface_diagnostic.json)의 물리 호환성은 INSUFFICIENT다. API의 `admissible`은 D 내부 장부만 검사한다.

- [검토 보고서](report_KO.md) · [출처와 열람 범위](sources/SOURCES_KO.md)
- [공통 기준상태 비교](results/common_state_comparison.csv) · [계산 JSON](results/results.json)
- [전둘레 홀 표](results/hole_groups_geometry.csv) · [504개 홀 좌표](results/hole_coordinates_full360.csv) · [형상 장부 검사](results/geometry_audit.json)
- [3mm 내측 냉각 환상유로 압력 민감도](results/annulus_pressure_sensitivity.csv)
- [국부 대류·복사·금속온도 시나리오](results/thermal_scenarios.csv) · [13개 수학/수지 검사](verification.json)
- [사이클 API](combustor_model.py) · [형상/내측유로 민감도 재현](build_review.py)

권위 입력은 상위 [shared/parameters.json](../shared/parameters.json)이다. `proposed_parameters.json`은 동결 전 제안의 이력으로 유지하며 최종 계산 입력으로 사용하지 않는다. 본 모듈은 공유 입력을 읽기만 한다.

```bash
cd Turbojet/C5_Integrated_Core/05_combustor
python combustor_model.py --state ../02_system/results/common_state_for_D.json
python build_review.py --state ../02_system/results/common_state_for_D.json
python mesh_area_sensitivity.py
python swirl_interface_diagnostic.py
python verify_combustor.py --parameters ../shared/parameters.json --variant minimal_change
```

`evaluate(mdot_air, Pt4, Tt4, Tt5, config, cold=False)`의 입력 유량은 S4의 누설 전 공기다. 냉각 공기는 S5 전까지 가스에 합류하고, 2% 선언 누설은 연료 추가 전 외부로 빠진다. 전압손은 미교정 가정곡선이며, 구멍의 정압차는 고정 면적에서 별도로 역산한다. `admissible=True`는 유량용량과 압력장부의 필요조건 통과만 뜻한다. 실제 운전 승인값이 아니다.

주 비교는 A의 조건부 최소변경안 C5A_0015에서 얻은 S4를 세 형상에 똑같이 준다. 세 형상의 실제 통합 작동점이라는 뜻이 아니다. `--state`를 생략하면 동결한 홀 사이징 기준(.20kg/s/220kPa/400K)으로 계산한다. 그 별도 결과는 [sizing_reference](results/sizing_reference/)에 보관했다.

[mesh_area_sensitivity.py](mesh_area_sensitivity.py)는 E가 저장 메시에서 적분한 홀 면적과 원형 명목 면적을 별도로 비교한다. A 상태·E 검사·현재 BLEND가 모두 같은 공유 입력 해시와 연결될 때만 실행한다. 권위 치수나 동결한 사이클 API는 바꾸지 않는다. 공유 입력의 숫자가 같은 개정에 대한 일괄 갱신은 [refresh_provenance.py](refresh_provenance.py)를 사용한다.
