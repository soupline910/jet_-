#!/usr/bin/env python3
"""Read and compare all 3,204 pre-existing files, including prior Turbojet C5."""
import hashlib,json,subprocess
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[1]
initial=json.loads((ROOT/'00_audit/baseline_audit.json').read_text())
files=json.loads((ROOT/'00_audit/preexisting_files_sha256.json').read_text())
missing=[];changed=[]
for name,sha in files.items():
    p=REPO/name
    if not p.is_file():missing.append(name)
    elif hashlib.sha256(p.read_bytes()).hexdigest()!=sha:changed.append(name)
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()
status=subprocess.check_output(['git','status','--porcelain','--untracked-files=normal'],cwd=REPO,text=True).splitlines()
allowed={'?? Turbojet/C5_Integrated_Core/','?? Valveless/C5_Integrated_Pulsejet/','?? Valved/C5_Integrated_Pulsejet/'}
other=[s for s in status if s not in allowed]
result=dict(observed_utc=datetime.now(timezone.utc).isoformat(),checked_preexisting_files=len(files),missing=missing,changed=changed,
            HEAD=head,initial_HEAD=initial['HEAD'],head_unchanged=head==initial['HEAD'],git_status=status,unexplained_status_lines=other,
            status='PASS' if not(missing or changed or other) and head==initial['HEAD'] else 'FAIL',
            scope='All initially present content hashes, including untracked Turbojet C5; new local engine review directories are allowed.')
(ROOT/'00_audit/final_preservation_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
raise SystemExit(result['status']!='PASS')
