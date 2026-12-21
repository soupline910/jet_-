#!/usr/bin/env python3
"""Summarize measured native costs without claiming linear production scaling."""
from pathlib import Path
import json, re
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'Shared/C6_Verification'
def size(p): return sum(x.stat().st_size for x in p.rglob('*') if x.is_file()) if p.exists() else None
campaign=json.loads((OUT/'campaign_manifest.json').read_text())
jobs=[]
for item in campaign['jobs']:
    p=ROOT/item['record']; rec=json.loads(p.read_text())
    jobs.append({'run_id':item['run_id'],'kind':item['kind'],'wall_s':item['wall_s'],
        'wall_semantics':item.get('wall_semantics','measured_job_elapsed'),
        'wall_lower_bound_s':item.get('wall_lower_bound_s',item['wall_s']),
        'record':item['record'],'execution':rec.get('execution','COMPLETED'),
        'returncode':rec.get('returncode'), 'sampled_process_group_peak_RSS_bytes':rec.get('process_group_peak_rss_sampled_bytes'),
        'sampled_peak_cgroup_current_bytes':max([x['memory_current_bytes'] for x in rec.get('resource_samples',[])],default=None),
        'accepted_step_log_markers':rec.get('completed_step_log_markers'),
        'output_growth_bytes':rec.get('output_growth_bytes')})
pilots=[]
for n in [50,100,200]:
    name=f'tube_simplewave_n{n}'
    case=ROOT/'Valveless/C6_Verification/cases'/name
    sr=json.loads((OUT/f'resource_pilot/jobs/C6_TUBE_WAVE{n}_SOLVER.json').read_text())
    mr=json.loads((OUT/f'resource_pilot/jobs/C6_TUBE_WAVE{n}_MESH.json').read_text())
    log=(OUT/f'resource_pilot/jobs/C6_TUBE_WAVE{n}_SOLVER.log').read_text()
    marks=re.findall(r'ExecutionTime = ([\deE.+-]+) s  ClockTime = ([\deE.+-]+) s',log)
    pilots.append(dict(case=name,axial_cells=n,mesh_wall_s=mr['wall_s'],solver_wall_s=sr['wall_s'],
        final_physical_time_s=.0004,steps=200,wall_s_per_step=sr['wall_s']/200,
        physical_s_per_wall_hour=.0004/sr['wall_s']*3600,
        sampled_process_group_peak_RSS_bytes=sr['process_group_peak_rss_sampled_bytes'],
        RSS_bytes_per_cell_diagnostic=sr['process_group_peak_rss_sampled_bytes']/n,
        first_step_reported_cpu_s=float(marks[0][0]) if marks else None,
        warmup_note='First step CPU includes solver initialization; no isolated startup stopwatch or reliable integer ClockTime subsecond measure.',
        complete_case_bytes=size(case),last_state_bytes=size(case/'0.0004'),
        cost_scope='Fixed 1D-refined periodic wedge. Library/startup dominates tiny meshes; bytes/cell must not be extrapolated as production scaling.'))
total=sum(j['wall_s'] for j in jobs if j['kind']=='solver')
measured=sum(j['wall_s'] for j in jobs if j['kind']=='solver' and j['wall_semantics']!='conservative_upper_bound')
lower=sum(j['wall_lower_bound_s'] for j in jobs if j['kind']=='solver')
obj=dict(baseline_commit=campaign['baseline_commit'],solver_cumulative_booked_upper_wall_s=total,
    measured_job_elapsed_sum_s=measured,bookkeeping_lower_bound_s=lower,
    missing_timer_note='Four additional low-order forward runs lack whole-process timers. Two enclosing joint intervals are booked once each, without adding contained numerical-section timers. These are bounds, not measured durations or probability intervals.',
    solver_wall_limit_s=7200,remaining_solver_wall_s=7200-total,
    other_scheduled_wall_s=sum(j['wall_s'] for j in jobs if j['kind']!='solver'),jobs=jobs,
    native_two_or_more_level_pilot=pilots,
    checkpoint_bytes=size(ROOT/'Valveless/C6_Verification/checkpoints/tube_restart_0p0002'),
    restart_equivalence='FAIL; stored checkpoint is evidence, not approved continuation.',
    next_admission='Remeasure actual cgroup baseline/free/inodes; output including two checkpoints and incremental job memory. No production3D/FSI cost inferred from this wedge.',
    control_limits='Only sampled native executions checked; no fault-injection test of every supervisor stop/participant path.',
    output_C6_bytes=sum(size(ROOT/e/'C6_Verification') or 0 for e in ['Shared','Turbojet','Valveless','Valved']))
(OUT/'resource_pilot/summary.json').write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
lines=[f'계측된 solver job 경과 합계는 {measured:.3f}초이다. 전체 프로세스 timer가 없는 추가 저차 실행4건은 두 묶음의 기록된 시간 구간으로만 제한했다. 그 상한을 각각 한 번씩 예약한 보수적 예산 합계는 {total:.3f}초 /7200초이며, 계측·구간 하한 합계는 {lower:.3f}초다. 상한과 하한은 정확한 실제 총 runtime이나 확률 신뢰구간이 아니다. 묶음에 포함된 수치 구간 timer를 중복 가산하지 않았다.','',
 '무거운 job은 하나씩 실행했고 경량 저차 재계산도 예산에 포함했다. 각 비용의 measured/upper-bound 의미와 근거 receipt는 summary.json에 있다. 총합은 전체 대화 시간이나 agent 분석 시간이 아니다.','',
 '| 수학적 관 사례 | 셀 수 | 메시 경과(s) | solver 경과(s) | 표본 peak RSS(MiB) | 저장 case(MiB) |',
 '|---|---:|---:|---:|---:|---:|']
for p in pilots: lines.append(f"| {p['case']} | {p['axial_cells']} | {p['mesh_wall_s']:.4f} | {p['solver_wall_s']:.4f} | {p['sampled_process_group_peak_RSS_bytes']/2**20:.2f} | {p['complete_case_bytes']/2**20:.2f} |")
lines+=['','고정1m 주기 관,0.4ms,200 step에 대한 측정이다. 초기 native pilot은200step/180초 제한 안에서 끝났다. 50/100/200셀의 작은 문제는 라이브러리·기동 비용이 지배하므로 RSS/셀이나 시간/셀을 실제3D·회전·접촉FSI에 선형 외삽하지 않는다. 첫 step의 solver CPU 누적값, 출력과 마지막 상태 크기는 summary.json에 있다. 별도 기동 stopwatch는 측정하지 않았다.','',
 '실제 cgroup limit16GiB, admission 상한12GiB, CPU quota4, 초기 디스크 reserve2GiB를 사용했다. 이미 존재한 원시 archive는 free에서 다시 빼지 않았다. 각 job 시작·종료·실행 중 자원 표본과 보수적 증가량은 jobs/*.json에 있다. Process-group RSS는0.2초 표본 peak이며 순간 최대값 보장이 아니다. 총 cgroup 사용량으로 admission/감시했고 라이브러리 중복 RSS를 전체 메모리로 대체하지 않았다.','',
 '초기 메모리가 상한을 넘었을 때 프로젝트 regular file에 POSIX_FADV_DONTNEED를 요청하고 실제 cgroup 사용량을 다시 측정했다. cgroup 제한 변경이나 사용량에서 cache를 임의 차감하지 않았다. metadata_corrections.json은 초기 polling 최종시각 오류를 원문 보존 상태로 정정한다. preflight_failures.json과 실패 native 로그도 남겼다.','',
 '재시작 시험은 FAIL이다. 보관된 checkpoint를 성공한 장기 continuation으로 부르지 않는다. 새 actual3D/FSI는 새 두 수준 pilot과 적합성 검증이 필요하며, 이 campaign의 남은 wall budget만으로 실행 가능하다고 단정하지 않는다.']
(OUT/'resource_pilot/REPORT_KO.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({'solver_wall_s':total,'jobs':len(jobs),'C6_bytes':obj['output_C6_bytes']}))
