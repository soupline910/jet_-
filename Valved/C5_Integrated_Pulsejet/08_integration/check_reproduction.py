#!/usr/bin/env python3
"""Collect actual separate-process runs, compare numerical outputs and retain failures."""
import argparse,csv,hashlib,json,math,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[1]
ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--external',required=True);args=ap.parse_args()
for engine,external in [(ROOT.parent.name,args.external)]:
    root=REPO/engine/'C5_Integrated_Pulsejet';src=Path(external);out=root/'08_integration/reproduction_check';out.mkdir(exist_ok=True)
    result=json.loads((src/'reproduction_summary.json').read_text());assert result['execution_status']=='PASS'
    checks=[]
    a=json.loads((root/'02_system/results/results.json').read_text());b=json.loads((src/'system/results.json').read_text())
    primary={(r['candidate'],r['boundary']):r for r in a['cases']}
    for r in b['cases']:
        ref=primary[(r['candidate'],r['boundary'])]
        for key in ['fundamental_Hz','damped_fundamental_Hz','modal_decay_s_inv','initial_acoustic_energy_J','final_acoustic_energy_J',
                    'internal_loss_J','radiation_loss_J','maximum_pressure_perturbation_Pa','maximum_volume_flow_m3_s']:
            x,y=ref[key],r[key];tol=max(1e-9,1e-8*abs(x))
            checks.append(dict(section='system',item=r['candidate']+'__'+r['boundary']+':'+key,original=x,reproduced=y,absolute_error=abs(x-y),tolerance=tol,pass_=abs(x-y)<=tol))
    files=[]
    pairs=[('05_combustion_thermal/results','thermal'),('04_valve_structure/results/structure' if engine=='Valved' else '04_valve_structure/results','structure')]
    if engine=='Valved':pairs.append(('04_valve_structure/results','reed'))
    for orig,repl in pairs:
        for q in sorted((src/repl).glob('*.csv')):
            original=root/orig/q.name
            if not original.exists():continue
            # The same code/assumptions should reproduce static and dynamic CSVs exactly.
            x=hashlib.sha256(original.read_bytes()).hexdigest();y=hashlib.sha256(q.read_bytes()).hexdigest()
            files.append(dict(section=repl,name=q.name,original_sha256=x,reproduced_sha256=y,bytes_equal=x==y))
    for log in src.glob('*.log'):shutil.copy(log,out/log.name)
    result.update(numerical_scalar_checks=len(checks),numerical_scalar_failures=sum(not r['pass_'] for r in checks),
                  byte_compared_CSVs=len(files),byte_identical_CSVs=sum(r['bytes_equal'] for r in files),
                  numerical_comparison_status='PASS' if all(r['pass_'] for r in checks) and all(r['bytes_equal'] for r in files) else 'FAIL',
                  current_primary_solver_sha256=a['solver_sha256'],replayed_solver_sha256=b['solver_sha256'],
                  scope='Fresh processes, same released code and assumptions. Independent physical validation is not claimed. Scientific FAIL/INSUFFICIENT remain unchanged.')
    (out/'reproduction_summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    (out/'CSV_byte_comparison.json').write_text(json.dumps(files,indent=2)+'\n')
    with (out/'scalar_comparison.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(checks[0]));w.writeheader();w.writerows(checks)
    print(engine,{k:result[k] for k in ['execution_status','numerical_scalar_checks','numerical_scalar_failures','byte_identical_CSVs','byte_compared_CSVs','numerical_comparison_status']})
