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
        if is_supply and 'base_primary_code_sha256' in m:
            good=(m['code_sha256']==effective['03_supply_limits/run_targeted_supply.py'] and
                  m['inputs_sha256']==effective['03_supply_limits/targeted_inputs_r0.json'] and
                  m['gates_sha256']==effective['03_supply_limits/targeted_gates_r0.json'] and
                  m['base_primary_code_sha256']==effective['03_supply_limits/run_supply_limits.py'] and
                  json.loads((path.parent/'inputs_frozen.json').read_text())==json.loads((BASE/'03_supply_limits/targeted_inputs_r0.json').read_text()))
            manifests.append({'path':str(path.relative_to(BASE)),
                               'manifest_sha256':digest(path),'kind':'targeted_supply',
                               'separately_frozen_target_inputs_code_and_gates_match':good,'pass':good})
            continue
        if 'script_sha256' in m:
            handoff=BASE/'02_supply_hardware/supply_bom_candidates.json'
            original=BASE/'02_supply_hardware/evidence/history/2026-10-30_bom_I08_wording_correction/supply_bom_candidates_before_I08.json'
            handoff_direct=digest(handoff)==m['frozen_hardware_handoff_sha256']
            handoff_history=False;history_detail=None
            if original.exists():
                old_bom=json.loads(original.read_text());current_bom=json.loads(handoff.read_text())
                old_hose=old_bom['hose_candidate'];current_hose=current_bom['hose_candidate']
                for doc in [old_bom,current_bom]:
                    for row in doc['interfaces']:
                        if row['id']=='I08':
                            row.pop('to_part',None);row.pop('reason',None)
                handoff_history=(digest(original)==m['frozen_hardware_handoff_sha256'] and old_bom==current_bom and old_hose==current_hose)
                history_detail={'old_snapshot':str(original.relative_to(BASE)),
                                'old_sha_matches_recorded_execution_hash':digest(original)==m['frozen_hardware_handoff_sha256'],
                                'current_sha256':digest(handoff),
                                'only_I08_to_part_and_reason_differ':old_bom==current_bom,
                                'whole_hose_object_unchanged':old_hose==current_hose,
                                'snapshot_method':'Posthoc reverse-patch reconstruction; exact recorded SHA256 match. Not claimed as a contemporaneously saved old file.'}
            good=(m['script_sha256']==effective['04_system_simulation/run_hose_supplement.py'] and
                  m['primary_code_sha256']==effective['04_system_simulation/run_coupled_screen.py'] and
                  m['input_sha256']==effective['04_system_simulation/hose_supplement_inputs.json'] and
                  m['primary_input_sha256']==effective['04_system_simulation/input_proposal.json'] and
                  m['catalog_sha256']==effective['01_injector_catalog/air_curves.json'] and
                  (handoff_direct or handoff_history) and
                  json.loads((path.parent/'inputs_frozen_copy.json').read_text())==json.loads((BASE/'04_system_simulation/hose_supplement_inputs.json').read_text()))
            manifests.append({'path':str(path.relative_to(BASE)),
                               'manifest_sha256':digest(path),'kind':'named_hose_supplement',
                               'handoff_current_direct_match':handoff_direct,
                               'handoff_preserved_exact_history_match':handoff_history,
                               'handoff_documentation_delta':history_detail,
                               'frozen_source_and_handoff_hashes_match':good,'pass':good})
            continue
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
    post=BASE/'04_system_simulation/postprocess_r0/postprocess_manifest.json'
    if post.exists():
        m=json.loads(post.read_text());outputs=[]
        for rel,expected in m['outputs'].items():
            outputs.append({'path':rel,'pass':digest(post.parent/rel)==expected})
        good=(m['script_sha256']==effective['04_system_simulation/postprocess_coupled.py'] and
              m['results_manifest_sha256']==digest(BASE/'04_system_simulation/results_r0/run_manifest.json') and
              m['original_verification_sha256']==digest(BASE/'04_system_simulation/results_r0/verification.json') and
              m['source_capacity_sha256']==digest(Path(m['source_capacity_path'])) and all(x['pass'] for x in outputs))
        manifests.append({'path':str(post.relative_to(BASE)),'kind':'postprocess',
                           'manifest_sha256':digest(post),'output_hashes':outputs,'pass':good})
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
