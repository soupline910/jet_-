#!/usr/bin/env python3
"""Add review-only deployment/mass/01_load links without altering any old BOM fields.

No measured masses, mounted quantities, prices, loans or hardware choices are invented.
The links are cost-to-ledger coverage links, never an additive mass take-off.
"""
from __future__ import annotations
import csv
import hashlib
import json
from pathlib import Path
D=Path(__file__).resolve().parent
OLD_FIELDS=['id','category','item','procurement_mode','necessity','quantity','unit','specification_status','price_status','price_low_krw','price_high_krw','vat_status','shipping_status','school_loan_status','source_ids','reference_price_ids','notes']
MASS_FIELDS=['deployment_scope','mount_status','mass_unit_basis','unit_mass_kg','onboard_quantity','start_mass_kg','after_hold_mass_kg','after_stop_mass_kg','mass_status','mass_evidence','load_mass_row_ids','mass_link_type','mass_accounting_rule','load_measurement_fields','control_item_ids','integration_note']
MASS_NUMERIC_FIELDS=['unit_mass_kg','onboard_quantity','start_mass_kg','after_hold_mass_kg','after_stop_mass_kg']

# deployment_scope states a proposed cost boundary, not a confirmed installation.
# Types with cost_link_only never create a separate mass contribution.
LINKS={}
def link(ids, ledger, deployment, typ, basis, rule):
    for number in ids:
        LINKS[f'B{number:03d}']={
            'load_mass_row_ids':ledger,
            'deployment_scope':deployment,
            'mass_link_type':typ,
            'mass_unit_basis':basis,
            'mass_accounting_rule':rule,
        }

link([2,6,9,12,14,26,28],'D04','retained_material_unresolved','raw_material_cost_link_only','가공손실·칩·시편 제외 후 실제 완성부품 기준','원소재 구매질량을 탑재질량으로 사용하지 않음; 완성엔진 D04에 한 번만 계상')
link([3,4,5,7,10,11,13,15,16,17,22,23,25,27,29,31,92],'D04','ground_process_or_service','process_cost_link_only','독립 탑재물 아님; 해당 공정의 완성부품으로 경계 지정','공정비 행을 별도 질량으로 더하지 않음; 완성부품/엔진 실측질량에 한 번만 포함')
link([8,18,19,20,21,30,32],'D04','onboard_candidate','retained_hardware_candidate','실제 완성부품 또는 포함경계를 선언한 조립품','D04 완성엔진 총질량과 내부부품 질량을 동시에 합산하지 않음; 실제 포함경계 미확정')
link([33],'D04;D05','mixed_split_required','split_required','고온 엔진 체결부와 장착 체결부의 실제 부분별 질량','엔진 내부/외부 장착용 체결재를 분리해 각 부품을 한 번만 계상')
link([34],'F01;F02;F03;F04;F05;F06;L01','carried_fluid_route_unresolved','mixed_fuel_or_separate_oil_exclusive','실제 탑재유 또는 혼합유의 유효 측정단위','혼합유면 연료 F행에 한 번; 분리급유 탑재유면 L01; 동일 오일을 양쪽에 중복계상하지 않음')
link([35,36],'D08','onboard_candidate','retained_hardware_candidate','분리/혼합 윤활방식 확정 후 실제 건조 하드웨어','엔진 D04 또는 외부 윤활 D08 중 포함경계를 먼저 결정; 불필요시 근거 있는 N/A')
link([37],'D06','onboard_candidate','retained_hardware_candidate','연료를 뺀 탱크·캡·벤트·픽업 등 선언된 조립품','빈 탱크는 D06; 연료 F행과 분리; B069 고정부와 중복 제거')
link([39,40,41,42,43,44],'D07','onboard_candidate','retained_hardware_candidate','실제 외부 연료계 건조부품; 전기구동부 포함범위 명시','내부 매니폴드/밸브가 D04에 포함되면 D07에서 제외; 주펌프/밸브/관을 각 한 번만 계상')
link([45],'F01;F02;F03;F04;F05;F06','onboard_fuel_candidate','operating_phase_split_required','선택 연료의 실제 충전질량; 구매 L와 질량 kg 구분','시동/예열·가속·600초·정지·사용가능예비·불사용잔량 F01~F06에 분해; 구매한 전체 시험연료를 탑재하지 않음')
link([47,48,49,50],'D09;D04','mount_or_remove_before_run_unknown','engine_boundary_or_removable_start_hardware','실제 탑재 또는 시동후 분리되는 부품별 경계','시동전/출발의 기준시점 확정; 탑재 스타터는 D09 또는 D04 한 번; 분리 장비는 탑재합계에서 제외근거 기록')
link([51,53],'D10;D11','onboard_candidate','split_required','배터리·전력변환/배선의 실제 부분별 질량','배터리/변환부 D10과 제어배선 D11 경계 지정; CT10/CT08과 중복 금지')
link([54,56,93],'D04;D11','onboard_candidate','split_required','엔진 부착 타깃/프로브와 외부 센싱·배선의 실제 질량','D04에 포함된 프로브/타깃을 D11에 다시 더하지 않음; RPM 두 계통/전용배선을 빠짐없이 식별')
link([55,57,94],'D11;D10','onboard_candidate','split_required','제어·독립차단·통신 및 전용 전원의 실제 부품','ECU/독립차단은 D11; 별도전원은 D10 또는 D11에 경계 지정하여 한 번만 계상')
link([58,59,60,61,63,64],'D04;D11;D12','mixed_onboard_ground_unresolved','split_required','탑재 센서/기록기와 지상 PC/DAQ/저울을 분리한 실제 부품','지상 대여품은 탑재 제외 근거 필요; 탑재품은 D04/D11/D12 중 하나만; 가격이0이어도 탑재질량은 제외하지 않음')
link([62],'D12','ground_or_onboard_test_unresolved','carried_only_if_confirmed','로드셀·증폭기·교정추/치구를 실제 탑재부분과 지상부분으로 분리','탑재 견인력/추력계만 D12; 지상 교정추/증폭기/시험대와 분리; 무상대여와 질량 제외는 별개')
link([66],'D01;D05','retained_material_unresolved','material_or_mount_split_required','완성 차체/장착 브래킷의 실제 질량','절단전 원소재와 완성프레임 중복 금지; 기존7.596kg받침은 탑재/지상 및 적합성 미확정')
link([67],'D02','onboard_candidate','retained_hardware_candidate','실제 휠/타이어/허브/차축/베어링 전체 수량','단위질량×실제 수량을 D02 전체질량으로 모음; 회전관성 등가질량은 실제 질량에 중복 가산하지 않음')
link([68],'D01;D03','onboard_candidate','split_required','조향 구조와 주/비상 제동부품을 구분한 실제 질량','조향 D01·제동 D03으로 분리; 공용전원/액추에이터가 D10/D11에 있으면 중복 제거')
link([69],'D05;D06;D07;D10;D13','onboard_candidate','split_required','엔진/탱크/호스/배터리 고정부의 실제 부분별 질량','이미 포함된 탱크브래킷/배터리고정물과 중복 금지; 귀속항목이 없는 실제 탑재 체결물만 D13')
link([70],'D04;D05','onboard_candidate','split_required','엔진 포함 가드와 별도 열차폐/장착 구조의 실제 질량','엔진 건조경계 D04와 외부 열차폐 D05 중 하나씩만 계상; 파편방호 검증은 별도')
link([71,72],'D05;D12','ground_or_onboard_structure_unresolved','carried_only_if_confirmed','시험대/차폐 중 실제 카트에 남는 검증된 부분만','지상 시험구조를 카트질량으로 자동 전환하지 않음; 탑재 확인시 D05/D12에 한 번만 포함')
link([74],'D13','ground_or_carried_safety_kit_unresolved','carried_only_if_confirmed','보호구/소화·누유 장비 중 실제 탑재부분','운영자 착용/지상장비는 탑재 제외; 카트에 싣는 장비가 있으면 D13에 실제 질량 입력')
link([84],'D01;D04;D05','ground_consumable_retention_unresolved','retained_weld_material_cost_link_only','용가재 중 실제 완성용접부에 남은 재료','최종 부품 실측에 용접재가 포함되므로 구매 용가재 질량을 별도 더하지 않음; 텅스텐/노즐은 지상 공구')
link([91],'D04;D13','ground_spares_or_rework_unresolved','replacement_or_carried_spare_only','교체 후 실제 부품 또는 실제 휴대예비품','불량/폐기/지상예비품을 출발질량에 자동 가산하지 않음; 교체품은 최종 조립체에 한 번만 포함')
# Ground tools/consumables are costs despite having no automatic D/F/L entry.
link([24,38,46,52,65,76,77,78,81,82,83,86],'','ground_candidate','ground_cost_no_automatic_cart_mass','지상 장비/치구/소모품; 탑재로 바뀌면 명세를 분리','탑재하지 않는다는 실제 배치근거 확인; 비용이 없어지는 뜻 아님; 탑재 전환시 D/F/L 대응행을 추가')
link([1,73,75,79,80,85,87,88,89,90],'','service_or_financial_cost','service_no_standalone_mass','자료·사용료·노무·교정·전력·배송/세금 비용','서비스/금액에는 독립 단위질량을 넣지 않음; 해당 장비/실물부품/포장 중 실제 탑재분은 별도 식별')
assert set(LINKS)=={f'B{x:03d}' for x in range(1,95)}

CONTROL={
    'B039':'CT07','B040':'CT07','B051':'CT10','B053':'CT08;CT10',
    'B054':'CT03','B055':'CT01','B056':'CT04','B057':'CT02',
    'B058':'CT09;LN01','B059':'CT05;CT12;LN02','B060':'CT05;CT06;CT12;LN02',
    'B061':'CT04;CT12;LN02','B062':'CT11;CT12;LN01','B063':'CT09;CT12;LN01',
    'B064':'CT09;CT12;LN02','B065':'CT12;LN02','B071':'CT11','B072':'CT11',
    'B073':'CT13','B075':'CT12;CT13;LN02','B034':'CT13','B046':'CT13',
    'B093':'CT03','B094':'CT02;CT07;CT10',
}
MEASUREMENT={
'B059':'ambient_pressure_Pa;tyre_pressure_Pa;engine_airflow_state;boundary_correction_N;boundary_correction_uncertainty_N',
'B061':'headwind_mps;crosswind_mps;air_temperature_C;relative_humidity_pct;air_density_kg_m3;wheel_bearing_temperature_C',
'B062':'force_N;tow_angle_deg;force_expanded_uncertainty_N;boundary_correction_N;boundary_correction_uncertainty_N',
'B063':'run_id;time_s;configuration_id;evidence_path;coverage_basis',
'B064':'mass_kg;ground_speed_mps;longitudinal_accel_mps2;road_grade_rise_over_run;grade_uncertainty;velocity_expanded_uncertainty_mps;accel_expanded_uncertainty_mps2',
'B065':'mass_kg;rotational_equiv_mass_kg;road_grade_rise_over_run;grade_uncertainty',
'B067':'rotational_equiv_mass_kg;tyre_pressure_Pa;wheel_bearing_temperature_C',
'B071':'method;travel_direction;tow_angle_deg;configuration_id;engine_airflow_state',
'B073':'road_grade_rise_over_run;headwind_mps;crosswind_mps;configuration_id',
'B075':'force_expanded_uncertainty_N;velocity_expanded_uncertainty_mps;accel_expanded_uncertainty_mps2;grade_uncertainty;coverage_basis;boundary_correction_uncertainty_N',
}
NOTES={
'B034':'혼합유와 별도 탑재유의 질량경로가 배타적이다. 시험에만 쓴 오일을 탑재하지 않는다.',
'B039':'CT07 펌프 enable/전력 차단 경로. 정상격리 V1·독립격리 V2와 별개 기능이며 펌프차단만으로 밸브격리를 대체하지 않음. 실제 품번/드라이버/구매수량은 미확정.',
'B040':'CT07 정상격리 V1·독립격리 V2의 서로 다른 차단 기능과 실제 밸브 구성/개수를 확인할 비용행. 실제 별개 차단요소/공통원인고장·정상닫힘·누설/차단증빙 필요. 현재 구매수량 blank 유지; 가격에 두 기능이 포함됐다는 증거 없음.',
'B045':'01_load F01~F06은 서로 다른 운전단계/잔량이다. 최종 탑재량을 한 번 분해하며 같은 구매연료를 여러 행에 전량 반복 배정하지 않음.',
'B051':'CT10 전원 에너지 범위: 기동+600초 운전+차단/감속·정지+후윤활·냉각 완료. 시간열/전압저하·피크전류·사용가능용량은 미확정이며 배터리/전원 실질량·대여도 미확인.',
'B058':'LN01 지상DAQ/PC의 조건부 증분0은 확정가/학교대여로 승격하지 않음. 탑재 로거/통신/단말 부분은 별도로 질량 확인.',
'B059':'부하 실측의 기압·타이어압과 ram/정지유로 경계 측정에 필요한 별도 범위의 프로브/센서도 이 계측 비용묶음에서 구체화. 기존 엔진 압력센서와 같은 규격이라고 가정하지 않음.',
'B061':'풍속/풍향·외기온도·습도 및 바퀴베어링 온도 측정의 추가 세부기기를 이 계측묶음/ B064에 요구명세로 연결. 기존 엔진 온도·진동센서가 기상계측도 겸한다고 확정하지 않음; 가격/대여 미확정.',
'B062':'냉간 견인력계·가동/정지 설치 수평력계와 정지 추력 로드셀의 범위/대역·장착은 각각 검증. LN01 조건부0을 비용 확정으로 사용하지 않음.',
'B063':'냉간견인/코스트다운·기상·경사·경계보정 시간열의 동기기록 및 불확도 근거 저장. 지상LN01/탑재CT09 분리 필요.',
'B064':'기상/풍향기록·경사 측량/경사계·타이어압/바퀴관성 실측의 별도 계측/지그도 하위명세로 구체화; 거리/시간 기록만으로 관성·경사·기상이 측정됐다고 하지 않음. LN02 대여 미확인.',
'B065':'바퀴 반지름·관성 측정용 질량/길이/시간 기준 및 경사 기준기의 교정/범위 확인. 관성실험 지그는 B071과 연결; 모든 구매/대여 미확정.',
'B067':'바퀴 실제 수량·반지름/각각의 관성 및 54km/h 정격/열증빙 필요. Mrot=ΣI/r²는 가속 보정용 등가질량이므로 D02 실물질량에 다시 더하지 않음. 15m/s/600초 연속과 가속·감속 전체의 실제 바퀴별 하중·온도·회전수/수명 증빙 필요.',
'B068':'01_load 제동: 병진3.375kJ 예시는 바퀴 회전·잔류추력·경사·제어지연을 포함한 전체 제동에너지 상한이 아님. 실제 동적 접지하중·제동/조향 출력 및 감속시험과 연결; 연료차단/엔진 rotor_stopped는 차량정지 증거 아님.',
'B071':'냉간견인 연결/힘방향·바퀴관성 실험치구 및 동일 설치 가동/정지 힘측정 지그의 요구를 포함하는 비용묶음. 고속견인/운전 가능한 실물치구가 이미 있다는 뜻 아님.',
'B073':'경사·노면/자유류 조건·견인차 후류 및 ram/엔진경계 보정을 확인할 시험장/필요 시설 사용범위. 추가 시험설비가 필요하면 이 비용묶음의 실제 견적에 포함; 무료 가정 없음.',
'B075':'부하 실측용 풍속/경사/힘/속도/관성/환경계 교정·불확도 및 냉간견인/경계보정 반복시험을 검토범위에 포함. 수행/합격 근거는 없음; LN02 조건부0 미반영.',
'B094':'CT07 V1/V2의 분리된 권한·정상/독립 차단회로와 B039 펌프차단 인터페이스. B040 실물밸브 비용/질량을 이 논리회로 행에 중복 추가하지 않음.',
}

def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def canonical_old_hash(rows):
    old=[{k:r[k] for k in OLD_FIELDS} for r in rows]
    return hashlib.sha256(json.dumps(old,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def augment_bom(path=D/'BOM.csv'):
    rows=read_csv(path)
    old_hash=canonical_old_hash(rows)
    baseline_path=D/'mass_mapping_baseline.json'
    if not baseline_path.exists():
        baseline={
            'description':'Original 94 BOM rows, all original column values, price references and numerical decisions before adding mass links.',
            'original_columns':OLD_FIELDS,'original_fields_sha256':old_hash,
            'original_bom_bytes_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'price_references_sha256':hashlib.sha256((D/'price_references.csv').read_bytes()).hexdigest(),
            'row_ids':[r['id'] for r in rows],
            'expected_counts':{'bom_rows':94,'unquoted_required':83,'unquoted_conditional':7},
            'expected_comparisons_krw':{'C01':535775,'C02':518152,'C03':3133350},
            'original_total_krw':None,'original_verdict_ko':'미입증',
        }
        baseline_path.write_text(json.dumps(baseline,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    baseline=json.loads(baseline_path.read_text(encoding='utf-8'))
    assert old_hash==baseline['original_fields_sha256'],'Original fields changed; review deliberately before updating baseline.'
    for r in rows:
        m={k:'' for k in MASS_FIELDS}
        m.update(mount_status='unknown',mass_status='UNVERIFIED',**LINKS[r['id']])
        if m['mass_link_type']=='service_no_standalone_mass':
            m.update(mount_status='not_applicable_service',mass_status='NOT_APPLICABLE_SERVICE_NOT_ZERO')
        elif m['mass_link_type'] in ('process_cost_link_only','raw_material_cost_link_only','retained_weld_material_cost_link_only'):
            m['mass_status']='NO_INDEPENDENT_MASS_USE_FINISHED_ITEM'
        m['load_measurement_fields']=MEASUREMENT.get(r['id'],'')
        m['control_item_ids']=CONTROL.get(r['id'],'')
        m['integration_note']=NOTES.get(r['id'],'근거를 채우기 전 탑재/지상·질량·학교대여를 확정하지 않음.')
        # Idempotent: preserve every existing mass measurement/quantity/evidence if later provided.
        for k in MASS_FIELDS:
            if k not in r:r[k]=m[k]
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=OLD_FIELDS+MASS_FIELDS);w.writeheader();w.writerows(rows)
    assert canonical_old_hash(read_csv(path))==old_hash
    return rows
if __name__=='__main__':
    rows=augment_bom()
    print(json.dumps({'rows':len(rows),'new_fields':MASS_FIELDS,'numeric_mass_inputs_created':False,'old_fields_preserved':True},ensure_ascii=False))
