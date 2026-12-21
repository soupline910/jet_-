#!/usr/bin/env python3
"""Create a content manifest, excluding self-referential review/ephemeral files."""
from pathlib import Path
import argparse, datetime, hashlib, json, os
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'Shared/C6_Verification'
ap=argparse.ArgumentParser();ap.add_argument('--check',action='store_true');args=ap.parse_args()
def digest(p):
    with p.open('rb') as f:
        h=hashlib.file_digest(f,'sha256').hexdigest()
        if hasattr(os,'posix_fadvise'):os.posix_fadvise(f.fileno(),0,0,os.POSIX_FADV_DONTNEED)
    return h
if args.check:
    d=json.loads((OUT/'artifact_manifest.json').read_text());bad=[]
    for r in d['files']:
        p=ROOT/r['path']
        if not p.is_file() or p.stat().st_size!=r['bytes'] or digest(p)!=r['sha256']:bad.append(r['path'])
    print(json.dumps({'checked':len(d['files']),'mismatches':bad}))
    raise SystemExit(1 if bad else 0)
rows=[];exclusions=[]
for group in ['Shared','Turbojet','Valveless','Valved']:
    for p in sorted((ROOT/group/'C6_Verification').rglob('*')):
        if not p.is_file():continue
        rel=p.relative_to(ROOT)
        if 'review_log' in rel.parts or '__pycache__' in rel.parts or p.name in ['heavy_job.lock'] or p in [OUT/'artifact_manifest.json',OUT/'SHA256SUMS']:
            exclusions.append(str(rel));continue
        rows.append({'path':str(rel),'bytes':p.stat().st_size,'sha256':digest(p)})
manifest=dict(frozen_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    baseline_commit=json.loads((OUT/'BASELINE.json').read_text())['actual_commit'],
    scope='New local C6 evidence. Original files are checked separately by preservation_audit.json and source manifests.',
    exclusions_rule='Review packets/logs have separate signed-by-hash snapshots to avoid self-reference; Python bytecode and lock file are ephemeral; this manifest and SHA256SUMS excluded from themselves.',
    excluded_paths=exclusions,files=rows,total_bytes=sum(r['bytes'] for r in rows))
(OUT/'artifact_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
(OUT/'SHA256SUMS').write_text(''.join(f"{r['sha256']}  {r['path']}\n" for r in rows))
print(json.dumps({'files':len(rows),'bytes':manifest['total_bytes'],'manifest_sha256':digest(OUT/'artifact_manifest.json')}))
