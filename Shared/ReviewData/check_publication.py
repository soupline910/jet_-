#!/usr/bin/env python3
"""Read-only audit: each immutable C5 file is either Git-indexed or in a raw archive."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
PACKAGES={'Turbojet':'C5_Integrated_Core','Valveless':'C5_Integrated_Pulsejet','Valved':'C5_Integrated_Pulsejet'}
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def main():
    indexed=set(subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().rstrip('\0').split('\0'))
    result=[]
    for engine,package in PACKAGES.items():
        folder=ROOT/engine/package;archive=json.loads((HERE/engine/'manifest.json').read_text())
        assert sha(folder/'SHA256SUMS')==archive['original_C5_manifest_sha256'],engine+' changed immutable manifest'
        regular=0;packed=0;missing=[];changed=[]
        for line in (folder/'SHA256SUMS').read_text().splitlines():
            digest,rel=line.split('  ',1);p=folder/rel;name=p.relative_to(ROOT).as_posix()
            if name in indexed:
                regular+=1
                if sha(p)!=digest:changed.append(name)
            elif name in archive['files']:
                packed+=1
                if archive['files'][name]['sha256']!=digest:changed.append(name)
            else:missing.append(name)
        parts=[]
        for part in archive['parts']:
            p=HERE/engine/part['path'];name=p.relative_to(ROOT).as_posix()
            if name not in indexed or p.stat().st_size!=part['bytes'] or sha(p)!=part['sha256']:parts.append(name)
        row={'engine':engine,'status':'PASS' if not(missing or changed or parts) else 'FAIL','direct_Git_files':regular,'archived_files':packed,'missing':missing,'changed':changed,'bad_or_unindexed_parts':parts,'original_C5_manifest_sha256':sha(folder/'SHA256SUMS')}
        result.append(row)
    print(json.dumps({'status':'PASS' if all(r['status']=='PASS' for r in result) else 'FAIL','packages':result},ensure_ascii=False,indent=2))
    return int(any(r['status']!='PASS' for r in result))
if __name__=='__main__':raise SystemExit(main())
