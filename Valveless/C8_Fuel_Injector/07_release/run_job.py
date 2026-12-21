#!/usr/bin/env python3
"""Serial bounded C8 simulation runner; no physical engine operation."""
import argparse, datetime, fcntl, hashlib, json, os, pathlib, resource, shutil, signal, subprocess, time

ROOT=pathlib.Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument('job');p.add_argument('--seconds',type=float,default=180)
p.add_argument('command',nargs=argparse.REMAINDER)
a=p.parse_args()
if a.command and a.command[0]=='--':a.command=a.command[1:]
if not a.command or not 0<a.seconds<=1800:raise SystemExit('command or deadline invalid')
base=json.loads((ROOT/'00_basis/baseline.json').read_text())
jobs=ROOT/'07_release/jobs';jobs.mkdir(exist_ok=True)
target=jobs/a.job
if target.exists():raise SystemExit('Job ID already exists; preserve prior result')
lock=open(jobs/'.serial.lock','w');fcntl.flock(lock,fcntl.LOCK_EX)
limit=int(pathlib.Path('/sys/fs/cgroup/memory.max').read_text())
cap=min(.75*limit,limit-2*1024**3)
reserve=max(2*1024**3,.15*base['free_disk_bytes'])
initial_mem=int(pathlib.Path('/sys/fs/cgroup/memory.current').read_text())
free=shutil.disk_usage(ROOT).free
if initial_mem>cap or free<reserve:raise SystemExit('Resource gate refused job')
elapsed_prior=sum(json.loads(q.read_text()).get('elapsed_wall_s',0) for q in jobs.glob('*/receipt.json'))
if elapsed_prior>=7200:raise SystemExit('Initial campaign wall-time exhausted')
a.seconds=min(a.seconds,7200-elapsed_prior)
target.mkdir()
env=os.environ.copy()
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:env[key]='1'
start=time.monotonic();why=None;peak=initial_mem
with open(target/'stdout.log','w') as out,open(target/'stderr.log','w') as err:
 proc=subprocess.Popen(a.command,stdout=out,stderr=err,env=env,cwd=ROOT,start_new_session=True)
 while proc.poll() is None:
  current=int(pathlib.Path('/sys/fs/cgroup/memory.current').read_text());peak=max(peak,current)
  if time.monotonic()-start>a.seconds:why='DEADLINE'
  elif current>cap:why='MEMORY_LIMIT'
  elif shutil.disk_usage(ROOT).free<reserve:why='DISK_RESERVE'
  if why:
   os.killpg(proc.pid,signal.SIGTERM)
   try:proc.wait(timeout=5)
   except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
   break
  time.sleep(.25)
receipt={'job':a.job,'command':a.command,'utc_end':datetime.datetime.now(datetime.timezone.utc).isoformat(),'elapsed_wall_s':time.monotonic()-start,'exit_code':proc.returncode,'status':'RUN_COMPLETED' if proc.returncode==0 and why is None else 'RESOURCE_LIMIT' if why else 'RUN_FAILED','termination_reason':why,'deadline_s':a.seconds,'memory_limit_bytes':limit,'total_cgroup_cap_bytes':cap,'baseline_cgroup_bytes':initial_mem,'peak_sampled_total_cgroup_bytes':peak,'disk_reserve_bytes':reserve,'free_disk_start_bytes':free,'free_disk_end_bytes':shutil.disk_usage(ROOT).free,'threads_per_library':1,'physical_test':False,'command_file_sha256':{str(pathlib.Path(c).resolve()):hashlib.sha256(pathlib.Path(c).read_bytes()).hexdigest() for c in a.command if pathlib.Path(c).is_file() and pathlib.Path(c).suffix in ['.py','.json','.yaml']}}
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
receipt['child_peak_RSS_KiB']=usage.ru_maxrss
receipt['child_user_cpu_s']=usage.ru_utime
receipt['child_system_cpu_s']=usage.ru_stime
(target/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt));raise SystemExit(0 if receipt['status']=='RUN_COMPLETED' else 1)
