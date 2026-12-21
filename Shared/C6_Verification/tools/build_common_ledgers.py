#!/usr/bin/env python3
"""Assemble common contracts/inputs from frozen identities without inventing data."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'Shared/C6_Verification'
def write(name,value):
    (OUT/name).write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n')
base=json.loads((OUT/'BASELINE.json').read_text())
historical=[('total_mass',30,'kg'),('speed',15,'m/s'),('duration',600,'s'),('budget',500000,'KRW')]
ledger={'baseline_commit':base['actual_commit'],'owner':'root','active_task':'기존 설계의 형상·수치·모델 적용성 평가; 로컬 초기 캠페인',
 'historical_targets':[{'name':n,'historical_value':v,'unit':u,'currently_effective_requirement':None,'source':'Earlier user request; current execution prompt clauses4–5 preserves historical status'} for n,v,u in historical],
 'current_force_requirement_N':None,'acceleration_time_s':None,'rolling_aero_resistance_model':None,'missing_inputs':[]}
items=[
 ('ALL','same_hardware_metrology','CAD–실물 치수/재료/조립 대응','치수·평면도·간극·조립 측정과 추적 가능한 제작본 ID','geometry_model_applicability'),
 ('ALL','current_load_requirement','필요 추력 및 과거 목표 적용 여부','목표 가속시간, 바퀴/노면 저항·항력, 질량 및 예산 범위','thrust_requirement'),
 ('Turbojet','compressor_turbine_maps','실제 운전점·축동력·서지·통과 유량','같은 회전체의 보정 회전수/유량별 전압비·효율·토크 맵과 오차','self_sustained_matching'),
 ('Turbojet','S3_distribution','미입증 정압 회복·각운동량/연소기 공급','S3 단면의 p/Pt/T/Tt와 축/반경/선회 속도 및 난류, 질량 가중 평균','S3_to_S4_feed'),
 ('Turbojet','rotor_support_material','회전 강도·간극·안정성','실재료 로트 E/rho/yield/fatigue(T), 베어링·축 지지·씰·열팽창·공차','rotor_FE_and_clearance'),
 ('ALL','fuel_and_injector','분무·증발·화염 안정·평균 열수지','실제 연료 조성/물성, 분사기 유량–차압·SMD/Dv90·분사각·온도','hot_combustion'),
 ('ALL','wall_thermal_material','가스–금속 온도·열응력·고온 수명','벽 온도/외부 대류·복사, stress-free 온도, k/cp/E/alpha(T), 용접·피로/크리프','thermal_life'),
 ('Valveless','mouth_radiation_and_loss','실제 U곡관의 반사·손실·유량','두 실제 개구의 압력/부호 유량과 공유 외부 영역·경계거리 민감도','actual_U_cold_acoustics'),
 ('Valved','reed_contact_and_flow','비선형 접촉·누설·양방향 교환','동시 상하류 차압/유량/리드 변위·위상, Cd·누설·감쇠·클램프/스토퍼 접촉','two_way_reed_coupling'),
 ('Pulsejets','flame_response','자기여진 성장·포화·평균 유동','평균 연료 및 동기화한 열방출/압력 이력, 벽 열과 초기상태','autonomous_hot_cycle'),
 ('ALL','same_design_experiment','모델 예측과 실험 검증 연결','동일 제작본/조건/센서 교정·대역폭·동기화·반복성·불확실성','experimental_validation')]
for e,k,impact,method,claim in items:
 ledger['missing_inputs'].append(dict(engine=e,key=k,value=None,provenance='MISSING_INPUT',impact=impact,acquisition=method,claim=claim,measurement_uncertainty_required=True,assigned_probability_distribution=None))
write('input_ledger.json',ledger)
write('common_interfaces.json',{'baseline_commit':base['actual_commit'],'units':'SI; CAD dimension labels mm; current C5/P5 model coordinates m, legacy concept numeric coordinates mm',
 'frozen_inputs':base['parameters'],'coordinate_frame':'absolute inertial +X along nominal engine axis; rotor-relative fields must be separately identified',
 'outward_flux_convention':'positive outward; fixed CV mass rho*u.n; moving CV mass rho*(u-w).n',
 'fixed_CV_energy':'Use installed equation. rhoPimpleFoam sensible-h branch: storage rho*h+rho*K-p; flux phi*(h+K) and conduction, plus declared sources. Do not append a nonexistent viscous-work term.',
 'moving_CV_energy_identity':'rho*E*(u-w).n+p*u.n = rho*h_total*(u-w).n+p*w.n; installation-specific equation/GCL proof required before use.',
 'reduced_valve_interface':'Same shared interface exchanges equal-and-opposite quantities; distinct finite-storage valve ports may differ by dM/dt and dE/dt, external heat/work/sources. Zero-storage connector is a separate limit.',
 'experimental_inputs':None,'C5_station_source':'Turbojet/C5_Integrated_Core/shared/INTERFACES_KO.md',
 'pulse_definitions':['Valveless/C5_Integrated_Pulsejet/shared/SCHEMA_KO.md','Valved/C5_Integrated_Pulsejet/shared/SCHEMA_KO.md']})
contracts=[]
for engine in ['Turbojet','Valveless','Valved']:
 for p in (ROOT/engine/'C6_Verification').rglob('*.json'):
  if any(x in p.name.lower() for x in ['contract','predeclared','gates']) and 'raw' not in p.parts:
   contracts.append({'path':str(p.relative_to(ROOT)),'sha256':hashlib.file_digest(p.open('rb'),'sha256').hexdigest()})
write('qoi_contracts.json',{'scope':'Index of locally preregistered contracts; individual timestamps/hashes define their preregistration evidence. This index is assembled afterwards.',
 'contracts':contracts,'rules':{'status_counting':'Only explicit status strings; numeric residuals and booleans are never pass counts','no_new_engine_threshold':'Missing performance margin remains null; mathematical fixture gates are project-specific numerical tests','GCI_eligibility':'Conservation/iteration/time/model conditions plus observed-order/asymptotic checks; no N^(-1/3) default for fixed wedge'}})
write('predeclared_gates.json',{'source':'User execution prompt + dated per-branch contracts, not a retroactive new acceptance standard',
 'historical_reference':'historical_gates.json','contract_index':'qoi_contracts.json','GCL_ALE':{'maximum_cell_normalized_defect':1e-8,'maximum_uniform_state_drift':1e-6,'status':'Not executed; cannot infer from fixed-mesh tube test'},
 'engine_claims_blocked_until_evidence':['actual 3D topology/partition and boundary mapping','native installed production solver verification','raw conservation and convergence','actual fuel/material/map inputs','same-hardware experiment for validation']})
print('Common ledgers assembled')
