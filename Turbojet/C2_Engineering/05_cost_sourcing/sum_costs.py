#!/usr/bin/env python3
"""Review-only cash-cost arithmetic. Unknown costs remain null, never zero.

Usage: python sum_costs.py --usd-krw 1450 --eur-krw 1650 --gbp-krw 1900
No network, external submission, purchasing, or repository changes.
"""
from __future__ import annotations
import argparse
import csv
import json
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from mass_interface import validate_and_export_mass_interface
D = Path(__file__).resolve().parent

def won(x: Decimal) -> int:
    return int(x.quantize(Decimal('1'), rounding=ROUND_HALF_UP))

def read_csv(path: Path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--usd-krw', default='1450')
    ap.add_argument('--eur-krw', default='1650')
    ap.add_argument('--gbp-krw', default='1900')
    ap.add_argument('--budget-krw', default='500000')
    ap.add_argument('--bom', type=Path, default=D/'BOM.csv')
    ap.add_argument('--references', type=Path, default=D/'price_references.csv')
    args = ap.parse_args()
    fx = {k:Decimal(v) for k,v in {'KRW':'1','USD':args.usd_krw,'EUR':args.eur_krw,'GBP':args.gbp_krw}.items()}
    budget = Decimal(args.budget_krw)
    assert budget>0 and all(x>0 for x in fx.values())
    bom, refs = read_csv(args.bom), read_csv(args.references)
    assert len({r['id'] for r in bom}) == len(bom), 'duplicate BOM id'
    missing=[]; known=[]; assumptions=[]
    for r in bom:
        values = [r['price_low_krw'],r['price_high_krw']]
        assert bool(values[0]) == bool(values[1]), f"one bound missing: {r['id']}"
        if r['price_status']=='unquoted':
            assert not any(values), f"unknown cost must stay blank: {r['id']}"
            missing.append(r)
        elif r['price_status']=='user_owned_capital_zero':
            assert values==['0','0'] and r['procurement_mode']=='기보유'
            known.append(r)
        elif r['price_status']=='assumption_unpaid_student_labor':
            assert values==['0','0']
            assumptions.append(r)
        else:
            raise AssertionError(f"Unreviewed original-price status: {r['id']}")
    # A catalogue price is never promoted to an actual selected-BOM price.
    conversions=[]
    for r in refs:
        amount=Decimal(r['displayed_price']); base=amount*fx[r['currency']]
        out=dict(r)
        out.update(displayed_price=str(amount),fx_krw_per_unit=str(fx[r['currency']]),displayed_price_converted_krw=won(base),selected_for_original_bom=False,landed_price_krw=None)
        conversions.append(out)
    lookup={x['id']:x for x in conversions}
    p2 = Decimal(lookup['P02']['displayed_price'])*fx['USD']
    p3 = Decimal(lookup['P03']['displayed_price'])*fx['USD']
    p10= Decimal(lookup['P10']['displayed_price'])*fx['EUR']
    general_low, general_high=Decimal('75')*fx['USD'],Decimal('250')*fx['USD']
    cnc=[]
    for h in ['0.5','1','2','4']:
        t=Decimal(h)
        cnc.append({'assumed_machine_hours':h,'low_krw':won(general_low*t),'high_krw':won(general_high*t),'status':'hypothetical_hours_times_vendor_general_rate_not_a_part_quote','excludes':'material/CAM/setup/inspection/tax/shipping unless supplier explicitly includes them'})
    output={
        'schema_version':'1.1',
        'checked_date_asia_seoul':'2026-10-21',
        'retrieval_clock_observed_utc':'2026-10-20 15:12:39 UTC',
        'price_evidence_limit':'Exa-returned source-page content; cache freshness unknown; no vendor confirmation, binding quote, RFQ transmission or purchase.',
        'budget_krw':won(budget),
        'budget_scope':'one selected engine and required cart/integration, control, instrumentation, consumables, tests and logistics; not all three engine alternatives together',
        'fx':{'kind':'explicit_assumption_not_live_exchange_rate','krw_per_unit':{k:str(v) for k,v in fx.items()}},
        'original_diy':{
            'verdict_ko':'미입증',
            'bom_rows':len(bom),
            'confirmed_new_purchase_or_outsource_price_rows':0,
            'owned_equipment_capital_zero_rows':[r['id'] for r in known],
            'unpaid_student_labor_assumption_rows':[r['id'] for r in assumptions],
            'known_nonpurchase_cash_subtotal_krw':0,
            'qualified_priced_purchase_subset_lower_bound_krw':None,
            'full_cash_total_krw':None,
            'unquoted_required_count':sum(r['necessity']=='필수' for r in missing),
            'unquoted_conditional_count':sum(r['necessity']=='조건부' for r in missing),
            'unquoted_rows':[r['id'] for r in missing],
            'reason':'No compatible, specified purchased/outsourced item has an accepted quote. Factual zeroes refer only to three owned machines; unpaid student labor is an explicit cash-budget assumption. Mandatory costs remain blank and conditional routes unresolved. A zero subtotal cannot establish a free engine or budget compliance.',
            'all_four_constraints':'DIY compressor + <=KRW500000 + total30kg + 15m/s for600s jointly unproven'
        },
        'reference_prices':conversions,
        'conditional_lower_bound_comparisons':[
            {'id':'C01','description_ko':'P02 한 키트를 표시가격 그대로 구매하는 조건부 부품소계; C1 적합성은 미선정','references':['P02'],'purchase_units':1,'subtotal_before_unpriced_extras_krw':won(p2),'unpriced_residual':['shipping','tax/duty','all other engine/cart/test components'],'over_budget_krw':won(p2-budget),'verdict_ko':'이 키트 선택 조건에서는 수치상 초과','usd_krw_break_even':str(budget/Decimal('369.50')),'original_diy_feasibility_inference_allowed':False},
            {'id':'C02','description_ko':'P03 표시가격을 송장금액으로 사용하고 통상 과세수입·관세0·배송0을 낙관 가정한 부품소계','references':['P03'],'price_excluding_import_extras_krw':won(p3),'assumed_import_vat_rate':'0.10','assumed_customs_duty_rate':'0','assumed_shipping_for_sensitivity_only_krw':0,'hypothetical_import_total_krw':won(p3*Decimal('1.10')),'status':'conditional_tax_sensitivity_not_actual_quote; exemptions/classification/invoice unresolved','over_budget_krw':won(p3*Decimal('1.10')-budget),'original_diy_feasibility_inference_allowed':False},
            {'id':'C03','description_ko':'완제품 P60-SE 판매자 VAT포함 표시가격의 단순환산; 자작 압축기 조건 미충족','references':['P10'],'subtotal_before_unpriced_extras_krw':won(p10),'unpriced_residual':['Korea shipping','export VAT adjustment','Korea import taxes/fees','battery/fuel/cart/test/integration'],'over_budget_krw':won(p10-budget),'eur_krw_break_even':str(budget/Decimal('1899')),'verdict_ko':'표시가격/가정환율 조건에서 수치상 초과; 원요구 비교안일 뿐','original_diy_feasibility_inference_allowed':False}
        ],
        'published_generic_cnc_rate':{'source_id':'S10','currency':'USD','low_per_hour':'75','high_per_hour':'250','low_krw_per_hour':won(general_low),'high_krw_per_hour':won(general_high),'status':'supplier_published_general_range_not_korean_quote_or_part_quote','time_required_hours':None,'scenarios':cnc},
        'source_status_counts':dict(Counter(r['price_status'] for r in bom)),
        'school_loan':'No school loan beyond user-owned machines is confirmed; fees, approvals, calibration, transport, wear and consumables remain unquoted.',
        'performed':{'external_rfq_sent':False,'vendor_contacted':False,'purchase':False,'hardware_test':False,'repository_edit':False}
    }
    output['mass_interface'] = validate_and_export_mass_interface(bom,D)
    (D/'results.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with (D/'unpriced_residual.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(bom[0]));w.writeheader();w.writerows(missing)
    lines=['# 합산 결과 — 2026-10-21 KST','',
           f"원래 DIY안: **미입증**. BOM {len(bom)}행 중 필수 {output['original_diy']['unquoted_required_count']}행, 조건부 {output['original_diy']['unquoted_conditional_count']}행 미견적.",
           '', '확정 신규구매/외주 소계와 전체 총액은 산정불가(null). 기보유 장비3종 신규구입비0원 및 학생무급 노무0원 가정은 완성 제작비 하한이 아니다.',
           '', '| 비교 | 조건부 부분소계(원) | 잔여/제한 |','|---|---:|---|',
           f"| P02 키트 1묶음 | {won(p2):,} | 배송·세금·다른 전부 미산정; 원래 BOM 미선정 |",
           f"| P03 키트 + 가정수입VAT | {won(p3*Decimal('1.10')):,} | 통상과세·관세0·배송0 민감도; 실제 도착가 아님 |",
           f"| 완제품 P60-SE | {won(p10):,} | 현지VAT포함 표시가격 단순환산; DIY 미충족 |",'',
           '서로 다른 베어링 대안/단품/키트 또는 서로 다른 제조사 전용부품을 하나의 작동 BOM으로 합산하지 않았다.']
    lines += ['', '질량 연결 보완: BOM33열, 01_load20개 D/F/L 범주 연결. 단위/단계질량·실제탑재수량은 공란, 단계별 총질량 null. LN01/LN02 미확인대여0은 확정비용/질량에 미반영.', 'CT07→B039/B040/B094, CT10 전원→B051(기동+600초+정지/후윤활·냉각). 기상/경사/바퀴관성/냉간견인/ram경계 측정비는 measurement_scope_map.csv의 기존94행 비용묶음으로 연결.']
    (D/'costing_summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'bom_rows':len(bom),'required_unquoted':output['original_diy']['unquoted_required_count'],'conditional_unquoted':output['original_diy']['unquoted_conditional_count'],'original_total_krw':None,'original_verdict':'미입증','original_mass_kg':None,'all_mass_inputs_blank':output['mass_interface']['numeric_mass_fields_all_blank'],'all_20_load_categories_linked':output['mass_interface']['load_ledger_all_categories_have_cost_links'],'P02_conditional_partial_krw':won(p2),'P03_tax_sensitivity_krw':won(p3*Decimal('1.10')),'P10_displayed_price_krw':won(p10)},ensure_ascii=False))
if __name__=='__main__':main()
