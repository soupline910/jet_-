#!/usr/bin/env python3
"""Extract each exact Type B item curve from preserved Exa responses; no curve scaling."""
import csv, hashlib, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT/'evidence/raw'
PAGES = ROOT/'evidence/pages'
PAGES.mkdir(parents=True, exist_ok=True)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def response_text(path):
    data=json.loads(path.read_text())
    return '\n'.join(c.get('text','') for c in data['response'].get('content',[]) if c.get('type')=='text'),data

def split_pages(text):
    return [s.strip()+'\n' for s in re.split(r'\n(?=# [^\n]+\nURL: )',text) if s.strip()]

def section(text,heading):
    return re.split(r'^## '+re.escape(heading)+r'\s*$',text,maxsplit=1,flags=re.M)[1].split('\n## ',1)[0].strip()

type_text,type_meta=response_text(RAW/'typeb_per_bore_fetch.json')
price_text,price_meta=response_text(RAW/'typeb_prices.json')
price_pages=split_pages(price_text)
ledger=[]
price_by_sku={}
for i,p in enumerate(price_pages,2):
    path=PAGES/f'okeefe_price_page{i}.md'
    path.write_text(p)
    url=re.search(r'^URL: (.+)$',p,re.M).group(1)
    for row in p.splitlines():
        if not re.match(r'\| B-\d+-SS \|',row):
            continue
        fields=[s.strip() for s in row.strip('|').split('|')]
        price_by_sku[fields[0]]={'source_url':url,'source_file':str(path.relative_to(ROOT)),'displayed_price':fields[5],'source_id':f'P{i:02d}'}
    ledger.append({'source_id':f'P{i:02d}','url':url,'source_role':'primary_manufacturer','retrieved_utc':price_meta['retrieved_utc'],'publication_date':None,'source_sections':['Product price table'],'page_text':str(path.relative_to(ROOT)),'page_text_sha256':sha(path),'raw_tool_response':'evidence/raw/typeb_prices.json','raw_tool_response_sha256':sha(RAW/'typeb_prices.json'),'original_document_bytes_downloaded':False})

records=[]
all_points=[]
for k,p in enumerate(split_pages(type_text),1):
    sku=re.search(r'Part Number (B-\d+-SS)',p).group(1)
    url=re.search(r'^URL: (.+)$',p,re.M).group(1)
    path=PAGES/f'okeefe_{sku.lower()}.md'
    path.write_text(p)
    bore=float(re.search(r'([\d.]+) in',section(p,'Orifice Diameter')).group(1))
    cv=float(re.search(r'([\d.]+)',section(p,'C V')).group(1))
    scfh=[{'pressure_psig':float(a),'air_scfh':float(b)} for a,b in re.findall(r'([\d.]+) psig: ([\d.]+)',section(p,'Air Flow at Pressure - Standard Cu. Ft. Per Hour (SCFH)'))]
    slpm={float(a):float(b) for a,b in re.findall(r'([\d.]+) psig \([\d.]+ kPag\): ([\d.]+)',section(p,'Air Flow at Pressure - Standard Liters Per Minute (SLPM)'))}
    assert len(scfh)==14 and len(slpm)==14
    for pt in scfh:
        pt['air_slpm']=slpm[pt['pressure_psig']]
        pt['pressure_axis']='upstream_supply_gauge_psig'
        pt['source_section_scfh']='Air Flow at Pressure - Standard Cu. Ft. Per Hour (SCFH)'
        pt['source_section_slpm']='Air Flow at Pressure - Standard Liters Per Minute (SLPM)'
        pt['source_id']=f'B{k:02d}'
        all_points.append({'sku':sku,'bore_in':bore,'bore_mm':round(bore*25.4,6),**pt,'standard_T_K':294.26111111111106,'standard_p_Pa':101352.9322095696,'source_url':url})
    price=price_by_sku[sku]
    record={
      'sku':sku,'manufacturer':"O'Keefe Controls Co.",'product_family':'Precision Metal Orifices - NPT Hex Nipple, Type B',
      'bore_in':bore,'bore_mm':round(bore*25.4,6),'bore_m':bore*.0254,'bore_tolerance':None,
      'Cv_water':cv,'body_material':'303 SS','connection_a':'1/8 inch NPT male','connection_b':'1/8 inch NPT male',
      'hex_across_flats_in':.4375,'total_length_in':.97,
      'maximum_operating_pressure_psig':4000,'pressure_temperature_derating':None,
      'maximum_temperature_C':None,'minimum_temperature_C':None,
      'numeric_temperature_rating_status':'Not published in reviewed exact-item and family evidence; do not substitute bulk303SS limits.',
      'bidirectional_flow_compatible':True,'reverse_flow_curve_available':False,
      'flow_direction_note':section(p,'Flow Direction'),
      'generic_application':'Precision flow control gases/liquids; restriction, throttling, pneumatic/hydraulic timing, snubbing.',
      'actual_propane_Cd':None,'propane_specific_approval':None,'propane_hot_pulsating_nozzle_qualification':None,
      'flashback_arrestor_qualification':None,'actual_delivered_unit_certificate':None,
      'hot_engine_use_status':'NOT_RELEASED','bench_catalog_use_status':'EXACT_SKU_WITH_PRIMARY_AIR_CURVE',
      'standard_T_K':294.26111111111106,'standard_p_Pa':101352.9322095696,
      'standard_T_source':'70 degrees F','standard_p_source':'14.7 psia','reference_status':'Explicitly stated on exact-item Air Flow Notes.',
      'catalog_p_down_Pa':101352.9322095696,
      'catalog_p_down_status':'Exhaust to atmosphere interpreted from manufacturer gas-flow technical brief and C8I02; item page alone only states standard reference.',
      'catalog_test_upstream_temperature_K':None,
      'engineering_assumed_upstream_T_K':294.26111111111106,
      'upstream_temperature_status':'Standard volumetric reference is explicit; actual gas temperature at the orifice is not independently recorded on exact item page.294.261K is engineering calibration assumption.',
      'air_composition':None,'air_Cd_manufacturer':None,
      'flow_data_status':section(p,'Flow Data Status').replace('N/A','').strip().splitlines()[0].strip(),
      'flow_points':scfh,
      'holdout_availability':{'all_14_source_points_preserved':True,'selection_of_fit_vs_holdout_owner':'04_system_simulation','no_preassigned_holdout':True},
      'price':{'amount':25.95,'display':price['displayed_price'],'currency_symbol':'$','currency_code_confirmed':None,'reference_currency_for_planning':'USD','currency_status':'US manufacturer catalogue dollar symbol; ISO currency not explicitly stated in retrieved item/price text.USD is a reference assumption, not a confirmed quote.','source_id':price['source_id'],'source_url':price['source_url'],'tax_shipping_import_calibration_included':False,'quote_valid_until':None},
      'stock':{'catalogue_listing_confirmed':True,'displayed_action':'Add To Cart Request Quote','quantity':None,'lead_time':None,'current_stock_confirmed':False},
      'source_id':f'B{k:02d}','source_url':url,'source_file':str(path.relative_to(ROOT)),'retrieved_utc':type_meta['retrieved_utc'],
      'limitations':['Generic published air-flow characteristic, not measured delivered sample.','No fuel-gas compatibility certificate or numeric thermal rating found.','Bidirectional compatibility does not imply equal forward/reverse coefficients or flame arresting.','Do not transfer another bore coefficient or use atmospheric air curve directly for arbitrary chamber backpressure.','4000psig exact-item pressure listing is not an assembly safe-operating pressure or a burner/nozzle temperature rating.']
    }
    records.append(record)
    headings=['Flow Direction','Material' if '## Material\n' in p else 'Body Material','Maximum Operating Pressure','Air Flow Notes','Orifice Diameter','Air Flow at Pressure - Standard Cu. Ft. Per Hour (SCFH)','Air Flow at Pressure - Standard Liters Per Minute (SLPM)','Flow Data Status']
    ledger.append({'source_id':f'B{k:02d}','url':url,'source_role':'primary_manufacturer','retrieved_utc':type_meta['retrieved_utc'],'publication_date':None,'source_sections':headings,'page_text':str(path.relative_to(ROOT)),'page_text_sha256':sha(path),'raw_tool_response':'evidence/raw/typeb_per_bore_fetch.json','raw_tool_response_sha256':sha(RAW/'typeb_per_bore_fetch.json'),'original_document_bytes_downloaded':False,'section_line_numbers':{h:next((i for i,l in enumerate(p.splitlines(),1) if l=='## '+h),None) for h in headings}})

output={'schema':'C9_exact_injector_catalog_v1','selection_scope':'Quoteable exact-SKU air calibration/bench shortlist; no hot fuel injector purchase or operating approval.','catalog_records':records,'set_price_reference':{'quantity':5,'subtotal':129.75,'reference_currency':'USD','ISO_currency_confirmed':False,'tax_shipping_import_and_calibration_excluded':True,'all_stock_and_lead_times_unconfirmed':True},'source_ledger':'SOURCE_LEDGER.json'}
(ROOT/'injector_catalog.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
(ROOT/'air_curves.json').write_text(json.dumps({'schema':'C9_per_SKU_primary_air_tables_v1','catalog_records':records},indent=2,ensure_ascii=False)+'\n')
with (ROOT/'air_curves.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(all_points[0]));w.writeheader();w.writerows(all_points)
summary=[]
for r in records:
    summary.append({'sku':r['sku'],'bore_in':r['bore_in'],'bore_mm':r['bore_mm'],'Cv_water':r['Cv_water'],'body_material':r['body_material'],'connection_a':r['connection_a'],'connection_b':r['connection_b'],'maximum_operating_pressure_psig':4000,'maximum_temperature_C':None,'actual_propane_Cd':None,'hot_engine_use_status':r['hot_engine_use_status'],'price_display':'$25.95','reference_currency':'USD_assumed_unconfirmed','stock_confirmed':False,'source_url':r['source_url']})
with (ROOT/'candidate_catalog.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
(ROOT/'SOURCE_LEDGER.json').write_text(json.dumps({'schema':'C9_injector_source_ledger_v1','hash_scope':'SHA256 of preserved extracted source text and connector response; not original website HTML or PDF bytes.','sources':ledger},indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'records':len(records),'points':len(all_points),'source_count':len(ledger),'bore_mm':[r['bore_mm'] for r in records]},indent=2))
