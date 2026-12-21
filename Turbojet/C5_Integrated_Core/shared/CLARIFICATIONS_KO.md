# 공통 해석 계약과 변경 기록 — 현재 C5-R1.3

- C5-R1 초기 통합 해시 `15ee75b1bd5d35f5f36c0f265454584fae9fd5082c121dbe364b1734c26d36f3`는 최종 계산 전 초안이다.
- C5-R1.1 중간 공통 입력 해시 `be55feeb61d48569630aba0949213fde2a3a988cbeae9740181860c24b7fae14`에서 신규 plenum 내부 경계 R41mm를 실제 디퓨저 내벽과 맞췄고 B의 명시적 eye metal-blockage 변수들을 반영했다.
- `blockage_eye=.97`은 금속 면적을 빼고 난 뒤의 추가 공력 막힘 계수다. 별도로 계산한 LE 금속 개구율과 정확히 한 번 곱한다. B 제안의 이전 .94 총괄 계수와 중복 사용하지 않는다.
- R1.1의 `geometry_only_equal_coefficients.compressor.eta_tt_impeller_ref=.72`는 순수 기하 비교에서는 **실제 동일 효율 .72를 유지하는 개입**의 목표다. 기존 flow-penalty 식을 보상하거나 Euler 일로 전압을 다시 계산해 구현하고 그 개입을 결과에 표시한다. 설계 운전점과 별도의 반사실적 비교이며 가정 효율 증가를 설계 성능 개선의 증거로 쓰지 않는다.
- `geometry...injectors.status`의 connected placeholder는 8개의 중공 stem 자체를 가리킨다. 완성된 환형 연료 매니폴드/펌프/미립화 노즐 설계는 제공되지 않았으며, CAD와 보고서에 미해결로 표시한다. 동결되지 않은 연결관 치수를 추가하지 않는다.
- 앞판 구멍·분배 면적은 새로운 냉간/조건부 열 장부 후보다. 스월러·재순환 안정화기·실제 분무 성능이 없으므로 점화/화염 유지/고온 운전 승인을 뜻하지 않는다.
- CFD의 첫 연결 porous 저항 시도에서 강한 선회 속도 전체가 normal-hole 저항에 부적절하게 들어가는 모델 문제가 발견됐다. 이 입력·로그·결과를 실패로 남긴다. 후속 정적 유체 CFD는 실제 임펠러 출구→디퓨저→복귀→플리넘 부분으로 범위를 한정하고, 연소실과의 연결은 별도 반복 0D/1D 네트워크로 평가한다. 전체 압축기/연소실이 공간적으로 해석됐다고 표현하지 않는다.

## R1.2: 실제 간섭을 드러낸 뒤 수정한 범위

R1.2 당시 입력 SHA-256은 `6c29cfcbf52b03ddb4881b30b0d0ec9cc74b0cda4262ce26e58118ce5b95461d`였다. R1.1 스냅샷은 `../00_audit/parameters_C5_R1_1_historical.json`에 감사용으로만 보존한다. 정확한 변경·부분 해시는 `../00_audit/R1_1_to_R1_2_diff.json`에 있다. 모든 `variants` 수치 입력과 기존 CFD 물리 경계값, 새 공동을 제외한 주 유로 형상은 변경 전과 동일하다.

F가 새 날개의 정상 두께를 포함한 벽 간섭을 먼저 발견했고 E가 실제 표면 간극을 수정했다. 이어 F가 회전 backplate와 정지 복귀 내벽의 **실제 내부 겹침**을 확인했다. 단순 접촉으로 무시하지 않고, 확장한 회전 원판 envelope를 정지 금속에서 차감하고 실제 backface 공동·정지 후면 덮개·미정 씰 인터페이스를 새로 정의했다. E 제안의 정확한 치수는 총괄이 `geometry.variants.*.backface_cavity`에 통합했다.

공동의 명목 후면/림 간극은0.3mm이고, 두 후보의 원판 뒤 면은 X150/151mm, 정지 덮개 앞 면은150.3/151.3mm다. R12mm, 축방향0.3mm의 씰 인터페이스 면적은22.619mm²다. 이 포트는 **물리 금속벽이 아니며 유체영역을 정의하는 계산 경계 cap**이다. 실제 씰/베어링/지지 구조나 CdA가 설계된 것은 아니다. 전체 유체영역에는 새 공동을 포함하고 표시용 절개와 섞지 않는다. 주 디퓨저 부분 CFD는 이 공동을 제외하므로 추가 풍손·열·재순환·씰 누설은 미해석이다. A의2% 외부 누설과150W 보조동력이 그 영향을 예측/보정한 값이 아니다.

6° 베인 대안은 목 용량 부족으로 기각 표시하고, 12° 대안을 `diffuser_alternatives.vaned_12deg_conditional`로 중앙 관리한다. 실제 베인 CAD/목/입사각/맵은 미확정이다. B의 Sutherland 점도 상수는 `system.properties.diagnostic_air_viscosity`로 옮겼다. Reynolds 진단 전용이며 성능/매칭 식에는 영향을 주지 않는다. C는 별도의 일정 점도2.3e−5Pa·s 근사를 사용한다.

CFD의 `inlet_velocity_COV=.20`이라는 이전 이름은 실제 ±20% 선회 정현파 **진폭**으로 구현됐다. 새 `inlet_swirl_amplitude_fraction=.20`을 사용하며 연속 함수 RMS COV는.20/√2=.141421이다. ROM의 별도 혼합 가정 `inlet_velocity_COV=.20`과 구별한다. 실제9개 CFD 유입 파형의 수치값은 변경하지 않았다.

최소안의 기존 shaft 끝X485mm가 정지 배기 centerbody 시작X474mm와 겹친 것도 F가 확인했다. E는 centerbody에 조건부 blind bore를 실제 생성했다. 새 독립 수치를 추가하지 않고, 공유 shaft반경8mm+공유 명목간극.3mm로 bore R8.3mm, shaft끝485mm+.3mm로 blind끝485.3mm를 유도한다. 이 **생성 규칙**은 .3mm를 placeholder 조립 간극으로 재사용한 것이며 검증된 고온 축 간극이 아니다. 해당 hot cavity 유체는 코어 유체와 별도 영역이고 미정 support/seal의 계산 인터페이스를 가진다. 성능 후보는 shaft와 centerbody가 겹치지 않아 같은 bore를 임의 추가하지 않았다.

S3→S4에서는 C의 잔류 선회/정압 분포를 D의 저속 저장소로 그대로 전달하지 못하는 모델 부족도 발견했다. 전압·전온·질량 handoff의 수치 일치와 물리적 운동량/정압 회복 적합성은 별개다. `component_compatible=true`는 현재 D 내부 오리피스/압력 장부의 필요조건 검사에 한한다. 최소안 C5A_0015는 S3선회144.46m/s·정압184.079kPa인데 D저장소는201.670kPa를 가정한다. 실제 de-swirl/recovery 근거가 없으므로 통합 성능 판정은 `INSUFFICIENT`다. 이 진단으로 명목 근을 몰래 바꾸거나 실제 공기 유입이0이라고 단정하지 않는다. A/D/F의 별도 원시 진단과 공통 상태표를 함께 읽어야 한다.

`freeze_parameters.py`는 현재 R1.2를 재생성하는 도구가 아니라 제안 통합의 **역사적 초안 importer**다. 기본 실행을 막아 동결 입력을 우발적으로 덮어쓰지 않게 했다. 일반 재현/모델 재생성은 현재 parameters.json을 읽기만 한다. 다른 파라미터를 시험할 때는 별도 복사본을 사용하고 새 해시/결과/모델로 분리한다.

## 최종 R1.3: CFD 입구 가정까지 공통 파일에서 관리

현재 활성 입력 SHA-256은 `4efaf0a9392704611e7d11cc54700beeff8bbe1e4c341bf5e0fe0059f56ce2da`다. R1.2의 ±1% 전압 분포 가정은 CFD 생성 코드/개별 case에만 남아 있었고 F가 이를 부분적 입력 중앙화로 지적했다. 이를 해소하기 위해 실제 사용하던 **동일한 값**을 공통 입력으로 옮겼다: `inlet_total_pressure_amplitude_fraction=.01`, `inlet_turbulent_k_m2_s2=340`, `inlet_turbulent_omega_s_inv=10000`, `cfd_air_viscosity.Prandtl_number=.71`이다. 모두 측정되지 않은 냉간 CFD 모델 가정이다. 유입 rotor wake를 측정했다는 뜻이 아니다.

정확한 변경은 `../00_audit/R1_2_to_R1_3_diff.json`, 과거 스냅샷은 `../00_audit/parameters_C5_R1_2_historical.json`이다. 모든 수치 설계 variants와 모든 geometry variants는 완전히 동일하다. CFD 생성기는 새 공통 키를 실제로 읽고9건을 다시 실행한다. 전체 모델은 Boolean 재설계를 반복하는 대신 저장 정점/삼각형의 불변을 확인하면서 새 공유 해시를 메타데이터에 기록한 뒤 새 Blender 프로세스로 다시 열고 변환한다. 실패/근거 부족 판정을 바꾸기 위한 개정이 아니다.
