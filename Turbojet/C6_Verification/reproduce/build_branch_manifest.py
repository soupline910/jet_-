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
    def add(runid,deps,ex,num,app,exp,evidence,command,why,deadline=180,blocker=None,dependency_evidence=None):
        hashes={}
        for p in [HERE/'qoi_contracts.json',HERE/'input_ledger.json']:
            hashes[str(p.relative_to(REPO))]=sha(p)
        nodes.append({'run_id':runid,'dependencies':deps,'input_hashes':hashes,'command':command,
                      'expected_outputs':evidence,'resource_deadline_s':deadline,'execution':ex,'numerical':num,
                      'model_applicability':app,'experimental_validation':exp,'evidence_paths':evidence,
                      'terminal_or_pause_reason':why,'typed_blocker':blocker,
                      'dependency_evidence':dependency_evidence or {}})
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
    prerequisite_blocker={'type':'FAILED_GENERATED_NUMERICAL_PREREQUISITES',
        'blocked_action':'GCI/Richardson estimate and a new qualified systematic-grid refinement campaign',
        'missing_generated_artifacts':['Accepted finite-positive conservative cold solution','Separated iterative and temporal error qualification','At least3 valid systematic spatial levels with eligible observed order'],
        'hardware_or_user_geometry_missing':False,'resource_admission_denied':False,'budget_exhaustion_claimed':False,
        'owner':'analysis team; generated numerical prerequisites, not user hardware input'}
    eligibility={'run_id':'C6_T_CFD_REFINEMENT','scope':'Completed eligibility audit only; no GCI estimate and no new spatial-refinement run',
        'execution':'COMPLETED','numerical':'INSUFFICIENT','model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE',
        'eligibility_status':'GCI_INELIGIBLE','GCI_estimate':None,'observed_order':None,
        'dependency_results':[{'run_id':r['case_id'],'execution':r['execution'],'numerical':r['numerical']} for r in results['cases']],
        'historical_spatial_levels':'Three original levels for each of3 geometries all failed;9failed solves do not supply a qualified3-level sequence.',
        'preconditions':{'complete_finite_positive_solution':'FAIL','conservation_and_stationarity_qualified':'NOT_ASSESSED','separated_time_and_iterative_errors':'NOT_ASSESSED','valid_systematic_spatial_levels':'INSUFFICIENT'},
        'typed_blocker':prerequisite_blocker,
        'source_evidence':{'retry_execution_summary.json':sha(HERE/'postprocess/retry_execution_summary.json'),'historical_gates.json':sha(HERE/'historical_gates.json')},
        'reason':'Failed upstream generated solutions make GCI ineligible. This completed audit does not claim missing supplied CAD, an admission denial, or exhausted campaign budget.'}
    (HERE/'postprocess/GCI_eligibility.json').write_text(json.dumps(eligibility,indent=2)+'\n')
    add('C6_T_CFD_REFINEMENT',['C6_T_NEGT_EXACT','C6_T_NEGT_DT_HALF','C6_T_NEGT_OUTER4'],'COMPLETED','INSUFFICIENT','CONDITIONAL','NOT_AVAILABLE',
        ['postprocess/GCI_eligibility.json','postprocess/retry_execution_summary.json','historical_gates.json'],
        'Read-only eligibility audit of existing failed solutions; no solver or GCI/Richardson estimate is executed.',
        'Eligibility audit completed: GCI_INELIGIBLE because generated positive/conservative, iterative/time-qualified and systematic-grid prerequisites are not established.',180,
        blocker=prerequisite_blocker,dependency_evidence={r['case_id']:'postprocess/retry_execution_summary.json' for r in results['cases']})
    add('C6_T_ROTATING_TARGET',['C6_T_S3_S4','C6_PRODUCTION_TOOL'],'MISSING_INPUT','NOT_ASSESSED','UNDETERMINED','NOT_AVAILABLE',['MISSING_INPUT_KO.md','geometry/'],
        'Not executed: require actual map/load/interface periodicity and geometry audit; sliding target additionally requires GCL_ALE_VERIFY.',
        'Actual measured maps/load/NGV/seal data are absent; supplied CAD is not missing. A separate unprepared production/mesh pipeline also remains; stationary wedge is not rotor CFD.',1800,
        blocker={'type':'MISSING_HARDWARE_AND_MODEL_DATA','missing_data':['Actual compressor/turbine maps','NGV/seal/support/load data'],
                 'secondary_generated_prerequisites':['Verified actual-domain interface/periodicity and mesh/deck pipeline'],
                 'additional_dependency_if_sliding':'C6_T_GCL_ALE_VERIFY','input_geometry_missing':False,'resource_admission_denied':False,'budget_exhaustion_claimed':False},
        dependency_evidence={'C6_T_S3_S4':'postprocess/S3_to_S4_feed_diagnostics.json','C6_PRODUCTION_TOOL':'Shared/C6_Verification/tool_lock.json'})
    add('C6_T_HOT_TARGET',['C6_T_MATCH_EXACT','C6_T_S3_S4','C6_PRODUCTION_TOOL'],'MISSING_INPUT','NOT_ASSESSED','UNDETERMINED','NOT_AVAILABLE',['MISSING_INPUT_KO.md'],
        'Not executed: require actual fuel/injector/mechanism validity/heat/material/flow boundaries.',
        'Missing actual fuel/atomization/flame/metal heat input, no premixed-gas replacement or life claim.',1800,
        blocker={'type':'MISSING_HARDWARE_AND_MODEL_DATA','missing_data':['Actual fuel/injector and operating composition','Mechanism validity and flame response','Gas/metal heat and material boundaries'],
                 'input_geometry_missing':False,'resource_admission_denied':False,'budget_exhaustion_claimed':False},
        dependency_evidence={'C6_T_MATCH_EXACT':'raw/matching/results.json','C6_T_S3_S4':'postprocess/S3_to_S4_feed_diagnostics.json','C6_PRODUCTION_TOOL':'Shared/C6_Verification/tool_lock.json'})
    moving_blocker={'type':'UNPREPARED_ADOPTED_MOVING_MESH_VERIFICATION_PATH',
        'tool':'OpenCFD v2512 production candidate or a separately prepared and regression-qualified supported alternative',
        'attempted_tool_route':'The common v2512 catalogue was accessed; the recorded distribution request returned proxy403. No production installation/build or supported-alternative adoption/regression path was completed.',
        'missing_generated_artifacts':['Admissible prescribed-motion native verification deck','Actual solver discrete mesh/swept-face flux outputs and cell GCL audit','Uniform-state drift result with frozen nonzero references and time scheme'],
        'owner':'analysis team; moving verification fixture/tool/deck preparation',
        'campaign_scope_decision':'Moving verification was not prepared or executed in this bounded stationary/history campaign; this is unfinished analyst verification, not a measured resource denial.',
        'input_geometry_missing':False,'hardware_input_missing_for_this_fixture':False,'resource_admission_denied':False,'budget_exhaustion_claimed':False}
    add('C6_T_GCL_ALE_VERIFY',['C6_T_IDENTITY','C6_PRODUCTION_TOOL'],'TOOL_BLOCKED','NOT_ASSESSED','UNDETERMINED','NOT_APPLICABLE',
        ['qoi_contracts.json','REPORT_KO.md','Shared/C6_Verification/tool_lock.json','Shared/C6_Verification/resource_probe/v2512_distribution_access.json'],
        'NOT_EXECUTED: adopted native moving-mesh verification tool/deck path and generated discrete GCL/uniform-state evidence remain unprepared.',
        'Moving-mesh GCL/uniform verification was not executed. The adopted production path and prescribed-motion fixture are unprepared; supplied CAD or hardware input is not the blocker, and no resource-budget denial is claimed. Future sliding/deforming claims remain blocked.',1800,
        blocker=moving_blocker,dependency_evidence={'C6_T_IDENTITY':'input_ledger.json','C6_PRODUCTION_TOOL':'Shared/C6_Verification/resource_probe/v2512_distribution_access.json'})
    counts={field:dict(collections.Counter(n[field] for n in nodes)) for field in ['execution','numerical','model_applicability','experimental_validation']}
    out={'schema':'c6.turbojet.branch_execution_manifest.v1','generated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
         'baseline_commit':'4074f119b0a5ab248ac49bd7eab3a0234c9f9a41','owner':'c6_turbojet','nodes':nodes,'status_string_counts':counts,
         'historical_gates':'historical_gates.json','independent_checker':'independent_checks/ owned by separate V&V agent',
         'external_dependencies':{'C6_PRODUCTION_TOOL':{'manifest':'Shared/C6_Verification/progress_state.json','evidence':['Shared/C6_Verification/tool_lock.json','Shared/C6_Verification/resource_probe/v2512_distribution_access.json']}},
         'review_owner':'root requested separate gpt-6-astra/high review; no review PASS inferred here',
         'completion_definition':'All producer branches terminal or explicitly blocked with scoped reason; COMPLETED is not physical PASS.'}
    (HERE/'completion_manifest.json').write_text(json.dumps(out,indent=2)+'\n')
    gates=[{'id':'exact_low_order_replay','status':'PASS','scope':'producer arithmetic replay only','evidence':'postprocess/matching_replay_comparison.json'},
           {'id':'local_root_coordinates_strict','status':'FAIL','scope':'original strict coordinate criterion retained13/27','evidence':'postprocess/root_diagnostics.json'},
           {'id':'S3_S4_momentum_static_feed','status':'INSUFFICIENT','scope':'no recovery/momentum closure','evidence':'postprocess/S3_to_S4_feed_diagnostics.json'},
           {'id':'nominal_zero_external_shaft','status':'FAIL','scope':'declared nominal search range only','evidence':'raw/matching/results.json'}]
    for r in results['cases']:gates.append({'id':r['case_id'],'status':r['numerical'],'execution':r['execution'],'scope':'bounded stationary cold numerical diagnostic','evidence':'postprocess/retry_execution_summary.json'})
    gates.extend([{'id':'GCI_eligibility_audit','status':'INSUFFICIENT','execution':'COMPLETED','scope':'Completed eligibility decision: GCI_INELIGIBLE; no numerical estimate','evidence':'postprocess/GCI_eligibility.json'},
                  {'id':'GCL_ALE_verification','status':'NOT_ASSESSED','execution':'TOOL_BLOCKED','scope':'Unprepared adopted production/moving verification path and generated fixture; no user-CAD or resource-denial claim','evidence':'completion_manifest.json','node_run_id':'C6_T_GCL_ALE_VERIFY'}])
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
