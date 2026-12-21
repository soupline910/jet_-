#!/usr/bin/env python3
import json
from pathlib import Path
import hashlib

BASE=Path(__file__).resolve().parent;ROOT=BASE.parents[3]
result=BASE/'coupon_attempts/syntax_nset_wrap/independent_coupon_results.json'
d=json.loads(result.read_text());m=json.loads((BASE/'coupon_manifest_syntax_nset_wrap.json').read_text())
lines=['# C6 독립 native 열전도·열팽창 coupon 검증','',
    '**실제 엔진 FE가 아닌 합성 검증 문제6건**을 CalculiX2.20에서 실행했다. n4/8/16의 C3D8 요소로 정상1D 열전도와 자유 균일 열팽창을 검증했고, 별도 `.dat` parser/해석식 비교의6건 모두 PASS다. actual metal/재료 로트·응력 기준온도·지지/접촉·열하중 누락은 그대로 MISSING_INPUT이다.','',
    '합성 막대는L=0.1m, 단면1×1mm², k=30W/mK, E=200GPa, ν=0.3, 상수α=12e−6/K다. 전도 양단300/400K, 열팽창 stress-free reference293.15K와 균일393.15K를 썼다. 이 상수들은 검증 coupon에만 속하며 엔진에 배정하지 않았다. 상수α는 여기서 tangent/secant가 같고 실제 온도별 α(T)를 대신하지 않는다.','',
    '전도의 정확해는T=300+100x/0.1, qx=−30000W/m²와 전체 전도열0.03W다. 자유 열팽창은u=α100[x,y,z], 끝단ux=0.00012m, 응력0이다. x0의ux, y0의uy, z0의uz만 구속한 대칭 조건이 이 정확한 free expansion과 양립한다. 가스 온도를 금속 온도로 대입한 해석이 아니다.','',
    '| case | native execution | independent numerical | 실제 검사 |','|---|---|---|---|']
for c in d['cases']:
    q=c['checks']
    detail=(f"T오차+출력한계 {q['temperature_error_plus_print_rounding_K']:.3g}K, flux상대 {q['heat_flux_error_plus_print_rounding_relative']:.3g}" if 'temperature_rows' in q else
        f"u오차+출력한계/ref {q['displacement_error_plus_print_rounding_over_end_displacement']:.3g}, stress/EαΔT {q['stress_error_plus_print_rounding_over_E_alpha_DT']:.3g}")
    lines.append(f"| {c['id']} | {c['execution']} | {c['numerical']} | {detail} |")
lines += ['',
    '사전 gate는 T절대1e−4K, q상대1e−5, u의 끝단 정확변위 대비1e−5, stress/(EαΔT)1e−6이다. 각 `.dat` 비영값은 마지막 출력 digit의1/2 간격을 보수적으로 더했다. 정규화 scientific 출력0은 모든 작은 비영값의0.5e−6 절대 오차로 취급하지 않는다. 작은 계산 잔차나 일치한 출력 digit을 machine precision의 solver 정확도로 주장하지 않는다.','',
    '선형 정확장이 요소에서 표현되는 patch test이므로 observed order나 GCI를 계산하지 않았다. 명시적 mesh connectivity·좌표와 양의 analytic Jacobian은 계약에 남겼지만 native element Jacobian 출력 검산, 실제 엔진 shell offset/contact/tie/clamp, 압력 방향 및 fluid→FE force/moment/work mapping, beam/modal·회전체·비선형 contact·수명은 검증하지 않았다.','',
    '실패 이력을 보존했다. 첫 시도는 libspooles 검색경로 누락(exit127)으로 solver에 진입하지 못했다. 두 번째는 native parser가 NSET 한 줄16entry 제한을 검출했다. 세 번째는 NSET의 줄바꿈만 바꾸었고 좌표·연결·재료·BC·해석해·gate가 동일함을 [input_syntax_correction.json](input_syntax_correction.json)으로 확인했다. 기존 bad deck와 로그를 덮어쓰지 않았다.','',
    '```bash',
    '# Native 실행은 총괄 queue/resource admission 후 별도 attempt에서만 한다.',
    'python Turbojet/C6_Verification/geometry/structure/run_thermal_coupons.py \\',
    '  --ccx /workspace/work/turbojet_c3/03_structure/tools/root/usr/bin/ccx \\',
    '  --library-path /workspace/work/turbojet_c3/03_structure/tools/root/usr/lib/x86_64-linux-gnu \\',
    '  --manifest Turbojet/C6_Verification/geometry/structure/coupon_manifest_syntax_nset_wrap.json \\',
    '  --attempt NEW_EMPTY_ATTEMPT',
    'python Turbojet/C6_Verification/geometry/structure/check_thermal_coupons.py \\',
    '  --manifest Turbojet/C6_Verification/geometry/structure/coupon_manifest_syntax_nset_wrap.json \\',
    '  --attempt syntax_nset_wrap',
    '```','',
    '[사전 수식/공차](coupon_manifest_syntax_nset_wrap.json) · [독립 raw 결과 검산](coupon_attempts/syntax_nset_wrap/independent_coupon_results.json) · [실제 명령/바이너리 해시](coupon_attempts/syntax_nset_wrap/native_coupon_execution.json). 총괄의 actual admission/peak/log는 `Shared/C6_Verification/resource_pilot/jobs/C6_STRUCT_THERMAL_SYNTAX_FIX.json`에 있다. 별도 V&V 에이전트 검산과 Astra 검토는 총괄의 연결 기록을 따른다.']
(BASE/'REPORT_KO.md').write_text('\n'.join(lines)+'\n')
print(d['numerical'],len(d['cases']))
