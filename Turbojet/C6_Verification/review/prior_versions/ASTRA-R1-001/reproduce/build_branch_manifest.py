#!/usr/bin/env python3
"""Build scoped execution/gate/provenance ledgers; never change C5 files."""
import collections
import datetime
import hashlib
import json
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parents[1]
REPO=HERE.parents[1]


def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda:stream.read(1048576),b''):h.update(block)
    return h.hexdigest()


def main():
    frozen=json.loads((HERE/'input_ledger.json').read_text())
    after=[]
    for item in frozen['entries']:
        p=REPO/item['path'];h=sha(p)
        after.append({'path':item['path'],'before_sha256':item['sha256'],'after_sha256':h,'unchanged':h==item['sha256']})
    checks={'run_id':'C6_T_INPUT_PRESERVATION','execution':'COMPLETED','numerical':'PASS' if all(c['unchanged'] for c in after) else 'FAIL',
            'model_applicability':'NOT_APPLICABLE','experimental_validation':'NOT_APPLICABLE','checks':after,
            'tracked_diff':subprocess.check_output(['git','diff','--name-only'],cwd=REPO,text=True).splitlines(),
            'scope':'Input/source files used by this branch; root full-repository preservation audit is separate'}
    (HERE/'postprocess/input_preservation.json').write_text(json.dumps(checks,indent=2)+'\n')
    results=json.loads((HERE/'postprocess/retry_execution_summary.json').read_text())
    commandbase='env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 '
    nodes=[]
    def add(runid,deps,ex,num,app,exp,evidence,command,why,deadline=180):
        hashes={}
        for p in [HERE/'qoi_contracts.json',HERE/'input_ledger.json']:
            hashes[str(p.relative_to(REPO))]=sha(p)
        nodes.append({'run_id':runid,'dependencies':deps,'input_hashes':hashes,'command':command,
                      'expected_outputs':evidence,'resource_deadline_s':deadline,'execution':ex,'numerical':num,
                      'model_applicability':app,'experimental_validation':exp,'evidence_paths':evidence,
                      'terminal_or_pause_reason':why})
    add('C6_T_IDENTITY',[],'COMPLETED','PASS','APPLICABLE','NOT_APPLICABLE',['input_ledger.json','postprocess/input_preservation.json'],
        'git rev-parse HEAD; read-only SHA256 audit','Specified baseline and frozen input fingerprint match; source files preserved.')
    add('C6_T_RAW_FORENSIC',['C6_T_IDENTITY'],'COMPLETED','FAIL','CONDITIONAL','NOT_AVAILABLE',
        ['postprocess/raw_source_hash_checks.json','postprocess/negative_T_forensics.json'],commandbase+'python Turbojet/C6_Verification/reproduce/forensic_negative_T.py',
        'Historical negative-T failure and transient deterioration retained; initial negative field and exact offending cell not established.')
    add('C6_T_MATCH_EXACT',['C6_T_IDENTITY'],'COMPLETED','PASS','CONDITIONAL','NOT_AVAILABLE',
        ['raw/matching/results.json','postprocess/matching_replay_comparison.json','logs/matching_execution.json'],
        commandbase+'timeout 180s python Turbojet/C5_Integrated_Core/02_system/integrated_solver.py --parameters Turbojet/C5_Integrated_Core/shared/parameters.json --out Turbojet/C6_Verification/raw/matching',
        'Exact numeric-block replay; original no-zero-shaft domain outcome retained, no measured maps.')
    add('C6_T_NOZZLE_ALGEBRA',['C6_T_IDENTITY'],'COMPLETED','PASS','APPLICABLE','NOT_APPLICABLE',['postprocess/nozzle_algebra_check.json'],
        commandbase+'python Turbojet/C5_Integrated_Core/02_system/verify_equations.py --out Turbojet/C6_Verification/postprocess/nozzle_algebra_check.json',
        'Original predeclared1e-12 analytic algebra/branch checks passed; not CFD or engine validation.')
    add('C6_T_ROOT_COORDINATES',['C6_T_MATCH_EXACT'],'COMPLETED','FAIL','CONDITIONAL','NOT_AVAILABLE',['postprocess/root_diagnostics.json','root_diagnostic_contract.json'],
        commandbase+'python Turbojet/C6_Verification/reproduce/root_diagnostics.py',
        'Historical13/27 strict coordinate FAIL persists; local one-cluster nonsingular conditioning and JSON roundtrip distinguish stopping error from serialization; global uniqueness not proven.')
    add('C6_T_S3_S4',['C6_T_MATCH_EXACT'],'COMPLETED','INSUFFICIENT','CONDITIONAL','NOT_AVAILABLE',['postprocess/S3_to_S4_feed_diagnostics.json','raw/matching/common_interface_state_packet.json'],
        commandbase+'python Turbojet/C6_Verification/reproduce/feed_diagnostics.py',
        'Actual saved S3 static/swirl exposed. No validated recovery, local distribution, angular-momentum or wall-torque closure; no new operating point.')
    for row in results['cases']:
        cid=row['case_id'];deps=['C6_T_RAW_FORENSIC','C6_T_NOZZLE_ALGEBRA']
        if cid!='C6_T_NEGT_EXACT':deps.append('C6_T_NEGT_EXACT')
        add(cid,deps,row['execution'],row['numerical'],'CONDITIONAL','NOT_AVAILABLE',
            ['postprocess/reproduction_cases_manifest.json','postprocess/retry_execution_summary.json']+[r['path'] for r in row['job_records']],
            'Root queue: python Shared/C6_Verification/tools/run_job.py ... -- bash Turbojet/C6_Verification/reproduce/run_selected_case.sh Turbojet/C6_Verification/cases/'+cid,
            row['reason'],1800)
    add('C6_T_CFD_REFINEMENT',['C6_T_NEGT_EXACT','C6_T_NEGT_DT_HALF','C6_T_NEGT_OUTER4'],'MISSING_INPUT','INSUFFICIENT','CONDITIONAL','NOT_AVAILABLE',
        ['REPORT_KO.md','historical_gates.json'],'Not executed: requires accepted positive/conservative iterative/time-qualified cold fields before systematic3-grid refinement.',
        'No eligible CFD result; no observed order or GCI is computed.',1800)
    add('C6_T_ROTATING_TARGET',['C6_T_S3_S4'],'MISSING_INPUT','NOT_ASSESSED','UNDETERMINED','NOT_AVAILABLE',['MISSING_INPUT_KO.md','geometry/'],
        'Not executed: require actual map/load/interface periodicity and geometry audit; sliding target additionally requires GCL_ALE_VERIFY.',
        'Actual rotating-stage target/deck and measured maps not supplied; stationary wedge is not rotor CFD.',1800)
    add('C6_T_HOT_TARGET',['C6_T_MATCH_EXACT','C6_T_S3_S4'],'MISSING_INPUT','NOT_ASSESSED','UNDETERMINED','NOT_AVAILABLE',['MISSING_INPUT_KO.md'],
        'Not executed: require actual fuel/injector/mechanism validity/heat/material/flow boundaries.',
        'Missing actual fuel/atomization/flame/metal heat input, no premixed-gas replacement or life claim.',1800)
    add('C6_T_GCL_ALE_VERIFY',['C6_T_IDENTITY'],'MISSING_INPUT','NOT_ASSESSED','UNDETERMINED','NOT_APPLICABLE',['qoi_contracts.json','REPORT_KO.md'],
        'Not executed for a moving target: no admissible actual sliding/deforming Turbojet target has been selected.',
        'Stationary branch uses w=0; no moving-mesh claim. A future moving target must first pass the explicit GCL/uniform-state contract.',1800)
    counts={field:dict(collections.Counter(n[field] for n in nodes)) for field in ['execution','numerical','model_applicability','experimental_validation']}
    out={'schema':'c6.turbojet.branch_execution_manifest.v1','generated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
         'baseline_commit':'4074f119b0a5ab248ac49bd7eab3a0234c9f9a41','owner':'c6_turbojet','nodes':nodes,'status_string_counts':counts,
         'historical_gates':'historical_gates.json','independent_checker':'independent_checks/ owned by separate V&V agent',
         'review_owner':'root requested separate gpt-6-astra/high review; no review PASS inferred here',
         'completion_definition':'All producer branches terminal or explicitly blocked with scoped reason; COMPLETED is not physical PASS.'}
    (HERE/'completion_manifest.json').write_text(json.dumps(out,indent=2)+'\n')
    gates=[{'id':'exact_low_order_replay','status':'PASS','scope':'producer arithmetic replay only','evidence':'postprocess/matching_replay_comparison.json'},
           {'id':'local_root_coordinates_strict','status':'FAIL','scope':'original strict coordinate criterion retained13/27','evidence':'postprocess/root_diagnostics.json'},
           {'id':'S3_S4_momentum_static_feed','status':'INSUFFICIENT','scope':'no recovery/momentum closure','evidence':'postprocess/S3_to_S4_feed_diagnostics.json'},
           {'id':'nominal_zero_external_shaft','status':'FAIL','scope':'declared nominal search range only','evidence':'raw/matching/results.json'}]
    for r in results['cases']:gates.append({'id':r['case_id'],'status':r['numerical'],'execution':r['execution'],'scope':'bounded stationary cold numerical diagnostic','evidence':'postprocess/retry_execution_summary.json'})
    (HERE/'new_execution_gates.json').write_text(json.dumps({'schema':'c6.turbojet.new_gates.v1','gates':gates,'aggregation':'Count status strings only; bool/numeric fields are evidence, not gates.'},indent=2)+'\n')
    excluded={'artifact_manifest.json'}
    files=[]
    for p in sorted(HERE.rglob('*')):
        rel=p.relative_to(HERE)
        if not p.is_file() or p.is_symlink() or rel.parts[0] in ['geometry','independent_checks'] or '__pycache__' in rel.parts or str(rel) in excluded:continue
        files.append({'path':str(rel),'bytes':p.stat().st_size,'sha256':sha(p)})
    (HERE/'artifact_manifest.json').write_text(json.dumps({'scope':'Turbojet producer C6 artifacts only; geometry and independent_checks have separate owners/manifests','files':files,'count':len(files),'bytes':sum(f['bytes'] for f in files)},indent=2)+'\n')
    print(json.dumps({'nodes':len(nodes),'counts':counts,'artifacts':len(files),'preserved_inputs':all(c['unchanged'] for c in after)},indent=2))


if __name__=='__main__':
    main()
