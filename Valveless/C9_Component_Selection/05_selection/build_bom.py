"""Build C9 selection-owned procurement artefacts, without running solvers."""
from pathlib import Path
import csv
import hashlib
import json

HERE = Path(__file__).resolve().parent
C9 = HERE.parent


def read(relative):
    return json.loads((C9 / relative).read_text())


def build():
    decision = json.loads((HERE / 'selection_decision.json').read_text())
    chosen = set(decision['selected_cold_kit']['orifice_SKUs'])
    catalogue = read('01_injector_catalog/injector_catalog.json')
    hardware = read('02_supply_hardware/supply_bom_candidates.json')
    regs = read('02_supply_hardware/regulator_candidates.json')['regulators']
    rows = []

    def add(id_, role, qty, sku, status, interfaces, gaps, source, price=None, currency=None, price_basis=None):
        rows.append(dict(id=id_, role=role, quantity=qty, exact_SKU=sku,
                         selection_status=status, interfaces=interfaces,
                         remaining_acceptance=gaps, source=source,
                         displayed_unit_price=price, displayed_currency=currency,
                         displayed_price_basis=price_basis or 'UNQUOTED; not zero',
                         landed_unit_price_KRW=None, ownership_or_rental_evidence=None,
                         missing_cost_is_zero=False))

    for r in regs:
        if r['id'] not in ('R_GOK_0154216', 'R_DK305'):
            continue
        main = r['id'] == decision['selected_cold_kit']['regulator_id']
        add('B01' if main else 'A01', 'LPG 기상 조압', 1, r['order_number'],
            'SELECTED_CONDITIONAL_CORE' if main else 'LOW_PRESSURE_PRICE_ALTERNATIVE',
            json.dumps({'inlet':r['inlet_connection'],'outlet':r['outlet_connection']}, ensure_ascii=False),
            '게이지/절대 기준·실부하곡선·용기연결/시트/실·허용온도·국내적용·조압고장시보호 확인; 미확인 값을 명목용량으로 보증하지 않음',
            '../02_supply_hardware/regulator_candidates.json', r['price']['value'], r['price']['currency'],
            str(r['price']['VAT'])+'; delivered Korean quote missing; see quote_register.json')

    for r in catalogue['catalog_records']:
        add('J'+r['sku'].split('-')[1], '교체형 냉간 정밀 제한기; 열간 제트 아님', 1,
            r['sku'], 'SELECTED_CONDITIONAL_CORE' if r['sku'] in chosen else 'INVESTIGATED_NOT_IN_MINIMAL_KIT',
            '1/8 inch NPT male 양단; 303 SS',
            '프로판 실교정·가스적합·P–T·실/대응피팅·구경/유량허용차·납기/교정 추가비 미확인; 고온 사용 미승인',
            '../01_injector_catalog/injector_catalog.json', r['price']['amount'], '$; USD reference assumption',
            'ISO currency unconfirmed; taxes/shipping/import/individual calibration excluded')

    valve = hardware['shutoff_candidate']
    add('B02', '무전원 닫힘 연료 차단', 1,
        'Bürkert 6027 PO19 / article '+valve['article_number'], 'EXACT_QUOTE_CANDIDATE_NOT_ASSEMBLY_RELEASED',
        'G3/8 female 양단, RH/비LH; 24VDC NC; 0–6bar gas; FKM/FKM',
        '실제 LPG/승인품 표기·coil소비전력·실부하차단/누설·역압·압손·고장시최대압 보호·연결피팅/씰·전원 확인',
        '../02_supply_hardware/supply_bom_candidates.json')
    add('B03', '조압기 하류 LPG 호스', 1, 'GOK 04 502 00 / 0450200',
        'EXACT_QUOTE_CANDIDATE_NOT_ASSEMBLY_RELEASED',
        'G3/8LH union nut 양단; ID6.3mm; L1.5m; PS10bar',
        '좌면/정격온도·공급품 인증·응력완화·위치/최종 길이; 밸브Gfemale 및 NPT에 직결 불가; 직접 용기 고압호스로 승인하지 않음',
        '../02_supply_hardware/supply_bom_candidates.json')
    for id_, role, qty, interfaces, gaps in [
        ('B04','실제 충전 프로판 용기/연료·수동 격리',1,'용기 밸브–조압기 입구','실제 용기/밸브 SKU·조성·기상취출·정격/승인·충전/보증금·최저온도/잔량별600초 공급·수동격리접근성'),
        ('B05','용기–조압기 지정 연결/실',1,'Komb.A W21.8x1/14LH vs 실제 국내 용기 밸브','직접체결 미확인; 지정 피그테일/변환품 정확 SKU·좌면·실·정격·국내 적용성'),
        ('B06','조압기 고장/과압 보호',None,'upstream maximum pressure–lowest downstream rating','lock-up/실패압·릴리프/보호구성·동작/방출·최저정격 부품에 맞춘 공급자 지정품'),
        ('B07','LPG 필터/청정도',None,'regulator/shutoff/restrictor manufacturer-defined position','정확 SKU·매질·입도·Δp·압력/온도·정비 요구'),
        ('B08','호스–차단밸브–계량부 연결품/씰/열격리',None,'G3/8LH nut → G3/8female → 1/8NPTmale','각 mate·나사/좌면·씰·정격·토크·최종 부품수·누설/열/유량 교정; 임의 어댑터 미선정'),
        ('B09','연료 평균소비량 계량',1,'교정된 용기 질량감소법','용기 포함 질량계 SKU·범위/분해능/시간창·호스반력/불확실성·교정/가격; 맥동 순시유량은 별도'),
        ('B10','동기 압력/온도·DAQ',None,'S0/S1/S2/S20/B 및 실제 온도 위치','센서/탭/보호/DAQ SKU·절대압기준·대역/위상·과압·열노출·공유시간축·교정'),
        ('B11','차단 24V 전원·퓨즈·정지/상태감시',1,'Bürkert322103 및 독립 정지 chain','coil실제전력·결선·차단상태·정전닫힘·재설정/고장시험·가격'),
        ('B12','역류 억제/맥동 격리',None,'실제 후압/배관/제트','필요성·역압/유량/온도·cracking/채터링/누설·Δp·정확SKU; 화염방지 기능과 구별'),
        ('B13','화염방지 장치',None,'실제 가연 혼합영역/설치','적용 필요성·가스군·화염/압력/온도·인증/정비·손실·정확SKU'),
        ('B14','별도 열간 기체 제트·몸체·새 C7 장착부',1,'cold restrictor/line–hot interface; P007/P008 보존','연료·P–T·열순환/기밀·맥동/역류·침입량/혼합·지지/팽창/열차단 도면; 냉간 제한기로 대체 승인하지 않음'),
        ('B15','점화·운전 지지/카트·추력/음향/장소/재작업',None,'completed-engine scope','requirements P11–P22의 각 실제 SKU/도면/교정·보유/유상대여·추가지출'),
        ('B16','비연소 공기 실교정 공급원/조압/계측',1,'TypeB air catalogue validation only','공기 적합 공급원/조압기와 배출·기밀/계량 교정·비용; LPG조압기의 공기 사용을 가정하지 않음'),
        ('B17','배송·세금/수입·MOQ·개별 교정',None,'every purchase line','통화코드·실제국내 도착견적·재고/납기/유효기간·중복배송 여부'),
    ]:
        add(id_,role,qty,None,'REQUIRED_SCOPE_OPEN',interfaces,gaps,'requirements.json')

    doc = dict(schema='C9_conditional_candidate_kit_BOM_v1',
               selected_orifice_SKUs=sorted(chosen),
               selected_core_parts_are_not_complete_pressure_train=True,
               selection_does_not_authorize_purchase_or_operation=True,
               full_system_total_KRW=None, budget_target_met=None,
               source_hashes={str(p.relative_to(C9)):hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in [C9/'01_injector_catalog/injector_catalog.json',
                                        C9/'02_supply_hardware/regulator_candidates.json',
                                        C9/'02_supply_hardware/supply_bom_candidates.json']}, rows=rows)
    (HERE/'kit_bom.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n')
    with (HERE/'kit_bom.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    req=json.loads((HERE/'requirements.json').read_text())
    reqby={r['id']:r for r in req['rows']}
    reqby['P08']['candidate_exact_SKU']=' / '.join(sorted(chosen))+'; cold restrictors only; separate hot injector open'
    reqby['P08']['C9_selection_state']='MINIMAL_CONDITIONAL_COLD_SUBSET_SELECTED_HOT_NOZZLE_OPEN'
    reqby['P02']['candidate_exact_SKU']=decision['selected_cold_kit']['regulator_exact_SKU']
    reqby['P02']['alternative_exact_SKU']='Daekwang DK-305; limited low-pressure alternative'
    (HERE/'requirements.json').write_text(json.dumps(req,ensure_ascii=False,indent=2)+'\n')
    columns=['id','C7_cost_scope','function','quantity_basis','candidate_exact_SKU','C9_selection_state',
             'required_for_hot_operation','required_for_cold_characterization','unit_price_KRW',
             'ownership_or_rental_confirmed','missing_cost_is_zero','acceptance_evidence']
    with (HERE/'requirements.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=columns,extrasaction='ignore');w.writeheader();w.writerows(req['rows'])
    return doc


if __name__ == '__main__':
    d=build()
    print(json.dumps({'rows':len(d['rows']),'selected_orifices':d['selected_orifice_SKUs']},ensure_ascii=False))
