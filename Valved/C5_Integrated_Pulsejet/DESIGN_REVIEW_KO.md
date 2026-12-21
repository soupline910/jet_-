# Valved C5 통합 설계·검토

**밸브식 펄스제트 / P5-R1 / 로컬 연구 후보**

최소 변경 후보와 음향 길이 변경 후보를 새로 만들고, 기존 형상을 감사한 뒤 연결 압력파·냉간 유동·구조·열 진단을 실제 실행했다. **자립 연소, 평균 추력,10분 운전,제작 확정은 입증하지 않았다.** 계산 통과·형상 연결·CFD 수치 오차·실험 검증을 별도 판정한다.

현재 입력SHA-256은`d630e9327610a5fa5f3f35a21a99c85a76565dac515d06cd6e14ccb84904b959`다. 계산은SI, 새CAD는m, 도면 치수는mm다. 실제 Git/원본/보존 정보는[시작점 감사](00_audit/BASELINE_FINDINGS_KO.md)에 있다. 결과 확인 후 합격 기준을 완화하지 않았다.

![음향 길이 변경 후보의 표시 절개](06_geometry/images/acoustic_layout_lifted_presentation_cutaway.png)

## 무엇을 바꿨는가

원본은 성능을 검증한 유동/음향 설계가 아닌 설명용 배치다. 전이부 내경의 불일치를 맞추고, 실제 금속 고체와 가스 체적을 분리했으며, 표시 절개를 실제 누설구로 사용하지 않는다. 연료 서비스 포트는 열린 중공 경로와 별도 물리 캡을 가진 **냉간 상태**다. 작동 분무기/공급계를 선정했다는 뜻은 아니다.

두 번째 후보를 만든 이유는배기구 위치만1100→1250mm로 바꿔 리드 구조를 고정한 길이 민감도를 보기 위해서다. 리드와 기체의 양방향 결합 및 연소 응답이 없어 최적 길이라는 결론은 내리지 않았다. [변경 기록](08_integration/changes_vs_original.csv)과[대안 선택 기록](08_integration/ALTERNATIVES_KO.md)에 근거와 미확정을 남겼다.

![치수와 단면](06_geometry/images/dimensions_and_sections.png)

## 범위와 현재 미정 요구조건

과거 총질량30kg·15m/s·600초·50만원은 역사적 목표다. 현재 유효한 합격 요구로 재확정하지 않았다. 가속시간·구름저항·CdA·노면·예산 범위가 없으므로 이를 임의의 필요 추력으로 만들지 않았다. 속도[m/s]는 힘[N]이 아니다. [요구사항/가정/미정 입력 대장](01_requirements/REQUIREMENTS_KO.md), [행별 대장](01_requirements/requirements.csv)을 참조한다.

현재 목표는 근거와 보존 장부로 검토할 수 있는 설계 후보와 재현 자료다. 총괄1명과 전문6명을 실제 배치했고, 독립 검증 담당은 주 설계/계산을 작성하지 않았다. 실제 에이전트·소유 파일·입력·출력·의존·완료 기준은[팀 기록](08_integration/TEAM_KO.md)에 있다. 별도 외부 자율 서비스, Git commit/push, 게시를 수행하지 않았다.

## 공통 조건·측정면·단위

| 값 | 조건 | 출처/상태 |
|---|---|---|
| 기준 외기 정압/정온 |101325Pa /293.15K|설계 선택; 현장 측정 아님|
| 기체 |R287.05J/(kgK),γ1.4,cp1004.675J/(kgK)|일정 물성 이상기체 진단|
| 기준 밀도/음속 |1.204118kg/m³ /343.231978m/s|위 조건에서 계산|
| 초기 외란 |챔버 중앙Gaussian100Pa,σ50mm; 초기U=0|선형 미소 외란; 운전 압력 아님|
| 주 음향 과도 |0.12초; dx20/10/5mm,dt20/10/5µs|체계적 수치 비교|
| 냉간CFD |최소 변경 대체 형상,0.020초;3격자,2/1µs|방사/반응/리드 운동/고온 벽 제외|
| 평균 공기/연료 유량 |미정|수동 과도장의 유한 시간평균을 대입하지 않음|
| 회전수/축동력/압축기 압력비 |해당 없음|팬/터빈이 없는 펄스제트|
| 실제 연료/분무기·벽온도 |미정|시나리오와 실측값 구별|

공통 소스는[parameters.json](shared/parameters.json), 정의는[SCHEMA_KO.md](shared/SCHEMA_KO.md)다. 입구/챔버 양단/배기구의 위치·외향 법선·원시 열 이름은[측정면JSON](02_system/results/minimum_change__fixed_open__interfaces.json), 실제 저장 이력에서 집계한 조건부 peak/RMS는[interface_results.csv](shared/interface_results.csv)에 있다. 정압 변동p′와 절대p를 구별하며, 압축기식 정상 전압/전온을 왕복 반응 유동에 임의 배정하지 않았다. 주 열 모델의 가스 온도와 금속 온도는 별도 변수다.

## 연결된 비정상 계산과 보존법칙

흡입 분기–분포 챔버–배기 분기를 하나의 체적/관성 그래프로 연결한다. `Cᵢ=Vᵢ/(γp₀)`, 면 관성 `Mⱼ=∫ρ₀/A ds`를 사용하고, 부호 있는 압력/체적유량에 대해 `C dp′/dt=B Q′+h′`, `M dQ′/dt=−Bᵀp′−R Q′`를 적분한다. B는 면 출발 셀에서−1, 도착 셀에서+1이다. 챔버의 열 소스는 `h′ᵢ=β(Vᵢ/Vch)q′`, `β=(γ−1)/(γp₀)`이며 외부 열 입력 q′의 단위는W다.

관심 에너지는`Eac=Σ(Cp′²+MQ′²)/2`[J]이고, 각 스텝에서 저장 변화·내부 손실·방사 손실·Rayleigh 입력`β∫p′q′dt`를 닫는다. 시간 적분은implicit midpoint다. 반응 총에너지/연료 화학에너지와 선형 음향 에너지는 같은 장부가 아니다. 열 입력이 있는 선형 질량 장부는 엔트로피 보정을 별도로 남긴다.

독립 균일 관 해·밀폐계·행렬 에너지 구조 검사를 먼저 수행했다. 명목 주 과도장의 최대 음향 에너지 장부 상대 오차는5.439e-13, 선형 질량 장부는5.064e-15였다. 이는 구현된 선형 방정식의 수치 보존 결과다. 화염 전달함수·포화·순추력을 검증하지 않는다. [수식/원시 결과/실패](02_system/README_KO.md), [사전 수치 문턱](02_system/NUMERICAL_GATES_KO.md)을 참조한다.

## 같은 조건에서 본 후보 비교

| 후보 | 흡입 경계 | 냉간 비감쇠 f₁ [Hz] | 감쇠 f₁ [Hz] | 음향 에너지 장부 상대 오차 | 선형 질량 장부 상대 오차 | 공간/시간 기준 |
|---|---|---|---|---|---|---|
| baseline_proxy | fixed_open | 156.930 | 156.922 | 4.056e-13 | 1.412e-15 | PASS |
| baseline_proxy | closed | 58.874 | 58.852 | 5.392e-13 | 5.064e-15 | PASS |
| minimum_change | fixed_open | 157.296 | 157.288 | 4.213e-13 | 1.048e-15 | PASS |
| minimum_change | closed | 58.845 | 58.824 | 5.439e-13 | 4.293e-15 | PASS |
| acoustic_layout | fixed_open | 144.676 | 144.667 | 2.563e-13 | 1.394e-15 | PASS |
| acoustic_layout | closed | 52.470 | 52.447 | 3.279e-13 | 4.499e-15 | PASS |


이 값은293.15K의 수동 음향 고유진동수다. 실물 점화 후 주파수가 아니다.600/900K 균일 온도, 선형 감쇠, 끝 보정, 방사저항을 각각 민감도로 계산했으며 이 범위는 통계적 신뢰구간이 아니다. `baseline_proxy`는 원본에서 정의하지 않은 부위를 가정으로 채운 수치 대체물이며, 원본 절개 형상이 밀폐/연결됐다는 증거가 아니다.

![실제 계산한 냉간 음향 비교](02_system/results/acoustic_comparison.png)

| 후보 | 1D 가스 체적 [L] | 실제 CAD 가스 체적 [L] | CAD−1D [%] | 금속 질량 참고값 [kg] |
|---|---|---|---|---|
| minimum_change | 4.9125 | 4.9287 | 0.3287 | 8.910 |
| acoustic_layout | 5.3226 | 5.3386 | 0.3003 | 9.602 |


금속 질량은실제CAD union체적에가정 밀도7900kg/m³를 곱한 참고값이다. 재료 구매·체결/지지·배관·연료·카트의 총질량이 아니며 역사적30kg/예산 합격을 판단하지 않는다. CAD와1D 체적 차이는 삭제/은폐하지 않았다. [형상–해석 연결 대장](08_integration/interface_inventory.json)에는 곡관 직선화, 포트 등가화, 서비스 dead-leg 등 차이가 있다.

## 실제 밸브 개구와 리드 응답

![실제 저장 CAD의 리드·클램프·정지점 상세](06_geometry/images/reed_lifted_hardware_detail.png)

위 그림은 좌석판/관벽을 숨긴 지정 들림 상태다. 실제 기체–리드 FSI 계산 결과가 아니다. 닫힌 상태와 전체 좌석/유체 체적은 별도 Blender·GLB에서 확인한다.

좌석은x89.25~90.75mm, 여섯 개구는각12×24mm, 리드는폭14mm·자유길이30mm·두께0.152mm이다. 재료는Alleima7C27Mo2의20°C 문헌값E=210GPa,ρ=7700kg/m³를 참고했다. 구매 로트·고온 피로 허용값을 확보한 것은 아니다. 두께·길이·단일 큰 플래퍼 대안을 별도로 비교했다.

총 좌석 면적은1728.0mm²로 흡입 관면적의32.72%다. 3mm 지정 들림에서 모드 형상을 반영한 커튼 면적은 좌석의29.39%에 그친다. 따라서 개구 수나 도면 면적만으로 충분한 유량을 결론 낼 수 없다. 개구 모서리와 상류 원형 보어의 최소 명목 간격은0.3921mm이며 제작·정렬 공차가 아직 배정되지 않았다.

1차 굽힘 모드의 고유진동수는142.477Hz, 등가질량은 리드당0.122892g, 강성은98.486N/m이다. 모드 압력 힘의 유효면적107.212mm²와 실제 잎 형상 적분의 체적 변화 면적164.428mm²는 다르다. 압력 traction을 확인하지 않은 등가 피스톤 면적을 실제 이동 가스 체적으로 대체하면 안 된다. 별도의150Hz·±5kPa 수치 벤치마크는 시간/에너지 장부를 검토하는 입력이다. 이 벤치마크에서3mm/30mm=0.10 변형은 사전 선형 적용 한계0.05를 넘으므로 **FAIL**이다. 수치 적분의 작은 잔차로 이 모델 적용 실패를 덮지 않는다.

주 음향계의 실제 좌석 전후 압력 이력으로 리드를 단방향 구동했다. 상류를 대기압으로 대체하지 않았다. 그러나 리드 유량·움직이는 체적·압력 일이 주 음향계에 피드백되지 않는다. 같은0.12초의 좌석 총 절대 수송은 음향계2.816694e-05kg, 리드 모델1.334681e-08kg이며 비율은4.738465e-04다. 이는 닫힌 연결 해가 아니다. [유량 불일치 진단](08_integration/valve_coupling_gap.json)은 이 누락을 명시한다.

닫힌 경계는 실제 좌석x90.75mm까지의19.25mm 하류 포켓을 포함하도록 수정했다. 이전에 포켓을 생략한 결과는 주 결과에서 내리고 이력으로 보존했다. 고정 개방/닫힘 스냅샷과 실제 이동 리드 상태는 구별한다. [밸브 상세 보고서](04_valve_structure/report_KO.md), [원시 접촉/유량/일 이력](04_valve_structure/results/), [구조 검토](04_valve_structure/results/structure/summary.json)를 참조한다.


## 연료·열방출 위상·금속 온도

실제 연료의 종류·점도·분사기 유량–차압 곡선·SMD/Dv90·분사각은미정이다. 6/3mm 서비스관의 위치 형상은 분무 성능 근거가 아니다. 냉간 캡을 장착한 상태에선 작동 연료를 공급하지 않는다. 작동 공급계는 실제 분무기/역류/열 차단 조건을 확정한 뒤 별도 모델로 바꿔야 한다.

화학 출력1/5/10kW, LHV42/43/44MJ/kg, 연소분율·외부 열 비율의 조건부 수지를 계산했다.243개 화학 시나리오의 최대 잔차는0W다. 별도 가스 온도/대류/복사 조건의729개 벽 시나리오에서 금속 내면 온도는523.2~1687.4K였다. 이 범위는 예측 운전 온도가 아니다. 벽 열유속 방정식의 최대 잔차는1.614e-06W/m²였다.

화학 출력과 벽 열손실을 함께 맞추는6,561개 조건부 조합 중2,112개는 지정 가정에서 남는 현열 예산이 음수여서 에너지적으로 양립하지 않는다. 이를 잘라내거나 원하는 운전점을 선택하지 않았다. 뜨거운 유입/저장열/다른 열원이 없다는 명시적 screen이므로 반응/가열 유동의 닫힌 해는 아니다.

열 진단의ρ=8000kg/m³ 등 상수 물성은 공통 입력의 가정이다. 구조 검토의304L 문헌ρ=7900kg/m³와 온도별E/열팽창 값은 별도 참고 조건이며, 같은 측정 온도장으로 닫힌 열응력 해를 구한 것이 아니다. 실제 재료를 확정하면 온도 의존 물성과 가스/금속 열수지를 통일해 다시 연결해야 한다.

지연·D² 증발·벌크 체류시간은 가정 민감도다. 왕복 음향Q를 입자 체류시간으로 환산하지 않는다. 외부 강제10W 열방출 변동은 부호가 바뀌는 소신호이며 평균 화학 출력/연료 유량이 아니다. 실제A중점 이력에서D가 독립 식으로Rayleigh 일을 다시 적분했다. 양의Rayleigh 일만으로 자기여진을 증명할 수 없다. 엔트로피 모드와 평균 열화학 유동이 빠져 있다. [열·연료 상세 보고서](05_combustion_thermal/report_KO.md), [입력 출처](05_combustion_thermal/INPUT_PROVENANCE_KO.md)를 참조한다.

![중공 서비스 경로와 냉간 캡](06_geometry/images/fuel_path_and_cold_cap.png)

## 실제 실행한 냉간CFD와 오차 범위

OpenFOAM v1912 `rhoPimpleFoam`으로3격자와중간격자 절반 시간간격, 엔진당4건을 실행했다.5°축대칭 wedge, 이상기체,laminar,slip 단열벽, 두 개구의 대기 정압 및 양방향 속도/유입 온도 조건이다. 입력 유량을 별도로 고정하지 않았다. 회전 영역·분무·반응·고온 금속 해석은없다. 따라서y+벽 처리는적용하지 않으며,no-slip 점성 경계층을 해석했다고 표현하지 않는다.

무밸브의 실제U곡률과 밸브식의 실제6개구/움직이는 리드는대체된다.1D와 비교할 때는주 후보 대신별도의 같은 대체 유로,전체 경로Gaussian,방사/끝 관성/선형 손실0인 계산을 사용한다. 같은 그림이라는 이유로 원본CAD 전체를CFD로 검증했다고 부르지 않는다. [형상·경계·모델의 정확한 차이](03_gas_exchange/README_KO.md), [실제실행 계획](03_gas_exchange/run_plan_predeclared.json), [원시 격자/필드/로그](03_gas_exchange/cfd/cases/)가 있다.

절대 총에너지의 큰 평형값에 비해 외란 에너지가 작으므로, 전체 에너지 잔차와 음향 규모 에너지 잔차를 별도로 평가한다.독립F의 사전1%기준을 넘는 음향 장부는 **FAIL**로 남긴다. 격자/시간 오차·모델 차이·실험 일치를 구별한다. 실행 종료0,작은 잔차,격자 독립성,실험 일치는서로 다른 상태다. 조건을 만족하지 않는GCI나 외삽으로 정확도를 주장하지 않는다.

| 냉간 경우 | 셀 수 | dt [µs] | 종료 코드 | 질량 오차/총 절대 수송 [%] | 총에너지 오차/총 엔탈피 수송 [%] | 음향 규모 에너지 오차/초기 외란 [%] |
|---|---|---|---|---|---|---|
| coarse | 1296 | 2.0 | 0 | 0.00442 | 0.00435 | 12.3554 |
| fine | 6561 | 2.0 | 0 | 0.00521 | 0.00515 | 11.4833 |
| medium | 2916 | 2.0 | 0 | 0.00415 | 0.00408 | 11.2202 |
| medium_half_dt | 2916 | 1.0 | 0 | 0.00411 | 0.00408 | 5.5171 |


위 오차의 분모를 서로 바꿔 읽지 않는다. 음향 규모 장부는 평균 상태를 제거해 큰 상수의 상쇄 오차를 줄인 식으로 재계산했다. 이전 상쇄 오차와 예비 실패도 보존했다. 모든 경우의 저장 원시 필드는401시점이며 실제 최종 시각은20ms다.

| 같은 냉간 대체 유로 | 챔버 p′ 이력 차이 [%] | 입구 부호 유량 이력 차이 [%] | 배기 부호 유량 이력 차이 [%] |
|---|---|---|---|
| coarse | 12.436 | 30.376 | 33.695 |
| medium | 8.674 | 16.518 | 17.732 |
| fine | 7.285 | 10.666 | 11.143 |
| medium_half_dt | 9.125 | 18.300 | 19.754 |


이력 차이는0~20ms에서 `||CFD−1D||₂/||1D||₂`다. 진폭을 맞추거나 시간을 이동하지 않았다. CFD 에너지 기준 실패와1D/축대칭 모델 차이가 있으므로 일치/검증으로 부르지 않는다. [같은 경계 비교의 원시 이력·정의·해시](02_system/COLD_1D_CFD_COMPARISON_KO.md)에 전체 기록이 있다.

## 독립 검토와 품질 게이트

[사전 수용기준](07_verification/ACCEPTANCE_KO.md)은 주 결과 확인 전 선언했다. F는별도 원시 필드 parser·고유값/모달 식·벽 온도 root·저장Blender/GLB좌표와실제삼각형 단면으로 다시 계산했다. 같은 이상기체/선형/열전달 가정을 공유하는 검산이 실험 검증을 대신하지 않는다.

| 독립 게이트 | 판정 | 범위·근거 |
|---|---|---|
| predeclared_criteria | PASS | Scalar rtol1e-8/atol1e-9, acoustic energy1%, dimensions max0.1mm/0.1%, unmodified after outputs. Initial weaker draft archived and tightened before producer outputs. |
| frozen_shared_input | PASS | Current shared matches independently captured root freeze. |
| preexisting_3204_files_preserved | PASS | All originally present files including untracked Turbojet C5 checked by content hash. |
| baseline_saved_display_export | PASS | Fresh saved source reread, original mm scale, actual source-export membership and standard glTF basis conversion. |
| baseline_operating_wet_geometry | FAIL | Original source has half-cut display walls and bore steps; Valved additionally35mm unsealed cassette span/5mm axis shift. This FAIL concerns the unchanged conceptual source. |
| primary_source_locators_and_limits | PASS | Direct primary excerpts/page/section/figure and conditions preserved; abstract-only Saito and incomplete publisher sections explicitly restricted. |
| manufacturer_property_reference_conditions | PASS | Official Alleima20C/reference-temperature properties and OutokumpuTable13 EN1.4307 RT/400C columns read independently; no hot allowable or lot qualification. |
| measured_flame_phase_transfer | INSUFFICIENT | No same-candidate measured heat-release/pressure/flame transfer response. Literature phase not transplanted. |
| saved_full360_cold_geometry | PASS | Independently reread world triangles; closed positive wet components, state-specific topology, actual section areas, gas-metal/stop Boolean screen. Shared Manifold3D kernel disclosed. |
| GLB_membership_units_coordinates | PASS | Exact node membership and independently parsed glTF metres/Y-up transformed to Blender Z-up; bidirectional saved-vertex distances. |
| six_ports_reed_state_and_cold_stop | PASS | Port corners R40.607881mm within41mm bore: minimum0.392119mm cold radial margin; prescribed first-mode lifted/closed surfaces, no stop penetration. |
| acoustic_producer_version | PASS | Producer outputs match current frozen inputs and actual model code. V historical closed-at-chamber-front state archived; current retains19.25mm downstream pocket at physical seat. |
| acoustic_open_independent_arithmetic | PASS | Physical generalized eigenproblem, damped state eigenvalues, eliminated-pressure harmonic response and raw per-step storage/loss/mass replay; no primary imports. |
| acoustic_open_energy_and_linear_mass | PASS | E=.5ΣCp²+.5ΣMQ²; mass proxy includes entropy correction under imposed heat; acoustic rho0Q is not mean gas transport. |
| acoustic_closed_independent_arithmetic | PASS | Physical generalized eigenproblem, damped state eigenvalues, eliminated-pressure harmonic response and raw per-step storage/loss/mass replay; no primary imports. |
| acoustic_closed_energy_and_linear_mass | PASS | E=.5ΣCp²+.5ΣMQ²; mass proxy includes entropy correction under imposed heat; acoustic rho0Q is not mean gas transport. |
| same_boundary_acoustic_variant_comparison | PASS | Baseline_proxy/minimum_change/acoustic_layout share frozen ambient, zero meanQ,100Pa/.05m initial pulse and loss/radiation definitions. Baseline full-wall/connection completion and borrowed closed-seat proxy remain explicit conditional assumptions. |
| acoustic_sensitivity_arithmetic | PASS | 72 one-at-a-time rows independently reconstructed; no confidence interval or measurement calibration. |
| acoustic_grid_time_refinement | PASS | 36 rows; same boundary, frequency2%,phase5deg,amplitude5% gates. Fine auxiliary keeps endpoint fields only, explicitly scoped. No CFD GCI inferred. |
| forced_heat_Rayleigh_energy_replay | PASS | Imposed q prime source and pressure correlation independently replayed from all-cell/all-face states. Positive phase driving is conditional and must exceed losses; not a flame loop. |
| chemical_thermal_scalar_arithmetic | PASS | 39426 comparisons including independent inner-temperature wall roots, chemical partition, phase, D2 and thermal penetration. Explicit incompatible heat-source pairings retained. |
| thermal_producer_version | PASS | Numeric CSV equality and producer code hash are separate checks; current code provenance required. |
| straight_barrel_support_arithmetic | PASS | 180 exact thick-cylinder/equilibrium and series spring support checks; no curved-bend/hot-weld/stability validation. |
| thin_wall_5percent_approximation | FAIL | Worst thin-wall hoop approximation relative error 5.060991%; exact Lame calculation used separately. Threshold remains5%. |
| reed_producer_version | PASS | Current C actual input/code/shared hashes match producer manifest; consumed one-way trace provenance checked separately. |
| reed_modal_work_impact_and_signed_transport | PASS | 21 raw traces; closed-form exact mode integrals and matrix-exponential segments/10-point quadrature independently reconstruct displacement, damping, impact pre/post energy, signed mass and enthalpy. |
| reed_time_refinement | PASS | Independently compared raw same-forcing RMS tip, retained inflow/backflow, contact energy and phase projections; producer2% metric gate and F5%/5deg remain fixed. |
| reed_linear_geometry_at_benchmark | FAIL | Producer predeclared linear-mode tip/L<=0.05; benchmark reaches about0.10. Work arithmetic pass does not establish small-deformation validity. |
| actual_seat_pressure_oneway_handoff | PASS | Actual upstream/downstream seat pressures passed to C; independently checked used metadata fields and exact trace bytes. |
| two_way_mass_work_swept_volume_FSI | INSUFFICIENT | Independent C/A gross signed-throughput ratio 0.000473846517, relative L2 flow mismatch 1.00000684. No feedback closure; effective piston swept volume is not actual whole-leaf CAD swept volume (independent whole-leaf/port modal-area ratio1.533671792). |
| CFD_raw_arithmetic | PASS | Independent ASCII mesh/fields and every saved snapshot; signed phi/storage/energy/conduction/normal-viscous-work replay. Completed 4/4 cases. |
| CFD_mass_conservation | PASS | Gross transient mass<=0.5%; separately final-half-window<=1%. Completed 4/4 cases. |
| CFD_total_energy_conservation | PASS | Conventional total-energy residual / gross enthalpy<=1%; separate from acoustic energy. Completed 4/4 cases. |
| CFD_gauge_acoustic_energy | FAIL | Ambient-subtracted E−h0M storage+flux / initial acoustic energy<=1%; no tolerance relaxation. Completed 4/4 cases. |
| CFD_actual_boundary_mesh_properties | PASS | Actual0 p/T/U mouth/wall types and values, stationary sleeve/wedge stations/volume, Cp/R/mu/Pr/endTime/dt match frozen cold contract. |
| CFD_initial_Gaussian_perturbation_strict_arithmetic | FAIL | Ideal unrounded Gaussian versus saved .14g absolute-pressure serialization: About5e-9Pa serialization/binary quantization exceeds1e-9Pa absolute floor for some near-zero perturbations. Strict ideal comparison FAIL retained; actual .14g serialization contract separately checked, no tolerance relaxation. |
| CFD_raw_pressure_and_finite_window_refinement | PASS | Raw-p chamber averages; fixed20ms RMS and100Hz projection changes<=5% amplitude/5deg. Only1–2 low-frequency cycles; no precise mode/decay/GCI claim. |
| CFD_full_CAD_physics_correspondence | INSUFFICIENT | Cold surrogate straightens U and replaces actual port/reed geometry by fixed-open sleeve; only minimum_change is simulated, so no baseline/new-variant CFD performance ranking. Its mesh is not saved full CAD or reacting engine. |
| CFD_grid_time_GCI | INSUFFICIENT | No independently established three-grid asymptotic converged regime that also passes acoustic-scale energy gate. A small residual or visually similar cold trace is insufficient. |
| self_excitation_and_hot_cycle | INSUFFICIENT | No measured flame response or self-consistent heat/valve/gas feedback; forced cold/heat response is not self-excitation. |
| mean_thrust | INSUFFICIENT | No reacting full control-volume momentum balance/validated mean inflow or thrust measurement. |
| hot_fatigue_and_life | INSUFFICIENT | No actual metal/reed temperature/load spectrum/impact-material fatigue/creep/weld evidence. |
| bench_validation | INSUFFICIENT | No same-candidate calibrated physical pressure/flow/phase/thrust/temperature/endurance measurements. |
| historical_mission_and_budget | INSUFFICIENT | 30kg,15m/s,600s,500kKRW are historical unconfirmed targets, not current acceptance. |


세부 판정과 원시 검산은[독립 보고서](07_verification/report_KO.md), [게이트JSON](07_verification/gate_results.json)에 있다. 주 수치 장부가PASS여도양방향FSI·반응·고온 수명·실물 추력은근거 부족 상태를 유지한다. 각 실패의 후속 영향과 다음 확보 방법은[미해결/시험 계획](08_integration/UNRESOLVED_AND_TESTS_KO.md)에 연결했다.

## 모델·도면·웹 표시 자료를 여는 순서

1. [3D 로컬 뷰어](06_geometry/viewer/dist/index.html): 저장 원본/최소 변경/음향 길이 후보, 전체 금속/절개/가스 체적, 리드 상태와 GLB 다운로드를 제공한다. Three.js와 모든 모델을 로컬 HTML에 포함했다. 관리 브라우저가 file://를 제한하면 README의 로컬 HTTP 명령을 사용한다.
2. [대표 전체 물리 Blender](06_geometry/candidate/acoustic_layout/acoustic_layout_lifted_physical_full360.blend): 실제 전체 둘레 고체. 리드 들림은 지정 스냅샷이며 FSI 결과가 아니다.
3. [표시 절개 Blender](06_geometry/candidate/acoustic_layout/acoustic_layout_lifted_presentation_cutaway.blend), [가스 영역 Blender](06_geometry/candidate/acoustic_layout/acoustic_layout_lifted_fluid_full360.blend): 역할을 혼동하지 않는다. 가스 개구 끝의 계산상 마감면은 물리 벽이 아니다.
4. [치수/단면](06_geometry/images/dimensions_and_sections.png), [실제 저장 삼각형 단면](06_geometry/images/actual_mesh_sections.png), [공기 이동 개념도](06_geometry/images/gas_phase_assumed_arrows.png), [분해도](06_geometry/images/acoustic_layout_lifted_exploded_display.png). 공기 화살표는 CFD 유선이 아니다.

각 저장 Blender를 새 프로세스에서 다시 열고 양의 체적·메시·역할·단위·치수를 확인했다. 물리 금속과 가스 교차·연결성은 전체 형상에서 검사하고, 표시 절개가 가스 경계에 혼입되지 않게 분리했다. 수정된 공통 파라미터로 별도의 +10mm 후보를 실제 재생성한 검사와 GLB 대조는 [형상 보고서](06_geometry/README_KO.md)에 있다.

![가스영역을전체물리형상에서검사](06_geometry/images/actual_mesh_sections.png)

## 재현·버전·보존

```bash
cd /workspace/rocket-planer/Valved/C5_Integrated_Pulsejet
python reproduce.py --mode check
python reproduce.py --mode numerics --out /tmp/valved-p5-fresh
# 형상 재생성/CFD의 정확한 명령과 의존성은 각 부품 README 참조
```

수치 재현은 패키지 밖의 새 폴더에 원시 결과를 쓴다. 형상 생성 코드와 의존 버전, 실제 CFD 입력/실행 로그/실패 사례를 보존했다. 총괄이 별도 프로세스에서 실행한 재현 기록은 [재현 요약](08_integration/reproduction_check/reproduction_summary.json), 실제 로컬 브라우저/PDF 검사는 [릴리스 일관성 검사](08_integration/release_consistency.json)에 있다.

`SHA256SUMS`는 의존성 설치 폴더 node_modules/캐시/자동 백업을 제외한 산출물 해시다. 파일 버전은 [version.json](08_integration/version.json)에 있다. 최초 3,204개 기존 파일과 Git HEAD를 마지막에 다시 검사하며 [보존 감사](00_audit/final_preservation_audit.json)에 결과를 남긴다. 문헌의 범위와 원문 구간은 [근거 목록](08_integration/EVIDENCE_INDEX_KO.md)에서 추적한다.

## 다음으로 확보할 입력과 시험

현재 후보를 완성된 작동 엔진의 제작 도면으로 부르지 않는다. 우선 냉간 압력파·양방향 유량·리드 응답/누설·재료/지지 조건을 실측해 모델을 보정하고, 기체–리드의 양방향 질량/체적/압력 일 수지와 가열 응답을 연결해야 한다. 연료/분무기와 반응/열전달의 근거를 확보한 뒤 실제 압력–열방출 위상·금속 온도·순추력/연료 소모를 측정한다. 현재 없는 운전점이나600초 수명을 수치 외란 결과로 대체하지 않는다.
