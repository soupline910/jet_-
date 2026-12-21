#!/usr/bin/env python3
"""Single-job resource supervisor. No CFD/FEA acceptance is inferred from exit 0."""
import argparse, datetime, fcntl, hashlib, json, math, os, re, signal, subprocess, time
from pathlib import Path
from resource_probe import probe

HERE=Path(__file__).resolve().parents[1]
ROOT=HERE.parents[1]
def atomic(path,data):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(data,indent=2)+'\n');os.replace(tmp,path)
def size_tree(path):
    return sum(p.stat().st_size for p in path.rglob('*') if p.is_file() and not p.is_symlink())
def c6_size():
    return sum(size_tree(p) for p in [HERE,*[ROOT/e/'C6_Verification' for e in ['Turbojet','Valveless','Valved']]])
def group_rss(pgid):
    total=0;pids=[]
    for p in Path('/proc').iterdir():
        if not p.name.isdigit():continue
        try:
            s=(p/'stat').read_text();fields=s[s.rfind(')')+2:].split()
            if int(fields[2])==pgid:
                total+=int(fields[21])*os.sysconf('SC_PAGE_SIZE');pids.append(int(p.name))
        except (OSError,ValueError,IndexError):pass
    return total,pids
def terminate_group(proc):
    if proc.poll() is not None:return
    os.killpg(proc.pid,signal.SIGTERM)
    try:proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid,signal.SIGKILL);proc.wait(timeout=3)

def check_saved_positive(case):
    """Bounded check of completed-looking latest ASCII primitive internal fields.

    Solver dictionaries remain untouched. Partial in-progress field writes are
    skipped and must be examined by the engine postprocessor after exit.
    """
    dirs=[]
    for p in case.iterdir():
        if not p.is_dir():continue
        try:t=float(p.name)
        except ValueError:continue
        dirs.append((t,p))
    if not dirs:return []
    folder=max(dirs,key=lambda x:x[0])[1];bad=[]
    for field in ['p','rho','T']:
        path=folder/field
        if not path.is_file() or path.stat().st_size>32*1024**2:continue
        s=path.read_text(errors='replace')
        if 'format binary' in s or not s.rstrip().endswith(('}', '// ************************************************************************* //')):continue
        match=re.search(r'internalField\s+uniform\s+([^;]+);',s)
        if match:tokens=[match.group(1)]
        else:
            match=re.search(r'internalField\s+nonuniform\s+List<scalar>\s+(\d+)\s*\((.*?)\)\s*;',s,re.S)
            if not match:continue
            tokens=match.group(2).split()
            if len(tokens)!=int(match.group(1)):continue
        try:vals=[float(x) for x in tokens]
        except ValueError:continue
        if any(not math.isfinite(x) or x<=0 for x in vals):bad.append({'path':str(path),'field':field,'minimum':min(vals),'nonfinite':any(not math.isfinite(x) for x in vals)})
    return bad

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--id',required=True)
    ap.add_argument('--kind',choices=['solver','mesh','geometry','install','compile','verification'],required=True)
    ap.add_argument('--cwd',type=Path,default=ROOT);ap.add_argument('--incremental-mib',type=float,required=True)
    ap.add_argument('--output-mib',type=float,required=True);ap.add_argument('--future-extra-mib',type=float,default=0)
    ap.add_argument('--deadline',type=float,default=180);ap.add_argument('--input-manifest',type=Path)
    ap.add_argument('--max-accepted-steps',type=int,default=0)
    ap.add_argument('--foam-case',type=Path)
    ap.add_argument('--stall-seconds',type=float,default=60)
    ap.add_argument('command',nargs=argparse.REMAINDER);a=ap.parse_args()
    cmd=a.command[1:] if a.command[:1]==['--'] else a.command
    if not cmd:ap.error('command required')
    lock=(HERE/'heavy_job.lock').open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise SystemExit('A heavy job is already active; do not start another.')
    jobs=HERE/'resource_pilot/jobs';jobs.mkdir(parents=True,exist_ok=True)
    record=jobs/(a.id+'.json');log=jobs/(a.id+'.log')
    if record.exists():raise SystemExit('Run ID already exists; preserve previous attempts.')
    campaign=json.loads((HERE/'campaign_manifest.json').read_text());before=probe()
    L=before['memory_limit_bytes'];cap=before['memory_total_admission_ceiling_bytes'];cur=int(before['cgroup']['memory.current'])
    D=a.future_extra_mib*1024**2;newbytes=a.output_mib*1024**2
    used_output=c6_size();reserve=campaign['disk']['reserve_bytes']
    B=max(0,min(campaign['disk']['output_limit_bytes']-used_output,before['disk']['free_bytes']-reserve-D))
    used_solver=sum(x.get('wall_s',0) for x in campaign['jobs'] if x.get('kind')=='solver')
    reasons=[]
    if cap is None or cap<=0 or cur+a.incremental_mib*1024**2>cap:reasons.append('MEMORY_ADMISSION')
    if B<=0 or newbytes>B:reasons.append('DISK_ADMISSION')
    if before['inodes_free']<10000:reasons.append('INODE_RESERVE')
    if a.kind=='solver' and used_solver+a.deadline>campaign['solver_cumulative_wall_limit_s']:reasons.append('CAMPAIGN_TIME')
    deadline=min(a.deadline,1800)
    rec=dict(run_id=a.id,kind=a.kind,command=cmd,cwd=str(a.cwd),requested_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
      admission=dict(before=before,incremental_memory_bytes=a.incremental_mib*1024**2,conservative_output_peak_bytes=newbytes,future_extra_D_bytes=D,remaining_output_allowance_B_bytes=B,already_generated_C6_bytes=used_output,solver_wall_used_s=used_solver),
      deadline_s=deadline,accepted_step_limit=a.max_accepted_steps,notes=['Process-group RSS is diagnostic only; admission and live limit use total cgroup memory.current including cache.','Job wall time is counted once; participant CPU and RSS must be recorded separately for a future coupled run.','Execution completion does not imply numerical or model PASS.'])
    rec['supervisor_sha256']=hashlib.file_digest(Path(__file__).open('rb'),'sha256').hexdigest()
    rec['resource_probe_sha256']=hashlib.file_digest((HERE/'tools/resource_probe.py').open('rb'),'sha256').hexdigest()
    rec['field_monitor']={'enabled':bool(a.foam_case),'case':str(a.foam_case) if a.foam_case else None,'fields':['p','rho','T'],'scope':'completed-looking latest ASCII internal fields; partial writes skipped; not every unsaved solver substep'}
    rec['command_file_hashes']={}
    for item in cmd:
        path=Path(item) if item.startswith('/') else a.cwd/item
        if path.is_file():rec['command_file_hashes'][str(path)]=hashlib.file_digest(path.open('rb'),'sha256').hexdigest()
    if a.input_manifest:
        rec['input_manifest']={'path':str(a.input_manifest),'sha256':hashlib.file_digest(a.input_manifest.open('rb'),'sha256').hexdigest()}
    if reasons:
        rec.update(execution='NOT_RUN_RESOURCE',reasons=reasons,wall_s=0);atomic(record,rec);print(json.dumps(rec));return 2
    rec['execution']='RUNNING';atomic(record,rec)
    env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')
    start=time.monotonic();samples=[];last_pos=0;accepted=0;last_time=None;peak_rss=0;reason=None;carry=''
    last_progress=start;last_output_check=start;bad_fields=[];output_now=used_output
    with log.open('wb') as output:
        try:proc=subprocess.Popen(cmd,cwd=a.cwd,env=env,stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
        except OSError as e:
            rec.update(execution='FAILED',wall_s=time.monotonic()-start,launcher_error=str(e));atomic(record,rec);return 1
        try:
            while proc.poll() is None:
                now=time.monotonic();obs=probe();rss,pids=group_rss(proc.pid);peak_rss=max(peak_rss,rss)
                sample={'elapsed_s':now-start,'memory_current_bytes':int(obs['cgroup']['memory.current']),'process_group_rss_bytes':rss,'disk_free_bytes':obs['disk']['free_bytes'],'inodes_free':obs['inodes_free'],'pids':pids}
                samples.append(sample)
                with log.open('rb') as inp:
                    inp.seek(last_pos);new=inp.read().decode(errors='replace');last_pos=inp.tell()
                complete=(carry+new).split('\n');carry=complete.pop()
                for line in complete:
                    if 'ExecutionTime =' in line:accepted+=1;last_progress=now
                    if line.startswith('Time = '):last_time=line[7:].strip()
                if now-last_output_check>=2:
                    output_now=c6_size();last_output_check=now
                    if a.foam_case:bad_fields=check_saved_positive(a.foam_case)
                if now-start>=deadline:reason='DEADLINE'
                elif int(obs['cgroup']['memory.current'])>cap:reason='MEMORY_CEILING'
                elif obs['disk']['free_bytes']<reserve+D:reason='DISK_RESERVE'
                elif obs['inodes_free']<10000:reason='INODE_RESERVE'
                elif output_now-used_output>newbytes:reason='JOB_OUTPUT_PEAK'
                elif output_now>campaign['disk']['output_limit_bytes']:reason='CAMPAIGN_OUTPUT_BUDGET'
                elif bad_fields:reason='NONPHYSICAL_SAVED_FIELD'
                elif re.search(r'(?i)(?:^|[\s=])(?:[-+]?nan|[-+]?inf)(?:$|[\s,;])','\n'.join(complete)):reason='NONFINITE_LOG'
                elif a.kind=='solver' and now-last_progress>a.stall_seconds:reason='NO_COMPLETED_STEP_PROGRESS'
                elif a.max_accepted_steps and accepted>=a.max_accepted_steps:reason='ACCEPTED_STEP_LIMIT'
                if reason:terminate_group(proc);break
                time.sleep(.2)
            returncode=proc.wait()
        except BaseException:
            terminate_group(proc);raise
    elapsed=time.monotonic()-start
    rawlog=log.read_text(errors='replace');accepted=rawlog.count('ExecutionTime =')
    if re.search(r'(?i)(?:^|[\s=])(?:[-+]?nan|[-+]?inf)(?:$|[\s,;])',rawlog) and reason is None:reason='NONFINITE_LOG'
    times=re.findall(r'^Time = (.+)$',rawlog,re.M)
    if times:last_time=times[-1].strip()
    if a.foam_case:bad_fields=check_saved_positive(a.foam_case)
    if bad_fields and reason is None:reason='NONPHYSICAL_SAVED_FIELD'
    if 'FOAM FATAL' in rawlog and reason is None:reason='SOLVER_FATAL_REPORTED'
    after_size=c6_size()
    if after_size-used_output>newbytes and reason is None:reason='JOB_OUTPUT_PEAK_AT_EXIT'
    rec.update(execution='COMPLETED' if returncode==0 else 'FAILED',returncode=returncode,stop_reason=reason,wall_s=elapsed,
      completed_step_log_markers=accepted,last_logged_time=last_time,process_group_peak_rss_sampled_bytes=peak_rss,
      sampling_interval_s=.2,resource_samples=samples,after=probe(),output_growth_bytes=c6_size()-used_output,
      nonphysical_saved_fields=bad_fields,final_log_reparsed=True,
      log=str(log.relative_to(ROOT)),log_sha256=hashlib.file_digest(log.open('rb'),'sha256').hexdigest(),
      checkpoint_status='Not inferred; engine-specific checker must verify actual fields and cumulative integrals.')
    atomic(record,rec)
    campaign=json.loads((HERE/'campaign_manifest.json').read_text())
    campaign['jobs'].append({'run_id':a.id,'kind':a.kind,'wall_s':elapsed,'returncode':returncode,'record':str(record.relative_to(ROOT))})
    atomic(HERE/'campaign_manifest.json',campaign)
    print(json.dumps({k:rec[k] for k in ['run_id','execution','returncode','wall_s','completed_step_log_markers','process_group_peak_rss_sampled_bytes','stop_reason']}))
    return 0 if returncode==0 else 1
if __name__=='__main__':raise SystemExit(main())
