#!/usr/bin/env python3
"""Validate cost-to-mass coverage; deliberately never sum many-to-many cost links."""
from __future__ import annotations
import csv,hashlib,json
from collections import Counter
from pathlib import Path
from add_mass_mapping import MASS_FIELDS,MASS_NUMERIC_FIELDS,canonical_old_hash

def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def validate_and_export_mass_interface(rows, directory):
    d=Path(directory)
    baseline=json.loads((d/'mass_mapping_baseline.json').read_text(encoding='utf-8'))
    assert canonical_old_hash(rows)==baseline['original_fields_sha256'],'Original BOM fields changed beyond recorded B016 wording correction.'
    assert [r['id'] for r in rows]==baseline['row_ids']
    assert hashlib.sha256((d/'price_references.csv').read_bytes()).hexdigest()==baseline['price_references_sha256']
    assert all(all(k in r for k in MASS_FIELDS) for r in rows),'Mass interface columns missing; run add_mass_mapping.py'
    expected_load={f'D{x:02d}' for x in range(1,14)}|{f'F{x:02d}' for x in range(1,7)}|{'L01'}
    load_path=d.parent/'01_load'/'mass_budget_template.csv'
    load_rows=read_csv(load_path) if load_path.exists() else []
    if load_rows:assert {r['row_id'] for r in load_rows}==expected_load
    measurement_path=d.parent/'01_load'/'measurement_log_template.csv'
    measurement_fields=set()
    if measurement_path.exists():
        with measurement_path.open(encoding='utf-8-sig',newline='') as f:measurement_fields=set(next(csv.reader(f)))
    controls_path=d.parent/'06_controls_tests'/'cost_mass_register.csv'
    controls=read_csv(controls_path) if controls_path.exists() else []
    allowed_controls={f'CT{x:02d}' for x in range(1,14)}|{'LN01','LN02'}
    if controls:assert {r['item_id'] for r in controls}==allowed_controls
    edges=[];coverage={k:[] for k in sorted(expected_load)}
    for row in rows:
        ids=[x for x in row['load_mass_row_ids'].split(';') if x]
        assert set(ids)<=expected_load
        controls_ids={x for x in row['control_item_ids'].split(';') if x}
        assert controls_ids<=allowed_controls
        if measurement_fields:
            assert {x for x in row['load_measurement_fields'].split(';') if x}<=measurement_fields
        for number in MASS_NUMERIC_FIELDS:
            if row[number]:assert row['mass_evidence'] and row['mass_status'].startswith('VERIFIED'),'No unsupported numerical mass entry allowed.'
        for target in ids:
            coverage[target].append(row['id'])
            edges.append({'bom_id':row['id'],'load_mass_row_id':target,'link_type':row['mass_link_type'],'deployment_scope':row['deployment_scope'],'mount_status':row['mount_status'],'additive_mass_assignment':'false','unit_mass_kg':row['unit_mass_kg'],'onboard_quantity':row['onboard_quantity'],'start_mass_kg':row['start_mass_kg'],'mass_evidence':row['mass_evidence'],'allocation_rule':row['mass_accounting_rule']})
    assert all(coverage.values()),'An entire D/F/L ledger category lacks cost coverage.'
    edge_fields=['bom_id','load_mass_row_id','link_type','deployment_scope','mount_status','additive_mass_assignment','unit_mass_kg','onboard_quantity','start_mass_kg','mass_evidence','allocation_rule']
    with (d/'load_mass_links.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=edge_fields);w.writeheader();w.writerows(edges)
    mass_samples=[]
    for ident in ['B019','B034','B040','B045','B051','B062','B064','B067','B076','B093','B094']:
        mass_samples.append({k:next(r for r in rows if r['id']==ident)[k] for k in ['id','quantity','price_status','price_low_krw','price_high_krw']+MASS_FIELDS})
    summary={
        'status':'UNPROVEN_NO_MEASURED_MASSES_OR_MOUNT_CONFIRMATIONS',
        'original_fields_preserved_after_recorded_B016_wording_correction':True,
        'price_quantity_source_fields_preserved':True,
        'price_references_unchanged':True,
        'bom_rows':len(rows),
        'new_mass_interface_fields':MASS_FIELDS,
        'numeric_mass_fields_all_blank':all(not r[k] for r in rows for k in MASS_NUMERIC_FIELDS),
        'actual_mount_confirmed_count':sum(r['mount_status']=='verified_onboard' for r in rows),
        'mass_limit_kg_user_requirement':30,
        'unit_mass_times_actual_quantity_rule':'Only a uniquely allocated retained physical component with evidence: component_mass=unit_mass_kg*onboard_quantity. Material/process/assembly cost rows are not additive.',
        'start_mass_total_kg':None,'after_hold_mass_total_kg':None,'after_stop_mass_total_kg':None,
        'total_mass_reason':'No measured unit/assembly masses and mounted quantities. D/F/L links are candidate coverage links with unresolved allocation boundaries; never sum every link or blank as zero.',
        'load_ledger_file_read':str(load_path) if load_rows else None,
        'load_ledger_row_ids':sorted(expected_load),
        'load_ledger_all_categories_have_cost_links':all(coverage.values()),
        'load_ledger_rows_missing_start_mass':[r['row_id'] for r in load_rows if not r['start_mass_kg']],
        'candidate_link_count':len(edges),
        'coverage_bom_ids_by_load_row':coverage,
        'deployment_scope_counts':dict(Counter(r['deployment_scope'] for r in rows)),
        'mount_status_counts':dict(Counter(r['mount_status'] for r in rows)),
        'measurement_fields_match_01_load_header':bool(measurement_fields),
        'controls_register_read':str(controls_path) if controls else None,
        'CT07_linked_bom_rows':[r['id'] for r in rows if 'CT07' in r['control_item_ids'].split(';')],
        'B051_energy_scope':'start + 600s run + shutdown/deceleration/stop + post-lubrication/cooldown; all energy/size/mass unverified',
        'unconfirmed_LN01_LN02_zero_imported_as_actual_cost_or_mass':False,
        'mass_or_loan_or_price_data_invented':False,
        'sample_rows':mass_samples,
    }
    (d/'mass_mapping_checks.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return summary
