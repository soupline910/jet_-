#!/usr/bin/env python3
"""Run independently authored replayers against current frozen producer data."""
from pathlib import Path
import argparse,os,subprocess,sys

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;REPO=ROOT.parents[1]
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--skip-fresh-blender',action='store_true');parser.add_argument('--without-cfd',action='store_true');parser.add_argument('--check-manifest',action='store_true');args=parser.parse_args()
    env=os.environ|{'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
    def run(command,log):
        with (HERE/log).open('w') as f:result=subprocess.run(command,stdout=f,stderr=subprocess.STDOUT,env=env)
        if result.returncode:raise SystemExit(str(command)+' failed; see '+str(HERE/log))
    if args.check_manifest:
        run([sys.executable,str(HERE/'verify_hashes.py'),'--check-existing'],'manifest_check.log');return
    if not args.skip_fresh_blender:
        source=REPO/ROOT.parent.name/('02_valved_concept.blend' if ROOT.parent.name=='Valved' else '01_valveless_concept.blend')
        run(['blender','--threads','1','--factory-startup','--background',str(source),'--python',str(HERE/'extract_blend_independent.py'),'--',str(HERE/'baseline_saved_mesh.json.gz')],'baseline_blender_read.log')
        for path in sorted((ROOT/'06_geometry/candidate').rglob('*.blend')):
            run(['blender','--threads','1','--factory-startup','--background',str(path),'--python',str(HERE/'extract_blend_independent.py'),'--',str(HERE/'saved_geometry'/(path.stem+'.json.gz'))],'saved_geometry/'+path.stem+'.log')
    for name in ['audit_baseline','independent_geometry','independent_acoustics','independent_thermal','independent_structure']:
        run([sys.executable,str(HERE/(name+'.py'))],name+'_rerun.log')
    if ROOT.parent.name=='Valved':
        for name in ['independent_reed','audit_reed_refinement','audit_oneway_coupling']:run([sys.executable,str(HERE/(name+'.py'))],name+'_rerun.log')
    if not args.without_cfd:
        for name in ['independent_cfd','audit_cfd_contract','audit_cfd_refinement']:run([sys.executable,str(HERE/(name+'.py'))],name+'_rerun.log')
    run([sys.executable,str(HERE/'verify_hashes.py'),'--preservation-only'],'preservation_check.log')
    run([sys.executable,str(HERE/'build_verification_report.py')],'report_build.log')
    run([sys.executable,str(HERE/'verify_hashes.py')],'hash_verification.log')
    print('Independent replay complete; numerical/physical gate statuses remain in gate_results.json.')

if __name__=='__main__':main()
