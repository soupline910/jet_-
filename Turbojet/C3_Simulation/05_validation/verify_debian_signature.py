"""Verify the saved Debian Release with a public archive keyring, offline."""
from pathlib import Path
import hashlib
import json
import os
import subprocess

OUT=Path(__file__).resolve().parent
SOURCE=OUT.parent/'03_structure/sources'
keyring=Path(os.environ.get('DEBIAN_ARCHIVE_KEYRING','/usr/share/keyrings/debian-archive-keyring.gpg'))
home=OUT/'gpgcheck';home.mkdir(exist_ok=True)
command=['gpg','--homedir',str(home),'--no-default-keyring','--keyring',str(keyring),'--verify',str(SOURCE/'debian_bookworm_Release.gpg'),str(SOURCE/'debian_bookworm_Release')]
log=OUT/'independent_debian_signature.log'
with log.open('w') as f:
    completed=subprocess.run(command,stdout=f,stderr=subprocess.STDOUT,timeout=15)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
record={'command':command,'returncode':completed.returncode,'signed_Release_sha256':sha(SOURCE/'debian_bookworm_Release'),
 'signature_sha256':sha(SOURCE/'debian_bookworm_Release.gpg'),'public_keyring_sha256':sha(keyring),
 'good_signatures_observed':log.read_text().count('Good signature'),
 'scope':'Signature integrity against the installed/public selected Debian archive keyring; no personal web-of-trust certification asserted'}
(OUT/'independent_debian_signature.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record,indent=2))
if completed.returncode or record['good_signatures_observed']==0:raise SystemExit(1)
