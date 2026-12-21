#!/usr/bin/env python3
"""Sequential C6 Blender readback job. Root queue must admit this before use."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time


ROOT=Path(__file__).resolve().parents[3]


def main():
    ap=argparse.ArgumentParser();ap.add_argument("--root",type=Path,default=ROOT)
    ap.add_argument("--blender",default="/usr/bin/blender");ap.add_argument("--engine",choices=["Turbojet","Valveless","Valved"])
    ap.add_argument("--include-legacy",action="store_true");ap.add_argument("--bvh-audit",action="store_true")
    ap.add_argument("--only-legacy",action="store_true");ap.add_argument("--run-suffix",default="")
    ap.add_argument("--only-role",choices=['physical','cutaway','fluid']);ap.add_argument("--all-bvh-pairs",action="store_true")
    ap.add_argument("--deadline-s",type=float,default=1800);args=ap.parse_args()
    root=args.root.resolve();start=time.monotonic();env=dict(os.environ)
    env.update({"OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1"})
    script=Path(__file__).with_name("blender_extract.py");summary=[]
    for engine in ([args.engine] if args.engine else ["Turbojet","Valveless","Valved"]):
        inventory=json.loads((root/engine/"C6_Verification/geometry/model_inventory.json").read_text())
        for row in inventory["models"]:
            if row["scope"]=="retained_original" and not args.include_legacy:continue
            if args.only_legacy and row["scope"]!="retained_original":continue
            if args.only_role and row['role']!=args.only_role:continue
            out=root/row["run_directory"]
            if args.run_suffix:out=out.with_name(out.name+args.run_suffix)
            if out.exists() and any(out.iterdir()): raise RuntimeError("Use fresh directory: "+str(out))
            out.mkdir(parents=True,exist_ok=True)
            cmd=[args.blender,"--background","--factory-startup","-t","1","--python-exit-code","1",
                 "--python",str(script),"--","--blend",str(root/row["blend"]),"--out",str(out),
                 "--source-unit-m",str(row["source_unit_m"])]
            if args.bvh_audit:cmd.append("--bvh-audit")
            if args.all_bvh_pairs:cmd.append('--all-bvh-pairs')
            remaining=args.deadline_s-(time.monotonic()-start)
            if remaining<=0:raise TimeoutError("Job deadline reached before "+row["id"])
            launched=time.monotonic()
            try:
                with (out/"blender.log").open("w") as log:
                    proc=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,timeout=remaining,check=False)
                state="COMPLETED" if proc.returncode==0 else "FAILED";code=proc.returncode
            except subprocess.TimeoutExpired:
                state="FAILED";code=None
            record={"id":row["id"],"command":cmd,"execution":state,"exit_code":code,
                    "elapsed_s":time.monotonic()-launched,"engine":engine,"output":str(out.relative_to(root)),
                    "numerical":"NOT_ASSESSED","model_applicability":"UNDETERMINED","experimental_validation":"NOT_AVAILABLE"}
            (out/"execution.json").write_text(json.dumps(record,ensure_ascii=False,indent=2)+"\n");summary.append(record)
            print(json.dumps(record),flush=True)
            if state!="COMPLETED":raise RuntimeError("Blender readback failed; inspect scoped log")
    print(json.dumps({"execution":"COMPLETED","models":len(summary),"elapsed_s":time.monotonic()-start}),flush=True)


if __name__=="__main__":main()
