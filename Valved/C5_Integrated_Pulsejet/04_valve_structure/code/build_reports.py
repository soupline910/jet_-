#!/usr/bin/env python3
"""Build Korean review reports/figures from executed C results, no new solver."""
from pathlib import Path
import csv,hashlib,json,math
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE=Path(__file__).resolve().parents[4]
V=BASE/'Valved/C5_Integrated_Pulsejet/04_valve_structure'
N=BASE/'Valveless/C5_Integrated_Pulsejet/04_valve_structure'
def read(p):return json.loads(p.read_text())
def fmt(x):return f'{x:.6g}'
def gates(rows):return '\n'.join(f"| `{k}` | **{v['status']}** | {v.get('reason',v.get('meaning','수치 오차는 summary.json 참조'))} |" for k,v in rows.items())
def check(root,result,solver):
    r=read(result/'summary.json');m=r['manifest']
    assert hashlib.sha256((root/'code'/solver).read_bytes()).hexdigest()==m['solver_sha256']
    shared=root.parent/'shared/parameters.json'
    assert hashlib.sha256(shared.read_bytes()).hexdigest()==m['shared_sha256']
    local_input=root/'inputs'/('valve_model.json' if solver=='reed_model.py' else ('tube_structure_model.json' if root==V else 'structure_model.json'))
    assert hashlib.sha256(local_input.read_bytes()).hexdigest()==m['input_sha256']
    for name,digest in m['sources'].items():assert hashlib.sha256((root/'sources'/name).read_bytes()).hexdigest()==digest
    return r

r=check(V,V/'results','reed_model.py');tv=check(V,V/'results/structure','structure_screen.py');tn=check(N,N/'results','structure_screen.py')
cfg=read(V/'inputs/valve_model.json');c=r['modal']['baseline'];b=cfg['baseline'];net=r['cases']['network_oneway_baseline_dt10us'];bench=r['cases']['benchmark_baseline_dt10us']
arch=[]
for name,co in r['modal'].items():
    s=b|cfg['alternatives'].get(name,{})
    arch.append(f"| {name} | {s['count']} | {s['thickness_m']*1e3:.3f} | {s['free_length_m']*1e3:.1f} | {co['f1_Hz']:.3f} | {co['Aseat_total_m2']*1e6:.1f} | {co['curtain_to_seat_at_stop']*100:.2f}% |")

for family in ['benchmark_baseline','network_oneway_baseline']:
    a=np.genfromtxt(V/'results'/f'{family}_dt10us.csv',delimiter=',',names=True)
    fig,axs=plt.subplots(3,1,figsize=(8.5,7),sharex=True)
    axs[0].plot(a['time_s'],a['delta_p_upstream_minus_downstream_Pa'],lw=.9)
    axs[1].plot(a['time_s'],a['tip_lift_m']*(1e3 if family.startswith('benchmark') else 1e6),lw=.9)
    axs[2].plot(a['time_s'],a['mdot_into_chamber_kg_s'],lw=.9)
    for ax,y in zip(axs,['Seat pressure drop [Pa]','Tip lift ['+('mm]' if family.startswith('benchmark') else 'um]'),'Diagnostic mass flow [kg/s]']):ax.set_ylabel(y);ax.grid(alpha=.25)
    axs[-1].set_xlabel('Time [s]')
    fig.suptitle('Imposed numerical benchmark; no engine claim' if family.startswith('benchmark') else 'One-way response to A fixed-open seat pressures; no feedback')
    fig.tight_layout();fig.savefig(V/'results'/f'{family}.png',dpi=160);plt.close(fig)

text=f'''# 밸브식 펄스제트: 실제 개구 카세트와 리드·접합부 검토

**조건부 검토 후보이며 제작·열간 수명·자려 작동 승인은 INSUFFICIENT이다.** 원본 카세트의 상징 격자에는 리드 치수와 운동 조건이 없었다. 실제 구멍이 있는 시트와 6개 독립 캔틸레버 리드로 대체하는 후보를 정의하고, 선형 빔 고유모드와 강제 압력에 대한 단일 모드 운동을 계산했다. 이 보고서는 새로운 추력, 운전 시간 또는 예산 적합성을 주장하지 않는다. 원본 및 Turbojet C5는 수정하지 않았다.

## 입력·자료·재현

공통 입력 `../shared/parameters.json`의 `valve`가 권위 입력이다. [로컬 입력](inputs/valve_model.json)은 그 값과 동일한 파생 스냅샷이며 실행 시 일치 여부를 검사한다. 기체 p0/T0/R/γ도 공통 `system.ambient`와 대조한다. SI로 계산하고 아래 표만 mm로 표시한다.

- 공통 입력 SHA256: `{r['manifest']['shared_sha256']}`
- 리드 코드 SHA256: `{r['manifest']['solver_sha256']}`
- 입력·코드·원문·망 압력 결합 해시: `{r['manifest']['frozen_bundle_sha256']}`
- [전체 매니페스트](results/input_manifest.json), [실행 로그](results/run.log), [원문 장부](sources/source_ledger.json).
- [S3 원문 위치·조건 독립 확인](results/source_confirmation/S3_source_confirmation.json): F가 발행처 URL을 독립 재조회해 Table13의 E400·평균α20–400 열을 확인했다. 물성 위치·조건만 PASS이며 열간 수명·재료 로트·허용치 판정은 포함하지 않는다.

공급사 Alleima 7C27Mo2 자료[S1]의 E=210 GPa(20°C), ρ=7700 kg/m³를 사용했다. 0.152±0.005 mm와 0.203±0.006 mm는 자료의 표준 두께이다. 0.100 mm는 비표준 맞춤 견적·공급 확인이 필요한 수치 대안이다. 자료는 구매 로트 성적서가 아니며 열간 피로 허용치도 아니다.

```bash
cd /workspace/rocket-planer
python Valved/C5_Integrated_Pulsejet/04_valve_structure/code/reed_model.py \\
  --shared Valved/C5_Integrated_Pulsejet/shared/parameters.json \\
  --network-csv Valved/C5_Integrated_Pulsejet/04_valve_structure/inputs/minimum_change__fixed_open.csv \\
  --network-upstream-column valve_upstream_p_prime_Pa \\
  --network-downstream-column valve_downstream_p_prime_Pa \\
  --network-interfaces Valved/C5_Integrated_Pulsejet/04_valve_structure/inputs/minimum_change__fixed_open__interfaces.json
python Valved/C5_Integrated_Pulsejet/04_valve_structure/code/structure_screen.py \\
  --input Valved/C5_Integrated_Pulsejet/04_valve_structure/inputs/tube_structure_model.json \\
  --shared Valved/C5_Integrated_Pulsejet/shared/parameters.json \\
  --out Valved/C5_Integrated_Pulsejet/04_valve_structure/results/structure
python Valved/C5_Integrated_Pulsejet/04_valve_structure/code/build_reports.py
```

Python·NumPy 버전은 매니페스트에 기록했다. SciPy와 Matplotlib이 필요하다. 실행은 기존 C 결과를 재생성하며 원본 모델은 건드리지 않는다.

## 포트·리드·간극·정지장치

카세트 외형 120×120×35 mm, 시트 중심 x=90 mm, 시트 두께 1.5 mm, 하류 면 x=90.75 mm이다. 축 y=0,z=185 mm를 사용해 원본의 5 mm 흡입축 오프셋을 조건부로 정정했다. y 중심 −19,0,+19 mm의 3열, 자유 길이 z=150…180 및 190…220 mm의 2행이다. 클램프는 각각 z=142…150,182…190 mm이며 자유 길이에 포함하지 않는다. 포트는 폭12 mm, z=153…177 및193…217 mm이다. 최대 포트 코너 반경40.607 mm는 흡입 보어 R41 mm 안에 있고, 클램프 포함 최대 리드 코너50.249 mm는 하류 플리넘 R51 mm 안에 있다.

| 항목 | 기준 후보 |
|---|---:|
| 리드 수 / 폭 / 자유 길이 / 클램프 길이 | 6 / 14 / 30 / 8 mm |
| 재료 두께 | 0.152 mm |
| 포트 하나 / 합계 시트 면적 | 12×24 mm / 1728 mm² |
| 폭 방향 겹침 / 자유 길이 양끝 여유 | 1 mm / 3 mm |
| 초기 기하 간극 / 기준 압력 예압 | 0 mm / 0 Pa |
| 끝단 정지 리프트 | 3 mm |
| 기준 ζ / 반발계수 e / Cd | 0.03 / 0 / 0.65, 모두 미보정 가정 |
| 등가 누설 면적 합계 | 0.1 mm², 측정값 아님 |

리드는 하류 +x 방향으로 열린다. 닫힘에서 상면 x=90.902 mm, 끝단 정지장치 안쪽 면은 x=93.902 mm이다. 정지 브리지는 자유 끝 1.5 mm 범위에 두고, 포스트는 리드 중심 y±9 mm에 배치해 시트 포트와 리드 옆면을 피하는 조건이다. 클램프·정지장치는 포트를 가로막는 원판으로 표현하지 않는다. 실제 무간섭·기체 연결성은 E의 `../06_geometry` 물리 CAD/QA로 별도 확인한다. 정지장치는 이 계산에서 운동학적 제한일 뿐 충격 하중에 맞춘 확정 부품이 아니다.

형상은 첫 캔틸레버 모드 φ(s)를 사용하며 φ(0)=φ′(0)=0, φ(L)=1이다. β=1.875104068711961, σ=(coshβ+cosβ)/(sinhβ+sinβ)로 두고, `cosh(βs/L)−cos(βs/L)−σ[sinh(βs/L)−sin(βs/L)]`를 끝단 값으로 나눈다. E의 리프트 형상도 같은 함수를 전달했다.

## 이론·운동방정식과 유량 모델

한 리드의 끝단 좌표 q에 대해 `m q̈+c q̇+kq+Fpre=Aeff Δp`, `0≤q≤qstop`을 쓴다. 여기서 Δp=p시트상류−p시트하류이다. `m=∫ρbtφ²ds`, `k=∫EI(φ″)²ds`, `I=bt³/12`, `Aeff=∫포트 bportφds`이다. 모드 질량은 실제 자유 리드 질량의 1/4이고, 단순히 시트 면적 전체를 압력 작용 면적으로 쓰지 않는다.

| 계산량 | 한 리드 값 |
|---|---:|
| 모드 유효 질량 / 자유부 전체 질량 | {c['m_kg']*1e3:.6f} / {c['mass_full_per_reed_kg']*1e3:.6f} g |
| 모드 강성 / 점성 감쇠계수 | {c['k_N_m']:.6f} N/m / {c['c_Ns_m']:.8f} N·s/m |
| 1차 고유진동수 | {c['f1_Hz']:.6f} Hz |
| 모드 유효 압력 면적 | {c['Aeff_per_reed_m2']*1e6:.6f} mm² |
| 준정적 3 mm 도달 차압 | {c['static_dp_for_stop_Pa']:.3f} Pa, 동적 개방 임계값 아님 |

커튼 면적은 클램프 쪽 한 변을 제외한 포트 3변의 간극을 적분한 근사 `Acurtain=N q[bport φ(s2)+2∫s1…s2φds]`이다. 유동 면적은 `min(Aseat,Acurtain)+Aleak`이고 `Q=Cd A sign(Δp)√(2|Δp|/ρupwind)`로 평가한다. 기준 끝단3 mm에서 커튼은 {b['count']*b['stop_lift_m']*c['curtain_per_tip_per_reed_m']*1e6:.3f} mm², 시트의 {c['curtain_to_seat_at_stop']*100:.2f}%이다. 시트 면적 전체가 지배하려면 근사상 끝단10.206 mm가 필요해 현재 정지 한도를 넘는다. 따라서 1728 mm²를 실효 유입 면적으로 그대로 사용하면 안 된다. 겹침 아래 박막 유로, 점성·박리·리드의 3차원 휨, 기체 부가질량·고차 모드는 풀지 않았다. Cd는 검증된 유동 계수가 아니다.

일반 캔틸레버 고유모드 이론, 위 단일 모드 ODE, 실제 유체-구조 상호작용(FSI), 재료 피로 시험은 서로 다른 증거 수준이다. 현재 계산은 앞의 두 단계이다. 기준 폭/길이0.467, 넓은 플래퍼0.667의 판 효과·클램프 주위3차원 응력도 별도 검증이 필요하다. [결합 API 계약](COUPLING_API_KO.md)에 현재 실행 가능한 함수와 미실행 양방향 항을 구분했다. 0 Pa 기준 예압은 조립 보증이 아니며 20/100 Pa를 별도로 계산했다. 초기 간극0도 가정이다. 공급사 평탄도·가공흔·체결·온도 구배를 측정하지 않아 밀봉을 보증하지 못한다.

## 수치 적분·보존·접촉

각 시간 구간의 중앙 압력을 일정한 외력으로 적용하고 감쇠 선형 진동자를 해석적으로 진행한다. 시트·정지 접촉 시각은 근으로 찾는다. 충격 전후 속도는 `v+ = −e v−`, 소산은 `N m[(v−)²−(v+)²]/2`이다. 누적 반발의 무한 접촉(Zeno)에서 반발 속도가1e−6 m/s 아래면 잔여 운동에너지도 장부에 넣고 정지시킨다. 이 수치 포획 기준은 매니페스트에 기록했고, 실제 반발계수·충격 응력을 알아낸 값이 아니다. 실패했던 접촉 탐색과 보정 이유는 [수치 이력](results/numerical_history.json)에 기록한다.

`Ereed=N[mv²/2+kq²/2+Fpre q]`, `Wp=N∫AeffΔp dq`, `Dζ=N∫cv²dt`를 독립 누적해 `ΔEreed−Wp+Dζ+Dcontact=0`을 확인한다. 유량·감쇠 적분은 자유 구간마다8점 Gauss 적분을 쓴다. 모든 유동은 하류 방향이 +이며 역류를 지우지 않는다. `ṁ=ρupwind Q`, `Hdot=ṁ cp Tupwind`이고 상·하류에 같은 값을 반대 부호로 적용한다. 밀도는 실제 시트 양쪽의 절대 압력 중 그 순간 상류 값에서 구한다. 질량·엔탈피 잔차는 상쇄되는 순수송량 대신 총 입·출 수송량으로 정규화한다. `Δp Q`도 양의 유동 소산 진단으로 저장한다.

이 장부는 처방된 두 저장소 사이 인터페이스의 부호 일치와 리드 역학 에너지 장부이다. 계산하지 않은 연소실의 질량·열역학 상태를 보존한다고 주장하지 않는다. 같은 집중 ODE를 두 방향으로 결합한다면 `ṁ,Hdot` 외에 압력 힘과 가상일을 이루는 유효 피스톤 부피 `Vswept=N Aeff q` 및 반대 부호의 유체 일을 처리해야 한다. q가 +이면 하류 유효 부피가 줄고 유체 전체의 기계 일은 리드가 받는 일의 음수이다. 단, 포트 가중 Aeff=107.212 mm²/장과 전체 리드의 기하학적 변위 면적164.428 mm²/장은 다르다. 이것을 실제 이동 CAD 부피와 섞지 않는다. 실제 FSI에는 겹침 아래 압력 분포·양면 표면력·유체 체적을 풀어 일의 쌍을 검증해야 한다. A에는 이 피드백이 없다.

## 별도 강제 벤치마크와 실제 망 압력 응답

**벤치마크**는 Δp=5000 sin(2π150t) Pa를20주기 가한 알고리즘 검사이며 엔진 압력 예측이 아니다. 이후10주기에서 기준 리드 유입 질량 {bench['retained_mass_in_kg']:.8g} kg, 역류 질량 {bench['retained_mass_reverse_kg']:.8g} kg이다. 역류/유입 비율 {bench['retained_reverse_fraction']*100:.3f}%는 이 강제 조건에서만 의미가 있다. 전체20주기 압력 일 {bench['work_pressure_total_J']:.9f} J, 점성 소산 {bench['damping_dissipation_total_J']:.9f} J, 접촉 소산 {bench['contact_dissipation_total_J']:.9f} J이다. 선형모드만으로 계산한 뿌리 굽힘 최대 {bench['peak_modal_root_bending_Pa']/1e6:.3f} MPa는 클램프 노치·접촉 충격 응력을 포함하지 않아 피로 허용치와 비교한 안전율로 쓰지 않는다. 주기마다 [cycles.csv](results/benchmark_baseline_dt10us_cycles.csv)에 기계 에너지 변화와 잔차를 남겼다. q/L=0.10은 사전 선형변형 한도0.05를 넘어 **FAIL**이므로 위 수치를 실제 작동 밸브 성능으로 채택하지 않는다.

![강제 벤치마크](results/benchmark_baseline.png)

**A의 수동 망**은 공통 최소변경 후보·fixed_open의 시트 상류 x=89.25 mm와 하류 x=90.75 mm 압력이다. [원시 CSV](inputs/minimum_change__fixed_open.csv), [위치·부호 메타데이터](inputs/minimum_change__fixed_open__interfaces.json)의 두 국소 압력 차를 사용한다. 상류를 대기압으로 대신하지 않는다. 양쪽 기체 온도는 A가 처방한293.15 K이며 엔트로피·연소 온도 해가 아니다. A가 닫힌 경계 위치를 별도로 보정한 최종 재실행 후에도 본 고정개구 압력 CSV는 바이트 단위로 같고 사용한 위치·압력·온도 필드는 동일함을 [전달 장부](inputs/network_source_provenance.json)로 확인했다. C는 정확히 사용했던 메타데이터 원본 바이트를 보존했다. 고정 개구 망 압력을 움직이는 리드에 일방향으로 넣었으므로 A의 고정 개구 유량과 C의 진단 유량은 서로 다른 모델 결과다.

0.12 s에서 시트 차압 범위 {net['pressure_difference_min_Pa']:.6f}…{net['pressure_difference_max_Pa']:.6f} Pa, 기준 끝단 최대 {net['peak_tip_m']*1e6:.6f} µm, 선형모드 뿌리 굽힘 최대 {net['peak_modal_root_bending_Pa']/1e6:.6f} MPa이다. 총 진단 유입 {net['retained_mass_in_kg']:.9g} kg와 역류 {net['retained_mass_reverse_kg']:.9g} kg가 거의 상쇄된다. 순량 {net['retained_mass_net_kg']:.6g} kg는 시간 격자에서 부호도 바뀌는 작은 차이이므로 순 유입·가스 교환 성립 증거로 해석하지 않는다. 가정 누설 면적이 지배할 수 있고 예압20 Pa만 있어도 이 작은 차압에서는 개방 결과가 달라진다. **실제 리드가 망에 피드백된 결과 또는 자려 엔진 결과가 아니다.**

![국소 망 압력 일방향 진단](results/network_oneway_baseline.png)

## 구조·두께·길이 대안

| 대안 | 리드 수 | 두께 mm | 자유 길이 mm | f1 Hz | 시트 mm² | 정지점 커튼/시트 |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(arch)}

단일 넓은 플래퍼는 폭40 mm, 자유60 mm, 클램프8 mm, 한 포트36×54 mm의 별도 시트 대안이다. 포트를 y±18,z=158…212 mm로 두면 R41 mm 안에 들어가고, 리드 전체는 R51 mm 플리넘 안에 들어가는 조건이다. 시트가 더 넓어도 정지점 커튼은 약224.1 mm²로 작고, 동일 강제파의 역류 비율은 약54.28%이다. 기준6리드는 독립 교체·분산된 개구를 얻는 대신 클램프·부품 수가 늘고 비동기 운동을 본 계산은 풀지 않는다. 넓은 플래퍼는 부품 수가 적지만 낮은 고유진동수와 단일 고장 경로를 갖는다. 대안별 완성 엔진 CAD·열간 시험이 없어 선정 최적화를 주장하지 않는다.

같은6리드에서0.100/0.203 mm 두께 및24 mm 자유 길이를 비교했고, 공급사 두께 공차0.147…0.157 mm만으로 f1이137.791…147.164 Hz로 달라졌다. 감쇠0.01/0.10, e0.2, Cd0.5/0.8, 등가 누설0.01/1 mm², 예압20/100 Pa도 각각 바꿨다. [대안 비교 CSV](results/case_comparison.csv) 및 각 원시 시간·접촉·주기 CSV를 보존했다. 이것은 미보정 변수의 민감도이며 최적값 식별이 아니다. minimum_change와 acoustic_layout의 리드는 동일하고 후자의 배기관 길이만 달라진다.

## 관·접합·열팽창 및 제조 검토

리드와 별도로 [관 구조 입력](inputs/tube_structure_model.json)과 [실행 결과](results/structure/summary.json)를 만들었다. 챔버 OD110/ID102 mm, 흡입 OD90/ID82 mm, 배기관 OD65/ID59 mm를 공통 형상과 검사했다. 완전 관의 Lamé 해를 사용하면 가정 압력 진폭30 kPa에서 챔버 안쪽 원주 응력0.398066 MPa이다. 이 값은 포트·카세트·용접·분기 응력, 외압 좌굴 또는 운전 허용 압력이 아니다. 얇은 관 근사는 최대5.061% 오차로5% 게이트를 넘으므로 사용하지 않았다.

304L 참고 값[S2,S3]으로 균일 금속20→100°C 및20→400°C만 계산했다. S3의 발행처 URL 단독 재조회 원문에서 Table13의 EN1.4307 행 `7.9 200 172 16.0 18.0 15 20 500 0.73 N`과 온도 열을 [번호 붙인 발췌](results/source_confirmation/S3_table13_numbered_excerpt.txt)로 남겼다. 이는 발행처 URL에서 가져온 텍스트이며 PDF 바이너리·쪽 이미지·구매 성적서를 확보한 것은 아니다. 400°C 평균 팽창계수18e−6/K에서 최소변경 배기관665 mm는4.5486 mm, 길어진815 mm는5.5746 mm 자유 팽창한다. 열간 물성·실제 온도는 D 검토와 별개이며400°C 초과로 외삽하지 않는다. 완전 구속의 선형 탄성 참고값은20→100°C에서256 MPa,20→400°C에서1176.48 MPa이다. 100°C 강성 계산에는 별도 E100 자료가 없어 E20=200 GPa를 상수로 두었고, 400°C에는 자료의 E400=172 GPa를 썼다. 소성·미끄럼·이완을 무시한 구속 민감도이며 엄밀한 온도별 실제 응력 상한 또는 허용치로 사용하지 않는다. 하나의 기준 지지와 축방향 슬라이딩 지지를 기능 요구로 검토하되, 새 물리 CAD는 본체만 포함하므로 완성 지지 CAD와 마찰·틈새·체결력·외부 하중·온도장 검증이 남는다. 카세트와 리드의 열팽창 차이·온도 구배는 시트 누설과 예압을 바꿀 수 있다.

| 공정 | 현지 장비와 조건 |
|---|---|
| 관·외피·지지 프레임 | TIG·선반·판 절단으로 조건부 조립 가능; 304L 구매 규격, 맞춤·루트 갭·용접 절차·검사 필요 |
| 시트의6개 내부 포트·평탄면 | 단순 외곽 판 절단만으로 확정하지 않음; 정밀 절단/가공과 후면 평탄도 검사는 외주 견적 대상 |
| 0.152 mm 경화 리드 | 일반 판 절단 후 바로 사용하지 않음; 추적 가능한 스트립, 정밀 블랭킹, 모서리 라운딩·텀블링 공정 확인 필요 |
| 리드 블랭킹 조건 | S1의 권장 펀치/다이 간극4–10%t는6.08…15.2 µm; 보유 장비 성능으로 추정 보증하지 않음 |
| 클램프·정지장치·실링 | 체결 하중·접촉반경·표면·냉간 누설·반발 계수 시험 필요; 리드에 TIG 열을 가하는 제작 경로는 채택하지 않음 |
| 비용 | 재료 최소 주문량, 정밀 절단/텀블링, 선반·TIG·검사·지그 모두 미견적; 과거50만원 목표 충족을 주장하지 않음 |

## 검증 게이트와 남은 증거

입력에 계산 전 선언한 에너지 상대1e−6, 인터페이스 질량·엔탈피1e−12, 시간 간격 지표2%, 공간 모드1e−4, 빔 FEM 고유진동수0.2%, q/L≤0.05를 적용했다. 빔 FEM은 Euler–Bernoulli 일관질량 요소4/8/16/32개의 독립 이산화이며3차원 FEA가 아니다. 강제 벤치마크는 주기당 정수 시간 간격을 사용해 실제 dt가 요청40/20/10 µs와 소폭 다르고 파일에 기록했다. A의 유한 과도응답은 정확히40/20/10 µs를 사용한다.

| 게이트 | 판정 | 의미/한계 |
|---|---|---|
{gates(r['gates'])}

에너지 잔차 최대 {r['gates']['energy_ledger']['max_residual']:.6g}, 벤치마크 시간 간격 차이 최대 {r['gates']['benchmark_baseline_time']['max_difference']*100:.4f}%, 망 응답 차이 최대 {r['gates']['network_oneway_baseline_time']['max_difference']*100:.4f}%이다. 관 구조의 해 경계·평형·열변형 적합성은 PASS, 얇은 관 근사는 FAIL, 열간 용접·지지·외압 안정성은 INSUFFICIENT이다. F의 독립 재계산 결과는 `../07_verification`에서 별도 판정한다.

냉간 유량대/예압·누설·감쇠·반발의 측정, 국소 압력과 리드 운동 동시 계측, 온도별 재료·모서리 공정·접촉 및 용접 응력 검증, 움직이는 경계의 질량·엔탈피·일을 포함한 양방향 결합이 남는다. S4 Figure6은 다른 펄스제트에서도 압력 부호와 개폐 시각이 일치하지 않음을 보여주지만 센서가 미보정이므로 절대 리프트 검증값은 제공하지 않는다. S5의305 Hz·2.2 ms 공기 펄스/좌면 재료별 충격 피로와 S6의 충격 속도 시험도 다른 재료·조건이며 본 엔진 수명으로 옮기지 않았다.

## 1차 자료

[S1 Alleima 재료 자료](https://www.alleima.com/en/technical-center/material-datasheets/strip-steel/alleima-7c27mo2-compressor-valve-steel/?show=pdf), pp2–6. [S2 Outokumpu Core](https://www.outokumpu.com/en/products/product-ranges/-/media/files/products/core/outokumpu-core-range-datasheet.pdf), Table7·용접절. [S3 Outokumpu 물성표](https://www.outokumpu.com/-/media/from-sharepoint/documents/product/outokumpu-steel-grades-properties-global-standards.pdf), Table13. [S4 NASA/TM2008-215432](https://ntrs.nasa.gov/citations/20080045534), DOI10.2514/6.2008-5046, Figures5–7·Appendix. [S5 Tofique 외2018](https://docs.lib.purdue.edu/icec/2607), paper1431 pp4–6 Figures2–3. [S6 Libralato·Contarini2004](https://docs.lib.purdue.edu/icec/1717), 실험 방법·충격속도 절. 원문 추출, 조건·사용 범위·해시는 자료 장부와 매니페스트에 보존했다.
'''
(V/'report_KO.md').write_text(text)

def structure_report(root,result,engine_name):
    c=read(root/'inputs/structure_model.json');rr=check(root,result,'structure_screen.py')
    rows=[]
    for row in rr['pressure_rows']:
        if row['pressure_amplitude_Pa']==30000:
            rows.append(f"| {row['section']} | {row['wall_m']*1e3:.1f} | {row['mass_kg']:.5f} | {row['hoop_inner_amplitude_Pa']/1e6:.6f} | {row['thin_wall_relative_error']*100:.3f}% |")
    lengths='\n'.join(f"| {x['variant']} | {x['section']} | {x['length_m']*1e3:.1f} | {x['free_growth_m']*1e3:.4f} |" for x in rr['variant_lengths'] if x['uniform_metal_temperature_C']==400)
    travels='\n'.join(f"| {x['T_C']} | {x['support_pair_growth_m']*1e3:.5f} | {x['fixed_to_exit_growth_m']*1e3:.5f} | {x['U_centreline_arc_growth_m']*1e3:.5f} |" for x in rr['travel'])
    report=f'''# 무밸브식 펄스제트: U형 관·용접·지지의 구조 스크리닝

**밸브는 위상상 없으며 추가하지 않았다.** 이 검토는 원본 U형 경로를 완전한 관으로 바꾸는 조건부 CAD 후보의 압력 응력·열팽창·지지 구속을 계산한 것이다. 수치 평형 검사는 통과했으나 열간 용접 피로·U굽힘·지지 설계 승인은 **INSUFFICIENT**이다. 추력·자려 작동·운전 시간 또는 예산 적합성 결과는 포함하지 않는다.

## 재현과 출처

[입력](inputs/structure_model.json)에 재료 값, 원본 관 치수, 부하 시나리오와 계산 전 게이트를 기록했다. 형상은 공통 `geometry.variants`의 최소변경 후보와 반경·길이를 대조하며 길이 대안도 공통 입력에서 직접 읽는다. [코드](code/structure_screen.py), [전체 결과](results/summary.json), [실행 로그](results/run.log), [매니페스트](results/input_manifest.json), [원문 장부](sources/source_ledger.json)를 제공한다.

- 공통 입력 SHA256: `{rr['manifest']['shared_sha256']}`
- 구조 코드 SHA256: `{rr['manifest']['solver_sha256']}`
- 입력·코드·자료 결합 SHA256: `{rr['manifest']['frozen_bundle_sha256']}`

```bash
cd /workspace/rocket-planer
python Valveless/C5_Integrated_Pulsejet/04_valve_structure/code/structure_screen.py \\
  --shared Valveless/C5_Integrated_Pulsejet/shared/parameters.json
```

304L/4307은 구매 재료의 확정 규격이 아니라 공개 공급사 자료의 수치 기준이다. Outokumpu Core Table7[S2]의20°C E200 GPa,ρ7900 kg/m³,k15 W/mK,cp500 J/kgK,20–100°C 평균α16e−6/K를 확인했고, 물성집 Table13[S3]의400°C E172 GPa 및20–400°C 평균α18e−6/K로 한정했다. S3의 발행처 URL 단독 재조회 원문에서 Table13의 EN1.4307 행 `7.9 200 172 16.0 18.0 15 20 500 0.73 N`과 온도 열을 [번호 붙인 발췌](results/source_confirmation/S3_table13_numbered_excerpt.txt)로 남겼다. F가 같은 발행처 URL을 독립 조회해 열 정렬을 확인했으며 [물성 위치·조건 게이트](results/source_confirmation/S3_source_confirmation.json)는 PASS이다. 이는 발행처 URL에서 가져온 텍스트이며 PDF 바이너리·쪽 이미지를 확보했다고 주장하지 않는다. 구매 로트 성적서·용접절차·열간 피로 허용치는 없다.400°C 이상으로 외삽하지 않았다.

## 압력·질량·굽힘의 계산 범위

챔버 OD120/ID112×300 mm, 흡입 OD45/ID39×180 mm, 배기관 OD65/ID59×1275 mm, U굽힘 중심 반경90 mm가 기준이다. U 중심선 호 길이는π×90=282.743 mm이다. 표시 두께를 강도 적합성으로 추정하지 않고 그대로 기록했다. 아래 질량은 해당 완전 직선/등가 호 관만의 질량으로 전이부·용접·부착물을 포함한 엔진 질량이 아니다.

가정한 압력 진폭100/1000/5000/30000 Pa는 선형 스크리닝 축이며 실제 연소 압력·최대 운전 압력·내압 시험값이 아니다. A의 초기100 Pa 수동 교란도 운전 압력을 정하지 않는다. 외압0, 내압p의 Lamé 해 `A=p ri²/(ro²−ri²)`, `B=p ri²ro²/(ro²−ri²)`, `σr=A−B/r²`, `σθ=A+B/r²`를 계산했다. 닫힌 끝을 가정한 별도 축응력은σz=A로 평형만 검사했다. 실제 양단 개방 유동의 축력 전체를 이 값으로 대체하지 않는다.

| 부위 | 벽 두께 mm | 해당 관 질량 kg | 가정30 kPa의 안쪽 원주 진폭 MPa | 얇은 관 근사 오차 |
|---|---:|---:|---:|---:|
{chr(10).join(rows)}

얇은 관 근사는 최대{rr['gates']['thin_wall_approximation']['max_relative_error']*100:.3f}%로 사전5% 기준을 넘었다. 따라서 정확한 Lamé 값을 사용한다. U굽힘에 기재한 값은 같은 단면의 **직선 관 응력 지표**일 뿐 굽힘 타원화·응력 집중을 풀지 않았다. 용접 노치·잔류응력·지지 굽힘·외압 좌굴·부식 감육·기체 압력 분포도 제외된다. 낮은 원주 응력만으로 용접 피로나 진동 안전성을 판정할 수 없다.

## 자유 열팽창과 지지 구속

`ΔL=αmean ΔT L`을 균일 금속20→100°C와20→400°C에서 계산했다. 이는 D가 계산하는 가정 가스/벽 온도와 별개의 입력 민감도이며 실제 관 온도장이 아니다.

| 공통 형상 대안 | 부위 | 길이 mm | 균일400°C 자유 팽창 mm |
|---|---|---:|---:|
{lengths}

두 후보의 챔버·배기관·U굽힘은 같고 acoustic_layout의 흡입 직관이180→300 mm로 늘어난다. 벽 두께와 압력 단면 응력에는 개선이 없고, 흡입 자유 열팽창만 증가한다. 굽힘 중심 반경도 자유로 팽창하지만 비균일한 두 다리 온도는 굽힘·지지 반력을 만들 수 있어 여기서 해결하지 않는다.

원본 프레임 위치를 참고한 기준 고정점 x308 mm, 슬라이딩 점x952 mm의 간격644 mm와 출구x1400 mm를 가정했다. 아래는 틈새·마찰·제작 여유가 없는 순수 기하 성장이다.

| 균일 금속 °C | 지지 두 점 사이 성장 mm | 고정점→출구 성장 mm | U 중심선 호 성장 mm |
|---:|---:|---:|---:|
{travels}

기준 지지 하나와 외부 축방향 슬라이딩 새들을 검토하고, 내부 유로를 가로지르는 지지 부재는 사용하지 않는 조건이다. 표의7.469 mm를 완성 슬라이더 이동량으로 발행하지 않는다. 최대 온도·온도장·조립 공차·콜드/핫 기준·마찰·구속 방향과 여유를 추가해야 한다.

완전 구속의 선형 탄성 참고값 `σ=Eref αΔT`는100°C256 MPa,400°C1176.48 MPa이다. 100°C에는 별도 E100 자료가 없어 E20=200 GPa를 상수로 쓰고, 400°C에는 E400=172 GPa를 썼다. 소성·응력 이완·크리프를 무시한 구속 민감도이며 엄밀한 온도별 실제 응력 상한이나 허용치가 아니다. 지지 강성1e3/1e5/1e7 N/m와 관 축강성EA/L을 직렬로 두고 `F=ΔL/[L/(EA)+1/ksupport]`를 계산했다. [지지 강성 민감도](results/support_stiffness_sensitivity.csv)의 변형 적합성 잔차만 검사했고 실제 지지 강성 또는 피로 수명을 식별하지 않았다.

## 제조·접합·검사와 비용

| 공정 | 가능성·미해결 조건 |
|---|---|
| 직관·304L 원재료 | 기성관/판재 치수·로트 확인 후 선반 맞춤과 TIG 조립 검토; 실제 용접 규격·두께 공차·표면은 미확정 |
| U굽힘 OD65,중심R90 | R/D≈1.385; 보유 TIG·선반·판 절단만으로 성형 품질을 보증하지 않음. 만드렐 굽힘·기성 벤드 또는 세그먼트 제작은 외주 공정·견적·검사 대상 |
| 챔버 전이부·원주 용접 | 판 전개/롤링·맞춤 지그·TIG 절차·열입력·루트 품질·왜곡 관리 필요; 세그먼트 대안은 용접 수와 노치가 증가 |
| 지지 새들·프레임 | 외부 접촉·축방향 이동을 주고 기체 유로를 막지 않는 CAD가 조건; 반력·국부 접촉·마찰·체결·차량 하중 미검증 |
| 검사 | 용접 외관/치수/누설·필요 비파괴 검사, 냉간 압력/진동 및 반복 열사이클의 범위·합격치 미정 |
| 비용 | 소재, 굽힘/롤링 외주, TIG·선반, 지그·검사 모두 미견적; 과거50만원 목표와 연결하지 않음 |

S2는304L의 낮은 탄소량과 용접 적합성, 일반 용접 공정 및 용접 후 산화물 제거를 설명한다. 이를 이 U형 부품의 용접절차 승인이나 고온 피로 성적으로 바꾸지 않는다. 실제 온도별 강도·용접 S–N 데이터·열구배·시작/정지 횟수·기체 압력 파형·지지 진동이 없어 피로 안전율과 수명을 계산하지 않았다.

## 게이트

계산 전 선언한 Lamé 경계 절대1e−6 Pa, 닫힌 끝 축평형 상대1e−12, 열변형 적합성 상대1e−12, 얇은 관 근사5%를 적용했다. 해석식이므로 격자·시간 간격 수렴을 가장한 표를 만들지 않았다. 다른 단면/온도/지지 강성을 계산한 것은 민감도이지3차원 구조 해석이 아니다.

| 게이트 | 판정 | 의미/한계 |
|---|---|---|
{gates(rr['gates'])}

수치 경계·평형 PASS와 실제 설계 승인 INSUFFICIENT를 구분한다. E의 완전 물리 본체 CAD·기체 연결성 검사는 `../06_geometry`, F의 독립 검사는 `../07_verification`에서 별도로 확인한다. 새 물리 본체는 프레임·완성 지지를 포함하지 않으므로 지지 무간섭 검증을 통과했다고 주장하지 않는다. 열간 실제 조립체의 접촉·지지·용접·굽힘 응력 해석과 시험이 남아 있다.

## 원문

[S2 Outokumpu Core range](https://www.outokumpu.com/en/products/product-ranges/-/media/files/products/core/outokumpu-core-range-datasheet.pdf), Physical propertiesTable7·Welding. [S3 Outokumpu Steel Grades, Properties and Global Standards](https://www.outokumpu.com/-/media/from-sharepoint/documents/product/outokumpu-steel-grades-properties-global-standards.pdf), Physical propertiesTable13 EN1.4307. 원문 추출을 `sources/outokumpu_fetch_raw.json`에 보존하고 URL·조건·해시를 기록했다. PDF 바이너리 또는 구매 성적서가 확보되었다고 주장하지 않는다.
'''
    (root/'report_KO.md').write_text(report)
structure_report(N,N/'results','Valveless')
print('Built both report_KO.md and separate benchmark/network figures from verified result hashes.')
