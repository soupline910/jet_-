#!/usr/bin/env python3
"""Native ezdxf parse/audit of current source DXFs, without saving repairs."""
import hashlib
import json
from pathlib import Path
import ezdxf

here=Path(__file__).resolve().parent
master=here.parent/"01_parameters"/"master.json"
sha=hashlib.sha256(master.read_bytes()).hexdigest()
rows=[]
for f in sorted((here/"patterns").glob("*.dxf")):
    document=ezdxf.readfile(f)
    audit=document.audit()
    records=[]
    for entity in document.modelspace():
        q={"type":entity.dxftype(),"layer":entity.dxf.layer}
        if entity.dxftype()=="LINE":
            q.update({"start":list(entity.dxf.start),"end":list(entity.dxf.end)})
        elif entity.dxftype()=="ARC":
            q.update({"center":list(entity.dxf.center),"radius":entity.dxf.radius,"start_deg":entity.dxf.start_angle,"end_deg":entity.dxf.end_angle})
        records.append(q)
    issues=lambda entries:[{"code":x.code,"message":x.message,"data":str(x.data)} for x in entries]
    ok=(not audit.errors and not audit.fixes and document.header.get("$INSUNITS")==4
        and all(layer in document.layers for layer in ["NET_GEOMETRY","TRIM_ALLOWANCE","DIMENSIONS","TEXT"])
        and sha in f.read_text(encoding="ascii"))
    rows.append({"path":str(f.relative_to(here)),"sha256":hashlib.sha256(f.read_bytes()).hexdigest(),"INSUNITS":document.header.get("$INSUNITS"),"audit_errors":issues(audit.errors),"automatic_fixes":issues(audit.fixes),"records":records,"status":"PASS" if ok else "FAIL"})
out={"scope":"DXF_NATIVE_PARSER_FORMAT_AND_UNITS_ONLY_NOT_HOT_OR_PROCESS_RELEASE","reader":"ezdxf","reader_version":ezdxf.__version__,"root_master_sha256":sha,"files":rows,"status":"PASS" if len(rows)==5 and all(x["status"]=="PASS" for x in rows) else "FAIL"}
(here/"dxf_native_readback.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"status":out["status"],"files":len(rows),"audit_errors":sum(len(x["audit_errors"]) for x in rows),"automatic_fixes":sum(len(x["automatic_fixes"]) for x in rows),"reader_version":ezdxf.__version__}))
if out["status"]!="PASS":raise SystemExit(1)
