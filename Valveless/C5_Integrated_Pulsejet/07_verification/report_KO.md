# 독립 검증 보고서

P5-R1 / valveless / 공통 입력 SHA-256 `abb802ff587a17f38d548d365171625064bcc04f59b475b85d60a0306cccaafa`.

**작동 엔진·제작/운전 승인: INSUFFICIENT.** 산술·저장 냉간 형상의 범위별 통과와 물리모델 충분성을 구분한다. 사전 수용기준을 완화하지 않는다.

현재 검증 상태: `FINAL`. 실제 냉간 CFD 독립 재생 4/4건.

## 독립성·범위

F는 주 모델·설계·공통 입력을 수정하지 않았다. 별도 일반화 고유값, 원시 압력/체적유량 장부, 리드 closed-form 적분/행렬지수, 내측 벽온도 근, ASCII OpenFOAM 리더, 새 Blender 저장파일 읽기, 별도 GLB binary reader로 재생했다. 같은 물리 가정과 NumPy/SciPy/Blender를 공유하며, 메시 교집합에는 같은 Manifold3D 수치 라이브러리를 사용한다. 실험기관 인증이나 독립 재료 시험이 아니다.

원형은 mm 단위의 표시용 반절개/상징적 카세트다. 저장 형상의 불연속·미밀봉을 보존하여 기록했으며, baseline_proxy의 가상 full360/연결 보완은 원형 실물 작동 증거가 아니다. 새 CAD의 수치 cap은 실제 금속 벽과 구별하고, 연료 stub에는 별도의 물리 냉간 cap이 있다.

## 판정 장부

| 게이트 | 판정 | 범위·이유 |
|---|---|---|
| `predeclared_criteria` | **PASS** | Scalar rtol1e-8/atol1e-9, acoustic energy1%, dimensions max0.1mm/0.1%, unmodified after outputs. Initial weaker draft archived and tightened before producer outputs. |
| `frozen_shared_input` | **PASS** | Current shared matches independently captured root freeze. |
| `preexisting_3204_files_preserved` | **PASS** | All originally present files including untracked Turbojet C5 checked by content hash. |
| `baseline_saved_display_export` | **PASS** | Fresh saved source reread, original mm scale, actual source-export membership and standard glTF basis conversion. |
| `baseline_operating_wet_geometry` | **FAIL** | Original source has half-cut display walls and bore steps; Valved additionally35mm unsealed cassette span/5mm axis shift. This FAIL concerns the unchanged conceptual source. |
| `primary_source_locators_and_limits` | **PASS** | Direct primary excerpts/page/section/figure and conditions preserved; abstract-only Saito and incomplete publisher sections explicitly restricted. |
| `manufacturer_property_reference_conditions` | **PASS** | Official Alleima20C/reference-temperature properties and OutokumpuTable13 EN1.4307 RT/400C columns read independently; no hot allowable or lot qualification. |
| `measured_flame_phase_transfer` | **INSUFFICIENT** | No same-candidate measured heat-release/pressure/flame transfer response. Literature phase not transplanted. |
| `saved_full360_cold_geometry` | **PASS** | Independently reread world triangles; closed positive wet components, state-specific topology, actual section areas, gas-metal/stop Boolean screen. Shared Manifold3D kernel disclosed. |
| `GLB_membership_units_coordinates` | **PASS** | Exact node membership and independently parsed glTF metres/Y-up transformed to Blender Z-up; bidirectional saved-vertex distances. |
| `acoustic_producer_version` | **PASS** | Producer outputs match current frozen inputs and actual model code. V historical closed-at-chamber-front state archived; current retains19.25mm downstream pocket at physical seat. |
| `acoustic_open_independent_arithmetic` | **PASS** | Physical generalized eigenproblem, damped state eigenvalues, eliminated-pressure harmonic response and raw per-step storage/loss/mass replay; no primary imports. |
| `acoustic_open_energy_and_linear_mass` | **PASS** | E=.5ΣCp²+.5ΣMQ²; mass proxy includes entropy correction under imposed heat; acoustic rho0Q is not mean gas transport. |
| `same_boundary_acoustic_variant_comparison` | **PASS** | Baseline_proxy/minimum_change/acoustic_layout share frozen ambient, zero meanQ,100Pa/.05m initial pulse and loss/radiation definitions. Baseline full-wall/connection completion and borrowed closed-seat proxy remain explicit conditional assumptions. |
| `acoustic_sensitivity_arithmetic` | **PASS** | 36 one-at-a-time rows independently reconstructed; no confidence interval or measurement calibration. |
| `acoustic_grid_time_refinement` | **PASS** | 18 rows; same boundary, frequency2%,phase5deg,amplitude5% gates. Fine auxiliary keeps endpoint fields only, explicitly scoped. No CFD GCI inferred. |
| `forced_heat_Rayleigh_energy_replay` | **PASS** | Imposed q prime source and pressure correlation independently replayed from all-cell/all-face states. Positive phase driving is conditional and must exceed losses; not a flame loop. |
| `chemical_thermal_scalar_arithmetic` | **PASS** | 39402 comparisons including independent inner-temperature wall roots, chemical partition, phase, D2 and thermal penetration. Explicit incompatible heat-source pairings retained. |
| `thermal_producer_version` | **PASS** | Numeric CSV equality and producer code hash are separate checks; current code provenance required. |
| `straight_barrel_support_arithmetic` | **PASS** | 240 exact thick-cylinder/equilibrium and series spring support checks; no curved-bend/hot-weld/stability validation. |
| `thin_wall_5percent_approximation` | **FAIL** | Worst thin-wall hoop approximation relative error 7.614213%; exact Lame calculation used separately. Threshold remains5%. |
| `two_way_hot_gas_geometry_model` | **INSUFFICIENT** | Passive acoustic volume flow, nonlinear mean transport, chemistry and hot geometry are not a solved closed coupled engine. |
| `CFD_raw_arithmetic` | **PASS** | Independent ASCII mesh/fields and every saved snapshot; signed phi/storage/energy/conduction/normal-viscous-work replay. Completed 4/4 cases. |
| `CFD_mass_conservation` | **PASS** | Gross transient mass<=0.5%; separately final-half-window<=1%. Completed 4/4 cases. |
| `CFD_total_energy_conservation` | **PASS** | Conventional total-energy residual / gross enthalpy<=1%; separate from acoustic energy. Completed 4/4 cases. |
| `CFD_gauge_acoustic_energy` | **FAIL** | Ambient-subtracted E−h0M storage+flux / initial acoustic energy<=1%; no tolerance relaxation. Completed 4/4 cases. |
| `CFD_actual_boundary_mesh_properties` | **PASS** | Actual0 p/T/U mouth/wall types and values, stationary sleeve/wedge stations/volume, Cp/R/mu/Pr/endTime/dt match frozen cold contract. |
| `CFD_initial_Gaussian_perturbation_strict_arithmetic` | **FAIL** | Ideal unrounded Gaussian versus saved .14g absolute-pressure serialization: <=5e-9Pa quantization exceeds1e-9Pa absolute floor for some near-zero perturbations. Strict ideal comparison FAIL retained; actual .14g serialization contract separately checked, no tolerance relaxation. |
| `CFD_raw_pressure_and_finite_window_refinement` | **PASS** | Raw-p chamber averages; fixed20ms RMS and100Hz projection changes<=5% amplitude/5deg. Only1–2 low-frequency cycles; no precise mode/decay/GCI claim. |
| `CFD_full_CAD_physics_correspondence` | **INSUFFICIENT** | Cold surrogate straightens U and replaces actual port/reed geometry by fixed-open sleeve; only minimum_change is simulated, so no baseline/new-variant CFD performance ranking. Its mesh is not saved full CAD or reacting engine. |
| `CFD_grid_time_GCI` | **INSUFFICIENT** | No independently established three-grid asymptotic converged regime that also passes acoustic-scale energy gate. A small residual or visually similar cold trace is insufficient. |
| `self_excitation_and_hot_cycle` | **INSUFFICIENT** | No measured flame response or self-consistent heat/valve/gas feedback; forced cold/heat response is not self-excitation. |
| `mean_thrust` | **INSUFFICIENT** | No reacting full control-volume momentum balance/validated mean inflow or thrust measurement. |
| `hot_fatigue_and_life` | **INSUFFICIENT** | No actual metal/reed temperature/load spectrum/impact-material fatigue/creep/weld evidence. |
| `bench_validation` | **INSUFFICIENT** | No same-candidate calibrated physical pressure/flow/phase/thrust/temperature/endurance measurements. |
| `historical_mission_and_budget` | **INSUFFICIENT** | 30kg,15m/s,600s,500kKRW are historical unconfirmed targets, not current acceptance. |

## 원시 CFD의 실질적 제한

각 계산은 20 ms 냉간 laminar/slip·단열, 고정 열린 직선화 sleeve와 초기100 Pa Gaussian pulse다. 실제 U 곡률·사각6포트/움직이는 리드·화염·방사/외부유동을 포함하지 않는다. `phi`는 질량 flux, `rho0 Q′`는 선형 음향 질량 proxy이며 평균 유입량과 구별한다.

각 저장 시점의 polyMesh·p/T/U/rho/phi를 읽고 저장량과 부호 있는 경계 flux를 적분한다. 열유속 부호는 `−k gradT·n`, 점성 일 유출은 `−U·tau·n`이다. 저장된 normal-gradient 후처리는 `tau_xx=4μ/3 ∂Ux/∂x` 근사로 전체3D응력을 재구성한 것이 아니다. 큰 바탕 열에너지에 비해 작은 잔차만 보고 음향 진폭/감쇠 정확도를 승인하지 않는다.

| CFD case | 질량/절대수송 | 총에너지/절대엔탈피 | gauge/초기음향에너지 | 1% 음향기준 |
|---|---:|---:|---:|---|
| coarse | 4.65999e-05 | 4.59133e-05 | 0.0496693 | FAIL |
| fine | 5.60696e-05 | 5.58337e-05 | 0.0176235 | FAIL |
| medium | 5.84315e-05 | 5.80127e-05 | 0.0309704 | FAIL |
| medium_half_dt | 5.81294e-05 | 5.79022e-05 | 0.0167794 | FAIL |

## 압력·열·리드의 연결

`p′q̇′`의 양의 주기 적분은 주어진 모드/위상에서의 음향 구동이며, 평균 화학 출력이나 자기여진의 충분조건이 아니다. 경계 방출과 내부 소산을 넘어야 하고, 위상을 만드는 실제 혼합/증발/화염 반응과 포화는 입증되지 않았다. imposed heat의 부호 있는 에너지와 음향 일을 각각 보존한다.

## 문헌·열간 수명

직접 읽은 문헌의 URL/DOI/쪽/절/그림과 조건은 [SOURCE_AUDIT_KO.md](SOURCE_AUDIT_KO.md)에 있다. 공급사20°C 탄성계수·온도구간 평균 열용량과 냉간 compressor 충격/피로 시험을 고온 pulsejet 허용값으로 이전하지 않는다. 가정된 열시나리오와 화학 출력 조합 중 에너지 예산이 음수인 행은 그대로 남긴다. 알려지지 않은 실제 연료/분무·유량·벽온도·리드온도·열점·접촉 피로를 null/INSUFFICIENT로 유지한다.

## 재현·버전·실패 상태

[REPRODUCE_KO.md](REPRODUCE_KO.md), `run_independent_checks.py` 및 `verification_manifest.json`을 따른다. `failed_states/`와 `gate_history/`는 실제 실패/수정 전 기록이다. 초기 F GLB JSON 직렬화 오류, U형 전체 X 단면을 한 포트와 비교한 선택영역 오류, compact OpenFOAM list parser 오류를 원인과 함께 보존했다. 이전 V closed chamber-front 경계와 CFD gauge cancellation 비교도 현재 결과와 분리한다. 허용오차 변경으로 실패를 덮지 않았다.
