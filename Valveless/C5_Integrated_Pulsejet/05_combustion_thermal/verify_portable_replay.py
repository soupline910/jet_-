#!/usr/bin/env python3
"""CLI regression: separate data/code paths and preserve producer SHA rejection."""
import argparse,hashlib,json,shutil,subprocess,sys,tempfile
from pathlib import Path


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',default='.');a=ap.parse_args()
    root=Path(a.root).resolve();model=root/'combustion_thermal_model.py'
    parameters=root.parent/'shared/parameters.json';acoustic_dir=root.parent/'02_system/results';acoustic_code=root.parent/'02_system/acoustic_network.py'
    logs=root/'results/portability_logs';logs.mkdir(parents=True,exist_ok=True)
    canonical_csv={p.name:sha(p) for p in (root/'results').glob('*.csv')}
    cases=[]
    with tempfile.TemporaryDirectory(prefix='pulsejet_D_portability_') as temp:
        temp=Path(temp);external=temp/'external_A_outputs';external.mkdir()
        shutil.copyfile(acoustic_dir/'run_manifest.json',external/'run_manifest.json')
        for p in acoustic_dir.glob('*__forced.csv'):shutil.copyfile(p,external/p.name)
        wrong=temp/'different_acoustic_code.py';wrong.write_bytes(acoustic_code.read_bytes()+b'\n# Regression: intentionally altered code bytes.\n')
        for label,data,code,expect_success in [
            ('colocated_default',acoustic_dir,None,True),
            ('external_data_explicit_code',external,acoustic_code,True),
            ('wrong_explicit_code_rejected',external,wrong,False)]:
            out=temp/label
            command=[sys.executable,str(model),'--parameters',str(parameters),'--acoustic-dir',str(data),'--out',str(out)]
            if code:command.extend(['--acoustic-code',str(code)])
            run=subprocess.run(command,text=True,capture_output=True)
            (logs/f'{label}.stdout.log').write_text(run.stdout);(logs/f'{label}.stderr.log').write_text(run.stderr)
            row={'case':label,'command':command,'returncode':run.returncode,'expected_success':expect_success}
            if expect_success:
                assert run.returncode==0,(label,run.stderr)
                replay=json.loads((out/'A_heat_source_replay.json').read_text())
                assert replay['producer_code_path']==str(acoustic_code.resolve())
                assert replay['producer_code_sha256']==sha(acoustic_code)
                assert all(q['exact_acoustic_ledger_gate_pass'] for q in replay['files'])
                row['recorded_code_path']=replay['producer_code_path'];row['recorded_code_sha256']=replay['producer_code_sha256']
                row['numeric_csv_bytes_unchanged']={name:sha(out/name)==value for name,value in canonical_csv.items()}
                assert all(row['numeric_csv_bytes_unchanged'].values())
                shutil.copyfile(out/'A_heat_source_replay.json',logs/f'{label}.replay.json')
            else:
                assert run.returncode!=0 and 'A producer code/manifest SHA mismatch' in run.stderr
                row['expected_SHA_rejection_seen']=True
            row['passed']=True;cases.append(row)
    result={'scope':'CLI path portability and producer hash enforcement only; no physical model changes',
        'model_sha256':sha(model),'parameters_sha256':sha(parameters),
        'canonical_acoustic_directory':str(acoustic_dir),'canonical_acoustic_code_path':str(acoustic_code),
        'canonical_acoustic_code_sha256':sha(acoustic_code),'all_passed':all(r['passed'] for r in cases),'cases':cases}
    (root/'results/portability_check.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'all_passed':result['all_passed'],'cases':[r['case'] for r in cases],'model_sha256':result['model_sha256']},indent=2))


if __name__=='__main__':main()
