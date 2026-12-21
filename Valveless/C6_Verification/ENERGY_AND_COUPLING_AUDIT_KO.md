# C6 에너지 변수·음향·밸브 연결 감사

조사 기준은 `4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`이다. 이 문서는 새 계산의 정의와 적용 범위를 설명한다. C1–C5, ThreeJS, 원시 archive 및 과거 FAIL은 수정하지 않았다. 실물 운전·점화·제작 변경을 수행하지 않았다.

## 서로 다른 두 에너지

고정 실험실 좌표계에서 (K=|u|^2/2), (E=\int\rho(e+K)dV), (M=\int\rho dV), (h_0=c_pT_0\)로 둔다. 과거의 ambient 장부는

\[
G=E-h_0M+\text{ambient constant}
 =\int[c_v\rho(T-T_0)-RT_0(\rho-\rho_0)+\rho K]dV
\]

를 사용했다. 오른쪽 등식은 사용하는 (p=\rho RT\), (c_p-c_v=R\)가 동일한 수치 물성일 때 성립한다. 이것은 질량·총에너지 방정식의 선형 결합이지 항상 양인 음향 에너지가 아니다. 양의 소신호 노름은 별도로

\[
E_a=\int\left[\frac{p'^2}{2\gamma p_0}+\frac{\rho_0|u'|^2}{2}\right]dV
\]

이다. 영 평균 유동·등엔트로피·작은 외란에서는 G의 이차항이 Ea가 되지만, 일반적인 엔트로피/평균 유동/비선형 항과 flux는 다르다. (s'=c_v\ln(T/T_0)-R\ln(\rho/\rho_0)\)일 때 G에는 일차 엔트로피 항도 있다. `G_minus_T0_rho_sprime_J`는 이 차이를 살피는 available-energy 진단이며, 과거 FAIL을 대체하는 새 합격값이 아니다.

100 Pa Gaussian과 U=0은 정지 상태에서 양쪽으로 갈라지는 압력 외란의 적법한 초기 상태다. 이를 순수한 일방향 진행파라고 부르지 않는다. 초기 등엔트로피 T와 EOS를 확인하고, 별도 진행파 검증에서는 p/rho/T/U를 함께 구성했다. zero-U라는 사실만으로 과거 에너지 FAIL의 원인이 입증되는 것은 아니다.

## 실제 설치판 방정식과 장부

같은 v1912 source archive에서 꺼낸 [EEqn.H](../../Shared/C6_Verification/sources/OpenFOAM_v1912/applications/solvers/compressible/rhoPimpleFoam/EEqn.H)의 sensibleEnthalpy 분기는

```text
ddt(rho,h) + div(phi,h) + ddt(rho,K) + div(phi,K)
 - dpdt - laplacian(alphaEff,h) = fvOptions(rho,h)
```

이다. 고정 격자에서 이를 total energy로 바꾸면 storage는 `rho*h-p+rho*K`, 열린 면 flux는 `phi*(h+K)+heat_out`다. 이 EEqn에는 별도 점성 traction-work가 없다. 과거 분석기는 normal viscous boundary work를 포함했으므로 과거 장부와 source-matched 장부를 별도로 보존한다. 이번에 다시 읽은 두 coarse 경우에서 과거 분석기의 1D normal-work 식 적분은 0 J여서 그 식을 빼는 것은 4.97%/12.36% FAIL을 설명하지 않는다. 다만 원래 식 `tau_xx=4/3*mu*du_x/dx`는 횡속도/발산이 없는 1D 가정이다. raw mouth outflow에는 작은 radial U도 있으므로 이 0 J를 완전한 3D traction-work의 실측/복원이라고 부르지 않는다. source-matched 장부는 애초 해당 EEqn에 없는 점성 표면 일을 넣지 않는다.

[pEqn.H](../../Shared/C6_Verification/sources/OpenFOAM_v1912/applications/solvers/compressible/rhoPimpleFoam/pEqn.H)는 압력 교정 뒤 `phi=phiHbyA+pEqn.flux()`를 저장한다. 따라서 raw phi와 원시 `rho*u·Sf`가 항상 동일하다고 가정하지 않는다. 분석의 수송 장부는 저장 phi를 쓰며, 밀도·p·T·EOS 검사는 별도다.

설치판의 `rho`가 주는 R과 입력의 반올림 R은 미세하게 다를 수 있다. 1 Pa 관 문제에서 관측한 `p/(rho*T)`는 287.05000000018856 J/(kg K), 입력은 287.05다. 작은 파동 에너지에는 이 차이도 보일 수 있다. 그러므로 source-exact h-form은

```text
G_h = integral [Cp_dictionary*rho*(T-T0) - (p-p0) + rho*K] dV
```

로 별도 계산한다. `Cp_dictionary=1004.675 J/(kg K)`다. 초기 `0/rho`가 없으면 현재 재구성은 명목 R을 사용했다는 convention을 기록한다. 실제 RR/molWeight source 감사와 독립 재구성을 연결한다. 초기 rho를 source RR로 다시 구성했을 때 coarse의 G 잔차/Ea 변화는 두 엔진 모두 약2.6e-9로 1% 판정에 영향을 주지 않는다. [초기 밀도 재구성](postprocess/initial_rho_source_reconstruction.json)에 식과 차이를 남겼다. 기존 R/Cv 장부, 초기 1% 기준 및 기존 FAIL은 보존한다. 식·물성 표현의 교정과 물리 검증을 혼동하지 않는다.

## 시간 적분과 직렬화

과거 출력은 20 ms 동안 50 μs 간격의 401개 상태다. 이 출력의 trapezoid 적분은 저장 끝점 장부이며, 1–2 μs 솔버 내부 backward/PIMPLE 각 단계의 보존 검증이 아니다. 50/100 μs 저장 간격 민감도만으로 내부 시간오차를 확정할 수 없다. native 관 문제는 매 시간단계 17자리로 상태를 저장한다.

고정 dt의 backward source는 시작 시 Euler, 이후 BDF2다. 모든 상태가 실제로 있을 때 storage 차분 합은 `G_N-G_0 + 0.5*((G_N-G_(N-1))-(G_1-G_0))`다. 이것도 최종 저장 상태에 대한 aggregate이며 비선형 반복 중의 face-enthalpy/source 값 전체를 저장했다고 주장하지 않는다. 재시작은 연속 200단계와 100+100단계를 실제 비교하며, oldTime 파일과 시간 인덱스를 기록한다. 실패하면 장기 checkpoint 동등성 주장은 차단한다.

과거 초기 p/T는 `.14g` 절대값이다. 이상적인 p′와 저장 절대 p의 차이는 약 5e-9 Pa까지 생기므로 기존 1e-9 Pa strict FAIL을 보존한다. 생성식→`.14g`→저장값 일치는 별도 검사다. `.17g` double round-trip 및 p′ 직접 저장은 새 표현의 오프라인 진단이며 원래 실행의 재현이라고 부르지 않는다. 과거 이후 시점의 `writePrecision 12`도 원시 정확도 한계에 포함한다.

## 유효한 계산 범위

직선 5° wedge는 `minimum_change` 냉간 수치 대리다. Valveless의 실제 U-bend·두 mouth 방향·dead leg·공유 외부 방사장을 포함하지 않는다. Valved의 실제 6개 port·seat/pocket·reed/clamp/stop는 고정 개방 sleeve로 대체된다. 이 대리의 근접한 압력 이력을 실제 전체 유로, 지속 추력, 자기여진, 열간 수명으로 확대할 수 없다. ThreeJS는 형상 표시이며 유체 격자가 아니다.

20 ms 자료는 정해진 시간창의 RMS와 100 Hz projection을 계산하는 데 쓴다. 진폭 맞춤이나 자유 위상 이동을 하지 않는다. 정밀 mode/decay, 통계 평균, GCI는 적격성을 얻지 못했다. 외부 10 W 열방출은 강제응답이며 실제 평균 연료 공급이나 측정된 flame response가 아니다. 실제 연료/분사/화염/금속 열경계가 없어 hot 경로는 MISSING_INPUT이다. 별도 화학·열 시나리오 산술은 이 입력 부족과 독립적으로 실행했다.

## Valved에만 적용하는 연결 계약

Valveless에는 아래 reed/contact/FSI 요구를 적용하지 않는다. C5 공통 미해결 문서의 밸브 문구는 원문을 보존하고 applicability에서 제외했다.

Valved의 정적 lift 3 mm / 자유 길이 30 mm = 0.10은 사전 선형 한계 0.05 밖이다. 고정 열림/닫힘 CFD와 one-way 압력 구동은 이동 리드 FSI가 아니다. 재계산한 리드당 pressure-weighted modal force 면적은 107.212 mm², 전체 잎의 swept-volume 면적은 164.428 mm²이며 비율은 1.53367이다. 두 면적을 임의 같은 piston 면적으로 바꾸지 않는다. 과거 one-way 총 수송 비율 약 0.0004738과 L2 불일치 약 1은 닫힌 결합이 아님을 보여 준다.

공유된 하나의 interface에서는 동일한 질량·종·에너지 교환을 두 이웃에 같은 크기, 반대 부호로 적용한다. 이것이 밸브의 서로 다른 upstream/downstream port flux가 항상 상쇄된다는 뜻은 아니다. 저장 질량과 내부 source를 없앤 massless connector에서만 두 port signed 질량이 상쇄된다. 에너지는 추가로 저장·열·리드 일·내부 source가 없어야 상쇄된다.

유한 저장 밸브는 각 port outward를 양으로 두고

```text
dMv/dt + sum(mdot_out) = Sm
dEv/dt + sum(FE_out) = Qext - Wgas_to_solid + SE
```

를 검산한다. 유지하는 기체 내부/운동·inertance/compliance 저장을 Ev와 일관되게 정의한다. 고정 port의 FE는 총 엔탈피 수송이며, moving CV에서는 `rho*E*(u-w)·n+p*u·n = rho*htotal*(u-w)·n+p*w·n`이다. port pressure work와 별도 piston work를 두 번 더하지 않는다. 가스와 고체가 같은 변형 표면/kinematics를 써야 한다. 상대 질량 flux가 0인 움직이는 불투과 벽에도 압력 일은 남는다.

실제 양방향 경로는 small-load beam/modal→비선형 leaf/contact FE→one-way 실제 traction mapping→actual 한 reed/port cold coupon→조건부 6port 순서다. GCL/ALE, actual surface work/moment, mesh quality, rollback/restart, contact/leakage 검증이 선행되어야 한다. Cd/leakage/damping/phase 교정이 없으면 reduced model은 가정 민감도다. 공식 adapter 요소 지원·ABI를 확인하지 않은 shell FSI나 resolved 3D/hot FSI를 약속하지 않는다.
