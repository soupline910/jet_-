#!/usr/bin/env python3
"""Create source-backed static figures and Korean system report from saved data."""
import argparse
import csv
import hashlib
import json
import platform
import sys
from pathlib import Path


def csv_write(path,rows):
    if not rows:
        return
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--results",type=Path,default=Path(__file__).parent/"results/results.json")
    p.add_argument("--report",type=Path,default=Path(__file__).parent/"report_KO.md")
    args=p.parse_args()
    d=json.loads(args.results.read_text());out=args.results.parent
    interface_audit=json.loads((out/"C_to_D_swirl_static_audit.json").read_text())
    if interface_audit["source_results_sha256"]!=hashlib.sha256(args.results.read_bytes()).hexdigest():
        raise RuntimeError("Interface audit is stale; run audit_interfaces.py for this saved result first")
    interface_table=[]
    for r in interface_audit["representative_rows"]:
        interface_table.append(f"| {r['variant']} | {r['C_tangential_velocity_m_s']:.3f} | {r['C_outlet_Ps_Pa']/1000:.3f} | {r['D_zero_swirl_reservoir_Ps_Pa']/1000:.3f} | {r['implied_static_pressure_rise_Pa']/1000:.3f} | {r['retained_tangential_kinetic_head_J_kg']/1000:.3f} | {r['retained_tangential_kinetic_power_W']/1000:.3f} |")
    summaries=[c["summary"] for c in d["cases"]]
    variants=d["shared_inputs"]["variants"]
    ref=[]
    all_reference_states=[]
    for v,cfg in variants.items():
        for c in d["cases"]:
            s=c["summary"]
            if s["variant"]==v and s["N_rpm"]==cfg["compressor"]["N_ref_rpm"]:
                states={x["station_id"]:x for x in c["stations"]}
                all_reference_states.append(dict(case_id=s["case_id"],variant=v,mode=s["mode"],N_rpm=s["N_rpm"],
                    mdot_air_kg_s=s["mdot_air_kg_s"],Pt4_Pa=states["S4"]["Pt_Pa"],
                    Tt4_K=states["S4"]["Tt_K"],Tt5_K=s["TIT_K"],component_compatible=s["component_compatible"]))
            if s["variant"]==v and s["N_rpm"]==cfg["compressor"]["N_ref_rpm"] and (s["mode"]=="cold_external_drive" or s["TIT_K"]==1100):
                ref.append(c)
    refrows=[]
    for c in ref:
        s=c["summary"]
        refrows.append(f"| {s['variant']} | {'냉간 외부구동' if s['mode']=='cold_external_drive' else '열간 가정 1100K'} | {s['N_rpm']/1000:g} | {s['mdot_air_kg_s']:.5f} | {s['PR_system']:.3f} | {s['compressor_power_W']/1000:.3f} | {s['turbine_shaft_power_W']/1000:.3f} | {s['external_shaft_required_W']/1000:.3f} | {s['conditional_net_thrust_N']:.2f} |")
    grow=[]
    for r in d["geometry_only_equal_coefficients"]["rows"]:
        if "PR_system" in r:
            grow.append(f"| {r['variant']} | {r['eta_tt_impeller_actual']:.2f} | {r['slip_input']:.2f} | {r['Euler_head_J_kg']/1000:.3f} | {r['PR_impeller']:.3f} | {r['diffuser_loss_Pa']/1000:.3f} | {r['PR_system']:.3f} | {r['eta_tt_system_derived']:.4f} |")
    checks={k:max(c["checks"][k] for c in d["cases"]) for k in d["cases"][0]["checks"]}
    mainbad=sum(not c["summary"]["numerical_pass"] for c in d["cases"])
    sbad=sum(not c["summary"]["numerical_pass"] for c in d["sensitivity_cases"])
    incompatible=sum(not c["summary"]["component_compatible"] for c in d["cases"])
    no_root=sum(a["status"].startswith("no_") for a in d["attempts"])
    zero_roots=sum(c["summary"]["mode"]=="hot_conditional_zero_external_shaft" for c in d["cases"])
    sr=[]
    for v in variants:
        rr=[x for x in d["sensitivities"] if x["variant"]==v and "external_shaft_required_W" in x]
        sr.append(f"| {v} | {len(rr)}/21 | {min(x['mdot_air_kg_s'] for x in rr):.5f}–{max(x['mdot_air_kg_s'] for x in rr):.5f} | {min(x['external_shaft_required_W'] for x in rr)/1000:.3f}–{max(x['external_shaft_required_W'] for x in rr)/1000:.3f} |")
    # Figures are derived solely from the saved machine results.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    (out/"reference_component_states.json").write_text(json.dumps({"shared_input_sha256":d["shared_input_sha256"],"states":all_reference_states},indent=2)+"\n")
    common=next(x for x in all_reference_states if x["variant"]=="minimal_change" and x["mode"]=="hot_conditional" and x["Tt5_K"]==1100)
    (out/"common_state_for_D.json").write_text(json.dumps({**common,
        "status":"conditional_matched_minimal_change_state_used_as_common_boundary_for_separate_component_comparison_NOT_all_variants_operating_point",
        "shared_input_sha256":d["shared_input_sha256"]},indent=2)+"\n")
    (out/"environment.json").write_text(json.dumps({"python":sys.version,"platform":platform.platform(),
        "matplotlib":matplotlib.__version__,"integrated_solver_dependencies":"Python standard library",
        "scope":"execution environment record, not engineering assumptions"},indent=2)+"\n")
    plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False})
    fig,axs=plt.subplots(1,2,figsize=(11,4.2),constrained_layout=True)
    plotrows=[]
    colors={"baseline":"#65748b","minimal_change":"#1677aa","performance_candidate":"#c76b16"}
    for v,cfg in variants.items():
        found=[c for c in d["cases"] if c["summary"]["variant"]==v and c["summary"]["N_rpm"]==cfg["compressor"]["N_ref_rpm"] and c["summary"]["TIT_K"]==1100]
        if not found:
            continue
        c=found[0];scan=[r for r in c["raw_point"]["scan"] if r["status"]=="evaluated"]
        axs[0].plot([r["mdot_air_kg_s"] for r in scan],[r["residual_kg_s"] for r in scan],label=f"{v}, {cfg['compressor']['N_ref_rpm']/1000:g} krpm",color=colors[v])
        axs[0].plot([c["summary"]["mdot_air_kg_s"]],[0],"o",color=colors[v])
        for r in scan:
            plotrows.append(dict(figure="capacity_residual",variant=v,N_rpm=cfg["compressor"]["N_ref_rpm"],TIT_K=1100.,x=r["mdot_air_kg_s"],y=r["residual_kg_s"]))
    axs[0].axhline(0,color="black",lw=.8);axs[0].set(xlabel="Compressor air flow [kg/s]",ylabel="Turbine capacity - hot flow [kg/s]",title="Fixed-area coupled capacity roots")
    axs[0].legend(fontsize=8)
    for v,cfg in variants.items():
        a=next((a for a in d["attempts"] if a["variant"]==v and a["N_rpm"]==cfg["compressor"]["N_ref_rpm"] and a["mode"]=="hot_conditional_zero_external_shaft"),None)
        if a is None:
            continue
        data=[r for r in a["temperature_scan"] if r["external_shaft_required_W"] is not None]
        if not data:
            continue
        axs[1].plot([r["TIT_K"] for r in data],[r["external_shaft_required_W"]/1000 for r in data],label=f"{v}, {cfg['compressor']['N_ref_rpm']/1000:g} krpm",color=colors[v])
        for r in data:
            plotrows.append(dict(figure="external_power",variant=v,N_rpm=cfg["compressor"]["N_ref_rpm"],TIT_K=r["TIT_K"],x=r["TIT_K"],y=r["external_shaft_required_W"]/1000))
    axs[1].axhline(0,color="black",lw=.8);axs[1].set(xlabel="Assumed mean turbine-inlet total temperature [K]",ylabel="External shaft power still required [kW]",title="No nominal zero-power root in tested TIT domain")
    axs[1].legend(fontsize=8)
    fig.suptitle("C5 conditional reduced-order matching — unmeasured component maps",fontsize=12)
    fig.savefig(out/"coupled_matching.png",dpi=180);fig.savefig(out/"coupled_matching.svg");plt.close(fig)
    csv_write(out/"figure_data.csv",plotrows)
    text=f'''# C5 통합 계통·사이클·터빈 매칭 검토

현재 동결한 조건부 성분 모델에서 냉간 외부 구동 유량과 열간 유량의 결합 근을 실제 반복으로 찾았다. 주 탐색 {len(d['attempts'])}개 중 {len(d['cases'])}개가 용량 근을 가졌고 {no_root}개는 선언한 영역에 근이 없었다. 명목 가정의 TIT 850–1100K 영역에서는 **외부 축동력 0인 해가 {zero_roots}개**다. 이 결과를 자립 터보제트·실제 추력·허용 회전수로 해석할 수 없다. 외부 동력이 남는 열간 행의 추력은 그 외부 입력을 포함한 조건부 노즐 계산값이다.

추가 인터페이스 감사에서 **C 출구의 잔류 스월·낮은 국부 정압과 D의 무스월 저장조 사이가 일관되게 연결되지 않은 한계**를 확인했다. Pt/Tt 숫자 전달은 일치하지만 운동량·구멍 공급 정압의 모델 적합성은 INSUFFICIENT다. 아래의 수치 근과 D 내부 `component_compatible=true`를 이 인터페이스까지 일관된 운전점으로 해석하지 않는다. 감사는 기존 명목 숫자를 바꾸지 않고 별도 증거로 남겼다.

공통 입력은 [shared/parameters.json](../shared/parameters.json) **{d['shared_inputs']['revision']}**이며 SHA-256은 `{d['shared_input_sha256']}`다. 결과 JSON에 입력 전문, 성분 파일 경로·해시와 solver 해시를 저장했다. 기존 C2/C3/C4 및 기준 Blender는 수정하지 않았다.

## 판단 범위와 분석 기준점

30kg·15m/s·600초·50만원은 과거 목표다. 현재 추력·항력·가속 요구가 확정되지 않았으므로 이번 계산의 목표 추력이나 합격 문턱으로 넣지 않았다. 공기유량 0.20kg/s, D140, N52000rpm은 최소변경안의 **분석 기준**이며 실측 맵이나 운전 설정이 아니다. 실제 같은 조건부 모델과 고정 노즐을 결합하면 유량은 이 기준값과 다르게 응답한다.

기본안은 기존 D140/몸체 OD180/출구 D102의 형상 보존 대조군이다. 기준 형상에는 성능 맵이 없으므로 η=.45, 슬립=.75를 포함한 수치 행 전체가 가상 surrogate다. 최소변경안은 D140/OD180 및 D50 비교 노즐, 성능우선 후보는 D160/OD254 및 D40 비교 노즐이다. D180 임펠러를 OD180 몸체 안에 넣으면 디퓨저·벽·간극 공간이 없으므로 채택하지 않았다. 성능우선 후보의 실제 반경방향 디퓨저 출구 r3=.112m와 회귀 굽힘 공간을 확보하려면 OD230도 부족하여 OD254를 선택했다. 이는 외형·가공·질량·회전 검증 부담을 늘리는 대안이다.

새 압축기·디퓨저는 단일 SI 입력의 성분별 모델이다. B는 S1→S2 임펠러 Euler 일과 전압을, C는 S2→S3 디퓨저·복귀·플리넘 손실을 계산한다. C2의 옛 station2→3은 이미 전체 압축기 계통이므로 새 C 손실을 그 수치에 또 빼지 않았다. ηsystem은 출력 상태에서 도출했다. 모든 회전수는 기계 검증이 끝날 때까지 **HOLD**다.

공기 점도의 Sutherland 진단식도 공유 `system.properties.diagnostic_air_viscosity`에서 읽어 B의 Reynolds 수 표시에 전달한다. 이는 진단용 물성 가정이며 실측 마찰·성능 맵이나 손실계수 교정으로 사용하지 않는다. 이 진단식의 추가만으로 명목 압축기 일·전압·결합 유량을 바꾸지 않는다.

## 스테이션과 질량·엔탈피 장부

S0는 대기 정압·정온과 그로부터 계산한 자유류 전상태, S1은 임펠러 입구, S2는 임펠러 출구, S3는 디퓨저·복귀 출구, S4는 연소기 분기 전 입구, S5는 연소기 출구/터빈 입구, S6는 터빈 출구와 별도 우회 냉각의 합류 뒤, S7은 수렴 노즐 입구다. 각 표의 Pt/Tt는 **절대 전압/전온·고정 좌표계**다. 회전 상대속도·상대 Mach는 B의 별도 이름 필드에만 존재한다. 노즐 출구 pe/Te/M은 정적 출구 상태로 별도 저장했다.

공기 ṁa에서 과류 누설 2%가 연료 투입 전에 나간다. D가 분배하는 라이너 냉각은 S5 전에 가스와 합류하고 터빈 우회 냉각과 중복 차감하지 않는다. 이번 동결 입력의 별도 터빈 우회 냉각은 0이다. 코드에는 비영 우회 냉각의 질량·cp 가중 엔탈피 혼합을 두었으나, 사용하려면 혼합 전압 회복을 명시해야 한다. 연소 미방출 화학에너지와 방출열의 2% 외부 열손실, 기계효율 .95에 따른 손실, 보조축 부하 150W도 장부에 포함했다.

통합 CAD 검토에서 발견한 로터 뒤판과 복귀 유로 내벽의 간섭은 별도 조건부 여유 공동(cavity)과 선언한 축 밀봉 경계로 처리한다. 이는 충돌을 피하는 형상 구조이며 실제 압력 밀봉이나 열간 회전 간극을 검증한 결과가 아니다. **이 계산의 과류 누설 2%는 공동 형상으로부터 예측한 값이 아니라 계속 가정 입력이다.** 공동의 회전 마찰 동력(windage), 재순환, 열전달과 실제 밀봉 누설은 모델링하지 않았다. 해당 기생 축부하가 추가되면 표에 표시한 외부 축동력 요구량도 커질 수 있다.

전체 수지는 공기 sensible enthalpy+연료 LHV+외부 축입력에서 배기 sensible/kinetic flux, 누설 엔탈피, 미방출 화학에너지, 연소 외부 열손실, 기계 손실, 보조 부하를 뺀다. 기준 엔탈피 온도는 298.15K다. 이 기준 때문에 저온 입구 sensible flux가 음수일 수 있으나 차분 및 전체 수지는 일관된다. 기체 평균 총온은 금속온도가 아니다.

## 결합 방정식과 실제 반복

고정 실제 N과 명령 TIT에서 미지수는 공기유량과 터빈 코어 출구 전압이다. 각 유량 시험점에서 B/C/D를 평가하고, S7 전압·혼합 총온 및 **고정 노즐 면적**이 그 유량을 내보내도록 Pt6를 이분법으로 반복한다. 그 해의 터빈 유효면적 용량과 실제 터빈 통과유량 차를 바깥 유량 근으로 푼다. 추가로 같은 N에서 TIT를 850–1100K 범위에 걸쳐 반복하여 외부 입력 0을 검사한다. 유량과 두 경계 압력을 동시에 강제하지 않는다.

조건부 터빈 용량은 `ṁcap=CdA·Pt5/√Tt5·Φ(Pt5/Pt6,γ,R)`이며 Φ는 완전기체 수렴 통로의 비초크/초크 곡선 모양이다. **Pt6가 전압인 터빈 맵 surrogate**로만 쓴다. 실제 NGV 목 정압이나 검증된 터빈 맵으로 부르지 않는다. CdA=.0004–.0010m², ηtt=.45–.75는 미확보 경계의 가정 범위다. N을 압축기와 터빈에 동일하게 전달하지만 터빈의 실측 corrected-speed 의존성은 없다. ηt의 일은 `ṁhot·cp·Tt5·ηt·[1−(Pt6/Pt5)^(R/cp)]`이며 기계효율을 적용한 뒤 압축기와 보조 부하를 뺀다. 기본 일 균형은 [NASA compressor–turbine matching](https://www.grc.nasa.gov/www/k-12/airplane/ctmatch.html)의 관계를 질량·손실 장부로 확장했다.

노즐은 수렴형만 계산한다. Pt7≤pa이면 전방 대기 배출을 만들지 않으며, 초크 경계 이상에서는 M=1과 잔여 압력추력을 쓴다. 유량 및 초크 식은 [NASA Eq.10/19](https://www.grc.nasa.gov/www/k-12/airplane/mflchk.html), 운동량·압력면적 항은 [NASA 일반 추력식](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/thrust-force/)을 사용했다. 명목 Cd=1이다. Cd=.9 민감도는 동일한 **유효 유로면적**을 연속식·운동량·압력추력에 일관되게 쓰는 등가 노즐이다. 별도의 속도효율을 곱하지 않았으며 실제 제작 노즐의 손실을 보정한 결과가 아니다. 누설 제트 반력·장착 간섭은 미계산이다.

유량은 0.015–0.60kg/s를 로그 간격 80점으로 먼저 탐색했다. B의 제한한 유량·속도·Mach 영역 밖, 용량 부족, 전압 부족은 제외 사유를 남겼다. 유효 구간의 부호 변화마다 근을 찾아 여러 근이 있으면 모두 저장한다. TIT 반복은 유일한 유량 근이 이어지는 구간에서만 수행한다. 근 없음은 선언한 탐색 영역 및 가정에서의 결과다. 실제 불가능성이나 surge 위치를 뜻하지 않는다.

## 명목 결합 결과

아래 행은 각 후보의 공유 Nref에서의 조건부 해다. 냉간은 연료가 없고 외부 축 구동이 남는다. 열간은 평균 TIT=1100K를 가정한 상태이며 분무·화염 안정·열간 수명은 미검증이다. baseline 열간은 선언한 유량 영역 안의 근이 없으므로 숫자를 만들지 않았다.

| 형상 | 분기 | 실제 N krpm | 공기 kg/s | S1→S3 PR | 압축기 kW | 터빈 전달 kW | 필요한 외부 축 kW | 등가 노즐 추력 N |
|---|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(refrows)}

예를 들어 최소변경안의 1100K 행에서도 약 4.486kW의 외부 축 입력이 더 필요하다. 약 36.94N을 자립 터보제트 추력으로 보고할 수 없다. 성능우선 후보의 자기 기준 N48k/1100K 행은 외부 축 약 9.715kW가 필요하다. 더 큰 면적이나 더 높은 평균 TIT를 유량 맵·재료 검증 없이 올려 문제를 해결했다고 간주하지 않았다.

![결합 유량 근과 필요한 외부 축동력](results/coupled_matching.png)

그림의 모든 점은 [figure_data.csv](results/figure_data.csv)에 있다. baseline의 열간 곡선이 없는 것은 숨긴 실험이 아니라 해당 영역에서 허용 유량 근을 얻지 못했기 때문이다.

## C→D 스월·정압 전달의 미해결 항목

다음은 같은 명목 근의 실제 저장 원시값이다. C는 출구 접선속도를 남기고 그 속도를 포함해 정압·정온을 구한다. 반면 D는 같은 Pt/Tt를 총상태로 받아 접선속도 0인 느린 축방향 저장조를 다시 만든다. 두 모델의 평면은 후보 CAD에서 같은 돔 앞 경계이고, 선택된 vaneless 형상에는 그 사이에 검증된 de-swirl/정압 회복 장치가 없다.

| 형상/자기 Nref/1100K | Cθ m/s | C 정압 kPa | D 정압 kPa | 암묵적 정압 상승 kPa | 잔류 .5Cθ² kJ/kg | 잔류 스월 flux kW |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(interface_table)}

최소변경안에서 이 전달은 남은 `Pt−Ps`의 약99.85%를 정압으로 회복한 것과 같지만 그 과정의 운동량·벽 토크·손실은 없다. 성능후보도 같은 문제가 남는다. 에너지 장부를 총엔탈피로 맞추는 것만으로 이 정압 회복을 입증하지 못한다. 앞서 C가 적용한 가정 mixing 손실 뒤에도 스월이 남으므로 기존 손실을 임의로 재배정하지 않았다. 새로운 lossless deswirler나 원하는 압력손실을 넣어 근을 바꾸지도 않았다.

`component_compatible`는 **D 내부 병렬 구멍/필요 압력 점검만** 의미한다. 별도 감사의 `scalar_Pt_Tt_handoff_status=PASS`와 `integrated_momentum_static_feed_adequacy=INSUFFICIENT`, `integrated_momentum_compatibility_pass=false`를 함께 보아야 한다. 새 성능 문턱은 만들지 않았다. 실제 구멍 공급 정압·crossflow·정압 회복과 전압 손실을 측정/모델링하여 다시 연결하기 전까지 모든 용량 근은 잠정값이다.

[스월·정압 감사](results/interface_audit_KO.md), [원시 감사 JSON](results/C_to_D_swirl_static_audit.json), [공통 상태 CSV](results/common_interface_state_packet.csv)와 [JSON](results/common_interface_state_packet.json)에 S1–S5 좌표·면적·전/정상태·속도 성분·프레임·출처를 공개했다. S2는 반경방향 원통면이며 C의 옛 `Cr3`는 축방향 플리넘 출구의 법선 속도다. D의 무스월 가정과 실제 미확보 분포를 구분하고 JSON null/CSV NULL을 보존했다. 정압을 C 값으로 고정한 무스월 진단의 전압 감소는 손실 **규모 예시**일 뿐 실제 장치 해·손실 경계·새 운전점이 아니다.

## 같은 계수·같은 유량 경계의 형상 비교

모든 형상에 N52k, 공기 .20kg/s, 실제 ηimpeller=.72, 슬립=.84 및 같은 C 손실계수를 사용했다. 같은 실제 η를 만들기 위해 B의 기존 `η=ηref−penalty(q−1)²`에서 **ηref를 대수적으로 보상**했다. 목표 .72는 공유 비교 블록의 값이며 root 승인 study intervention을 JSON에 명시했다. 이는 형상 비교에서 flow-penalty를 제거한 것과 같고, 위 결합 계산의 동결 계수를 바꾸지 않는다. 공기유량 경계를 고정하는 성분 비교여서 하류 압력이나 노즐 운전점은 독립 지정하지 않았다.

| 형상 | 실제 ηimp | 슬립 | Euler kJ/kg | 임펠러 PR | C 손실 kPa | 계통 PR | 도출 계통 η |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(grow)}

이 비교에서는 후보의 더 높은 가정 η나 슬립을 성능 개선 증거로 사용하지 않는다. D160은 같은 N에서 더 큰 Euler 일을 요구하며, 가정한 C 손실 모델에서는 계통 효율도 높아지지 않는다. 반경비·귀환 곡률·실제 후류에 따른 차이는 냉간 실측과 해당 형상의 CFD로 분리해야 한다. 명칭 `performance_candidate`는 검토 우선순위이며 입증된 우수성을 뜻하지 않는다.

## 불확실성·미성립 분기

N52k/TIT1100K에서 각 형상 21가지, 총 {len(d['sensitivities'])}가지 민감도를 실행했다. 터빈 CdA×η 9점, B η×슬립 4점, C 마찰 및 유입 불균일 각 2점, 연소 전압손 2점, 노즐 유효면적 계수 2점이다. 모든 변경값은 공유 입력의 명시 범위에서 읽었다. {len(d['sensitivity_cases'])}점이 근을 가졌고 나머지는 사유와 함께 근 없음이다. 다음 범위는 그중 계산된 점의 범위이며 확률 구간·신뢰구간이 아니다.

| 형상 | 근이 있는 민감도 | 공기유량 kg/s 범위 | 필요한 외부 축 kW 범위 |
|---|---:|---:|---:|
{chr(10).join(sr)}

60krpm은 동결 B의 speed_ratio_max1.15 밖으로 나가므로 허용되지 않은 모델 행으로 남았다. baseline 열간의 많은 시험점은 하류를 만족시키는 유량이 B가 선언한 조건부 유량 영역보다 낮아 제외됐다. 이를 실제 surge 경계나 실제 baseline 성능으로 해석하지 않는다. 고차 유동·거칠기/가공오차·온도 의존 cp·실제 연료/생성물·누설·기계손실의 확률 분포는 없다. 터빈 가정 범위를 모두 연속 탐색하거나 최적화한 것도 아니다.

## 보존·수치오차·한계

[사전 문턱](NUMERICAL_GATES_KO.md)을 완화하지 않고 최종 주 근 {len(d['cases'])}개와 민감도 근 {len(d['sensitivity_cases'])}개를 검산했다. 주 결과 수치 불합격은 {mainbad}개, 민감도 불합격은 {sbad}개다. 주 결과의 최대 질량 상대잔차는 {checks['mass_relative']:.2e}, 최대 전체 에너지 상대잔차 {checks['overall_energy_relative']:.2e}, 터빈 용량 상대차 {checks['turbine_capacity_relative']:.2e}, 노즐 용량 상대차 {checks['nozzle_capacity_relative']:.2e}, 압력 재구성 상대차 {checks['pressure_reconstruction_relative']:.2e}다. 이는 계산 방정식 및 장부의 수렴이며 모델의 실험 정확도를 의미하지 않는다.

D의 공통 구멍 네트워크와 출구 정압의 필요 호환성은 별도 gate다. 최종 주 결과의 호환성 불합격은 {incompatible}개이나, 단일 등가 liner pressure 모델은 실제 축방향/둘레 압력장과 화염을 제공하지 않는다. `component_model_sufficiency_pass`, `measured_map_validation_pass`, `mechanical_release_pass`는 **모든 해에서 false**다. 앞으로 필요 호환성이 false인 용량 근도 `INCOMPATIBLE_COMPONENT_NETWORK`로 보존하도록 구현했다.

위 D 내부 gate의 통과는 C→D 정압·스월 전달 gate를 통과시키지 않는다. 별도 인터페이스 감사에서는 주 근27개와 민감도 근37개 모두 운동량/정압 공급 적합성을 INSUFFICIENT로 남겼다. 이 감사 전후 `results.json` 원문은 동일하며 숫자를 보정하지 않았다.

개발 과정에서 실제 오류도 고쳤다. R1의 B 입력 문구/입구 금속각 키 불일치로 전체 유량이 제외되어 R1.1으로 정정됐고, B의 유효 출구면적 이름을 C가 잘못 읽던 alias를 수정한 후 전 결과를 재실행했다. 첫 D102 냉간 계산은 Pt7이 대기압에 가까워 상대 압력 구간만으로 반복을 끝내면 노즐 유량 오차가 1.12e-5까지 남았다. 문턱을 늘리지 않고 **실제 유량 잔차를 만족할 때까지** Pt6 반복을 계속하도록 바꿔 위 최종 수치 문턱을 통과했다. 이 기록은 실험 실패가 아니라 수치 구현·인터페이스 검산 기록이다.

냉간 외부 구동 단계는 압축기/디퓨저/복귀/구멍의 실제 곡선, 유량 분배·스월·전압 손실 및 입력 전력을 계측하여 이 가정을 바꾸는 데 적합하다. 이 보고서의 분석 회전수나 총온은 시험 허용값이 아니다. 재료·균형·containment·베어링/밀봉·회전체 검증 전에 허용 속도를 발행하지 않는다. 열간 단계에는 실제 NGV/터빈 맵, 분사/미립화, 검증된 화염 안정기, 반응 시험, 온도장·금속온도·열간 간극 및 계측이 추가로 필요하다. C의 별도 비반응 CFD 범위와 통합 0D/1D 가정도 구분한다.

## 재현과 파일

저장소 루트에서 다음 명령을 실행한다. Python 표준 라이브러리로 계통 계산과 방정식 검사를 실행할 수 있고 그림·보고서 생성에는 Matplotlib이 필요하다. 기존 공유 입력을 읽기만 하며 외부 서비스에 쓰거나 게시하지 않는다.

```bash
python Turbojet/C5_Integrated_Core/02_system/integrated_solver.py --parameters Turbojet/C5_Integrated_Core/shared/parameters.json --out Turbojet/C5_Integrated_Core/02_system/results
python Turbojet/C5_Integrated_Core/02_system/verify_equations.py
python Turbojet/C5_Integrated_Core/02_system/audit_interfaces.py
python Turbojet/C5_Integrated_Core/02_system/make_report.py
```

원시 자료는 [results.json](results/results.json), [입력 스냅샷](results/inputs_snapshot.json), [상태표](results/station_states.csv), [수지](results/balances.csv), [반복 로그](results/iteration_log.csv), [근이 없는 분기](results/infeasible_branches.csv), [민감도](results/sensitivities.csv), [같은 계수 비교](results/geometry_only_equal_coefficients.csv)에 있다. 담당 F의 [독립 검산](../07_verification/)은 A 함수의 재호출과 구별한다. [방정식 검사](results/equation_verification.json)는 비초크 식의 독립 대수형, 초크 유량의 배압 독립성, 대기 배출 불가 분기를 확인하며 실험 검증은 아니다. 출처의 정확한 위치·실패 접근·조건은 [sources.md](sources.md)에 있다.
'''
    args.report.write_text(text,encoding="utf-8")
    print(json.dumps({"report":str(args.report),"figures":[str(out/"coupled_matching.png"),str(out/"coupled_matching.svg")],"main_cases":len(summaries)},indent=2))


if __name__=="__main__":
    main()
