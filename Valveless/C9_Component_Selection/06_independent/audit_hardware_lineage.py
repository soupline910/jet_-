"""Independent saved-evidence and frozen-lineage audit for C9 hardware."""
from __future__ import annotations
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from independent_math import digest

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
REPO=BASE.parents[1]


def strings(x):
    if isinstance(x,dict):
        for v in x.values():yield from strings(v)
    elif isinstance(x,list):
        for v in x:yield from strings(v)
    elif isinstance(x,str):yield x


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=HERE/'raw/hardware_lineage_audit.json')
    args=ap.parse_args();b=BASE/'02_supply_hardware'
    ledger=json.loads((b/'source_ledger.json').read_text())
    checks=[];sources=[]
    for row in ledger:
        p=b/row['page_archive'];raw=b/row['raw_archive']
        text=p.read_text()
        sources.append({'id':row['source_id'],'page':str(p.relative_to(BASE)),
                         'page_bytes':p.stat().st_size,'page_sha256':digest(p),
                         'raw':str(raw.relative_to(BASE)),'raw_sha256':digest(raw),
                         'pass':digest(p)==row['page_text_sha256'],
                         'scope':'preserved connector text, not original PDF/HTML bytes'})
    manifest=json.loads((b/'artifact_manifest.json').read_text())
    files=[]
    for row in manifest['files']:
        p=b/row['path'];ok=p.exists()
        files.append({'path':str(p.relative_to(BASE)),
                      'pass':bool(ok and p.stat().st_size==row['bytes'] and digest(p)==row['sha256'])})
    page={r['source_id']:(b/r['page_archive']).read_text() for r in ledger}
    def check(id,source,predicate,claim):
        checks.append({'id':id,'source_id':source,'claim':claim,'pass':bool(predicate)})
    check('H-C01','H03','01-542-16' in page['H03'] and '12 kg/h' in page['H03'] and
          'fazie ciekłej' in page['H03'],'Exact GOK model/title capacity and explicit liquid-phase exclusion in recovered source')
    check('H-C02','H04','pd + 1.5 bar to 16.0 bar' in page['H04'] and
          '-20 °C to +50 °C' in page['H04'],'GOK minimum inlet headroom1.5bar and ambient-20..50C')
    check('H-C03','H11','024/DC [V/Hz]' in page['H11'] and
          any('322103' in s and '0.54' in s and '0…6' in s and 'FKM' in s for s in page['H11'].splitlines()) and
          'Ordering chart DIN EN 161 (PO19)' in page['H11'],
          'Exact322103 row in PO19 ordering chart,24VDC,DN4,Kv water.54,gasDC0..6bar,FKM')
    check('H-C04','H12','PS 10 bar' in page['H12'] and '-30 °C' in page['H12'] and
          '0450200' in page['H12'],'GOK hose0450200 recovered body and PS/cold-resistance context')
    check('H-C05','H13',all(v in page['H13'] for v in ['7.1','12','24','6.1','9.6','11.9']),
          'Cylinder advertised water volumes/empty masses, without promoting seller data to certified vaporization/UA')
    bom=json.loads((b/'supply_bom_candidates.json').read_text())
    check('H-C06','BOM',bom['total_price_KRW'] is None and bom['known_price_component_totals_are_not_system_cost'],
          'Unquoted completed system cost is not0 and budget completion is not claimed')
    check('H-C07','BOM',all(r['adapter_SKU'] is None for r in bom['interfaces']) and
          any('not_closed'==r['status'] for r in bom['interfaces']),
          'Missing adapter/seat/seal evidence retained; LH/BSP/NPT/capped C7 stub interfaces not silently treated as closed')
    handed=json.loads((b/'pressure_handoff.json').read_text())
    pressure=[]
    for r in handed['GOK_points']:
        expected=101325+r['outlet_nominal_bar']*1e5
        pressure.append({'nominal_bar':r['outlet_nominal_bar'],
                         'outlet_abs_Pa':r['outlet_assumed_abs_Pa'],
                         'inlet_abs_Pa':r['inlet_minimum_assumed_abs_Pa'],
                         'pass':r['outlet_assumed_abs_Pa']==expected and
                                 r['inlet_minimum_assumed_abs_Pa']==expected+150000 and
                                 'assumption' in r and bool(r['assumption'])})
    baseline=json.loads((BASE/'00_basis/baseline.json').read_text())
    lineage=[]
    for rel,expected in baseline['source_files'].items():
        p=REPO/rel
        lineage.append({'path':rel,'expected':expected,'actual':digest(p),
                        'pass':digest(p)==expected})
    correction=b/'source_correction_record.json'
    correction_check={'present':correction.exists()}
    if correction.exists():
        correction_check.update({'sha256':digest(correction),'record':json.loads(correction.read_text())})
    result={'schema':'c9-independent-hardware-lineage-audit-v1',
            'created_utc':datetime.now(timezone.utc).isoformat(),
            'audit_code_sha256':digest(Path(__file__)),
            'source_hash_checks':sources,'hardware_artifact_hash_checks':files,
            'claim_checks':checks,'pressure_station_arithmetic':pressure,
            'C7_C8_baseline_hashes':lineage,'source_locator_correction':correction_check,
            'actual_600s_supply_verdict':'MISSING_INPUT: actual cylinder V/fill/UA/fuel/withdrawal and regulator curve not qualified',
            'hot_hardware_verdict':'NOT_RELEASED: restrictor propane/thermal approval and actual complete interface chain are missing',
            'checker_correction':'Original audit r0 incorrectly required the substring assum inside the assumption explanation. The explicit assumption field and nonempty manufacturer-reference caveat satisfy the logical label condition. R0 checker and failed receipt are retained; no primary arithmetic or threshold changed.',
            'pass':all(r['pass'] for r in sources+files+checks+pressure+lineage)}
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'out':str(args.out),'pass':result['pass'],'source_count':len(sources),
                      'artifact_count':len(files),'checks':checks,'baseline_count':len(lineage)}))


if __name__=='__main__':main()
