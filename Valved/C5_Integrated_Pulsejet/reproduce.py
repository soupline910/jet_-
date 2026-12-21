#!/usr/bin/env python3
"""Reproduce the local review. Calculation outputs go to a new directory."""
import argparse, hashlib, json, os, subprocess, sys, tempfile, time
from pathlib import Path

ROOT=Path(__file__).resolve().parent

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--mode',choices=['check','numerics','cfd'],default='check')
    ap.add_argument('--out',type=Path,help='New output directory for numerical reproduction')
    a=ap.parse_args()
    if a.mode=='check':
        return subprocess.call([sys.executable,str(ROOT/'08_integration/finalize_manifest.py'),'--verify'])
    if a.mode=='cfd':
        if not a.out:ap.error('--mode cfd requires --out NEW_EXTERNAL_DIRECTORY')
        if a.out.resolve()==ROOT.resolve() or ROOT.resolve() in a.out.resolve().parents:
            ap.error('--out must be outside the review package')
        print('Requires OpenFOAM v1912. Existing cases are preserved; raw CFD goes to the fresh external directory.')
        return subprocess.call([sys.executable,str(ROOT/'03_gas_exchange/run_cold.py'),'--output-root',str(a.out)],cwd=ROOT)
    target=a.out or Path(tempfile.mkdtemp(prefix=ROOT.parent.name.lower()+'-p5-replay-'))
    if target.resolve()==ROOT.resolve() or ROOT.resolve() in target.resolve().parents:
        ap.error('--out must be outside the review package, to preserve its manifest')
    target.mkdir(parents=True,exist_ok=True)
    shared=ROOT/'shared/parameters.json'
    p=json.loads(shared.read_text())
    env=os.environ.copy()
    env.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',MPLBACKEND='Agg')
    jobs=[('system',[sys.executable,str(ROOT/'02_system/acoustic_network.py'),'--parameters',str(shared),'--out',str(target/'system')]),
          ('thermal',[sys.executable,str(ROOT/'05_combustion_thermal/combustion_thermal_model.py'),'--parameters',str(shared),'--acoustic-dir',str(target/'system'),'--acoustic-code',str(ROOT/'02_system/acoustic_network.py'),'--out',str(target/'thermal')]),
          ('structure',[sys.executable,str(ROOT/'04_valve_structure/code/structure_screen.py'),'--input',str(ROOT/'04_valve_structure/inputs'/('tube_structure_model.json' if p['engine_kind']=='valved' else 'structure_model.json')),'--shared',str(shared),'--out',str(target/'structure')])]
    if p['engine_kind']=='valved':
        jobs.append(('reed',[sys.executable,str(ROOT/'04_valve_structure/code/reed_model.py'),'--shared',str(shared),'--network-csv',str(target/'system/minimum_change__fixed_open.csv'),'--network-upstream-column','valve_upstream_p_prime_Pa','--network-downstream-column','valve_downstream_p_prime_Pa','--network-interfaces',str(target/'system/minimum_change__fixed_open__interfaces.json'),'--out',str(target/'reed')]))
    rows=[]
    for name,argv in jobs:
        t=time.time()
        with (target/(name+'.log')).open('w') as log:
            r=subprocess.run(argv,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
        rows.append(dict(stage=name,command=argv,exit_code=r.returncode,wall_seconds=time.time()-t))
        print(json.dumps(rows[-1]),flush=True)
        if r.returncode: break
    result=dict(parameters_sha256=hashlib.sha256(shared.read_bytes()).hexdigest(),engine_kind=p['engine_kind'],output=str(target),
                execution_status='PASS' if all(r['exit_code']==0 for r in rows) and len(rows)==len(jobs) else 'FAIL',
                note='Execution completion is separate from scientific gates; FAIL/INSUFFICIENT in reproduced results are preserved.',stages=rows)
    (target/'reproduction_summary.json').write_text(json.dumps(result,indent=2)+'\n')
    return int(result['execution_status']!='PASS')

if __name__=='__main__':raise SystemExit(main())
