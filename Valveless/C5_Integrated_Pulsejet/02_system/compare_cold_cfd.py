#!/usr/bin/env python3
"""Read-only matched cold 1D/CFD history comparison, not a validation claim.

Only A's zero-loss/end/radiation full-path-Gaussian auxiliary is compared.
The main physical port-bank/curved engine models are never used as a surrogate
for B's straightened fixed-open CFD. No amplitude normalization, time shift,
frequency fit, added circle factor, or acceptance threshold is applied.
"""
from __future__ import annotations
import argparse,csv,hashlib,io,json,math,sys,time
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

EXPECTED=('coarse','medium','fine','medium_half_dt')
SIGNALS={
    'chamber_pressure':('chamber_volumeavg_p_prime_Pa','pch_mean_gauge_Pa','Pa'),
    'inlet_signed_mass_flow':('inlet_mouth_mass_prime_kg_s','inlet_net_out_kg_s','kg/s'),
    'tail_signed_mass_flow':('tail_mouth_mass_prime_kg_s','outlet_net_out_kg_s','kg/s')}

def sha_bytes(data):return hashlib.sha256(data).hexdigest()
def file_sha(path):return sha_bytes(Path(path).read_bytes())
def load_json(path):
    data=Path(path).read_bytes();return json.loads(data),sha_bytes(data)
def load_csv(path):
    data=Path(path).read_bytes();return np.genfromtxt(io.BytesIO(data),delimiter=',',names=True),sha_bytes(data)
def write_json(path,obj):
    def scalar(value):
        if isinstance(value,np.generic):return value.item()
        raise TypeError(type(value).__name__)
    Path(path).write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False,default=scalar)+'\n',encoding='utf-8')
def write_csv(path,rows):
    if not rows:return
    with Path(path).open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def table(headers,rows):
    return '| '+' | '.join(headers)+' |\n|'+'|'.join(['---']*len(headers))+'|\n'+'\n'.join('| '+' | '.join(str(v) for v in row)+' |' for row in rows)+'\n'
def fmt(v,percent=False):return '—' if v is None else f'{(100*v if percent else v):.6g}'+('%' if percent else '')

def metrics(a,b,t):
    """All relative metrics have the unshifted 1D auxiliary as denominator."""
    length=float(t[-1]-t[0]);aa=float(np.trapezoid(a*a,t));bb=float(np.trapezoid(b*b,t))
    dd=float(np.trapezoid((b-a)**2,t));ra=math.sqrt(aa/length);rb=math.sqrt(bb/length)
    return {'relative_L2_against_1D':math.sqrt(dd/aa) if aa>0 else None,
            'difference_RMS':math.sqrt(dd/length),'oneD_RMS':ra,'CFD_RMS':rb,
            'relative_RMS_change_CFD_over_1D_minus_one':rb/ra-1 if ra>0 else None,
            'maximum_absolute_difference':float(np.max(np.abs(b-a))),
            'oneD_initial':float(a[0]),'CFD_initial':float(b[0]),
            'oneD_time_integral':float(np.trapezoid(a,t)),'CFD_time_integral':float(np.trapezoid(b,t)),
            'time_integral_difference':float(np.trapezoid(b-a,t))}

def f_state(case,freplay):
    found=next((x for x in freplay.get('cases',[]) if x.get('case')==case),None)
    if not found:return {'gauge_acoustic_scale_gate':'PENDING','arithmetic_gate':'PENDING','source':'F case not yet available'}
    def label(key):return 'PENDING' if key not in found else 'PASS' if found[key] else 'FAIL'
    return {'gauge_acoustic_scale_gate':label('gauge_acoustic_scale_pass'),
            'arithmetic_gate':label('arithmetic_pass'),'shared_hash_match':found.get('shared_hash_match'),
            'independent_gauge_energy_relative':found.get('independent',{}).get('gauge_energy_error_relative_initial_linear_acoustic_energy'),
            'source':'07_verification/cfd_replay.json, direct F status; no new gate imposed by this comparison'}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--parameters',required=True)
    ap.add_argument('--cases-root');ap.add_argument('--out');ap.add_argument('--require-complete',action='store_true')
    args=ap.parse_args();home=Path(__file__).resolve().parent
    parameters=Path(args.parameters).resolve();root,input_hash=load_json(parameters)
    casesroot=Path(args.cases_root).resolve() if args.cases_root else home.parent/'03_gas_exchange/cfd/cases'
    out=Path(args.out).resolve() if args.out else home/'cold_cfd_comparison';out.mkdir(parents=True,exist_ok=True)
    ar=home/'results';main,main_sha=load_json(ar/'results.json');am,am_sha=load_json(ar/'run_manifest.json')
    assert main['input_sha256']==input_hash==am['parameters_sha256'],'A input hash mismatch'
    assert am['status']=='COMPLETED','A auxiliary producer not completed'
    assert am['solver_sha256']==file_sha(home/'acoustic_network.py'),'A executed code hash mismatch'
    cold=root['cold_cfd'];expected_end=cold['end_time_s'];cache={};afiles={}
    for key,suffix in [('base',''),('half_dt','_dt_fine')]:
        path=ar/f'minimum_change__fixed_open__ambient_mouth_CFD_comparator{suffix}.csv'
        hist,hh=load_csv(path);npz=path.with_suffix('.npz')
        with np.load(npz) as raw:
            assert float(np.max(np.abs(raw['R_Pa_s_m3'])))==0.,'A auxiliary must have zero loss/radiation'
            Vtarget=sum(math.pi*s['length_m']*(s['diameter_start_m']**2+s['diameter_start_m']*s['diameter_end_m']+s['diameter_end_m']**2)/12 for branch in cold['equivalent_network'].values() for s in branch)
            rho=cold['ambient_static_p_Pa']/(cold['R_J_kgK']*cold['ambient_static_T_K'])
            c2=cold['gamma']*cold['R_J_kgK']*cold['ambient_static_T_K']
            Vactual=float(np.sum(raw['C_m3_Pa'])*rho*c2)
            assert abs(Vactual/Vtarget-1)<1e-12,'A auxiliary fluid volume differs from frozen equivalent network'
        cache[key]=hist;afiles[key]={'history_path':str(path),'history_sha256':hh,
            'state_sha256':file_sha(npz),'fluid_volume_m3':Vactual,'zero_resistance_checked':True,
            'integration_dt_s':cold['numerical']['dt_s'] if key=='base' else cold['numerical']['time_refined_dt_s']}
    fp=home.parent/'07_verification/cfd_replay.json'
    try:freplay,fhash=load_json(fp)
    except (FileNotFoundError,json.JSONDecodeError):freplay={};fhash=None
    rows=[];records=[];traces={};bhashes={}
    for name in EXPECTED:
        row={'case':name,'status':'PENDING_CFD_COMPLETION','scope_match':None,'CFD_cells':None,
             'CFD_dt_s':None,'chamber_pressure_relative_L2_against_1D':None,
             'chamber_pressure_difference_RMS_Pa':None,'chamber_pressure_CFD_over_1D_RMS_change':None,
             'inlet_mass_flow_relative_L2_against_1D':None,'inlet_mass_flow_difference_RMS_kg_s':None,
             'tail_mass_flow_relative_L2_against_1D':None,'tail_mass_flow_difference_RMS_kg_s':None,
             'F_acoustic_energy_gate':'PENDING','F_arithmetic_gate':'PENDING',
             'B_reported_gauge_energy_relative':None,'elapsed_history_s':None}
        casedir=casesroot/name;rec={'case':name,'status':row['status']}
        try:
            cm,cmh=load_json(casedir/'case_manifest.json');br,brh=load_json(casedir/'results.json');bh,bhh=load_csv(casedir/'history.csv')
        except (FileNotFoundError,json.JSONDecodeError,ValueError) as exc:
            rec['pending_reason']=type(exc).__name__+': '+str(exc);records.append(rec);rows.append(row);continue
        t=np.atleast_1d(bh['t_s'])
        if br.get('exitcode')!=0 or abs(br.get('final_s',-1)-expected_end)>1e-12 or len(t)<2 or abs(t[-1]-expected_end)>1e-12:
            rec['pending_reason']='CFD summary/history has not reached completed frozen window';records.append(rec);rows.append(row);continue
        assert np.all(np.diff(t)>0),'B history time must increase strictly'
        factor=2*math.pi/math.sin(math.radians(cm['wedge_degrees']))
        frozen_ok=cm.get('shared_source',{}).get('sha256')==input_hash and cm['shared_source'].get('frozen_cold_cfd')==cold
        scope={
          'same_frozen_input_hash_and_cold_block':frozen_ok,
          'same_station_geometry':cm['case_physical']['stations_m']==cold['stations_m'],
          'same_pulse_amplitude_and_width_and_full_support':cm['pulse']==cold['initial_pulse'],
          'same_chamber_center':cm['case_physical']['chamber_center_m']==cold['chamber_center_m'],
          'same_ambient_p_T_R_gamma':all(cm['environment'][a]==cold[b] for a,b in [('pressure_Pa','ambient_static_p_Pa'),('temperature_K','ambient_static_T_K'),('R_J_kgK','R_J_kgK'),('gamma','gamma')]),
          'B_full_circle_factor_correct':abs(cm['full_circle_factor']/factor-1)<1e-12,
          'B_slip_adiabatic_and_fixed_open_model':cm['wall']=='slip adiabatic' and 'ambient static p' in cm['boundary'],
          'window_0_to_frozen_end':abs(t[0])<1e-15 and abs(t[-1]-expected_end)<1e-12}
        key='half_dt' if name=='medium_half_dt' else 'base';ah=cache[key]
        scope['same_time_step']=abs(cm['dt_s']-afiles[key]['integration_dt_s'])<1e-15
        scope['no_A_extrapolation']=t[0]>=ah['time_s'][0] and t[-1]<=ah['time_s'][-1]
        scope={k:bool(v) for k,v in scope.items()}
        rec.update(scope_checks=scope,CFD_results=br,CFD_manifest_sha256=cmh,CFD_history_sha256=bhh,CFD_results_sha256=brh,
                   A_reference=afiles[key],F=f_state(name,freplay))
        row.update(scope_match=all(scope.values()),CFD_cells=br['nCells'],CFD_dt_s=cm['dt_s'],
                   F_acoustic_energy_gate=rec['F']['gauge_acoustic_scale_gate'],F_arithmetic_gate=rec['F']['arithmetic_gate'],
                   B_reported_gauge_energy_relative=br['gauge_energy_error_relative_initial_linear_acoustic_energy'],elapsed_history_s=float(t[-1]-t[0]))
        if not all(scope.values()):
            row['status']=rec['status']='NOT_COMPARED_SCOPE_MISMATCH';records.append(rec);rows.append(row);continue
        trace={'time_s':t};ms={}
        for label,(an,bn,unit) in SIGNALS.items():
            aa=np.interp(t,ah['time_s'],ah[an]);bb=bh[bn]
            if not(np.isfinite(aa).all() and np.isfinite(bb).all()):raise ValueError('Nonfinite matched history')
            ms[label]={'unit':unit,**metrics(aa,bb,t)}
            trace[label+'_oneD']=aa;trace[label+'_CFD']=bb;trace[label+'_CFD_minus_oneD']=bb-aa
        rec['metrics']=ms;traces[name]=trace
        gg=rec['F']['gauge_acoustic_scale_gate']
        status=('COMPUTED_DIFFERENCE_CFD_ENERGY_GATE_FAIL' if gg=='FAIL' else
                'COMPUTED_DIFFERENCE_INDEPENDENT_GATE_PENDING' if gg=='PENDING' else 'COMPUTED_MODEL_DIFFERENCE_ONLY')
        row.update(status=status,chamber_pressure_relative_L2_against_1D=ms['chamber_pressure']['relative_L2_against_1D'],
            chamber_pressure_difference_RMS_Pa=ms['chamber_pressure']['difference_RMS'],
            chamber_pressure_CFD_over_1D_RMS_change=ms['chamber_pressure']['relative_RMS_change_CFD_over_1D_minus_one'],
            inlet_mass_flow_relative_L2_against_1D=ms['inlet_signed_mass_flow']['relative_L2_against_1D'],
            inlet_mass_flow_difference_RMS_kg_s=ms['inlet_signed_mass_flow']['difference_RMS'],
            tail_mass_flow_relative_L2_against_1D=ms['tail_signed_mass_flow']['relative_L2_against_1D'],
            tail_mass_flow_difference_RMS_kg_s=ms['tail_signed_mass_flow']['difference_RMS'])
        rec['status']=status;records.append(rec);rows.append(row)
        fields=list(trace)
        write_csv(out/f'{name}__matched_history.csv',[{k:float(trace[k][i]) for k in fields} for i in range(len(t))])
        bhashes[name]={'manifest':cmh,'history':bhh,'results':brh}
    result={'parameters_sha256':input_hash,'comparison_code_sha256':file_sha(__file__),
       'A_main_solver_sha256':am['solver_sha256'],'A_results_sha256':main_sha,'A_manifest_sha256':am_sha,
       'F_replay_sha256':fhash,'CFD_input_hashes':bhashes,'comparison_UTC_epoch':time.time(),
       'complete_case_count':len(traces),'expected_cases':list(EXPECTED),'cases':records,
       'physical_model_validation_claim':False,'self_running_or_thrust_claim':False,
       'scope':'Matched cold straightened fixed-open auxiliary, not main physical valveless U or valved port bank/reed',
       'relative_L2_definition':'sqrt(integral((CFD-1D)^2 dt)/integral(1D^2 dt)), no time shift/amplitude fit; trapezoid over saved CFD times',
       'mass_flow_definition':'B history already full-circle corrected by 2pi/sin5deg; outward-positive net face sum, no extra factor. A rho0Q acoustic signed volume flow converted to kg/s; no mean transport claim',
       'pressure_definition':'whole constant-radius cylinder chamber volume average gauge pressure, no center probe substitution',
       'remaining_model_gaps':['quasi-1D A versus axisymmetric B transverse motion and area-change field',
          'A inviscid/passive versus B finite viscosity and heat conduction with slip/adiabatic walls',
          'linear fixed-reference density A flux rho0Q versus nonlinear B phi=rho U dot Sf',
          'different finite-volume spatial discretization and time integrator',
          'neither model includes radiation, true U curvature, reeds/six-port bank, combustion or operating thrust'],
       'no_frequency_fit':'20ms window and50us CFD saved samples; no precise mode frequency or phase inferred'}
    write_json(out/'comparison_results.json',result);write_csv(out/'comparison_summary.csv',rows)
    plot(rows,traces,out,root['engine_kind'],cache['base'])
    report(rows,result,out,home,root)
    print(json.dumps({'engine':root['engine_kind'],'completed_comparisons':len(traces),'expected':len(EXPECTED),
                      'report':str(home/'COLD_1D_CFD_COMPARISON_KO.md')}))
    if args.require_complete and len(traces)!=len(EXPECTED):raise SystemExit(2)

def plot(rows,traces,out,engine,abase):
    fig,axes=plt.subplots(3,1,figsize=(11,9),layout='constrained')
    acol=['chamber_volumeavg_p_prime_Pa','inlet_mouth_mass_prime_kg_s','tail_mouth_mass_prime_kg_s']
    labels=["Chamber volume-average p' [Pa]",'Inlet outward net mass flow [g/s]','Tail outward net mass flow [g/s]']
    for ax,(name,unused),ac,lab in zip(axes,SIGNALS.items(),acol,labels):
        fac=1 if name=='chamber_pressure' else 1000
        ax.plot(abase['time_s']*1000,abase[ac]*fac,color='black',lw=1.7,label='A auxiliary 1D, dt2us')
        for case,tr in traces.items():ax.plot(tr['time_s']*1000,tr[name+'_CFD']*fac,lw=.85,label='B '+case)
        ax.set(xlabel='Time [ms]',ylabel=lab,xlim=(0,20));ax.grid(alpha=.2);ax.legend(ncols=2,fontsize=8)
    fig.suptitle(engine+' / matched cold auxiliary; differences only, no validation')
    fig.savefig(out/'matched_histories.png',dpi=160);fig.savefig(out/'matched_histories.svg');plt.close(fig)

def report(rows,result,out,home,root):
    headers=['CFD 경우','챔버 p′ 상대 L2','챔버 차이 RMS Pa','흡입 ṁ′ 상대 L2','꼬리 ṁ′ 상대 L2','F 음향규모 에너지','상태']
    statuslabels={'PENDING_CFD_COMPLETION':'CFD 완료 대기','NOT_COMPARED_SCOPE_MISMATCH':'경계 불일치·비교 안 함',
        'COMPUTED_DIFFERENCE_CFD_ENERGY_GATE_FAIL':'계산됨·F 에너지 FAIL',
        'COMPUTED_DIFFERENCE_INDEPENDENT_GATE_PENDING':'계산됨·F 검산 대기','COMPUTED_MODEL_DIFFERENCE_ONLY':'모델 차이만 계산됨'}
    tab=table(headers,[[r['case'],fmt(r['chamber_pressure_relative_L2_against_1D'],True),fmt(r['chamber_pressure_difference_RMS_Pa']),fmt(r['inlet_mass_flow_relative_L2_against_1D'],True),fmt(r['tail_mass_flow_relative_L2_against_1D'],True),r['F_acoustic_energy_gate'],statuslabels[r['status']]] for r in rows])
    rms=table(['경우','p′ RMS CFD/1D−1','흡입 차이 RMS kg/s','꼬리 차이 RMS kg/s','B 음향규모 에너지 잔차'],[[r['case'],fmt(r['chamber_pressure_CFD_over_1D_RMS_change'],True),fmt(r['inlet_mass_flow_difference_RMS_kg_s']),fmt(r['tail_mass_flow_difference_RMS_kg_s']),fmt(r['B_reported_gauge_energy_relative'],True)] for r in rows])
    engine='Valveless' if root['engine_kind']=='valveless' else 'Valved'
    bounds=[x[0] for x in root['cold_cfd']['stations_m'] if x[1]==max(y[1] for y in root['cold_cfd']['stations_m'])]
    text=f'''# 동일 냉간 보조 경계의 1D–CFD 이력 차이

현재 완료된 비교 **{result['complete_case_count']}/4건**. 이 표는 두 계산의 차이를 정량화하며 실험 검증·통합 엔진 검증을 뜻하지 않는다. `F 음향규모 에너지=FAIL`인 CFD는 파형이 비슷해도 검증된 수렴 해로 승인하지 않는다. PENDING은 아직 결과/독립 검산이 준비되지 않았다는 뜻이다. 기존 문턱을 바꾸거나 이 비교에 새 합격 문턱을 만들지 않았다.

공통 입력 `{result['parameters_sha256']}`, 비교 코드 `{result['comparison_code_sha256']}`. 주 A solver/명목 결과는 수정하지 않고 [compare_cold_cfd.py](compare_cold_cfd.py)가 완료된 B 원시 이력만 읽었다. 원시 비교 자료와 입력 파일 해시는 [comparison_results.json](cold_cfd_comparison/comparison_results.json), [표 CSV](cold_cfd_comparison/comparison_summary.csv)에 있다.

{tab}

{rms}

![일치시킨 보조 경계의 실제 압력과 signed mass flow](cold_cfd_comparison/matched_histories.png)

A는 `root.cold_cfd.equivalent_network`의 zero end correction, zero radiation, zero momentum decay 보조 경우다. 주 모델의 방사·감쇠·밸브 포트·물리 U 굽힘 결과를 가져오지 않았다. Gaussian 최고100Pa, σ=.05m를 **챔버 밖을 포함한 전체 펴진 관 경로**에 넣고 Q′=0으로 시작한다. B와 같은 대기 정압 개방·냉간 이상기체·20ms다. CFD 2µs 경우는 A 2µs 이력, `medium_half_dt`는 A 1µs 이력과 비교한다.

챔버 압력은 펴진 좌표 s={min(bounds):.8g}–{max(bounds):.8g}m의 전체 일정 반지름 원통 체적 평균 p′다. B의 중심점 probe를 체적 평균 대신 사용하지 않는다. A는 같은 원통 챔버 셀을 체적 가중 평균한다. 서로 다른 셀 배치에서 초기 평균의 작은 차이가 남더라도 이를 맞추기 위해 진폭을 조정하지 않는다.

B의 `inlet_net_out_kg_s`, `outlet_net_out_kg_s`는 각 입구의 외향 법선에 대한 **signed net face sum**이다. B 이력에는 이미 planar 5° wedge의 원형 등가 계수 `2π/sin(5°)={2*math.pi/math.sin(math.radians(5)):.12g}`가 적용돼 있다. 여기서 다시 곱하지 않는다. 체적 평균 압력에는 이 계수가 상쇄된다. B의 흡입구 외향은 −s, 꼬리는 +s며 A도 챔버에서 각 입구로 나갈 때 양수이므로 추가 부호 반전이 없다. 무밸브 실제 모델의 두 입구가 +X를 향하는 사실과 펴진 경로의 ±s 표기를 혼동하지 않는다.

상대 L2는 `sqrt(∫(CFD−1D)²dt / ∫1D²dt)`이고 RMS 차이는 `sqrt(∫(CFD−1D)²dt / .02s)`다. 모든 상대값의 분모는 명시적으로 1D 보조 이력이다. 저장된 CFD 시각(50µs)에 A 이력을 선형 보간하고 시간 offset·진폭 fit·초기값 재정규화를 적용하지 않는다. `∫|net ṁ|dt`와 B의 면별 gross outward+inward는 같은 양이 아니므로 gross flux를 signed history 대신 넣지 않는다.

남는 차이에는 1D와 축대칭의 횡방향 압력/속도 및 급확대장, 유한 점성·열전도와 수치 소산, 서로 다른 공간/시간 이산화, 선형 `ρ₀Q′`와 B의 비선형 `ρU·Sf`가 함께 들어간다. 따라서 이 L2 차이를 특정 물리 손실이나 실험 오차로 단정하지 않는다. F의 에너지 검사 실패가 남으면 그 실패와 모델 차이를 함께 보고한다. 이 비교는 GCI·정확한 공진 주파수·자립 운전·평균 가스 교환·추력을 제공하지 않는다. 20ms 창의 다중모드 파형에서 정밀 모드/위상 fit을 하지 않았다.

다른 파일을 고치지 않고 다음을 다시 실행하면 준비된 네 경우를 모두 갱신한다. 완료 전에는 PENDING을 보존하며, `--require-complete`를 붙이면 네 비교가 준비되지 않았을 때 종료코드2를 반환한다.

```bash
python {engine}/C5_Integrated_Pulsejet/02_system/compare_cold_cfd.py --parameters {engine}/C5_Integrated_Pulsejet/shared/parameters.json --require-complete
```

[A 주 보고서](report_KO.md) · [B CFD](../03_gas_exchange/) · [F 독립 검산](../07_verification/).

부록 초기 저장 시도의 NumPy scope bool 직렬화 오류와 수정 전 코드는 [실패 기록](failed_runs/comparison_R0_numpy_scope_bool/failure_record.json)에 보존했다. 원본 이력이나 지표 계산식은 바꾸지 않고 scalar 저장을 고쳤으며, [독립 상수 신호 수치 fixture](cold_cfd_comparison/comparison_regressions.json)에서 L2 분모·RMS 및 null/저장을 확인했다.
'''
    (home/'COLD_1D_CFD_COMPARISON_KO.md').write_text(text,encoding='utf-8')

if __name__=='__main__':main()
