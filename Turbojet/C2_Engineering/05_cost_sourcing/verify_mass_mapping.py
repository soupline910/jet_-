#!/usr/bin/env python3
"""Read-only preservation/interface checks; writes its log only in 05_cost_sourcing."""
import csv,hashlib,json
from pathlib import Path
from add_mass_mapping import MASS_FIELDS,MASS_NUMERIC_FIELDS,canonical_old_hash
D=Path(__file__).resolve().parent

def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def main():
    bom=read(D/'BOM.csv');residual=read(D/'unpriced_residual.csv')
    result=json.loads((D/'results.json').read_text(encoding='utf-8'))
    baseline=json.loads((D/'mass_mapping_baseline.json').read_text(encoding='utf-8'))
    m=result['mass_interface']
    assert canonical_old_hash(bom)==baseline['original_fields_sha256']
    assert hashlib.sha256((D/'price_references.csv').read_bytes()).hexdigest()==baseline['price_references_sha256']
    assert [r['id'] for r in bom]==baseline['row_ids']
    assert len(bom)==94 and len(bom[0])==33 and len(residual)==90
    assert all(all(k in r for k in MASS_FIELDS) for r in bom)
    assert all(not r[k] for r in bom for k in MASS_NUMERIC_FIELDS)
    assert all(not r['price_low_krw'] and not r['price_high_krw'] for r in residual)
    assert result['original_diy']['full_cash_total_krw'] is None
    assert result['original_diy']['qualified_priced_purchase_subset_lower_bound_krw'] is None
    assert result['original_diy']['verdict_ko']=='미입증'
    assert result['original_diy']['unquoted_required_count']==83
    assert result['original_diy']['unquoted_conditional_count']==7
    assert m['start_mass_total_kg'] is m['after_hold_mass_total_kg'] is m['after_stop_mass_total_kg'] is None
    assert m['actual_mount_confirmed_count']==0
    assert m['numeric_mass_fields_all_blank'] and m['load_ledger_all_categories_have_cost_links']
    assert len(m['load_ledger_row_ids'])==20 and len(m['load_ledger_rows_missing_start_mass'])==20
    assert m['CT07_linked_bom_rows']==['B039','B040','B094']
    assert m['unconfirmed_LN01_LN02_zero_imported_as_actual_cost_or_mass'] is False
    comparisons=result['conditional_lower_bound_comparisons']
    values={'C01':comparisons[0]['subtotal_before_unpriced_extras_krw'],'C02':comparisons[1]['hypothetical_import_total_krw'],'C03':comparisons[2]['subtotal_before_unpriced_extras_krw']}
    assert values==baseline['expected_comparisons_krw']
    with (D.parent/'01_load'/'measurement_log_template.csv').open(encoding='utf-8-sig',newline='') as f:measurement_fields=set(next(csv.reader(f)))
    scope=read(D/'measurement_scope_map.csv')
    assert len(scope)==7
    ids={r['id'] for r in bom}
    for r in scope:
        assert set(r['bom_ids'].split(';'))<=ids
        assert set(r['load_measurement_fields'].split(';'))<=measurement_fields
        assert r['cost_status']=='unquoted' and r['loan_status']=='unconfirmed'
    edges=read(D/'load_mass_links.csv')
    assert len(edges)==m['candidate_link_count']
    assert all(r['additive_mass_assignment']=='false' and not r['start_mass_kg'] for r in edges)
    samples=[]
    for ident in ['B019','B034','B040','B045','B051','B062','B067','B076','B093','B094']:
        r=next(x for x in bom if x['id']==ident)
        samples.append({k:r[k] for k in ['id','quantity','mount_status','unit_mass_kg','onboard_quantity','load_mass_row_ids','control_item_ids']})
    log={'verification_status':'PASS_INTERFACE_AND_PRESERVATION_ONLY','bom_rows':94,'columns':33,'required_unquoted':83,'conditional_unquoted':7,'old_price_quantity_reference_data_preserved':True,'all_20_load_categories_linked':True,'candidate_links_nonadditive':len(edges),'all_numeric_mass_inputs_blank':True,'actual_mount_confirmed':False,'full_cost_krw':None,'start_mass_kg':None,'verdict_ko':'미입증','unconfirmed_loan_zeros_imported':False,'conditional_price_comparisons_krw':values,'samples':samples,'scope_limit':'No measured mass, valid quote, loan confirmation or hardware performance test was created.'}
    (D/'verification_mass_mapping.json').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in log.items() if k!='samples'},ensure_ascii=False))
if __name__=='__main__':main()
