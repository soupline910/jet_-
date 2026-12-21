#!/usr/bin/env python3
"""Read completed source-model outputs; build report/figures without new solves."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def readcsv(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def csvwrite(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def table(headers, rows):
    return "| " + " | ".join(headers) + " |\n|" + "|".join(["---"]*len(headers)) + "|\n" + "\n".join("| " + " | ".join(map(str,r)) + " |" for r in rows)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--results",type=Path,required=True)
    a=ap.parse_args()
    root=a.results.resolve()
    cfg=json.loads((root/"inputs_frozen.json").read_text())
    checks=json.loads((root/"checks.json").read_text())
    refs=json.loads((root/"refinement_checks.json").read_text())
    manifest=json.loads((root/"run_manifest.json").read_text())
    summaries=readcsv(root/"summary_dt1.csv")
    caps=readcsv(root/"capacity_600s_refined.csv")
    thermal=readcsv(root/"thermal_requirements.csv")
    failure=json.loads((root/"failure_and_changed_input.json").read_text())
    derived=HERE/"derived"
    derived.mkdir(exist_ok=True)
    nominal={"V0071L":3.0,"V12L":5.0,"V24L":10.0}
    screened=[]
    m0map={}
    for r in summaries:
        m0=float(r["m0_kg"])
        m0map[(r["vessel_id"],float(r["liquid_volume_fraction"]),float(r["Tamb_K"])-273.15)]=m0
        screened.append({"case_id":r["case_id"],"initial_total_fuel_mass_kg":m0,
                         "retailer_nominal_LPG_label_kg":nominal[r["vessel_id"]],
                         "above_nominal_label_mass":m0>nominal[r["vessel_id"]],
                         "source_id":"H13", "interpretation":"screen only; even a mass below label does not qualify fill, valve or actual vapor withdrawal"})
    csvwrite(derived/"nominal_LPG_label_screen.csv",screened)
    screenedcaps=[]
    for r in caps:
        m0=m0map[(r["vessel_id"],float(r["liquid_volume_fraction"]),float(r["ambient_C"]))]
        screenedcaps.append({**r,"initial_total_fuel_mass_kg":m0,
                             "retailer_nominal_LPG_label_kg":nominal[r["vessel_id"]],
                             "above_nominal_label_mass":m0>nominal[r["vessel_id"]]})
    csvwrite(derived/"capacity_600s_with_nominal_label_screen.csv",screenedcaps)
    csvwrite(derived/"capacity_600s_nominal_label_not_exceeded.csv",[r for r in screenedcaps if not r["above_nominal_label_mass"]])
    excerpt=[r for r in caps if r["vessel_id"]=="V12L" and float(r["liquid_volume_fraction"])==.5]
    csvwrite(derived/"V12L_fill050_capacity_excerpt.csv",excerpt)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size":10,"axes.grid":True,"grid.alpha":.25,"figure.dpi":160})
    figures=HERE/"figures"
    figures.mkdir(exist_ok=True)
    fig,axs=plt.subplots(1,2,figsize=(11,4.1),sharey=True)
    for ax,Tc in zip(axs,[0,20]):
        for UA,color in zip([0,5,15,30],["#7f8c8d","#1f77b4","#2ca02c","#d95f02"]):
            data=[r for r in excerpt if float(r["ambient_C"])==Tc and float(r["UA_W_K_assumed"])==UA]
            ax.plot([float(r["outlet_bar_g_assumed"]) for r in data], [float(r["capacity_lower_g_s"]) for r in data],
                    "o-",label=f"UA = {UA} W/K",color=color)
        ax.set(title=f"12 L; initial liquid volume 50%; ambient {Tc} C",xlabel="M50 outlet pressure, bar gauge ASSUMED")
    axs[0].set_ylim(0,1.05*max(float(r["capacity_upper_g_s"]) for r in excerpt))
    axs[0].set_ylabel("Conditional 600 s source capacity, g/s")
    axs[1].legend()
    fig.suptitle("Pure propane; assumed full-wall heat capacity 4.8 kJ/K; sourced inlet headroom 1.5 bar",fontsize=11)
    fig.tight_layout()
    fig.savefig(figures/"conditional_capacity_12L.png")
    plt.close(fig)
    raw=np.load(root/"raw_dt1.npz",allow_pickle=False)
    cs=readcsv(root/"case_index.csv")
    plotcases=[("V12L",.5,20,5,1),("V12L",.5,0,5,1),("V0071L",.2,20,30,2)]
    fig,axs=plt.subplots(1,2,figsize=(11,4.1))
    for v,fill,Tc,UA,qg in plotcases:
        j=next(i for i,c in enumerate(cs) if c["vessel_id"]==v and float(c["liquid_volume_fraction"])==fill
               and abs(float(c["Tamb_K"])-273.15-Tc)<1e-6 and float(c["UA_W_K"])==UA
               and abs(float(c["q_kg_s"])*1000-qg)<1e-6)
        label=f"{float(cs[j]['V_m3'])*1000:g}L, fill{fill:g}, {Tc}C, UA{UA}, q{qg}g/s"
        axs[0].plot(raw["time_s"],raw["p_Pa"][:,j]/1e5,label=label)
        axs[1].plot(raw["time_s"],raw["ml_kg"][:,j],label=label)
    axs[0].axhline(3.01325,color="black",ls=":",label="0.5 bar(g) assumed outlet: inlet min3.01325 bar abs")
    axs[0].axhline(5.51325,color="black",ls="--",label="3 bar(g) assumed outlet: inlet min5.51325 bar abs")
    axs[0].set(xlabel="Time, s",ylabel="Cylinder pressure, bar absolute")
    axs[1].set(xlabel="Time, s",ylabel="Liquid mass, kg")
    axs[0].legend(fontsize=7)
    axs[1].legend(fontsize=7)
    fig.suptitle("Conditional commanded-flow histories; stop after lowest source pressure crossing",fontsize=11)
    fig.tight_layout()
    fig.savefig(figures/"inventory_pressure_phase_counterexamples.png")
    plt.close(fig)
    def getsummary(v,fill,Tc,UA,q):
        return next(r for r in summaries if r["vessel_id"]==v and float(r["liquid_volume_fraction"])==fill
                    and abs(float(r["Tamb_K"])-273.15-Tc)<1e-6 and float(r["UA_W_K"])==UA
                    and abs(float(r["q_kg_s"])*1000-q)<1e-6)
    base=getsummary("V12L",.5,20,5,1)
    cold=getsummary("V12L",.5,0,5,1)
    dry=getsummary("V0071L",.2,20,30,2)
    metric=checks["metrics"]
    tabth=[]
    for r in thermal:
        if float(r["ambient_C"])==20 and float(r["q_g_s"])==1:
            tabth.append([r["outlet_bar_g_assumed"],f"{float(r['minimum_cylinder_bar_abs']):.5f}",
                          f"{float(r['saturated_T_min_C']):.3f}",f"{float(r['simple_mdot_hfg_W']):.2f}",f"{float(r['exact_isothermal_heat_W']):.2f}",
                          f"{float(r['steady_UA_required_W_K']):.3f}" if r["steady_UA_required_W_K"] else "불가능"])
    captab=[]
    for Tc in [0,20]:
        for UA in [0,5,15,30]:
            data=[r for r in excerpt if float(r["ambient_C"])==Tc and float(r["UA_W_K_assumed"])==UA]
            captab.append([Tc,UA]+[f"{float(r['capacity_lower_g_s']):.3f}–{float(r['capacity_upper_g_s']):.3f}" for r in data])
    errorrows=[]
    for i in checks["author_numerical_gates"]["items"]:
        if i["name"]=="positive_minimum_total_thermal_capacity":
            errorrows.append(["minimum_total_thermal_capacity_J_K",f"{metric['minimum_total_thermal_capacity_J_K']:.8g}","> 0","PASS" if i["pass"] else "FAIL"])
        else:
            errorrows.append([i["name"],f"{i['value']:.8g}",f"{i['bound']:.8g}","PASS" if i["pass"] else "FAIL"])
    n_initial=sum(float(r["last_model_time_s"])==0 for r in summaries)
    n_advanced=sum(float(r["last_model_time_s"])>0 for r in summaries)
    n_full=sum(float(r["last_model_time_s"])>=cfg["duration_s"] for r in summaries)
    n_prefix=n_advanced-n_full
    independent_path=HERE.parent/"06_independent/raw/tank_campaign_audit.json"
    independent_text="독립 담당은 주 작성 함수·보간을 재사용하지 않는 direct HEOS/내부에너지 수지를06에서 별도 평가한다."
    if independent_path.exists():
        audit=json.loads(independent_path.read_text())
        ac=audit["alternate_cases"]
        independent_text=(f"독립 검산은 **{'PASS' if audit['pass'] else 'FAIL'}**다.864개 원시 이력의 별도 Simpson 수지 최대 동적 에너지 잔차 {audit['raw_energy_max_absolute_relative_residual']:.8g}, 별도 direct HEOS/암시적 내부에너지 적분4조건의 공통 {sum(x['common_samples'] for x in ac)}상태에서 최대 온도차 {max(x['temperature_difference_K'] for x in ac):.8g}K·압력 상대차 {max(x['pressure_relative_difference'] for x in ac):.8g}다. [독립 원자료](../06_independent/raw/tank_campaign_audit.json)를 따르며, 알고리즘/장부는 분리했지만 HEOS 물성은 공유하므로 EOS 자체의 실험 검증은 아니다.")
    rel=root.relative_to(HERE)
    report=f'''# C9 기화·유한 공급·요구량 식별성 결과

**600초 유량 가능 영역은 용기 초기 포화압이나 연료 재고만으로 정해지지 않는다.** 실제 계산은 초기 온도·액체 잔량·열 유입·벽 열 저장·레귤레이터 최소 입구압에 따라 후보 경계가 뒤집힘을 보였다. 실제 LPG 조성·용기 UA·지정 기상 취출 적합성과 조압기 곡선이 없어 특정 용기/구경/압력의 실제600초 보증은 아직 식별되지 않는다.

## 계산 범위

CoolProp {manifest['CoolProp']} HEOS 순수 프로판, 강체 용기, 액체/증기/벽 동일 온도 모형이다. C9 H13 소매상 표시 체적7.1/12/24L·빈 중량6.1/9.6/11.9kg를 참조하되, 벽 열용량은 전 벽이 참여하고 cp=500 J/(kg K)라고 **가정**한3.05/4.8/5.95 kJ/K다. 초기 액체 체적분율0.2/0.5/0.8, 외기=초기온도−20/−10/0/20°C, 유효 UA0/5/15/30 W/K, 지정 취출0.2/0.5/1/2/3.3333/5 g/s로864조건을 요청했다. 이 중 **{n_initial}조건은 초기 압력에서 즉시 중단**, **{n_advanced}조건은 시간 적분**, 그 중 **{n_full}조건은600초 도달**, **{n_prefix}조건은 경계 통과까지의 이력**이다.864개의 완전한600초 이력으로 세지 않는다. 실제 UA와 벽 참여율, 젖은 면적 변화·성층·액적 동반을 확인하지 않았으므로 실제 용량의 하한을 이 결과로 보증하지 않는다.

12kg/h는 GOK의 명목 표시이며 온도/입구압별 흐름곡선이 없어 평탄한 가용 유량으로 쓰지 않았다. 구입할 실제 LPG의 프로판/부탄 조성·분별 기화는 미정이다. C8의 이원 정적 VLE 결과를 이 순수물질 과도 모형의 실제 로트 검증으로 옮기지 않았다.

초기 총 질량이 H13의3/5/10kg 표시보다 큰 민감도 상태는 **{sum(r['above_nominal_label_mass'] for r in screened)} / {len(screened)}행**이다. 특히 저온의80% 체적분율은 표시 충전질량을 넘을 수 있다. [표시 질량 별도 화면](derived/nominal_LPG_label_screen.csv)과 [공급 경계+표시 질량 화면](derived/capacity_600s_with_nominal_label_screen.csv)을 남겼다. 표시 질량을 넘은180개 경계를 제외한540개 행은 [표시 질량 이하 필터](derived/capacity_600s_nominal_label_not_exceeded.csv)에 따로 제공한다. 표시 이하인 상태도 실제 충전/밸브 적합성 승인은 아니다.

## 정확 최소압을 연결한 추가 비교

[추가 반례 보고서](TARGETED_REPORT_KO.md)는04의 일반 배관 및 GOK0450200 명명 호스 정확 root를600초 지정1.2g/s 이력에 직접 대조한다. 같은12L/액체50%/20°C/UA5 가정에서 B47은 약393초에 입구압 여유를 잃고 B55는600초 말 약0.175bar 여유가 남는다. 실제UA·droop·팁 온도 결합이 없어 실제 기기의600초 보증은 아니다. 원래864조건과 추가2중복열/4압력경계의 실행을 구분한다. 열용량 표시와864조건의 완료 수를 바로잡은 문서 수정은 [R-01 기록](REPORT_CORRECTION_R01.json)에 남겼다.

## 같은 재고에서도 달라지는 공급 실패

12L, 액체50%,20°C, UA5,1g/s는 시작 총 질량 **{float(base['m0_kg']):.6f}kg**, 재고만 나눈600초 평균 **{float(base['inventory_only_600s_flow_g_s']):.3f}g/s**다. 그러나600초 말 용기 압력은 **{float(base['last_p_bar_abs']):.5f}bar_abs**다. GOK 출구3bar를 게이지로 가정하고 최소 입구 여유1.5bar를 적용하면 용기는5.51325bar_abs 이상이어야 하므로 **{float(base['crossing_s_out3bar_g_assumed']):.2f}초**에 경계를 넘는다. 같은 조건에서 출구2bar 가정의4.51325bar_abs 경계는600초 통과다. 팁 유량/후압에 맞는 공급압인지 여부는04의 제품별 계산과 교차해야 한다.

12L, 액체50%,0°C, UA5,1g/s는 가장 낮은0.5bar_g 가정 설정의 입구3.01325bar_abs에도 **{float(cold['crossing_s_out0.5bar_g_assumed']):.2f}초**에 도달한다. 연료 재고 부족과 다른 냉각·압력 실패다.

7.1L, 액체20%,20°C, UA30,2g/s는 액체를 **{float(dry['first_liquid_exhaustion_s']):.2f}초**에 소진한다. 단상 기체 HEOS 수지로 계속 계산하면 최저 입구압 경계는 **{float(dry['crossing_s_out0.5bar_g_assumed']):.2f}초**다. 액체 소진을 곧바로 연료 질량0으로 처리하지 않았다. 경계 통과 뒤의 지정 유량을 실제 배출 가능한 연료로 세지 않는다.

![재고·압력·상 고갈의 다른 제한](figures/inventory_pressure_phase_counterexamples.png)

## 가정 조건별600초 최대 공급 경계

아래는 **12L/초기 액체50%/가정 벽 열용량4.8kJ/K**의 유량 이분법 구간이다. 단위는g/s다. 출구 압력의 게이지 기준은 회수 GOK 문서에서 아직 명시 확인되지 않은 가정이다. 공급계의 실제 운전값이나 구입품 용량표로 발행하지 않는다.

{table(['초기/외기°C','UA W/K','출구0.5bar_g 가정','1bar_g','2bar_g','3bar_g','4bar_g'],captab)}

![가정 UA/초기온도에 따른 공급 경계](figures/conditional_capacity_12L.png)

전체720개 경계와 시간/물성 강화 결과는 [{rel}/capacity_600s.csv]({rel}/capacity_600s.csv), [{rel}/capacity_600s_refined.csv]({rel}/capacity_600s_refined.csv)에 있다. 최대5g/s 검색 끝을 통과한 행은 최대값으로 확정하지 않고 검열 표시했다. 수치 이분법 구간은 가정 입력의 정확도나 실제 기기의 불확실성이 아니다.

## 잠열과 최소 온도/열 유입 요구

고정 체적 열린 용기의 수지는 `dm/dt=−q`, `dU/dt=UA(Ta−T)−q h_out`이다. 포화 내부 기화 잠열을 다시 차감하지 않는다. 내부 상 분율의 질량/체적 미분을 포함하면 온도 고정에 필요한 열은 정확히 `q hfg/(1−rho_g/rho_l)`다. 단순 `q hfg`와 구별했다. 초기 증기 저장량이 있어 누적 내부 기화량 `q t+mv(t)−mv(0)`도 인출량과 항상 같지 않다.

아래는1g/s와 외기20°C의 **정상 온도 유지 요구**다.600초 과도는 열 저장을 쓸 수 있어 이 UA보다 작아도 특정 조건에서 통과할 수 있다. 온도/잔량 제한이 없는 실제 무한 공급 보증이나 별도 히터 제안은 아니다.

{table(['출구bar_g 가정','용기최소bar_abs','포화 최소°C','단순 q hfg W','정확한 정온 필요열W','외기20°C의 정상 UA W/K'],tabth)}

최초 온도보다 필요한 포화 온도가 높으면 외기 열 유입만으로 그 설정을 유지할 수 없다.−20°C 순수 프로판 초기 포화압은 이 GOK 가정의 가장 낮은 입구3.01325bar_abs보다 작아 즉시 불가다.−10°C에서는 일부 낮은 설정만 초기 압력이 허용되며 냉각 후 판정은 별도다. 자세한 전열 요구는 [{rel}/thermal_requirements.csv]({rel}/thermal_requirements.csv)다.

## 실패 보존과 변경 진단

같은7.1L/액체20%/20°C/UA15의5g/s 요구는600초에3kg을 요구하지만 초기 총 질량은 {failure['original_failed_case']['m0_kg']:.6f}kg다. 재고 및 입구압 경계를 실패했다. 유량만0.2g/s로 바꾼 행은 같은0.5bar_g 가정 경계를600초 통과했다. 실제 두 원시 행과 변경 항목을 [{rel}/failure_and_changed_input.json]({rel}/failure_and_changed_input.json)에 보존했다. 이는 물리 후보 실패/수정이며 수치 오류를 꾸민 사례가 아니다. 수정 전 결과를 지우거나 허용오차를 완화하지 않았다.

## 수치 검증과 실행 기록

4/2/1초 RK4와0.1/0.05K 물성 간격을 비교했다. 질량은 지정 유출량과 일치시키고, 열 유입·증기 엔탈피 유출은 독립 상태로 적분하여 총 내부에너지 변화와 대조했다. 에너지 잔차 분모는 임의 참조점에 의존하는 초기 절대U가 아니라 `max(|ΔU|,|Qin|,|Hout|,1J)`다. 포화 p/rho/u를 보간하고 h=u+p/rho로 재구성했다.1MJ/kg 참조 엔탈피 이동에서도 수지가 동일한지 검사했다.

{table(['작성자 검사','최대값','사전한도','판정'],errorrows)}

작성자 수치 판정은 **{checks['author_numerical_gates']['status']}**다. 모델 실행 {manifest['wall_time_s']:.3f}초, 출력 {manifest['output_bytes_before_manifest']/1024/1024:.2f}MiB다. 총괄 프로세스 시간/메모리 영수증은07_release/jobs의 SUPPLY 작업을 따른다. 수치 일치는 실제 용기/엔진의 실험 검증이 아니다. {independent_text}

## 실제 구경·설정·SKU를 닫는 조건

형상과30kg/15m/s/600초 목표만으로 실제 연료량은 식별되지 않는다. 공기 교환량·당량비·혼합/연소·추력/연료 관계가 없기 때문이다. 챔버 면적에 임의 열유속·효율을 곱하지 않았다.0.2–5g/s는 가정 민감도이며9.266–231.659kW의300K 프로판 화학입력 비교에 해당할 뿐, 실제 요구 열입력을 정한 값이 아니다.

[식별성 증명과 측정 계획](IDENTIFIABILITY_AND_MEASUREMENT_KO.md)에 빠진 입력을 정리했다. 실제 로트·용기600초 p/T/q·조압기 곡선과 팁 후압/온도·해당 구경의 가스별 교정·연료/추력/금속온도 지도가 있어야 실제 엔진 요구 구간과 공급 가능 영역 및 제품 곡선을 교차할 수 있다. 이 교집합이 측정 오차보다 충분한 여유를 가질 때 정확 값을 닫는다. 용기 온도는 팁 상류의 가스 온도가 아니다. 감압 후 엔탈피 변화·배관 열교환을 통한 실제 팁 온도의 결합은 이 용기 모형에 포함하지 않았으므로04의 상류 온도별 유량 지도와 구별한다. 같은 미측정 입력에 대해 수치 반복만 추가해도 이 비식별성은 해소되지 않는다.

## 근거와 재현

입력·기준·코드는 최초 실행 전에 동결하고 해시를 [{rel}/started.json]({rel}/started.json)에 남겼다. 외부 조회를 새로 한 모듈이 아니라 C8 및 C9 공급기기 담당의 보존 원문을 읽어 연결했다. H13은 소매상 표시 체적·중량이며 기화성능 문서가 아니다. H03/H04는 GOK 정확 제품과 매뉴얼의 최소 입구 여유다. H03의 회수문 분리 오류로 본문 아카이브만 수정되었으며, 동결 입력에 기록된 이전 바이트는02의 history에 보존했다. [연결 기록](SOURCE_ARCHIVE_CORRECTION_LINK.json)이 수정 전/후 해시를 잇는다. 수치 근거 H04/H13과 물리 입력은 바뀌지 않았다. CoolProp7.2 HEOS 원문/리비전은 C8 및 실행 manifest를 따른다. LHV는 C8의300K 이상기체 프로판 기준을 표시 비교에만 썼고 HEOS 열린 용기 에너지 수지에 Cantera 절대 엔탈피를 합하지 않았다.

[재현 안내](README_KO.md), [모형/사전 기준](MODEL_AND_PRE_RUN_KO.md), [입력](inputs.json), [기준](gates.json), [원자료 스키마](output_schema.json)를 함께 제공한다. C1–C8, C7 형상/캡/서비스 구멍과 다른 작업자의 파일은 변경하지 않았다.
'''
    (HERE/"REPORT_KO.md").write_text(report)
    artifacts={str(p.relative_to(HERE)):hashlib.sha256(p.read_bytes()).hexdigest()
               for p in sorted(HERE.rglob("*")) if p.is_file() and "__pycache__" not in p.parts and p.name!="artifact_manifest.json"}
    (HERE/"artifact_manifest.json").write_text(json.dumps({"files":artifacts,"results_used":str(rel)},indent=2)+"\n")
    print(json.dumps({"report":str(HERE/"REPORT_KO.md"),"derived_rows":len(screenedcaps),"nominal_label_excess_rows":sum(r['above_nominal_label_mass'] for r in screened),"figures":2}))


if __name__=="__main__":
    main()
