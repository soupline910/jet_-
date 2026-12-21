#!/usr/bin/env python3
"""Refresh the manufacturing artifact manifest after all readbacks and reports."""
import hashlib
import json
from pathlib import Path

H=Path(__file__).resolve().parent
mf=H.parent/"01_parameters"/"master.json"
sha=hashlib.sha256(mf.read_bytes()).hexdigest()
p=json.loads((H/"manufacturing_proposal.json").read_text(encoding="utf-8"))
if p["root_parameter_sha256"]!=sha:
 raise SystemExit("master/supplement binding mismatch")
artifacts=[]
for f in sorted(H.rglob("*")):
 if f.is_file() and f.name!="artifact_manifest.json" and "__pycache__" not in f.parts:
  artifacts.append({"path":str(f.relative_to(H)),"sha256":hashlib.sha256(f.read_bytes()).hexdigest(),"bytes":f.stat().st_size})
out={"root_master_path":p["root_parameter_path"],"root_master_sha256":sha,"root_master_revision":json.loads(mf.read_text(encoding="utf-8"))["revision"],"generator":"refresh_manifest.py after all generation/readback checks","release":"NOMINAL_COLD_GEOMETRY_AND_PROCESS_PROPOSALS_ONLY","artifacts":artifacts}
(H/"artifact_manifest.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"status":"manifest_current","files":len(artifacts),"master_sha256":sha}))
