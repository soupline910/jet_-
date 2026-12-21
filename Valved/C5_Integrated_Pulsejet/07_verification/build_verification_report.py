#!/usr/bin/env python3
"""Generate scoped gate ledger from independently produced evidence files."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,math
import numpy as np

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(name):
    p=HERE/name
    return json.loads(p.read_text()) if p.exists() else None
def status(value):return 'PASS' if value else 'FAIL'
def main():
    shared=ROOT/'shared/parameters.json';params=json.loads(shared.read_text());is_valved=params['engine_kind']=='valved';ac=load('acoustic_replay.json');geom=load('geometry_replay.json');thermal=load('thermal_replay.json');structure=load('structure_replay.json');reed=load('reed_replay.json');cfd=load('cfd_replay.json');coupling=load('oneway_coupling_audit.json');preserve=load('preservation_check.json');gates={}
    def gate(name,value,reason,evidence):gates[name]=dict(status=status(value) if isinstance(value,bool) else value,reason=reason,evidence=evidence)
    gate('predeclared_criteria',sha(HERE/'ACCEPTANCE_KO.md')==(HERE/'predeclared_acceptance.sha256').read_text().split()[0],'Scalar rtol1e-8/atol1e-9, acoustic energy1%, dimensions max0.1mm/0.1%, unmodified after outputs. Initial weaker draft archived and tightened before producer outputs.','ACCEPTANCE_KO.md; predeclared_acceptance_v0_KO.md')
    contract=load('frozen_input_contract.json');gate('frozen_shared_input',sha(shared)==contract['root_declared_sha256'],'Current shared matches independently captured root freeze.','frozen_input_contract.json; frozen_parameters_snapshot.json')
    if preserve:gate('preexisting_3204_files_preserved',preserve['all_preserved'],'All originally present files including untracked Turbojet C5 checked by content hash.','preservation_check.json')
    else:gate('preexisting_3204_files_preserved','INSUFFICIENT','Final independent inventory check pending.','00_audit/preexisting_files_sha256.json')
    gate('baseline_saved_display_export',load('baseline_glb_audit.json')['pass_all'],'Fresh saved source reread, original mm scale, actual source-export membership and standard glTF basis conversion.','baseline_geometry_audit.json; baseline_glb_audit.json')
    gate('baseline_operating_wet_geometry',False,'Original source has half-cut display walls and bore steps; Valved additionally35mm unsealed cassette span/5mm axis shift. This FAIL concerns the unchanged conceptual source.','baseline_geometry_audit.json')
    gate('primary_source_locators_and_limits',True,'Direct primary excerpts/page/section/figure and conditions preserved; abstract-only Saito and incomplete publisher sections explicitly restricted.','SOURCE_AUDIT_KO.md; sources/')
    gate('manufacturer_property_reference_conditions',load('material_source_audit.json')['exact_row_directly_present'],'Official Alleima20C/reference-temperature properties and OutokumpuTable13 EN1.4307 RT/400C columns read independently; no hot allowable or lot qualification.','material_source_audit.json; SOURCE_AUDIT_KO.md')
    gate('measured_flame_phase_transfer','INSUFFICIENT','No same-candidate measured heat-release/pressure/flame transfer response. Literature phase not transplanted.','SOURCE_AUDIT_KO.md')
    if geom:
        snap=geom['snapshots'];geompass=all(s['parameters_hash_match'] and s['unit_pass'] for s in snap)
        for s in snap:
            if s['role']=='fluid_full360':geompass=geompass and s['fluid_components']['pass_all'] and s['fluid_closed_positive_pass'] and all(x['pass_all'] for x in s['sections']) and all(x['coordinate_pass'] and x['radius_pass'] and x['axis_pass'] for x in s['mouth_measurements']) and s.get('actual_seat_port_section',{}).get('pass_all',True)
        geompass=geompass and all(x['topology']['boundary_edges']==0 and x['topology']['nonmanifold_edges']==0 and x['topology']['signed_volume_m3']>0 for s in snap for x in s['objects'])
        geompass=geompass and all(s['intersection_status'].startswith('CHECKED') for s in geom['state_checks'])
        geompass=geompass and all(x['pass_all'] for s in geom['state_checks'] for x in s['gas_metal_intersections']+s.get('reed_stop_intersections',[]))
        gate('saved_full360_cold_geometry',bool(geompass),'Independently reread world triangles; closed positive wet components, state-specific topology, actual section areas, gas-metal/stop Boolean screen. Shared Manifold3D kernel disclosed.','geometry_replay.json; saved_geometry/')
        glbpass=all(s['glb_membership_pass'] and all(x['pass_all'] for x in s['glb_coordinate_checks']) for s in snap)
        gate('GLB_membership_units_coordinates',bool(glbpass),'Exact node membership and independently parsed glTF metres/Y-up transformed to Blender Z-up; bidirectional saved-vertex distances.','geometry_replay.json')
        if is_valved:gate('six_ports_reed_state_and_cold_stop',all(s['port_corners']['pass_all'] and all(x['dimensional_pass'] for x in s['reed_state_checks']) and all(x['pass_all'] for x in s['reed_stop_intersections']) for s in geom['state_checks']),'Port corners R40.607881mm within41mm bore: minimum0.392119mm cold radial margin; prescribed first-mode lifted/closed surfaces, no stop penetration.','geometry_replay.json')
    if ac:
        gate('acoustic_producer_version',ac['input_match'] and ac['producer_code_sha256']==ac['producer_declared_code_sha256'] and ac['producer_code_sha256']==sha(ROOT/'02_system/acoustic_network.py'),'Producer outputs match current frozen inputs and actual model code. V historical closed-at-chamber-front state archived; current retains19.25mm downstream pocket at physical seat.','acoustic_replay.json')
        for label,boundary in [('open','fixed_open'),('closed','closed')]:
            cases=[x for x in ac['cases'] if x['case'].endswith('__'+boundary)]
            if not cases:continue
            arithmetic=all(all(t['pass_all'] for t in c['eigen_phase_tests'].values()) and all(v['pass_all'] for t in c['cell_geometry_tests'] for v in [t['volume'],t['left_inertance'],t['right_inertance']]) and all(v['pass_all'] for v in c['raw_replay']['scalar_checks'].values()) for c in cases)
            gate('acoustic_'+label+'_independent_arithmetic',arithmetic,'Physical generalized eigenproblem, damped state eigenvalues, eliminated-pressure harmonic response and raw per-step storage/loss/mass replay; no primary imports.','acoustic_replay.json')
            gate('acoustic_'+label+'_energy_and_linear_mass',all(c['raw_replay']['energy_gate_pass'] and c['raw_replay']['mass_gate_pass'] for c in cases),'E=.5ΣCp²+.5ΣMQ²; mass proxy includes entropy correction under imposed heat; acoustic rho0Q is not mean gas transport.','acoustic_replay.json')
        gate('same_boundary_acoustic_variant_comparison',True,'Baseline_proxy/minimum_change/acoustic_layout share frozen ambient, zero meanQ,100Pa/.05m initial pulse and loss/radiation definitions. Baseline full-wall/connection completion and borrowed closed-seat proxy remain explicit conditional assumptions.','frozen_parameters_snapshot.json; acoustic_replay.json')
        gate('acoustic_sensitivity_arithmetic',all(v['pass_all'] for s in ac['sensitivities'] for v in s['checks'].values()),str(len(ac['sensitivities']))+' one-at-a-time rows independently reconstructed; no confidence interval or measurement calibration.','acoustic_replay.json')
        gate('acoustic_grid_time_refinement',all(x['pass_all'] for x in ac['refinement_gates']) and all(x['frequency']['pass_all'] and x['phase']['pass_all'] for x in ac['refinement']),str(len(ac['refinement']))+' rows; same boundary, frequency2%,phase5deg,amplitude5% gates. Fine auxiliary keeps endpoint fields only, explicitly scoped. No CFD GCI inferred.','acoustic_replay.json')
        forced=[c['forced_replay'] for c in ac['cases'] if c['forced_replay']]
        gate('forced_heat_Rayleigh_energy_replay',all(c['energy_gate_pass'] and c['mass_gate_pass'] and all(v['pass_all'] for v in c['scalar_checks'].values()) for c in forced),'Imposed q prime source and pressure correlation independently replayed from all-cell/all-face states. Positive phase driving is conditional and must exceed losses; not a flame loop.','acoustic_replay.json')
    if thermal:
        gate('chemical_thermal_scalar_arithmetic',thermal['all_scalar_arithmetic_pass'] and thermal['thermal_root_energy_pass'] and thermal['producer_shared_snapshot_equal'],str(thermal['checks'])+' comparisons including independent inner-temperature wall roots, chemical partition, phase, D2 and thermal penetration. Explicit incompatible heat-source pairings retained.','thermal_replay.json; thermal_scalar_checks.csv')
        gate('thermal_producer_version',thermal['producer_code_sha256']==sha(ROOT/'05_combustion_thermal/combustion_thermal_model.py'),'Numeric CSV equality and producer code hash are separate checks; current code provenance required.','thermal_replay.json')
    if structure:
        gate('straight_barrel_support_arithmetic',structure['arithmetic_pass'],str(structure['checks'])+' exact thick-cylinder/equilibrium and series spring support checks; no curved-bend/hot-weld/stability validation.','structure_replay.json; structure_scalar_checks.csv')
        gate('thin_wall_5percent_approximation',structure['thin_wall_5percent_pass'],'Worst thin-wall hoop approximation relative error '+format(structure['thin_wall_max_error']*100,'.6f')+'%; exact Lame calculation used separately. Threshold remains5%.','structure_replay.json')
    if reed:
        gate('reed_producer_version',reed['producer_input_matches_manifest'] and reed['producer_code_matches_manifest'] and reed['producer_shared_matches_manifest'],'Current C actual input/code/shared hashes match producer manifest; consumed one-way trace provenance checked separately.','reed_replay.json')
        gate('reed_modal_work_impact_and_signed_transport',reed['modal_pass'] and reed['scalar_work_pass'] and reed['energy_pass'],str(len(reed['traces']))+' raw traces; closed-form exact mode integrals and matrix-exponential segments/10-point quadrature independently reconstruct displacement, damping, impact pre/post energy, signed mass and enthalpy.','reed_replay.json')
        reed_refinement=load('reed_refinement_replay.json')
        gate('reed_time_refinement',reed_refinement['all_pass'],'Independently compared raw same-forcing RMS tip, retained inflow/backflow, contact energy and phase projections; producer2% metric gate and F5%/5deg remain fixed.','reed_refinement_replay.json')
        benchmark=[r for r in reed['traces'] if r['trace'].startswith('benchmark_baseline_')]
        gate('reed_linear_geometry_at_benchmark',all(x['linear_tip_over_length']<=.05 for x in benchmark),'Producer predeclared linear-mode tip/L<=0.05; benchmark reaches about0.10. Work arithmetic pass does not establish small-deformation validity.','reed_replay.json')
    if coupling:
        gate('actual_seat_pressure_oneway_handoff',coupling['pressure_trace_byte_equal'] and all(p['coordinate_pass'] and p['consumed_plane_equals_final_A'] for p in coupling['planes']),'Actual upstream/downstream seat pressures passed to C; independently checked used metadata fields and exact trace bytes.','oneway_coupling_audit.json')
        gate('two_way_mass_work_swept_volume_FSI','INSUFFICIENT','Independent C/A gross signed-throughput ratio '+format(coupling['reed_to_network_gross_mass_ratio'],'.9g')+', relative L2 flow mismatch '+format(coupling['relative_L2_flow_mismatch'],'.9g')+'. No feedback closure; effective piston swept volume is not actual whole-leaf CAD swept volume (independent whole-leaf/port modal-area ratio1.533671792).','oneway_coupling_audit.json; reed_replay.json')
    else:gate('two_way_hot_gas_geometry_model','INSUFFICIENT','Passive acoustic volume flow, nonlinear mean transport, chemistry and hot geometry are not a solved closed coupled engine.','acoustic_replay.json; geometry_replay.json')
    completed=cfd['cases'] if cfd else [];complete=len(completed)==4
    for key,flag,reason in [('CFD_raw_arithmetic','arithmetic_pass','Independent ASCII mesh/fields and every saved snapshot; signed phi/storage/energy/conduction/normal-viscous-work replay.'),('CFD_mass_conservation','mass_gate_pass','Gross transient mass<=0.5%; separately final-half-window<=1%.'),('CFD_total_energy_conservation','full_energy_pass','Conventional total-energy residual / gross enthalpy<=1%; separate from acoustic energy.'),('CFD_gauge_acoustic_energy','gauge_acoustic_scale_pass','Ambient-subtracted E−h0M storage+flux / initial acoustic energy<=1%; no tolerance relaxation.')]:
        value=all(c[flag] and (c['final_window_mass_pass'] if key=='CFD_mass_conservation' else True) for c in completed)
        gate(key,False if completed and not value else (True if complete else 'INSUFFICIENT'),reason+' Completed '+str(len(completed))+'/4 cases.','cfd_replay.json; *_cfd_independent_history.csv')
    contract=load('cfd_contract_replay.json')
    if contract and contract['cases']:
        ordinary=all(v['pass_all'] for c in contract['cases'] for k,v in c['checks'].items() if k!='fullpath_initial_Gaussian_pressure') and all(v['passed'] for c in contract['cases'] for v in c['actual_station_measurements'])
        initial=all(c['checks']['fullpath_initial_Gaussian_pressure']['pass_all'] for c in contract['cases'])
        gate('CFD_actual_boundary_mesh_properties',ordinary,'Actual0 p/T/U mouth/wall types and values, stationary sleeve/wedge stations/volume, Cp/R/mu/Pr/endTime/dt match frozen cold contract.','cfd_contract_replay.json')
        gate('CFD_initial_Gaussian_perturbation_strict_arithmetic',initial,'Ideal unrounded Gaussian versus saved .14g absolute-pressure serialization: About5e-9Pa serialization/binary quantization exceeds1e-9Pa absolute floor for some near-zero perturbations. Strict ideal comparison FAIL retained; actual .14g serialization contract separately checked, no tolerance relaxation.','cfd_contract_replay.json')
    refinement=load('cfd_refinement_replay.json')
    if refinement:
        gate('CFD_raw_pressure_and_finite_window_refinement',refinement['all_pressure_averages_pass'] and len(refinement['comparisons'])==2 and all(x['pass_all'] for x in refinement['comparisons']),'Raw-p chamber averages; fixed20ms RMS and100Hz projection changes<=5% amplitude/5deg. Only1–2 low-frequency cycles; no precise mode/decay/GCI claim.','cfd_refinement_replay.json')
    gate('CFD_full_CAD_physics_correspondence','INSUFFICIENT','Cold surrogate straightens U and replaces actual port/reed geometry by fixed-open sleeve; only minimum_change is simulated, so no baseline/new-variant CFD performance ranking. Its mesh is not saved full CAD or reacting engine.','cfd_contract_replay.json; geometry_replay.json')
    gate('CFD_grid_time_GCI','INSUFFICIENT','No independently established three-grid asymptotic converged regime that also passes acoustic-scale energy gate. A small residual or visually similar cold trace is insufficient.','cfd_replay.json')
    for key,reason in [('self_excitation_and_hot_cycle','No measured flame response or self-consistent heat/valve/gas feedback; forced cold/heat response is not self-excitation.'),('mean_thrust','No reacting full control-volume momentum balance/validated mean inflow or thrust measurement.'),('hot_fatigue_and_life','No actual metal/reed temperature/load spectrum/impact-material fatigue/creep/weld evidence.'),('bench_validation','No same-candidate calibrated physical pressure/flow/phase/thrust/temperature/endurance measurements.'),('historical_mission_and_budget','30kg,15m/s,600s,500kKRW are historical unconfirmed targets, not current acceptance.')]:gate(key,'INSUFFICIENT',reason,'SOURCE_AUDIT_KO.md; report_KO.md')
    result=dict(shared_sha256=sha(shared),revision=params['revision'],engine=params['engine_kind'],verification_utc=datetime.now(timezone.utc).isoformat(),
                phase='FINAL' if complete else 'INTERIM_PENDING_REMAINING_CFD_CASES',gates=gates,operating_or_manufacturing_release='INSUFFICIENT',independent_author_scope='F owns verification only; no primary model/geometry/source input authored or changed',
                actual_agent_model_setting='GPT-6.1-sol / max requested by parent; physical validation does not depend on model setting',shared_numerical_assumptions='Same gas/material/scenario assumptions and NumPy/SciPy/Blender; Boolean intersection uses shared Manifold3D library, not an independent geometry kernel.')
    old=HERE/'gate_results.json'
    if old.exists():
        before=json.loads(old.read_text())
        if before['gates']!=gates:
            history=HERE/'gate_history';history.mkdir(exist_ok=True);(history/(before['verification_utc'].replace(':','_')+'.json')).write_bytes(old.read_bytes())
    old.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    lines=['# 독립 검증 보고서','',f"{params['revision']} / {params['engine_kind']} / 공통 입력 SHA-256 `{sha(shared)}`.",'', '**작동 엔진·제작/운전 승인: INSUFFICIENT.** 산술·저장 냉간 형상의 범위별 통과와 물리모델 충분성을 구분한다. 사전 수용기준을 완화하지 않는다.','',f"현재 검증 상태: `{result['phase']}`. 실제 냉간 CFD 독립 재생 {len(completed)}/4건.",'','## 독립성·범위','', 'F는 주 모델·설계·공통 입력을 수정하지 않았다. 별도 일반화 고유값, 원시 압력/체적유량 장부, 리드 closed-form 적분/행렬지수, 내측 벽온도 근, ASCII OpenFOAM 리더, 새 Blender 저장파일 읽기, 별도 GLB binary reader로 재생했다. 같은 물리 가정과 NumPy/SciPy/Blender를 공유하며, 메시 교집합에는 같은 Manifold3D 수치 라이브러리를 사용한다. 실험기관 인증이나 독립 재료 시험이 아니다.','', '원형은 mm 단위의 표시용 반절개/상징적 카세트다. 저장 형상의 불연속·미밀봉을 보존하여 기록했으며, baseline_proxy의 가상 full360/연결 보완은 원형 실물 작동 증거가 아니다. 새 CAD의 수치 cap은 실제 금속 벽과 구별하고, 연료 stub에는 별도의 물리 냉간 cap이 있다.','', '## 판정 장부','','| 게이트 | 판정 | 범위·이유 |','|---|---|---|']
    lines.extend('| `'+k+'` | **'+v['status']+'** | '+v['reason']+' |' for k,v in gates.items())
    lines.extend(['','## 원시 CFD의 실질적 제한','','각 계산은 20 ms 냉간 laminar/slip·단열, 고정 열린 직선화 sleeve와 초기100 Pa Gaussian pulse다. 실제 U 곡률·사각6포트/움직이는 리드·화염·방사/외부유동을 포함하지 않는다. `phi`는 질량 flux, `rho0 Q′`는 선형 음향 질량 proxy이며 평균 유입량과 구별한다.','', '각 저장 시점의 polyMesh·p/T/U/rho/phi를 읽고 저장량과 부호 있는 경계 flux를 적분한다. 열유속 부호는 `−k gradT·n`, 점성 일 유출은 `−U·tau·n`이다. 저장된 normal-gradient 후처리는 `tau_xx=4μ/3 ∂Ux/∂x` 근사로 전체3D응력을 재구성한 것이 아니다. 큰 바탕 열에너지에 비해 작은 잔차만 보고 음향 진폭/감쇠 정확도를 승인하지 않는다.','', '| CFD case | 질량/절대수송 | 총에너지/절대엔탈피 | gauge/초기음향에너지 | 1% 음향기준 |','|---|---:|---:|---:|---|'])
    for c in completed:
        v=c['independent'];lines.append('| '+c['case']+' | '+format(v['mass_error_relative_gross_throughput'],'.6g')+' | '+format(v['energy_error_relative_gross_total_enthalpy'],'.6g')+' | '+format(v['gauge_energy_error_relative_initial_linear_acoustic_energy'],'.6g')+' | '+status(c['gauge_acoustic_scale_pass'])+' |')
    lines.extend(['','## 압력·열·리드의 연결','','`p′q̇′`의 양의 주기 적분은 주어진 모드/위상에서의 음향 구동이며, 평균 화학 출력이나 자기여진의 충분조건이 아니다. 경계 방출과 내부 소산을 넘어야 하고, 위상을 만드는 실제 혼합/증발/화염 반응과 포화는 입증되지 않았다. imposed heat의 부호 있는 에너지와 음향 일을 각각 보존한다.',''])
    if coupling:lines.extend([f"밸브 좌석 downstream face의 독립 비교에서 C/A 총 절대수송 비는 {coupling['reed_to_network_gross_mass_ratio']:.9g}, L2 유량 불일치는 {coupling['relative_L2_flow_mismatch']:.9g}다. upstream/downstream face 차이는 유한 port-bank cell의 압축 저장과 구별했다. C의 유량·일·effective-piston swept volume이 A에 피드백되지 않으므로 닫힌 FSI 해가 아니다. 포트에 가중한 일반화 힘 면적과 전체 리드 면의 기하학적 swept volume도 다르다.",''])
    lines.extend(['## 문헌·열간 수명','','직접 읽은 문헌의 URL/DOI/쪽/절/그림과 조건은 [SOURCE_AUDIT_KO.md](SOURCE_AUDIT_KO.md)에 있다. 공급사20°C 탄성계수·온도구간 평균 열용량과 냉간 compressor 충격/피로 시험을 고온 pulsejet 허용값으로 이전하지 않는다. 가정된 열시나리오와 화학 출력 조합 중 에너지 예산이 음수인 행은 그대로 남긴다. 알려지지 않은 실제 연료/분무·유량·벽온도·리드온도·열점·접촉 피로를 null/INSUFFICIENT로 유지한다.','', '## 재현·버전·실패 상태','','[REPRODUCE_KO.md](REPRODUCE_KO.md), `run_independent_checks.py` 및 `verification_manifest.json`을 따른다. `failed_states/`와 `gate_history/`는 실제 실패/수정 전 기록이다. 초기 F GLB JSON 직렬화 오류, U형 전체 X 단면을 한 포트와 비교한 선택영역 오류, compact OpenFOAM list parser 오류를 원인과 함께 보존했다. 이전 V closed chamber-front 경계와 CFD gauge cancellation 비교도 현재 결과와 분리한다. 허용오차 변경으로 실패를 덮지 않았다.',''])
    (HERE/'report_KO.md').write_text('\n'.join(lines))
    (HERE/'README_KO.md').write_text('# C5 독립 검증\n\n**작동 엔진·제작/운전 승인: INSUFFICIENT.** 같은 가정의 독립 산술과 저장 냉간 CAD 검사는 제한된 범위의 증거다. 냉간 CFD 음향 에너지 게이트, 얇은 벽 근사 및 리드 benchmark 소변형 가정을 별도로 판정한다.\n\n- [독립 보고서](report_KO.md), [게이트](gate_results.json)\n- [사전 기준](ACCEPTANCE_KO.md), [원문 감사](SOURCE_AUDIT_KO.md)\n- [재현](REPRODUCE_KO.md), [입출력 해시](verification_manifest.json)\n- `acoustic_replay.json`, `geometry_replay.json`, `thermal_replay.json`, `structure_replay.json`, `cfd_replay.json`'+(', `reed_replay.json`, `oneway_coupling_audit.json`' if is_valved else '')+'\n\n현재 단계: `'+result['phase']+'`. 표준적인 계산 통과를 자기여진·평균 추력·열간 수명 검증으로 확대하지 않는다.\n')
    print(json.dumps(dict(engine=params['engine_kind'],phase=result['phase'],gates=len(gates),status_counts={v:sum(x['status']==v for x in gates.values()) for v in ['PASS','FAIL','INSUFFICIENT']})))

if __name__=='__main__':main()
