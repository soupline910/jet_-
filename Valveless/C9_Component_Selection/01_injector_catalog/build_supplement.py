#!/usr/bin/env python3
"""Preserve primary fuel-burner alternatives with limits and source provenance."""
import csv, hashlib, json, re
from pathlib import Path

ROOT=Path(__file__).resolve().parent
RAW=ROOT/'evidence/raw'
PAGES=ROOT/'evidence/pages'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def readraw(name):
    d=json.loads((RAW/name).read_text())
    text='\n'.join(c.get('text','') for c in d['response'].get('content',[]) if c.get('type')=='text')
    return d,text
def parts(text): return [s.strip()+'\n' for s in re.split(r'\n(?=# [^\n]+\nURL: )',text) if s.strip()]

ledger=json.loads((ROOT/'SOURCE_LEDGER.json').read_text())
ledger['sources']=[x for x in ledger['sources'] if x['source_id'].startswith(('B','P'))]
jobs=[
 ('okeefe_gas_refetch.json',['G01'],['okeefe_gas_technical.md']),
 ('bullfinch_catalog_fetch.json',['F01'],['bullfinch_catalog.md']),
 ('bullfinch_primary_fetch.json',['F03','F02','F04'],['bullfinch_standard_spares.md','bullfinch_standard_torches.md','bullfinch_spares_prices.md']),
 ('amal_primary_fetch.json',['A02','A03','A01'],['amal_old_pdf_redirect.md','amal_jet_categories.md','amal_technical.md']),
 ('amal_exact_fetch.json',['A04','A05','A06'],['amal_354_27PSC.md','amal_187_series.md','amal_357_series.md']),
 ('amal_55_exact_fetch.json',['A07'],['amal_357_003_55.md'])
]
for raw_name,ids,names in jobs:
    d,text=readraw(raw_name)
    pages=parts(text)
    assert len(pages)==len(ids),(raw_name,len(pages))
    for p,sid,name in zip(pages,ids,names):
        path=PAGES/name;path.write_text(p)
        url=re.search(r'^URL: (.+)$',p,re.M).group(1)
        headings=[x.strip('# ').strip() for x in p.splitlines() if x.startswith('#')]
        limitations=[]
        if sid=='A02':limitations.append('Requested old manufacturer PDF URL resolves to generic Technical page; no old PDF specification retrieved.')
        if sid=='G01':limitations.append('Parser loses radicals in equations. Use manufacturer numeric propane multiplier0.80 rather than visually broken equation; disputed rotameter14.7psig sentence is not used.')
        if sid=='F01':limitations.append('Only maxCharacters22000 extracted. Standard Torch table and gas-pressure footnotes retained; later catalogue content may be truncated. Manufacturer catalogue date not established.')
        ledger['sources'].append({'source_id':sid,'url':url,'source_role':'primary_manufacturer','retrieved_utc':d['retrieved_utc'],'publication_date':'2004-03' if sid=='F03' else None,'source_sections':headings,'page_text':str(path.relative_to(ROOT)),'page_text_sha256':sha(path),'raw_tool_response':str((RAW/raw_name).relative_to(ROOT)),'raw_tool_response_sha256':sha(RAW/raw_name),'original_document_bytes_downloaded':False,'limitations':limitations})

jets=[]
for burner,jet,gph,kw in [(1210,'SP 6 B',94,1.3),(1220,'SP 16 B',181,2.5),(1230,'SP 30 B',325,4.5),(1240,'SP 55 B',601,8.4),(1250,'SP 90 B',907,12.6),(1260,'SP 150 B',1420,19.6),(1270,'SP 250 B',2340,32.5)]:
    jets.append({'manufacturer':'Bullfinch (Gas Equipment) Limited','burner_sku':str(burner),'jet_spare_part_number':jet,'bore_mm':None,'jet_material':None,'jet_connection':None,'burner_connection':'1.0inch x26tpi Whit form female (not slash01 burner range)','LPG_propane_application_confirmed_for_OEM_burner':True,'OEM_pressure_range_bar':[.35,2.0],'pressure_reference_status':'Manufacturer says1bar/2bar for regulated torch supply; gauge basis is customary but not explicitly labelled in extracted footnote. Do not treat as exact absolute pressure or standalone jet differential.','propane_flow_1bar_g_h':gph,'heat_input_1bar_kW':kw,'propane_flow_2bar_g_h_manufacturer_rule':round(gph*1.4,4),'at_2bar_status':'Calculated from explicit OEM catalogue1.4multiplier, not independent measurement.','flow_curve_scope':'Whole torch/burner configuration; not removed bare jet and not a pulsejet.', 'bidirectional_compatible':None,'reverse_curve':None,'numeric_max_temperature_C':None,'actual_propane_Cd':None,'price':{'display':'£1.60 exclVAT' if burner==1210 else None,'amount_ex_VAT':1.60 if burner==1210 else None,'reference_currency':'GBP','currency_code_confirmed':None,'scope':'6B spare jet only' if burner==1210 else None,'stock_confirmed':False},'source_ids':['F01','F02','F03']+(['F04'] if burner==1210 else []),'pulsejet_hot_use_status':'NOT_RELEASED','reason_not_selected_for_engine':'Exact bore, barejet flow/Cd, fuel-side mating thread, thermal/pulsating/reverse service and geometry integration not established.'})

amal=[
 {'manufacturer':'AMAL/Burlen','sku':'354/27PSC','product_name':'3/4inch Injector Propane Gas - Short Choke','bore_mm':None,'body_material':'aluminium family statement; exact alloy not given','propane_application_confirmed':True,'assembly_connection_label':'3/4inch injector; full fuel-side thread and jet match not published on exact product page','price_display':'£78.00 £65.00','price_reference_currency':'GBP','price_tax_basis_confirmed':False,'stock_display':'This item is currently out of stock.','stock_quantity':None,'stock_certainty':'Manufacturer page display at retrieval; live inventory/lead time unverified.','source_ids':['A01','A04'],'fuel_flow_curve':None,'installed_jet_part_number':None,'numeric_max_temperature_C':None,'pulsejet_hot_use_status':'NOT_RELEASED'},
 {'manufacturer':'AMAL/Burlen','sku':'357/003-55','product_name':'Gas Jet55cc -1/8inchBSP Thread','bore_mm':None,'material':None,'connection':'1/8inchBSP; parallel/taper and seat details not specified in exact page','calibrated_size_label':'55cc','calibration_medium':None,'calibration_pressure':None,'calibration_temperature':None,'label_is_propane_standard_cc_per_min':False,'price_display':'£6.48 £5.40','price_reference_currency':'GBP','price_tax_basis_confirmed':False,'stock_display':'In stock','stock_quantity':None,'stock_certainty':'Manufacturer page display; live inventory/overseas delivery unverified.','source_ids':['A03','A06','A07'],'fuel_flow_curve':None,'numeric_max_temperature_C':None,'pulsejet_hot_use_status':'NOT_RELEASED'},
 {'manufacturer':'AMAL/Burlen','sku':'187/001-20','product_name':'Gas Jet20cc -1BA Thread','bore_mm':None,'material':None,'connection':'1BA','calibrated_size_label':'20cc','calibration_medium':None,'calibration_pressure':None,'calibration_temperature':None,'label_is_propane_standard_cc_per_min':False,'price_display':'£6.48 £5.40','price_reference_currency':'GBP','price_tax_basis_confirmed':False,'stock_display':'Available','stock_quantity':None,'stock_certainty':'Manufacturer catalogue list display; live inventory unverified.','source_ids':['A03','A05'],'fuel_flow_curve':None,'numeric_max_temperature_C':None,'pulsejet_hot_use_status':'NOT_RELEASED'}
]
out={'schema':'C9_true_LPG_burner_alternatives_v1','purpose':'Challenge a generic restrictor-only shortlist with actual burner manufacturer products without transferring OEM burner approval to a pulsejet.','bullfinch_jet_burner_pairs':jets,'AMAL_catalogue_candidates':amal,'AMAL_primary_table_images':{'propane_image_url':'https://amalcarb.co.uk/media/wysiwyg/PROPANE-INJECTOR-INFO.jpg','dimensions_image_url':'https://amalcarb.co.uk/media/wysiwyg/injector-dimensions_001_1.jpg','image_url_provenance':'amal_web_open.json / amal_image_tables.json','numerical_rows_visually_verified':False,'reason':'Connector exposed image link but no image bytes in returned payload; Exa reports unexpected content type. Restricted runtime HTTP domains do not include publisher; no shell bypass attempted.','old_pdf_status':'Old AMAL PDF link redirects to technical listing, not PDF specification.'},'non_transfer_rules':['Bullfinch rating belongs to whole OEM assembly; a bare replacement jet does not inherit it.','AMAL xxcc is a calibrated label without retrieved medium/reference pressure; do not interpret as bore(mm), propaneSLPM or petrolcc/min.','Burner heated-target800C or propane flame1900C is not jet maximum service temperature.','NPT, BSP, BA and Whit form threads are distinct; require exact rated mating hardware and verified seat/seal.','A burner application is not evidence for reverse hot-gas backpressure/pulsejet service.']}
(ROOT/'fuel_burner_alternatives.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
with (ROOT/'bullfinch_OEM_propane_table.csv').open('w',newline='') as f:
    fields=['burner_sku','jet_spare_part_number','bore_mm','propane_flow_1bar_g_h','heat_input_1bar_kW','propane_flow_2bar_g_h_manufacturer_rule','flow_curve_scope']
    w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows({k:x[k] for k in fields} for x in jets)
ledger['search_scope']={'Exa_search_requested_results_total':45,'Exa_search_calls':5,'meaning':'Sum of numResults across5 searches, includes overlaps and nonqualifying hits; not45 independent primary sources.','fetch_status':'Exact per-bore primary air tables validated against preserved exact item pages. Supplemental OEM statements retained with scope limits.','Tavily':'Reauthentication error recorded once; no retry.','Firecrawl':'No call made in C9; prior credit exhaustion respected.'}
ledger['raw_response_manifest']=[{'path':str(p.relative_to(ROOT)),'sha256':sha(p),'bytes':p.stat().st_size,'hash_scope':'complete saved connector response wrapper, not publisher original bytes'} for p in sorted(RAW.glob('*.json'))]
(ROOT/'SOURCE_LEDGER.json').write_text(json.dumps(ledger,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'primary_source_records':len(ledger['sources']),'raw_responses':len(ledger['raw_response_manifest']),'bullfinch_pairs':len(jets),'AMAL_candidates':len(amal)},indent=2))
