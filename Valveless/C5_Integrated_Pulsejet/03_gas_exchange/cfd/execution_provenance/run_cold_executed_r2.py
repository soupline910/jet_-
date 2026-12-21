#!/usr/bin/env python3
"""Build/run declared cold cases. --all limits both engine packages to 2 serial solver processes."""
from pathlib import Path
import argparse,json,subprocess,sys,hashlib,datetime,time
from concurrent.futures import ThreadPoolExecutor,as_completed
ROOT=Path(__file__).resolve().parents[3]
ENV=ROOT/'Turbojet/C5_Integrated_Core/04_diffuser/foam_env.sh'
def sh(cmd,log):
 with open(log,'w') as f:return subprocess.run(['bash','-c','source "$1"; shift; exec "$@"','cold-cfd',str(ENV),*map(str,cmd)],stdout=f,stderr=subprocess.STDOUT).returncode
def run(c):
 base=c.parents[2];src=base.parent/'shared/parameters.json';kind=base.parents[1].name.lower();manifest=json.loads((c/'case_manifest.json').read_text())
 codes={};start=datetime.datetime.now(datetime.timezone.utc).isoformat()
 codes['blockMesh']=sh(['blockMesh','-case',c],c/'log.blockMesh')
 if codes['blockMesh']==0:codes['checkMesh']=sh(['checkMesh','-case',c,'-allGeometry','-allTopology'],c/'log.checkMesh')
 if codes.get('checkMesh')==0:
  init=subprocess.run([sys.executable,str(base/'cold_case.py'),'initialize','--parameters',str(src),'--engine',kind,'--case',str(c)],capture_output=True,text=True);(c/'log.initialize').write_text(init.stdout+init.stderr);codes['initialize']=init.returncode
 if codes.get('initialize')==0:codes['solver']=sh(['rhoPimpleFoam','-case',c],c/'log.rhoPimpleFoam')
 (c/'exitcode').write_text(str(codes.get('solver',-999))+'\n');(c/'exit_codes.json').write_text(json.dumps({'started_utc':start,'ended_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'codes':codes},indent=2)+'\n')
 print(str(c),codes,flush=True)
 if codes.get('solver')==0:
  r=subprocess.run([sys.executable,str(base/'analyze_cold.py'),str(c)],capture_output=True,text=True);(c/'log.analysis').write_text(r.stdout+r.stderr);codes['analysis']=r.returncode
 return {'case':str(c),'exitcodes':codes}
def main():
 a=argparse.ArgumentParser();a.add_argument('--all',action='store_true');a.add_argument('--prepare-only',action='store_true');o=a.parse_args();bases=[ROOT/e/'C5_Integrated_Pulsejet/03_gas_exchange'for e in ['Valveless','Valved']]if o.all else[Path(__file__).resolve().parent];cases=[]
 for base in bases:
  kind=base.parents[1].name.lower();src=base.parent/'shared/parameters.json'
  plan=json.loads((base/'run_plan_predeclared.json').read_text())
  if hashlib.sha256(src.read_bytes()).hexdigest()!=plan['parameter_sha256']:raise ValueError('frozen parameters changed')
  for spec in plan['cases']:
   c=base/'cfd/cases'/spec['name']
   if c.exists():raise RuntimeError('Preserve existing case; archive or choose explicit new directory before rerun: '+str(c))
   subprocess.run([sys.executable,str(base/'cold_case.py'),'generate','--parameters',str(src),'--engine',kind,'--case',str(c),'--dx',str(spec['dx_target_m']),'--nr',str(spec['nr_base']),'--dt',str(spec['dt_s']),'--end',str(spec['end_s'])],check=True)
   cases.append(c)
 if o.prepare_only:return
 results=[]
 with ThreadPoolExecutor(max_workers=2)as pool:
  for future in as_completed([pool.submit(run,c)for c in cases]):results.append(future.result())
 for base in bases:(base/'cfd/run_exit_summary.json').write_text(json.dumps([x for x in results if str(base)in x['case']],indent=2)+'\n')
if __name__=='__main__':main()

