#!/usr/bin/env python3
"""Export system contracts and verify their references, unknowns and master identity."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)+'\n')


def export_csv(name, rows):
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with (HERE/name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for row in rows:
            w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in row.items()})


def main():
    data = json.loads((HERE/'requirements_readiness.json').read_text())
    masterpath = ROOT/'Valveless/C7_Fabrication/01_parameters/master.json'
    master = json.loads(masterpath.read_text())
    checks = []

    def check(name, passed, detail=None):
        checks.append({'name':name,'passed':bool(passed),'detail':detail})

    check('master_hash_matches_system_basis',sha(masterpath)==data['basis']['C7_master_sha256'])
    check('master_revision_matches',master['revision']==data['basis']['C7_master_revision'])
    check('master_fuel_and_system_actual_fuel_remain_unknown',master['user_requirements']['fuel_identity'] is None and data['basis']['current_fuel_identity'] is None)
    check('current_user_mass_speed_duration_match',
          all(data['basis']['active_user_goals'][k]==master['user_requirements'][mk] for k,mk in [('total_cart_mass_kg','confirmed_total_cart_mass_kg'),('speed_m_s','confirmed_speed_m_s'),('duration_s','confirmed_duration_s')]))
    check('current_budget_target_matches',data['basis']['active_user_goals']['budget_target_KRW']==master['user_requirements']['budget_target_KRW'])
    check('wall_is_current_master_1p5_mm_normal_nominal',master['fabrication']['wall_nominal_mm']==1.5 and data['basis']['wall_thickness_C7_nominal_normal_m']==.0015 and master['fabrication']['wall_convention'].startswith('NORMAL_TO_SHEET'))
    check('latest_mass_selection_instruction_matches_master',data['basis']['selection_priority']['user_exact_quote']==master['user_requirements']['latest_user_quote'] and data['basis']['active_user_goals']['engine_mass_optimization_required'] is False and master['user_requirements']['engine_mass_optimization_required'] is False)
    check('actual_completed_cart_mass_unknown_not30plusengine',data['basis']['active_user_goals']['actual_completed_cart_mass_kg'] is None and data['basis']['selection_priority']['actual_completed_cart_mass_kg'] is None)
    check('fuel_and_hot_release_held',data['readiness']['fuel_storage_and_supply']['status'].startswith('HOLD') and data['readiness']['hot_system_design']['status'].startswith('HOLD') and not master['release']['functional_hot_engine_released'])
    service=next(x for x in data['interfaces'] if x['id']=='IF-F01')
    check('cold_service_absolute_endpoints_preserved',service['C5_and_C7_tip_z_m']*1000==master['service_interface']['tip_z_mm'] and service['C5_and_C7_external_end_z_m']*1000==master['service_interface']['end_z_mm'] and service['C7_cap_z0_z1_m']==[.28,.281])
    expected_standoff_m=(master['service_interface']['end_z_mm']-(master['gaspath']['chamber']['z_mm']+master['gaspath']['chamber']['inner_diameter_mm']/2+master['fabrication']['wall_nominal_mm']))/1000
    check('cold_service_standoff22p5mm',abs(service['C7_exterior_standoff_m']-.0225)<1e-15 and abs(service['C7_exterior_standoff_m']-expected_standoff_m)<1e-15 and service['actual_orifice_m'] is None)
    requirements={r['id']:r for r in data['requirements']}
    gates={g['id']:g for g in data['verification_gates']}
    for group in ['interfaces','requirements','bom','measurement_matrix','verification_gates']:
        ids=[r['id'] for r in data[group]]
        check(group+'_ids_unique',len(ids)==len(set(ids)),len(ids))
    for r in data['requirements']:
        check(r['id']+'_units_provenance_reason_evidence',all(r.get(k) for k in ['units','provenance_needed','missing_reason','evidence_to_close','status']))
    for name,r in data['readiness'].items():
        for rid in r.get('blocking_requirements',[]):
            check(name+'_reference_'+rid,rid in requirements)
        for gid in r.get('blocking_gates',[])+r.get('release_conditions',[]):
            check(name+'_reference_'+gid,gid in gates)

    component_fields=[]
    for b in data['bom']:
        is_cold=b['branch']=='cold' or b['id']=='B-G01'
        status=('COLD_NOMINAL_GEOMETRY_REVIEW_ONLY' if is_cold else
                'HOLD_APPLICABILITY_DECISION' if b['branch']=='applicability_decision' else
                'HOLD_BRANCH_SELECTION_AND_COMPONENT_DATA' if b['branch'] in ['gas_vapour','liquid','selected_fuel'] else
                'HOLD_ACTUAL_COMPONENT_INTERFACE_AND_RATING')
        component_fields.append({
            'id':b['id'],'branch':b['branch'],'quantity_definition':b['quantity'],
            'item':b['item'],'required_interface':b['interface'],
            'required_supplier_or_measurement_data':b['data'],
            'manufacturer':None,'model_or_part_number':None,
            'rated_pressure_max_Pa_abs':None,'rated_temperature_max_K':None,
            'rated_flow_kg_s':None,'actual_flow_kg_s':None,
            'actual_pressure_Pa_abs':None,'connection_standard':None,
            'actual_orifice_diameter_m':None,'electrical_voltage_V':None,
            'electrical_current_A':None,'closure_time_s':None,
            'unit_cost_KRW':None,'price_evidence':None,
            'ownership_or_rental_status':None,'calibration_certificate':None,
            'interface_status':status,'release_reason':b['release'],
            'operating_engine_released':False})
    complete={
        'schema':'valveless_C7_complete_system_components_v1',
        'master_revision':master['revision'],'master_path':str(masterpath.relative_to(ROOT)),
        'master_sha256':sha(masterpath),'fuel_selection':'UNDECIDED_BY_USER',
        'selection_priority':data['basis']['selection_priority'],
        'main_shell_nominal_normal_thickness_mm':master['fabrication']['wall_nominal_mm'],
        'material_candidate':master['fabrication']['material_candidate'],
        'assembly_parts_nominal':master['parts'],
        'coordinate_and_units':{'drawing':'mm','calculation':'SI','unknown_numeric':'null means unknown, never zero'},
        'cold_geometry_scope':'Master parts P001..P008 plus reserved interfaces. Cold nominal review does not release process, pressure component or hot function.',
        'component_count':len(component_fields),'components':component_fields,
        'interface_definitions':data['interfaces'],
        'full_system_cost_KRW':None,'full_system_fuel_inventory_kg':None,
        'functional_hot_engine_released':False,
        'required_evidence_link':'requirements_readiness.json',
        'measurements_link':'measurement_matrix.csv',
        'limitations':'Functional completeness register with conditional branches; no invented orifice, supply pressure, fuel flow, flameproof rating or COTS availability.'}
    dump(HERE/'complete_system_components.json',complete)
    check('all28_functional_BOM_groups_exported',len(complete['components'])==len(data['bom'])==28)
    check('unknown_operating_values_not_zero',all(c[k] is None for c in component_fields for k in ['actual_flow_kg_s','actual_pressure_Pa_abs','actual_orifice_diameter_m','unit_cost_KRW']))
    check('no_component_claims_hot_release',all(c['operating_engine_released'] is False for c in component_fields))

    costpath=ROOT/'Valveless/C7_Fabrication/04_manufacturing/procurement_cost_summary.json'
    bodycost=json.loads(costpath.read_text())
    check('current_cost_source_master_hash_matches',bodycost.get('root_master_sha256')==sha(masterpath))
    check('current_cost_source_revision_and_thickness_match',bodycost.get('root_master_revision')==master['revision'] and bodycost.get('sheet_nominal_t_mm')==master['fabrication']['wall_nominal_mm'])
    target=master['user_requirements']['budget_target_KRW']
    vatlow,vathigh=bodycost['if_VAT_10pct_total_low_high_KRW']
    load={
        'schema':'valveless_C7_load_budget_contract_v1','master_revision':master['revision'],
        'current_user_goals':data['basis']['active_user_goals'],
        'goals_are_current':True,'assumed_acceleration_time_s':None,
        'required_thrust_N':None,'fuel_mass_for600s_kg':None,'fuel_flow_kg_s':None,
        'kinetic_energy_0_to15mps_J':.5*30*15**2,
        'momentum_change_0_to15mps_kg_m_s':30*15,
        'reference_kinematic_values_basis':'Only prior30kg target; not measured completed-cart inertia and not a30kg-plus-engine mission interpretation',
        'load_equation':'F_required(t)=m_actual*a(t)+F_rolling(v)+0.5*rho_air*CdA*v_rel*abs(v_rel)+m_actual*g*sin(theta), with declared axial sign convention; actual completed cart mass remains unknown',
        'selection_priority':data['basis']['selection_priority'],
        'mass_reference_status':'30kg is a prior confirmed reference target; latest instruction removes engine-mass minimization, not actual inertia. Do not infer total30kg+engine.',
        'actual_completed_cart_mass_kg':None,
        'constant_acceleration_inertial_force_only':'450/t_acc [N] only for the prior30kg reference; actual complete mass and t_acc remain unknown; rolling/drag/grade additional',
        'steady_useful_power_only':'15*F_required [W] at15m/s; not fuel chemical power',
        'fuel_inventory_equation':'integral_0^600 mfuel(t)dt plus declared usable-draw/reserve constraints; actual demand unknown',
        'load_measurement_plan':'measure tow force or coast-down across speed with mass/inertia, grade, air density/wind/relative speed and wheel/road condition; fit rolling and aerodynamic terms with uncertainty; independently calibrate full mounted thrust including line reactions',
        'cost_status':'PARTIAL_PLANNING_SCENARIO_NOT_VENDOR_QUOTE_NOT_FULL_SYSTEM_AFFORDABILITY',
        'body_cost_source':str(costpath.relative_to(ROOT)), 'body_cost_source_sha256':sha(costpath),
        'body_planning_exVAT_range_KRW':[round(v,2) for v in bodycost['net_VAT_exclusive_low_high_KRW']],
        'body_ifVAT10pct_range_KRW':[round(vatlow,2),round(vathigh,2)],
        'body_recost_scope':bodycost['R1_recost_scope'],
        'budget_target_KRW':target,
        'remaining_after_low_body_scenario_KRW':round(target-vatlow,2),
        'high_body_scenario_already_over_target_KRW':round(vathigh-target,2),
        'remaining_is_not_actual_subsystem_quote':True,
        'excluded_costs':bodycost['excluded'],
        'full_system_cost_KRW':None,'budget_target_met':None,
        'mandatory_additional_price_scope':['selected fuel storage/source and mount','regulator or pump/filter/relief/return','shutoff/control/flowmeter/lines/fittings and selected reverse-flow/flashback provisions','actual injector','ignition and power/control','instrumentation/DAQ/calibration or documented borrowing/rental','cart/load frame/test site','stock minimum orders, rework and hot qualification'],
        'funding_strategy_status':'supplier quotes and ownership/rental inventory required; no equipment or fuel subsystem assumed free'}
    dump(HERE/'load_and_budget_contract.json',load)
    check('kinetic_arithmetic_only_not_thrust_assumption',load['kinetic_energy_0_to15mps_J']==3375 and load['momentum_change_0_to15mps_kg_m_s']==450 and load['required_thrust_N'] is None)
    check('full_system_cost_and_budget_not_fabricated',load['full_system_cost_KRW'] is None and load['budget_target_met'] is None)

    export_csv('system_bom.csv',data['bom'])
    export_csv('input_requirements.csv',data['requirements'])
    export_csv('measurement_matrix.csv',data['measurement_matrix'])
    export_csv('verification_matrix.csv',data['verification_gates'])

    sources=[
        {'id':'SS-P01','kind':'primary_archived_full_text','path':'Valveless/C5_Integrated_Pulsejet/05_combustion_thermal/sources/raw/dfetch8.json',
         'url':'http://lib.ncsu.edu/resolver/1840.16/649','read_location':'McCalley2006 §2.4.1 p28 (printed page marker and contents in extracted text), fuel-line vapor lock/oscillation observation text; no new PDF image reading',
         'used_for':'Hastings Model40 and Omega rotameter were used in another experiment; pressure/temperature/phase calibration necessary; liquid fuel-feed thermal coupling observed',
         'limit':'Not an actual C7 COTS calibration, current supplier model/rating/stock record, selected fuel or injector construction'},
        {'id':'SS-P02','kind':'primary_archived_full_text','path':'Valveless/C5_Integrated_Pulsejet/05_combustion_thermal/sources/raw/fetch_0.json',
         'url':'https://ntrs.nasa.gov/api/citations/20050216392/downloads/20050216392.pdf','read_location':'NASA/TM2005-213854 §II.A fuel head referenced to shroud pressure; thermocouple/instrumentation body text. Exact PDF pagination not verified in extraction',
         'used_for':'Local supply reference pressure matters; separate gas and outer-surface temperature diagnostics',
         'limit':'Different valved/venturi/shrouded gasoline apparatus; no transfer of hardware dimensions, fuel setting, thrust or thermal limits'},
        {'id':'SS-P03','kind':'primary_manufacturer_extracted_text','path':'Valveless/C7_Fabrication/04_manufacturing/sources/S01_outokumpu_therma.md',
         'url':'https://www.outokumpu.com/-/media/files/products/therma/outokumpu_therma_range_datasheet.pdf?revision=93200d98-2917-43cb-928f-031c3b4a53e1&modified=20221122121854',
         'read_location':'Table14 310S/4845 row/headers; Tables1/2 medium/temperature guidance and embrittlement text. No original PDF page image verification',
         'used_for':'310S reference density/cp/k conditions and 20-to600/800/1000C secant-alpha endpoint interpretation; manufacturing free-growth table reference',
         'limit':'Typical/reference physical properties; no purchased-lot or as-welded hot-life certification;1050C air guidance not engine allowable'},
        {'id':'SS-P04','kind':'primary_manufacturer_archived_excerpt','path':'Valveless/C5_Integrated_Pulsejet/04_valve_structure/results/source_confirmation/S3_table13_numbered_excerpt.txt',
         'url':'https://www.outokumpu.com/-/media/from-sharepoint/documents/product/outokumpu-steel-grades-properties-global-standards.pdf',
         'read_location':'Table13 header and4307 row in numbered text excerpt lines618–628; PDF image not read',
         'used_for':'Independent replay only of C6 historical304L 20-to100/400C secant-alpha screening arithmetic',
         'limit':'Not the selected310S candidate; no >400C extrapolation or slider/hot qualification'}]
    for s in sources:
        s['sha256']=sha(ROOT/s['path'])
        s['read_utc_date']='2026-10-30'
    internal=[
        'Valveless/C5_Integrated_Pulsejet/shared/parameters.json',
        'Valveless/C5_Integrated_Pulsejet/05_combustion_thermal/report_KO.md',
        'Valveless/C6_Verification/REPORT_KO.md',
        'Valveless/C6_Verification/ENERGY_AND_COUPLING_AUDIT_KO.md',
        'Valveless/C6_Verification/input_ledger.json',
        'Shared/C6_Verification/NEXT_INPUTS_KO.md',
        'Valveless/C7_Fabrication/01_parameters/master.json',
        'Valveless/C7_Fabrication/04_manufacturing/conditional_free_growth.csv',
        'Valveless/C7_Fabrication/04_manufacturing/procurement_cost_summary.json']
    dump(HERE/'source_ledger.json',{'schema':'c7_systems_source_ledger_v1','new_web_queries_performed_by_systems_agent':False,
         'actual_candidate_COTS_measurements_found':[], 'primary_read_records':sources,
         'internal_read_records':[{'path':s,'sha256':sha(ROOT/s)} for s in internal]})

    report=HERE/'SYSTEMS_SPEC_KO.md'
    for link in re.findall(r'\]\(([^\n)]+)\)',report.read_text()):
        if not link.startswith(('http://','https://','#')):
            check('local_report_link_'+link,(HERE/link.split('#')[0]).exists())
    calc=json.loads((HERE/'results/verification.json').read_text())
    check('equation_screen_completed_only',calc['numerical']=='PASS' and calc['experimental_validation']=='NOT_AVAILABLE')
    result={'schema':'c7_systems_package_consistency_v1','execution':'COMPLETED',
            'numerical':'PASS' if all(c['passed'] for c in checks) else 'FAIL',
            'scope':'Package consistency, references, unknown values and scalar bookkeeping; not fabrication, COTS, fuel or hot validation',
            'check_count':len(checks),'failure_count':sum(not c['passed'] for c in checks),'checks':checks}
    dump(HERE/'package_verification.json',result)
    print(json.dumps({k:result[k] for k in ['check_count','failure_count','numerical','scope']},ensure_ascii=False))
    return 0 if result['failure_count']==0 else 1


if __name__=='__main__':
    sys.exit(main())
