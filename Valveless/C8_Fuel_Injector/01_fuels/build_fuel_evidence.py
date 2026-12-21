#!/usr/bin/env python3
"""Rebuild source ledger, excerpts and pure-component reference table from saved evidence.

No network access, package installation, C1-C7 writes, hot-flow simulation or
product-specific operating setting is performed by this script.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VALVELESS = ROOT.parent.parent
SOURCE = ROOT / 'sources'
ACCESS_DATE = '2026-10-30'


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')


def tool_text(path: Path) -> str:
    obj = json.loads(path.read_text())
    if obj.get('status') == 'fulfilled':
        obj = obj['value']
    structured = obj.get('structuredContent') or {}
    if 'markdown' in structured:
        return structured['markdown']
    return '\n'.join(x.get('text', '') for x in obj.get('content', []) if x.get('type') == 'text')


def span(text: str, begin: str, end: str | None = None, last: bool = False):
    start = text.rfind(begin) if last else text.find(begin)
    if start < 0:
        raise ValueError(f'Missing evidence marker: {begin!r}')
    finish = text.find(end, start + len(begin)) if end else len(text)
    if finish < 0:
        raise ValueError(f'Missing end marker: {end!r}')
    return {
        'start_char': start, 'end_char_exclusive': finish,
        'start_line_1based': text.count('\n', 0, start) + 1,
        'end_line_1based': text.count('\n', 0, finish) + 1,
        'text': text[start:finish].strip(),
    }


SPECS = [
    ('F01', 'NIST Chemistry WebBook: Propane', 'nist_propane',
     'https://webbook.nist.gov/cgi/cbook.cgi?ID=C74986&Units=SI&Mask=7',
     'Formula/Molecular weight; Gas phase thermochemistry; Phase change data; Antoine Equation Parameters',
     'Pure propane CAS 74-98-6. Antoine pressure bar absolute; temperature K; each fit has its own validity range.',
     'Pure-component equilibrium compilation. It does not certify Korean commercial propane composition, vessel withdrawal rate, injector flow or pulsejet performance.'),
    ('F02', 'NIST Chemistry WebBook: Butane', 'nist_butane',
     'https://webbook.nist.gov/cgi/cbook.cgi?ID=C106978&Units=SI&Mask=7',
     'Formula/Molecular weight; Gas phase thermochemistry; Phase change data; Antoine Equation Parameters',
     'Pure n-butane CAS 106-97-8. Antoine pressure bar absolute; temperature K; separate fits below/above about 272.7 K.',
     'Commercial butane can include isobutane, propane and heavier components. This pure n-butane source is not a Korean canister specification.'),
    ('F03', 'NIST Chemistry WebBook: Ethanol', 'nist_ethanol',
     'https://webbook.nist.gov/cgi/cbook.cgi?ID=C64175&Units=SI&Mask=7',
     'Formula/Molecular weight; Condensed phase thermochemistry; Phase change data; Antoine Equation Parameters',
     'Pure ethanol CAS 64-17-5. Liquid combustion enthalpy and standard vaporization enthalpy are distinguished. Low-T Antoine fit starts at 273 K.',
     'Not a water-containing/denatured ethanol product specification. Vapor pressure does not determine droplet lifetime, wall wetting or stable operation.'),
    ('F04', 'NIST Chemistry WebBook: Dodecane', 'nist_dodecane',
     'https://webbook.nist.gov/cgi/cbook.cgi?ID=C112403&Units=SI&Mask=7',
     'Formula/Molecular weight; Condensed phase thermochemistry; Phase change data; Antoine Equation Parameters',
     'Pure n-dodecane CAS 112-40-3 used only as a single-component kerosene-family surrogate. Antoine valid 399.53–490.49 K.',
     'Not actual kerosene, Jet A or JP-8. Single-component volatility, freezing point and chemical kinetics cannot represent a multicomponent distillation curve. Do not use first combustion-enthalpy row automatically.'),
    ('F05', 'US DOE AFDC Fuel Properties Comparison', 'doe_properties',
     'https://afdc.energy.gov/fuels/properties',
     'Energy Content (lower heating value), Energy Content (higher heating value), Physical State rows',
     'AFDC generic fuel classes; Btu per US gallon for propane and E100, distinct CNG/LNG mass basis.',
     'These are generic comparison values, not purchased-batch certificates or a Korean price quotation. Do not treat US gallon as liter or compare gas volumetric flow to liquid gallons.'),
    ('F06', 'RegO LP-Gas Serviceman’s Manual', 'rego_manual',
     'https://www.regoproducts.com/content/dam/pes/pdfs/L-545_Servicemans_Manual.pdf',
     'Printed p3 Information About LP-Gas; p4 Vapor Pressures; p5 Propane Storage Vessels; p7 100 LB. Cylinders; p8–9 ASME guide/temperature multipliers',
     'Manufacturer commercial-quality approximate data. p4 pressures explicitly PSIG; p7 approximate continuous draw for 100 lb propane cylinders.',
     'Printed pages from extracted table of contents; original page images not inspected. US cylinder/tank examples do not qualify a smaller Korean vessel or determine 600 s supply. BTU basis is not relabeled as LHV.'),
]


def build():
    ledger = []
    for sid, title, key, url, location, conditions, limits in SPECS:
        raw = SOURCE / f'{key}_v1.json'
        txt = tool_text(raw)
        md = SOURCE / f'{key}_v1.md'
        md.write_text(txt)
        ledger.append({
            'id': sid, 'title': title, 'url': url, 'access_date_UTC': ACCESS_DATE,
            'retrieval': 'Firecrawl scrape; saved extracted markdown and full tool result',
            'coverage': 'returned extracted text; PDF page images not inspected' if sid == 'F06' else 'returned page markdown',
            'source_location': location, 'applicable_conditions': conditions, 'limits': limits,
            'raw_path': str(raw.relative_to(ROOT)), 'raw_sha256': sha(raw),
            'text_path': str(md.relative_to(ROOT)), 'text_sha256': sha(md),
        })

    for filename in ['skgas_fetch.json', 'propane_korea_1.json']:
        p = SOURCE / filename
        (p.with_suffix('.md')).write_text(tool_text(p))

    sk = SOURCE / 'skgas_fetch.md'
    sktext = sk.read_text()
    sk_comp = span(sktext, '3. 구성성분의 명칭 및 함유량', '4. 응급조치요령')
    ledger.append({
        'id': 'F07', 'title': 'SK Gas 충전소부탄 LPG MSDS AA03598-0000000004',
        'url': 'https://skgas.co.kr/uploaded/%EC%B6%A9%EC%A0%84%EC%86%8C%EB%B6%80%ED%83%84_LPG_MSDS.pdf',
        'access_date_UTC': ACCESS_DATE, 'retrieval': 'Exa search then URL fetch',
        'coverage': 'partial returned text through early p3; section 3 complete; final revision date not retrieved',
        'source_location': 'Printed p2/10, §3 구성성분의 명칭 및 함유량, table and footnotes',
        'applicable_conditions': 'Component ranges mol%; described seasonal butane-heater/vehicle grades and butane-can caveat, not all LPG products.',
        'limits': 'This SDS describes broad supplier product ranges, not current statute verification, a sampled batch, measured vapor composition or available cylinder. No price quote.',
        'raw_path': 'sources/skgas_fetch.json', 'raw_sha256': sha(SOURCE/'skgas_fetch.json'),
        'text_path': 'sources/skgas_fetch.md', 'text_sha256': sha(sk),
        'excerpts': [{'label': 'Section 3 composition', **sk_comp}],
    })
    e1 = SOURCE / 'propane_korea_1.md'
    e1text = e1.read_text()
    e1_mark = '* 부탄 혼합물은 이소부탄(Iso-Butane, CAS번호 : 75-28-5)과 노말부탄(N-Butane, CAS번호 : 106-97-8)으로 구성됨'
    st = e1text.find(e1_mark)
    if st < 0:
        raise ValueError('E1 butane-mixture evidence missing')
    ledger.append({
        'id': 'F08', 'title': 'E1 supplier butane product SDS downloads',
        'urls': ['https://e1.co.kr/file/download?fileNo=445', 'https://www.e1.co.kr/file/download?fileNo=446', 'https://www.e1.co.kr/file/download?fileNo=444'],
        'access_date_UTC': ACCESS_DATE, 'retrieval': 'Exa URL fetch of three discovered official documents',
        'coverage': 'partial extracted text, original page images and final revision dates unavailable',
        'source_location': '§3 구성성분의 명칭 및 함유량 and adjacent butane-mixture footnote',
        'applicable_conditions': 'Supplier butane mixtures contain both isobutane CAS 75-28-5 and n-butane CAS 106-97-8; product classes differ.',
        'limits': 'Exa extraction order is interleaved in portions of these PDFs; use only the unambiguous mixture-identity statement, not reconstructed tables or inferred latest revision.',
        'raw_path': 'sources/propane_korea_1.json', 'raw_sha256': sha(SOURCE/'propane_korea_1.json'),
        'text_path': 'sources/propane_korea_1.md', 'text_sha256': sha(e1),
        'excerpts': [{'label': 'Butane-mixture identity', 'start_char': st, 'end_char_exclusive': st+len(e1_mark), 'start_line_1based': e1text.count('\n',0,st)+1, 'text': e1_mark}],
    })

    mcc = VALVELESS / 'C5_Integrated_Pulsejet/07_verification/sources/mccalley_full.json'
    mt = tool_text(mcc)
    mc_snippets = [
        ('Calibrated fuel measurements, §2.4.1 printed pp28–29', span(mt, 'A Hastings Instruments Model 40 flow meter was calibrated', '2.4.2 2.4.2.1')),
        ('Observed liquid-vapor blockage, §4.3.1 printed pp65–66', span(mt, 'In the second attempt, the goal was to run the jet on gasoline', 'To better understand what was taking place')),
        ('Comparison conditions, chapter 8 printed pp100–101', span(mt, '## 8. Comparison of Propane and Kerosene Fueled Operation', '## 3. Angles', last=True)),
        ('Thermal-history confounding, §8.2 printed pp102–103', span(mt, 'Three reasons for the increase in combustion chamber and intake temperature', '8.3 Frequency Trends')),
    ]
    excerpt_md = ['# McCalley (2006) — C8에서 직접 읽은 보존본 발췌', '',
                  '원 출처: http://lib.ncsu.edu/resolver/1840.16/649',
                  f'보존 원본: `{mcc}`', f'보존 원본 SHA-256: `{sha(mcc)}`',
                  f'읽은 날짜 UTC: {ACCESS_DATE}', '',
                  'C5에 보존된 추출 텍스트를 읽었다. 새 원본 PDF 조회/그림 판독을 수행하지 않았다. 다른 크기·형상·분사기의 실험이므로 C7의 추력·효율·분사 치수·공급 설정·시동 절차로 이전하지 않는다.', '']
    for label, data in mc_snippets:
        excerpt_md += [f'## {label}', '', data['text'], '']
    mcpath = SOURCE/'mccalley_read_excerpts.md'
    mcpath.write_text('\n'.join(excerpt_md))
    ledger.append({
        'id': 'F09', 'title': 'McCalley, Experimental Investigations of Liquid Fueled Pulsejet Engines (2006)',
        'url': 'http://lib.ncsu.edu/resolver/1840.16/649', 'access_date_UTC': ACCESS_DATE,
        'retrieval': 'Read existing C5 preserved extraction; no new web retrieval',
        'coverage': 'Selected actual text from archived full extraction, original PDF figures not inspected',
        'source_location': '§2.4.1 pp28–29; §4.3.1 pp65–66; chapter 8 pp100–101; §8.2 pp102–103 (printed pages)',
        'applicable_conditions': 'Other 25 cm-class pulsejet, different injectors and thermal histories for gas/liquid fuels; calibrated fuel metering and observed liquid vapor blockage.',
        'limits': 'Not C7 U-geometry, not controlled equal-chemical-input thrust comparison. Does not prove propane always outperforms kerosene; do not transfer hardware or operating conditions.',
        'raw_path': str(mcc), 'raw_sha256': sha(mcc),
        'text_path': str(mcpath.relative_to(ROOT)), 'text_sha256': sha(mcpath),
        'excerpts': [{'label': label, **data} for label,data in mc_snippets],
    })

    properties = {
        'schema_version': 1, 'access_date_UTC': ACCESS_DATE,
        'use': 'Sourced scalar references; not measured fuels or release-to-operate inputs.',
        'pressure_units': 'Antoine P bar absolute, T K; source temperature validity enforced.',
        'calorific_note': 'NIST standard combustion enthalpy rows are not labeled as LHV. C8 thermochemistry handles phase-consistent calorific calculation at its declared reference state.',
        'fuels': [
            {'id':'propane','source':'F01','formula':'C3H8','CAS':'74-98-6','MW_g_mol':44.0956,
             'normal_boiling_K':231.1,'boiling_uncertainty_K':0.2,'boiling_kind':'NIST average',
             'standard_combustion_enthalpy_kJ_mol':-2219.2,'combustion_uncertainty_kJ_mol':0.46,'combustion_fuel_phase':'gas','combustion_reference':'Pittam and Pilcher, 1972',
             'standard_vaporization_enthalpy_kJ_mol':16.25,'standard_vaporization_reference':'Majer and Svoboda, 1985',
             'antoine':[{'Tmin_K':230.6,'Tmax_K':320.7,'A':3.98292,'B':819.296,'C':-24.417,'reference':'Rips, 1963'}]},
            {'id':'n_butane','source':'F02','formula':'C4H10','CAS':'106-97-8','MW_g_mol':58.1222,
             'normal_boiling_K':273.0,'boiling_uncertainty_K':1.0,'boiling_kind':'NIST average',
             'standard_combustion_enthalpy_kJ_mol':-2877.5,'combustion_uncertainty_kJ_mol':0.63,'combustion_fuel_phase':'gas','combustion_reference':'Pittam and Pilcher, 1972',
             'standard_vaporization_enthalpy_kJ_mol':22.4,'standard_vaporization_reference':'Reid, 1972',
             'antoine':[{'Tmin_K':195.11,'Tmax_K':272.81,'A':3.85002,'B':909.65,'C':-36.146,'reference':'Aston and Messerly, 1940'}, {'Tmin_K':272.66,'Tmax_K':425.0,'A':4.35576,'B':1175.581,'C':-2.071,'reference':'Das, Reed, et al., 1973'}]},
            {'id':'ethanol_pure','source':'F03','formula':'C2H6O','CAS':'64-17-5','MW_g_mol':46.0684,
             'normal_boiling_K':351.5,'boiling_uncertainty_K':0.2,'boiling_kind':'NIST average',
             'standard_combustion_enthalpy_kJ_mol':-1367.6,'combustion_uncertainty_kJ_mol':0.3,'combustion_fuel_phase':'liquid','combustion_reference':'Chao and Rossini, 1965',
             'standard_vaporization_enthalpy_kJ_mol':42.3,'standard_vaporization_uncertainty_kJ_mol':0.4,'standard_vaporization_reference':'NIST average',
             'antoine':[{'Tmin_K':273.0,'Tmax_K':351.70,'A':5.37229,'B':1670.409,'C':-40.191,'reference':'Kretschmer and Wiebe, 1949'}]},
            {'id':'n_dodecane_surrogate','source':'F04','formula':'C12H26','CAS':'112-40-3','MW_g_mol':170.3348,
             'normal_boiling_K':489.0,'boiling_uncertainty_K':2.0,'boiling_kind':'NIST average','melting_K':263.5,'melting_uncertainty_K':0.3,
             'standard_combustion_enthalpy_kJ_mol':-8086.0,'combustion_uncertainty_kJ_mol':1.2,'combustion_fuel_phase':'liquid','combustion_reference':'Prosen and Rossini, 1945',
             'combustion_selection_note':'Selected named reference, corroborated by -8083.2 and -8090.6 rows; preserved -7901.74 first row is not silently used or deleted.',
             'standard_vaporization_enthalpy_kJ_mol':61.0,'standard_vaporization_uncertainty_kJ_mol':1.0,'standard_vaporization_reference':'NIST average',
             'antoine':[{'Tmin_K':399.53,'Tmax_K':490.49,'A':4.10549,'B':1625.928,'C':-92.839,'reference':'Williamham, Taylor, et al., 1945 as spelled in NIST table'}]},
        ],
        'Korean_commercial_LPG':{
            'source':'F07','product':'SK Gas 충전소부탄 LPG','percent_basis':'mol%',
            'propane_summer_range':[0,10],'propane_winter_range':[25,35],
            'butane_range':[65,100],'pentane_range':[0,5],
            'canister_propane_upper_mol_percent_per_SDS':10,
            'limits':'Ranges are not independent simultaneously achievable compositions or actual batch values. Exact season calendar was not independently verified. Vapor composition is not declared by this liquid product table.',
            'actual_batch_composition':None,'actual_vapor_composition':None,'current_price_KRW_kg':None,
        },
    }
    dump(ROOT/'primary_properties.json', properties)

    pressure_rows=[]
    for fuel in properties['fuels']:
        for tc in [-10, 0, 20, 40]:
            tk=tc+273.15
            fit=next((a for a in fuel['antoine'] if a['Tmin_K'] <= tk <= a['Tmax_K']),None)
            p=10**(fit['A']-fit['B']/(tk+fit['C'])) if fit else None
            pressure_rows.append({'fuel':fuel['id'],'T_C':tc,'T_K':tk,'P_bar_abs':p,
                                  'valid_source_fit':bool(fit),'source':fuel['source'],
                                  'fit_reference':fit['reference'] if fit else '',
                                  'limit':'pure component equilibrium; not regulator outlet or actual withdrawal capacity' if fit else 'not calculated: no NIST Antoine fit covering this T; no extrapolation'})
    with (ROOT/'vapor_pressure_reference.csv').open('w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(pressure_rows[0]));wr.writeheader();wr.writerows(pressure_rows)

    check=[]
    for fuel in properties['fuels']:
        txt=(SOURCE/({'propane':'nist_propane','n_butane':'nist_butane','ethanol_pure':'nist_ethanol','n_dodecane_surrogate':'nist_dodecane'}[fuel['id']]+'_v1.md')).read_text()
        check.append({'check':fuel['id']+'_molecular_weight_in_source','pass':str(fuel['MW_g_mol']) in txt})
        check.append({'check':fuel['id']+'_chosen_combustion_value_in_source','pass':str(fuel['standard_combustion_enthalpy_kJ_mol']) in txt})
        for fit in fuel['antoine']:
            check.append({'check':fuel['id']+'_antoine_coefficients_in_source_'+str(fit['Tmin_K']), 'pass':all(str(fit[k]) in txt for k in ['A','B','C'])})
    check.append({'check':'dodecane_no_out_of_range_ambient_antoine','pass':all(x['P_bar_abs'] is None for x in pressure_rows if x['fuel']=='n_dodecane_surrogate')})
    check.append({'check':'ethanol_no_minus10_extrapolation','pass':next(x for x in pressure_rows if x['fuel']=='ethanol_pure' and x['T_C']==-10)['P_bar_abs'] is None})
    check.append({'check':'n_butane_minus10_below_1_atmosphere','pass':next(x for x in pressure_rows if x['fuel']=='n_butane' and x['T_C']==-10)['P_bar_abs'] < 1.01325})

    dump(ROOT/'source_ledger.json', {'access_date_UTC':ACCESS_DATE,'source_count':len(ledger),'sources':ledger,
         'retrieval_limits':['Firecrawl credits exhausted after six successful primary scrapes; Korean supplier research continued using Exa.', 'No current Korean retail/cylinder quotation or actual lot certificate obtained.', 'Failed schema-validation raw attempts retained as retrieval records, not supporting sources.'],
         'Korean_fuel_price_KRW':None,'exact_commercial_propane_product_specification':None})
    dump(ROOT/'evidence_verification.json', {'checks':check,'all_pass':all(x['pass'] for x in check),
         'meaning':'Source transcription and fit-validity checks only; no hot engine or withdrawal-system validation.'})
    manifest = []
    for p in sorted(ROOT.rglob('*')):
        if p.is_file() and p.name!='artifact_manifest.json':
            manifest.append({'path':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':sha(p)})
    dump(ROOT/'artifact_manifest.json', {'files':manifest,'scope':'01_fuels only; refresh by rerunning build_fuel_evidence.py'})
    print(json.dumps({'sources':len(ledger),'transcription_checks':len(check),'all_pass':all(x['pass'] for x in check),'vapor_pressure_rows':len(pressure_rows)},ensure_ascii=False))


if __name__=='__main__':
    build()
