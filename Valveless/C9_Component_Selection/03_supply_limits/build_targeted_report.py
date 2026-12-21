#!/usr/bin/env python3
"""Postprocess completed exact-root supply results, without running an ODE."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

HERE=Path(__file__).resolve().parent
OUT=HERE/"results/targeted_r0"


def main():
    with (OUT/"outcomes_dt0p5.csv").open() as f:
        rows=list(csv.DictReader(f))
    inp=json.loads((OUT/"inputs_frozen.json").read_text())
    checks=json.loads((OUT/"checks.json").read_text())
    manifest=json.loads((OUT/"run_manifest.json").read_text())
    raw=np.load(OUT/"raw_dt0p5.npz",allow_pickle=False)
    identical={k:bool(np.array_equal(raw[k][:,0],raw[k][:,1],equal_nan=True)) for k in
               ("T_K","p_Pa","m_kg","ml_kg","mv_kg","U_J","Qin_J","Hout_J")}
    assert all(identical.values())
    generic=[r for r in rows if r["group_id"].startswith("generic")]
    named=[r for r in rows if r["group_id"].startswith("GOK")]
    B47=next(r for r in named if r["sku"]=="B-47-SS")
    B55=next(r for r in named if r["sku"]=="B-55-SS")
    tab="| 배관 | SKU / 구경mm | 출구bar_g 가정 | 용기최소bar_abs | 최초 경계교차초 | 600초 압력여유bar | 조건부 판정 |\n|---|---|---|---|---|---|---|\n"
    for label,rr in [("일반6mm/1m/K5",generic),("GOK0450200 6.3mm/1.5m/K5가정",named)]:
        for r in rr:
            ct=f"{float(r['first_pressure_crossing_s']):.6f}" if r['first_pressure_crossing_s'] else "600초 이내 없음"
            verdict="통과" if r["conditional_600s_source_pass"]=="True" else "실패"
            tab+=f"| {label} | {r['sku']} / {float(r['bore_mm']):.4f} | {float(r['outlet_setpoint_bar_g_assumed']):.6f} | {float(r['required_cylinder_bar_abs']):.6f} | {ct} | {float(r['P600_margin_bar']):+.6f} | {verdict} |\n"
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(9,4.7),dpi=160)
    t=raw["time_s"];p=raw["p_Pa"][:,0]/1e5
    p47=float(B47["required_cylinder_bar_abs"]);p55=float(B55["required_cylinder_bar_abs"])
    ax.fill_between(t,p55,p47,color="#f2f4f5",label="B55 headroom remains; B47 headroom lost")
    ax.plot(t,p,color="#1f77b4",lw=2.2,label="Commanded source withdrawal1.2g/s")
    ax.axhline(p47,color="#9c3575",ls="--",label=f"B47 named-hose required inlet {p47:.6f} bar abs")
    ax.axhline(p55,color="#218c4a",ls="--",label=f"B55 named-hose required inlet {p55:.6f} bar abs")
    ct=float(B47["first_pressure_crossing_s"])
    ax.plot(ct,p47,"o",color="#9c3575")
    ax.annotate(f"B47 crossing {ct:.3f}s",(ct,p47),xytext=(ct-150,p47+.6),arrowprops={"arrowstyle":"->","color":"#9c3575"})
    ax.annotate(f"600s: {float(B55['P600_bar_abs']):.6f} bar abs\nB55 margin +{float(B55['P600_margin_bar']):.6f} bar",(600,p[-1]),
                xytext=(385,6.6),arrowprops={"arrowstyle":"->","color":"#1f77b4"})
    ax.set(xlim=(0,620),ylim=(4.3,8.6),xlabel="Time, s",ylabel="Cylinder pressure, bar absolute",
           title="Conditional source headroom:12L, fill50%, initial/ambient20C, UA5W/K, Cwall4.8kJ/K")
    ax.grid(alpha=.25);ax.legend(fontsize=8,loc="upper right")
    fig.tight_layout()
    (HERE/"figures").mkdir(exist_ok=True)
    fig.savefig(HERE/"figures/targeted_exact_root_headroom.png")
    plt.close(fig)
    text=f'''# C9 정확 구경별 최소압과600초 공급 반례

**같은 가정 용기에서 같은1.2g/s 요구라도 큰 구경의 더 낮은 필요 압력이600초 가능 영역을 바꾼다.** 아래 조건에서는 B-47-SS가 약393초에 입구압 여유를 잃고 B-55-SS는600초까지 남는다. 이는 현재 가정 모형의 조건부 반례이며 실제 엔진 최적성이나 실제 부품의600초 보증은 아니다.

## 동결 입력과 정확 root

04의 순수 프로판·가스/배관20°C·당초 일반 배관 ID6mm/L1m/K5와, 후속 GOK0450200 ID6.3mm/L1.5m·K5 가정의 정확 root를 사용했다. 수요1.2g/s, 후압 진폭a0, droop0, 각 제품의 보정배수1이다. 각 구경 자체의 공기곡선에서 얻은04 결과이며 이전03 용량표의 압력 간 선형 보간은 사용하지 않았다.

같은03 공급 조건은12L, 초기 액체 체적50%, 초기/외기20°C, 가정 UA5W/K, 전 벽 참여와 cp500을 가정한 Cwall4800J/K다. 실제UA·벽 참여율은 미측정이다. GOK 출구를 게이지로 보는 부분은 제조사 원문 기준 확인 전의 가정이고, 용기 최소 절대압은 `출구Pa_g+101325+150000`이다.

초기 총 연료 **{float(B55['m0_kg']):.9f}kg≤표시5kg**로 명목 연료 질량 검사에 통과했다. 표시 이하인 것이 실제 충전·밸브·기상 취출 승인은 아니다.1.2g/s는 실제 엔진에서 측정한 요구가 아니라04 비교에 지정한 값이다.

## 실제 결과

{tab}

네 경계 모두 **동일한 지정 인출 조건의 압력 이력**에 대조했다. 실제 실행은 일반/명명 배관 그룹용 입력 열2개를 한 벡터 job에서 적분했다.8개 물리 상태/수지 배열의 두 열은 원소별 수치 정확 비교에서 모두 같았다. 이 중복 열을 서로 다른 물리 용기나 독립 검산으로 세지 않는다.

명명 호스의 B47 교차는 **{float(B47['first_pressure_crossing_s']):.6f}초**, B55는600초까지 교차하지 않았다.600초 말 공통 용기 압력은 **{float(B55['P600_bar_abs']):.9f}bar_abs**, 온도는 **{float(B55['T600_K']):.9f}K({float(B55['T600_K'])-273.15:.6f}°C)**다. B55 최소4.705195896bar_abs 대비 여유 **{float(B55['P600_margin_bar']):.9f}bar(약{float(B55['P600_margin_bar'])*100:.3f}kPa)**는 좁다. 실제UA·droop·조성·계량 오차에 대한 보증 여유로 해석하지 않는다.

![정확 최소압에 대한 동일 용기 이력의 조건부 반례](figures/targeted_exact_root_headroom.png)

B47 압력 경계 이후에도600초까지1.2g/s를 수학적으로 지정한 값은 **실패한 요구를 계속 적용한 진단 이력**이다. 실제 B47 설정에서 이 유량을 계속 공급한다는 뜻이 아니다.600초 말 연료 총 질량은 **{float(B55['m600_kg']):.9f}kg**, 액체 **{float(B55['ml600_kg']):.9f}kg**, 증기 **{float(B55['mv600_kg']):.9f}kg**이며 지정 인출량은0.72kg다. 연료 재고가 남아도 높은 필요 입구압을 유지할 수 없는 반례다.

## 질량·에너지·시간 강화

1/0.5초 적분을 비교했고 기존03의 질량·체적·동적 에너지·참조 이동·온도/압력/잔량·교차시간 한도를 그대로 사용했다. 원래864조건 캠페인과 코드/입력/기준 바이트는 변경하지 않았다. 추가 계산의 작성자 검사 **{checks['status']}({len(checks['tests'])}개)**다.

- 0.5초 해 질량 잔차 최대 {checks['metrics']['dt0p5']['mass_balance_absolute_kg_max']:.8g}kg, 동적 에너지 잔차 최대 {checks['metrics']['dt0p5']['dynamic_energy_closure_relative_max']:.8g}.
- 시간 강화 최대 온도 차 {checks['time_refinement']['T_max_K']:.8g}K, 압력 상대차 {checks['time_refinement']['p_relative_max']:.8g}, 경계 교차시간 차 {checks['time_refinement']['pressure_crossing_time_max_s']:.8g}초.
- 600초 외기 유입열 {float(B55['Qin600_J'])/1000:.9f}kJ, 증기 엔탈피 유출 {float(B55['Hout600_J'])/1000:.9f}kJ, 총 내부에너지 변화 {float(B55['deltaU600_J'])/1000:.9f}kJ. HEOS 내부에너지/엔탈피의 같은 참조 기준으로 `ΔU=Qin−Hout`를 검사했다.

작성자 실행 {manifest['wall_time_s']:.6f}초, 출력 약{manifest['output_bytes_before_manifest']/1024:.1f}KiB다. 프로세스 영수증은07_release/jobs/TARGETED_SUPPLY_R0를 따른다. 기존864개 이력과 별도4조건의 알고리즘 독립 검산PASS는 [주 공급 보고서](REPORT_KO.md)를 따른다. 이번 특정1.2g/s 추가 해를 그4조건에 포함시켜 세지 않는다.

## 적용 한계와 출처

04는20°C 가스/배관을 가정한다. 냉각되는 용기에서 감압·배관 열교환을 거쳐 실제 팁의 가스가20°C로 유지되는지는 이 추가 계산과 열적으로 결합하지 않았다. 실제 고정 설정의 유량 변화·조압 응답·혼합/화염·금속온도·추력은 미검증이다. 명명 호스의 K5도 접속 손실 가정이며 완성 조립체 유량 검증이 아니다. 따라서 B55를 현재 가정의 공급 여유 측면에서 우선할 근거는 생겼지만, “실제 최선 구경/안전 운전압 확정”으로 확대하지 않는다.

정확 원시 행과 해시는 [추가 동결 입력](results/targeted_r0/inputs_frozen.json)에 보존했다. 일반 배관 root는04/results_r0/minimum_pressure_nominal.csv528/696행, 명명 호스 root는04/hose_supplement_r0/named_hose_minimum_pressure.csv183/135행이다. 계산코드/입력의 근거 해시와 GOK 입구 여유 산술도 실행 전에 대조했다.

[추가 원시 판정표](results/targeted_r0/outcomes_dt0p5.csv), [검사 원자료](results/targeted_r0/checks.json), [동결 시작 기록](results/targeted_r0/started.json), [추가 사전 계획](TARGETED_PRE_RUN_KO.md)을 제공한다. 원래 모형과 비식별성/측정 계획은 [주 보고서](REPORT_KO.md) 및 [식별성·측정 계획](IDENTIFIABILITY_AND_MEASUREMENT_KO.md)을 따른다.
'''
    (HERE/"TARGETED_REPORT_KO.md").write_text(text)
    verify={"two_source_columns_identical":identical,"primary_code_frozen":hashlib.sha256((HERE/"run_supply_limits.py").read_bytes()).hexdigest()==inp["base_primary_code_sha256"],
            "target_code_frozen":hashlib.sha256((HERE/"run_targeted_supply.py").read_bytes()).hexdigest()==manifest["code_sha256"],
            "target_input_frozen":hashlib.sha256((HERE/"targeted_inputs_r0.json").read_bytes()).hexdigest()==manifest["inputs_sha256"],
            "target_gates_frozen":hashlib.sha256((HERE/"targeted_gates_r0.json").read_bytes()).hexdigest()==manifest["gates_sha256"],
            "target_author_tests_pass":checks["status"]=="PASS"}
    (HERE/"TARGETED_POSTPROCESS_VERIFICATION.json").write_text(json.dumps(verify,indent=2)+"\n")
    print(json.dumps({"report":str(HERE/"TARGETED_REPORT_KO.md"),"outcomes":len(rows),"physical_source_columns":2,"distinct_physical_source_trajectories":1,"frozen_bytes_preserved":all(v for k,v in verify.items() if isinstance(v,bool))}))


if __name__=="__main__":
    main()
