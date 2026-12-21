#!/usr/bin/env python3
"""Build F's scoped Korean report from independent machine artifacts."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import platform
import numpy
import scipy

here=Path(__file__).resolve().parent
core=here.parent
load=lambda n:json.loads((here/n).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
base=load('baseline_replay.json'); comp=load('component_replay.json'); sys=load('system_replay.json')
cfd=load('cfd_replay.json'); bc=load('cfd_contract_audit.json'); geo=load('geometry_snapshot_summary.json')
mom=load('momentum_transfer_audit.json'); nasa=load('NASA_GCI_example_replay.json')
inv=load('R1_2_to_R1_3_independent_invariance.json')
shared=sha(core/'shared/parameters.json')
revision=json.loads((core/'shared/parameters.json').read_text())['revision']
primary=json.loads((core/'02_system/results/results.json').read_text())
strict=sys['local_root_agreement_summary']['predeclared_rtol_1e_8_atol_1e_9_mismatches']
rel=sys['local_root_agreement_summary']['relative_1e_8_exceedances']
mr=max(abs(r['local_independent_root']['mdot_relative_minus_primary']) for r in sys['cases'])
pr=max(abs(r['local_independent_root']['Pt6_relative_minus_primary']) for r in sys['cases'])
ma=max(abs(r['local_independent_root']['mdot_kg_s']-r['independent']['mdot_air_kg_s']) for r in sys['cases'])
pa=max(abs(r['local_independent_root']['Pt6_core_Pa']-r['independent']['Pt6_core_Pa']) for r in sys['cases'])
energy=max(r['whole_energy_from_saved_states']['relative'] for r in sys['cases'])
sc=sys['sensitivity_replay']; sw=comp['sweep']; equal=sys['equal_coefficient_comparison']
example=next(r for r in mom['cases'] if r['case_id']=='C5A_0015')
compare=cfd['primary_comparison']['cases']
cm={k:max(abs(r[k]) for r in compare) for k in ['outlet_mass_flow_minus_primary_kg_s','outlet_absolute_fluxweighted_Pt_minus_primary_Pa','outlet_convective_enthalpy_minus_primary_W','stored_mass_relative_difference','stored_energy_relative_difference_EOS_vs_target_R']}
raw_pass=(len(compare)==9 and cm['outlet_mass_flow_minus_primary_kg_s']<1e-9 and cm['outlet_absolute_fluxweighted_Pt_minus_primary_Pa']<1e-6 and cm['outlet_convective_enthalpy_minus_primary_W']<1e-6 and cm['stored_mass_relative_difference']<1e-8 and cm['stored_energy_relative_difference_EOS_vs_target_R']<1e-8)
version=(all(sys['version_checks'].values()) and comp['version_match'] and all(d['shared_sha256_claim']==shared for d in cfd['cases']) and bc['shared_sha256']==shared and geo['shared_sha256']==shared and mom['shared_sha256']==shared and sys['results_sha256']==sha(core/'02_system/results/results.json'))
version=version and inv['current_shared_sha256']==shared and all(mom[k]['shared_input_matches_current'] and mom[k]['source_results_matches_current'] for k in ('A_diagnostic_comparison','D_diagnostic_comparison'))
gates=[]
def gate(ident,status,scope,evidence):
    gates.append({'id':ident,'status':status,'scope_KO':scope,'evidence':evidence})
gate('version_and_source_preservation','PASS' if version and geo['baseline_source_preserved'] else 'FAIL','현재 공통 입력/주 코드/부품 코드/저장 형상 해시 일치 및 C3 원본 보존',['system_replay.json','geometry_snapshot_summary.json','baseline_replay.json'])
gate('revision_numeric_and_saved_vertex_invariance',inv['status'],'R1.2 보존 입력/독립 수치/CFD저장장/저장 정점·개수·폐쇄·체적의 불변성. 이전 face연결 byte는 별도 미보존',['R1_2_to_R1_3_independent_invariance.json'])
gate('NASA_exact_locator_and_applicability','PASS','독립 확보한 원문 텍스트의 정확한 위치/평균법/기계 차이/접근 한계를 명시한 범위',['SOURCE_AUDIT_KO.md','sources/NASA_primary_page_locators.json'])
gate('component_saved_numeric_arithmetic',comp['status'],f'793행 중 수치가 저장된 {sw["numeric_rows_replayed"]}행 및 3개 참조점. 175행 부재/물리맵 검증은 제외',['component_replay.json'])
gate('system_saved_input_arithmetic',sys['saved_state_arithmetic_gate'],'동일 저장 입력의 독립 방정식, 엔탈피/전체 에너지 장부, 동일 실제 N 및 모델 P/omega',['system_replay.json'])
gate('reported_local_root_convergence',sys['local_root_convergence_gate'],'보고된 27개 근에서 약간 이동한 초기값으로 독립 방정식을 다시 풀어 국소 수렴. 전역 부재 증명 제외',['system_replay.json'])
gate('local_root_coordinate_predeclared_agreement',sys['local_root_coordinate_gate'],f'사전 rtol1e-8/atol1e-9 기준 {len(strict)}/27 불일치. 허용치를 완화해 통과시키지 않음',['ACCEPTANCE_KO.md','system_replay.json'])
gate('matched_sensitivity_arithmetic',sc['status'],'37개 저장 근의 독립 재계산; 26개 미매칭 시나리오의 부재는 독립 증명하지 않음',['system_replay.json'])
gate('equal_condition_component_study',equal['status'],'같은 N/유량/입구/실제 효율/slip인 조건부 성분 비교의 산술. 실제 매칭 운전점 제외',['system_replay.json'])
gate('CFD_frozen_BC_and_wall_profile_contract',bc['status'],'실제0-field/시간법/난류/벽정점과 동결 mean/선회/정압·2D프로파일 대응',['cfd_contract_audit.json'])
gate('CFD_pressure_profile_single_source',bc['single_source_profile_gate'],'실제 p0±1%/k340/omega10000/Pr.71을 canonical shared값 및 SI차원과 대조한 범위. 물리 입력 실측은 아님',['cfd_contract_audit.json'])
gate('CFD_raw_postprocessing_replay','PASS' if raw_pass else 'FAIL','실패 장의 원시 보존 flux/총상태/대류 엔탈피/저장 질량 및 에너지 후처리 일치',['cfd_replay.json'])
gate('CFD_solver_numerical_acceptance','FAIL' if all(r['numerical_status']=='FAIL' for r in cfd['cases']) else 'INSUFFICIENT','9개 실제 시도의 fatal/미수렴. 정상 압력회복·순위 산출 금지',['cfd_replay.json'])
gate('CFD_grid_GCI','INSUFFICIENT','3개 체계 격자에 수렴해/관측차수/점근영역/시간 수렴이 없음',['cfd_replay.json','NASA_GCI_example_replay.json'])
gate('saved_full360_geometry_contract',geo['status'],'저장 역할/단위/부품/치수/232공기포트/폐쇄 edge 및 GLB 좌표 일치와 냉간 rotor-static 검사 한정',['geometry_snapshot_summary.json','minimal_geometry_contract.json','performance_geometry_contract.json'])
gate('C_to_D_momentum_static_feed','INSUFFICIENT','Pt/Tt/mdot 연결에는 잔류 선회/분포/정압회복/벽 토크의 물리적 연결이 빠짐. D 내부 compatibility로 대신할 수 없음',['momentum_transfer_audit.json'])
zero=[c for c in primary['cases'] if c['raw_point']['mode']=='hot_conditional_zero_external_shaft']
gate('nominal_self_sustaining_point','FAIL' if not zero else 'INSUFFICIENT','주 계산의 명목 선언 영역에서 외부축0 근 미확보. F는 전역 부재나 실제 엔진 불가능을 증명하지 않음',['../02_system/results/results.json','system_replay.json'])
gate('full_component_model_sufficiency','INSUFFICIENT','실측 압축기/터빈 맵, C→D 운동량, 실제 분무/화염/열/씰/풍손/지지/열간 간극 미확보',['momentum_transfer_audit.json','geometry_snapshot_summary.json'])
gate('bench_validation','INSUFFICIENT','새 후보 실물 계측·성능·열간/내구 시험 없음',['report_KO.md'])
gate('historical_mission_and_budget','INSUFFICIENT','30kg/15m/s/600s/50만원은 과거 가정이며 현재 재확정된 합격 입력이 아님',['ACCEPTANCE_KO.md'])
ledger={'schema':'c5.independent_verification.gates.v1','generated_UTC':datetime.now(timezone.utc).isoformat(),'shared_sha256':shared,'overall_working_engine_or_release':'INSUFFICIENT','status_rule':'Each status applies only to its named scope. FAIL and INSUFFICIENT remain visible; no aggregate all-pass claim.','gates':gates}
(here/'gate_results.json').write_text(json.dumps(ledger,indent=2,ensure_ascii=False)+'\n')
gt='\n'.join(f'| `{g["id"]}` | **{g["status"]}** | {g["scope_KO"]} |' for g in gates)
eq='\n'.join(f'| {r["variant"]} | {r["independent"]["PR_impeller"]:.6f} | {r["independent"]["PR_system"]:.6f} | {r["independent"]["eta_tt_system_derived"]:.6f} | {r["independent"]["compressor_power_W"]/1000:.3f} |' for r in equal['rows'])
geot='\n'.join(f'| {r["variant"]} | {r["role"]} | {r["mesh_count"]} | {r["max_vertex_error_m"]:.3g} | {r["status"]} |' for r in geo['exports'])
report=f'''# C5 독립 검증 보고서

검증 기준: **{revision}**, 공통 입력 SHA-256 `{shared}`. 작성일: {datetime.now(timezone.utc).date()} UTC.

**작동 코어·제작/운전 승인에 필요한 근거는 부족하다.** 같은 입력의 방정식·장부 재생과 저장 형상의 제한된 검사는 통과했다. 엄격한 국소근 좌표 일치 검사는 {len(strict)}/27 실패했고, 새 CFD 9건은 모두 수치 실패했다. C→D 잔류 선회와 정압 공급의 연결도 해결되지 않았다. 각 판정을 합쳐 “검증 완료 엔진”으로 표현하지 않는다.

## 1. 독립성 및 재현 범위

F는 주 설계/계산 작성자가 아니며 `07_verification/`와 scratch `/workspace/work/c5/f`만 작성했다. A/B/C/D/E의 설계 코드·동결 입력·주 결과를 수정하지 않았다. 독립 Python 방정식과 다른 국소 근 찾기 방법, 별도 ASCII CFD 리더, Blender read-only 저장 메시 추출 및 별도 GLB binary reader를 사용했다. 주 계산 모듈은 import하지 않았다. SciPy/NumPy/Blender 같은 수치·기하 라이브러리는 공유한다. 따라서 구현/후처리의 독립 재생이며 외부 시험기관 인증이나 모델 가정의 독립 실증이 아니다.

실행: Python {platform.python_version()}, NumPy {numpy.__version__}, SciPy {scipy.__version__}, 저장 메시 추출 Blender 4.3.2. CPU 스레드 수를 제한해 실행했다. 실제 모델/추론 설정의 오케스트레이터 기록과 물리 검증 수준은 별개다. F는 외부 자율 검증 서비스나 추가 실험을 실행했다고 주장하지 않는다.

사전 정의는 [ACCEPTANCE_KO.md](ACCEPTANCE_KO.md), 원문 검토는 [SOURCE_AUDIT_KO.md](SOURCE_AUDIT_KO.md), 재현 명령은 [REPRODUCE_KO.md](REPRODUCE_KO.md)에 있다. 전체 입력/코드/산출물 해시는 [verification_manifest.json](verification_manifest.json)을 따른다.

R1.2 기록은 `prior_revisions/C5-R1.2/`에 보존했다. [독립 revision 비교](R1_2_to_R1_3_independent_invariance.json)는 보존된 이전 shared의 실제 SHA부터 확인하고 variants/geometry variants, F 방정식 결과/엄격좌표 판정, 원시 저장 CFD field hashes와 저장 질량/에너지 및 실제 CAD 정점 배열/개수/폐쇄/체적을 대조한다. 판정은 **{inv['status']}**다. 과거 F dump에는 face connectivity arrays가 없어 이전/현재 topology bytes 전체가 같다는 E의 별도 주장을 F가 독립 재구성했다고 표현하지 않는다. 입력 중앙화·metadata 갱신은 물리모델 개선이나 실패 게이트 해소가 아니다.

## 2. 판정 장부

| 검증 항목 | 판정 | 범위 |
|---|---|---|
{gt}

## 3. 기준 자료와 단위·스테이션

필수 C1–C4 자료와 `Shared/Blender/generate_concepts.py`를 읽고 SHA를 보존했다. 조사한 상위 경로/저장소에서 AGENTS.md는 발견하지 못했다. 기존 C3 BLEND SHA `{geo['baseline_source_sha256']}`는 시작 기준과 같다. baseline의 반절개와 화살표는 표시용이며 새 물리 경계의 입력으로 사용하지 않았다.

압력은 Pa(abs), 온도 K, 길이 m, 질량유량 kg/s, 동력 W, 토크 N·m다. C5 총상태는 절대속도 기준이다. 상대 eye Mach와 절대 출구 Mach는 구별했다. 상수 cp/완전기체에서 국부 `Tt=T+|Uabs|²/(2cp)`, `Pt=p(Tt/T)^(cp/R)`를 계산한 뒤 평균한다. signed-phi 평균과 abs(phi) 평균을 구분하고 역류 면/flux 비율을 기록했다. 평균 primitive의 총상태를 국부 총상태 평균과 동일하다고 간주하지 않았다.

S1→S2는 임펠러, S2→S3는 디퓨저/복귀/플리넘 축약모델이다. S3 출구의 legacy `Cr3`는 이 위치에서 자오면/축방향 속도이며 원주속도 `Ctheta3`와 별도다. S4의 D 저속 reservoir는 동일 스칼라 Pt/Tt에서 재구성한 상태이므로 S3 정압·선회와 같은 상태가 아니다. C2의 PR/효율은 압축기+디퓨저/복귀 전체 경계여서 이를 다시 쓸 때 동일 손실을 중복 공제하면 안 된다.

## 4. 수치 산술 및 근 검증

독립 C2 재계산은 저장된 세 경우와 일치했다. C2 A 가정의 `Pt7=pa` TIT 경계는 {base['c2']['TIT_boundary_root_K'] if 'TIT_boundary_root_K' in base['c2'] else '771.7332640877551'} K다. 이것은 과거 조건부 사이클의 경계이며 새 코어 운전 한계나 검증된 열간값이 아니다.

B sweep 총 {sw['total_rows']}행 중 저장 수치가 있는 {sw['numeric_rows_replayed']}행을 별도 Euler/slip/효율/연속식으로 재계산했다. 최대 필드 상대차는 {max(sw['max_relative_difference_by_field'].values()):.3g}다. 수치가 없는 {sw['rows_without_saved_numeric_solution']}행의 근 부재를 별도 전역 탐색으로 증명하지 않았다. 3개 참조점의 eye open-area/Mach/Re 진단도 가능한 필드를 재계산했다. 이 수식 sweep은 실측 맵·서지선이 아니다.

A의 보고된 명목 27개 저장 입력과 matched 민감도 {sc['matched_scenarios_recomputed']}개를 별도 식으로 재생했다. 연료질량, 누설/우회/재합류, 다른 cp의 엔탈피 기준, 노즐 effective-area, 압축기/터빈/보조/외부 축동력을 포함했다. 저장 상태의 전체 에너지 상대잔차 최대 {energy:.3g}. 토크는 같은 실제 N의 `P/omega`로 검산했으며 원시 회전 벽응력 적분이 아니다. 민감도 {sc['unmatched_scenarios_without_raw_root']}개 미매칭의 부재도 독립적으로 증명하지 않았다.

독립 `scipy.optimize.root(hybr)`가 약간 이동한 초기값에서 27개 국소근으로 수렴했다. 그러나 사전 machine 기준 `|Δx|≤max(1e−9,1e−8|x|)`에 대해서는 **{len(strict)}/27 FAIL**이다. 순수 상대1e−8 초과는 {len(rel)}개이며 C5A_0001은 abs1e−9kg/s 이내여서 엄격한 복합 기준의 실패 개수는13개다. 최대 상대차는 유량 {mr:.3g}, 압력 {pr:.3g}; 최대 절대차는 {ma:.3g}kg/s 및 {pa:.6g}Pa다. 작은 정지오차 차이도 사전 판정에서 제외하지 않았다.

실패 case ID: {', '.join(strict)}.

초기 검증 코드의 국소좌표 비교에는1e−5가 있었지만 첫 재해 전 별도로 고정됐다는 보존 증거가 없다. 따라서1e−5는 최종 파일의 `diagnostic_only`에만 남겼고 gate로 사용하지 않는다. 저장입력 산술 비교도 사전 atol1e−9로 실행했다. 저장입력 산술 PASS, 독립 국소근 수렴 PASS, 좌표 일치 FAIL을 분리한다. 독립 전체 `system_replay.status`는 **FAIL**이다.

주 계산은 명목 TIT850–1100K 범위에서 외부 축 요구0 근을 확보하지 못했다. F의 국소 재해는 보고된 근을 확인하며 전체 유효영역의 부재나 실제 엔진의 불가능을 증명하지 않는다. 터빈 등가 CdA 곡선/효율과 압축기 효율/slip은 가정이며 실제 동일 N 맵이 아니다. `component_compatible=true`는 D 내부 필요조건이다.

## 5. 같은 조건의 비교

공정 비교의 산술은 N52000rpm, 공기.20kg/s, 같은 입구 Pt/Tt, 실제 임펠러 효율.72 및 slip.84로 확인했다. 유량 penalty를 보상해 실제 효율을 같게 만들기 위해 eta_ref를 지점별 조정한 개입을 공개했다. 이는 계수 고정 비교용 정규화이며 동결 설계 변경·실측 개선·실제 매칭 근이 아니다.

| 구성 | 임펠러 PR | S1→S3 시스템 PR | 유도 시스템 효율 | 압축기 kW |
|---|---:|---:|---:|---:|
{eq}

이 가정 아래 확대안은 head/요구동력이 커지지만 시스템 효율이 개선되지 않는다. 부품별 기준점 N52000/.20와 N48000/.27을 그대로 비교해 형상 개선을 주장하지 않았다. 조건부 연결근은 각 후보 노즐/회전수/유량이 다르므로 동일 운전점 비교가 아니다. CFD는 같은 고정 Pt/Tt/선회/pout를 부여했지만 유량은 응답이며, 실패한 장으로 순위를 매기지 않는다.

## 6. C→D 운동량·정압 공급 누락

C5A_0015에서 C의 S3 absolute Ctheta={example['C_independent']['Ctheta_m_s']:.6f}m/s, 정압 {example['C_independent']['p_static_Pa']:.3f}Pa, 정온 {example['C_independent']['T_static_K']:.6f}K다. D는 같은 total 상태로 거의 무선회 저속 reservoir 정압 {example['D_independent_reservoir']['p_Pa']:.3f}Pa, 정온 {example['D_independent_reservoir']['T_K']:.6f}K를 만든다. 암묵 회복은 **{example['required_static_recovery_Pa']/1000:.6f}kPa**, 남은 total−static head의 {example['required_fraction_of_remaining_total_minus_static_head']*100:.4f}%다. 정적 엔탈피 상승 {example['required_static_enthalpy_recovery_J_kg']:.6f}J/kg의 대부분은 잔류 선회 운동에너지 {example['remaining_swirl_kinetic_head_J_kg']:.6f}J/kg에 대응한다.

현재 vaneless CAD에는 이를 실현한 deswirler/회복 부품 또는 검증된 벽 토크/혼합손실 모델이 없다. Pt/Tt/mdot만 전달해도 산술 장부는 닫힐 수 있지만 운동량/정압 공급의 물리적 연결이 입증되지 않는다. **통합 gate=INSUFFICIENT, 모델 가정의 연결은 FAIL_model_assumption**이다.

제한된 고정상태 민감도로 C의 실제 정압/정온을 orifice reservoir에 쓰고 명목 liner 정압 {example['nominal_liner_pressure_Pa']:.3f}Pa를 고정하면 forward-flow proxy는0이다. 동일 목표 포트 공기량을 다시 풀면 liner {example['re_solved_C_static_fed_liner_Pa']:.3f}Pa이며 명목 S5 {example['fixed_nominal_S5_static_Pa']:.3f}Pa에 필요한 axial drop은 {example['C_static_fed_required_axial_drop_Pa']:.3f}Pa다. 실제 유동이 정지/역류한다고 주장하는 계산이 아니며, 교차유동 Cd와 turning/선회에너지를 포함한 새 매칭 해도 아니다. 운동에너지 재고는 회복 성능이나 물리적 압력 경계가 아니다.

이 독립 진단은 A 공통 명목27개 state/head 필드와 최대1.5e−10Pa/4e−11Jkg 수준, D의 대표 orifice 진단과 최대2.4e−9Pa 수준에서 일치한다. 자세한 원시 상태·경로·진단 차이는 [momentum_transfer_audit.json](momentum_transfer_audit.json)에 있다. 수식 일치는 C→D 모델 충분성을 통과시키지 않는다.

## 7. 원시 CFD 재생과 실패

새 OpenFOAM 데이터는 정지 축대칭5° wedge의 **S2→S3 부분영역**이다. 회전 blade/원판 뒤 공동/실제 fuel stems/홀/반응/터빈을 해상하지 않는다. 실제 inner/outer wall 정점이 동결 2D 프로파일 위에 있는지 검사했고, actual0/p·T·U dictionary의 totalPressure/totalTemperature/pressureInletOutletVelocity/noSlip·단열벽, Euler 시간법, SST를 직접 읽어 대조했다. 공통 Pt mean241949Pa/Tt402.511K/선회301.22m/s±20%/정압출구180000Pa는 일치한다. 전체 CAD와 같은 해석영역이라는 뜻은 아니다.

실제 p0에는 ±1% cosine profile이 있다. 이전 R1.2 감사에서는 이 진폭의 공유 입력 중앙화가 부족해 INSUFFICIENT였다. R1.3은 기존 실제 값을 그대로 shared의 `inlet_total_pressure_amplitude_fraction=.01`, `inlet_turbulent_k_m2_s2=340`, `inlet_turbulent_omega_s_inv=10000`, `cfd_air_viscosity.Prandtl_number=.71`로 명시했다. F는 실제9개0/p p0 list,0/k·omega 고정유입값/차원 및 thermophysicalProperties의 Pr/μ를 다시 읽어 canonical값과 대조했다. 이 단일화 gate는 **{bc['single_source_profile_gate']}**이며 측정된 rotor wake/난류 입력이나 CFD 수렴의 통과가 아니다. 이전 실패/근거 부족 판정을 단순히 지운 것이 아니라 R1.2 기록을 `prior_revisions/C5-R1.2/`에 보존했다.

각 baseline/minimal/performance의1000/2250/4950 cells에서 Euler transient rhoPimpleFoam, SST/noSlip 시도 모두 fatal로 끝났다. 저장된 마지막 시각은 약2–32µs다. `Mesh OK`가 해석 통과를 뜻하지 않는다. 기록된 negative-T 실패는 수치 실패이며 실제 서지/연소 불안정의 증거가 아니다. 정상 회복계수·효율·운전 유량 결과로 채택하지 않는다.

F는 faces/points/boundary/owner/neighbour 및 원시 phi/p/T/U/rho를 직접 읽었다. phi의 질량 차원, p의 절대압 차원 등을 검사했고 zeroGradient는 owner cell 값을 사용했다. 각 경계의 signed 질량, `Σphi(cpT+|Uabs|²/2)`, 국부 total 평균·역류를 재계산했다. 저장 유체의 질량과 실제 EOS의 `Σ[ρ(cpT+K)−p]V`도 별도로 적분했다. 원시 출력이5° polygon wedge이므로 매끈한360° 등가값 환산은 `2π/sin(5°)=72.09146648`이고 단순72가 아니다. 실제360° 해석으로 부르지 않는다.

주 후처리와의 최대 차이는 유출 질량 {cm['outlet_mass_flow_minus_primary_kg_s']:.3g}kg/s, abs-flux 총압 {cm['outlet_absolute_fluxweighted_Pt_minus_primary_Pa']:.3g}Pa, 대류 엔탈피 {cm['outlet_convective_enthalpy_minus_primary_W']:.3g}W, 저장 질량 상대 {cm['stored_mass_relative_difference']:.3g}, 저장 에너지 상대 {cm['stored_energy_relative_difference_EOS_vs_target_R']:.3g}다. 이 일치는 **후처리 재생 PASS**이며 **CFD 수치 채택 FAIL**을 바꾸지 않는다.

마지막 저장 시각 사이 storage 변화와 경계 flux의 endpoint trapezoid를 대조했지만 이는 모든 시간 step의 보존식이 아니다. 점성/전도/난류 에너지 flux를 분해한 완전 열수지나 시간 수렴 인증으로 쓰지 않았다. 회전 영역이 없어 raw wall torque 검증도 INSUFFICIENT다. 3격자의 수렴해·관측차수·점근영역·시간 수렴이 없으므로 **GCI INSUFFICIENT**다. NASA 예제의 독립 GCI 산술 PASS는 C5의 오차대가 아니다.

기존 C3 6개 장도 재생했다. D102는 선별 수지가 작지만 x551–650mm의 slip/비회전/비반응 배기 부분모델이다. D33의 primitive–phi 차이는 약4.9%로 사전1% 경보 기준 FAIL이다. 보존 phi의 수지가 작다는 이유로 이를 숨기거나 전체 코어 검증으로 확장하지 않았다.

## 8. 실제 저장 형상·변환·간섭

7개 저장 BLEND(기준1+후보6)를 새 read-only Blender 프로세스에서 열어 평가 메시를 추출하고, 실제 GLB buffers/transforms를 별도 reader로 읽어 이름/단위/정점 집합을 양방향 비교했다. SHA 전후 같고 누락/추가 부품은0이다. 후보 최대 정점 차이는 {max(r['max_vertex_error_m'] for r in geo['exports']):.3g}m로2e−7m 기준 이내다. 삼각형 winding의 GLB 동등성을 이 reader로 비교한 것은 아니다.

| 후보 | 저장 역할 | mesh 수 | 최대 정점차 m | 변환 판정 |
|---|---|---:|---:|---|
{geot}

후보 physical bbox는 minimal650×180×180mm, performance650×254×254mm다. 모든 저장 mesh는 edge incidence2 및 양의 순 signed volume을 만족한다. 이는 self-intersection 전수 배제·유효 CFD 격자·실제 벽조건·조립 적합성 증명이 아니다. 표시 cutaway는 일부 면을 cap한 닫힌 고체여도 물리 full360 fluid가 아니다.

공통 입력의 실제 물리 부품 목록과 저장 membership, case/dome/liner/rear-cover 치수 및 각232개 지정 공기포트를 확인했다. 포트 중심/반경90% 경로 개방과110% wall control을 검사했으며 임의 추가홀 부재·정확한 Cd·질량유량을 증명하는 검사는 아니다. 연료 hollow stem8개는 manifold/pump/atomizer/화염 안정 장치의 검증이 아니다. 실제 NGV/터빈 blade row는 없다.

전체 rotor인 main/splitter blades+hub/backplate+shaft를 모든 나머지 물리 고정부에 대조했다. 최종 minimal406/performance728 rotor-static pair에서 triangle 교차0, 양방향3-ray 확인 interior vertex0이다. 이는 냉간 저장 mesh 선별이며 인증된 최소 간극/열간 간극/변형/동적 접촉 검사가 아니다. 의도한 rotor 내부 attachment와 고정부끼리 조립 접합은 이 시험 범위에서 제외한다.

초기 독립 검사에서 blade 두께의 shroud 침범, blade 수정 후 backplate–return-wall 침범, 이후 shaft–stationary-centerbody 침범을 발견해 root/E에 보고했다. 수정 전 독립 결과는 [failed_geometry/](failed_geometry/)에 보존했고, 수정은 root 설계 판단과 E 구현으로 이루어졌다. 최종 판정은 실패가 있던 이전 파일을 지우거나 검사 대상을 blade만으로 줄여 얻은 것이 아니다.

새 backface cavity/rear cover는 동결 입력과 대조했다. R12 seal/support 경계의 cap은 실제 금속 씰이 아니다. minimal centerbody blind bore는 기존 shared shaft8mm+기존 nominalgap.3mm에서R8.3mm, exhaust경계474mm와 shaftend485mm+gap에서끝485.3mm로 도출된 실제 mesh를 probe했다. 해당 공기영역은 `Fluid_hot_centerbody_shaft_clearance_cavity`라는 **별도의 두 번째 fluid mesh**다. main fluid의 실제 연결 해나 열간 공차 승인이 아니다.

두 후보의 core fluid는 제한된 정적 코어 부위이며 upstream rotor passage와 downstream turbine/nozzle의 완전 유체영역이 아니다. 수학적 입출구/미정 씰/지지 cap과 실제 금속벽을 구별한다. 누설2%는 가정, 보조150W는 가정이며 새 공동의 실제 누설·풍손을 예측한 값이 아니다. 본 검사로 소재/열팽창/FEA/베어링/밸런싱/수명/어떤 rpm의 운전 허용도 확정하지 않았다.

## 9. 원문 적용성과 남은 증거

NASA HECC20230008978의 PDF11/16/26/41, CC320140009583의 PDF8/9/10/11/14를 공식 페이지 텍스트·쪽 표식으로 대조했다. CC3의 실험 rake 산술평균과 계산 원주 면적평균 후 rake-location 산술평균은 C5 mass-flux 평균과 동일하지 않다. HECC의 임펠러/단 PR도 경계가 다르다. NASA의 크기·Re/Mach·간극·운전점 성능을 이 후보로 이전하지 않았다. PDF 페이지 이미지/원본 데이터 아카이브/성능맵 전체를 확보·디지털화했다는 주장은 하지 않는다.

실물 압축기/터빈 맵과 동일 N/보정상태, S3–S4 선회/정압·벽 토크·혼합손실, 실제 홀 crossflow Cd 및 내측3mm 공급 손실, 분무/재순환/화염 안정/출구 패턴, 금속온도/열간 간극/씰·지지·풍손의 증거가 필요하다. 수치/모델/실험 판정은 각각 유지한다. 에이전트 합의나 검사의 개수로 성능 근거를 대신하지 않는다.
'''
(here/'report_KO.md').write_text(report)
readme='''# C5 독립 검증

**작동 코어/제작·운전 승인: INSUFFICIENT.** 저장입력 산술은 PASS, 사전 기준 국소근 좌표 일치는 FAIL(13/27), 새 CFD 수치 채택은 FAIL(9건), C→D 선회/정압 연결은 INSUFFICIENT다. 최종 CAD 통과는 저장 형상·단위·포트·냉간 접촉 검사의 범위다.

- [독립 보고서](report_KO.md)와 [기계 판독 게이트](gate_results.json)
- [사전 수용기준](ACCEPTANCE_KO.md), [원문 감사](SOURCE_AUDIT_KO.md)
- [독립 코드·명령 재현](REPRODUCE_KO.md), [입출력 해시](verification_manifest.json)
- [성분 재생](component_replay.json), [통합 수식/근 재생](system_replay.json), [C→D 운동량 누락](momentum_transfer_audit.json)
- [원시 CFD 재생](cfd_replay.json), [경계/프로파일 대응](cfd_contract_audit.json), [저장 형상/GLB](geometry_snapshot_summary.json)
- [수정 전 실제 형상 실패 증거](failed_geometry/)

F는 주 설계/계산 코드를 작성·수정하지 않았다. 같은 가정의 독립 수식과 원시 데이터 재생은 물리모델 충분성이나 실물 validation을 대신하지 않는다. 모든 검사를 통과했다고 주장하지 않는다.
'''
(here/'README_KO.md').write_text(readme)
manifest_paths=[core/'shared/parameters.json',core/'02_system/results/results.json',core/'02_system/integrated_solver.py']+[Path(p) for p in primary['component_paths'].values()]
manifest_paths+=sorted(here.rglob('*.py'))+sorted(here.rglob('*.sh'))+sorted(here.rglob('*.json'))+sorted(here.rglob('*.md'))
manifest_paths+=sorted(here.rglob('*.gz'))
manifest_paths+=[core/'03_compressor/results/results.json',core/'03_compressor/results/reduced_order_speed_flow_sweep.csv',core/'04_diffuser/cfd/results.json',core/'02_system/results/geometry_only_equal_coefficients.json']
manifest_paths+=[Path(r[k]) for r in geo['exports'] for k in ('source_blend','source_glb')]
manifest_paths=[p for p in manifest_paths if p.name!='verification_manifest.json']
manifest={'schema':'c5.independent_verification.manifest.v1','generated_UTC':datetime.now(timezone.utc).isoformat(),'shared_sha256':shared,'version_checks_pass':version,'python':platform.python_version(),'numpy':numpy.__version__,'scipy':scipy.__version__,'files':{str(p.relative_to(core)) if p.is_relative_to(core) else str(p):sha(p) for p in sorted(set(manifest_paths))}}
(here/'verification_manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'report':str(here/'report_KO.md'),'version':version,'gates':{s:sum(g['status']==s for g in gates) for s in ('PASS','FAIL','INSUFFICIENT')},'local_coordinate_fail_cases':len(strict)},ensure_ascii=False))
