#!/usr/bin/env python3
"""Single serial CAD/render build, bounded by measured memory/disk and walltime."""
from pathlib import Path
import argparse,datetime,fcntl,hashlib,json,os,resource,signal,subprocess,time,shutil
BASE=Path(__file__).resolve().parents[1]
ROOT=BASE.parents[1]
p=argparse.ArgumentParser();p.add_argument('--id',required=True);p.add_argument('--deadline',type=float,default=300);p.add_argument('--incremental-mib',type=float,default=1024);p.add_argument('command',nargs=argparse.REMAINDER);a=p.parse_args()
cmd=a.command[1:] if a.command[:1]==['--'] else a.command
lock=(BASE/'07_release/build.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
logs=BASE/'07_release/jobs';logs.mkdir(exist_ok=True);record=logs/(a.id+'.json');log=logs/(a.id+'.log')
if record.exists():raise SystemExit('Preserve previous run: choose a new ID')
cg=Path('/sys/fs/cgroup')
limit=int((cg/'memory.max').read_text());cap=min(.75*limit,limit-2*1024**3);current=int((cg/'memory.current').read_text())
free=shutil.disk_usage(ROOT).free
if current+a.incremental_mib*1024**2>cap or free<3*1024**3:raise SystemExit('Resource admission denied')
rec={'id':a.id,'command':cmd,'cwd':str(ROOT),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'deadline_s':a.deadline,'memory_limit_bytes':limit,'total_memory_cap_bytes':cap,'initial_cgroup_memory_bytes':current,'incremental_allowance_bytes':a.incremental_mib*1024**2,'initial_disk_free_bytes':free,'master_sha256':hashlib.file_digest((BASE/'01_parameters/master.json').open('rb'),'sha256').hexdigest(),'runner_sha256':hashlib.file_digest(Path(__file__).open('rb'),'sha256').hexdigest(),'scope':'Serial CAD/document build only; no solver/physical validation inferred from process exit.'}
record.write_text(json.dumps(rec,indent=2)+'\n')
env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
start=time.monotonic();samples=[];stop=None
with log.open('wb') as f:
 proc=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
 while proc.poll() is None:
  elapsed=time.monotonic()-start;mem=int((cg/'memory.current').read_text());disk=shutil.disk_usage(ROOT).free
  samples.append({'wall_s':elapsed,'cgroup_memory_bytes':mem,'disk_free_bytes':disk})
  if elapsed>a.deadline:stop='DEADLINE'
  elif mem>cap:stop='MEMORY_CAP'
  elif disk<2*1024**3:stop='DISK_RESERVE'
  if stop:
   os.killpg(proc.pid,signal.SIGTERM)
   try:proc.wait(timeout=5)
   except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
   break
  time.sleep(.25)
 rc=proc.wait()
rec.update(returncode=rc,wall_s=time.monotonic()-start,stop_reason=stop,resource_samples=samples,child_peak_RSS_KiB=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,log=str(log.relative_to(ROOT)),log_sha256=hashlib.file_digest(log.open('rb'),'sha256').hexdigest())
record.write_text(json.dumps(rec,indent=2)+'\n')
print(json.dumps({k:rec[k] for k in ['id','returncode','wall_s','stop_reason','child_peak_RSS_KiB']}))
raise SystemExit(0 if rc==0 and stop is None else 1)
