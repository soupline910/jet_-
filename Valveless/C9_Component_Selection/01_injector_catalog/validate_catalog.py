#!/usr/bin/env python3
"""Check extraction fidelity, units, known/unknown boundaries and source hashes."""
import csv, hashlib, json, math, re
from pathlib import Path

ROOT=Path(__file__).resolve().parent
checks=[]
def check(name,ok,details=None):
    checks.append({'name':name,'pass':bool(ok),'details':details})
    assert ok,(name,details)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
data=json.loads((ROOT/'injector_catalog.json').read_text())
records=data['catalog_records']
check('five_distinct_exact_SKUs',len(records)==5 and len({r['sku'] for r in records})==5)
residuals=[]
for r in records:
    src=(ROOT/r['source_file']).read_text()
    check(r['sku']+'_nominal_bore_conversion',math.isclose(r['bore_mm'],r['bore_in']*25.4,abs_tol=1e-10))
    scfh_block=re.search(r'## Air Flow at Pressure - Standard Cu\. Ft\. Per Hour \(SCFH\)(.*?)(?:\n## |\Z)',src,re.S).group(1)
    slpm_block=re.search(r'## Air Flow at Pressure - Standard Liters Per Minute \(SLPM\)(.*?)(?:\n## |\Z)',src,re.S).group(1)
    rawscfh={float(p):float(q) for p,q in re.findall(r'([0-9.]+) psig: ([0-9.]+)',scfh_block)}
    rawslpm={float(p):float(q) for p,q in re.findall(r'([0-9.]+) psig \([0-9.]+ kPag\): ([0-9.]+)',slpm_block)}
    pts=r['flow_points']
    check(r['sku']+'_14_primary_rows',len(pts)==14 and all(p['air_scfh']==rawscfh[p['pressure_psig']] and p['air_slpm']==rawslpm[p['pressure_psig']] for p in pts))
    check(r['sku']+'_increasing_positive_curve',all(p['air_scfh']>0 and p['air_slpm']>0 for p in pts) and all(a['air_scfh']<b['air_scfh'] and a['air_slpm']<b['air_slpm'] for a,b in zip(pts,pts[1:])))
    check(r['sku']+'_reference_explicit',r['standard_T_K']==(70-32)*5/9+273.15 and math.isclose(r['standard_p_Pa'],14.7*6894.757293168,rel_tol=1e-12) and '70°F, 14.7 psia' in src)
    check(r['sku']+'_own_curve_no_hot_Cd',r['actual_propane_Cd'] is None and r['propane_specific_approval'] is None and r['maximum_temperature_C'] is None and r['hot_engine_use_status']=='NOT_RELEASED' and r['flow_data_status']=='Generic')
    check(r['sku']+'_price_and_stock_limits',r['price']['amount']==25.95 and r['price']['currency_code_confirmed'] is None and r['stock']['current_stock_confirmed'] is False)
    for p in pts:
        ratio=abs(p['air_slpm']/(p['air_scfh']*.028316846592*1000/60)-1)
        residuals.append({'sku':r['sku'],'pressure_psig':p['pressure_psig'],'relative_SCFH_SLPM_difference':ratio})
worst=max(residuals,key=lambda x:x['relative_SCFH_SLPM_difference'])
check('SCFH_vs_SLPM_published_rounding_consistency',worst['relative_SCFH_SLPM_difference']<.01,worst)
rows=list(csv.DictReader((ROOT/'air_curves.csv').open()))
check('CSV_contains70_source_points',len(rows)==70)
curve_records=json.loads((ROOT/'air_curves.json').read_text())['catalog_records']
check('JSON_exports_identical',records==curve_records)
ledger=json.loads((ROOT/'SOURCE_LEDGER.json').read_text())
check('source_ids_unique',len({x['source_id'] for x in ledger['sources']})==len(ledger['sources']))
for s in ledger['sources']:
    check(s['source_id']+'_page_and_response_hash',sha(ROOT/s['page_text'])==s['page_text_sha256'] and sha(ROOT/s['raw_tool_response'])==s['raw_tool_response_sha256'])
for f in ledger['raw_response_manifest']:
    check('raw_'+Path(f['path']).stem,sha(ROOT/f['path'])==f['sha256'])
burners=json.loads((ROOT/'fuel_burner_alternatives.json').read_text())
check('OEM_burner_rules_not_barejet_data',all(x['bore_mm'] is None and x['actual_propane_Cd'] is None and x['pulsejet_hot_use_status']=='NOT_RELEASED' and math.isclose(x['propane_flow_2bar_g_h_manufacturer_rule'],1.4*x['propane_flow_1bar_g_h']) for x in burners['bullfinch_jet_burner_pairs']))
check('AMAL_cc_label_not_propane_flow_or_bore',all(x['bore_mm'] is None and x['fuel_flow_curve'] is None and x['pulsejet_hot_use_status']=='NOT_RELEASED' for x in burners['AMAL_catalogue_candidates']))
check('image_table_unread_not_invented',burners['AMAL_primary_table_images']['numerical_rows_visually_verified'] is False)
result={'status':'PASS','checks_passed':len(checks),'checks':checks,'source_primary_records':len(ledger['sources']),'raw_response_count':len(ledger['raw_response_manifest']),'source_point_count':70,'worst_published_unit_conversion_residual':worst,'limitations':'Extraction/data-integrity checks only; no physical sample calibration, actual fuel flow, hot nozzle, stock or engine validation.'}
(ROOT/'verification.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='checks'},indent=2,ensure_ascii=False))
