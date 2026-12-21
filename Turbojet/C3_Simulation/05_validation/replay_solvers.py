#!/usr/bin/env python3
"""Replay representative real solvers in audit-owned copies, never team cases."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'05_validation'
sys.path.insert(0,str(OUT))
from independent_structure import parse_frd
from independent_cfd import audit_case


def run(command,folder,env,logname):
    start=time.monotonic()
    with (folder/logname).open('w') as f:
        p=subprocess.run(command,cwd=folder,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=60)
    record={'command':list(map(str,command)),'cwd':str(folder),'returncode':p.returncode,'elapsed_s':time.monotonic()-start,'log':str(folder/logname)}
    if p.returncode:raise RuntimeError(json.dumps(record))
    return record


def main():
    env=os.environ.copy()
    env.update({'OMP_NUM_THREADS':'2','OMP_THREAD_LIMIT':'2','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','CCX_NPROC_RESULTS':'2','CCX_NPROC_STIFFNESS':'2'})
    cases=[]
    ccx=ROOT/'03_structure/tools/root/usr/bin/ccx'
    env['LD_LIBRARY_PATH']=str(ROOT/'03_structure/tools/root/usr/lib/x86_64-linux-gnu')
    for name in ('verify_solid_cps8_n32','c1_backplate_64gon_3d_n16_60000'):
        source=ROOT/'03_structure/runs'/name
        dest=OUT/'solver_replay'/name;dest.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source/'model.inp',dest/'model.inp')
        rec=run([str(ccx),'-i','model'],dest,env,'solver.log')
        rec.update({'solver':'CalculiX','input_sha256':hashlib.sha256((dest/'model.inp').read_bytes()).hexdigest(),'input_identical_to_team':(dest/'model.inp').read_bytes()==(source/'model.inp').read_bytes(),'job_finished':'Job finished' in (dest/'solver.log').read_text()})
        original=parse_frd((source/'model.frd').read_text());replay=parse_frd((dest/'model.frd').read_text())
        diffs={}
        for field in ('DISP','STRESS','FORC'):
            diffs[field]=max(abs(a-b) for n,vals in original[field].items() for a,b in zip(vals,replay[field][n]))
        rec['raw_frd_max_abs_field_difference']=diffs;cases.append(rec)
    foam=ROOT/'02_cfd/tools/openfoam'
    env['WM_PROJECT_DIR']=str(foam/'usr/share/openfoam');env['FOAM_ETC']=str(foam/'usr/share/openfoam/etc')
    env['LD_LIBRARY_PATH']=str(foam/'usr/lib')+':'+str(foam/'usr/lib/openmpi-system')
    env['OMP_NUM_THREADS']='1'
    source=ROOT/'02_cfd/cases/C1_downstream_D102/40x12';dest=OUT/'solver_replay/cfd_C1_40x12'
    dest.mkdir(parents=True,exist_ok=True)
    for name in ('0','constant','system'):
        shutil.copytree(source/name,dest/name,dirs_exist_ok=True)
    commands=[]
    for binary in ('blockMesh','checkMesh','rhoSimpleFoam'):
        commands.append(run([str(foam/'usr/bin'/binary),'-case',str(dest)],dest,env,'log.'+binary))
    replay=audit_case(dest);original=audit_case(source)
    diffs={}
    for field in ('sector_mass_flow_kg_s','mass_weighted_static_T_K','mass_weighted_speed_m_s','mass_weighted_total_p_Pa'):
        diffs[field]=replay['history_last_saved'][-1]['outlet'][field]-original['history_last_saved'][-1]['outlet'][field]
    cases.append({'solver':'OpenFOAM1912','source':str(source),'replay':str(dest),'commands':commands,'normal_End':replay['normal_End'],'mesh_OK':replay['mesh_OK'],'outlet_difference_from_team':diffs})
    result={'scope':'Independent solver replay of identical team inputs in isolated audit copies, confirming reproducibility only','cases':cases}
    (OUT/'solver_replay.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
