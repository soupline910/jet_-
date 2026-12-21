#!/usr/bin/env python3
"""Assemble the chief's review from actual current producer and independent data."""
import csv,datetime,hashlib,json,math,platform,subprocess
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'shared/parameters.json';p=json.loads(P.read_text());SHA=hashlib.sha256(P.read_bytes()).hexdigest()
ENGINE=ROOT.parent.name;V=p['engine_kind']=='valved';KO='밸브식' if V else '무밸브식';STATE='lifted' if V else 'open'
def load(path,default=None):
    q=ROOT/path
    if not q.exists():
        if default is not None:return default
        raise FileNotFoundError(q)
    return json.loads(q.read_text())
def dump(path,data):
    (ROOT/path).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def f(x,d=4):return f'{x:.{d}f}'
def s(x):return f'{x:.3e}'
def table(head,rows):return '| '+' | '.join(head)+' |\n|'+ '|'.join(['---']*len(head))+'|\n'+''.join('| '+' | '.join(map(str,r))+' |\n' for r in rows)

a=load('02_system/results/results.json');t=load('05_combustion_thermal/results/summary.json')
inventory=load('08_integration/interface_inventory.json')
assert a['input_sha256']==SHA
gates=load('07_verification/gate_results.json',{'gates':{'pending':{'status':'INSUFFICIENT','reason':'Independent review not finalized'}}})
if gates.get('phase')!='FINAL':raise SystemExit('Independent review is not FINAL; do not publish a final integrated report yet')
gateitems=gates.get('gates',{})
if isinstance(gateitems,list):gateitems={x.get('id',str(i)):x for i,x in enumerate(gateitems)}
main=a['cases'];mainrows=[]
for name in ['baseline_proxy','minimum_change','acoustic_layout']:
    for row in main:
        if row['candidate']==name:
            mainrows.append([name,row['boundary'],f(row['fundamental_Hz'],3),f(row['damped_fundamental_Hz'],3),
                s(row['maximum_energy_ledger_relative']),s(row['maximum_mass_ledger_relative']),
                'PASS' if row['spatial_refinement']['pass'] and row['time_refinement']['pass'] else 'FAIL'])
freqtable=table(['후보','흡입 경계','냉간 비감쇠 f₁ [Hz]','감쇠 f₁ [Hz]','음향 에너지 장부 상대 오차','선형 질량 장부 상대 오차','공간/시간 기준'],mainrows)
maxenergy=max(r['maximum_energy_ledger_relative'] for r in main)
maxmass=max(r['maximum_mass_ledger_relative'] for r in main)
invrows=[]
for r in inventory['candidates']:
    invrows.append([r['candidate'],f(r['network_total_gas_volume_m3']*1000),f(r['saved_CAD_gas_volume_m3']*1000),
                    f(r['CAD_minus_network_gas_volume_relative']*100,4),f(r['uniform_7900kg_m3_metal_mass_proxy_kg'],3)])
invtable=table(['후보','1D 가스 체적 [L]','실제 CAD 가스 체적 [L]','CAD−1D [%]','금속 질량 참고값 [kg]'],invrows)

# Every displayed reference plane is calculated from the saved raw history.
planes=[]
for case in main:
    if case['candidate']!='minimum_change':continue
    iface=load('02_system/results/'+case['history_csv'].replace('.csv','__interfaces.json'))
    raw=np.genfromtxt(ROOT/'02_system/results'/case['history_csv'],delimiter=',',names=True)
    for name,desc in iface['planes'].items():
        pc=desc.get('p_column');qc=desc.get('Q_column')
        if not pc or pc not in raw.dtype.names:continue
        vals=raw[pc];vals=vals[np.isfinite(vals)]
        area=None
        g=p['geometry']['variants']['minimum_change']
        if name=='inlet_mouth':area=math.pi*g['inlet']['inner_radius_m']**2
        elif name=='tail_mouth':area=math.pi*g['tail']['inner_radius_m']**2
        elif name in ['inlet_chamber_junction','tail_chamber_junction']:area=math.pi*g['chamber']['inner_radius_m']**2
        elif V:area=p['valve']['baseline']['count']*p['valve']['baseline']['port_width_m']*p['valve']['baseline']['port_length_m']
        planes.append(dict(candidate='minimum_change',boundary=case['boundary'],plane=name,xyz_m=json.dumps(desc['xyz_m']),
            outward_normal=json.dumps(desc.get('normal_outward',desc.get('normal_from_chamber'))),
            area_m2=area,p_reference_absolute_Pa=101325,T_uniform_prescribed_K=case['temperature_K'],
            p_prime_max_abs_Pa=float(np.max(np.abs(vals))) if len(vals) else None,
            Q_prime_rms_m3_s=float(np.sqrt(np.nanmean(raw[qc]**2))) if qc and qc in raw.dtype.names else None,
            averaging='peakpressure;timeRMSvolume_flow;finitepassive0.12s;notsteadymean',
            measured_mean_mass_flow_kg_s=None,total_pressure=None,total_temperature=None,
            status='calculated_conditional_linear_acoustic',parameters_sha256=SHA))
with (ROOT/'shared/interface_results.csv').open('w',newline='') as out:
    w=csv.DictWriter(out,fieldnames=list(planes[0]));w.writeheader();w.writerows(planes)

cfds=[]
cfdrows=[]
for folder in sorted((ROOT/'03_gas_exchange/cfd/cases').glob('*')):
    if not folder.is_dir():continue
    ex=folder/'exit_codes.json'
    entry=dict(case=folder.name,solver_exit=None,analysis_files=[])
    if ex.exists():entry['solver_exit']=json.loads(ex.read_text())['codes'].get('solver')
    entry['analysis_files']=[str(q.relative_to(ROOT)) for q in folder.glob('*.json') if 'analysis' in q.name or 'summary' in q.name]
    cfds.append(entry)
    if (folder/'results.json').exists():
        cr=json.loads((folder/'results.json').read_text());cm=json.loads((folder/'case_manifest.json').read_text())
        cfdrows.append([folder.name,cr['nCells'],f(cm['dt_s']*1e6,1),entry['solver_exit'],
            f(100*cr['mass_error_relative_gross_throughput'],5),
            f(100*cr['energy_error_relative_gross_total_enthalpy'],5),
            f(100*cr['gauge_energy_error_relative_initial_linear_acoustic_energy'],4)])
cfdtable=table(['냉간 경우','셀 수','dt [µs]','종료 코드','질량 오차/총 절대 수송 [%]','총에너지 오차/총 엔탈피 수송 [%]','음향 규모 에너지 오차/초기 외란 [%]'],cfdrows)
comp=load('02_system/cold_cfd_comparison/comparison_results.json',{'cases':[]})
comprows=[]
for cr in comp['cases']:
    if 'metrics' not in cr:continue
    mm=cr['metrics']
    comprows.append([cr['case'],f(100*mm['chamber_pressure']['relative_L2_against_1D'],3),
        f(100*mm['inlet_signed_mass_flow']['relative_L2_against_1D'],3),
        f(100*mm['tail_signed_mass_flow']['relative_L2_against_1D'],3)])
comptable=table(['같은 냉간 대체 유로','챔버 p′ 이력 차이 [%]','입구 부호 유량 이력 차이 [%]','배기 부호 유량 이력 차이 [%]'],comprows)
dump('08_integration/execution_inventory.json',dict(parameters_sha256=SHA,CFD_cases=cfds,
    main_acoustic_cases=len(main),thermal_rows=t['row_counts'],reacting_CFD_performed=False))

changes=[['원본','표시용 반절개와 개념 관로','원본 파일 보존·별도 내보내기·새 물리/유체/절개 역할 분리'],
 ['접속 내경','원추/직관 사이 불일치','전이부의 시작·끝 내경을 공통 데이터로 일치'],
 ['기준 운전 조건','운전 성능 근거 없음','공통 냉간 외란과 수치 기준만 고정; 실물 운전점 미정'],
 ['해석','모드·왕복 유동 검증 없음','연결 분포 음향계·별도 냉간CFD·열 진단; 원시 입력/결과 보존'],
 ['연료 경로','운전 분사기 성능 미정','중공 서비스 포트+물리 냉간 캡; 실제 연료 공급/분무기 미선정']]
if V:
    changes.extend([['흡입–연소관 축','z180/185mm 불일치','모두 z185mm'],['밸브','카세트 표시 프레임','실제6개12×24mm 개구·리드·클램프·정지점'],
        ['최소 변경 → 음향 후보','배기구x1100mm','배기구x1250mm; 단일 길이 변화 비교']])
else:changes.extend([['곡관','표시용 개념 U관','실제 연속 U형 가스 체적; 두 입구 외향 모두+X'],
    ['최소 변경 → 음향 후보','흡입 직관180mm','흡입 직관300mm; 입구x720→840mm']])
with (ROOT/'08_integration/changes_vs_original.csv').open('w',newline='') as out:
    w=csv.writer(out);w.writerow(['item','before','after']);w.writerows(changes)

gate_rows=[]
for key,entry in gateitems.items():
    if isinstance(entry,str):entry=dict(status=entry)
    reason=entry.get('reason',entry.get('scope',entry.get('evidence','07_verification 원문 참조')))
    if not isinstance(reason,str):reason=json.dumps(reason,ensure_ascii=False)
    gate_rows.append([key,entry.get('status','INSUFFICIENT'),reason.replace('|','/').replace('\n',' ')])
gatetable=table(['독립 게이트','판정','범위·근거'],gate_rows)

if V:
    reed=load('04_valve_structure/results/summary.json');m=reed['modal']['baseline']
    gap=load('08_integration/valve_coupling_gap.json')
    mininv=inventory['candidates'][0]
    special=f'''## 실제 밸브 개구와 리드 응답

![실제 저장 CAD의 리드·클램프·정지점 상세](06_geometry/images/reed_lifted_hardware_detail.png)

위 그림은 좌석판/관벽을 숨긴 지정 들림 상태다. 실제 기체–리드 FSI 계산 결과가 아니다. 닫힌 상태와 전체 좌석/유체 체적은 별도 Blender·GLB에서 확인한다.

좌석은x89.25~90.75mm, 여섯 개구는각12×24mm, 리드는폭14mm·자유길이30mm·두께0.152mm이다. 재료는Alleima7C27Mo2의20°C 문헌값E=210GPa,ρ=7700kg/m³를 참고했다. 구매 로트·고온 피로 허용값을 확보한 것은 아니다. 두께·길이·단일 큰 플래퍼 대안을 별도로 비교했다.

총 좌석 면적은{m['Aseat_total_m2']*1e6:.1f}mm²로 흡입 관면적의{mininv['port_to_inlet_area_ratio']*100:.2f}%다. 3mm 지정 들림에서 모드 형상을 반영한 커튼 면적은 좌석의{m['curtain_to_seat_at_stop']*100:.2f}%에 그친다. 따라서 개구 수나 도면 면적만으로 충분한 유량을 결론 낼 수 없다. 개구 모서리와 상류 원형 보어의 최소 명목 간격은{mininv['port_corner_margin_to_upstream_bore_m']*1000:.4f}mm이며 제작·정렬 공차가 아직 배정되지 않았다.

1차 굽힘 모드의 고유진동수는{m['f1_Hz']:.3f}Hz, 등가질량은 리드당{m['m_kg']*1000:.6f}g, 강성은{m['k_N_m']:.3f}N/m이다. 모드 압력 힘의 유효면적107.212mm²와 실제 잎 형상 적분의 체적 변화 면적164.428mm²는 다르다. 압력 traction을 확인하지 않은 등가 피스톤 면적을 실제 이동 가스 체적으로 대체하면 안 된다. 별도의150Hz·±5kPa 수치 벤치마크는 시간/에너지 장부를 검토하는 입력이다. 이 벤치마크에서3mm/30mm=0.10 변형은 사전 선형 적용 한계0.05를 넘으므로 **FAIL**이다. 수치 적분의 작은 잔차로 이 모델 적용 실패를 덮지 않는다.

주 음향계의 실제 좌석 전후 압력 이력으로 리드를 단방향 구동했다. 상류를 대기압으로 대체하지 않았다. 그러나 리드 유량·움직이는 체적·압력 일이 주 음향계에 피드백되지 않는다. 같은0.12초의 좌석 총 절대 수송은 음향계{gap['network_gross_seat_acoustic_mass_kg']:.6e}kg, 리드 모델{gap['reed_gross_transferred_mass_kg']:.6e}kg이며 비율은{gap['reed_to_network_gross_mass_ratio']:.6e}다. 이는 닫힌 연결 해가 아니다. [유량 불일치 진단](08_integration/valve_coupling_gap.json)은 이 누락을 명시한다.

닫힌 경계는 실제 좌석x90.75mm까지의19.25mm 하류 포켓을 포함하도록 수정했다. 이전에 포켓을 생략한 결과는 주 결과에서 내리고 이력으로 보존했다. 고정 개방/닫힘 스냅샷과 실제 이동 리드 상태는 구별한다. [밸브 상세 보고서](04_valve_structure/report_KO.md), [원시 접촉/유량/일 이력](04_valve_structure/results/), [구조 검토](04_valve_structure/results/structure/summary.json)를 참조한다.
'''
else:
    special='''## 무밸브의 역류·곡관·구조

흡입구와 배기구는 모두 실제 조립축+X를 향한다. 각 개구가 주기 내내 한 방향으로만 흐른다고 가정하지 않는다. 원시 이력은 유입/유출의 부호를 보존하며, 왕복 음향 체적유량을 평균 엔진 질량유량으로 바꾸지 않는다. 곡관을 직선화한CFD는 실제 추력 벡터를 계산할 수 없다.

실제U관 중심선 반경90mm와 전이부를CAD에 남겼지만,1D계와 축대칭CFD에는3D곡률·유동 박리·큰 진폭의 비선형 손실이 없다. 비보정 선형 감쇠 계수0/20/80s⁻¹ 및 입구 방사 조건을 민감도로 다룬다. 이를 실측 곡관 손실이라고 부르지 않는다.

기존 두꺼운 관벽에서 얇은 관 근사의 오차가7.61%로 사전5%기준을 넘었다. 압력 응력에는Lamé 해를 사용한다. 단순 직관의 압력 평형과 열팽창/지지 스프링 검산을 통과해도 용접 노치·곡관 타원화·외압 좌굴·뜨거운 반복 수명은 미확정이다. [구조/열팽창 보고서](04_valve_structure/report_KO.md)를 참조한다.
'''

candidate_reason=('흡입 직관만180→300mm로 바꿔 공명 응답의 변화와 역류 민감도를 분리해서 보기 위해서다. 목표 주파수/연소 이득이 없어 최적 길이라는 결론은 내리지 않았다.' if not V else
                  '배기구 위치만1100→1250mm로 바꿔 리드 구조를 고정한 길이 민감도를 보기 위해서다. 리드와 기체의 양방향 결합 및 연소 응답이 없어 최적 길이라는 결론은 내리지 않았다.')

report=f'''# {ENGINE} C5 통합 설계·검토

**{KO} 펄스제트 / {p['revision']} / 로컬 연구 후보**

최소 변경 후보와 음향 길이 변경 후보를 새로 만들고, 기존 형상을 감사한 뒤 연결 압력파·냉간 유동·구조·열 진단을 실제 실행했다. **자립 연소, 평균 추력,10분 운전,제작 확정은 입증하지 않았다.** 계산 통과·형상 연결·CFD 수치 오차·실험 검증을 별도 판정한다.

현재 입력SHA-256은`{SHA}`다. 계산은SI, 새CAD는m, 도면 치수는mm다. 실제 Git/원본/보존 정보는[시작점 감사](00_audit/BASELINE_FINDINGS_KO.md)에 있다. 결과 확인 후 합격 기준을 완화하지 않았다.

![음향 길이 변경 후보의 표시 절개](06_geometry/images/acoustic_layout_{STATE}_presentation_cutaway.png)

## 무엇을 바꿨는가

원본은 성능을 검증한 유동/음향 설계가 아닌 설명용 배치다. 전이부 내경의 불일치를 맞추고, 실제 금속 고체와 가스 체적을 분리했으며, 표시 절개를 실제 누설구로 사용하지 않는다. 연료 서비스 포트는 열린 중공 경로와 별도 물리 캡을 가진 **냉간 상태**다. 작동 분무기/공급계를 선정했다는 뜻은 아니다.

두 번째 후보를 만든 이유는{candidate_reason} [변경 기록](08_integration/changes_vs_original.csv)과[대안 선택 기록](08_integration/ALTERNATIVES_KO.md)에 근거와 미확정을 남겼다.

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

독립 균일 관 해·밀폐계·행렬 에너지 구조 검사를 먼저 수행했다. 명목 주 과도장의 최대 음향 에너지 장부 상대 오차는{s(maxenergy)}, 선형 질량 장부는{s(maxmass)}였다. 이는 구현된 선형 방정식의 수치 보존 결과다. 화염 전달함수·포화·순추력을 검증하지 않는다. [수식/원시 결과/실패](02_system/README_KO.md), [사전 수치 문턱](02_system/NUMERICAL_GATES_KO.md)을 참조한다.

## 같은 조건에서 본 후보 비교

{freqtable}

이 값은293.15K의 수동 음향 고유진동수다. 실물 점화 후 주파수가 아니다.600/900K 균일 온도, 선형 감쇠, 끝 보정, 방사저항을 각각 민감도로 계산했으며 이 범위는 통계적 신뢰구간이 아니다. `baseline_proxy`는 원본에서 정의하지 않은 부위를 가정으로 채운 수치 대체물이며, 원본 절개 형상이 밀폐/연결됐다는 증거가 아니다.

![실제 계산한 냉간 음향 비교](02_system/results/acoustic_comparison.png)

{invtable}

금속 질량은실제CAD union체적에가정 밀도7900kg/m³를 곱한 참고값이다. 재료 구매·체결/지지·배관·연료·카트의 총질량이 아니며 역사적30kg/예산 합격을 판단하지 않는다. CAD와1D 체적 차이는 삭제/은폐하지 않았다. [형상–해석 연결 대장](08_integration/interface_inventory.json)에는 곡관 직선화, 포트 등가화, 서비스 dead-leg 등 차이가 있다.

{special}

## 연료·열방출 위상·금속 온도

실제 연료의 종류·점도·분사기 유량–차압 곡선·SMD/Dv90·분사각은미정이다. 6/3mm 서비스관의 위치 형상은 분무 성능 근거가 아니다. 냉간 캡을 장착한 상태에선 작동 연료를 공급하지 않는다. 작동 공급계는 실제 분무기/역류/열 차단 조건을 확정한 뒤 별도 모델로 바꿔야 한다.

화학 출력1/5/10kW, LHV42/43/44MJ/kg, 연소분율·외부 열 비율의 조건부 수지를 계산했다.243개 화학 시나리오의 최대 잔차는{t['chemical_max_abs_residual_W']:.3g}W다. 별도 가스 온도/대류/복사 조건의729개 벽 시나리오에서 금속 내면 온도는{t['scenario_min_inner_metal_K']:.1f}~{t['scenario_max_inner_metal_K']:.1f}K였다. 이 범위는 예측 운전 온도가 아니다. 벽 열유속 방정식의 최대 잔차는{s(t['wall_max_abs_residual_W_m2'])}W/m²였다.

화학 출력과 벽 열손실을 함께 맞추는6,561개 조건부 조합 중{t['thermal_source_budget_negative_remaining_rows']:,}개는 지정 가정에서 남는 현열 예산이 음수여서 에너지적으로 양립하지 않는다. 이를 잘라내거나 원하는 운전점을 선택하지 않았다. 뜨거운 유입/저장열/다른 열원이 없다는 명시적 screen이므로 반응/가열 유동의 닫힌 해는 아니다.

열 진단의ρ=8000kg/m³ 등 상수 물성은 공통 입력의 가정이다. 구조 검토의304L 문헌ρ=7900kg/m³와 온도별E/열팽창 값은 별도 참고 조건이며, 같은 측정 온도장으로 닫힌 열응력 해를 구한 것이 아니다. 실제 재료를 확정하면 온도 의존 물성과 가스/금속 열수지를 통일해 다시 연결해야 한다.

지연·D² 증발·벌크 체류시간은 가정 민감도다. 왕복 음향Q를 입자 체류시간으로 환산하지 않는다. 외부 강제10W 열방출 변동은 부호가 바뀌는 소신호이며 평균 화학 출력/연료 유량이 아니다. 실제A중점 이력에서D가 독립 식으로Rayleigh 일을 다시 적분했다. 양의Rayleigh 일만으로 자기여진을 증명할 수 없다. 엔트로피 모드와 평균 열화학 유동이 빠져 있다. [열·연료 상세 보고서](05_combustion_thermal/report_KO.md), [입력 출처](05_combustion_thermal/INPUT_PROVENANCE_KO.md)를 참조한다.

![중공 서비스 경로와 냉간 캡](06_geometry/images/fuel_path_and_cold_cap.png)

## 실제 실행한 냉간CFD와 오차 범위

OpenFOAM v1912 `rhoPimpleFoam`으로3격자와중간격자 절반 시간간격, 엔진당4건을 실행했다.5°축대칭 wedge, 이상기체,laminar,slip 단열벽, 두 개구의 대기 정압 및 양방향 속도/유입 온도 조건이다. 입력 유량을 별도로 고정하지 않았다. 회전 영역·분무·반응·고온 금속 해석은없다. 따라서y+벽 처리는적용하지 않으며,no-slip 점성 경계층을 해석했다고 표현하지 않는다.

무밸브의 실제U곡률과 밸브식의 실제6개구/움직이는 리드는대체된다.1D와 비교할 때는주 후보 대신별도의 같은 대체 유로,전체 경로Gaussian,방사/끝 관성/선형 손실0인 계산을 사용한다. 같은 그림이라는 이유로 원본CAD 전체를CFD로 검증했다고 부르지 않는다. [형상·경계·모델의 정확한 차이](03_gas_exchange/README_KO.md), [실제실행 계획](03_gas_exchange/run_plan_predeclared.json), [원시 격자/필드/로그](03_gas_exchange/cfd/cases/)가 있다.

절대 총에너지의 큰 평형값에 비해 외란 에너지가 작으므로, 전체 에너지 잔차와 음향 규모 에너지 잔차를 별도로 평가한다.독립F의 사전1%기준을 넘는 음향 장부는 **FAIL**로 남긴다. 격자/시간 오차·모델 차이·실험 일치를 구별한다. 실행 종료0,작은 잔차,격자 독립성,실험 일치는서로 다른 상태다. 조건을 만족하지 않는GCI나 외삽으로 정확도를 주장하지 않는다.

{cfdtable}

위 오차의 분모를 서로 바꿔 읽지 않는다. 음향 규모 장부는 평균 상태를 제거해 큰 상수의 상쇄 오차를 줄인 식으로 재계산했다. 이전 상쇄 오차와 예비 실패도 보존했다. 모든 경우의 저장 원시 필드는401시점이며 실제 최종 시각은20ms다.

{comptable}

이력 차이는0~20ms에서 `||CFD−1D||₂/||1D||₂`다. 진폭을 맞추거나 시간을 이동하지 않았다. CFD 에너지 기준 실패와1D/축대칭 모델 차이가 있으므로 일치/검증으로 부르지 않는다. [같은 경계 비교의 원시 이력·정의·해시](02_system/COLD_1D_CFD_COMPARISON_KO.md)에 전체 기록이 있다.

## 독립 검토와 품질 게이트

[사전 수용기준](07_verification/ACCEPTANCE_KO.md)은 주 결과 확인 전 선언했다. F는별도 원시 필드 parser·고유값/모달 식·벽 온도 root·저장Blender/GLB좌표와실제삼각형 단면으로 다시 계산했다. 같은 이상기체/선형/열전달 가정을 공유하는 검산이 실험 검증을 대신하지 않는다.

{gatetable}

세부 판정과 원시 검산은[독립 보고서](07_verification/report_KO.md), [게이트JSON](07_verification/gate_results.json)에 있다. 주 수치 장부가PASS여도양방향FSI·반응·고온 수명·실물 추력은근거 부족 상태를 유지한다. 각 실패의 후속 영향과 다음 확보 방법은[미해결/시험 계획](08_integration/UNRESOLVED_AND_TESTS_KO.md)에 연결했다.

## 모델·도면·웹 표시 자료를 여는 순서

1. [3D 로컬 뷰어](06_geometry/viewer/dist/index.html): 저장 원본/최소 변경/음향 길이 후보, 전체 금속/절개/가스 체적, 리드 상태와 GLB 다운로드를 제공한다. Three.js와 모든 모델을 로컬 HTML에 포함했다. 관리 브라우저가 file://를 제한하면 README의 로컬 HTTP 명령을 사용한다.
2. [대표 전체 물리 Blender](06_geometry/candidate/acoustic_layout/acoustic_layout_{STATE}_physical_full360.blend): 실제 전체 둘레 고체. 리드 들림은 지정 스냅샷이며 FSI 결과가 아니다.
3. [표시 절개 Blender](06_geometry/candidate/acoustic_layout/acoustic_layout_{STATE}_presentation_cutaway.blend), [가스 영역 Blender](06_geometry/candidate/acoustic_layout/acoustic_layout_{STATE}_fluid_full360.blend): 역할을 혼동하지 않는다. 가스 개구 끝의 계산상 마감면은 물리 벽이 아니다.
4. [치수/단면](06_geometry/images/dimensions_and_sections.png), [실제 저장 삼각형 단면](06_geometry/images/actual_mesh_sections.png), [공기 이동 개념도](06_geometry/images/gas_phase_assumed_arrows.png), [분해도](06_geometry/images/acoustic_layout_{STATE}_exploded_display.png). 공기 화살표는 CFD 유선이 아니다.

각 저장 Blender를 새 프로세스에서 다시 열고 양의 체적·메시·역할·단위·치수를 확인했다. 물리 금속과 가스 교차·연결성은 전체 형상에서 검사하고, 표시 절개가 가스 경계에 혼입되지 않게 분리했다. 수정된 공통 파라미터로 별도의 +10mm 후보를 실제 재생성한 검사와 GLB 대조는 [형상 보고서](06_geometry/README_KO.md)에 있다.

![가스영역을전체물리형상에서검사](06_geometry/images/actual_mesh_sections.png)

## 재현·버전·보존

```bash
cd {ROOT}
python reproduce.py --mode check
python reproduce.py --mode numerics --out /tmp/{ENGINE.lower()}-p5-fresh
# 형상 재생성/CFD의 정확한 명령과 의존성은 각 부품 README 참조
```

수치 재현은 패키지 밖의 새 폴더에 원시 결과를 쓴다. 형상 생성 코드와 의존 버전, 실제 CFD 입력/실행 로그/실패 사례를 보존했다. 총괄이 별도 프로세스에서 실행한 재현 기록은 [재현 요약](08_integration/reproduction_check/reproduction_summary.json), 실제 로컬 브라우저/PDF 검사는 [릴리스 일관성 검사](08_integration/release_consistency.json)에 있다.

`SHA256SUMS`는 의존성 설치 폴더 node_modules/캐시/자동 백업을 제외한 산출물 해시다. 파일 버전은 [version.json](08_integration/version.json)에 있다. 최초 3,204개 기존 파일과 Git HEAD를 마지막에 다시 검사하며 [보존 감사](00_audit/final_preservation_audit.json)에 결과를 남긴다. 문헌의 범위와 원문 구간은 [근거 목록](08_integration/EVIDENCE_INDEX_KO.md)에서 추적한다.

## 다음으로 확보할 입력과 시험

현재 후보를 완성된 작동 엔진의 제작 도면으로 부르지 않는다. 우선 냉간 압력파·양방향 유량·리드 응답/누설·재료/지지 조건을 실측해 모델을 보정하고, 기체–리드의 양방향 질량/체적/압력 일 수지와 가열 응답을 연결해야 한다. 연료/분무기와 반응/열전달의 근거를 확보한 뒤 실제 압력–열방출 위상·금속 온도·순추력/연료 소모를 측정한다. 현재 없는 운전점이나600초 수명을 수치 외란 결과로 대체하지 않는다.
'''
# Improve Korean typography in boilerplate while preserving paths/units and numerical data.
(ROOT/'DESIGN_REVIEW_KO.md').write_text(report)

readme=f'''# {ENGINE} C5 통합 펄스제트 검토

{KO}의 **최소 변경 후보와 음향 길이 변경 후보**, 실제 수치 해석, 독립 검토를 로컬 자료로 구성했다. 이 자료의 상태는 **조건부 연구 후보**다. 평균 추력·자립 연소·10분 운전·고온 수명·제작 확정은 입증하지 않았다. 실패/근거 부족은 보고서에 유지했다.

## 먼저 열기

- [한국어 통합 보고서PDF](DESIGN_REVIEW_KO.pdf) / [HTML](DESIGN_REVIEW_KO.html) / [Markdown](DESIGN_REVIEW_KO.md)
- [3D 뷰어](06_geometry/viewer/dist/index.html): 원본·최소 변경·음향 길이,전체 금속/절개/가스 영역,GLB저장
- [대표 전체Blender](06_geometry/candidate/acoustic_layout/acoustic_layout_{STATE}_physical_full360.blend) / [표시절개Blender](06_geometry/candidate/acoustic_layout/acoustic_layout_{STATE}_presentation_cutaway.blend)
- [치수/단면PNG](06_geometry/images/dimensions_and_sections.png) / [실제메시단면](06_geometry/images/actual_mesh_sections.png) / [분해도](06_geometry/images/acoustic_layout_{STATE}_exploded_display.png)

![후보치수와단면](06_geometry/images/dimensions_and_sections.png)

## 읽는순서

1. [직접감사](00_audit/BASELINE_FINDINGS_KO.md), [요구·가정·미정](01_requirements/REQUIREMENTS_KO.md)
2. [공통입력](shared/parameters.json), [단위/정의](shared/SCHEMA_KO.md), [공통측정면집계](shared/interface_results.csv)
3. [연결음향](02_system/report_KO.md), [기체교환/CFD](03_gas_exchange/README_KO.md), [밸브/구조](04_valve_structure/report_KO.md), [연료/열](05_combustion_thermal/report_KO.md)
4. [모델생성/검사](06_geometry/README_KO.md), [독립검토](07_verification/report_KO.md)
5. [대안](08_integration/ALTERNATIVES_KO.md), [미해결/다음측정](08_integration/UNRESOLVED_AND_TESTS_KO.md), [원문근거](08_integration/EVIDENCE_INDEX_KO.md)

과거30kg·15m/s·600초·50만원은현재합격요구로재확정하지않았다.공통냉간외란100Pa와강제열10W는운전압력/화학출력이아니다.단방향리드응답과압력파모델의유량불일치를숨기지않았고,CFD의전체에너지잔차와음향규모잔차를구별한다.

```bash
cd {ROOT}
python reproduce.py --mode check
python reproduce.py --mode numerics --out /tmp/{ENGINE.lower()}-p5-fresh
python -m http.server 8768 --bind 127.0.0.1 --directory 06_geometry/viewer/dist
#브라우저: http://127.0.0.1:8768/index.html
```

형상/CFD재현은해당README의실제명령을사용한다.뷰어는최초로컬HTML을연뒤외부연결없이동작한다.관리형브라우저의file://제한시위로컬서버를사용한다.

리비전`{p['revision']}` / 입력SHA-256`{SHA}`. [팀/소유권](08_integration/TEAM_KO.md), [버전](08_integration/version.json), [보존검사](00_audit/final_preservation_audit.json), [SHA256SUMS](SHA256SUMS). 기존C1~C4/Turbojet와다른작업자의파일을보존하며Gitcommit/push를하지않았다.
'''
(ROOT/'README_KO.md').write_text(readme)
(ROOT/'README.md').write_text('# '+ENGINE+' C5 Integrated Pulsejet\n\nSee [한국어 읽기 순서](README_KO.md). This is a conditional research review, not a released working engine/fabrication drawing.\n')
dump('08_integration/gate_results.json',dict(shared_sha256=SHA,source='07_verification/gate_results.json',gates=gateitems,
    semantics='Package completion is distinct from scientific acceptance; independent FAIL/INSUFFICIENT remain.'))
codehash={str(q.relative_to(ROOT)):hashlib.sha256(q.read_bytes()).hexdigest()
          for q in ROOT.rglob('*.py') if not any(x in q.parts for x in ['node_modules','__pycache__','failed_runs','failed_states','failed_attempts','prior_runs','historicalR1_closed_chamberfront'])}
dump('08_integration/version.json',dict(revision=p['revision'],engine=ENGINE,shared_sha256=SHA,
    generated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),git_HEAD=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
    baseline=p['baseline'],primary_python_code_sha256=codehash,local_only=True,scientific_acceptance=gateitems,
    report_inputs_sha256={str(q.relative_to(ROOT)):hashlib.sha256(q.read_bytes()).hexdigest() for q in
      [P,ROOT/'02_system/results/results.json',ROOT/'02_system/cold_cfd_comparison/comparison_results.json',
       ROOT/'05_combustion_thermal/results/summary.json',ROOT/'06_geometry/manifest.json',ROOT/'07_verification/gate_results.json',
       ROOT/'08_integration/interface_inventory.json']+list((ROOT/'03_gas_exchange/cfd/cases').glob('*/results.json'))+
      ([ROOT/'04_valve_structure/results/summary.json',ROOT/'08_integration/valve_coupling_gap.json'] if V else [])}))
print(json.dumps(dict(engine=ENGINE,revision=p['revision'],acoustic_cases=len(main),maximum_energy_residual=maxenergy,CFD_solver_exits=cfds),ensure_ascii=False))
