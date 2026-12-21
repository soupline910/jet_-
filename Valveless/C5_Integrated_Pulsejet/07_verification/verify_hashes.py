#!/usr/bin/env python3
"""Independent frozen-input, protected-file and consumed-artifact inventory."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,hashlib,json,platform,sys

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;REPO=ROOT.parents[1]
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--preservation-only',action='store_true');ap.add_argument('--check-existing',action='store_true');args=ap.parse_args()
    if args.check_existing:
        d=json.loads((HERE/'verification_manifest.json').read_text());bad=[]
        for section in ['consumed_inputs_and_producer_outputs','verification_files']:
            for relative,record in d[section].items():
                p=REPO/relative
                if not p.exists() or sha(p)!=record['sha256']:bad.append(relative)
        print(json.dumps(dict(checked=sum(len(d[k]) for k in ['consumed_inputs_and_producer_outputs','verification_files']),mismatches=bad)))
        if bad:raise SystemExit(1)
        return
    original=json.loads((ROOT/'00_audit/preexisting_files_sha256.json').read_text());changed=[];missing=[]
    for relative,digest in original.items():
        p=REPO/relative
        if not p.exists():missing.append(relative)
        elif sha(p)!=digest:changed.append(relative)
    result=dict(utc=datetime.now(timezone.utc).isoformat(),preexisting_count=len(original),missing=missing,changed=changed,all_preserved=not changed and not missing,
                note='Root inventory includes all3204 initially present files, including untracked TurbojetC5. This check reads content only.')
    (HERE/'preservation_check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    if args.preservation_only:print(json.dumps(result));return
    source=[ROOT/'shared/parameters.json',REPO/'Shared/Blender/generate_concepts.py',REPO/'Valveless/README.md',REPO/'Valved/README.md',REPO/'Valveless/01_valveless_concept.blend',REPO/'Valved/02_valved_concept.blend']
    excluded={'__pycache__','node_modules','viewer','images','failed_runs','failed_attempts','prior_runs','historicalR1_closed_chamberfront','postprocessing_revisions'}
    for folder in ['02_system','03_gas_exchange','04_valve_structure','05_combustion_thermal','06_geometry']:
        for p in (ROOT/folder).rglob('*'):
            if not p.is_file() or any(part in excluded or part.startswith('historical') for part in p.parts):continue
            if p.suffix.lower() in ['.png','.jpg','.jpeg','.mp4','.woff','.woff2','.pyc']:continue
            source.append(p)
    def records(paths):return {str(p.relative_to(REPO)):dict(sha256=sha(p),bytes=p.stat().st_size) for p in sorted(set(paths))}
    own=[p for p in HERE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name not in ['verification_manifest.json','hash_verification.log','manifest_check.log']]
    manifest=dict(generated_utc=datetime.now(timezone.utc).isoformat(),engine=ROOT.parent.name,shared_sha256=sha(ROOT/'shared/parameters.json'),
                  preexisting_preservation=result,python=sys.version,platform=platform.platform(),
                  consumed_inputs_and_producer_outputs=records(source),verification_files=records(own),
                  excluded_active_cross_engine_indexes=[],formerly_active_final_indexes_now_included=['03_gas_exchange/cfd/run_exit_summary.json','03_gas_exchange/provenance_sha256.json'],
                  hash_scope='Current producer numerical inputs/code/results/rawCFD/nativecandidateBLEND+GLB; presentation images/viewers and producer historical archives excluded. Own failed-state/gate archives included. No self-hash.',
                  independent_author_scope='F changed only07_verification and scratch; no primary model imports or authored primary designs')
    (HERE/'verification_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(engine=ROOT.parent.name,preexisting=len(original),preserved=result['all_preserved'],producer_files=len(manifest['consumed_inputs_and_producer_outputs']),verification_files=len(manifest['verification_files']))))

if __name__=='__main__':main()
