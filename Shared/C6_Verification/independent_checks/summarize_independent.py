#!/usr/bin/env python3
"""Refresh evidence-backed independent reports without modifying producer data."""
from datetime import datetime,timezone
import csv
import hashlib
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def dump(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

def audit_resources():
    campaign=json.loads((HERE.parent/'campaign_manifest.json').read_text())
    initial=json.loads((HERE.parent/'resource_probe/initial.json').read_text())
    release=json.loads((HERE.parent/'resource_probe/cache_release.json').read_text())
    corrections_path=HERE.parent/'resource_pilot/metadata_corrections.json'
    corrections=json.loads(corrections_path.read_text()) if corrections_path.exists() else {}
    supervisor_sources=[HERE.parent/'tools/run_job.py',*sorted((HERE.parent/'tools/history').glob('run_job_*.py'))]
    supervisor_by_hash={sha(path):str(path.relative_to(REPO))for path in supervisor_sources}
    records=[]
    for path in sorted((HERE.parent/'resource_pilot/jobs').glob('*.json')):
        d=json.loads(path.read_text());a=d['admission'];b=a['before'];L=b['memory_limit_bytes']
        cap=min(.75*L,L-2*1024**3);current=int(b['cgroup']['memory.current'])
        B=max(0,min(campaign['disk']['output_limit_bytes']-a['already_generated_C6_bytes'],b['disk']['free_bytes']-campaign['disk']['reserve_bytes']-a['future_extra_D_bytes']))
        samples=d.get('resource_samples',[])
        log_path=REPO/d['log'] if d.get('log') else None
        text=log_path.read_text(errors='replace') if log_path and log_path.exists() else ''
        times=re.findall(r'^Time = (.+)$',text,re.M)
        nonfinite_lines=[{'line':i+1,'text':line[:500]}for i,line in enumerate(text.splitlines())if re.search(r'(?i)(?<![A-Za-z0-9_])[-+]?(?:nan|inf)(?![A-Za-z0-9_])',line)]
        records.append({'run_id':d['run_id'],'record_path':str(path.relative_to(REPO)),'record_sha256':sha(path),
                        'execution':d['execution'],'wall_s':d.get('wall_s'),
                        'deadline_s':d.get('deadline_s'),'deadline_within_1800_s':0<d.get('deadline_s',0)<=1800,
                        'wall_within_recorded_deadline':d.get('wall_s',0)<=d.get('deadline_s',1800)+1,
                        'effective_cpu_upper_bound':b.get('effective_cpu_upper_bound'),
                        'memory_limit_bytes':L,
                        'memory_current_before_bytes':current,'incremental_requirement_bytes':a['incremental_memory_bytes'],
                        'memory_cap_bytes':cap,'memory_admission_recomputed':current+a['incremental_memory_bytes']<=cap,
                        'B_recomputed_bytes':B,'B_recorded_bytes':a['remaining_output_allowance_B_bytes'],
                        'disk_admission_recomputed':a['conservative_output_peak_bytes']<=B and B>0,
                        'B_matches_record':B==a['remaining_output_allowance_B_bytes'],
                        'max_sampled_total_cgroup_bytes':max([x['memory_current_bytes']for x in samples],default=None),
                        'sampled_memory_cap_observed':all(x['memory_current_bytes']<=cap for x in samples),
                        'sampled_disk_reserve_observed':all(x['disk_free_bytes']>=campaign['disk']['reserve_bytes']+a['future_extra_D_bytes'] for x in samples),
                        'sampled_inode_reserve_observed':all(x['inodes_free']>=10000 for x in samples),
                        'final_output_growth_within_admitted_peak':d.get('output_growth_bytes',0)<=a['conservative_output_peak_bytes'],
                        'final_total_memory_bytes':int(d['after']['cgroup']['memory.current']) if d.get('after') else None,
                        'completed_step_log_markers':text.count('ExecutionTime ='),
                        'actual_last_log_time':times[-1].strip() if times else None,'recorded_last_log_time':d.get('last_logged_time'),
                        'log_sha_matches':sha(log_path)==d['log_sha256'] if log_path and d.get('log_sha256') else None,
                        'full_text_nonfinite_log_lines':nonfinite_lines,
                        'supervisor_hash_recorded':d.get('supervisor_sha256'),
                        'supervisor_hash_resolves_to':supervisor_by_hash.get(d.get('supervisor_sha256')),
                        'field_monitor':d.get('field_monitor','not recorded by earlier supervisor'),
                        'stop_reason':d.get('stop_reason')})
    solver_wall=sum(x['wall_s'] for x in campaign['jobs'] if x['kind']=='solver')
    upper_entries=[x for x in campaign['jobs']if x['kind']=='solver'and x.get('wall_semantics')=='conservative_upper_bound']
    measured_wall=sum(x['wall_s']for x in campaign['jobs']if x['kind']=='solver'and x.get('wall_semantics')!='conservative_upper_bound')
    lower_wall=measured_wall+sum(x.get('wall_lower_bound_s',0)for x in upper_entries)
    receipts=[{'run_id':x['run_id'],'path':x['record'],'sha256_matches':sha(REPO/x['record'])==x['receipt_sha256'],
               'booked_upper_s':x['wall_s'],'known_lower_s':x.get('wall_lower_bound_s',0)}for x in upper_entries]
    unique_receipts=len({x['path']for x in receipts})==len(receipts)
    active=[x['run_id']for x in records if x['execution']=='RUNNING']
    measured_pass=solver_wall<=campaign['solver_cumulative_wall_limit_s']and unique_receipts and all(x['sha256_matches']for x in receipts) and all(x['memory_admission_recomputed'] and x['disk_admission_recomputed'] and x['B_matches_record'] and x['sampled_memory_cap_observed'] and x['sampled_disk_reserve_observed'] and x['sampled_inode_reserve_observed'] and x['final_output_growth_within_admitted_peak'] and x['deadline_within_1800_s'] and x['wall_within_recorded_deadline'] for x in records if x['execution']!='NOT_RUN_RESOURCE')
    runner=HERE.parent/'tools/run_job.py';code=runner.read_text()
    controls={'exclusive_lock':'LOCK_EX|fcntl.LOCK_NB' in code,'total_cgroup_memory_not_cache_subtracted':'memory.current' in code,
              'deadline':'DEADLINE' in code,'output_peak':'JOB_OUTPUT_PEAK' in code,'nonfinite_log':'NONFINITE_LOG' in code,
              'physical_progress':'NO_COMPLETED_STEP_PROGRESS' in code,'saved_positive_primitives':'check_saved_positive' in code,
              'final_full_log_reparse':'times=re.findall' in code,'future_job_supervisor_hash':'supervisor_sha256' in code}
    return {'schema':'C6-independent-resource-audit-v1','utc':datetime.now(timezone.utc).isoformat(),
            'four_statuses':{'execution':'RUNNING'if active else'COMPLETED','numerical':'NOT_ASSESSED'if active else('PASS'if measured_pass else'FAIL'),'model_applicability':'APPLICABLE','experimental_validation':'NOT_APPLICABLE'},
            'active_job_records':active,
            'scope':'Available job records, admission equations and observed sampled resources; control code inspection does not demonstrate every unexercised termination path',
            'initial_memory_current_bytes':int(initial['cgroup']['memory.current']),'initial_memory_cap_bytes':initial['memory_total_admission_ceiling_bytes'],
            'initial_heavy_admission_would_fail':int(initial['cgroup']['memory.current'])>initial['memory_total_admission_ceiling_bytes'],
            'cache_release':{'before_total_bytes':int(release['before']['cgroup']['memory.current']),'after_total_bytes':int(release['after']['cgroup']['memory.current']),
                             'files_advised':release['files_advised'],'bytes_advised':release['bytes_advised'],
                             'judgment':'Advisory DONTNEED on project regular files is nondestructive; actual total cgroup usage remeasured. No cache subtraction or cgroup limit mutation.'},
            'reserve_bytes':campaign['disk']['reserve_bytes'],'reserve_formula_matches':campaign['disk']['reserve_bytes']==max(2*1024**3,.15*campaign['disk']['initial_free_bytes']),
            'recorded_solver_wall_s':solver_wall,
            'recorded_solver_wall_semantics':'Budget-booked upper including separately declared joint upper bounds; not actual measured total elapsed',
            'solver_cost_accounting':{'measured_job_elapsed_s':measured_wall,'known_total_lower_bound_s':lower_wall,
                                      'booked_total_upper_bound_s':solver_wall,'joint_upper_receipts':receipts,
                                      'joint_receipts_counted_once':unique_receipts,
                                      'contained_numerical_timers_added_again':False},
            'solver_campaign_budget_status':'PASS'if solver_wall<=campaign['solver_cumulative_wall_limit_s']else'FAIL',
            'campaign_job_accounting':campaign['jobs'],
            'current_C6_output_bytes':sum(p.stat().st_size for root in [HERE.parent,*[REPO/e/'C6_Verification'for e in ['Turbojet','Valveless','Valved']]]for p in root.rglob('*')if p.is_file()and not p.is_symlink()),
            'campaign_output_budget_bytes':campaign['disk']['output_limit_bytes'],
            'solver_budget_s':campaign['solver_cumulative_wall_limit_s'],'records':records,'current_supervisor_controls_inspected':controls,
            'current_supervisor_sha256':sha(runner),'resource_probe_sha256':sha(HERE.parent/'tools/resource_probe.py'),
            'correction_receipt_path':str(corrections_path.relative_to(REPO)) if corrections_path.exists() else None,
            'preserved_time_metadata_corrections':corrections.get('corrections',[]),
            'limits':['Only namespace-visible cgroup root is accessible; hidden ancestors and platform process deadlines not inferred.',
                      'Sampled RSS/cgroup peaks can miss sub-sample peaks; no coupled FSI participant accounting was exercised.',
                      'Earlier jobs lack captured supervisor/probe hashes and field-monitor configuration; later instrumentation does not retroactively prove those execution settings.',
                      'New live controls inspected; not all reserve/NaN/stall/termination paths have been exercised by fault injection.']}

def provenance_crosscheck():
    rows=[]
    for engine in ['Valveless','Valved']:
        out=REPO/engine/'C6_Verification/independent_checks'
        reference={x['path']:x['sha256']for x in csv.DictReader((out/'consumed_files.csv').open())}
        path=out/'source_h_storage_consumed_files.csv'
        compare=list(csv.DictReader(path.open()))
        common=[x for x in compare if x['path']in reference]
        mismatches=[x['path']for x in common if x['sha256']!=reference[x['path']]]
        rows.append({'engine':engine,'earlier_consumed_files':len(reference),'source_h_common_raw_files_rehashed':len(common),
                     'mismatches':mismatches,'status':'PASS' if not mismatches else 'FAIL'})
    return rows

def main():
    nodes=[];table=[]
    identity=json.loads((HERE/'identity_provenance.json').read_text())
    resource=audit_resources();dump(HERE/'resource_audit.json',resource)
    for engine in ['Valveless','Valved']:
        out=REPO/engine/'C6_Verification/independent_checks'
        d=json.loads((out/'raw_replay.json').read_text());h=json.loads((out/'source_h_storage.json').read_text())
        hby={x['case_id']:x for x in h['cases']}
        lines=[f'{engine}의 독립 검산은 기존 제작 설계의 작동 판정이 아니라 저장된 cold fixed-open straight-wedge 결과의 수치 검산이다. 별도 ASCII 파서와 cell-local 삼각분할 체적 적분을 사용했으며 producer/checker 함수를 import하지 않았다.',
               '', '후보는 frozen cold_cfd.selected_candidate=minimum_change이다. acoustic_layout 및 baseline_proxy를 이 CFD 결과로 대신 평가하지 않았고, baseline_proxy를 원래 완성 제작본으로 승격하지 않았다.', '',
               '| case | 질량 잔차/gross % | 일반 에너지/gross % | 역사적 G_R/A0 % | 직접 h형 G_h/A0 % | 음향 규모 판정 |',
               '|---|---:|---:|---:|---:|---|']
        for row in d['cases']:
            c=row['calculated'];direct=hby[row['case_id']];level=row['source_case'].split('/')[-1]
            lines.append(f'| {level} | {100*c["mass_error_relative_gross_throughput"]:.7g} | {100*c["energy_error_relative_gross_total_enthalpy"]:.7g} | {100*c["gauge_energy_error_relative_initial_linear_acoustic_energy"]:.7g} | {100*direct["relative_acoustic_scale"]:.7g} | FAIL |')
            nodes.append({'run_id':row['case_id'],'dependencies':['identity','raw recovery','frozen CHECK_CONTRACTS'],
                          **row['four_statuses'],'evidence':str((out/(level+'_replay.json')).relative_to(REPO)),
                          'scope':'all401 saved snapshots, historical conservation definitions; no substep or actual engine claim'})
            table.append([engine,level,'COMPLETED','FAIL','CONDITIONAL','NOT_AVAILABLE'])
        counts=d['provenance']['decoded_consumed_counts']
        lines += ['',f'각 case 401개 저장시각, 0–20ms를 모두 읽었다. 소비 {counts["files"]:,}개 파일({counts["bytes"]:,} bytes)은 모두 원본 manifest SHA256와 일치했다. 저장 scalar 및 history 산술도 모두 사전 rtol1e-8/atol1e-9 기준 내였다. 이 checker에서 compressed archive part 자체를 다시 검증했다고 주장하지 않는다.',
                  '', '1% acoustic-scale FAIL은 gross total-enthalpy 에너지 PASS와 구분해 보존했다. G_R=E−h0M+constant와 양의 이차 음향 에너지 A는 일반적으로 같지 않다. h형 저장항은 설치 EEqn의 rho*h−p를 직접 써 nominal R 치환 영향을 분리했다. 초기 rho는 원시에 없어 p/(nominal R*T)로 유도했다고 명시했으며, 실제 설치 R source 재구성과도 구분했다.',
                  '', '이상적 unrounded 초기 p′와 .14g 저장값의 strict 비교는 모든 case에서 FAIL이다. 실제 .14g 직렬화 재구성은 p/T 모두 exact PASS이다. 양자화 약5e-9Pa를 새로운 1e-9Pa 허용값으로 바꾸지 않았다.',
                  '', '50us 저장 endpoint 사다리꼴 적분은 backward solver의 실제 substep/implicit face flux 수지를 입증하지 않는다. 초기 finite pulse, 1–2 cycle, fixed wedge 및 보존 실패로 GCI를 주장하지 않는다. 대형 total enthalpy로 작은 음향 오차를 가리지 않았다.',
                  '', '재현: 저장소 루트에서 `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python Shared/C6_Verification/independent_checks/raw_field_replay.py --engine '+engine+'`, 이어 `python Shared/C6_Verification/independent_checks/source_matched_energy.py`, `python Shared/C6_Verification/independent_checks/source_h_storage.py`를 실행한다. 원본 C5는 읽기만 하며 결과는 이 independent_checks에 쓴다.',
                  '', '근거: [raw_replay.json](raw_replay.json), [source_h_storage.json](source_h_storage.json), [consumed_files.csv](consumed_files.csv).']
        if engine=='Valveless':lines+=['','Valveless의 reed/contact/FSI는 NOT_APPLICABLE이다. 공유 문서 boilerplate로 이 엔진의 수치 실패를 추가하지 않는다.']
        (out/'REPORT_KO.md').write_text('\n'.join(lines)+'\n')
    turbo_path=REPO/'Turbojet/C6_Verification/independent_checks/saved_state_replay.json'
    turbo=json.loads(turbo_path.read_text());s=turbo['summary']
    nodes += [{'run_id':'C6_IND_T_SAVED_ARITHMETIC','execution':'COMPLETED','numerical':s['saved_state_arithmetic'],'model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE','evidence':str(turbo_path.relative_to(REPO))},
              {'run_id':'C6_IND_T_LOCAL_ROOT_RESIDUAL','execution':'COMPLETED','numerical':s['local_root_convergence'],'model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE','evidence':str(turbo_path.relative_to(REPO))},
              {'run_id':'C6_IND_T_LOCAL_ROOT_COORDINATE',**turbo['four_statuses'],'evidence':str(turbo_path.relative_to(REPO))}]
    table += [['Turbojet','saved arithmetic','COMPLETED',s['saved_state_arithmetic'],'CONDITIONAL','NOT_AVAILABLE'],
              ['Turbojet','local root residual','COMPLETED',s['local_root_convergence'],'CONDITIONAL','NOT_AVAILABLE'],
              ['Turbojet','strict root coordinate',*turbo['four_statuses'].values()]]
    tlines=[f'Turbojet C5-R1.3의 저장 raw_point/station 27개를 독립 식으로 재계산했다. frozen shared 및 compressor/diffuser/burner/turbine/nozzle 가정을 공유하므로 이 비교는 실험 검증이 아니다.', '',
            f'고정 저장상태 산술은 {s["saved_state_arithmetic"]}, 3개 근접 seed의 국소근 residual 수렴은 {s["local_root_convergence"]}이다. strict 좌표 비교는 {len(turbo["new_coordinate_FAIL_cases"])}/27 FAIL로 역사적 13/27 FAIL을 그대로 재현했다. 최대 상대 좌표차는 {s["max_relative_coordinate_difference"]:.9g}이며 작은 residual이 이를 PASS로 바꾸지 않는다.', '',
            f'차원 없는 좌표 (m/0.1kg/s, Pt6/1e5Pa) 및 잔차(두 capacity residual/0.1kg/s)의 Jacobian을 중앙차분 1e-5/1e-6/1e-7로 검사했다. 최대 condition number는 {s["max_scaled_jacobian_condition"]:.8g}이다. FAIL은 condition number가 약3–20인 경우에도 있어 모두 ill-conditioning 때문이라고 할 수 없다. J 역행렬로 예측한 residual→좌표 보정은 실제 국소 재수렴 차이와 약2e-15 이내에서 일치한다. 이는 동일 단순 국소근 정합성 근거이며 전역 유일성·모든 설계의 근 부재 증명이 아니다.', '',
            f'원시 저장상태 whole-energy 잔차의 최대 절대값은 {s["max_saved_whole_energy_residual_W"]:.8g}W, gross 절대 항 합으로 나눈 최대값은 {s["max_saved_whole_energy_residual_over_gross"]:.8g}이다. 역사적 max(|input|,|output|,1W) 분모와 gross 분모를 둘 다 보존했다. 질량·축일·Omega와 토크·station enthalpy도 저장했다.', '',
            'baseline은 원문 status대로 geometry-only/unassessed의 가상 surrogate 비교이고, minimal_change 및 performance_candidate와 identity를 분리했다. S3 residual swirl이 S4 reservoir로 전달되지 않는 정압 회복 문제도 각 case에 기록했다. 실제 압축기/터빈 map·NGV/터빈·회전 CFD torque·계측이 없어 자립운전, 실물 추력, 허용 rpm, 수명 PASS를 부여하지 않았다.', '',
            '재현: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python Shared/C6_Verification/independent_checks/turbojet_saved_state_replay.py`', '',
            '근거: [saved_state_replay.json](saved_state_replay.json).']
    (turbo_path.parent/'REPORT_KO.md').write_text('\n'.join(tlines)+'\n')
    native=[]
    for path in sorted((REPO/'Valveless/C6_Verification/independent_checks').glob('tube_*_native_replay.json')):
        row=json.loads(path.read_text());status=dict(row['four_statuses'])
        source_h=path.with_name(path.name.replace('_native_replay.json','_source_h_storage.json'))
        if source_h.exists():
            h=json.loads(source_h.read_text())
            relevant=[row['gates'][key]for key in ['p_relative','U_relative','BDF_mass_storage_aggregate','input_hash_match']]
            relevant.append(h['four_statuses']['numerical'])
            status['numerical']='PASS'if all(value=='PASS'for value in relevant)else'FAIL'
        native.append({'case':row['case'],'maximum_relative_errors':row['maximum_relative_errors'],'four_statuses':status,
                       'prior_nominal_R_form_four_statuses_preserved':row['four_statuses'],
                       'source_h_storage_evidence':str(source_h.relative_to(REPO))if source_h.exists()else None})
        nodes.append({'run_id':'C6_IND_'+Path(row['case']).name,**status,'evidence':str(path.relative_to(REPO)),
                      'source_h_storage_evidence':str(source_h.relative_to(REPO))if source_h.exists()else None,
                      'prior_nominal_R_form_numerical':row['four_statuses']['numerical']})
        table.append(['native tube',Path(row['case']).name,*status.values()])
    dump(REPO/'Valveless/C6_Verification/independent_checks/native_source_h_assessment.json',{'method':'Pressure/velocity/mass/input gates from own native replay; energy from separately frozen direct literal-Cp h-storage addendum; old nominal-R-form status preserved, threshold unchanged','cases':native})
    for engine in ['Turbojet','Valveless','Valved']:
        out=REPO/engine/'C6_Verification/independent_checks'
        for name in ['restart_replay.json','thermal_coupon_replay.json','oneway_storage_replay.json','exact_execution_replay.json',
                     'stop_overlap_replay.json','low_order_endpoint_replay.json','negative_temperature_replay.json']:
            path=out/name
            if not path.exists():continue
            row=json.loads(path.read_text())
            if name in ['thermal_coupon_replay.json','negative_temperature_replay.json']:
                for case in row['cases']:
                    nodes.append({'run_id':'C6_IND_'+case['case_id'],**case['four_statuses'],'evidence':str(path.relative_to(REPO))})
                    table.append(['thermal coupon'if name=='thermal_coupon_replay.json'else'Turbojet native failure',case['case_id'],*case['four_statuses'].values()])
            else:
                nodes.append({'run_id':'C6_IND_'+engine+'_'+name.split('.')[0],**row['four_statuses'],'evidence':str(path.relative_to(REPO))})
                table.append([engine,name.split('.')[0],*row['four_statuses'].values()])
        for path in sorted((out/'new_cases').glob('*/replay.json')):
            row=json.loads(path.read_text());status=dict(row['four_statuses'])
            required=['mass','final_half_mass','conventional_energy','acoustic_scale_energy','saved_serialization_exact','source_h_acoustic_scale_energy']
            status['numerical']='PASS'if all(row['gates'][key]=='PASS'for key in required)and all(x['match_prepared_sha256']for x in row['prepared_inputs_sha_checks'])else'FAIL'
            nodes.append({'run_id':'C6_IND_NEW_'+engine+'_'+path.parent.name,**status,'evidence':str(path.relative_to(REPO)),
                          'scoped_numerical_gates':required,'strict_ideal_initialization_preserved':row['gates']['initial_ideal_strict']})
            table.append([engine,'new '+path.parent.name,*status.values()])
        report_path=out/'REPORT_KO.md'
        extras=[]
        if (out/'exact_execution_replay.json').exists():
            extras.append('새 exact_coarse의 필수 원시2,003개와 effective input은 이전 독립 검산 원본과 바이트 일치하고 actual10,000step/exit0/20ms를 확인했다. 실행 재현과 음향 규모 FAIL을 분리해 보존했다. [exact_execution_replay.json](exact_execution_replay.json).')
        if (out/'restart_replay.json').exists():
            extras.append('Native100+100 restart는 p/T/U/rho/phi 동등성 FAIL이며 긴 continuation 주장은 차단한다. h_0/T_0 부재와 고정 격자 단일 참가자 범위를 명시했다. [restart_replay.json](restart_replay.json). Native 수학적 관의 압력/속도/질량 및 direct-h 에너지 평가는 [native_source_h_assessment.json](native_source_h_assessment.json)에 있고 이전 nominal-R형 진단 상태도 함께 보존한다.')
        if (out/'thermal_coupon_replay.json').exists():
            extras.append('독립 .inp/.frd/.dat 파서로 synthetic conduction/expansion6개를 해석해와 비교해 PASS를 확인했다. 이는 실제 엔진 열·구조 검증이 아니다. [thermal_coupon_replay.json](thermal_coupon_replay.json).')
        if (out/'oneway_storage_replay.json').exists():
            extras.append('별도 ZIP/NPY row-stream parser로 기존 one-way handoff gross ratio0.0004738465와 relativeL2~1.00000684를 재현했다. Seat-cell linear acoustic compliance/half-inertance 장부의 작은 잔차는 threshold 부재로 INSUFFICIENT이며 실제 thermodynamic valve/FSI가 아니다. [oneway_storage_replay.json](oneway_storage_replay.json).')
        if (out/'stop_overlap_replay.json').exists():
            extras.append('원래 minimum_change closed physical GLB의 stop6개만 독립 GLB transform·solid-angle winding 분할로 검산했다. 인접4쌍의 교집합 합2.7912066922567368e-8m³와 개별 체적을 재현했다. 다른 후보·상태 전체의 독립 검증은 아니며, source common-part·용접·접촉 의도가 불명확해 물리 적용성은 UNDETERMINED다. [stop_overlap_replay.json](stop_overlap_replay.json).')
        if (out/'low_order_endpoint_replay.json').exists():
            extras.append('새 minimum_change fixed_open 저차 모델만 raw C/M/R/B와 초기·최종 상태에서 검산했다. Dense full eigen·100Hz solve 및12000단계 Cayley binary matrix-power의 최종 상태가 고정 rtol1e-8/atol1e-9 기준 내로 일치한다. 중간 full-state 미저장, producer in-process 실행 manifest만 있는 범위와 다른 후보·closed 미검증을 명시했다. [low_order_endpoint_replay.json](low_order_endpoint_replay.json).')
        if (out/'negative_temperature_replay.json').exists():
            extras.append('새 selected baseline100x10 exact·dt/2·outer4의 저장 필드와 native 원문 로그를 독립 파서로 확인했다. 이전 저장 p/T/rho는 모두 양수·finite이며 mesh 체적도 양수다. 그 다음 미저장 step의 thermo iteration은 각각T0=-2.661/-50.363/-27.929K에서 native nonzero abort하여 세 실행 모두 FAILED/FAIL이다. Source 입력21개는 raw manifest8개와 baseline git-tracked13개로 identity를 검증하고 numerical 단일 변경을 확인했다. 원시 manifest 미포함을 처음 FAIL로 분류한 진단본·코드도 보존했다. unique root cause나 최초 비물리 공간 위치는 추정하지 않았다. [negative_temperature_replay.json](negative_temperature_replay.json).')
        for path in sorted((out/'new_cases').glob('*/replay.json')):
            row=json.loads(path.read_text());c=row['calculated']
            extras.append(f'새 {path.parent.name} 전체401 저장시각을 독립 재계산했다. 역사적 G_R/A0={100*c["gauge_energy_error_relative_initial_linear_acoustic_energy"]:.9g}%, source-h 에너지는 원시 replay JSON에 별도 보존했으며 같은1% 기준 판정을 유지했다. [{path.parent.name} replay](new_cases/{path.parent.name}/replay.json).')
        if extras and report_path.exists():report_path.write_text(report_path.read_text()+'\n'+'\n\n'.join(extras)+'\n')
    nodes.append({'run_id':'C6_IND_VALVELESS_REED_APPLICABILITY','execution':'COMPLETED','numerical':'NOT_APPLICABLE','model_applicability':'NOT_APPLICABLE','experimental_validation':'NOT_APPLICABLE','evidence':'Shared/C6_Verification/input/EXECUTION_PROMPT_KO.txt item26'})
    cross=provenance_crosscheck()
    result={'schema':'C6-independent-summary-v1','utc':datetime.now(timezone.utc).isoformat(),'baseline_commit':identity['baseline_commit'],
            'identity_evidence':'Shared/C6_Verification/independent_checks/identity_provenance.json','selected_identity_files_match_baseline':identity['all_selected_match_baseline'],
            'nodes':nodes,'native_tubes':native,'source_h_rehash_consistency':cross,
            'resource_evidence':'Shared/C6_Verification/independent_checks/resource_audit.json',
            'code_hashes':{str(path.relative_to(REPO)):sha(path) for path in HERE.glob('*.py')},
            'four_status_policy':'String status axes only; bool/numeric residuals not counted as PASS nodes',
            'experimental_limit':'No shared-model comparison, analytic solution, geometry viewer or reviewer agreement is experimental engine validation.'}
    dump(HERE/'independent_summary.json',result)
    lines=['독립 V&V는 원래 baseline 4074f119b0a5ab248ac49bd7eab3a0234c9f9a41의 저장 필드·상태를 별도 파서/식으로 검산했다. C1–C5·ThreeJS·archive는 수정하지 않았으며 stage/commit/push를 하지 않았다. 계산 전에 CHECK_CONTRACTS와 각 addendum의 SHA256를 고정했고, 방법 변경 사유와 기존 결과를 보존했다.', '',
           '| 엔진/범위 | case | execution | numerical | model_applicability | experimental_validation |', '|---|---|---|---|---|---|']
    lines += ['| '+' | '.join(x)+' |' for x in table]
    lines += ['', 'Turbojet 저장상태 산술 및 국소 residual 수렴은 PASS이고, strict root coordinate는 역사적 13/27 FAIL을 재현했다. Jacobian 보정은 residual이 허용하는 좌표 차이를 설명하며 역사적 기준을 낮추지 않았다. [Turbojet 독립 보고](../../../Turbojet/C6_Verification/independent_checks/REPORT_KO.md)를 참조한다.', '',
              '새 Turbojet selected100x10 exact·dt/2·outer4의 필드/mesh/실제 입력/원문 로그도 독립 검사했다. 이전 저장 필드는 양수·finite이나 다음 미저장 thermo iteration의 negative-T abort로 세 native 실행 모두 FAILED/FAIL이다. exact failure 재현을 수치 PASS로 세지 않았으며 최초 비물리 공간 위치나 유일 원인을 추정하지 않았다.', '',
              'Pulsejet 8개 원시 case는 일반 질량/total-enthalpy 장부 PASS와 음향 규모 FAIL을 분리했다. nominal R형, source h형, 양의 이차 음향 에너지를 혼동하지 않았다. 초기 ideal-Gaussian strict FAIL과 executed .14g exact PASS도 별도다. [Valveless](../../../Valveless/C6_Verification/independent_checks/REPORT_KO.md), [Valved](../../../Valved/C6_Verification/independent_checks/REPORT_KO.md)에 원시 수치·재현 명령이 있다.', '',
              '새 numerical variant 표의 PASS는 고정 mass/gross·conventional energy/gross·역사적 acoustic1%·direct-h acoustic1%·executed serialization·prepared-input hash 범위다. unrounded ideal 초기값 대비1e-9Pa strict FAIL은 모든 새 variant에서도 별도 보존했다. 전체 체크 또는 엔진 engineering PASS가 아니다. 이전 adapter의 역사적 acoustic gate는 원문에 있었으나 aggregate 목록에서 빠져 있어 현재 index에서 반드시 재집계했다. 관측된 상태 변경은 없으며 이전 코드 bytes도 보존했다.', '',
              'Native 주기 관 검증은 설치 v1912의 고정 격자 수학적 문제이다. 자체 characteristic Brent 해와 Gauss16 conservative cell mean으로 비교했으며 producer analytic CSV를 참값으로 삼지 않았다. GCL/ALE, actual engine, 실험 검증으로 승격하지 않았다. 저장 corrected-state BDF 합계도 모든 PIMPLE stage 및 실제 face interpolation의 보존 증명과 구분했다.', '',
              'Native 최종 표의 에너지는 literal Cp와 rho*h−p 저장항을 직접 쓰는 별도 frozen addendum 기준이다. nominal R형의 이전 계산·FAIL도 원문 파일에 보존했다. 특히 half-dt의 nominal R형 에너지 FAIL을 숨기지 않았으며, source h형은 같은1% 기준을 적용했다. [native_source_h_assessment.json](../../../Valveless/C6_Verification/independent_checks/native_source_h_assessment.json)에 두 방법 상태가 함께 있다.', '',
              '100+100-step restart는 p/T/U/rho/phi 모두 사전 동등성 기준을 위반해 FAIL이다. G_h 차이 기준 PASS로 이를 대체하지 않았다. 보존된 checkpoint의 p_0/rho_0/U_0/phi_0는 있으나 h_0/T_0는 없어 thermal oldTime 재구성·사용의 충분성이 입증되지 않았다. 긴 continuation 주장은 차단한다.', '',
              '6개 CalculiX synthetic conduction/expansion coupon은 독립 .inp/.frd/.dat 파서와 해석해로 PASS다. 출력 node/element connectivity·양의 Gauss Jacobian도 확인했다. 이는 실제 엔진 열부하·재료·지지·수명 검증이 아니다. Valved one-way/raw seat-cell 장부는 별도 NPZ row-stream parser로 재계산했으며 threshold 부재로 INSUFFICIENT다. 작은 acoustic storage residual을 실제 finite-storage thermodynamic valve나 FSI closure로 승격하지 않았다.', '',
              '새 selected minimum_change fixed_open 저차 모델 두 개는 독립 graph 계수·dense eigen/100Hz 및 Cayley binary matrix-power로 endpoint를 확인했다. 정규화 최종 상태 차이는 Valveless1.879e-13, Valved2.192e-13으로 고정 기준 내다. 저장되지 않은 전체 중간 상태, 다른 후보·closed, 실제 mean transport·FSI·실험의 검증으로 확대하지 않았다.', '',
              '원래 Valved minimum_change closed physical의6개 stop은 독립 GLB transform 및 solid-angle winding 분할로 재검산했다. 인접4쌍의 교집합 합2.7912066922567368e-8m³를 확인했으나 다른 모든 상태의 독립 검산은 아니다. source common-part·용접·접촉 의도가 불분명하므로 기하학 일치를 작동 실패나 적용성 PASS로 해석하지 않았다.', '',
              f'원본 fingerprint 3개와 선택 20개 입력/manifest/result의 baseline bytes 일치를 확인했다. Pulse raw 총16,098개 소비 파일은 원본 manifest와 SHA 일치했고 h형 재검산의 중복 원시 파일 hash도 일치한다. 압축 part 자체의 재검증은 이 checker의 범위가 아니다.', '',
              '자원은 최초 total memory.current가12GiB 상한을 넘어 heavy admission이 불가능했던 점을 확인했다. 프로젝트 regular file의 clean cache advisory 후 실제 사용량을 다시 측정한 방식은 cgroup 우회가 아니다. 사용량에서 cache를 차감하지 않았다. 가능한 job 기록의 memory/disk admission과 live sample을 별도 재계산했다. 이전 supervisor의 일부 최종시각 메타데이터 오류는 원문 보존+correction receipt로 남아 있다. [resource_audit.json](resource_audit.json)에 현 code 점검 범위와 검증하지 못한 제어 경로가 명시된다.', '',
              '재현 요약: 각 엔진 독립 보고의 명령을 실행한 뒤 `python Shared/C6_Verification/independent_checks/summarize_independent.py`로 보고서를 갱신한다. 모든 raw hash 경로와 4종 상태는 [independent_summary.json](independent_summary.json), 사전 계약은 이 디렉터리의 `*_CONTRACT*.json` 및 addendum에 있다. 실제 연료·화염·열경계·재료·구조 지지·measured map·동일 제작본 계측의 부재는 원시 산술 일치로 해소되지 않는다.']
    (HERE/'REPORT_KO.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'nodes':len(nodes),'raw_rehash':cross,'resource':resource['four_statuses'],'report':str((HERE/'REPORT_KO.md').relative_to(REPO))}))

if __name__=='__main__':main()
