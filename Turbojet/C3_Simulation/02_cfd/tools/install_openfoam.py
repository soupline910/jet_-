#!/usr/bin/env python3
"""Locally extract pinned, official Debian OpenFOAM packages; no root/system install.
Runtime system libraries must be compatible with Debian trixie amd64.
The user must satisfy the host's network policy; this script keeps inherited proxy/TLS settings.
"""
from pathlib import Path
import urllib.request,hashlib,json,subprocess,os
base=Path(__file__).resolve().parent
(base/'downloads').mkdir(exist_ok=True);(base/'openfoam').mkdir(exist_ok=True)
records=[]
for record in json.loads((base/'packages.json').read_text()):
 url=record['url'];p=base/'downloads'/url.rsplit('/',1)[1]
 if not p.exists():urllib.request.urlretrieve(url,p)
 actual=hashlib.sha256(p.read_bytes()).hexdigest()
 if actual!=record['sha256']:raise RuntimeError('Package SHA256 mismatch: '+record['package'])
 subprocess.run(['dpkg-deb','-x',str(p),str(base/'openfoam')],check=True)
 records.append(dict(record,verified_sha256=actual,install_command='dpkg-deb -x tools/downloads/'+p.name+' tools/openfoam'))
 print(record['package'],record['version'],actual,flush=True)
(base/'installation.json').write_text(json.dumps(records,indent=2)+'\n')
