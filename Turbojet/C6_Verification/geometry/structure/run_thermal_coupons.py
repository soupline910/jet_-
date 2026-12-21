#!/usr/bin/env python3
"""Root-queue admitted serial native coupon job; no independent admission."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import shutil

BASE=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--ccx',required=True);ap.add_argument('--library-path',required=True);ap.add_argument('--attempt');ap.add_argument('--manifest',type=Path,default=BASE/'coupon_manifest.json');args=ap.parse_args()
if not (Path(args.library_path)/'libspooles.so.2.2').exists():raise RuntimeError('Explicit library path does not contain libspooles.so.2.2')
manifest=json.loads(args.manifest.read_text());env=dict(os.environ)
env.update({'LD_LIBRARY_PATH':args.library_path,'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','CCX_NPROC_RESULTS':'1','NUMBER_OF_CPUS':'1'})
start=time.monotonic();results=[]
for case in manifest['cases']:
    folder=Path(case['directory']);remaining=180-(time.monotonic()-start)
    if args.attempt:
        target=BASE/'coupon_attempts'/args.attempt/case['id'];target.mkdir(parents=True,exist_ok=True)
        for name in ['model.inp','mesh_contract.json']:
            if (target/name).exists() and (target/name).read_bytes()!=(folder/name).read_bytes():raise RuntimeError('Different attempt input already exists')
            if not (target/name).exists():shutil.copy2(folder/name,target/name)
        folder=target
    if remaining<=0:raise TimeoutError('Coupon job deadline')
    if (folder/'execution.json').exists():raise RuntimeError('Use a fresh scientific run; existing execution present')
    command=[str(Path(args.ccx).resolve()),'-i','model'];launched=time.monotonic()
    with (folder/'native.log').open('w') as log:
        p=subprocess.run(command,cwd=folder,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=remaining,check=False)
    record={'id':case['id'],'command':command,'execution':'COMPLETED' if p.returncode==0 else 'FAILED','exit_code':p.returncode,
        'elapsed_s':time.monotonic()-launched,'ccx_sha256':hashlib.sha256(Path(args.ccx).read_bytes()).hexdigest(),
        'deck_sha256':hashlib.sha256((folder/'model.inp').read_bytes()).hexdigest(),'numerical':'NOT_ASSESSED',
        'model_applicability':'APPLICABLE','experimental_validation':'NOT_APPLICABLE','library_path':args.library_path}
    record['attempt']=args.attempt or 'initial';record['case_directory']=str(folder)
    record['input_manifest']=str(args.manifest.resolve());record['input_manifest_sha256']=hashlib.sha256(args.manifest.read_bytes()).hexdigest()
    (folder/'execution.json').write_text(json.dumps(record,indent=2)+'\n');results.append(record);print(json.dumps(record),flush=True)
    if p.returncode:raise RuntimeError('Native coupon failed; original log preserved')
result_base=BASE/'coupon_attempts'/args.attempt if args.attempt else BASE
(result_base/'native_coupon_execution.json').write_text(json.dumps({'execution':'COMPLETED','elapsed_s':time.monotonic()-start,'cases':results},indent=2)+'\n')
