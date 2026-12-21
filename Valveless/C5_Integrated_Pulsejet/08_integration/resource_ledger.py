#!/usr/bin/env python3
"""Collect actual solver timing and stored bytes; no inferred monetary quote."""
import datetime,hashlib,json,re,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
rows=[]
for case in sorted((ROOT/'03_gas_exchange/cfd/cases').glob('*')):
    log=case/'log.rhoPimpleFoam'
    if not log.exists():continue
    text=log.read_text();timing=re.findall(r'ExecutionTime\s*=\s*([\d.eE+-]+)\s*s\s+ClockTime\s*=\s*([\d.eE+-]+)\s*s',text)
    ex=case/'exit_codes.json'
    rows.append(dict(case=case.name,solver_cpu_seconds=float(timing[-1][0]) if timing else None,
        solver_wall_seconds=float(timing[-1][1]) if timing else None,
        exit_and_timestamp=json.loads(ex.read_text()) if ex.exists() else None,
        log_sha256=hashlib.sha256(log.read_bytes()).hexdigest(),
        files=sum(1 for q in case.rglob('*') if q.is_file()),bytes=sum(q.stat().st_size for q in case.rglob('*') if q.is_file())))
result=dict(observed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    logical_CPUs=5,approx_memory_GiB=17.6,CFD_max_parallel_serial_processes=2,
    actual_cases=rows,total_solver_CPU_seconds=sum(r['solver_cpu_seconds'] or 0 for r in rows),
    stored_CFD_bytes=sum(r['bytes'] for r in rows),free_disk_bytes=shutil.disk_usage(ROOT).free,
    numerical_reproduction=json.loads((ROOT/'08_integration/reproduction_check/reproduction_summary.json').read_text())['stages'],
    paid_external_compute_started=False,monetary_compute_charge_quote=None,
    budget_note='No cloud/HPC rental action was started. Local runtime is measured; KRW manufacturing/fuel/instrument/test cost was not quoted. Historical500000KRW is not a current acceptance test.',
    software='Blender4.3.2,OpenFOAMv1912,Python3.12.14; exact observed versions are in00_audit/software_resources.json')
(ROOT/'08_integration/resource_execution_ledger.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(dict(cases=len(rows),CPU_seconds=result['total_solver_CPU_seconds'],stored_CFD_bytes=result['stored_CFD_bytes'])))
