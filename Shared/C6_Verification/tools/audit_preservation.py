#!/usr/bin/env python3
"""Read-only original identity check. Advises release of clean file cache after hashing."""
from pathlib import Path
import datetime, hashlib, json, os, subprocess, time
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'Shared/C6_Verification'
started=time.monotonic()
def digest(p):
    with p.open('rb') as f:
        result=hashlib.file_digest(f,'sha256').hexdigest()
        if hasattr(os,'posix_fadvise'):
            os.posix_fadvise(f.fileno(),0,0,os.POSIX_FADV_DONTNEED)
    return result
def git(*args):
    r=subprocess.run(['git',*args],cwd=ROOT,capture_output=True,text=True)
    return {'command':['git',*args],'returncode':r.returncode,'stdout':r.stdout,'stderr':r.stderr}
rows=[]
for line in (ROOT/'SHA256SUMS').read_text().splitlines():
    if len(line)<67: continue
    expected,path=line[:64],line[66:]
    p=ROOT/path
    actual=digest(p) if p.is_file() else None
    rows.append({'path':path,'expected':expected,'actual':actual,'match':expected==actual})
base=json.loads((OUT/'BASELINE.json').read_text())
parameters={k:{'path':v['path'],'expected':v['sha256'],'actual':digest(ROOT/v['path'])} for k,v in base['parameters'].items()}
diff=git('diff','--name-only','HEAD')
cached=git('diff','--cached','--name-only')
head=git('rev-parse','HEAD')
result=dict(checked_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    original_manifest='SHA256SUMS',original_manifest_sha256=digest(ROOT/'SHA256SUMS'),
    entries=len(rows),mismatches=[r for r in rows if not r['match']],rows=rows,
    parameters=parameters,git_head=head,tracked_diff=diff,index_diff=cached,
    git_status=git('status','--short'),
    original_byte_preservation='PASS' if all(r['match'] for r in rows) and not diff['stdout'] and not cached['stdout'] and head['stdout'].strip()==base['actual_commit'] else 'REVIEW_REQUIRED',
    side_effect_scope='No original writes, git stage/commit/push/clean/reset. POSIX_FADV_DONTNEED advisory on read descriptors only.',
    wall_s=time.monotonic()-started)
(OUT/'preservation_audit.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({k:result[k] for k in ['entries','mismatches','original_byte_preservation','wall_s']}))
