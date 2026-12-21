"""Run one real CFD and one real FEA case again in separate owned folders.
This is a numerical reproducibility check, not engine certification.
"""
from pathlib import Path
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import time

HERE=Path(__file__).resolve().parent
SUITE=HERE.parent
NUM=r'[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eEdD][-+]?\d+)?'

def run(cmd,cwd,log,env=None):
    start=time.monotonic()
    with log.open('w') as out:
        r=subprocess.run(cmd,cwd=cwd,env=env,stdout=out,stderr=subprocess.STDOUT,timeout=120)
    if r.returncode:raise RuntimeError(f'{cmd[0]} failed; inspect {log}')
    return {'returncode':r.returncode,'elapsed_s':time.monotonic()-start,'log':str(log.relative_to(HERE))}

def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def patch_sum_phi(text,name):
    block=re.search(r'\b'+name+r'\s*\{(.*?)\}',text,re.S).group(1)
    values=re.search(r'value\s+nonuniform\s+List<scalar>\s+\d+\s*\((.*?)\)',block,re.S)
    if not values:raise ValueError('Expected actual nonuniform boundary phi')
    return sum(float(x) for x in re.findall(NUM,values.group(1)))

def main():
    work=HERE/'verification_runs';work.mkdir(exist_ok=True)
    cfdsrc=SUITE/'02_cfd/cases/C1_downstream_D102/20x6'
    cfd=work/'cfd_120';cfd.mkdir(exist_ok=True)
    for name in ('0','constant','system'):
        shutil.copytree(cfdsrc/name,cfd/name,dirs_exist_ok=True)
    foam=SUITE/'02_cfd/tools/foam_env.sh'
    records={}
    for program in ('blockMesh','checkMesh','rhoSimpleFoam'):
        cmd=['bash','-c','source "$1"; exec "$2" -case "$3"','c3-smoke',str(foam),program,str(cfd)]
        records[program]=run(cmd,cfd,cfd/f'root_{program}.log')
    log=(cfd/'root_rhoSimpleFoam.log').read_text()
    assert re.search(r'^End\s*$',log,re.M)
    phi=(cfd/'2500/phi').read_text()
    incoming=-patch_sum_phi(phi,'inlet');outgoing=patch_sum_phi(phi,'outlet')
    mdot=outgoing*2*math.pi/math.sin(math.radians(5))
    expected=json.loads((SUITE/'02_cfd/results.json').read_text())['results'][0]['mass_flow_kg_s']
    assert math.isclose(mdot,expected,rel_tol=1e-8)
    assert abs(outgoing/incoming-1)<1e-7
    records['cfd_metrics']={'hot_gas_full_circle_mass_flow_kg_s':mdot,
        'mass_error_relative':outgoing/incoming-1,'difference_vs_team_run_relative':mdot/expected-1,
        'source_control_sha256':hashfile(cfdsrc/'system/controlDict'),
        'SIMPLE_iterations_not_physical_seconds':2500}

    fe_src=SUITE/'03_structure/runs/c1_backplate_64gon_3d_n8_60000'
    fe=work/'fea_64';fe.mkdir(exist_ok=True)
    shutil.copy2(fe_src/'model.inp',fe/'model.inp')
    env=os.environ.copy();env.update({'OMP_NUM_THREADS':'2','OMP_THREAD_LIMIT':'2',
        'CCX_NPROC_RESULTS':'2','CCX_NPROC_STIFFNESS':'2','OPENBLAS_NUM_THREADS':'2',
        'LD_LIBRARY_PATH':str(SUITE/'03_structure/tools/root/usr/lib/x86_64-linux-gnu')})
    ccx=SUITE/'03_structure/tools/root/usr/bin/ccx'
    records['ccx']=run([str(ccx),'-i','model'],fe,fe/'root_ccx.log',env)
    assert 'Job finished' in (fe/'root_ccx.log').read_text()
    current=False;vm=[]
    for line in (fe/'model.frd').read_text().splitlines():
        if line.startswith(' -4'):current=line.split()[1]=='STRESS'
        elif line.startswith(' -3'):current=False
        elif current and line.startswith(' -1'):
            values=[float(v.replace('D','E')) for v in re.findall(NUM,line)[2:]]
            sx,sy,sz,sxy,syz,szx=values[:6]
            vm.append(math.sqrt(((sx-sy)**2+(sy-sz)**2+(sz-sx)**2)/2+3*(sxy*sxy+syz*syz+szx*szx)))
    peak=max(vm)
    fe_expected=json.loads((fe_src/'results.json').read_text())['maximum_nodal_von_mises_MPa']
    assert math.isclose(peak,fe_expected,rel_tol=1e-8)
    records['fea_metrics']={'maximum_nodal_von_mises_MPa':peak,
        'difference_vs_team_run_relative':peak/fe_expected-1,'source_deck_sha256':hashfile(fe_src/'model.inp'),
        'RPM_input_is_not_qualified_operating_speed':60000}
    records['scope']='Fresh execution of installed real binaries, independent boundary-flux and nodal-stress parsing; not a physical engine test'
    records['status']='PASS_NUMERICAL_REPRODUCTION_ONLY'
    (HERE/'smoke_reproduction.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
    print(json.dumps(records,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
