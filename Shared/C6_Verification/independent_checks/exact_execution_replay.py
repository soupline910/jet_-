#!/usr/bin/env python3
"""Transitive independent raw-QOI proof for newly executed exact cases."""
import csv
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import raw_field_replay as reader

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]

def sha(path):
    with path.open('rb')as f:
        value=hashlib.file_digest(f,'sha256').hexdigest()
        if hasattr(os,'posix_fadvise'):os.posix_fadvise(f.fileno(),0,0,os.POSIX_FADV_DONTNEED)
        return value

def main():
    assert sha(HERE/'NEW_EXECUTION_CONTRACT.json')==(HERE/'NEW_EXECUTION_CONTRACT.sha256').read_text().split()[0]
    for engine,run_id in [('Valveless','C6_VL_EXACT_COARSE'),('Valved','C6_V_EXACT_COARSE')]:
        jobp=REPO/'Shared/C6_Verification/resource_pilot/jobs'/(run_id+'.json')
        if not jobp.exists():continue
        job=json.loads(jobp.read_text())
        if job['execution']=='RUNNING':continue
        out=REPO/engine/'C6_Verification/independent_checks'
        original=REPO/engine/'C5_Integrated_Pulsejet/03_gas_exchange/cfd/cases/coarse'
        target=REPO/engine/'C6_Verification/cases/exact_coarse'
        proof={row['path']:row['sha256']for row in csv.DictReader((out/'consumed_files.csv').open())}
        rows=[];times=sorted([p for p in original.iterdir()if reader.numeric_time(p)is not None],key=lambda x:float(x.name))
        for time in times:
            for name in ['p','T','U','rho','phi']:
                old=time/name
                if not old.exists():continue
                rel=str(old.relative_to(REPO));expected=proof[rel]
                new=target/time.name/name
                actual=sha(new)if new.exists()else None
                rows.append({'relative_path':str(new.relative_to(target)),'new_sha256':actual,'prior_independent_raw_sha256':expected,'status':'PASS'if actual==expected else 'FAIL'})
        inputs=[]
        for sub in ['constant','system']:
            for old in sorted((original/sub).rglob('*')):
                if old.is_file():
                    rel=old.relative_to(original);new=target/rel
                    inputs.append({'relative_path':str(rel),'status':'PASS' if new.exists()and sha(old)==sha(new) else 'FAIL'})
        for name in ['case_manifest.json','initial_profile.json','0/p','0/T','0/U']:
            inputs.append({'relative_path':name,'status':'PASS'if sha(original/name)==sha(target/name)else'FAIL'})
        with (out/'exact_execution_hashes.csv').open('w',newline='')as f:
            writer=csv.DictWriter(f,list(rows[0]));writer.writeheader();writer.writerows(rows)
        prior=json.loads((out/'coarse_replay.json').read_text())
        direct=json.loads((out/'source_h_storage.json').read_text())['cases'][0]
        log=REPO/job['log'];text=log.read_text(errors='replace')
        fields_match=all(row['status']=='PASS'for row in rows);inputs_match=all(row['status']=='PASS'for row in inputs)
        valid=fields_match and inputs_match and len(rows)==2003 and text.count('ExecutionTime =')==10000 and job['returncode']==0
        result={'schema':'C6-independent-exact-execution-v1','utc':datetime.now(timezone.utc).isoformat(),'engine':engine,'run_id':run_id,
                'four_statuses':{'execution':'COMPLETED'if valid else'FAILED','numerical':prior['four_statuses']['numerical']if valid else'INSUFFICIENT','model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE'},
                'candidate':'minimum_change','raw_field_files_compared':len(rows),'all_match_prior_independently_parsed_raw':fields_match,
                'original_input_file_comparisons':inputs,'all_inputs_match':inputs_match,
                'actual_completed_step_markers':text.count('ExecutionTime ='),'native_returncode':job['returncode'],'final_time_s':float(job['last_logged_time']),
                'prior_independent_QOIs_applicable_by_byte_identity':valid,'prior_replay_sha256':sha(out/'coarse_replay.json'),
                'forwarded_independent_historical_QOIs':prior['calculated'],'forwarded_independent_direct_h_QOIs':direct,
                'contract_sha256':sha(HERE/'NEW_EXECUTION_CONTRACT.json'),'code_sha256':sha(Path(__file__)),'job_record_sha256':sha(jobp),'log_sha256':sha(log),
                'scope':'New solver execution and exact saved-field reproduction verified; all QOIs inherit previous independent numerical integration by identical raw/input bytes. Historical acoustic FAIL preserved; no actual hardware or experimental validation.'}
        (out/'exact_execution_replay.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        print(json.dumps({'engine':engine,'fields':len(rows),'match':fields_match,'inputs_match':inputs_match,'four_statuses':result['four_statuses']}))

if __name__=='__main__':main()
