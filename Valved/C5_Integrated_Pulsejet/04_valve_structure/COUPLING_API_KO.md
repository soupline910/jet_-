# 리드 모델 인터페이스 계약

현재 실행은 **고정 개구 A망 → 두 국소 압력 → C리드**의 일방향 전달이다. C유량을 A유량과 이어 붙이지 않는다. `results/input_manifest.json`은 정확히 사용한 CSV·두 압력 열·온도 열·위치 JSON·공통 입력 해시를 고정한다.

## 현재 실행 가능한 Python 함수

`code/reed_model.py`에서 다음 함수를 읽거나 가져올 수 있다. 의존성은 NumPy·SciPy이며 단위는 SI이다.

```python
co = coefficients(spec, material)
# spec=shared['valve']['baseline'], material=shared['valve']['material']
Q, mdot, Hdot = flux(q, delta_p, spec, co, gas, p_upstream_abs, p_downstream_abs)
summary, history, cycles, impacts = integrate(
    spec, material, gas, forcing, duration_s, requested_dt_s,
    period=None, boundary_pressure=local_pressure_pair)
```

`forcing(t)`는 `p_upstream(t)−p_downstream(t)` [Pa]이며, `local_pressure_pair(t)`는 같은 순간의 두 **절대** 압력 [Pa]를 반환한다. 둘은 일치해야 한다. 고정 입력의 차가운 기준 온도(양쪽293.15 K)만 지원하며 다른 온도의 망 CSV는 주 실행기가 거부한다. 온도가 달라지는 실제 기체/FSI 결합 API로 주장하지 않는다.

`q`는 닫힌 시트 위치에 대한 **끝단** 변위 [m], 하류 +x가 양수이다. 모드 φ(s)는 끝단1로 정규화한다. `Q,mdot,Hdot`는 상류→하류 방향이 +이고, 음수이면 역류한다. 양쪽에 같은 인터페이스 질량·엔탈피를 반대 부호로 적용한다. 모드 계수의 `Aeff_per_reed_m2`는 한 장 값이고 `Aseat_total_m2`는6장 합계이다. 이 차이를 놓치면 힘/일/면적이6배 틀어진다.

시트 상류 x89.25 mm, 하류 x90.75 mm, y0,z185 mm이다. A의 고정개구 망은6개 포트 합계1728 mm²의 등가 은행을 사용한다. C의 실제 순간 유동 면적은 커튼·누설에 따라 달라지므로 같은 값이 아니다.

## 양방향 결합을 구현할 때 필요한 식

한 장의 비구속 RHS는 다음과 같다. 이것을 그대로 시간 적분하면 시트를 통과하므로 양방향 실행에는 이벤트·구속을 함께 구현해야 한다.

```text
qdot = v
vdot = [Aeff*(pup-pdn) - c*v - k*q - Fpre]/m
q ∈ [0,qstop]
```

충격에서 `vplus=−e*vminus`, 소산은 `N*m*(vminus²−vplus²)/2`이다. 현재 수치기는 무한 반발 꼬리에 대해1e−6 m/s 포획 기준을 명시적으로 적용하고 나머지 운동에너지도 소산 장부에 넣는다. 강한 하중의 실제 접촉 강성·충격 응력은 이 구속식으로 풀리지 않는다.

리드로 전달되는 압력 일은 `Wdot_reed=N*Aeff*(pup-pdn)*v`이다. 아래는 이 ODE의 가상일과 상응하는 **유효 피스톤 집중 모델**의 결합 계약이다. `Vswept=N*Aeff*q`가 늘면 하류 유효 부피는 줄고 상류 유효 부피는 늘어난다.

포트에서 가중한 Aeff=107.212 mm²/장과 전체 자유 리드의 기하학적 변위 면적 `b∫0…Lφds=164.428 mm²/장`은 다르다. 따라서 이 유효 부피를 실제 이동 CAD의 체적 변화라고 주장하거나 두 모델을 섞으면 안 된다. 실제 FSI는 겹침 아래 압력 분포·양면 표면력·이동 격자/유체 체적을 풀어 일의 쌍을 검증해야 한다. 아래 식만 추가해서 실제 FSI가 완성되는 것은 아니다.

```text
Vdown = Vdown0 - Vswept
Vup   = Vup0   + Vswept
mass_down_dot += mdot;          mass_up_dot -= mdot
enthalpy_down_dot += Hdot;      enthalpy_up_dot -= Hdot
moving_boundary_work_down_dot += pdn * Vswept_dot
moving_boundary_work_up_dot   -= pup * Vswept_dot
```

양쪽 유체의 이동 경계 일 합계는 `−Wdot_reed`이어야 한다. 연소열·벽열·운동 에너지·엔트로피·오리피스 손실도 같은 기체 모델에서 일관되게 처리해야 하며, 단순 음향체적유량을 그대로 정상 질량유량으로 바꾸지 않는다. 이 양방향 상태·질량·엔탈피·부피·일 결합은 현재 실행하지 않았다. 따라서 `coupled_network_validation=INSUFFICIENT`이다.

## 구조·교정의 한계

부가질량·유체 감쇠·압력의 리드 면 분포·고차 모드·6장 비동기 운동·3차원 판 효과가 없다. 기준 폭/길이0.467, 넓은 플래퍼 대안0.667이므로 독립적인 판/유체 해석과 실제 모드 시험이 필요하다. Cd·누설·ζ·e·예압은 이 카세트의 측정값이 아니다. 150 Hz·5 kPa 벤치마크는 별도 강제 조건이며 A망이나 실제 연소 압력으로 전달하지 않는다.
