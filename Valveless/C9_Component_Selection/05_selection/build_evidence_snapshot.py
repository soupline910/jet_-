"""Freeze hashes of the source files cited by the C9 selection."""
from pathlib import Path
import datetime
import hashlib
import json

HERE=Path(__file__).resolve().parent


def build():
    claims=json.loads((HERE/'source_to_claim_map.json').read_text())
    decision=json.loads((HERE/'selection_decision.json').read_text())
    paths={e for c in claims['claims'] for e in c['evidence']}
    paths.update(decision['calculation_evidence'])
    paths.update(['DECISION_RULE_KO.md','supply_summary.json',
                  '../01_injector_catalog/SOURCE_LEDGER.json',
                  '../02_supply_hardware/source_ledger.json'])
    rows=[]
    for rel in sorted(paths):
        p=(HERE/rel).resolve()
        if not p.is_file(): raise FileNotFoundError(rel)
        b=p.read_bytes()
        rows.append({'path':rel,'size_bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
    d={'schema':'C9_selection_source_snapshot_v1',
       'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
       'hash_scope':'Stored local evidence files, not authenticity of original web bytes or supplied hardware',
       'source_files':rows}
    (HERE/'evidence_snapshot.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'hashed_source_files':len(rows)},ensure_ascii=False))


if __name__=='__main__': build()
