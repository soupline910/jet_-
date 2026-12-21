#!/usr/bin/env python3
"""Render scenario plots/report from saved D CSV/JSON; no numerical model import."""
import argparse,csv,hashlib,json,math
from pathlib import Path


def h(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',default='.');args=ap.parse_args()
    root=Path(args.root);out=root/'results';snapshot=json.loads((out/'inputs_snapshot.json').read_text())
    p=snapshot['parameters'];s=json.loads((out/'summary.json').read_text());manifest=json.loads((out/'run_manifest.json').read_text())
    e=p['engine_kind'];name='무밸브식' if e=='valveless' else '밸브식'
    t=list(csv.DictReader((out/'thermal_scenarios.csv').open()));r=list(csv.DictReader((out/'bulk_residence_scenarios.csv').open()))
    selected=[q for q in t if q['variant']=='minimum_change' and float(q['local_gas_K'])==1300 and float(q['gas_h_W_m2K'])==100 and float(q['external_h_W_m2K'])==25 and float(q['hot_effective_emissivity'])==.3]
    rest=next(q for q in r if q['variant']=='minimum_change' and float(q['assumed_bulk_temperature_K'])==1000 and float(q['assumed_positive_throughflow_kg_s'])==.03)
    chamber=snapshot['geometry']['variants']['minimum_change']['chamber']
    ri=chamber['inner_radius_m'];ro=chamber['outer_radius_m'];length=chamber['x1_m']-chamber['x0_m']
    fuelx=(chamber['x0_m']+.25*length)*1000;fuely=chamber['y_m']*1000;fuelz=(chamber['z_m']+ri-.002)*1000
    fuelexternal=(chamber['z_m']+ro+.02)*1000
    rows='\n'.join(f"|{float(q['insulation_m'])*1000:.0f}|{float(q['inner_metal_K']):.2f}|{float(q['outer_metal_K']):.2f}|{float(q['insulation_outer_K']):.2f}|{float(q['heat_to_environment_W'])/1000:.4f}|{float(q['free_axial_expansion_m'])*1000:.3f}|" for q in selected)
    a=json.loads((out/'A_heat_source_replay.json').read_text())
    replay=[]
    for q in a['files']:
        if q['path'].endswith('__forced.csv'):
            replay.append(f"|{Path(q['path']).name}|{q['end_s']-q['start_s']:.5f}|{q['source_positive_thermal_energy_J']:.6g}|{q['source_negative_thermal_energy_J']:.6g}|{q['source_signed_thermal_energy_J']:.6g}|{q.get('Rayleigh_acoustic_input_J_exact_producer_midpoints',float('nan')):.9g}|{q.get('exact_acoustic_storage_increment_J',float('nan')):.9g}|{q.get('exact_loss_sum_J',float('nan')):.9g}|")
    if replay:
        replay_text='''A의 외부 정현파 열방출 진폭10 W에 대한 실제 저장 CSV를 D가 다시 적분했다. 표는 전체 유한 시간창이며 마지막 끝점이 정수주기와 조금 어긋날 수 있다. 양·음 열량의 상쇄와 음향 일은 다른 물리량이다.

| A 원시 파일 | 시간 s | 양의 소스 열 J | 음의 소스 열 J | 순소스 열 J | 음향 입력 J | 음향 저장 증가 J | 내부+복사 손실 J |
|---|---:|---:|---:|---:|---:|---:|---:|
'''+ '\n'.join(replay)
        replay_text+='\n\n각 파일의 해시, 실제 producer code 경로·해시, 열원 평균, endpoint 사다리꼴과 정확한 producer midpoint의 차이, 점별 재계산 및 잔차는 [A_heat_source_replay.json](results/A_heat_source_replay.json)에 보존한다. 정확한 단계 적분은 `Δt·β·p_mid·q_mid`다. 끝점의 `p·q`를 사다리꼴로 적분해 midpoint 장부와 억지로 일치시키지 않았다. D는 A의 계산 함수를 import하지 않았다. 현재 재현된 것은 외부 열원에서 수동 음향장으로 전달된 일이다. 그 양의 일이나 반복 응답은 실제 화염 피드백·자기여진·포화·시동을 검증하지 않는다.'
    else:replay_text='A의 동결된 강제 열원 시간기록이 아직 없어 실제 소스 적분은 INSUFFICIENT다. 모델과 파일 형식의 준비를 실제 계산 완료로 표시하지 않는다.'
    valve_note='흡입관과 꼬리관 모두에서 고온 배출/재흡입이 가능하므로, 어느 쪽의 음의 Q′도 곧바로 신선 공기의 양으로 세지 않는다. 실제 잔류가스·온도·종 분율의 수송은 없다.' if e=='valveless' else '현재 음향 모델의 fixed-open/closed 대안은 실제 리드 운동과 열경계가 아니다. 리드 뒤 잔류 화염, 틈새 고온 누설, 충돌·클램프 열전도, 앞뒤의 실제 온도·동압이 미정이다. 열린 시간과 고온가스에 노출된 시간은 같다고 두지 않는다.'
    text=f'''# {name} 펄스제트 C5 연소·연료·열 검토

현재 후보의 연소 자기유지, 액체연료 미립화·혼합, 실제 평균 가스온도와 금속/리드/용접부 열간 수명은 **INSUFFICIENT**다. 새 관통 연료 경로와 일관된 스칼라 장부는 마련했지만, 외부 정현파 열원·냉간 음향 응답·정상 벽 시나리오를 작동 엔진의 검증으로 사용하지 않는다. 본 자료는 조건부 설계 비교와 빠진 물리의 크기를 확인하는 로컬 검토이며 제작·열간 운전 발행이 아니다.

권위 입력은 P5-R1 [공유 파라미터](../shared/parameters.json), SHA-256 `{manifest['parameters_sha256']}`다. [입력 출처표](INPUT_PROVENANCE_KO.md), [원시 문헌/접근 한계](sources/SOURCES_KO.md), [실행 입력](results/inputs_snapshot.json), [실행 해시](results/run_manifest.json)를 함께 본다. 역사적30 kg/15 m/s/600 s/50만원은 현재 수용기준이 아니다. Turbojet C5 보고서는 정압·운동량 경계와 가정 저장소를 혼동하지 말라는 범위 교훈으로 읽었고, 그 문헌/CFD를 이 엔진의 실증으로 옮기지 않았다. 현재 A 경계와 이전 결과의 구분은 [CURRENT_STATUS_KO.md](CURRENT_STATUS_KO.md)에 있다.

## 1. 동일 조건의 비교 범위

원본 명목 완전원통 챔버 대리 `baseline_proxy`, `minimum_change`, `acoustic_layout`의 챔버 ri/ro는{ri*1000:.0f}/{ro*1000:.0f} mm, 길이{length*1000:.0f} mm, 벽4 mm로 같다. 따라서 같은 국부 열경계의 세 후보 열 결과는 같다. `acoustic_layout`은 관 길이 변경 후보의 이름이며 검증된 성능 최적안이 아니다. 원본 반절개 표현 메시를 실제 유체 경계로 쓰지 않았다. 본 열 계산은 직선 챔버 옆벽만 대상으로 하며, 전이부·U굴곡/긴 관·리드·연료 stub·캡·지지대·용접의 전체 열해석이 아니다.

대기는 A와 같은101325 Pa,293.15 K 기준 선택이다. 이것이 실제 흡입 접합부/분사팁 압력이라는 가정은 하지 않는다. A의 signed Q′는 평균0 왕복 선형 음향 체적유량이며, 연소에 사용된 평균 신선 공기량이 아니다. {valve_note}

## 2. 실제 측정 문헌이 지지하는 것

[S01 Ordon2006](sources/SOURCES_KO.md)의50 cm BMS 리드밸브/에탄올 실험은 압력과433 nm CH*를 Fig.3-1(p.26)에 비교하고 약45%주기의 발광 검출을 보고했다. 같은 실험의 약230 Hz에서 리드 촬영은 주기당 약9프레임이며 열린 구간 약33%라는 관측을 C5 듀티로 옮기지 않았다. CH*는 절대 W가 교정된 열량계가 아니고, 여기서는 그림의 위상각을 새로 수치화하지 않았다.

[S02 NAL2012](sources/SOURCES_KO.md)는 수소/직사각형 무밸브 실험기에서 압력/FFT 약250 Hz(Fig.4)와8,000 fps 영상(Fig.7)으로 흡입·배기 양쪽 고온 배출, 신선 제트와 후속 착화를 보여 준다. [S03 NAL2015](sources/SOURCES_KO.md)의 수소/석영/추적 발광 영상 Fig.7은 꼬리관 고온가스 귀환(frame5), 혼합/재착화(frame6)를 설명한다. 두 문헌은 U형 액체연료 후보의 q(t)나 위상·혼합계수를 제공하지 않는다.

[S04 Keller 외1990](sources/SOURCES_KO.md), DOI10.1016/0010-2180(90)90040-X, pp.151–161, Fig.3/5/8은 실험실 메탄 예혼합 플래퍼 연소기의 압력/OH*와 총지연을 측정하고 혼합·화학 지연 모델을 교정했다. 그 결과의 총지연 약50%주기와 혼합35–45%/화학5–12%는 별도 장치의 측정/계산 구분을 가진 값이다. C5 액적 증발시간이나 지연으로 대입하지 않았다. 즉시/무지연/전주기 완전연소라는 가정도 지지하지 않는다.

[S08 McCalley2006](sources/SOURCES_KO.md)의 액체연료 실험은 공급계 증기폐색·유량 진동·과잉공급과 분사 위치 민감도, 등유 반복성 한계를 보고한다(pp.48–51,64–74). 형상이 비슷하거나 같은 평균 연료량을 주었다는 것만으로 시작·소염·안정성을 정할 수 없다. 원문을 못 읽은 DOI 초록은 [문헌 장부](sources/source_records.json)에 별도로 표시했다. 문헌의 노즐 치수나 시동 방법은 제안하지 않았다.

## 3. 실제 연료 경로와 두 공급 개념

선택한 CAD 경로는 외부 서비스 stub → 실제 옆벽 bore → 챔버 내부의 열린 관 끝이다. 중심선은 +Z 방향이며 x={fuelx:.1f},y={fuely:.1f},팁 z={fuelz:.1f},외부 끝 z={fuelexternal:.1f} mm다. 표시 OD6/ID3 mm, 내부 돌출2 mm는 연결성 검사용 자리표시자이다. 실제 미립화 노즐·펌프·분배 manifold 또는 가공 발행 치수가 아니다. 벽 뒤에 닫힌 팁을 둔 그림과 구분하고 실제 저장 CAD의 관통 검사는 [06_geometry](../06_geometry/)를 본다.

현재 저장된 냉간 상태는 외부 끝에 별도 OD6 mm×1 mm 서비스 캡을 장착한다. 이 캡은 물리적인 닫힘이며 임의 대기 연료 저장소가 아니다. **캡 장착 상태에서 작동 연료가 공급된다는 주장은 성립하지 않는다.** 실제 공급계가 캡을 대체하는 작동 상태는 미정이다. 내부 dead-end lumen이 챔버 가스와 연결된 것과 작동 분사가 가능한 것은 다른 검사다.

| 공급 개념 | 조건부 장점 | 닫아야 할 물리 |
|---|---|---|
| 흡입부/벤투리 공급 | S01/S07 같은 기계식 밸브 장치에 실제 사용 사례가 있고 유입 공기와 혼합할 기회가 있다 | 왕복 정압에 따른 공급/흡입 변동, 역류 연료 손실·뜨거운 증기, 리드 젖음/분포, 탱크 기준압·연료관 열상태가 필요하다. 문헌의 자흡 공급을 일정 펌프유량으로 바꾸어 해석하지 않는다. |
| 챔버 직접 공급 자리표시자 | 연료 서비스 경계를 리드/흡입면과 별도로 표시하고 실제 관통 lumen을 검사할 수 있다 | 실제 분무/증발/국부 혼합, 팁 후압과 열노출·코킹, 벽젖음, 연료 유량의 위상과 hot blowback이 미정이다. 내부 분사도 역류 노출을 없애지 않는다. |

공급 장부에 필요한 것은 `Δp_injector(t)=p_fuel_upstream(t)−p_gas_tip(t)`와 배관/필터/밸브 손실이다. 실제 gas-tip/흡입 정압이 미정인데 대기101325 Pa를 그 자리에 넣지 않는다. 점도·온도·유량–차압·SMD/Dv90·분무각·잔류 드리블·개별 공급균일성이 null이므로 실제 펌프/노즐 선정과 평균 유량 예측은 하지 않았다.

## 4. 화학 에너지와 외부 열원의 장부

평균 화학 출력 시나리오는 `Qchem=mf·LHV`, `Qreleased=η·Qchem`, `Qunburned=(1−η)·Qchem`, `Qexternal=fext·Qreleased`, `Qgas=Qreleased−Qexternal`로 분리했다. LHV42/43/44 MJ/kg,ρ760/800/840 kg/m³,η.70/.90/.98,외부손실0/.10/.30,화학출력1/5/10 kW는 모두 선택한 민감도다. 희망 추력에서 역산한 운전점이 아니다.

예를 들어5 kW,η=.9,fext=.1,LHV43 MJ/kg,ρ800 kg/m³이면 mf=.116279 g/s=8.72093 mL/min,열방출4.5 kW,미연소 화학에너지.5 kW,외부열.45 kW,가스가열 예산4.05 kW다. 실제 연료/공기 유량이 없으므로 당량비·평균 가스온도·추력은 null이다. [243개 장부](results/chemical_energy_scenarios.csv)의 최대 에너지 잔차는{s['chemical_max_abs_residual_W']:.3g} W다. 산술 폐쇄는 연소효율 검증이 아니다.

A의 q′는 이 평균 장부와 별개다. 양수와 음수가 있는 열방출 **섭동**이며, 실제 비음수 열방출에 더할 평균값이 정해지지 않았다. q′진폭만으로 연료 유량이나 실제 열효율을 계산할 수 없다.

{replay_text}

## 5. Rayleigh 일·유한 지연과 손실

작은 이상기체 섭동의 압력식에 q′를 넣고 음향 에너지식과 결합하면, 공간적으로 균일한 compact-source 대리에서 `W_R=∫[(γ−1)/(γp0)]·p′_ch·q′ dt`다. 본 기준 β=2.819780762×10⁻⁶ Pa⁻¹이다. 공간장에서는 `∫∫β p′(x,t) q′(x,t)dVdt`가 필요하다. 한 점의 p와 발광을 연결한 값이 자동으로 전체 부피의 일이 되지 않는다.

정현파 p=Psinωt,q′=Qsin(ωt−φ)라면 `W_R=βPQ cosφ/(2f)`,φ=2πfτ다. [18개 지연 민감도](results/delay_phase_scenarios.csv)는250 Hz에서1 ms지연이90°/상관0,2 ms가180°/음의 일을 만드는 것을 보여 준다. 이 주파수는 독립 민감도이며 A의 동결 고유주파수와 혼합하지 않는다. 양의 Rayleigh 일이 손실보다 커야 성장할 가능성이 있고, 정상 한계주기에는 입력과 손실의 균형이 필요하다. 실제 화염 gain·지연·비선형 포화·방사/점성/굴곡/밸브 손실이 식별되지 않아 어느 행도 자기여진 합격이 아니다.

냉간 감쇠 모드나 외부 정현파로 강제한 응답은 화염 응답 전달함수가 아니다. 강제 위상을 바꾸어 원하는 p–q 상관을 만든 결과도 독립적인 연소 지연 측정으로 보지 않는다. 초기 잔류 열·시동 혼합/착화와 이미 뜨거운 주기 운전의 재착화는 별도 경계다. 실제 희박/과농 소염, 시동·재점화·이력경계는 미정이다.

## 6. 체류·증발·혼합

직선 챔버 명목 체적은{float(rest['nominal_straight_chamber_volume_m3'])*1000:.6f} L다. 이것은 전이부/꼬리/캡 달린 연료 가지를 포함한 전체 CAD wet volume이 아니다. p=101325 Pa,T=1000 K,일방향 통과유량.03 kg/s를 가정하면 `Vρ/m`={float(rest['bulk_inventory_over_throughflow_s'])*1000:.6f} ms다. 실제 유체 입자·액적 체류시간/재순환 시간 또는 A의 음향 Q′가 주는 평균 가스교환이 아니다. [27개 벌크 대리](results/bulk_residence_scenarios.csv)는 이 차이를 보존한다.

`τevap=D0²/K`의 독립 민감도에서20 µm는.4–4 ms,50 µm는2.5–25 ms,100 µm는10–100 ms,200 µm는40–400 ms다. 실제 SMD/Dv90와 K가 없으므로 [36개 시나리오](results/evaporation_scenarios.csv)를 실제 증발률로 채택하지 않았다. 큰 액적 꼬리·벽 충돌/젖음·다성분 휘발·유한 화학시간·뜨거운 잔류가스와 접촉하는 혼합시간은 별도다. 벌크 체류 대리가 길어도 국부 혼합/증발/재착화가 충족됐다는 뜻이 아니다.

## 7. 가스온도·금속온도·단열·피로

국부 가스온도900/1300/1700 K와 hgas30/100/300,hout10/25/50 W/(m²K),εhot.1/.3/.6,외부293.15 K,단열0/5/10 mm를 독립 선택했다. 원통 내면 `Q=Ai[hgas(Tg−Ti)+εhotσ(Tg⁴−Ti⁴)]`,금속/단열 전도 `Ti−Ts=Q[ln(ro/ri)/(2πkL)+ln(rs/ro)/(2πkinsL)]`,외면 `Q=Ao[hout(Ts−Tamb)+εoutσ(Ts⁴−Tamb⁴)]`를 동시에 푼다. Ti는 금속 안쪽,To는 금속 바깥쪽,Ts는 단열재 바깥쪽이다. Tg를 금속온도로 부르지 않는다.

아래는 Tg1300 K,hgas100,hout25,εhot.3,εout.6의 **경계 시나리오**다. 금속 k15,ρ8000,cp500,α17e−6/K,E200 GPa,ν.3,단열 k.1은 특정 고온 합금 인증치가 아니다.

| 단열 mm | Ti K | To K | Ts K | 외부 열 kW | 자유 축팽창 대리 mm |
|---:|---:|---:|---:|---:|---:|
{rows}

![단열과 금속온도/외부 열손실의 시나리오](results/thermal_sensitivity.png)

전체729행의 Ti는{s['scenario_min_inner_metal_K']:.2f}–{s['scenario_max_inner_metal_K']:.2f} K,외부열은{s['scenario_min_heat_to_environment_W']/1000:.4f}–{s['scenario_max_heat_to_environment_W']/1000:.4f} kW다. 이는 예측 구간이나 확률 신뢰구간이 아니다. 단열은 외부열을 줄이면서 금속온도를 높이는 행을 만든다. 단열재 선택·열화·산화·용접부를 평가하지 않았으므로 단열을 보호책으로 승인하지 않는다.

독립된 화학/열 시나리오를 임의로 한 운전점으로 합치지 않기 위해 [열원 예산 검사6561행](results/thermal_source_budget_screen.csv)을 추가했다. 뜨거운 유입 엔탈피0/벽 저장0/다른 열원0이라는 명시한 경계에서 `Qremaining=ηQchem−Qwall`을 계산해 음수를 그대로 남겼다. {s['thermal_source_budget_negative_remaining_rows']}행은 남는 현열 예산이 음수여서 이 경계에서 양립하지 않는다. 최대 장부 잔차{s['thermal_source_screen_max_abs_ledger_residual_W']:.3g} W다. 양수인 행도 실제 유입/유출 엔탈피·연소장이 없어 운전 해가 아니다. 위 표의 외부열을 평균 장부의 fext=.1과 동시에 강제하지 않았다.

자유 축팽창은 αΔT·L의 크기 대리이고, 완전 이축 구속 `EαΔT/(1−ν)`는 고정 탄성계수로 만든 민감도다. 위 무단열 예의 값은{float(selected[0]['fully_biaxially_restrained_elastic_stress_proxy_Pa'])/1e9:.3f} GPa로, 실제 탄성 범위를 넘을 수 있어 실제 응력/안전율로 사용하면 안 된다. 가소성·크리프·구속/슬립·지지 온도·잔류응력·용접 HAZ·열기계 위상·피로 손상이 필요하다. 관 두께와 평균 가스온도만으로600초 같은 수명을 보증하지 않는다.

상수 물성 벽의250 Hz 열침투깊이는69.1 µm,4 mm확산시간 대리는4.267 s다. S10의 낮은 참고온도 물성만 사용한.152 mm리드는 침투깊이92.9 µm,확산시간3.410 ms(.203 mm는6.082 ms)다. 반무한 고체의 조화 침투식은 유한 리드·클램프/접촉·실제 hot-duty 해가 아니다. 실제 리드 앞뒤 금속/가스온도·온도구배·고온 역류/누설과 충돌을 확보하지 않았으므로 열간 강성/간극/피로에는 넘기지 않았다. [참고 열확산 표](results/thermal_penetration_reference.csv)와 [04구조/밸브](../04_valve_structure/)의 범위를 함께 본다.

## 8. 실제로 보류한 게이트

| 게이트 | 현재 | 필요한 직접 근거 |
|---|---|---|
| 평균 연료/공기·가스교환 | INSUFFICIENT | 실제 공급계와 연료 물성, 동적 국부 정압, 신선/잔류/연소생성물 분기별 수송·불확도 |
| 분무·혼합/증발 | INSUFFICIENT | 실제 팁/후압/온도에서 유량–차압,입경 분포/큰 액적,분무·벽젖음,시간·종·온도장 |
| 시동·희박/과농 소염·재점화 | INSUFFICIENT | 초기/예열/정상 상태를 분리한 실제 착화/소염 이력,연료 공급 과도와 잔류가스/열 상태 |
| 열음향 자기유지·포화 | INSUFFICIENT | 실제 압력/열방출 공간·위상,화염 gain/유한지연,방사·점성·굴곡/리드 손실과 비선형 한계주기 |
| 벽·리드/팁·캡·용접 열간 수명 | INSUFFICIENT | 실제 재료/접합/표면과 고온 물성/허용치,국부 금속/가스 열과도,구속·잔류/교번 응력·충돌/크리프/피로 |

허용 온도·압력진동·소염/불안정·열변형/수명의 수치 기준은 실제 재료·공급·시스템 요구에서 정해야 한다. 미정값을 통과로 표시하지 않았다. 본 문서는 열간 시험 실행 절차나 공급압/노즐 발행을 제공하지 않는다.

## 9. 재현과 파일

`python combustion_thermal_model.py --parameters ../shared/parameters.json --acoustic-dir ../02_system/results --acoustic-code ../02_system/acoustic_network.py --out results > run.log`를 실행했다. `python build_report.py`는 저장 CSV를 읽어 이 보고서/그림을 다시 만든다. 모델은 Python표준 라이브러리만 사용하고, 그림 생성은 Matplotlib3.10.8을 사용한다. 실행 전 [NUMERICAL_PLAN_KO.md](NUMERICAL_PLAN_KO.md)에 허용오차를 정했다.

화학/원통 전도/등온 극한·직렬 열저항·단열 방향·D²비례·정현파 해석 적분13개 [계산 검사](results/verification.json)를 실제 실행했다. 최대 벽 열유속 잔차{s['wall_max_abs_residual_W_m2']:.4g} W/m²는 사전1e−4보다 작고, 온도 근 폭{s['wall_max_root_interval_K']:.4g} K는1e−7보다 작다. 수치 통과는 연소·물성·열전달 계수·내구의 정확도 검증과 구분한다. 출력과 producer code를 서로 다른 위치에 둘 때는 `--acoustic-code FILE`로 코드 경로를 명시한다. 이 옵션을 생략하면 기존처럼 acoustic-dir의 부모에 코드를 찾는다. [경로·해시 회귀검사](results/portability_check.json)는 두 경로 형태의 성공과 다른 코드 바이트의 SHA 거부를 확인했고 수치 CSV는 바이트 단위로 유지됐다. F의 독립 검사는 [07_verification](../07_verification/)에서 별도로 판정한다.
'''
    if e=='valveless':
        text=text.replace('금속/리드/용접부','금속/용접부').replace('U굴곡/긴 관·리드·연료','U굴곡/긴 관·연료')
        text=text.replace('리드 젖음/분포,','밸브식의 경우 리드 젖음/분포,').replace('연료 서비스 경계를 리드/흡입면과','연료 서비스 경계를 흡입면과')
        start=text.index('상수 물성 벽의250 Hz')
        end=text.index('\n\n## 8.',start)
        text=text[:start]+'상수 물성 벽의250 Hz 열침투깊이는69.1 µm,4 mm확산시간 대리는4.267 s다. 반무한 고체의 조화 침투식은 전체 유한 벽·용접·지지부의 열과도 해가 아니다. 이 무밸브 엔진에는 리드가 없으며 리드 열침투/수명 값은 밸브식 전용 결과에서 다룬다. [참고 열확산 표](results/thermal_penetration_reference.csv)와 [04구조](../04_valve_structure/)의 범위를 함께 본다.'+text[end:]
        text=text.replace('굴곡/리드 손실','굴곡 손실').replace('벽·리드/팁·캡·용접','벽·팁·캡·용접')
    (root/'report_KO.md').write_text(text)
    readme=f'''# C5 {name} 연소·연료·열

[검토 보고서](report_KO.md) · [현재 통합 상태/이전 경계](CURRENT_STATUS_KO.md) · [입력 출처/미정값](INPUT_PROVENANCE_KO.md) · [1차 문헌](sources/SOURCES_KO.md) · [수치 사전 기준](NUMERICAL_PLAN_KO.md)

실제 연료/노즐·연소 위상·가스교환·국부 금속온도·용접/리드 열간 수명은 미검증이다. 외부 조화 열원과 가정 벽 경계에 대한 재현 가능한 수치 장부이며 작동 승인 자료가 아니다. 현재 연료 stub의 외부 냉간 캡은 닫힌 물리 경계다.

```bash
python combustion_thermal_model.py --parameters ../shared/parameters.json --acoustic-dir ../02_system/results --acoustic-code ../02_system/acoustic_network.py --out results > run.log
python build_report.py
```

| 산출물 | 범위 |
|---|---|
| [chemical_energy_scenarios.csv](results/chemical_energy_scenarios.csv) | 243개 화학/미연소/외부열/현열 장부;실제 유량 아님 |
| [thermal_scenarios.csv](results/thermal_scenarios.csv) | 729개 원통 벽 전도·대류·복사·단열 시나리오 |
| [thermal_source_budget_screen.csv](results/thermal_source_budget_screen.csv) | 6561개 독립 열/화학 경계의 양립 필요조건;음수 보존 |
| [A_heat_source_replay.json](results/A_heat_source_replay.json) | A 원시 q′·p′의 소스 열과 정확한 midpoint 음향 일 재계산 |
| [bulk_residence_scenarios.csv](results/bulk_residence_scenarios.csv) · [evaporation_scenarios.csv](results/evaporation_scenarios.csv) | 선택한 통과유량·D²/K;실제 체류/분무시간 null |
| [delay_phase_scenarios.csv](results/delay_phase_scenarios.csv) | 유한 지연과 Rayleigh 상관;화염 피드백 아님 |
| [thermal_penetration_reference.csv](results/thermal_penetration_reference.csv) | 상수 벽/제조사 참고온도 리드의 확산 대리 |
| [경로·해시 회귀검사](results/portability_check.json) | 코드와 출력의 분리 경로·기존 기본 경로·의도한 SHA 불일치 거부 |
| [실행 해시](results/run_manifest.json) · [원시 입력](results/inputs_snapshot.json) · [실행 로그](run.log) | 동결 shared·코드·출력 추적 |

권위 shared SHA-256:`{manifest['parameters_sha256']}`. 모델은 표준 Python,그림/보고서 생성에는 Matplotlib을 사용한다. 과거30 kg/15 m/s/600 s/50만원은 현재 수용기준이 아니다.
'''
    if e=='valveless':
        readme=readme.replace('용접/리드 열간 수명','용접 열간 수명').replace('상수 벽/제조사 참고온도 리드의 확산 대리','상수 벽의 확산 대리;이 엔진에는 리드 없음')
    (root/'README_KO.md').write_text(readme)
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(10,3.6),layout='constrained')
    for tg,color in [(900,'#377eb8'),(1300,'#e68a00'),(1700,'#b52136')]:
        rr=[q for q in t if q['variant']=='minimum_change' and float(q['local_gas_K'])==tg and float(q['gas_h_W_m2K'])==100 and float(q['external_h_W_m2K'])==25 and float(q['hot_effective_emissivity'])==.3]
        axes[0].plot([float(q['insulation_m'])*1000 for q in rr],[float(q['inner_metal_K']) for q in rr],'o-',color=color,label=f'Imposed local gas {tg} K')
        axes[1].plot([float(q['insulation_m'])*1000 for q in rr],[float(q['heat_to_environment_W'])/1000 for q in rr],'o-',color=color)
    axes[0].set_ylabel('Inner metal surface scenario [K]');axes[1].set_ylabel('Heat to external ambient scenario [kW]')
    for ax in axes:ax.set_xlabel('Assumed insulation thickness [mm]');ax.set_xticks([0,5,10]);ax.grid(alpha=.22)
    axes[0].legend(fontsize=7)
    fig.suptitle(f'{e}: prescribed thermal boundaries, not measured engine temperatures',fontsize=10)
    fig.savefig(out/'thermal_sensitivity.png',dpi=180)
    fig.savefig(out/'thermal_sensitivity.svg')
    plt.close(fig)
    j={'scope':'render from saved thermal CSV, no combustion validation','matplotlib':matplotlib.__version__,'script_sha256':h(__file__),
        'thermal_csv_sha256':h(out/'thermal_scenarios.csv'),'plots':{n:h(out/n) for n in ['thermal_sensitivity.png','thermal_sensitivity.svg']}}
    (out/'plot_manifest.json').write_text(json.dumps(j,indent=2)+'\n')
    print(name,'report/README/plots written',manifest['parameters_sha256'])


if __name__=='__main__':main()
