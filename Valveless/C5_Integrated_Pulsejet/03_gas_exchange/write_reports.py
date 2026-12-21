#!/usr/bin/env python3
"""Write Korean deliverables from the completed raw-data audit."""
from pathlib import Path
import json, math
B = Path(__file__).resolve().parent
def fmt(x, n=4):
    return f"{x:.{n}g}"
def main():
    val = json.loads((B / "results/numerical_validation.json").read_text())
    geo = json.loads((B / "results/geometry_screening.json").read_text())
    common = json.loads((B.parent / "shared/parameters.json").read_text())
    kind = common["engine_kind"]
    name = "무밸브식" if kind == "valveless" else "밸브식"
    rows = []
    for k in ["coarse", "medium", "fine", "medium_half_dt"]:
        r = val["cases"][k]
        dt = 1 if k == "medium_half_dt" else 2
        rows.append(f"| {k} | {r['nCells']:,} | {dt} | {fmt(r['pch_RMS_Pa'],6)} | {fmt(100*r['mass_error_relative_gross_throughput'],5)} | {fmt(100*r['energy_error_relative_gross_total_enthalpy'],5)} | {fmt(100*r['gauge_energy_error_relative_initial_linear_acoustic_energy'],5)} | {fmt(r['acoustic_courant_c_dt_over_min_dx_dr'],4)} |")
    table = "\n".join(rows)
    fine = val["cases"]["fine"]
    spatial = val["comparisons"]["spatial_medium_fine"]
    temporal = val["comparisons"]["temporal_medium_half_dt"]
    nx = val["network_crosscheck"]
    specific = """원본은 chamber ID112×300mm, inlet straight ID39×180mm, inlet transition70mm, rear transition45mm, U 중심선 R90mm, tail ID59×1275mm다. 원본 `tube()`의 일정 표시 벽 두께 규칙 때문에 inlet cone 끝은 ID37mm로 계산되어 ID39mm 관과 1mm 반경 차이가 나고, rear transition의 chamber 쪽 끝은 ID114mm로 ID112mm 챔버와 다르다. 반원 cutaway를 닫고 두 접속 반경을 일치시키는 것은 해석을 위해 새로 선언한 최소 변경이다.

CFD 좌표 s=0은 흡입구 입구이며, s180–250mm inlet cone, s250–550mm chamber, s550–595mm rear cone, s595–877.743mm 직선화한 U, 그 뒤1275mm tail로 총2152.743mm다. **실제 두 개구의 바깥 법선은 모두 +X지만 CFD에서는 입구 −s, 출구 +s다.** 압력·유량의 왕복 응답을 비교할 뿐 이 직선 모형의 운동량을 실제 장치 추력으로 변환하지 않는다.

U의 R/D는 약1.525다. 직선화는 중심선 길이·면적을 보존하지만 원심 압력구배, Dean 이차류, 굽힘 분리와 배관의 벽면 손실을 보존하지 않는다. inlet 쪽 반각은 약27.54°, rear transition은 약30.49°로, 역류 방향에서는 급한 확산부가 된다. 원래 의도한 흡입/배기 명칭만으로 손실 방향을 고정할 수 없다."""
    alternative = """조건부 acoustic_layout은 inlet straight를120mm 늘린다. 동결 네트워크 기하의 inlet 관성은206.005→326.962 Pa·s²/m³로 바뀌며, 챔버는 같다. 이것은 위상·결합을 바꾸는 후보이지 효율·자기 작동의 개선 판정이 아니다. 이번 CFD는 선택한 minimum_change 냉간 대리 형상만 실행했고, 연장 후보는 A의 네트워크 비교 범위다."""
    if kind == "valved":
        specific = """원본은 inlet ID82×75mm와 chamber ID102×260mm 사이35mm에 상징적 cassette를 놓으며, inlet 축 z180mm와 chamber 축 z185mm가5mm 어긋난다. 격자 막대는 리드·좌면·작동 목을 정의하지 않고 챔버는 반원 cutaway다. 원본 tail cone 끝은 ID57mm, 이어지는 tail은 ID59mm여서 접속 반경이 다르다. 최소 변경 CAD는 축·접속을 정리하고 실제6포트와 리드·스톱을 별도 정의한다.

**CFD는 그6포트 CAD의 유동 해석이 아니다.** s=0–110mm 전체를 ID82mm 고정 개방 sleeve로 치환하며, s110mm에서 ID102mm chamber로 급확대하는 실제 annular step을 mesh에 넣었다. chamber는 s110–370mm, tail cone은370–435mm, ID59mm tail은435–1100mm다. 35mm taper를 몰래 넣지 않았다. CFD inlet 법선은 −s, tail은 +s이며 실제 직선 배치와 같은 방향 관계다.

고정 개방 sleeve의 면적은5281mm²이고 실제6개12×24mm port의 총 좌면 면적은1728mm²다. 실제 열린 유효 면적은 리드 변위와 modal curtain, Cd, 누설, 스톱·클램프에 다시 좌우된다. 이 차이를 무시하고 CFD 유량을 실제 리드 bank 유량으로 쓰지 않는다. tail cone의 반각은 약18.30°이며 역방향에는 확산부가 된다. cassette cavity, 포트 제트 간 혼합과 구조물 방해, 리드 움직임은 이 냉간 대리 모형에서 빠진다."""
        alternative = """조건부 acoustic_layout은 tail을150mm 늘린다. 동결 네트워크 기하의 tail 관성은309.444→375.508 Pa·s²/m³로 바뀌고 챔버·6포트 기준은 같다. 이 변경은 음향 결합의 비교 후보이며 실제 리드 위상·연료·열방출과 결합한 작동 개선 판정은 아니다. 이번 CFD는 minimum_change의 고정 개방 sleeve 대리 모형만 실행했다. 주 네트워크의6포트 유로와 CFD를 직접 비교하지 않고, 포트 bank를 제거한 별도 A auxiliary만 비교했다."""
    network = "A의 동결 입력과 같은 ambient-mouth auxiliary가 없어 직접 비교하지 않았다."
    if nx:
        network = f"""A의 `minimum_change__fixed_open__ambient_mouth_CFD_comparator.csv`는 이번 비교를 위해 같은 Gaussian·sleeve·압력 해방 개구, zero end/radiation/decay로 실행한 별도 대조 모형이다. fine CFD와의 chamber pressure L2 차이는{100*nx['chamber_pressure_relative_L2']:.3g}%, inlet signed mass-flux 차이는{100*nx['inlet_mass_flux_relative_L2']:.3g}%, tail은{100*nx['outlet_mass_flux_relative_L2']:.3g}%다. 전구간 상호상관 lag(CFD 지연이 양수)는 inlet {1e6*nx['inlet_global_crosscorrelation_lag_s']:.4g}µs, tail {1e6*nx['outlet_global_crosscorrelation_lag_s']:.4g}µs이며 저장 간격에 따른 위치 불확실성은±25µs다. 이는 두 계산 모형의 대조이고 실험 검증이 아니다. 다중 모드 파형의 상호상관 위치를 단일 공진 위상각으로 바꾸지 않는다."""
    text = f"""# {name} 펄스제트: 가스 교환·실제 냉간 CFD 검토

**실제 OpenFOAM 냉간 비정상 해석4개를 실행했지만, 완성 엔진의 가스 교환·자기 작동·추력을 검증하지 못했다.** 세 격자와 medium half-dt 모두 원시 입력·mesh·p/T/U/rho/phi·로그·exit code를 보존했다. 압력 파형과 부호 있는 개구 유량은 아래 대리 모형의 계산 결과다. 독립 음향 에너지 gate를 통과한 case는 {val['accepted_independent_cases']}개이며, GCI·격자 독립·열간 성능을 주장하지 않는다.

## 1. 원본, 최소 변경, 조건부 대안

{specific}

{alternative}

원본 시각 형상의 빈 공간과 실제 연결된 유체 체적을 동일시하지 않았다. [기하 대응 장부](geometry_correspondence.json)에 반원 cutaway 폐쇄, fuel service dead leg·구조물 제외, 개구의 방향, 소실된 손실을 모두 기록했다. [동결 네트워크 기하 계산](results/geometry_sections.csv)의 체적·관성은 그 surrogate 구간에서 유도한 값이며 실제 CAD 전체 유체 체적의 독립 계측은 아니다.

## 2. 문헌에서 확인한 것

[근거 장부](sources.md)의 Lockwood 특허 US3206926A·US3462955A는 양단 왕복 유동의 구성 설명이며 측정 손실 맵이 아니다. NAL PD-PR-1222 Fig7.2/7.8/7.12는 inlet·tail·chamber의 동시 shadowgraph에서 양단 분출, 신선 공기 유입, 재점화의 위상을 보여 준다. 직사각형·수소 엔진의 정성 영상이며 질량유량 계측으로 읽지 않는다.

NASA/TM-2008-215432 Fig6의 광학 리드 센서는 보정하지 않은 작동 시점 계측이다. 압력 교차와 리드 전환이 즉시 일치하지 않는다. Fig9는 출구 하류7/210mm의 위상 고정 PIV지만, Fig7의 입구 순간 유량은 **계산**이며 음의 입구 유량을 수치 안정성 때문에 금지했다. 이 제한을 “역류가 없다는 실험”으로 인용하지 않았다. 현재 두 제안 형상에 대응하는 동시 정량 입·출구 위상별 질량유량 맵은 확보하지 못했다.

## 3. 경계·물성·수치 모형

공유 `shared/parameters.json`의 `cold_cfd`를 직접 읽는다. 동결 SHA256은 `{val['input_sha256']}`다. 양 개구는 절대 **정압**101325Pa, 유입 **정온**293.15K이며 유속·질량유량은 지정하지 않는다. `pressureInletOutletVelocity`, `inletOutlet` T로 역류를 허용한다. 개구에서 전압과 정압·유량을 동시에 강제하지 않았다. 이것은 외부 방사장을 제거한 이상적인 압력 해방면이며 end correction도0이다.

공기 perfect-gas R287.05 J/(kg·K), gamma1.4, Cp1004.675 J/(kg·K), mu1.8e−5 Pa·s, Pr0.71이다. 설치된 v1912의 유효 universal RR8314.4700665 J/(kmol·K)를 원시 p/(rhoT)로 확인해 molWeight=RR/R로 구현했다. 물성 보정이 아니라 동결 R을 코드에 일치시키는 수치 상수 처리이며 pilot의 반올림 오류도 남겼다. 초기 U=0, 전체 경로에 +100Pa Gaussian(sigma50mm)을 두고 T=T0(p/p0)^((gamma−1)/gamma), rho=p/(RT)로 일관되게 설정했다. time0 rho와 phi는 각각 이 식과 U=0에서 유도한 값이며 solver가 쓴 원시 필드로 꾸미지 않았다. 초기 절대 p와 T는 실행 코드의 `.14g`로 직렬화한다. 이 때문에 이상적인 무반올림 Gaussian과 p′를 비교하면 최대 약4.96e−9Pa 차이가 나며 F의 엄격한1e−9Pa 바닥 기준에는 FAIL을 남긴다. 별도의 [실제 직렬화 계약 감사](results/initialization_serialization_audit.json)는 보존된 centroid parser와 `.14g`를 재실행해 원시 p/T와 정확히 일치함을 확인한다. 재구성 중심 좌표 CSV는 실행 후 유도 자료이며 solver의 원시 C 필드가 아니다.

모형은 정지 좌표계, laminar, slip·단열 벽, 5° axisymmetric wedge다. no-slip 점성 경계층을 해상하지 않는다. 참고100Hz에서 Stokes 두께는 약{1e3*geo['oscillatory_Stokes_layer_at_reference_frequency_m']:.3f}mm로, 이번 벽 격자를 실제 열·점성 손실 검증에 쓰지 않는다. v1912 `rhoPimpleFoam`, backward time, Gauss linear convection, PIMPLE outer4/pressure2/nonorthogonal1, 같은20ms를 사용했다. 격자는 축·반경 모두1.5배 정련이며 기본 dt2µs, medium만1µs 민감도를 추가했다. 숫자·선택 이유는 [사전 plan](run_plan_predeclared.json)과 [gate](cfd_gates_predeclared.json)에 실행 전 기록했다.

원시 planar wedge 단면은 .5 r² sin(theta)이므로 모든 광역 체적·질량·에너지·face flux에 **2pi/sin(5°)**를 곱해 pi r²의 원형 등가량으로 보고한다. 압력·온도 같은 강도량은 그대로다. 면적 보정 계수와 2pi/theta를 섞지 않는다. 순간 total pressure가 필요한 보조 열은 정지 좌표계의 local Mach에 따른 등엔트로피 stagnation 정의이며 |phi| 가중 평균이다. 서로 반대 방향의 성분이 섞인 이 열로 정상 전압 손실을 계산하지 않는다.

## 4. 실제 결과와 통과하지 못한 gate

| case | cells | dt µs | chamber p′ RMS Pa | mass error % gross mass | E error % gross enthalpy | gauge-E error % initial acoustic | c dt/min(dx,dr) |
|---|---:|---:|---:|---:|---:|---:|---:|
{table}

질량 ledger는 Delta M + integral(sum phi_out)dt를 사용한다. 양단 flux의 차이는 비정상 저장량 변화와 함께 읽으며 순간 inlet=outlet를 요구하지 않는다. |phi|를 각 face에서 적분한 gross outward/inward량과 net량을 분리했다. “흡입구”에서도 양의 분출, “배기구”에서도 음의 재흡입이 가능하다. 이 왕복량을 연소 중 신선 공기 교환량·평균 처리량으로 바꾸지 않았다.

fine 냉간 대리 모형의20ms 누적량은 다음과 같다. 이는 신선 공기·연소 생성물을 분리한 교환량이나 정상 평균 처리량이 아니다.

| 개구 | gross outward mg | gross inward mg | net outward mg |
|---|---:|---:|---:|
| inlet | {1e6*fine['inlet_gross_out_kg']:.6g} | {1e6*fine['inlet_gross_in_kg']:.6g} | {1e6*(fine['inlet_gross_out_kg']-fine['inlet_gross_in_kg']):.6g} |
| tail | {1e6*fine['outlet_gross_out_kg']:.6g} | {1e6*fine['outlet_gross_in_kg']:.6g} | {1e6*(fine['outlet_gross_out_kg']-fine['outlet_gross_in_kg']):.6g} |

총 에너지는 E=integral rho(CvT+U²/2)dV이며 flux에 대류 총엔탈피, 개구 전도 −k dT/dn, 개구 정상 점성 일 −(tau n)·U를 포함한다. slip·단열 벽에서는 해당 경계 유출이0이다. 원시 face phi와 독립 rho U·Sf 적분도 함께 기록했다. 개구가 직선 구간의 축방향 면이고 tangential U=0인 조건을 사용해 정상 점성 일을 복원했다. 이는 1D 법선 응력 근사이며 전체 3D 점성 응력 재구성이 아니다.

큰 평균 엔탈피에 가려지지 않도록 **E_g=E−h0 M**, h0=CpT0의 저장량과 flux도 별도로 닫았다. 표의 두 에너지 열은 분모가 다르다. 총 엔탈피 기준 오차가 작아도, 약{1e6*fine['initial_linear_acoustic_energy_J']:.4g}µJ인 초기 작은 음향 에너지 기준 오차는 독립 기준1%를 넘을 수 있다. 수치 상쇄를 피하기 위해 rho Cv(T−T0)−RT0(rho−rho0)+rhoK의 ambient-subtracted 적분을 사용하고 이전 큰 E−h0M 값과 scalar 불일치 이력도 보존했다. B의 별도5% 진단선과 F의 독립1% 기준을 혼합하지 않는다. [판정 JSON](results/numerical_validation.json)에 실패한 gate를 case별로 그대로 남겼다.

fine의 T 범위는 {fine['T_min_K']:.6g}–{fine['T_max_K']:.6g}K, 최대 Mach는{fine['Mach_max']:.4g}다. 양의 온도·solver exit0은 실행 완주를 뜻하며 음향 에너지·엔진 물리 검증의 충분조건이 아니다. 압력 결합 implicit 해석이 안정하게 완주해도 사전에 둔 c dt/min(dx,dr)<0.6 보수적 지표는 정련한 일부 격자에서 실패한다. 실제 convective Courant와 이 음향 지표를 구별해 저장했다. 실패 뒤 gate를 완화하지 않았다.

공간 medium→fine의 chamber history 상대 L2 차이는{100*spatial['relative_L2_chamber_pressure']:.4g}%, gross throughput 차이는{100*spatial['relative_gross_mass_throughput']:.4g}%다. medium dt2→1µs에서는 각각{100*temporal['relative_L2_chamber_pressure']:.4g}%, {100*temporal['relative_gross_mass_throughput']:.4g}%다. 이러한 차이를 공개하지만 gate 미통과 상태에서 Richardson 외삽·GCI를 계산하지 않는다. 저장 간격50µs의 peak 시점 분해능은±25µs이며,20ms 구간의 FFT bin은50Hz다. 정밀한 공진 주파수를 추정하지 않았다.

![압력과 부호 있는 개구 유량](figures/cold_pressure_and_signed_flux.png)
![분모를 나눈 보존 오차](figures/conservation_denominators.png)
![저장된 실제 pressure field](figures/actual_saved_pressure_fields.png)

{network}

## 5. 손실·가스 교환에서 아직 모르는 것

급축소·급확대·entrance lip·tail 외부 제트의 손실은 유동 방향에 따라 다르며, 정압 회복과 전압 손실은 같은 값이 아니다. pulse 중에는 관성·압축성 저장과 압력 일이 존재한다. 순간 정압 차이를 곧바로 K·Cd 또는 손실 동력으로 읽을 수 없다. 현재 높은 진폭 반응, 박리, 뜨거운 기체와 유입 공기의 접촉·혼합, 잔류가스 재순환, 연료 하드웨어 방해를 보정한 손실 계수는 없다.

양단의 동시 분출·동시 재흡입·서로 다른 방향은 별개 상태다. 입구를 항상 유입 경계로 고정하거나, net flux가 작다는 이유로 왕복 유량을0으로 두지 않았다. 본 CFD의 차가운 한 종류 기체는 연소 생성물과 신선 공기를 구별하지 않으므로 scavenging·residual fraction도 계산하지 않는다. A의 passive linear loss proxy와 이 CFD를 조합해 미측정 손실을 중복 계상하거나, CFD의 수치 감쇠를 실제 벽 마찰로 보정하지 않는다.

연소·분무·열방출 위상/이득·동적 리드·고온 물성·벽 온도와 수명·지지 구조는 이 해석 범위 밖이다. 차가운 압력 pulse의 응답으로 자기 작동, flame holding, 추력, 연료소모,600초 운전 가능성을 확정할 수 없다.

## 6. 실패 이력·재현

설치 v1912의 runtime functionObjects/probes/writeCellCentres는 `sha1` IOstream 오류로 시간 전진 전에 종료했다. 원시 실패 로그를 남기고 solver를 고치지 않은 채 functionObjects를 끄고 독립 ASCII polyMesh/field 후처리를 사용했다. 초기 driver 경로 오류도 initialize exit2, solver 미실행으로 남겼다. 공통 runtime·물성·outer-corrector pilot은 밸브식 냉간 대리 형상에서 실행했으며 무밸브 최종 해석과 섞지 않는다. pilot의 universal-RR 반올림과 PIMPLE2→4 민감도는 최종4개와 구별해 보존했다. Turbojet의 고스월 실패값을 펄스제트 근거로 전용하지 않았다.

[README](README_KO.md)의 외부 출력 경로 명령으로 원본 결과를 덮어쓰지 않고 재현한다. `cfd/cases/`에는 mesh·초기/시간별 필드·로그·exitcodes, `cfd/failed_attempts/`에는 실패 입력·기록, `cfd/execution_provenance/`에는 실제 최종 실행에 쓴 코드 snapshot이 있다. [파일 해시](provenance_sha256.json), [artifact 일관성 검사](results/artifact_verification.json)를 함께 제공한다. artifact consistency PASS는 기록·계산의 내부 대응 확인이며 CFD 독립 물리 gate나 엔진 승인과 별개다.
"""
    (B / "report_KO.md").write_text(text)
    readme = f"""# {name} 가스 교환·냉간 CFD

**실제4개 OpenFOAM 비정상 실행을 보존했으며, 완성 엔진 검증·GCI는 제공하지 않는다.** 독립 gate 통과 case: {val['accepted_independent_cases']}/4. 총 엔탈피 기준과 작은 초기 음향 에너지 기준의 오차를 분리했다.

- [보고서](report_KO.md), [사전 gate](cfd_gates_predeclared.json), [실행 plan](run_plan_predeclared.json).
- [결과·실패 판정](results/numerical_validation.json), [case 비교](results/case_comparison.csv).
- [원본 CAD→CFD 차이](geometry_correspondence.json), [기하 계산](results/geometry_sections.csv).
- [1차 문헌](sources.md), [구조화 근거 장부](evidence_ledger.json).
- `cfd/cases/`: 실제 mesh, time0 p/T/U,50µs마다 p/T/U/rho/phi, 로그·exitcode. time0 rho=p/(RT),phi=0은 명시된 유도값이다.
- `cfd/failed_attempts/`: 함수 객체 runtime·driver preflight·물성/outer-corrector pilot 이력.
- [재현 파일 hash](provenance_sha256.json), [내부 일관성 확인](results/artifact_verification.json), [초기 직렬화 감사](results/initialization_serialization_audit.json).

저장된 결과만 후처리하는 명령:

```bash
cd {B}
python gas_exchange_geometry.py
python compare_cold.py
python make_figures.py
python verify_gas_exchange.py
```

원본을 보존한 fresh reproduction:

```bash
python run_cold.py --output-root /workspace/work/p5_reproduce/{kind}
python analyze_cold.py /workspace/work/p5_reproduce/{kind}/cases/{{coarse,medium,fine,medium_half_dt}}
python compare_cold.py --cases-root /workspace/work/p5_reproduce/{kind}/cases --output-root /workspace/work/p5_reproduce/{kind}/results
```

`--all --output-root /workspace/work/p5_reproduce_both`는 두 package8개를 합쳐 최대2개 solver process로 실행한다. 기존 case 경로는 거절한다. 생성만 보려면 `--prepare-only`를 추가한다. 다른 입력은 `--parameters /path/new_parameters.json --allow-input-revision --output-root /fresh/path`로 명시하며, 그 결과는 P5-R1 검증본과 구별된다. 지원하는 surrogate 경계·가스 모형의 schema 검사는 유지한다.

설치된 **OpenFOAM v1912 patch200626**가 필요하다. 기본 환경 wrapper는 저장소의 `Turbojet/C5_Integrated_Core/04_diffuser/foam_env.sh`를 읽기 전용으로 재사용하며, 설치 위치는 `C5_OPENFOAM_ROOT`로 지정한다. 별도 설치의 wrapper는 `--foam-env /path/foam_env.sh`로 지정한다. 실행 경로와 binary hash는 provenance에 기록했다. Python은 NumPy·Matplotlib을 사용한다.

runtime 설치 provenance·download/source·GPLv3 고지는 기존 `Turbojet/C3_Simulation/02_cfd/tools/`의 `installation.json`, `packages.json`, `binary_hashes.json`, `COPYING.GPL-3`, `source_paths.txt` 및 `install_openfoam.py`를 참고한다. 원 설치의 실제 binary root는 `/workspace/work/turbojet_c3/02_cfd/tools/openfoam`다. 이 경로가 없는 새 환경은 먼저 같은 v1912 runtime을 설치하거나 자체 wrapper를 제공해야 한다. OpenFOAM 공식 배포·소스: [v1912](https://www.openfoam.com/news/main-news/openfoam-v1912), [OpenCFD 소스](https://develop.openfoam.com/Development/openfoam). 설치·재현 명령은 gate 통과를 보장하지 않는다.
"""
    (B / "README_KO.md").write_text(readme)
if __name__ == "__main__":
    main()

