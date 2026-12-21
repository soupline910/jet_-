#!/usr/bin/env python3
"""Independent target adapter for new numerical diagnostic engine cases."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import resource
import time
import raw_field_replay as independent

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--engine',required=True,choices=['Valveless','Valved']);ap.add_argument('cases',nargs='+');args=ap.parse_args()
    assert sha(HERE/'NEW_EXECUTION_CONTRACT.json')==(HERE/'NEW_EXECUTION_CONTRACT.sha256').read_text().split()[0]
    independent.parser_selfcheck()
    for name in args.cases:
        case=REPO/args.engine/'C6_Verification/cases'/name
        jobs=[]
        for path in (REPO/'Shared/C6_Verification/resource_pilot/jobs').glob('*.json'):
            d=json.loads(path.read_text())
            if str(case.relative_to(REPO)) in '\n'.join(d.get('command',[])):jobs.append((path,d))
        if not jobs or any(d['execution']=='RUNNING'for _,d in jobs):
            print(json.dumps({'case':name,'state':'not yet terminal; no raw inspection'}),flush=True);continue
        selected=next(((p,d)for p,d in jobs if d.get('returncode')==0 and d.get('completed_step_log_markers') in [10000,20000]),None)
        if selected is None:
            print(json.dumps({'case':name,'state':'no completed full-window native execution; not replayed'}),flush=True);continue
        jobp,job=selected
        out=REPO/args.engine/'C6_Verification/independent_checks/new_cases'/name;out.mkdir(parents=True,exist_ok=True)
        evidence=independent.Evidence(args.engine,out)
        started=time.monotonic()
        try:result=independent.process_case(args.engine,name,evidence,out,case_override=case,direct_h=True)
        finally:evidence.close()
        control=(case/'system/controlDict').read_text();solution=(case/'system/fvSolution').read_text()
        effective={'deltaT_s':float(re.search(r'\bdeltaT\s+([^;]+)',control)[1]),
                   'endTime_s':float(re.search(r'\bendTime\s+([^;]+)',control)[1]),
                   'PIMPLE_outer_correctors':int(re.search(r'\bnOuterCorrectors\s+(\d+)',solution)[1])}
        preparation=json.loads((case/'c6_preparation_manifest.json').read_text())
        input_checks=[{'path':row['path'],'match_prepared_sha256':sha(case/row['path'])==row['prepared_sha256']}for row in preparation['files']]
        direct=result['calculated']['direct_h_relative_initial_acoustic']
        result['gates']['source_h_acoustic_scale_energy']='PASS'if direct<=.01 else'FAIL'
        relevant=[result['gates'][x]for x in ['mass','final_half_mass','conventional_energy','acoustic_scale_energy','saved_serialization_exact','source_h_acoustic_scale_energy']]
        result['four_statuses']['numerical']='PASS'if all(x=='PASS'for x in relevant)and all(x['match_prepared_sha256']for x in input_checks)else'FAIL'
        result.update(schema='C6-independent-new-cold-case-v1',utc=datetime.now(timezone.utc).isoformat(),
                      effective_discretization=effective,copied_historical_manifest_is_source_record=True,
                      numerical_scope='Frozen mass/gross, conventional energy/gross, historical acoustic1%, direct-h acoustic1%, executed saved serialization and prepared-input hashes. Strict unrounded-ideal initialization FAIL remains separate; this scoped PASS is not an all-check or engineering PASS.',
                      prepared_inputs_sha_checks=input_checks,
                      provenance={'new_consumed_file_counts':evidence.counts,'original_source_manifest_hashes':evidence.manifest_hashes,
                                  'note':'New C6 field hashes are recorded in consumed_files.csv; they are a new result version, not expected to exist in original C5 raw manifest.',
                                  'job_record_path':str(jobp.relative_to(REPO)),'job_record_sha256':sha(jobp),
                                  'prepared_manifest_sha256':sha(case/'c6_preparation_manifest.json'),
                                  'checker_sha256':sha(Path(__file__)),'independent_parser_formula_sha256':sha(HERE/'raw_field_replay.py'),
                                  'contract_sha256':sha(HERE/'NEW_EXECUTION_CONTRACT.json')},
                      resource={'wall_seconds':time.monotonic()-started,'checker_max_rss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
        (out/'replay.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        print(json.dumps({'engine':args.engine,'case':name,'effective':effective,'historical_R_acoustic':result['calculated']['gauge_energy_error_relative_initial_linear_acoustic_energy'],
                          'direct_h_acoustic':direct,'four_statuses':result['four_statuses']}),flush=True)

if __name__=='__main__':main()
