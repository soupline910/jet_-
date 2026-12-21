"""Assemble independent findings/report from completed, retained audit receipts."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
from independent_math import digest

HERE=Path(__file__).resolve().parent
BASE=HERE.parent


def read(rel):return json.loads((HERE/rel).read_text())


def main():
    cat=read('raw/catalog_source_audit_r1.json')
    hw=read('raw/hardware_lineage_audit_r3.json')
    tank=read('raw/tank_campaign_audit.json')
    coupled=read('raw/coupled_campaign_audit.json')
    supp=read('raw/supplement_audit_r1.json')
    target=read('raw/targeted_supply_audit.json')
    lineage=read('raw/run_lineage_audit_r5.json')
    counter=read('raw/demand_counterexample_r1.json')
    counts={'conditions':len(tank['raw_cases']),
            't0_only':sum(r['finite_samples']==1 for r in tank['raw_cases']),
            'advanced':sum(r['finite_samples']>1 for r in tank['raw_cases']),
            'reached600':sum(r['last_t_s']==600 for r in tank['raw_cases']),
            'stopped_prefix':sum(r['finite_samples']>1 and r['last_t_s']<600 for r in tank['raw_cases']),
            'finite_states':sum(r['finite_samples'] for r in tank['raw_cases']),
            'alternate_common_states':sum(r['common_samples'] for r in tank['alternate_cases'])}
    maxT=max(r['temperature_difference_K'] for r in tank['alternate_cases'])
    maxP=max(r['pressure_relative_difference'] for r in tank['alternate_cases'])
    maxML=max(r['liquid_mass_difference_over_initial'] for r in tank['alternate_cases'])
    maxevent=max(r['difference_s'] for c in tank['alternate_cases'] for r in c['pressure_crossings'] if r['compared'])
    kit=coupled['kit_coverage_audit']
    audit_pass=(cat['source_transcription_pass'] and cat['mach_formula_pass'] and hw['pass'] and
                tank['pass'] and coupled['numerical_audit_pass'] and supp['pass'] and target['pass'] and lineage['pass'])
    findings=[
      {'id':'C9-I01','severity':'major','issue':'B20 constant and empirical interpolation models fail predeclared own-SKU heldout limits',
       'status':'FAIL_RETAINED_CANDIDATE_EXCLUDED','evidence':'raw/catalog_source_audit_r1.json',
       'disposition':'Constant max10.5729041%>10%; interpolation7.0471976%>5%. B20 excluded from kit. No physical part defect inferred.'},
      {'id':'C9-I02','severity':'critical','issue':'Actual C7 engine optimum is not identifiable from absent demand/backpressure/thermal measurements',
       'status':'KNOWN_SCOPE_LIMIT','evidence':'raw/demand_counterexample_r1.json',
       'disposition':'Same declared minimum-pressure objective selects B28 at0.25g/s and B55 at1.2g/s. Exact cold candidate selection remains possible; actual engine optimum remains unknown.'},
      {'id':'C9-I03','severity':'major','issue':'Regulator nominal capacity is not a guaranteed flat output pressure-flow curve',
       'status':'MISSING_PHYSICAL_INPUT','evidence':'raw/hardware_lineage_audit_r3.json',
       'disposition':'All droop/K/Cd scenarios retain assumed labels; exact loaded gas curve and delivery capacity remain unqualified.'},
      {'id':'C9-I04','severity':'major','issue':'Actual600s vapor delivery requires actual cylinder/fill/UA/composition qualification',
       'status':'MISSING_INPUT_NOT_NUMERICAL_FAILURE','evidence':'raw/tank_campaign_audit.json',
       'disposition':'Assumed source trajectories and exact-root comparisons can pass or fail conditionally; no actual cylinder or mission certificate.'},
      {'id':'C9-I05','severity':'major','issue':'Restrictor role, thermal/fuel approval and full connection chain are incomplete',
       'status':'HOT_AND_PHYSICAL_ASSEMBLY_RELEASE_BLOCKED','evidence':'raw/hardware_lineage_audit_r3.json',
       'disposition':'TypeB is a cold catalogue restrictor. LH/BSP/NPT/seat/seal adapters, separate hot injector, protection and full cost remain open.'},
      {'id':'C9-I06','severity':'major','issue':'Rigid two-phase vessel energy and finite gas storage require vapor enthalpy without doubled latent heat',
       'status':'RESOLVED_NUMERICAL_AUDIT_PASS','evidence':'raw/tank_campaign_audit.json',
       'disposition':'All saved raw ledgers independently reintegrated;4 direct-HEOS implicit(U,m) examples agree, including a saved two-phase-to-gas transition.'},
      {'id':'C9-I07','severity':'major','issue':'Pressure stations, choking and independent coupled-line root must agree',
       'status':'RESOLVED_NUMERICAL_AUDIT_PASS','evidence':'raw/coupled_campaign_audit.json',
       'disposition':'S1/S2 static and S20/T20 stagnation distinctions reconstructed for193 traces;3 simultaneous(m,p2) scalar solves agree. Gauge and manufacturer pressure-role uncertainty remains separate.'},
      {'id':'C9-I08','severity':'minor','issue':'Frozen inputs, approved code revisions and saved source hashes require exact lineage',
       'status':'RESOLVED_EFFECTIVE_FREEZE_AND_HISTORY_VERIFIED','evidence':'raw/run_lineage_audit_r5.json',
       'disposition':'13 effective frozen files, preserved original pilot code,8 manifests and C7/C8baseline5 files checked. Older inspector receipts and code retained.'},
      {'id':'C9-I09','severity':'minor','issue':'Hardware page extractor truncated repeated title sections, leaving source locators without their evidence',
       'status':'RESOLVED_SOURCE_ARCHIVE_CORRECTION','evidence':'../02_supply_hardware/source_correction_record.json',
       'disposition':'Raw responses unchanged. Six page extracts corrected and old byte versions/hashes retained;17source/83artifact audit passed.'},
      {'id':'C9-I10','severity':'minor','issue':'Independent supplement auditR0 could not serialize numpy.bool_ diagnostics',
       'status':'FAILED_R0_PRESERVED_R1_PASS','evidence':'SUPPLEMENT_AUDIT_R1_CORRECTION.json',
       'disposition':'Only NumPy scalar JSON normalization changed. Original failed code/log/exit1 retained; equations, inputs, predicates and gates unchanged.'},
      {'id':'C9-I11','severity':'major','issue':'HEOS mixture PhaseSI enum conflicts with low density and dew-side state',
       'status':'CONFLICT_PRESERVED_DOMAIN_DIAGNOSTIC_PASS','evidence':'raw/supplement_audit_r1.json',
       'disposition':'Direct EOS-path samples remain below dew; enum remains liquid in raw output. Same EOS does not validate actual mixture or a real-gas nozzle.'},
      {'id':'C9-I12','severity':'minor','issue':'R-01 report transformed positive thermal-capacity inequality looked like a negative physical heat capacity',
       'status':'RESOLVED_PRESENTATION_ONLY','evidence':'../03_supply_limits/REPORT_CORRECTION_R01.json',
       'disposition':'Underlying minimum heat capacity is +3109.77505498J/K. Report now shows positive>0. No numerical code, input, gate or raw result changed.'},
      {'id':'C9-I13','severity':'minor','issue':'Tank-audit wrapper transport disconnected while the child completed',
       'status':'RUN_COMPLETED_RESOURCE_TELEMETRY_GAP_RETAINED','evidence':'../07_release/jobs/INDEPENDENT_TANK_AUDIT_R0/receipt.json',
       'disposition':'Saved raw/stdout and kernel waitstatus0 observed.114.21s is conservative start-to-zombie wall upper bound; peak RSS/cgroup memory unknown and not invented.'},
      {'id':'C9-I14','severity':'major','issue':'Declared0.15–1.5g/s characterization envelope is not covered',
       'status':'FAIL_RETAINED_SEPARATE_PARTIAL_UNION_MINIMUM_VERIFIED','evidence':'raw/coupled_campaign_audit.json',
       'disposition':'Original lower/upper gaps retained. Fifteen admissible subsets show B28+B39+B55 uniquely preserves attainable union with3SKUs.72 sampled scenario combinations per SKU are not a continuum uncertainty proof or actual C7 demand.'},
      {'id':'C9-I15','severity':'major','issue':'Manufacturer pd is unresolved between nominal setting and loaded output pressure',
       'status':'MISSING_MANUFACTURER_PRESSURE_ROLE_INPUT','evidence':'../02_supply_hardware/pressure_handoff.json',
       'disposition':'A larger droop-compensated setting plus1.5bar does not prove actual hardware failure if manual pd means loaded output. Headroom-based conclusions retain interpretation labels. Targeted0%droop examples have identical setting/loaded definitions.'},
      {'id':'C9-I16','severity':'minor','issue':'Independent metadata checkers required assumption-field and separately frozen targeted-run schema corrections',
       'status':'CHECKER_CORRECTIONS_AND_FAILED_RECEIPTS_PRESERVED','evidence':'history/',
       'disposition':'Hardwarer0 searched an English substring inside a valid assumption explanation; lineager1 treated new targeted run as original campaign. A later local BOM variable shadowed the preserved-code list before report serialization and was renamed; failed code/trace retained. Corrected checker labels/schema/names only; no primary hash/arithmetic or acceptance threshold changed.'},
      {'id':'C9-I17','severity':'minor','issue':'Current BOM wording changed after the hose run recorded its hardware handoff hash',
       'status':'RESOLVED_EXACT_HASH_RECONSTRUCTION_AND_DOCUMENTATION_DELTA',
       'evidence':'../02_supply_hardware/bom_I08_wording_delta_record.json',
       'disposition':'Execution handoff reconstructed by reversing only I08 to_part/reason; exact original SHA256 verified. Whole hose object and all other BOM fields unchanged. Historical file is explicitly posthoc reconstruction, not a claimed contemporaneous snapshot. Original mismatch receipt retained.'}
    ]
    now=datetime.now(timezone.utc).isoformat()
    (HERE/'findings.json').write_text(json.dumps({'schema':'c9-independent-findings-v2','created_utc':now,'findings':findings},ensure_ascii=False,indent=2)+'\n')
    verification={'schema':'c9-independent-final-verdict-v1','created_utc':now,
      'numerical_and_raw_ledger_audits_pass':audit_pass,
      'original_B20_constant_model_gate':'FAIL','original_B20_interpolation_model_gate':'FAIL',
      'original_arbitrary_0p15_to1p5_envelope_gate':'FAIL',
      'separate_sampled_scenario_partial_union_minimum_SKU_count':3,
      'separate_sampled_scenario_partial_union_minimum_SKUs':['B-28-SS','B-39-SS','B-55-SS'],
      'actual_C7_optimum':'NOT_IDENTIFIED','actual_600s_supply':'MISSING_INPUT',
      'hot_or_complete_physical_assembly_release':False,'budget_500000KRW':'UNRESOLVED',
      'tank_scope_counts':counts,'actual_physical_tests_run':False,
      'shared_EOS_limitation':'Algorithm and bookkeeping independent; HEOS/source data shared',
      'failed_runs_or_thresholds_erased':False,
      'evidence':{name:digest(HERE/name) for name in ['raw/catalog_source_audit_r1.json','raw/hardware_lineage_audit_r3.json','raw/tank_campaign_audit.json','raw/coupled_campaign_audit.json','raw/supplement_audit_r1.json','raw/targeted_supply_audit.json','raw/run_lineage_audit_r5.json']}}
    (HERE/'verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2)+'\n')
    cat_table='\n'.join(f"| {r['sku']} | {100*r['max_abs_holdout_relative_error']:.5f}% | {100*r['linear_CdA_max_error']:.5f}% | {'FAIL·제외' if not r['linear_CdA_independent_5pct_gate_pass'] else 'PASS'} |" for r in cat['independent_reference_singlefit'])
    report=f'''# C9 독립 검산 보고서

**구현·원시 장부의 독립 수치 검산은 통과했다. B20 곡선 모형과 원래0.15–1.5g/s 시험 범위의 피복 실패는 유지한다.** 별도 탐색 지표인 현재 허용 구간을 유지하는 최소 교체 세트는 **B-28-SS/B-39-SS/B-55-SS 세 종**이다. 실제 C7의 단일 최적 구경·공급압·열간 인젝터, 실제600초 공급과 완성 예산은 확인되지 않았다.

## 독립성·사전 기준

[사전 검토](PRE_RUN_REVIEW_KO.md)와 [기준](gates.json)은 결과에 맞춰 완화하지 않았다. 주 계산 함수를 import/호출/복사하지 않았다. 별도 노즐은 출구 Mach→밀도×속도로, 결합 공급계는 주 이분법/Picard 대신 두 미지수 `(질량유량,팁 앞 정압)`의 동시 최소제곱으로 풀었다. 용기는 주 PCHIP 물성/온도 ODE/RK4 대신 직접 HEOS 상태와 암시적 `(m,U)` 수지로 계산했다.

원 공기표와 선언한 R/γ/μ, 동일 CoolProp7.2.0 HEOS는 공유한다. 따라서 알고리즘·장부 독립 검산이며 EOS·연료 로트·실물 유량·고온 내구의 독립 검증은 아니다. 교환형 세트는 각 제품의 가스 교정과 설정압 조정이 가능한 **72개 선언 시나리오 표본**에서의 구간 교집합이다. 연속 불확실성 전체나 하나의 고정 압력에서 같은 유량을 보장하지 않는다.

## 카탈로그 실패를 유지한 선정

[출처/공기표 검산](raw/catalog_source_audit_r1.json)은 보존 원문70개 값과 원장 해시를 확인했다. 각 구경은 자기 공기표로만 보정했다.50psig 한 점 상수CdA는 다른13점, 미리 정한8점 선형CdA는 나머지6점을 보류했다.

| SKU | 상수CdA 보류 최대오차·기준10% | 보간 보류 최대오차·기준5% | 보간 판정 |
|---|---:|---:|---|
{cat_table}

B20는 원자료를 지우거나 한도를 늘려 통과시키지 않았다. 이 결과는 그 부품 자체의 불량 판정도 아니다. 다른 네 품목의15개 허용 부분집합을 [독립 열거](raw/coupled_campaign_audit.json)했을 때 원 범위의 누락은0.15–0.16025454 및1.36941437–1.5g/s다. 원 범위는 **FAIL**이며 최소 피복 개수도 없다.

별도 탐색 결과로 현재 허용 합집합0.16025454–1.36941437g/s를 모두 유지하려면 B28/B39/B55가 유일한 최소3종이다. B28는 낮은 끝, B55는 높은 끝을 담당하고 둘 사이0.36908148–0.63276696g/s 간극을 B39가 잇는다. B47은 유효 공기 보간 모델이나 이 합집합을 늘리지 않아 기본 세트에서 빠진다. 이 선택은 현재 조사 집합/표본 안의 최소 개수이지 모든 제품·비용·실제 엔진에 대한 전역 최적값이 아니다.

## 미측정 엔진 수요가 바꾸는 답

[별도 반례](raw/demand_counterexample_r1.json)는 순수프로판20°C,후압1.01325bar_abs,ID6mm/1m/K5,droop0에서 같은 최저 설정압 목표를 적용했다. 수요0.25g/s에는B28(0.7112mm)/1.531539bar(g),1.2g/s에는B55(1.397mm)/2.191919bar(g)를 고른다. 후자의B47 대안은3.417417bar(g)가 필요하다. 두 수요 예제의 선정 모델은 모두5% 공기 보간 기준을 통과했다.

C7 실제 수요·후압·혼합·열 조건이 없으므로 어느 예제가 실제 엔진에 맞는지 결정할 수 없다. 임의 수요에 확률분포나 가중 점수를 주어 단일 최적 설정으로 꾸미지 않았다. 공기50psig는 보정 참조점이며 실제 운전 설정이 아니다.

## 결합 유동·압력 검산

[결합 감사](raw/coupled_campaign_audit.json)는 **{coupled['traces_count']}개 raw 이력/{coupled['states_count']:,}개 위상 상태**를 읽었다. B20의 수학 이력도 검산하되 그 모형을 세트에 다시 포함하지 않는다. S1/S2 정압과 S20/T20 정체값을 재구성하고, 임계 압력비/초크·정방향 영역·배관 운동량 잔차를 검사했다.

| 항목 | 관측 최대값 | 사전 기준 |
|---|---:|---:|
| 별도 Mach 유량 상대차 | {coupled['max_nozzle_relative_error']:.6g} | 1e−7 |
| 배관 정규화 잔차 | {coupled['max_line_normalized_residual']:.6g} | 1e−8 |
| 별도 동시 해3scalar의 주요 상대차 | {max(max(x['errors'].values()) for x in coupled['alternate_scalar_checks']):.6g} | 0.001 |

위상800→1600 재적분과 출구 정체압 보정을 확인했다. 이 이력은 지정 후압의 준정상 지도다. 고주파 배관 음향·관성/조압기 응답·챔버와의 되먹임·실제 엔진 파형은 푼 것이 아니다.

[보충 감사](raw/supplement_audit_r1.json)는190개 파일 해시와 각4위상×9온도 경로, 총6840개 별도 HEOS 경로점을 확인했다. 최대p/dew는{supp['independent_max_path_pressure_over_dew']:.8f}<1이다. 주 보충 계산은 모든1600위상의17개 압력비 지점이고 최대0.94144999다. 독립 표본이 모든 주 위상점을 별도 EOS로 재검증한 것은 아니다. 원 `PhaseSI='liquid'`와 저밀도/기상측dew 충돌도 [3scalar 원시 진단](raw/mixture_phase_scalar_diagnostic_r1.json)에 보존했다.

GOK0450200의ID6.3mm/1.5m 치수 보충192행과 세 독립 공급 해도 확인했다. 비초크/초크가 섞인64위상 평균의 목표 유량 상대차는{max(x['target_relative_difference'] for x in supp['hose_alternate_cases']):.6g}다.192개는 실제 조립품 시험이 아니며 K/조도/연료Cd/droop는 여전히 가정이다.

## 유한 용기·600초의 구별

[용기 감사](raw/tank_campaign_audit.json)는 {counts['conditions']}조건 중 **t0만 남은{counts['t0_only']}조건**, 시간 전진{counts['advanced']}조건,600초 도달{counts['reached600']}조건,600초 전 정지{counts['stopped_prefix']}조건을 구별한다. 총{counts['finite_states']:,}개 유효 저장 상태의 질량·유출 증기 엔탈피·열유입을 별도 Simpson 적분했다.864개의 완성600초 궤적을 검산했다고 표현하지 않는다.

강체 용기는 `dm/dt=−q`, `dU/dt=UA(Ta−T)−q·h_v`로 닫는다. 저장 액체/증기/벽의 내부에너지에 이미 포함된 기화 잠열을 다시 빼지 않고, 고정 체적에 별도p·dV항도 넣지 않는다. 에너지는 큰 절대U가 아닌 ΔU/유출h/열유입 규모로 정규화했다.

| 독립 확인 | 관측 최대값 | 기준 |
|---|---:|---:|
| 전 raw 질량 수지 | {tank['raw_mass_max_error_kg']:.6g}kg | 1e−9kg |
| 전 raw 동적 에너지 잔차 | {tank['raw_energy_max_absolute_relative_residual']:.6g} | 0.001 |
| 직접HEOS 암시적 해4점 ΔT | {maxT:.6g}K | 0.2K |
| 직접HEOS 암시적 해4점 Δp/p | {maxP:.6g} | 0.01 |
| 직접HEOS 암시적 해4점 Δml/m0 | {maxML:.6g} | 0.002 |
| 압력 교차시간 차 | {maxevent:.6g}s | 2s |

별도 네 해와의 공통 비교는{counts['alternate_common_states']:,}상태이며 종점은600/123/600/385초다. 마지막 경우는 저장2상→기상 전환을 포함한다. 참조해가 공급 실패 뒤까지 같은 요구를 계속 적용한 구간은 실제 전달 유량으로 세지 않는다.

1728개 노즐/공급 교차표는 원 용기 유량 한계의 인접 압력 노드로만 보수적 상하한을 재구성했다. 그 구간에 걸리면 **UNRESOLVED**로 남겼다. 이를 임의 보간하여 통과시키지 않았다. 이후 별도 동결된 [정확압력 감사](raw/targeted_supply_audit.json)는 같은q1.2g/s/12L/충전.5/20°C/UA5 한 물리 궤적을 확인했다. 저장 두 열은 동일하며 네 개는 압력 문턱 수다. GOK호스/K5/droop0 조건에서 B47는393.09465초에 요구 용기압 아래로 내려가고, B55는600초에4.8802188bar_abs로 요구4.7051959bar_abs보다0.1750229bar 높다. 이는 가정 사례의 조건부 차이이며 실제 용기·600초 임무 인증이 아니다. 연료선 온도20°C는 냉각 용기와 별도로 고정한 가정이라 완전 열결합 해석도 아니다.

## 출처·수정 이력·운전 한계

[기기/계보 감사](raw/hardware_lineage_audit_r3.json)는17개 저장 출처/83개 기기 산출물과 C7/C8기준5개 파일을 확인했다. 원 PDF/HTML바이트를 새로 확보한 감사가 아닌 저장 추출문/도구 응답의 계보 확인이다. [실행 계보](raw/run_lineage_audit_r5.json)는13개 유효 동결 파일·원 파일럿 코드와8개 실행 manifest를 확인했다.

H03/H12 등6페이지의 중복 제목 분리 누락은 원 응답과 구 바이트를 보존해 수정했다. [R-01](../03_supply_limits/REPORT_CORRECTION_R01.json)은 최소 열용량의 부호 변환 표기를 물리량+3109.77505498J/K>0로 고친 보고 표현 수정이다. 수치 실패나 허용오차 변경이 아니다. 독립 보충R0는np.bool_ JSON직렬화로exit1이었다. 원 코드/로그를 보존하고 [직렬화만 수정](SUPPLEMENT_AUDIT_R1_CORRECTION.json)한 R1을 실제 재실행하여 통과했다. 독립 메타데이터 검사기의 assumption필드/새 targeted실행 schema 보강과 지역변수 이름 충돌 수정 이력도 `history/`에 있다.

호스 실행 후 BOM의 I08 두 설명문이 C7캡 보존을 더 명확히 하면서 handoff해시가 바뀐 것도 검출했다. [변경 기록](../02_supply_hardware/bom_I08_wording_delta_record.json)은 그 두 문자열만 역패치한 바이트가 실행 당시 SHA256과 정확히 일치함을 보인다. 호스 전체 객체와 나머지 BOM값은 동일하다. 이 구 파일은 사후 정확 해시 복원이며 당시 저장한 원본이라고 주장하지 않는다. 원 해시 불일치 영수증과 수정 이력은 보존했다.

용기 raw 감사 중 도구 전송이 끊겼으나 자식 실행은 완료되었다. [복구 영수증](../07_release/jobs/INDEPENDENT_TANK_AUDIT_R0/receipt.json)은 보존 raw/stdout·커널 waitstatus0과114.21초의 보수적 시간 상한을 기록한다. 최고RSS/전체cgroup최고치는 알 수 없어 null로 남겼다. 수치 검산과 자원 측정 누락을 구별한다.

조압기 명목12kg/h는 평탄한 공급곡선이 아니다.0.5–4bar의 게이지 해석과 제조사`pd`가 명목 설정인지 부하 출력인지도 확정되지 않았다. 특히 droop보상 설정압에1.5bar를 더한 문턱에서의 실패는`pd`가 실제 부하 출력일 때의 하드웨어 실패 증명이 아니다. 위 정확압력 예제는droop0이므로 두 해석이 같은 사례다.

일반 TypeB 제한기는 열간 인젝터·역류방지·화염방지·안전 차단 제품이 아니다. GOK의LH,밸브G,B형NPT와 용기 밸브 사이 나사/시트/실/어댑터가 닫히지 않았고 별도 열간 부품/실측 연료 교정이 없다. 미견적 완성 비용을0원으로 두지 않았으며50만원 달성도 미확정이다.

## 최종 범위 판정

| 범위 | 독립 판정 |
|---|---|
| 선언된 압축성 유동/용기 수치 구현과 저장 장부 | PASS; 위 실행·표본 범위 한정 |
| B20의 상수10%/보간5% 곡선 주장 | FAIL 유지, 세트에서 제외 |
| 원0.15–1.5g/s 임의 시험 범위 전체 피복 | FAIL 유지 |
| 현재 허용 표본 구간을 유지하는 최소 조사 세트 | B28/B39/B55의3종, 조건부 |
| 실제 C7 단일 구경·공급압·열간 SKU의 전역 최적성 | 미식별 |
| 실제 용기/조압기600초·자율 연소·추력·열간 내구 | MISSING_INPUT/미검증 |
| 완성 기능계/50만원/실제 구매 | 조립·비용 미확정, 구매 없음 |

발견 ID·중요도·근거·처리는 [원장](findings.json), 기계 판정은 [verification.json](verification.json)에 있다. 원 자료·실패·수정이력을 보존했으며 C7 냉간 캡/서비스 스텁을 실제 분사기로 바꾸지 않았다.
'''
    (HERE/'REPORT_KO.md').write_text(report)
    files=[]
    for path in sorted(HERE.rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts and path.name!='artifact_manifest.json':
            files.append({'path':str(path.relative_to(HERE)),'bytes':path.stat().st_size,'sha256':digest(path)})
    (HERE/'artifact_manifest.json').write_text(json.dumps({'created_utc':now,'files':files},ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'report':str(HERE/'REPORT_KO.md'),'numerical_audits_pass':audit_pass,
                      'original_B20_and_envelope_failures_retained':True,'files':len(files),'tank_counts':counts}))


if __name__=='__main__':main()
