# C5 디퓨저·복귀 통로·플리넘 검토

**디퓨저/복귀 계통의 조건부 손실 모델과 실제 OpenFOAM 실행 기록을 만들었으나, 수렴한 CFD 해는 확보하지 못했다.** 최종 냉간 9 case는 모두 음의 온도로 종료했고, 압력회복·손실·유량을 CFD로 검증했다는 결론은 내리지 않는다. 세 격자가 있다는 사실로 GCI 또는 격자 독립을 주장하지 않는다. 아래 수치 비교는 명시된 계수에 의존하는 1D 선별 계산이다. 제작·허용 회전수·연소·600초 운전의 승인이 아니다.

입력의 단일 기준은 [공유 매개변수](../shared/parameters.json)의 **C5-R1.3**, SHA-256 `4efaf0a9392704611e7d11cc54700beeff8bbe1e4c341bf5e0fe0059f56ce2da`다. 실행별 원본 해시는 `cfd/cases/*/*/case_metadata.json`, 계산 해시는 [loss_comparison.json](results/loss_comparison.json), 바이너리·도구 버전은 [input_provenance.json](input_provenance.json)에 있다. C3 원본 BLEND SHA-256은 `bdf6aa250309b77f3f68e3e2fbf6dc84f057f31976bced4c83e860defb4cb900`이며 변경하지 않았다. C4의 20개 선분 경로 검사는 정적 연결성 근거이고, C3의 x551–650 mm 배기 CFD는 이번 디퓨저 성능 근거가 아니다.

## 1. 스테이션과 중복 손실 방지

현재 C5 계약은 **B의 S1→S2 임펠러만의 전압/전온 상승 → C의 S2→S3 디퓨저·복귀·플리넘 전압 손실 → D의 S3→S4 연소기**다. C2의 역사적 2→3 압력비/효율은 디퓨저와 복귀 통로를 포함한 압축기 계통 전체였으므로 그 값에서 C의 손실을 다시 빼면 중복이다. C5의 계통 효율은 B와 C를 합친 결과로 계산해야 한다.

API는 `diffuser_model.evaluate(mdot_air_kg_s, Pt2_Pa, Tt2_K, compressor_result, config)`이며 `A2_effective_m2`와 `Ctheta2_m_s`를 B에서 받는다. 전압 손실은 입구 동압 기준 하나로 모든 요소를 묶지 않고 각 요소의 국부 속도/면적을 사용한다. C는 축일·열추가를 하지 않으므로 `Tt3=Tt2`다. D의 포트 차압이나 연소기 전압 손실은 C에 포함하지 않는다.

`Cp=(p3−p2)/(Pt2−p2)`, `omega=(Pt2−Pt3)/(Pt2−p2)`로 정의한다. `Pt`는 절대 전압, `p`는 절대 정압이다. 1D 모델은 단면 균일 상태이며, CFD 진단 평균은 저장된 `phi`의 절대값 가중 평균이다. 큰 역류가 있는 실패 필드의 평균은 성능 판정에 사용하지 않는다.

## 2. 실제 형상에서 바꾼 항목

| 구분 | 임펠러 출구 | 진짜 반경방향 디퓨저 출구 | 복귀 입구 반경 | 플리넘 끝/케이싱 |
|---|---|---|---|---|
| 기존 형상의 선별 대리 | r70/b8 mm | r78 mm, 비 1.114 | Ri78–Ro84 mm, 국부 6 mm | x228 mm / OD180 |
| 최소 변경 | r70/b8 mm | r78 mm, 비 1.114 | Ri74–Ro84 mm, 10 mm | x242 mm / OD180 |
| 성능 우선 후보 | r80/b6 mm | r112 mm, 비 1.400 | Ri110–Ro124 mm, 14 mm | x265 mm / OD254 |

기존 내부 복귀 벽은 x150의 r78에서 x220의 r41까지 내려간다. **6 mm가 70 mm 길이 전체의 균일 간격이라는 해석은 틀리며**, 6 mm는 시작 부분의 국부 목이다. 연료 매니폴드/분기관은 x214 부근에 있어 단면별 방해가 달라진다. 기존 플리넘의 앞판까지 8 mm라는 짧은 축방향 공간도 분배/혼합 검토 대상이다.

초기 OD230·D160·r3=112 mm 제안은 굽힘 공간이 없어서 배제했다. 케이싱 반경에서 3 mm 벽을 빼면 112 mm뿐이므로 그 반경을 디퓨저 출구와 굽힘 외곽으로 동시에 사용할 수 없다. 최종 성능 후보는 외측 굽힘 r124와 3 mm 벽을 위한 **OD254**를 채택한다. 최소 변경안은 OD180을 보존하면서 진짜 디퓨저 반경을 78 mm로 둔다. 외측 굽힘 반경을 디퓨저 출구 반경으로 바꿔 부르지 않는다.

성능 후보의 외측 굽힘은 R12 mm, 내측은 R4 mm의 서로 다른 양의 반경에서 시작해 복귀 간격 14 mm로 이어진다. 공유 CAD와 CFD는 같은 7.5° 간격의 12개 호 분할을 쓴다. 해석 호와 facet의 최대 차이는 외측 약 25.7 µm, 내측 약 8.56 µm다. [geometry_correspondence.json](cfd/geometry_correspondence.json)은 **S2→S3 벽의 좌표**를 비교하며 전체 엔진 유체 토폴로지의 동일성을 주장하지 않는다. 최소 변경은 명시적인 miter 형상이고 매끈한 곡관으로 표시하지 않았다.

최종 CAD는 독립 간섭 검사에서 확인한 rotor backplate–return 내벽 충돌을 피하기 위한 별도 backface clearance cavity와 선언된 seal 경계를 추가한다. **이번 CFD에는 그 회전체 뒤 공동과 seal 유로가 없다.** 따라서 공동 windage, backface pumping, seal 누설·재유입 손실은 검증하지 못했다. A가 사용하는 공기 2% seal 손실은 계통 가정이며 이 공동의 실제 누설 계측값이나 본 CFD 결과가 아니다.

![CFD가 포함하는 벽 범위](figures/physical_CFD_meridional_scope.png)

## 3. 손실 모델과 같은 조건 비교

모델은 `ṁ=ρCr Aeff`, `T=Tt−(Cr²+Ctheta²)/(2Cp)`, 완전기체 전압–정압 관계로 S2를 복원한다. 전압 손실 장부는 다음 항목을 분리한다.

| 항목 | 기준과 가정 |
|---|---|
| 반경방향 벽 마찰 | Darcy f=0.024, 범위 0.018–0.040; 나선 경로 길이 `(r3−r2)/sin(alpha2)`와 높이 기준 Dh 사용 |
| 출구 비균일성 혼합 | 속도 변동계수 0.20, 범위 0.10–0.35의 조건부 입력. 측정 jet/wake가 아님 |
| 디퓨저 분리 여유 | 노출된 K 가정. 벽/압력 구배 CFD로 보정하지 못함 |
| 90° 복귀/단면 확대 | 복귀 국부 meridional 동압과 별도 K, 확대 손실 장부 |
| 이차류/잔류 스월 | 접선속도 동압의 별도 분율. swirl retention과 혼합 계수 모두 미보정 |
| 플리넘·연료 배관 방해 | 공유 gross area와 가정 투영 막힘 비율로 `Aeff`; 실제 관은 CFD에서 해상하지 않음 |

정압 회복과 전압 손실은 다르다. 스월 운동에너지가 줄어 정압이 올라가면서도 전압은 내려갈 수 있다. 소형 유로의 경계층·Re·가공 거칠기와 강한 스월의 분리에는 경험 계수 모델의 한계가 크다. 이 장부는 설계 성능 맵 또는 보정된 엔트로피 생성 모델이 아니다.

여기서 연료 배관 손실 항은 **연료관이 공기 통로를 가리는 공기 측 손실**이다. 액체연료의 관내 압손은 별개이며 실제 연료의 점도·배관/피팅·노즐 곡선이 정해지지 않아 이 항으로 대체하지 않았다. C2 연료계 보고서의 공급 차압/부품 보류와 D의 연료 가정을 함께 확인해야 한다.

다음 표는 **모두 같은 Pt2=241949 Pa, Tt2=402.511 K, Ctheta2=301.22 m/s, 공기 0.20 kg/s**에서 계산한 ROM이다. 임펠러 출구 유효면적은 각 형상과 B의 금속/공력 막힘 정의에 따른다. CFD에서 0.20 kg/s를 지정했다는 뜻이 아니다.

| 대안 | 전압 손실 kPa | Cp | omega | 판정 |
|---|---:|---:|---:|---|
| 기존 대리 | 39.20 | .326 | .467 | 보정 전 가정 |
| 최소 변경 vaneless | 38.47 | .331 | .460 | 개선 폭이 가정 불확실성보다 작음 |
| 성능 후보 vaneless | 45.18 | .335 | .537 | 큰 반경만으로 총압 손실이 줄지 않음 |
| 6° vaned 가정 | 28.69 | .640 | .341 | **목 유량 용량에서 탈락** |
| 12° vaned 조건부 대안 | 28.91 | 0.638 | 0.344 | 목의 낙관적 상한만 통과, 프로파일/입사·분리 미검증 |

![동일 총상태에서의 조건부 손실 곡선](figures/common_condition_loss_ROM.png)

각 후보 자신의 B 기준 상태를 연결하면 최소 변경은 공기 .20 kg/s에서 약 38.42 kPa, 성능 vaneless는 .27 kg/s에서 약 49.64 kPa의 손실 가정이 나온다. 이 두 값은 서로 다른 임펠러 전압·전온·스월을 사용하므로 같은 경계 성능 순위로 해석하지 않는다. 5개 계수의 32개 모서리 시나리오에서 최소 변경 약 20.62–62.49 kPa, 성능 vaneless 약 30.23–82.29 kPa가 나온다. 이는 확률 구간이나 신뢰구간이 아니며 선택한 가정 범위의 결과다. [assumption_scenarios.csv](results/assumption_scenarios.csv), [loss_components.csv](results/loss_components.csv)에 전체 숫자가 있다.

## 4. Vaned 대안을 단순히 더 좋다고 채택하지 않은 이유

동일 D160/b6, 12개 vane, LE r86.4 mm, 법선 금속 두께 1 mm에서 6° LE 각은 낙관적인 총 법선 목 면적이 268.47 mm²뿐이다. 손실·벽 막힘을 무시한 완전기체 sonic 상한도 성능 기준 .27 kg/s에 대해 약 **.1451 kg/s**여서 탈락한다. 낮은 ROM 손실 하나로 이 대안을 선택할 수 없다.

12° 대안은 같은 방식의 면적 605.21 mm²와 낙관적 상한 .3271 kg/s를 갖는다. 조건부 camberline은 r86.4→100 mm에서 12→45°로 돌고, r100→112는 vaneless로 남긴다. 12개 배치에서 chord/pitch 약 .662의 low-solidity 연구 대안이다. [camberline CSV](results/conditional_vaned_12deg_centerline.csv)와 [기하 정의](results/conditional_vaned_12deg_geometry.json)를 제공한다. 이는 완성된 vane 표면·LE/TE 형상 또는 제작 도면이 아니다. 실제 목, 벽 경계층, 주기 impeller/vane 간섭, 입사각 범위, choke/stall 범위가 확인되지 않았다.

## 5. 실제 CFD: 실행한 것과 실패한 것

설치된 OpenFOAM v1912 patch200626를 사용했다. 최종 해석은 **회전자를 해상하지 않은 정지·냉간·압축성 S2→S3 축대칭 5° wedge**다. 입구는 전압·전온과 접선속도/전압의 높이 방향 cosine 분포, 출구는 정압 180000 Pa다. 접선속도 진폭은 평균의 ±20%, 전압 진폭은 ±1%로 두었다. 이 cosine 접선속도의 연속 분포 RMS COV는 .20/√2≈.1414이며 ROM 혼합 계수에 쓰는 COV=.20과 다르다. 공유 입력의 초기 `inlet_velocity_COV` 명칭을 실제 CFD RMS 값이라고 해석하지 않는다. 질량유량과 입구 Cr은 경계에 지정하지 않았다. 분포는 측정값이 아니다. R1.3의 전압 진폭·입구 k/omega·Pr는 공유 입력에서 직접 읽으며 이전 실행과 숫자는 같다.

| 설정 | 최종 실행 정의 |
|---|---|
| 물성 | Cp=1005 J/(kg·K), R=287 J/(kg·K), perfectGas/hConst; **상수 μ=2.3×10⁻⁵ Pa·s**, Pr=.71. Sutherland 모델 실행 아님 |
| 벽/난류 | noSlip·단열, RAS kOmegaSST, k/omega/nut/alphat 벽 함수; 입구 k=340 m²/s², omega=10000 s⁻¹은 공유 입력 가정 |
| 격자 | 경로×높이×둘레 100×10×1, 150×15×1, 225×22×1 = 1000/2250/4950 cells; 같은 벽·계산 모형 |
| 최종 수치법 | rhoPimpleFoam, 실제 시간 Euler, 압력 PCG/DIC, 대류 upwind, PIMPLE 2 outer×2 pressure correctors |
| 시간 간격 | 최초 음속+속도와 최소 cell 높이에서 acoustic Co=.15로 계산한 고정 dt. 실제 로그의 Co 증가도 보존 |
| 초기화 | 조건부 .20 kg/s는 초기 추측에만 사용. 전압·전온에 일관된 정온/정압과 rCtheta 자유와류를 구성 |
| 종료 목표 | .0002 s. 어느 최종 case도 도달하지 못함 |

모든 `checkMesh`가 `Mesh OK.`를 출력했지만 기존 형상 대리의 최대 비직교성은 83.8→87.2°여서 급한 모서리의 격자 품질이 좋지 않다. 성능 후보는 약 43.5°다. `Mesh OK`는 CFD 수렴 또는 충분한 벽 해상도의 증거가 아니다.

**최종 9개 모두 음의 온도로 abort(exit 134)** 했다. 마지막 양의 필드가 있다는 사실도 정상/수렴 해의 증거가 아니다. [failure_summary.csv](cfd/failure_summary.csv)는 실패 시간·직전 저장 시간·격자 품질·음의 온도·실제 exit code를 기록한다. [numerical_validation.json](cfd/numerical_validation.json)의 accepted CFD cases는 0이다. 결과를 물리적 surge/stall 또는 실제 설계의 작동 불가 증명으로 바꾸지 않는다.

![아홉 해석의 실패 기록](figures/failed_CFD_runs.png)

### 유지한 실패 이력

- 처음의 연결 porous 확장 시험은 DarcyForchheimer의 `|U|Ux`가 강한 스월에서 법선 포트의 `Ux²` 손실과 다르다는 문제를 확인했다. 1800 반복까지 실행했으나 역류와 primitive/phi 불일치가 커서 폐기했다. `cfd/failed_attempts/porous_fullspeed_model/`에 입력·필드·로그가 있다.
- 정상 SST에서 GAMG, 감소한 relaxation/압력 PCG, transonic 시도와 localEuler pseudo-time 시도도 정상 해를 얻지 못했다. DILU를 대칭 압력 행렬에 잘못 적용한 초기 설정 오류와 그 수정 로그를 보존했다.
- `fixedMean` 출구 180 kPa는 스월의 반경 정압 분포를 허용하는 별도 진단이었고 실패했다. **최종 9 case의 출구는 uniform fixedValue**다.
- stock `yPlus` 후처리는 C3와 같은 `IOstream sha1` 오류를 냈다. 소유 cell k와 법선 거리로 벽 함수 정의의 yPlus 추정치를 별도 계산했으나 실패 필드의 값이며 벽 해상도 적합성을 검증하지 못했다.

질량·전압 평균은 원시 `phi`와 독립적인 `rho U·Sf` 적분을 함께 저장한다. 비정상 실패 해에서는 입출구 flux 차이에 저장 질량 변화가 포함된다. `results.json`에는 `dM/dt`와 저장 내부+운동 에너지, 대류 총엔탈피 장부도 있다. 저장 간격 사다리꼴 적분과 입출구 확산/모델 난류 열유속을 완전히 닫지 않았으므로 **완전한 에너지 수지 검증이라고 부르지 않는다.**

공간 정련은 수행했으나 세 해 모두 반복/시간 수렴 전 실패했다. 관측 차수·Richardson 외삽·GCI 계산의 전제가 성립하지 않는다. 실패 직전 Cp, 역류, 유효면적을 서로 비교해 최적 형상을 선택하지 않는다. 연결된 전체 냉간 계통은 A/B/C/D의 1D network로만 계산했고, 실제 combustor 포트·fuel 금속·rotor를 포함한 CFD로 연결되었다고 표시하지 않는다.

## 6. 근거와 다음 판정

NASA HECC 원문은 vaned와 vaneless/transition-duct 형상을 분리하고 impeller와 하류 고정부의 영향을 계측으로 구분했다. NASA CC3 원문은 같은 impeller 출구에서 하류 RANS 모형에 따라 큰 shroud 역류와 회복 차이가 생기며, 격자 증가만으로 해소되지 않는 사례를 보인다. 이는 이차류·블로키지·출구 비균일성을 무시하지 않을 근거다. 그 장치의 효율이나 stall 범위를 C5에 이식할 근거는 아니다. [출처와 열람 범위](sources.md)를 참조한다.

다음 단계의 합격 조건은 전압·정압을 구별한 냉간 계측, 같은 형상의 압력 탭/총압 traverse와 유량, 입구 비균일/스월, 출구 분배·역류·실제 fuel 방해를 포함한 손실 보정이다. 수치적으로는 먼저 벽 구배·출구 절단·초기/경계 적합성의 발산 원인을 해결하고, 안정한 같은 모형으로 세 격자와 시간 민감도를 다시 확인해야 한다. 그 전에는 C5 전체 코어의 CFD 검증, 실효 효율·안정 운전 범위·추력/열간 성능을 확정할 수 없다.

## 재현

```bash
cd Turbojet/C5_Integrated_Core/04_diffuser
python compare_losses.py
bash run_cfd.sh
python summarize_cfd_failures.py
python audit_geometry_correspondence.py
python make_figures.py
python verify_diffuser.py
```

`foam_env.sh`는 C3 때 설치한 OpenFOAM 경로를 읽는다. 다른 위치에 재설치했다면 `C5_OPENFOAM_ROOT`를 지정한다. 설치 이력·패키지 해시와 설치 재현 스크립트는 저장소 기준 `Turbojet/C3_Simulation/02_cfd/tools/`에 있다. Python 후처리는 NumPy/Matplotlib이 필요하다. 재현 실행이 성공 exit를 보장하는 명령이 아니며, 현재 실패를 그대로 다시 실행·기록한다.
