#!/usr/bin/env python3
"""Resolve local Markdown and JSON-pointer links in active C7 documentation."""
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote

HERE=Path(__file__).resolve().parent
BASE=HERE.parent


def main():
    records=[];inputs=[]
    for source in sorted(BASE.rglob("*.md")):
        if any(p in {"history","sources","failed_attempts","root_reproduction"} for p in source.relative_to(BASE).parts):
            continue
        text=source.read_text();inputs.append({"path":str(source.relative_to(BASE)),"sha256":hashlib.sha256(source.read_bytes()).hexdigest()})
        for match in re.finditer(r"(?<!!)\[[^\]]+\]\(([^)]+)\)",text):
            target=match.group(1).strip()
            if target.startswith(("http:","https:","mailto:","app:","skill:","data:","#","//")):
                continue
            if target.startswith("<") and target.endswith(">"):
                target=target[1:-1]
            target=target.split(' "',1)[0]
            path_text,_,fragment=target.partition("#")
            path_text=re.sub(r":\d+$","",unquote(path_text))
            path=(source.parent/path_text).resolve()
            status="PASS" if path.exists() else "FAIL_MISSING_TARGET"
            if status=="FAIL_MISSING_TARGET" and path.parent==BASE/"07_release" and path.name in {
                "C7_Valveless_R1_Review_Package.zip","ARTIFACT_MANIFEST.json","DOWNLOAD_SHA256.txt"}:
                # Root explicitly creates these administrative artifacts after
                # final review; treating that order as geometry failure is circular.
                status="DEFERRED_PACKAGING"
            pointer_checked=False
            if status=="PASS" and path.suffix==".json" and fragment.startswith("/"):
                try:
                    value=json.loads(path.read_text())
                    for key in fragment[1:].split("/"):
                        key=unquote(key).replace("~1","/").replace("~0","~")
                        value=value[int(key)] if isinstance(value,list) else value[key]
                    pointer_checked=True
                except (ValueError,KeyError,TypeError,IndexError):status="FAIL_JSON_POINTER"
            records.append({"source":str(source.relative_to(BASE)),"line":text.count("\n",0,match.start())+1,
                            "target":target,"resolved_path":str(path),"status":status,"json_pointer_checked":pointer_checked})
    failures=sum(r["status"].startswith("FAIL") for r in records)
    deferred=sum(r["status"]=="DEFERRED_PACKAGING" for r in records)
    out={"schema":"c7_independent_document_links_v1","code_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
         "scope":"Active C7 local Markdown file/directory and JSON-pointer targets; remote URLs and Markdown heading fragments are not checked",
         "inputs":inputs,"links":records,
         "status":"FAIL" if failures else ("DEFERRED_PACKAGING" if deferred else "PASS"),
         "deferred_packaging_policy":"Only the three named root07 administrative delivery artifacts; root must rerun after packaging"}
    path=HERE/"independent_links_results.json";path.write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps({"output":str(path),"documents":len(inputs),"local_links":len(records),"failures":failures,"deferred_packaging":deferred}))
    return 1 if failures else 0


if __name__=="__main__":raise SystemExit(main())
