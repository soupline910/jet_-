# C5 원심 압축기: 공개 기준 자료와 새로운 조건부 후보

**계산 가능한 새 후보는 만들었지만, 실제 성능이 확인된 압축기는 아직 아니다.** 최소 변경 D140과 성능 우선 D160은 공개 NASA 기준 장치와 구별한 새 매개변수 형상이다. 이 보고서의 압력비·효율 곡선은 Euler 일, 속도삼각형, 압축성 연속식과 가정 손실계수를 연결한 **미보정 축소모델**이다. 실제 압축기 맵·회전 시험·허용 회전수·서지 여유를 제공하지 않는다.

후보 설계·상태 입력은 root 소유 [shared/parameters.json](../shared/parameters.json) C5-R1.3, SHA-256 `4efaf0a9392704611e7d11cc54700beeff8bbe1e4c341bf5e0fe0059f56ce2da`에서만 읽었다. 제안 스냅샷 `proposed_parameters.json`은 실행 입력이 아니다. 650×OD180, 임펠러140mm는 출발 형상이며 요구조건이 아니다. 과거 30kg·15m/s·600초·50만원도 이번 압축기 크기를 역산하는 요구로 사용하지 않았다.

## 공개 근거를 실제로 어디까지 읽었는가

| 출처 | 확인한 자료와 정확한 위치 | 후보에 적용하는 범위 |
| --- | --- | --- |
| [H1 NASA HECC 2023](https://ntrs.nasa.gov/citations/20230008978), Harrison/McNichols/Blaha, GT2023-103128, DOI [10.1115/GT2023-103128](https://doi.org/10.1115/GT2023-103128) | NTRS 메타데이터와 발표 PDF 추출문. parameter table, BLM/BLP performance, Data Archive 슬라이드. B 추출문에는 page boundary가 없었지만 F가 공식42쪽 PDF를 별도 열람하여 PDF11/slide11 parameter table,16/slide16 TPR,26/slide26 component comparison,41/slide41 gap 효과를 확인했다. | 11lbm/s, N21789, stage PR4.55, impeller PR5.1, 15+15, nominal backsweep30°의 **별도 기준 장치**. 본 후보 맵으로 복제하지 않음. |
| [C1 NASA CC3 2013](https://ntrs.nasa.gov/citations/20140009583), Kulkarni/Beach/Skoch, NASA/TM-2013-216566, AIAA2013-3631 | 전체 PDF 추출문, Table1, Figures3·8·9–14, Discussion/Conclusion. B 추출문에는 대부분 page boundary가 없었다. F 별도 확인: PDF8/printed4 Table1·rake 평균, PDF9/printed5 BC, PDF10/printed6 계산 평균, PDF11/printed7 Fig8, PDF14/printed10 model 차이. | D431mm, N21789, 4.54kg/s, 15+15, backsweep50°, b2=17mm. diffuser turbulence-model 오차와 clearance/measurement station의 중요성. |
| [H2 HECC 설계 보고서 개정본](https://ntrs.nasa.gov/citations/20180001471), Medic 외, NASA/CR-2014-218114/REV1, 2017-10 | 전체 추출문 약55만자. Table2 p41, scaling §4.4 p45, 기계설계 §5.1.1 p49, burst/LCF/Campbell pp58–61, 제작 §6.1 pp63–64. AppendixC 실제 수치좌표: hub p213, shroud p217, main 11단면 pp220–250, splitter 11단면 pp253–283. | 공개 좌표가 실제로 존재함을 확인. **Design-Intent hot/no-fillet 형상**이며 실험한 As-Manufactured 형상과 같지 않음. |
| [H3 HECC Archive 사용자 지침 개정본](https://ntrs.nasa.gov/citations/20250000831), Harrison III, NASA/TM-20240003692/REV1, 2024-12 | §4.1 p6 좌표/단위, §4.4 p8 습도/물성, §4.5–4.6 p9 간극/형상 차이, Table3·§5 p10 주요 치수/설계점, §6.1 pp11–12 hot/cold·intent/manufactured 구별. Revision footer 2024-12-23. | 원래 시험 맵은 As-Manufactured 장치용. 좌표종류·간극·열변형을 섞지 않는 근거. |
| [H4 HECC 형상 차이 조사 2024](https://ntrs.nasa.gov/citations/20240014139), Robles Vega 외, GT2024-125360, DOI [10.1115/GT2024-125360](https://doi.org/10.1115/GT2024-125360) | NTRS 메타데이터·PDF 추출문, Abstract/Conclusions. | splitter LE, fillet, 두께, TE 반경 차이가 성능에 미치는 영향. nominal 좌표만 맞아도 측정 맵이 보장되지 않음. |

F의 별도 페이지/주장 검토는 [독립 원문 감사](../07_verification/SOURCE_AUDIT_KO.md)에 있다. 이 보완을 B가 PDF 바이너리나 그림 픽셀을 확보했다는 뜻으로 사용하지 않았다.

메타데이터·URL·열람 범위·해시를 [sources/primary_metadata.json](sources/primary_metadata.json)에, 실제 PDF 추출문을 [NASA_primary_fetched_text.md](sources/NASA_primary_fetched_text.md), [HECC_rev1_fetched_text.md](sources/HECC_rev1_fetched_text.md), [archive guide/2024 조사 추출문](sources/archive_guide_and_2024_geometry_fetched_text.md)에 보존했다. [공개 좌표 실제 발췌](sources/HECC_actual_coordinate_excerpt.md)도 남겼다. Firecrawl credit/Tavily 월 한도가 막혀 Exa 커넥터를 사용했다. NASA/Google archive 호스트는 shell의 강제 허용 목록에 없으므로 직접 접속하지 않았다.

공식 [NASA-HECC-Data-Archive.zip](https://storage.googleapis.com/hecc-data/NASA-HECC-Data-Archive.zip) 링크와 내용 설명은 확인했으나 **ZIP 바이너리, solid model, 기계 판독용 section 파일, 실측 map CSV는 확보하지 않았다.** PDF 바이너리·페이지 이미지도 이번 폴더에는 없다. 추출된 AppendixC는 실제 공개 수치자료지만 다열 표 순서·중복·loop를 원본 페이지와 대조하지 않았으므로 이를 즉시 검증된 CAD로 재구성했다고 주장하지 않는다. H3는 2024년10월 archive의 누락된 tip section 보충과12월 hot As-Manufactured 좌표 추가를 명시한다. 이 버전 차이도 해소해야 한다.

## 세 형상의 판단

| 형상 | 이번 상태 | 조건과 남은 일 |
| --- | --- | --- |
| C3 기준 | **형상만 확인, 성능 미평가** | 실제 입력은12개 상징 날개다. 아래 수치는 β/η/σ를 별도로 가정한 대리 비교이며 기준 로터의 실제 성능이 아니다. |
| 최소 변경 D140 | **조건부 설계 후보** | D140/eye/b2를 유지하면서 meridional·twist·두께·cold gap을 정의. N52k·ṁ0.20은 크기 비교용 선택값. |
| 성능 우선 D160 | **조건부 설계 후보** | D160, 큰 eye, b2=6mm, 12+12, 완만한 더 큰 하류 장치와 연결. N48k·ṁ0.27은 별도 크기 선택값. 크기·가공 부담이 증가하며 우월성은 실측되지 않음. |

기준 생성코드는 r=24+46t mm, θ=−0.70t, xfront=94+40t mm, rear x142mm의 상징 날개를 만든다. tip의 b2≈8mm, 원주 두께≈3.22mm, 국부 planar exit angle≈43.2°를 읽을 수 있지만 aerodynamic LE·fillet·재료·실행 맵이 없다. tip-front x134와 nominal shroud-back x134의 일치는 **운전 가능한 zero gap이 아니다.** C4의20개 정적 경로가 통과했다는 사실을 이 날개의 압축 능력으로 전환하지 않았다. 원본 C3 BLEND SHA `bdf6aa250309b77f3f68e3e2fbf6dc84f057f31976bced4c83e860defb4cb900`은 수정하지 않았다.

### 치수와 각도 정의

각도 β는 뒤쪽 접선에서 meridional 상대유동 방향으로 잰 각도다. exit β=90°가 radial blade이며 nominal backsweep은90°−β다. 본 모델의 β55/60°는35/30° backsweep에 해당하지만, NASA의 복잡한 spanwise metal-angle field를 복제한 것은 아니다.

| 형상 | D2 mm | eye hub/tip R mm | b2 mm | main+splitter | β2 ° | LE/TE 두께 mm | cold gap mm |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 기준 형상 대리계산 | 140 | 18/32 | 8 | 12+0 | 43.19 | 1.104/3.22 | 0 |
| 최소 변경 D140 | 140 | 18/32 | 8 | 12+0 | 60.00 | 0.8/1 | 0.3 |
| 성능 우선 D160 | 160 | 20/42 | 6 | 12+12 | 55.00 | 0.8/1 | 0.3 |

새 후보의 hub/shroud는 각각6개 실제 (x,r) control point로 정의했고, hub/mid/shroud β도6점 표를 지정했다. 두께는 meridional t=[0,.25,.5,.75,1]에서 [.8,1.2,1.2,1.1,1.0]mm이고 D160 splitter는 t=.5에서 시작한다. `dθ/ds_meridional=−cotβ/r`를 TE θ=0에서 역적분해 CAD loft를 구성하는 매개변수 정의다. 정확한 좌표·각도·단위는 [동결 파일](../shared/parameters.json)의 `geometry.variants.*.compressor`에 있으며 CAD 담당이 이를 소비한다. 이 곡선과 두께는 공력·강도·공구 접근성을 검증한 제작 단면이 아니다.

![Meridional과 metal angle](figures/candidate_meridional_and_angles.png)

## 계산 계약과 물리 동력

S1은 임펠러 입구 절대 전압력/전온, S2는 임펠러 출구 절대 전압력/전온이다. 이 모듈은 **impeller_only**이고 diffuser/return/plenum의 압력손실은 담당 C가 S2 하류에서 한 번 적용한다. 종전 C2의 whole-stage η=.72를 실측 impeller efficiency로 가져온 것이 아니다. 여기의 .72/.75는 새로운 가정 입력이다.

기본식은

\[
U_2=\pi D_2N/60,\quad C_{\theta2}=\sigma\left(U_2-C_{r2}\cot\beta_2\right),\quad
\Delta h_{imp}=U_2C_{\theta2},\quad P_c=\dot m_a\Delta h_{imp}.
\]

σ는 위 식으로 **명시한 multiplicative swirl coefficient**다. Wiesner 등 특정 경험식으로 보정한 값이라고 부르지 않는다. Cp/R 일정, inlet prewhirl=0, adiabatic rotor와 균일 출구를 가정했다. η(q)=ηref−k(q−1)²이며

\[
T_{t2}=T_{t1}+\Delta h/c_p,\quad
P_{t2}/P_{t1}=\left(1+\eta_{tt,imp}\Delta h/(c_pT_{t1})\right)^{\gamma/(\gamma-1)}.
\]

압축기 동력은 `ṁ×Euler 비일`이며 η로 다시 나누지 않는다. 위 η는 주어진 물리 비일에서 얻는 전압비를 정의한다. S2 static state는 절대 속도의 운동에너지를 빼서 계산하고 `ṁ=ρ2 Cr2 A2`를 풀었다. 임의의 유량·압력비·온도를 동시에 강제하지 않았다.

입구 면적은 hub–tip annulus에서 각 반경의 LE nominal β에 따른 `Z tLE/sinβ` 투영 금속을 적분해 뺀 뒤 aero factor .97을 곱했다. 출구도 `A2=(2πR2−Z_TE tTE/sinβ2)b2×.97`이다. 금속과 aero blockage를 중복 차감하지 않았다. 3D blade throat·incidence/경계층·leakage를 대체하는 모델은 아니다.

### 별도 reference point 결과

S1 Pt=100311.75000Pa, Tt=288.15K. baseline/minimal은 N52k·ṁ.20, performance는 N48k·ṁ.27이다. 서로 다른 크기 조건이므로 이 표만으로 효율·추력 우열을 판정할 수 없다.

| 항목 | 기준 형상 대리계산 | 최소 변경 D140 | 성능 우선 D160 |
| --- | --- | --- | --- |
| S2 전압력 kPa | 160.004 | 241.677 | 272.405 |
| S2 전온 K | 379.489 | 402.393 | 414.996 |
| S2 정압 kPa | 119.396 | 158.142 | 170.821 |
| S2 정온 K | 349.053 | 356.493 | 363.216 |
| 임펠러 전압비 | 1.5951 | 2.4093 | 2.7156 |
| 가정 ηtt,imp | 0.4500 | 0.7200 | 0.7500 |
| Euler 비일 kJ/kg | 91.796 | 114.814 | 127.480 |
| 압축기 물리 축동력 kW | 18.359 | 22.963 | 34.420 |
| 외주속도 m/s | 381.18 | 381.18 | 402.12 |
| 출구 반경속도 m/s | 56.41 | 39.15 | 59.81 |
| 출구 선회속도 m/s | 240.82 | 301.21 | 317.02 |
| eye tip 상대 Mach | 0.589 | 0.581 | 0.650 |
| 출구 절대 Mach | 0.661 | 0.803 | 0.845 |

S2의 전압력과 정압을 구별해야 한다. 예를 들어 D160의 전압력272.405kPa는 국부 정압170.821kPa와 같지 않다. C에 전달한 Cr/Cθ/Pt/Tt는 위 가정하에서 서로 에너지·질량이 맞는 균일 경계값이며 실측 jet/wake·tip leakage profile이 아니다.

## 최소 면적, inlet incidence와 간극

| 항목 | 기준 형상 대리계산 | 최소 변경 D140 | 성능 우선 D160 |
| --- | --- | --- | --- |
| eye 기하 면적 mm² | 2199.1 | 2199.1 | 4285.1 |
| LE 금속 투영 open fraction | 0.8403 | 0.8843 | 0.8638 |
| eye 유효면적(가정) mm² | 1792.4 | 1886.3 | 3590.5 |
| 선언 Mrel≤.95의 최소 eye 유효면적 mm² | 876.8 | 876.8 | 1242.9 |
| exit 유효 반경유동면적 mm² | 2974.9 | 3305.5 | 2754.9 |
| exit 한 passage의 상대 normal throat mm² | 174.93 | 245.93 | 96.94 |
| 입구 hub incidence, triangle−metal ° | 4.32 | 2.74 | 3.10 |
| 입구 tip incidence, triangle−metal ° | 3.78 | 2.47 | 1.63 |
| cold gap/b2 | 0.0000 | 0.0375 | 0.0500 |

Mrel=.95는 음속 여유를 살펴보는 모델 screening 한계이며 blade 공력 한계가 아니다. 최소 eye 면적이 충족되어도 passage가 3D로 막히지 않고 충분한 효율을 낸다는 뜻은 아니다. nominal LE와 reference triangle은 약2–3° 차이가 남고 off-design에서는 더 커진다. 코드가 |incidence|>5°를 경고해도 이를 실측 stall 경계로 해석하지 않는다. b2·gap·thickness를 바꾸면 유효면적과 유량계수·손실을 함께 재평가해야 한다.

## N–ṁ–배압 family와 불확실성

![미보정 impeller family](figures/conditional_impeller_family.png)

공유 입력의 N30/45/52/60krpm과 후보 자체 Nref48krpm, 공기 .015–.60kg/s를 실제 계산했다. 총793개 계산행은 [speed/flow CSV](results/reduced_order_speed_flow_sweep.csv)에 있다. 사용 가능한 **모델** 구간은 corrected-speed ratio .50–1.15, q=.60–1.50 및 선언된 Mach screen으로 제한했다. static-inlet reference에서 D140 N52k의 q범위는 .1188–.2970kg/s, D160 N48k는 .16038–.40095kg/s이다. 이것은 설계자가 고른 미보정 모델 적용 구간이며 실제 stall/choke 여유가 아니다.

N60k는 계산했으나 D140에서 N/Nref=1.15385, D160에서1.25여서 선언한1.15 상한 밖이다. 코드는 이를 유효 곡선으로 숨기지 않는다. 저유량 또는 고유량에서 eta식/연속식이 성립하지 않는 경우도 명시적으로 invalid 처리하고 PR을 맞추기 위해 N이나 면적을 조작하지 않는다.

각 N·ṁ에서 이 모델이 제공하는 S2 **전압력**이 해당 family의 available-backpressure 좌표다. [curve_envelope_summary.csv](results/curve_envelope_summary.csv)는 sample별 Pt2/유량 범위와 dPt2/dṁ의 양·음 구간 수를 남긴다. 임의의 세 번째 배압을 동시에 독립 지정한 실험 맵이 아니다. 실제 하류 정압 스윕은 C의 CFD와 A의 coupled matching에서 따로 수행한다. 곡선의 양의 기울기, steady solver 실패, 또는 해 부재만으로 surge·stall onset을 진단하지 않는다. CC3 연구 자체도 Figure8에서 computed speedline을 stall까지 가지 않았다고 명시한다.[C1]

η·σ 범위는 실측 신뢰구간이 아닌 **의도적으로 넓힌 가정 corner**다. 예측 uncertainty를 통계적 확률로 표현하지 않았다.

| 형상 | 가정 ηref 범위 | 가정 σ 범위 | corner PRimp 범위 | corner 물리축동력 kW |
| --- | --- | --- | --- | --- |
| 기준 형상 대리계산 | [0.25, 0.7] | [0.6, 0.9] | 1.233–2.353 | 14.30–22.90 |
| 최소 변경 D140 | [0.55, 0.8] | [0.76, 0.9] | 1.866–2.798 | 20.53–24.73 |
| 성능 우선 D160 | [0.6, 0.82] | [0.78, 0.93] | 2.059–3.129 | 29.86–36.71 |

다른 η에서 static density가 달라지므로 Cr와 Euler 일도 작은 폭으로 다시 변한다. corner 모두가 모델 Mach 범위 안에 들어온다는 의미는 아니므로 `status`를 함께 읽어야 한다. diffuser·combustor·터빈·누설의 불확실성은 이 표에 포함되지 않으며 A가 separately 연결한다.

## 공개 HECC 형상을 단순 축소할 수 없는 이유

H3 Table3의 As-Manufactured 평균 D430.8348mm, b15.24mm, gap.3048mm와 N21789·ṁ4.98952kg/s를 별도 benchmark로 사용했다. H2의 Design-Intent hot 좌표와 이 As-Manufactured 치수를 섞어 동일 맵이라고 하지 않았다. [상사 계산 CSV](results/reference_similarity_audit.csv)의 Re·유량계수 비는 inlet ρ/μ/가스가 같다는 제한 아래 계산한 비율이다.

| 후보 | D 축척 | U2/기준 U2 | Re/기준 Re | 유량계수/기준 | gap/기하상사 gap | b2/D |
| --- | --- | --- | --- | --- | --- | --- |
| 최소 변경 D140 | 0.325 | 0.776 | 0.252 | 0.490 | 3.03 | 0.0571 |
| 성능 우선 D160 | 0.371 | 0.818 | 0.304 | 0.480 | 2.65 | 0.0375 |

같은 Mach를 유지하려면 N∝1/D, 같은 flow coefficient라면 ṁ∝ρUD²가 필요하다. 작은 직경만 따라 줄이면 Reynolds 수·상대간극·상대거칠기·필렛/두께 비와 압축성 상태를 동시에 맞추기 어렵다. 실제 후보는 HECC와 U·flow coefficient·b2/D가 다르므로 HECC83.8% 효율이나 시험 맵을 가져올 수 없다. 본 후보 inlet-based Re는 D140 약3.53×10⁶, D160 약4.31×10⁶이나 이것이 Reynolds scaling 오차가 없다는 뜻은 아니다.

절대 Re 진단에는 `μ(T)=μref(T/Tref)^(3/2)(Tref+S)/(T+S)`의 표준 Sutherland 근사를 썼다. μref=1.716×10⁻⁵Pa·s, Tref=273.15K, S=110.4K는 구성법칙 정의 계수이며 후보별 설계 선택값이 아니다. R1.2부터 이 선언도 동결 입력의 `system.properties.diagnostic_air_viscosity`에서만 읽으며 A/B loader가 component config에 주입한다. T는 eye의 absolute-static Ts1이다. 정확한 외부 원문 URL은 이번에 확보하지 않았으므로 이 계수를 NASA 실측 물성에서 얻었다고 인용하지 않는다. 코드 위치와 단위/식을 [property_model_metadata.json](results/property_model_metadata.json)에 선언했다. μ와 absolute Re는 head·pressure·flow·shaft-power matching에 사용되지 않는 진단값이다. C의 독립적인 constant-viscosity CFD 근사와도 구별한다. 위 reference Re 비율은 양쪽 inlet μ가 같다는 별도의 상사 가정 아래에서만 유효하다.

가정 roughness height1/5/20µm에서 k/b2는 D140 .000125/.000625/.0025, D160 .000167/.000833/.00333이다. 이는 제조 표면의 등가 roughness 시나리오이며 Ra를 검증된 equivalent sand roughness로 변환한 값이 아니다. 가공 공차가 직경 비율대로 축소된다고 가정하지 않았고, leakage/roughness correction을 보정할 데이터도 없다.

H3는 실험한 제조 형상이 설계 의도와 splitter LE metal angle·TE 반경·두께에서 차이가 있다고 설명한다. 모든 experimental data는 As-Manufactured이며 hot As-Manufactured coordinate의 최대 cold–hot 변위 약.040in도 문서화한다. H4는 splitter LE 차이가 큰 성능 영향을 낸 사례다. 따라서 문헌의 공개 좌표를 구했다는 사실만으로 작은 DIY impeller가 같은 성능을 낸다고 할 수 없다.

## 강도·열팽창·제작 보류 항목

회전 backplate와 return-inner wall 사이에는 실제 backface cavity·seal 경로가 필요하다. 뒤판/벽 간섭을 피하도록 cavity 형상을 추가하는 작업은 CAD 연결성의 수정이며, leakage·disk windage·열전달 계산의 검증이 아니다. 공유 system의 2% seal leak과150W shaft auxiliary power는 독립적인 가정값이다. 이 두 수치를 해당 cavity의 실제 누설량·마찰동력 예측으로 해석하지 않으며, 압력분포·회전체/정지벽 간격·seal 형상·회전유동·열상태가 닫힐 때까지 physical hold를 유지한다.

재료를 선정하지 않은 상태에서 **허용 N이나 허용 금속온도를 발행하지 않는다.** 현재 reference N은 수치 비교 좌표이고 spin/hot physical test는 수행하지 않았다. `rotor_screen.allowed_N_rpm=null`을 코드와 결과에 유지했다.

가상 ρmetal=2700kg/m³, ν=.33을 대입한 characteristic ρU²는 D140392MPa, D160437MPa다. 구멍·blade·fillet·열응력이 없는 일정 두께 solid thin disk의 center stress 식 `(3+ν)ρU²/8`은 각각163/182MPa를 준다. **실제 rotor von Mises, 최대응력, 안전율, burst 허용값이 아니다.** 보어·구속·blade 질량·attachment·복합응력·가공 결함·잔류응력·재료의 온도별 yield/fatigue/creep를 포함한3D평가가 필요하다.

가상 α=23×10⁻⁶/K로 ΔT50/100/150K에서 계산한 자유 radial growth는 D140 .0805/.161/.2415mm, D160 .092/.184/.276mm다. 가스 전온을 금속온도로 바꾸지 않았다. 또한 **radial growth를 axial outlet gap .3mm에서 바로 빼면 안 된다.** 실제 blade/shroud 정상방향 변위, casing growth, disk axial growth, runout/eccentricity, bearing displacement와 assembly tolerance를 함께 투영해야 hot clearance가 된다.

H2 §5.1.1/6.1의 원래 HECC는 Ti6Al4V forging의 초음파검사, simultaneous5-axis point milling, 별도 coupling·balance·runout 계측을 거쳤다. 보고서에는 가공 손상과 과도 runout, 전문 조직의 검토/수정도 기록되어 있다. 그 장치의 burst/LCF/HCF/Campbell 판단은 그 재료·형상·온도·하중용이므로 C5에 이전하지 않는다. 새 후보의 .8–1.2mm blade와 splitter, 복잡한 LE/fillet은 단순 판재 용접·임의 cast/printed rotor로 바꾸어 같은 회전 강도를 갖는다고 할 근거가 없다. billet/forging 재료성적·열처리·공구접근성·최소 fillet·blade두께 공차·표면상태·균형·NDI를 먼저 확정해야 한다.

## 재현과 다음 증거

```bash
python 03_compressor/compressor_model.py --config shared/parameters.json --out 03_compressor/results
python 03_compressor/verify_compressor.py
python 03_compressor/reference_scaling.py
python 03_compressor/make_figures.py
python 03_compressor/make_report.py
```

CLI는 표준 Python 라이브러리만 사용하고 그림만 NumPy/Matplotlib을 사용한다. [results.json](results/results.json), [3형상 reference CSV](results/variant_reference_points.csv), [η/σ corner CSV](results/eta_slip_sensitivity.csv), [검산 JSON](results/verification.json)에 source/config 경계와 수치가 있다. 질량·전엔탈피·Euler·torque·정압/전압 변환·기체상태 closure는 reference3점에서10⁻¹⁰보다 작았고, nonfinite/negative/zero input 및 eye capacity 초과15건을 거부했다. 이는 방정식·단위 검산이며 실험 검증이 아니다.

공개 archive의 정확한 As-Manufactured hot/cold 파일·측정 map·tip-gap metadata를 확보하고 단위·span·loop를 대조하면 공개 benchmark 재현을 진행할 수 있다. 새 후보에는 그와 별도로 geometry-resolved3D 공력, 실제 incidence/exit profiles·leakage·clearance·roughness, material/thermal/modal 평가와 계측 가능한 compressor/turbine matching 근거가 필요하다. 현재 결론은 **새 매개변수 후보와 일관된 조건부 계산을 제공했으며, 실제 자기구동 엔진 성능·제작 승인·안전한 운전 영역은 열려 있다**까지다.
