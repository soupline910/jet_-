#!/usr/bin/env python3
"""Index existing evidence; does not run solvers or assign new acceptance limits."""
from pathlib import Path
import datetime, hashlib, json, re, subprocess

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'Shared/C6_Verification'
ENGINES = ['Turbojet', 'Valveless', 'Valved']
FIELDS = ['execution', 'numerical', 'model_applicability', 'experimental_validation']

def read(p):
    return json.loads((ROOT / p).read_text())

def sha(p):
    p = ROOT / p
    return hashlib.file_digest(p.open('rb'), 'sha256').hexdigest() if p.is_file() else None

def write(p, obj):
    (OUT / p).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')

def local_path(engine, p):
    p = str(p)
    if p.startswith(('Shared/', 'Turbojet/', 'Valveless/', 'Valved/')):
        return p
    return str((ROOT / engine / 'C6_Verification' / p).resolve().relative_to(ROOT))

def main():
    base = read('Shared/C6_Verification/BASELINE.json')
    campaign = read('Shared/C6_Verification/campaign_manifest.json')
    nodes = []
    def node(id, deps, status, reason, evidence, command=None, deadline=None, inputs=None):
        evidence = [evidence] if isinstance(evidence, str) else evidence
        nodes.append(dict(run_id=id, dependencies=deps, **dict(zip(FIELDS,status)),
            terminal_or_pause_reason=reason, evidence_paths=evidence,
            input_hashes=inputs or {p:sha(p) for p in evidence if (ROOT/p).is_file()},
            command=command, command_state='NOT_EXECUTED' if command is None else 'RECORDED',
            expected_outputs=evidence, resource_deadline_s=deadline,
            numerical_gate='Source contracts listed in qoi_contracts.json; no new thresholds from this index',
            model_validity_gate='Scope and limitations in linked evidence; engine validation requires separate inputs'))
    node('C6_BASELINE', [], ['COMPLETED','PASS','APPLICABLE','NOT_APPLICABLE'],
        'HEAD and three parameter fingerprints match; historical targets remain inactive/null.',
        ['Shared/C6_Verification/BASELINE.json','Shared/C6_Verification/input_ledger.json'],
        'git rev-parse HEAD; SHA256 of frozen parameter files')
    node('C6_RESOURCES', ['C6_BASELINE'], ['COMPLETED','PASS','APPLICABLE','NOT_APPLICABLE'],
        'Visible cgroup and disk admission measured; sampled control paths only, not fault-injection certification.',
        ['Shared/C6_Verification/resource_probe/initial.json','Shared/C6_Verification/resource_pilot/summary.json'],
        'python Shared/C6_Verification/tools/resource_probe.py',180)
    node('C6_PRODUCTION_TOOL', ['C6_RESOURCES'], ['TOOL_BLOCKED','NOT_ASSESSED','UNDETERMINED','NOT_APPLICABLE'],
        'v2512 catalogue accessed, attempted distribution request proxy403. No production install/build; other routes not disproven.',
        ['Shared/C6_Verification/tool_lock.json','Shared/C6_Verification/resource_probe/v2512_distribution_access.json'])
    node('C6_HISTORICAL_TOOL', ['C6_RESOURCES'], ['COMPLETED','PASS','CONDITIONAL','NOT_APPLICABLE'],
        'Native v1912 patch200626 executed for historical reproduction and isolated mathematical fixtures only.',
        ['Shared/C6_Verification/tool_lock.json','Shared/C6_Verification/sources/OpenFOAM_v1912/source_manifest.json'],
        'source /workspace/work/turbojet_c3/02_cfd/tools/foam_env.sh; rhoPimpleFoam -help')
    node('C6_CONTRACTS', ['C6_BASELINE'], ['COMPLETED','NOT_APPLICABLE','APPLICABLE','NOT_APPLICABLE'],
        'Postassembled index points to per-branch frozen contracts/addenda; this index is not a pre-execution timestamp.',
        ['Shared/C6_Verification/qoi_contracts.json','Shared/C6_Verification/predeclared_gates.json'],
        'python Shared/C6_Verification/tools/build_common_ledgers.py')
    for e in ENGINES:
        prefix=f'{e}/C6_Verification'
        readiness=read(f'{prefix}/geometry/mesh_readiness.json')
        for key, value in readiness.items():
            if not isinstance(value,dict) or not all(f in value for f in FIELDS):
                continue
            status=[value[f] for f in FIELDS]
            reason=(value.get('reason') or value.get('PASS_scope_if_any') or value.get('remaining_work')
                    or '; '.join(value.get('blockers',[])))
            evidence=[f'{prefix}/geometry/mesh_readiness.json',f'{prefix}/geometry/REPORT_KO.md']
            if key=='actual_native_FE':
                reason=(f'{e}: actual hardware material/temperature-dependent properties, support/clamp/contact '
                        'conditions and validated mechanical/thermal loads are missing. Synthetic thermal coupons '
                        'do not supply those inputs. No actual hardware FE was executed; no measured resource denial is claimed.')
                evidence.append(f'{prefix}/geometry/structure/material_support_load_ledger.json')
            elif key=='moving_valve_FSI' and e=='Valved':
                reason=('Actual reed/contact/leakage/damping inputs and verification artifacts are missing. '
                        'Nonlinear leaf/contact, conservative mapping, installed adapter, actual-port cold coupon, '
                        'GCL/ALE and closure/rollback/restart prerequisites are unpassed. No two-way moving-valve run was executed.')
                evidence.append('Valved/C6_Verification/ENERGY_AND_COUPLING_AUDIT_KO.md')
            node(f'C6_GEOMETRY_{e}_{key}', ['C6_BASELINE','C6_CONTRACTS'],status,
                reason,evidence,
                'See geometry/run_fresh_blender.py and root resource_pilot/jobs manifests' if status[0]=='COMPLETED' else None,300)
        src = f'{prefix}/completion_manifest.json' if e=='Turbojet' else f'{prefix}/status_table.json'
        data=read(src)
        rows=data['nodes'] if e=='Turbojet' else data
        own_ids={r['run_id'] for r in rows}
        for r in rows:
            s=dict(r)
            s['engine']=e
            s['source_status_table']=src
            s['source_status_table_sha256']=sha(src)
            deps=s.get('dependencies',[])
            s['source_dependencies']=deps
            shared_ids={'C6_BASELINE','C6_RESOURCES','C6_PRODUCTION_TOOL','C6_HISTORICAL_TOOL','C6_CONTRACTS'}
            s['dependencies']=[d for d in deps if d in own_ids or d in shared_ids]
            if not s['dependencies']:
                s['dependencies']=['C6_BASELINE','C6_CONTRACTS']
            ev=s.pop('evidence',None)
            ev=s.get('evidence_paths', [ev] if ev else [])
            s['evidence_paths']=[local_path(e,x) for x in ev]
            s['expected_outputs']=[local_path(e,x) for x in s.get('expected_outputs',ev)]
            s['terminal_or_pause_reason']=s.get('terminal_or_pause_reason') or s.get('reason','')
            if not s['terminal_or_pause_reason'] and s['run_id'].endswith('EXACT_14G_READBACK'):
                s['terminal_or_pause_reason']=('Completed comparison against the actually serialized .14g initial p/T '
                    'fields meets the executed-input readback contract. The separate ideal unrounded Gaussian '
                    'strict initialization FAIL is preserved; this PASS is not that ideal-input gate.')
            s['command']=s.get('command',f"See {local_path(e,s.get('command_source','REPORT_KO.md'))}")
            rid=s['run_id']
            extra=[]
            if rid.endswith('ACTUAL_TARGET_MESH'):
                extra=['C6_PRODUCTION_TOOL',f'C6_GEOMETRY_{e}_complete_gas_metal_partition']
            elif rid.endswith('ACTUAL_3D_COLD'):
                extra=[f'{e.upper()}_ACTUAL_TARGET_MESH','C6_PRODUCTION_TOOL']
            elif rid.endswith('ACTUAL_TWOWAY_FSI'):
                extra=['GCL_ALE_VERIFY',f'{e.upper()}_ACTUAL_3D_COLD']
            elif rid.endswith('HOT_AUTONOMOUS'):
                extra=[f'{e.upper()}_ACTUAL_3D_COLD']
            elif rid.endswith('THRUST_LIFE'):
                extra=[f'{e.upper()}_HOT_AUTONOMOUS']
            s['dependencies']=list(dict.fromkeys(s['dependencies']+extra))
            nodes.append(s)
    node('GCL_ALE_VERIFY',['C6_PRODUCTION_TOOL','C6_CONTRACTS'],
        ['TOOL_BLOCKED','NOT_ASSESSED','UNDETERMINED','NOT_APPLICABLE'],
        'No eligible production moving-mesh/adapter setup. Fixed-mesh tube result does not prove GCL/ALE. Sliding rotor and deforming-reed claims blocked.',
        ['Shared/C6_Verification/predeclared_gates.json','Shared/C6_Verification/common_interfaces.json'])
    node('C6_SYNTHETIC_THERMAL',['C6_RESOURCES','C6_CONTRACTS'],
        ['COMPLETED','PASS','APPLICABLE','NOT_APPLICABLE'],
        'Six native CalculiX2.20 conduction/expansion mathematical coupons; no actual engine materials/loads or lifetime claim.',
        ['Turbojet/C6_Verification/geometry/structure/REPORT_KO.md','Turbojet/C6_Verification/independent_checks/thermal_coupon_replay.json'],
        'See resource_pilot/jobs/C6_STRUCT_THERMAL_SYNTAX_FIX.json',1800)
    node('C6_INDEPENDENT_REPLAY',['C6_BASELINE','C6_HISTORICAL_TOOL','C6_SYNTHETIC_THERMAL'],
        ['COMPLETED','INSUFFICIENT','CONDITIONAL','NOT_AVAILABLE'],
        'Independent parsers/equations confirm scoped PASS and FAIL separately. Overall engine accuracy is not established.',
        ['Shared/C6_Verification/independent_checks/independent_summary.json','Shared/C6_Verification/independent_checks/REPORT_KO.md'],
        'See engine independent_checks/REPORT_KO.md commands')
    ids={n['run_id'] for n in nodes}
    if len(ids)!=len(nodes): raise RuntimeError('Duplicate node IDs')
    missing_deps=[(n['run_id'],d) for n in nodes for d in n['dependencies'] if d not in ids]
    if missing_deps: raise RuntimeError(missing_deps)
    empty_reasons=[n['run_id'] for n in nodes if not str(n.get('terminal_or_pause_reason','')).strip()]
    if empty_reasons: raise RuntimeError({'empty_terminal_or_pause_reasons':empty_reasons})
    active=[n['run_id'] for n in nodes if n['execution'] in ['PENDING','READY','RUNNING']]
    missing_evidence=[(n['run_id'],p) for n in nodes for p in n['evidence_paths'] if not (ROOT/p).exists()]
    state=dict(generated_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        baseline_commit=base['actual_commit'],schema='c6.status.v1',nodes=nodes,
        active_nodes=active,missing_evidence_paths=missing_evidence,empty_terminal_or_pause_reasons=empty_reasons,
        initial_campaign_execution_inventory_terminal=not active and not missing_evidence,
        note='Terminal inventory does not mean numerical/model PASS. Astra final acceptance is separately recorded in review_log. No completion percentage.')
    write('progress_state.json',state)
    write('new_execution_gates.json',dict(baseline_commit=base['actual_commit'],
        historical_separate='historical_gates.json',
        aggregation='No pass count or percentage; nodes retain four independent status strings.',
        gates=[{k:n.get(k) for k in ['run_id']+FIELDS+['evidence_paths','terminal_or_pause_reason']} for n in nodes]))
    lines=['분기별 상태는 실행·수치·모델 적용·실험 검증을 분리한다. 아래 표는 상세 JSON의 탐색용이며 성공률을 계산하지 않는다.','',
        '| 분기 | 실행 | 수치 | 모델 적용 | 실험 검증 | 근거 |','|---|---|---|---|---|---|']
    for n in nodes:
        ep=n['evidence_paths'][0] if n['evidence_paths'] else ''
        lines.append('| '+ ' | '.join([n['run_id']]+[n[f] for f in FIELDS]+[f'[{Path(ep).name}](../../{ep})'])+' |')
    (OUT/'STATUS_TABLE_KO.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'nodes':len(nodes),'active':active,'missing_evidence':missing_evidence}))

if __name__=='__main__': main()
