"""Check selection-data integrity and evidence links; never certify hardware."""
from pathlib import Path
from decimal import Decimal
import datetime
import hashlib
import json
import re
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
checks=[]


def check(name, passed, evidence):
    checks.append({'name':name,'pass':bool(passed),'evidence':evidence})


def read(p): return json.loads(p.read_text())


def main():
    d=read(HERE/'selection_decision.json')
    cat=read(HERE.parent/'01_injector_catalog/injector_catalog.json')
    lookup={r['sku']:r for r in cat['catalog_records']}
    chosen=d['selected_cold_kit']['orifice_SKUs']
    check('Exact selected SKUs are nonempty, unique and in the manufacturer-derived catalogue',
          bool(chosen) and len(chosen)==len(set(chosen)) and set(chosen)<=set(lookup), chosen)
    for part in d['selected_cold_kit']['orifices']:
        check('Selected bore matches exact-SKU catalogue: '+part['sku'],
              abs(part['bore_mm']-lookup[part['sku']]['bore_mm'])<1e-10,part)
    check('Actual engine demand remains unmeasured',d['actual_engine']['fuel_demand_kg_s'] is None,d['actual_engine'])
    check('Engine operating pressure and hot release are not fabricated',
          d['actual_engine']['supply_setpoint_Pa_g'] is None and d['hot_operating_release'] is False,
          {'actual_engine':d['actual_engine'],'hot_operating_release':d['hot_operating_release']})
    check('Characterization envelope explicitly differs from engine requirement',
          d['diagnostic_selection_envelope']['is_actual_C7_requirement'] is False,
          d['diagnostic_selection_envelope'])
    check('Missing full cost is not zero or budget approval',
          d['cost']['full_system_total_KRW'] is None and d['cost']['budget_500000_met'] is None,d['cost'])
    check('No physical preservation/mission overclaim',
          d['C7_modified'] is False and d['C7_capped_stub_repurposed'] is False and d['mission_600s_validated'] is False,
          {k:d[k] for k in ('C7_modified','C7_capped_stub_repurposed','mission_600s_validated')})
    cover=read(HERE/'subset_coverage_check.json')
    check('Original full diagnostic failure is preserved',
          cover['any_subset_covers_original_envelope'] is False and
          d['diagnostic_selection_envelope']['original_full_range_result']=='FAIL',
          cover['original_diagnostic_envelope_g_s'])
    check('Selected three SKUs uniquely retain the original qualified union',
          cover['minimum_count_for_same_qualified_union']==len(chosen)==3 and
          cover['minimum_subsets_for_same_qualified_union']==[sorted(chosen)],
          cover['minimum_subsets_for_same_qualified_union'])
    check('72 cases are explicitly sampled combinations',
          d['assumed_model_box']['scenario_count_per_eligible_SKU']==72 and
          d['assumed_model_box']['guaranteed_actual_tolerances'] is False,
          d['assumed_model_box']['sampling_interpretation'])
    targeted=read(HERE/'coupled_supply_target_summary.json')
    named=[r for r in targeted['rows'] if 'GOK0450200' in r['group_id']]
    bysku={r['sku']:r for r in named}
    check('Exact pressure source example retains B47 fail and conditional B55 pass',
          bysku['B-47-SS']['conditional_600s_source_pass'] is False and
          bysku['B-55-SS']['conditional_600s_source_pass'] is True and
          targeted['actual_source_or_engine_validation'] is False, named)
    for r in targeted['rows']:
        check('Targeted source margin arithmetic: '+r['group_id']+'/'+r['sku'],
              abs(r['P600_bar_abs']-r['required_cylinder_bar_abs']-r['P600_margin_bar'])<1e-10,
              r['P600_margin_bar'])
    branch=targeted['B55_same_source_droop10percent_check']
    check('Droop headroom ambiguity is not an actual hardware failure claim',
          branch['actual_hardware_failure_proven'] is False and
          branch['pd_definition_verified'] is False and
          branch['conditional_600s_source_pass_under_nominal_setpoint_pd'] is False and
          branch['loaded_outlet_pd_alternative']['conditional_600s_source_pass'] is True and
          branch['resolved_10percent_droop_hardware_pass'] is None, branch)
    named_hose=read(HERE/'named_hose_summary.json')
    check('Named hose supplement retains192 conditional samples without replacing generic union',
          named_hose['rows_total']==192 and named_hose['interior_roots']==90 and
          d['named_hose_supplement']['generic_union_replaced'] is False,named_hose['scope'])
    independent=read(HERE.parent/'06_independent/verification.json')
    check('Final independent numerical/ledger verdict is linked without erasing original failures',
          d['independent_numerical_and_raw_ledger_audits_pass'] is True and
          independent['numerical_and_raw_ledger_audits_pass'] is True and
          independent['original_B20_interpolation_model_gate']=='FAIL' and
          independent['original_arbitrary_0p15_to1p5_envelope_gate']=='FAIL' and
          independent['hot_or_complete_physical_assembly_release'] is False,
          d['independent_review_status'])
    for entry in d['independent_evidence']:
        f=(HERE/entry['path']).resolve()
        check('Final independent evidence hash: '+entry['path'],
              hashlib.sha256(f.read_bytes()).hexdigest()==entry['sha256'],entry['sha256'])

    bom=read(HERE/'kit_bom.json')
    bchosen=[r['exact_SKU'] for r in bom['rows'] if r['selection_status']=='SELECTED_CONDITIONAL_CORE' and r['exact_SKU'] in lookup]
    check('BOM selected orifice subset matches decision',sorted(bchosen)==sorted(chosen),bchosen)
    for rel,digest in bom['source_hashes'].items():
        check('BOM source hash: '+rel,hashlib.sha256((HERE.parent/rel).read_bytes()).hexdigest()==digest,rel)
    req=read(HERE/'requirements.json')
    check('All 22 completed-engine functional/cost requirements preserved',
          len(req['rows'])==22 and {r['id'] for r in req['rows']}=={'P'+str(i).zfill(2) for i in range(1,23)},len(req['rows']))
    check('No hidden zero cost or unproven ownership in requirements',
          all(r['missing_cost_is_zero'] is False and r['ownership_or_rental_confirmed'] is False for r in req['rows']),22)
    q=read(HERE/'quote_register.json')
    check('No quote, RFQ or purchase claimed',
          q['actual_supplier_quotes_received'] is False and q['RFQ_sent'] is False and q['purchase_executed'] is False,
          'Local displayed-price and planning register only')
    expected=sum(Decimal(str(lookup[s]['price']['amount'])) for s in chosen)
    check('Selected restrictor subtotal is exact catalogue arithmetic',
          expected==Decimal(str(d['cost']['selected_restrictor_subtotal_displayed_dollars'])),str(expected))
    for row in q.get('partial_budget_scenarios',[]):
        total=row['C7_lowest_planning_KRW']+row['DK305_arithmetic_KRW']+row['3kg_cylinder_product_VAT_arithmetic_KRW']
        check('Partial plan/retail arithmetic is consistent',
              total==row['partial_arithmetic_KRW'] and 500000-total==row['remaining_to_500000_KRW'] and row['is_full_quote_or_lower_bound'] is False,row)
    matching=q['matching_12L_size_partial_plan']
    total=(matching['C7_lowest_planning_KRW']+matching['DK305_VAT_and_base_shipping_arithmetic_KRW']+
           matching['seller5kg_12L_cylinder_product_VAT_arithmetic_KRW'])
    check('Matching12L seller-size partial plan is correct and labelled incomplete',
          total==matching['partial_arithmetic_KRW'] and
          total-500000==matching['difference_over_500000_KRW'] and
          matching['is_full_quote_or_lower_bound'] is False, matching)

    for p in HERE.glob('*.md'):
        s=p.read_text()
        check('No unresolved report markers: '+p.name,
              not re.search(r'<!--\s*(DECISION_TABLE|CALCULATION_TABLE|INTERFACE_TABLE|SUPPLY_AND_BUDGET|FALLBACK|INDEPENDENT_STATUS)',s),p.name)
        for target in re.findall(r'\]\(([^)]+)\)',s):
            if target.startswith(('https://','http://','#','mailto:')): continue
            rel=target.split('#',1)[0].split(' "',1)[0]
            path=(p.parent/rel).resolve()
            # The audit result is written after these checks. Its own link must
            # also work on the first run, before verification.json exists.
            own_output=path==(HERE/'verification.json').resolve()
            check('Local markdown link: '+p.name+' → '+rel,path.exists() or own_output,
                  rel+(' (this command writes the linked audit output)' if own_output else ''))
    claims=read(HERE/'source_to_claim_map.json')
    for c in claims['claims']:
        for rel in c['evidence']:
            check('Claim evidence exists: '+c['id']+' → '+rel,(HERE/rel).exists(),rel)
    ET.parse(HERE/'architecture_KO.svg')
    check('SVG parses as XML',True,'architecture_KO.svg')
    snap=read(HERE/'evidence_snapshot.json')
    for f in snap['source_files']:
        p=(HERE/f['path']).resolve()
        check('Cited source snapshot hash: '+f['path'],p.exists() and hashlib.sha256(p.read_bytes()).hexdigest()==f['sha256'],f['path'])

    report={'schema':'C9_selection_integrity_verification_v1','checked_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'scope':'Decision/BOM/source/price/link consistency only; not hardware, hot operation or dynamic performance validation',
            'checks':checks,'check_count':len(checks),'pass':all(c['pass'] for c in checks)}
    (HERE/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'pass':report['pass'],'checks':len(checks),'failures':[c for c in checks if not c['pass']]},ensure_ascii=False))
    return 0 if report['pass'] else 1


if __name__=='__main__': raise SystemExit(main())
