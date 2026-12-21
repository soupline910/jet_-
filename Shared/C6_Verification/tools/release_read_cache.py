#!/usr/bin/env python3
"""Request eviction of clean cached bytes for owned project files, never alter data.

This is ordinary file-cache management, not a replacement for cgroup admission.
Afterwards the actual memory.current (including remaining cache) is measured.
No cgroup control, host drop_caches, unlink, truncate, or metadata rewrite occurs.
"""
import argparse, json, os, time
from pathlib import Path
from resource_probe import probe
p=argparse.ArgumentParser();p.add_argument('--root',type=Path,action='append',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
before=probe();count=0;total=0;errors=[];start=time.monotonic()
for root in a.root:
    resolved=root.resolve()
    if not str(resolved).startswith('/workspace/'):
        raise SystemExit('Only project workspace files may be advised')
    for base, dirs, files in os.walk(resolved,followlinks=False):
        dirs[:]=[x for x in dirs if x not in ['node_modules','C6_Verification']]
        for name in files:
            f=Path(base)/name
            try:
                if f.is_symlink() or not f.is_file():continue
                size=f.stat().st_size
                if size<65536:continue
                fd=os.open(f,os.O_RDONLY|os.O_NOFOLLOW)
                try:os.posix_fadvise(fd,0,0,os.POSIX_FADV_DONTNEED)
                finally:os.close(fd)
                count+=1;total+=size
            except OSError as e:errors.append({'path':str(f),'error':str(e)})
after=probe()
a.out.write_text(json.dumps(dict(before=before,after=after,files_advised=count,bytes_advised=total,errors=errors,wall_seconds=time.monotonic()-start,scope='Clean file cache only; all scientific file bytes and cgroups preserved.'),indent=2)+'\n')
print(json.dumps({'files_advised':count,'before_bytes':before['cgroup']['memory.current'],'after_bytes':after['cgroup']['memory.current'],'out':str(a.out)}))
