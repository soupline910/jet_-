#!/usr/bin/env python3
"""Observe visible limits without changing cgroups or inferring host resources."""
import argparse, datetime, hashlib, json, os, platform, resource, shutil, subprocess
from pathlib import Path

def probe():
    cg=Path('/sys/fs/cgroup')
    names=['cpu.max','cpuset.cpus.effective','memory.max','memory.current','memory.high','memory.events','memory.stat','memory.swap.max','memory.swap.current','pids.max']
    cgroup={n:(cg/n).read_text().strip() for n in names if (cg/n).exists()}
    lim=int(cgroup['memory.max']) if cgroup.get('memory.max','max')!='max' else None
    disk=shutil.disk_usage('/workspace')
    aff=sorted(os.sched_getaffinity(0)); quota=cgroup.get('cpu.max','max 100000').split()
    q=float(quota[0])/float(quota[1]) if quota[0]!='max' else len(aff)
    return dict(timestamp_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
      os_release=Path('/etc/os-release').read_text(),kernel=platform.release(),architecture=platform.machine(),
      affinity=aff,cpu_quota_equivalent=q,effective_cpu_upper_bound=min(len(aff),q),
      cgroup_membership=Path('/proc/self/cgroup').read_text(),cgroup=cgroup,
      ancestor_scope='Only namespace-visible cgroup root is accessible; host ancestors are not inferred.',
      memory_limit_bytes=lim,memory_total_admission_ceiling_bytes=None if lim is None else min(.75*lim,lim-2*1024**3),
      disk=dict(zip(['total_bytes','used_bytes','free_bytes'],disk)),inodes_free=os.statvfs('/workspace').f_favail,
      swap=Path('/proc/swaps').read_text(),rlimits={n:resource.getrlimit(getattr(resource,n)) for n in ['RLIMIT_CPU','RLIMIT_AS','RLIMIT_FSIZE','RLIMIT_NOFILE']},
      platform_process_deadline='Not exposed; campaign supervisor supplies bounded deadlines.',
      tools={x:shutil.which(x) for x in ['blender','rhoPimpleFoam','rhoCentralFoam','blockMesh','surfaceCheck','checkMesh','ccx','gmsh','mpirun','apt-get']})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(probe(),indent=2)+'\n')
    print(a.out)
