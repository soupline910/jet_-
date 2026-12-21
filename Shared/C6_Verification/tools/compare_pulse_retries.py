#!/usr/bin/env python3
"""Index actual fixed-window retry energy values without fitting/retuning."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[3];OUT=ROOT/'Shared/C6_Verification'
rows=[]
for e in ['Valveless','Valved']:
    for label in ['exact_coarse','dt_half','outer8']:
        p=ROOT/e/'C6_Verification/postprocess'/label/'coarse_raw_replay_summary.json'
        if not p.exists():continue
        d=json.loads(p.read_text())
        old=d['historical_G_relative_initial_Ea'];new=d['source_EEqn_h_form_G_relative_initial_Ea']
        rows.append(dict(engine=e,variant=label,physical_window_s=d['window_s'],saved_times=d['saved_times'],
            initial_quadratic_acoustic_energy_J=d['initial_Ea_J'],
            historical_residual_J=d['historical_G_residual_J'],source_h_residual_J=d['source_EEqn_h_form_G_residual_J'],
            historical_relative=old,source_h_relative=new,
            historical_acoustic_gate='PASS' if abs(old)<=.01 else 'FAIL',
            source_h_acoustic_gate='PASS' if abs(new)<=.01 else 'FAIL',
            source=str(p.relative_to(ROOT)),source_sha256=hashlib.file_digest(p.open('rb'),'sha256').hexdigest(),
            model_applicability='CONDITIONAL',experimental_validation='NOT_AVAILABLE'))
obj=dict(scope='Original straightened fixed-boundary cold wedge, identical20ms physical window; one numerical change per variant. No phase/amplitude fit.',
    threshold=.01,threshold_origin='Unchanged historical acoustic-scale1% gate; equation-specific h source variant separately disclosed.',
    baseline_unchanged=True,rows=rows,
    claim_limit='Per-case acoustic-scale conservation only; does not establish spatial/time/iteration asymptotic convergence, stage flux closure, actual3D or hot engine validation.')
(OUT/'pulse_retry_comparison.json').write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
lines=['실제로 실행한20ms 냉간 직선화 wedge의 결과다. 물리·격자·초기 외란·경계를 유지했고, dt_half는 시간 간격만 절반으로, outer8은 외부 반복만4→8로 바꿨다. 기존 historical 결과는 수정하지 않았다.','',
 '| 엔진 | 변경 | 역사적 장부 오차/A₀ | source-h 장부 오차/A₀ | 음향1% 기준(두 장부) |',
 '|---|---|---:|---:|---|']
for r in rows:
    lines.append(f"| {r['engine']} | {r['variant']} | {100*r['historical_relative']:.6f}% | {100*r['source_h_relative']:.6f}% | {r['historical_acoustic_gate']} / {r['source_h_acoustic_gate']} |")
lines+=['','분모 A₀는 초기 양의 이차 음향 에너지이며, numerator와 joule 단위 값/원시 요약 hash는 [pulse_retry_comparison.json](pulse_retry_comparison.json)에 있다. source-h는 실제 설치 방정식에 맞춘 별도 장부다. 두 정의의 값을 하나로 대체하지 않는다.','',
 '외부 반복에 대한 민감도는 압력–속도–열역학 결합 반복의 영향을 지지한다. 이것만으로 오차의 유일한 원인을 확정하거나 실제 face/substep 보존을 증명하지 않는다. 새 coarse 사례의 통과는 기존 다른 격자 FAIL을 바꾸지 않으며, 세 격자·시간·반복·경계 수렴/GCI가 성립했다는 결론도 아니다. 실제 유로/외부 방사/리드/연소는 제외된 조건부 모델이다.','',
 '[Valveless 독립 검산](../../Valveless/C6_Verification/independent_checks/REPORT_KO.md) · [Valved 독립 검산](../../Valved/C6_Verification/independent_checks/REPORT_KO.md)']
(OUT/'PULSE_RETRY_COMPARISON_KO.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({'cases':len(rows),'rows':[(r['engine'],r['variant'],r['source_h_relative']) for r in rows]}))
