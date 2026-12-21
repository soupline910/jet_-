#!/usr/bin/env python3
"""Summarize queued, bounded native retries and retain failure semantics."""
import hashlib
import json
from pathlib import Path
import re
from forensic_negative_T import values, extrema, NUM

HERE=Path(__file__).resolve().parents[1]
REPO=HERE.parents[1]
JOBS=REPO/'Shared/C6_Verification/resource_pilot/jobs'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    manifest=HERE/'postprocess/reproduction_cases_manifest.json'
    prepared=json.loads(manifest.read_text());rows=[]
    old=json.loads((HERE/'postprocess/negative_T_forensics.json').read_text())
    for case in prepared['cases']:
        cid=case['case_id'];folder=Path(case['path'])
        records=[]
        for p in JOBS.glob(cid+'*.json'):
            j=json.loads(p.read_text());records.append((p,j))
        records.sort(key=lambda x:(x[1].get('completed_step_log_markers',0),x[1].get('wall_s',0)))
        actual=next(((p,j) for p,j in reversed(records) if j.get('completed_step_log_markers',0)>0 and j.get('execution')!='RUNNING'),None)
        row={'case_id':cid,'single_factor_changes':case['changes'], 'job_records':[{'path':str(p.relative_to(REPO)),'sha256':sha(p),'execution':j.get('execution'),'returncode':j.get('returncode'),'completed_steps':j.get('completed_step_log_markers',0)} for p,j in records],
             'input_hashes_after_run':[], 'saved_fields':[], 'experimental_validation':'NOT_AVAILABLE','model_applicability':'CONDITIONAL'}
        for f in case['source_files']:
            p=folder/f['path'];h=sha(p)
            row['input_hashes_after_run'].append({'path':f['path'],'sha256':h,'prepared_sha256':f['sha256'],'unchanged_from_prepared':h==f['sha256']})
        if actual is None:
            row.update(execution='NOT_RUN_RESOURCE',numerical='NOT_ASSESSED',reason='No completed root-queued solver execution with accepted steps recorded. Launcher-only attempts are preserved separately.')
            rows.append(row);continue
        path,job=actual;logpath=REPO/job['log'];log=logpath.read_text();attempts=re.findall(r'^Time = ('+NUM+r')',log,re.M)
        negative=re.search(r'Negative initial temperature T0: ('+NUM+r')',log)
        fatal=float(negative[1]) if negative else None
        row.update(execution=job['execution'],numerical='FAIL' if fatal is not None or job.get('returncode') else 'INSUFFICIENT',
                   solver_job_record=str(path.relative_to(REPO)),wall_s=job.get('wall_s'),returncode=job.get('returncode'),completed_steps=job.get('completed_step_log_markers'),
                   process_group_peak_rss_sampled_bytes=job.get('process_group_peak_rss_sampled_bytes'),fatal_old_temperature_argument_K=fatal,
                   fatal_attempted_time_s=float(attempts[-1]) if fatal is not None and attempts else None,log_sha256=sha(logpath),
                   first_nonphysical_cell=None, first_nonphysical_temperature_time=None,
                   reason='Solver fatal is numerical failure. Exit0 alone or later failure would not qualify steady pressure recovery/conservation/GCI.')
        allsame=True;numeric_fields=0
        for d in sorted([p for p in folder.iterdir() if p.is_dir() and re.fullmatch(NUM,p.name) and float(p.name)>0],key=lambda p:float(p.name)):
            fields={}
            for name in ['T','p','rho','U','phi','k','omega','nut','alphat']:
                p=d/name
                if not p.is_file():continue
                h=sha(p);oldpath=Path(old['source_case'])/d.name/name
                equal=oldpath.is_file() and sha(oldpath)==h
                allsame=allsame and equal;numeric_fields+=1
                rec={'sha256':h,'bytes':p.stat().st_size,'same_source_time_and_bytes':equal}
                if name in ['T','p','rho']:
                    a=values(p.read_text(),'internalField')
                    if a:rec['cell_extrema']=extrema(a)
                fields[name]=rec
            row['saved_fields'].append({'time_s':float(d.name),'time_directory':d.name,'fields':fields})
        if cid=='C6_T_NEGT_EXACT':
            row['exact_failure_detection_matches_historical']=(row['completed_steps']==old['completed_steps'] and row['fatal_attempted_time_s']==old['fatal_detection']['attempted_time_s'] and fatal==old['fatal_detection']['temperature_argument_K'])
            row['historical_matching_saved_numeric_fields_count']=numeric_fields
            row['all_matching_saved_numeric_field_bytes_identical']=allsame
        rows.append(row)
    out={'prepared_manifest_sha256':sha(manifest),'cases':rows,'scope':__doc__,
         'producer_analysis_is_independent_checker':False,'temperature_clipping_or_reverse_flow_removal':False,
         'physical_redesign_or_operating_point_change':False,'eligible_pressure_recovery_results':0,'GCI_eligible':False,
         'source_collapse_cause':'Not uniquely identified by these bounded one-factor diagnostics. Failed states are not physical instability evidence.'}
    (HERE/'postprocess/retry_execution_summary.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(json.dumps([{k:r.get(k) for k in ['case_id','execution','numerical','wall_s','completed_steps','fatal_attempted_time_s','fatal_old_temperature_argument_K','exact_failure_detection_matches_historical','all_matching_saved_numeric_field_bytes_identical']} for r in rows],indent=2))


if __name__=='__main__':
    main()
