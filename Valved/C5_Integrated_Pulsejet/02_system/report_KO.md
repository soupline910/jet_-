# 밸브식 C5 연결 음향 계통 검토

**조건부 선형·수동 계통 계산이며, 작동 엔진의 제작 확정 또는 자립 운전 증명은 아니다.**

동일한 냉간 가스·초기 압력 펄스·손실 가정에서 세 형상을 하나의 연결된 음향계로 실제 적분했다. 모든 사전 수치 문턱을 통과했다. 수동계의 에너지는 감쇠하며 양방향 압력파/유량 반전이 나타난다. 이는 평균 연료 공급·연소·추력을 계산한 결과가 아니다. 30kg·15m/s·600초·50만원은 현재 요구나 합격 문턱으로 쓰지 않았다.

공통 입력 SHA-256 `d630e9327610a5fa5f3f35a21a99c85a76565dac515d06cd6e14ccb84904b959`. 최종 solver SHA-256 `808d74fd842cff84fc1b2864bc8ebe6e13c25cfc9cbbb8fc35a63ab4d9fef7e4`. 입력 전문은 [inputs_snapshot.json](results/inputs_snapshot.json), 실행 버전/정확한 CLI는 [run_manifest.json](results/run_manifest.json), 미리 선언한 문턱은 [NUMERICAL_GATES_KO.md](NUMERICAL_GATES_KO.md)에 있다. 다른 엔진/터보제트의 정상 사이클이나 성공 판정을 가져오지 않았다.

## 경계와 비교 형상

원본은 흡입관과 챔버 사이 35mm 유체 연결과 5mm 축 정렬이 정의되지 않았다. baseline_proxy는 이를 ID82mm 고정 개방 슬리브로 잇고 원본 꼬리 전이 ID57→직관59mm 단차를 보존한 재구성이다. 최소안은 실제 여섯 포트의 총 면적 0.001728m²를 ID46.90584mm, 길이1.5mm의 **하나의 면적 등가 고정 개방 목**으로 쓴다. 75+14.25mm ID82 상류, 19.25mm ID102 하류 플리넘과 260mm ID102 챔버를 연결한다. 이것은 포트별 부가관성·둘레·박리·Cd·리드 운동을 해석한 모델이 아니다. acoustic_layout은 같은 최소안에서 꼬리 직관만 665→815mm 늘린다.

폐쇄 대안은 실제 시트 하류면 x=.09075m를 완전 강체(Q′=0)로 막고 상류 포트·관만 분리한다. 그 시트부터 챔버 앞 x=.110m까지의19.25mm ID102 하류 포켓 0.000157297188m³를 체적과 관성으로 **포함**한다. 이는 챔버 체적의 7.404%다. 포켓을 생략하던 R1의 코드·전체 과도장·보고서는 [historicalR1_closed_chamberfront](historicalR1_closed_chamberfront/)에 보존했으며, 동일 입력·문턱으로 폐쇄 경우와 강제 열방출을 다시 적분했다. baseline_proxy 원본에는 실제 시트가 없으므로 그 폐쇄 대안은 명시적으로 최소안의 물리 시트/포켓을 빌린 조건부 경계다. 개방/폐쇄 결과는 서로 다른 음향계이며 실제 리드가 오가는 주기를 예측하지 않는다.

고정 개방 포트의 상류 x=.08925m와 하류 x=.09075m 압력은 반셀 관성·저항에서 재구성해 별도 CSV 열로 저장했다. C의 리드 ODE는 이 **실제 시트 양측 압력차**를 일방향 강제로 읽는다. 상류를 임의 대기 저장조로 바꾸지 않는다. A에는 리드 swept-volume, 기계 에너지나 피드백이 없으므로 전체 FSI 에너지 일치나 자립 작동을 주장하지 않는다.

모든 명목 경우는 p₀=101325.0Pa, T₀=293.15K, γ=1.4, R=287.05J/(kgK), 평균 속도0에서 시작한다. 챔버 가운데에 최고100Pa, 표준편차50mm Gaussian p′를 넣고 챔버 밖은 p′=0, 모든 Q′=0으로 둔다. 고정 평균상태에 대한 미소 초기 섭동이지 점화/충전 과정을 모사한 것이 아니다. 10mm/10µs를 명목으로 .12초를 적분한다.

## 연결 방정식과 에너지

챔버에도 분포 압력 셀을 둔다. 각 관·테이퍼의 실제 체적 V와 반셀 `∫ρ/A ds`를 사용하므로 서로 독립인 관 결과를 이어 붙이지 않는다. 선형 반경 테이퍼는 `V=πΔs(r₀²+r₀r₁+r₁²)/3`, `∫ds/A=Δs/(πr₀r₁)`를 정확히 적분한다. 내부 입사행렬 B는 같은 면의 Q를 두 셀에 반대 부호로 더한다.

`C ṗ′ = BQ′ + h`, `M Q̇′ = −Bᵀp′ − RQ′`.

여기서 C=V/(ρ₀c²), M=∫ρ₀/A ds, c=√(γRT)다. E=½ΣCp′²+½ΣMQ′²이고 `Ė=Σp′h−ΣRQ′²`다. `z=diag(√C,√M)[p′,Q′]`로 스케일한 행렬의 무손실 부분은 반대칭이다. implicit midpoint는 이 이차 에너지 수지를 같은 시간 중간값에서 닫는다. 수치적으로 작은 잔차만으로 실제 열간 펄스제트가 닫혔다고 해석하지 않는다.

각 개방 입구에 δ=.6133r의 외부 관성을 더한다. 방사저항은 `Rrad=(ρc/A)(k_ref r)²/4`, f_ref=100Hz에서 고정한 주파수 국소 proxy다. 시간영역에서 전체 주파수 의존 방사 임피던스나 입구끼리의 상호작용을 풀지 않는다. 내부저항은 각 관성에 20s⁻¹을 곱한 **미교정 양의 감쇠 proxy**다. 실제 점성·굽힘·포트 손실을 측정해 정한 계수가 아니다.

물리 입구의 p′는 외부 끝 관성의 `Mend Q̇′+Rrad Q′`다. 이를 바깥 저장조 p′=0과 혼동하지 않는다. 총 E에는 외부 끝 관성도 들어가며, 물리 입구의 누적 압력일은 `ΔE_end+방사소산`과 별도로 검산한다. [mouth_reflection.csv](results/mouth_reflection.csv)는 `Γp=(Zr−Zc)/(Zr+Zc)`의 크기·위상·흡수율을 저장한다. 압력 개방면 반사는 저주파에서 위상을 거의 반전시키며 강체 폐쇄의 압력 반사는 +1이다.

## 실제 실행 결과

| 형상 / 흡입 경계 | 무손실 f₁ Hz | 감쇠 f₁ Hz | 모드 감쇠 s⁻¹ | E₀ J | E(.12s) J |
|---|---|---|---|---|---|
| minimum_change / fixed_open | 157.296 | 157.288 | 9.90594 | 2.5519e-05 | 2.37006e-06 |
| minimum_change / closed | 58.8453 | 58.8242 | 9.90777 | 2.5519e-05 | 2.3908e-06 |
| acoustic_layout / fixed_open | 144.676 | 144.667 | 9.90786 | 2.5519e-05 | 2.36223e-06 |
| acoustic_layout / closed | 52.4704 | 52.4466 | 9.92089 | 2.5519e-05 | 2.34988e-06 |
| baseline_proxy / fixed_open | 156.93 | 156.922 | 9.90653 | 2.5519e-05 | 2.37319e-06 |
| baseline_proxy / closed | 58.8735 | 58.8524 | 9.90788 | 2.5519e-05 | 2.39165e-06 |


![같은 경계의 압력·양방향 음향유량·기본모드·에너지](results/acoustic_comparison.png)

비교 이름 acoustic_layout은 길이 변경의 음향 영향을 조사한다는 뜻이다. 주파수 이동을 추력·효율 우월성으로 바꾸지 않는다. 무손실 f₁은 동일 M/C의 최소 양의 고유치이며 감쇠 f₁과 감쇠율은 실제 R을 포함한 상태 행렬의 복소 고유치다. 고차 반응모드·고진폭 주파수는 포함하지 않는다.

| 형상 / 경계 | 내부소산 J | 방사소산 J | 에너지 최대 상대잔차 | 질량 최대 상대잔차 |
|---|---|---|---|---|
| minimum_change / fixed_open | 2.16014e-05 | 1.54752e-06 | 4.21e-13 | 1.05e-15 |
| minimum_change / closed | 2.26334e-05 | 4.9471e-07 | 5.44e-13 | 4.29e-15 |
| acoustic_layout / fixed_open | 2.1794e-05 | 1.36271e-06 | 2.56e-13 | 1.39e-15 |
| acoustic_layout / closed | 2.27369e-05 | 4.32152e-07 | 3.28e-13 | 4.5e-15 |
| baseline_proxy / fixed_open | 2.15685e-05 | 1.57725e-06 | 4.06e-13 | 1.41e-15 |
| baseline_proxy / closed | 2.26344e-05 | 4.92891e-07 | 5.39e-13 | 5.06e-15 |


| 형상 / 경계 | 흡입구 Q 부호반전 횟수 | 꼬리 Q 부호반전 횟수 | 최대 |p′|/p₀ |
|---|---|---|---|
| minimum_change / fixed_open | 139 | 179 | 0.00143 |
| minimum_change / closed | 0 | 166 | 0.000982 |
| acoustic_layout / fixed_open | 138 | 164 | 0.00143 |
| acoustic_layout / closed | 0 | 164 | 0.000982 |
| baseline_proxy / fixed_open | 145 | 169 | 0.00142 |
| baseline_proxy / closed | 0 | 158 | 0.000982 |


음향 Q′는 체적 유량이고 순간 질량 섭동 유량은 ρ₀Q′다. 초기 펄스가 빠져나가는 유한 창에서의 비영 시간평균이나 양/음 변위 적분은 지속적인 평균 가스 교환을 나타내지 않는다. 종전 정상 압축기 유량·압력비·샤프트일 모델은 여기에 적용되지 않는다. 전체 화학/엔탈피 에너지와 음향 E를 같은 장부로 취급하지 않았다.

## 수치 검사와 실패 보존

후보 전에 균일 1m 관의 개방–개방 c/2L, 폐쇄–개방 c/4L을 25/50/100셀에서 검사했다. 40셀 밀폐 임의 초기상태 2,000스텝의 질량/에너지와 반대칭 행렬도 검사했다. [analytic_verification.json](results/analytic_verification.json)에 각 오차와 사전 문턱이 있다. 외부 시험값에 맞춘 검사는 아니다.

| 형상 / 경계 | 10→5mm f 이동 | 공간 위상 이동° | 10→5µs f 이동 | 시간 위상 이동° | 수치 문턱 |
|---|---|---|---|---|---|
| minimum_change / fixed_open | 3.33e-05 | 3.31e-07 | 6.1e-06 | 4.25e-07 | PASS |
| minimum_change / closed | 1.22e-06 | 5.06e-06 | 8.54e-07 | 4.06e-07 | PASS |
| acoustic_layout / fixed_open | 2.9e-05 | 3.75e-06 | 5.16e-06 | 7.4e-07 | PASS |
| acoustic_layout / closed | 1.03e-06 | 9.15e-06 | 6.79e-07 | 7.21e-07 | PASS |
| baseline_proxy / fixed_open | 3.28e-05 | 7.22e-07 | 6.08e-06 | 4.32e-07 | PASS |
| baseline_proxy / closed | 1.07e-06 | 5.07e-06 | 8.55e-07 | 4.04e-07 | PASS |


공간/시간 고유치·100Hz 전달함수 위상 검사의 정의와 고정 변수를 문턱 문서에 먼저 적었다. 별도로 모든 공간/시간 경우의 과도장을 실제 적분하고 에너지/질량 잔차를 저장했다. 이 검사를 반응 CFD 수렴으로 부르지 않는다. [refinement.csv](results/refinement.csv)에 각 원시 이력 파일 이름이 들어간다. 20/10/5mm 격자의 mesh JSON은 모두 따로 저장했다.

첫 실행은 첫 형상의 계산 뒤 JSON 저장 단계에서 NumPy bool 직렬화로 중단됐고, 소수 dx 이름에 Path.with_suffix를 쓰면서 격자 파일 이름이 겹치는 결함도 확인했다. 해당 시도의 코드·원시 결과·로그를 [failed_runs/R0_serialization_filename](failed_runs/R0_serialization_filename/)에 보존했다. scalar 변환과 파일 확장자 붙이기/정수 µm 이름만 수정해 **같은 입력·같은 문턱으로 전체를 재실행**했다. 회귀 검사는 [pipeline_regressions.json](pipeline_regressions.json)에 있다. 실패한 저장 시도를 작동 엔진 실패나 최종 수치 결과로 표시하지 않는다.

## 온도·손실·열방출 위상

293.15/600/900K의 **균일·고정조성** 온도 민감도는 c∝√T와 밀도 변화를 검사한다. 열간 실제 챔버/찬 흡입관의 온도 분포, 온도 의존 cp/γ, 생성물, 화염·금속온도를 예측하지 않는다. 내부 감쇠0/20/80s⁻¹, 방사저항 배율0/1/2, 끝 관성0/.6133/.8216r를 한 번에 하나씩 바꾼다. .8216r 행은 저항을 그대로 둔 관성 변화이므로 완전한 무한 플랜지 해가 아니다. 표의 범위는 가정 범위이며 확률/신뢰 구간이 아니다.

| 경우 | 변경 가정 | 무손실 f₁ 범위 Hz | 감쇠율 범위 s⁻¹ |
|---|---|---|---|
| minimum_change__fixed_open | uniform_temperature_K | 157.296–275.609 | 9.48838–9.90594 |
| minimum_change__fixed_open | momentum_decay_rate_s_inv | 157.296–157.296 | 0.972711–36.7059 |
| minimum_change__fixed_open | radiation_scale | 157.296–157.296 | 8.93324–10.8787 |
| minimum_change__fixed_open | end_correction_radius_factor | 154.508–166.252 | 9.55545–11.0458 |
| minimum_change__closed | uniform_temperature_K | 58.8453–103.107 | 9.819–9.90777 |
| minimum_change__closed | momentum_decay_rate_s_inv | 58.8453–58.8453 | 0.206795–39.0109 |
| minimum_change__closed | radiation_scale | 58.8453–58.8453 | 9.70098–10.1146 |
| minimum_change__closed | end_correction_radius_factor | 58.5483–59.7412 | 9.8076–10.2112 |
| acoustic_layout__fixed_open | uniform_temperature_K | 144.676–253.497 | 9.54655–9.90786 |
| acoustic_layout__fixed_open | momentum_decay_rate_s_inv | 144.676–144.676 | 0.84166–37.1067 |
| acoustic_layout__fixed_open | radiation_scale | 144.676–144.676 | 9.0662–10.7495 |
| acoustic_layout__fixed_open | end_correction_radius_factor | 142.421–151.774 | 9.59887–10.8813 |
| acoustic_layout__closed | uniform_temperature_K | 52.4704–91.937 | 9.84475–9.92089 |
| acoustic_layout__closed | momentum_decay_rate_s_inv | 52.4704–52.4704 | 0.177375–39.1516 |
| acoustic_layout__closed | radiation_scale | 52.4704–52.4704 | 9.74352–10.0983 |
| acoustic_layout__closed | end_correction_radius_factor | 52.243–53.1535 | 9.83476–10.1805 |
| baseline_proxy__fixed_open | uniform_temperature_K | 156.93–274.968 | 9.49769–9.90653 |
| baseline_proxy__fixed_open | momentum_decay_rate_s_inv | 156.93–156.93 | 0.952384–36.7692 |
| baseline_proxy__fixed_open | radiation_scale | 156.93–156.93 | 8.95415–10.8589 |
| baseline_proxy__fixed_open | end_correction_radius_factor | 154.202–165.681 | 9.56274–11.0234 |
| baseline_proxy__closed | uniform_temperature_K | 58.8735–103.156 | 9.81921–9.90788 |
| baseline_proxy__closed | momentum_decay_rate_s_inv | 58.8735–58.8735 | 0.206553–39.012 |
| baseline_proxy__closed | radiation_scale | 58.8735–58.8735 | 9.70133–10.1144 |
| baseline_proxy__closed | end_correction_radius_factor | 58.5767–59.7688 | 9.80782–10.211 |


별도 외부 강제 계산은 챔버에 `q′=10cos(2πf₁t)`W를 넣고 정지 상태부터20주기를 실제 적분한다. 소스는 `hᵢ=β(Vᵢ/V_ch)q′`, β=(γ−1)/(γp₀)이고 음향 주입일은 `∫β p′_ch q′dt`다. 음/양 q′는 평균값이 정의되지 않은 열방출 **변동**이며 실제 음의 연소나 연료 설정이 아니다. 총 열방출/연료/반응효율의 예측을 하지 않는다.

| 형상 / 경계 | 주입 Rayleigh 음향일 J | 마지막 음향에너지 J | 내부+방사 소산 J | 에너지 상대잔차 | 선형범위 표시 |
|---|---|---|---|---|---|
| minimum_change / fixed_open | 3.08537e-05 | 1.45589e-05 | 1.62948e-05 | 2.31e-13 | PASS |
| minimum_change / closed | 0.000216997 | 4.21261e-05 | 0.00017487 | 5.42e-13 | PASS |


정확한 midpoint 압력·열방출·Δt·각 스텝 일을 CSV에 함께 저장했다. `p′/c²`에만 의존한 등엔트로피 질량 proxy에서 강제 열원의 엔트로피 질량 보정 `−(γ−1)/c²∫q′dt`를 분리해 물리 연속식 장부를 닫았다. 이것은 화염의 온도/종/엔트로피장을 푼 것이 아니다. D가 별도로 열량과 Rayleigh 일을 검산한다.

[forced_frequency_sensitivity.csv](results/forced_frequency_sensitivity.csv)는0.8/1/1.2 f₁의 외부 조화 소스 전달함수와 소산을 계산한 별도 선형 응답이다. [rayleigh_prescribed_phase.csv](results/rayleigh_prescribed_phase.csv)는 p_ch 최고100Pa의 수동 기본모드와 q′ 최고10W를 **독립 지정**하고 상대위상−180/−90/0/90/180°에서 `평균일률=β p̂q̂ cosφ/2`를 계산한다. 양의 위상 구간에서도 실제 소산보다 작으면 해당 모드를 유지할 수 없다. 표의 임계 q̂는 그 지정 모드에 대한 필요 일 규모이며 실제 화염응답이나 자립 조건이 아니다. 외부 강제에서 에너지가 공급된 사실과 미측정 연소 피드백이 자발적으로 생긴다는 주장은 다르다.

## 저장한 과도장에서 다시 계산한 진단

각 면에서 양측 중 작은 면적으로 Q′를 나눈 속도로 최대 음향 Mach의 보수적 값을 계산했다. 분포 기본모드에 C 가중 압력 투영을 한 뒤 .02–.12초의 실제 시간 적분 이력에 감쇠 사인파를 적합했다. 이는 행렬 고유치 숫자를 이력으로 복사한 것이 아니며, 새 합격 문턱이나 실험 주파수가 아니다. 코드·결과는 [postprocess_diagnostics.py](postprocess_diagnostics.py), [additional_diagnostics.json](results/additional_diagnostics.json)에 있다.

| 경우 | 보수적 최대 음향 Mach | 실제 과도 모드 적합 f Hz | 행렬 f와 상대차 | 적합 RMS 상대차 |
|---|---|---|---|---|
| minimum_change__fixed_open | 0.001722 | 157.287 | -8.04e-06 | 5.71e-05 |
| minimum_change__closed | 0.001067 | 58.8241 | -1.18e-06 | 1.65e-05 |
| acoustic_layout__fixed_open | 0.001722 | 144.666 | -7.04e-06 | 7.66e-05 |
| acoustic_layout__closed | 0.001064 | 52.4466 | -9.14e-07 | 1.89e-05 |
| baseline_proxy__fixed_open | 0.001013 | 156.921 | -8e-06 | 5.78e-05 |
| baseline_proxy__closed | 0.001064 | 58.8523 | -1.18e-06 | 1.66e-05 |

아래는 포켓을 생략하던 보존된 R1과, 물리 시트 하류 x=.09075m에서 닫고 포켓을 포함해 **주 과도장을 다시 계산한 현재 결과**의 비교다. 입력의 포켓 치수와 모든 수치 문턱은 같다. 알려진 체적/관성 누락을 현재 주 모델에서 고쳤으며, 그 약2.4–2.6%의 차이는 수치 격자 오차보다 컸다. 이 수정도 움직이는 리드의 해석은 아니다.

| 형상 | 역사적R1 포켓 생략 f Hz | 현재 포켓 포함 f Hz | 상대 이동 |
|---|---|---|---|
| minimum_change | 60.4036 | 58.8453 | -0.025798 |
| acoustic_layout | 53.7802 | 52.4704 | -0.024356 |
| baseline_proxy | 60.437 | 58.8735 | -0.02587 |

[원시 형상 수정 비교](results/closed_seat_pocket_sensitivity.csv).

## CFD·리드 인터페이스와 남은 조건

[일치시킨 냉간 1D–CFD 이력 차이 부록](COLD_1D_CFD_COMPARISON_KO.md)에 완료된 CFD별 전체 챔버 압력과 signed mouth mass-flow의 L2/RMS 차이, 입력·코드 해시 및 F 에너지 실패 상태를 별도로 기록한다. 주 물리 형상이나 명목 결과를 바꾸지 않는 읽기 전용 비교다.

B와 비교하는 보조 경우는 root.cold_cfd.equivalent_network를 읽고 끝 관성/방사저항/미교정 내부 감쇠를 모두0으로 둔다. 같은 최고100Pa·σ50mm Gaussian을 **전체 펴진 경로**에 넣고20ms를2µs와1µs로 적분한다. 챔버 밖을0으로 자르는 주 과도장과 초기 조건도 다르므로 직접 섞지 않는다. B의 slip/adiabatic·정압 개방 CFD에는 유한 점성이 있고 A 보조계에는 없다는 차이가 남는다. 밸브식 B의 ID82 고정 개방 슬리브는 여섯 포트 뱅크를 제거한 별도 형상이다. 따라서 그 CFD를 주 포트/리드 통합 검증으로 간주하지 않는다.

[interfaces JSON](results/minimum_change__fixed_open__interfaces.json)에 물리 좌표·외향 법선·SI 열 이름·입력 해시를 남겼다. 원본 baseline_proxy의 좌표는 최소안 기반 참조 매핑이며 원본 유체 연속성을 인증하지 않는다. 입력 cap/봉인된 서비스 포트에는 별도 질량·열원이 없다. C/D/B의 독립 계산 숫자를 이어 붙여 하나의 반응 운전점으로 만들지 않는다.

실제 평균 가스 교환·열방출 분포·화염 전달함수·포트/리드 동특성 및 손실·온도장·벽/재료 수명·외부 재흡입·음향 방사 계측이 남아 있다. `physical_model_validated=false`, `self_running_validated=false`, `thrust_available=false`는 모든 결과에 유지한다. [F 독립 검산](../07_verification/)과 [근거·접근 제한](sources.md)을 함께 읽어야 한다.

## 재현

```bash
python Valved/C5_Integrated_Pulsejet/02_system/acoustic_network.py --parameters Valved/C5_Integrated_Pulsejet/shared/parameters.json --out Valved/C5_Integrated_Pulsejet/02_system/results
python Valved/C5_Integrated_Pulsejet/02_system/postprocess_diagnostics.py --parameters Valved/C5_Integrated_Pulsejet/shared/parameters.json --results Valved/C5_Integrated_Pulsejet/02_system/results
python Valved/C5_Integrated_Pulsejet/02_system/make_report.py --results Valved/C5_Integrated_Pulsejet/02_system/results
```

원시 NPZ에는 모든 명목/강제 스텝의 셀 압력과 면 유량, C/M/R 및 B의 COO 인덱스가 있다. `mesh.json`에는 셀 V, 면 반셀 관성, 내부/방사 저항과 외부 끝 관성을 둔다. 공간/시간 추가 경우는 모든 관측면 이력과 초기/최종 상태를 보존한다. CSV에서 빈 값은 닫힌 입구나 미정 관측면이며0으로 대체하지 않는다. 실제 명령·환경 버전·시작/종료 기록은 manifest를 참조한다.
