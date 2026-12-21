#!/usr/bin/env python3
"""One bounded local numerical job. Preserves input hashes and failure evidence."""
import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
GIB = 1024**3

def memory():
    return int(Path('/sys/fs/cgroup/memory.current').read_text())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def input_hashes():
    # Results/reports may legitimately grow. Track executable inputs, not outputs.
    return {str(p.relative_to(ROOT)): sha(p) for p in ROOT.rglob('*')
            if p.is_file() and ('__pycache__' not in p.parts)
            and (p.suffix == '.py' or 'inputs' in p.parts
                 or p.name in {'common_parameters.json', 'gates.json', 'inputs.json'}
                 or (p.suffix == '.json' and ('gates' in p.name or 'parameters' in p.name)))}

p = argparse.ArgumentParser()
p.add_argument('--seconds', type=float, default=180)
p.add_argument('--estimated-memory-gib', type=float, default=1)
p.add_argument('--estimated-output-gib', type=float, default=.25)
p.add_argument('job')
p.add_argument('command', nargs=argparse.REMAINDER)
a = p.parse_args()
if a.command[:1] == ['--']:
    a.command = a.command[1:]
if not a.command or not 0 < a.seconds <= 1800 or '/' in a.job:
    raise SystemExit('Invalid command/deadline/job name')
jobs = ROOT / '07_release/jobs'
jobs.mkdir(exist_ok=True)
lock = (jobs / '.serial.lock').open('w')
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
target = jobs / a.job
if target.exists():
    raise SystemExit('Existing job is immutable; use a new job ID')
baseline = json.loads((ROOT / '00_basis/resumption_audit.json').read_text())
limit = int(Path('/sys/fs/cgroup/memory.max').read_text())
cap = min(.75 * limit, limit - 2 * GIB)
reserve = max(2 * GIB, .15 * baseline['free_disk_bytes'])
initial_mem = memory()
free = shutil.disk_usage(ROOT).free
# Archives already present are already deducted from free. No double subtraction.
output_allowance = max(0, min(8 * GIB, free - reserve))
prior = sum(json.loads(q.read_text()).get('elapsed_wall_s', 0) for q in jobs.glob('*/receipt.json'))
if initial_mem + a.estimated_memory_gib * GIB > cap:
    raise SystemExit('Memory preflight gate refused job')
if a.estimated_output_gib * GIB > output_allowance or os.statvfs(ROOT).f_favail < 10000:
    raise SystemExit('Disk/inode preflight gate refused job')
if prior >= 7200:
    raise SystemExit('Initial 2-hour campaign exhausted')
deadline = min(a.seconds, 7200 - prior)
target.mkdir()
before = input_hashes()
env = os.environ.copy()
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    env[key] = '1'
start = time.monotonic()
why = None
peak = initial_mem
usage0 = resource.getrusage(resource.RUSAGE_CHILDREN)
with (target / 'stdout.log').open('w') as out, (target / 'stderr.log').open('w') as err:
    proc = subprocess.Popen(a.command, cwd=ROOT, env=env, stdout=out, stderr=err, start_new_session=True)
    (target / 'RUNNING.json').write_text(json.dumps({'pid': proc.pid, 'command': a.command,
        'utc_start': dt.datetime.now(dt.timezone.utc).isoformat(), 'input_sha256_before': before}, indent=2))
    try:
        while proc.poll() is None:
            current = memory()
            peak = max(peak, current)
            if time.monotonic() - start > deadline:
                why = 'DEADLINE'
            elif current > cap:
                why = 'MEMORY_LIMIT'
            elif shutil.disk_usage(ROOT).free < reserve:
                why = 'DISK_RESERVE'
            if why:
                break
            time.sleep(.25)
    except BaseException:
        why = 'MONITOR_INTERRUPTED'
    if proc.poll() is None:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
usage = resource.getrusage(resource.RUSAGE_CHILDREN)
after = input_hashes()
changed = [k for k,v in before.items() if after.get(k) != v]
receipt = {'job': a.job, 'command': a.command, 'exit_code': proc.returncode,
    'execution_status': 'RUN_COMPLETED' if proc.returncode == 0 and why is None else 'RESOURCE_LIMIT' if why else 'RUN_FAILED',
    'termination_reason': why, 'utc_end': dt.datetime.now(dt.timezone.utc).isoformat(),
    'elapsed_wall_s': time.monotonic()-start, 'deadline_s': deadline,
    'input_sha256_before': before, 'preexisting_inputs_changed_during_job': changed,
    'new_inputs_created_by_other_agents': sorted(set(after)-set(before)),
    'memory_limit_bytes': limit, 'cgroup_cap_bytes': cap, 'baseline_cgroup_bytes': initial_mem,
    'peak_sampled_total_cgroup_bytes': peak, 'child_peak_RSS_KiB': usage.ru_maxrss,
    'child_user_cpu_s': usage.ru_utime-usage0.ru_utime, 'child_system_cpu_s': usage.ru_stime-usage0.ru_stime,
    'estimated_incremental_memory_bytes': a.estimated_memory_gib*GIB,
    'free_disk_start_bytes': free, 'free_disk_end_bytes': shutil.disk_usage(ROOT).free,
    'disk_reserve_bytes': reserve, 'output_allowance_bytes': output_allowance,
    'threads_per_library': 1, 'physical_test': False,
    'note': 'Cgroup peak includes other lightweight workers; do not add child RSS to this total. Numerical gates are separate.'}
(target / 'receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
(target / 'RUNNING.json').rename(target / 'started.json')
print(json.dumps({k:receipt[k] for k in ['job','execution_status','exit_code','elapsed_wall_s','termination_reason','child_peak_RSS_KiB','preexisting_inputs_changed_during_job']}))
raise SystemExit(0 if receipt['execution_status'] == 'RUN_COMPLETED' else 1)
