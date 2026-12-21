"""Verify effective approved freeze and run manifests, including old code history."""
from __future__ import annotations
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from independent_math import digest

HERE=Path(__file__).resolve().parent
BASE=HERE.parent


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=HERE/'raw/run_lineage_audit.json')
    args=ap.parse_args()
    freezes=[];effective={}
    for path in sorted((BASE/'00_basis').glob('*FREEZE*.json')):
        doc=json.loads(path.read_text());freezes.append({'path':str(path.relative_to(BASE)),'sha256':digest(path),'record':doc})
        for rel,expected in doc.get('files',{}).items():effective[rel]=expected
    revision=BASE/'00_basis/COUPLED_CODE_R1_FREEZE.json'
    old=[]
    if revision.exists():
        r=json.loads(revision.read_text())
        effective['04_system_simulation/run_coupled_screen.py']=r['new_code_sha256']
        archived=BASE/'04_system_simulation/history/run_coupled_screen_R0_pilot.py'
        old.append({'path':str(archived.relative_to(BASE)),
                    'expected':r['old_pilot_code_sha256'],'actual':digest(archived),
                    'pass':digest(archived)==r['old_pilot_code_sha256']})
    checks=[]
    for rel,expected in effective.items():
        path=BASE/rel;actual=digest(path)
        checks.append({'path':rel,'expected':expected,'actual':actual,'pass':actual==expected})
    manifests=[]
    paths=list((BASE/'03_supply_limits/results').glob('*/run_manifest.json'))
    paths+=list((BASE/'04_system_simulation').glob('*/run_manifest.json'))
    for path in sorted(paths):
        m=json.loads(path.read_text());is_supply='03_supply_limits' in str(path)
        key='inputs_sha256' if is_supply else 'input_sha256'
        allowed_codes=({effective['03_supply_limits/run_supply_limits.py']} if is_supply else
                       {effective['04_system_simulation/run_coupled_screen.py']}|{x['expected'] for x in old})
        rootdir='03_supply_limits' if is_supply else '04_system_simulation'
        inputname='inputs.json' if is_supply else 'input_proposal.json'
        expected_input=effective[rootdir+'/'+inputname]
        expected_gate=effective[rootdir+'/gates.json']
        inputcopy=path.parent/('inputs_frozen.json' if is_supply else 'inputs_frozen_copy.json')
        # Primary input copies are JSON reserialization, so compare structures;
        # run hashes must still agree with the actual original frozen bytes.
        samecopy=json.loads(inputcopy.read_text())==json.loads((BASE/rootdir/inputname).read_text())
        good=m['code_sha256'] in allowed_codes and m[key]==expected_input and m['gates_sha256']==expected_gate and samecopy
        manifests.append({'path':str(path.relative_to(BASE)),'manifest_sha256':digest(path),
                           'code_sha256':m['code_sha256'],'input_hash_matches':m[key]==expected_input,
                           'gate_hash_matches':m['gates_sha256']==expected_gate,
                           'frozen_input_structure_matches':samecopy,
                           'code_has_effective_or_preserved_approved_version':m['code_sha256'] in allowed_codes,
                           'pass':good})
    result={'schema':'c9-independent-run-lineage-v1','created_utc':datetime.now(timezone.utc).isoformat(),
            'freeze_records':freezes,'effective_frozen_file_checks':checks,
            'preserved_old_code_checks':old,'run_manifest_checks':manifests,
            'independent_gate_sha256':digest(HERE/'gates.json'),
            'audit_code_sha256':digest(Path(__file__)),
            'pass':all(x['pass'] for x in checks+old+manifests)}
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'out':str(args.out),'pass':result['pass'],'effective_files':len(checks),
                      'preserved_codes':len(old),'run_manifests':len(manifests)}))


if __name__=='__main__':main()
