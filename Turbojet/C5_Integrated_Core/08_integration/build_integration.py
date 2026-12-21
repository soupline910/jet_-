#!/usr/bin/env python3
"""Assemble a review, never a performance certificate, from frozen local results."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent


def load(path):
    return json.loads((ROOT / path).read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    (ROOT / path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def table(headers, rows):
    return "\n".join(["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"] + ["| " + " | ".join(map(str, row)) + " |" for row in rows])


def main():
    cfg = load("shared/parameters.json")
    input_sha = sha(ROOT / "shared/parameters.json")
    result = load("02_system/results/results.json")
    if result["shared_input_sha256"] != input_sha:
        raise RuntimeError("A results and canonical parameters differ; refresh results first")
    cases = [c["summary"] for c in result["cases"]]
    def point(variant, mode, speed, tit=None):
        selected = [s for s in cases if s["variant"] == variant and s["mode"] == mode and abs(s["N_rpm"] - speed) < 1e-4 and (tit is None or abs(s["TIT_K"] - tit) < 1e-4)]
        if len(selected) != 1:
            raise RuntimeError((variant, mode, speed, tit, len(selected)))
        return selected[0]

    hot = [point("minimal_change", "hot_conditional", 52000, 1100), point("performance_candidate", "hot_conditional", 48000, 1100)]
    cold = [point("baseline", "cold_external_drive", 52000), point("minimal_change", "cold_external_drive", 52000), point("performance_candidate", "cold_external_drive", 48000)]
    names = {"baseline": "기준 개념의 대체모델", "minimal_change": "최소 변경안", "performance_candidate": "외형 확대 후보"}
    hot_table = table(["후보 / 계산 회전수", "공기 kg/s", "임펠러 / 시스템 압력비", "압축기 kW", "터빈 축 kW", "외부 축 요구 kW", "연료 g/s"], [[f'{names[s["variant"]]} / {s["N_rpm"]:,.0f}rpm', f'{s["mdot_air_kg_s"]:.5f}', f'{s["PR_impeller"]:.3f} / {s["PR_system"]:.3f}', f'{s["compressor_power_W"]/1000:.3f}', f'{s["turbine_shaft_power_W"]/1000:.3f}', f'{s["external_shaft_required_W"]/1000:.3f}', f'{s["fuel_kg_s"]*1000:.3f}'] for s in hot])
    cold_table = table(["후보 / rpm", "공기 kg/s", "시스템 압력비", "압축기 kW", "외부 축 요구 kW"], [[f'{names[s["variant"]]} / {s["N_rpm"]:,.0f}', f'{s["mdot_air_kg_s"]:.5f}', f'{s["PR_system"]:.3f}', f'{s["compressor_power_W"]/1000:.3f}', f'{s["external_shaft_required_W"]/1000:.3f}'] for s in cold])
    equal = result["geometry_only_equal_coefficients"]["rows"]
    equal_table = table(["형상", "Euler 일 kJ/kg", "임펠러 / 시스템 압력비", "시스템 효율(유도값)", "압축기 kW"], [[names[s["variant"]], f'{s["Euler_head_J_kg"]/1000:.3f}', f'{s["PR_impeller"]:.3f} / {s["PR_system"]:.3f}', f'{s["eta_tt_system_derived"]:.4f}', f'{s["compressor_power_W"]/1000:.3f}'] for s in equal])
    geometry_rows = []
    for key, g in cfg["geometry"]["variants"].items():
        comp, case, comb, diff = g["compressor"], g["case"], g["combustor"], g["diffuser"]
        geometry_rows.append([names[key], f'{1000*(case["x1_m"]-case["x0_m"]):.0f}', f'{2000*(case["inner_radius_m"]+case["wall_thickness_m"]):.0f}', f'{2000*comp["exit_radius_m"]:.0f}', f'{1000*comp["eye_hub_radius_m"]:.0f} / {1000*comp["eye_tip_radius_m"]:.0f}', f'{comp["blade_count"]}+{comp["splitter_count"]}', f'{1000*comp["tip_clearance_m"]:.1f}', str(sum(r["count"] for r in comb["hole_rows"]))])
    geometry_table = table(["후보", "길이 mm", "외경 mm", "임펠러 D mm", "eye hub/tip R mm", "주날개+splitter", "명목 간극 mm", "공기홀 수"], geometry_rows)
    handoff = []
    for s in hot:
        raw = next(c["raw_point"] for c in result["cases"] if c["summary"]["case_id"] == s["case_id"])
        d = raw["up"]["diffuser"]
        p = raw["burner"]["component_result"]["network"]["plenum"]
        ct = d["outlet"]["Ctheta3_m_s"]
        handoff.append({"variant": s["variant"], "case_id": s["case_id"], "S3_Ctheta_m_s": ct, "S3_static_Pa": d["p3_Pa"], "D_S4_reservoir_static_Pa": p["p_Pa"], "implied_static_rise_Pa": p["p_Pa"]-d["p3_Pa"], "retained_swirl_kinetic_J_kg": .5*ct**2, "retained_swirl_kinetic_flux_W": s["mdot_air_kg_s"]*.5*ct**2, "implied_total_to_static_gap_recovery_fraction": (p["p_Pa"]-d["p3_Pa"])/(d["Pt3_Pa"]-d["p3_Pa"]), "status": "INSUFFICIENT_momentum_and_static_reservoir_handoff_not_resolved"})
    write_json("08_integration/interface_gap_review.json", {"shared_sha256": input_sha, "source": "saved A raw_point.up.diffuser and burner.component_result.network.plenum, no new performance solve", "scope": "diagnostic of a missing distribution/swirl handoff, not a measured pressure recovery", "rows": handoff})
    handoff_table = table(["후보", "S3 선회 m/s", "S3 정압 kPa", "D 저장소 정압 kPa", "암묵 정압 상승 kPa", "남은 선회 운동에너지 kJ/kg"], [[names[s["variant"]], f'{s["S3_Ctheta_m_s"]:.2f}', f'{s["S3_static_Pa"]/1000:.3f}', f'{s["D_S4_reservoir_static_Pa"]/1000:.3f}', f'{s["implied_static_rise_Pa"]/1000:.3f}', f'{s["retained_swirl_kinetic_J_kg"]/1000:.3f}'] for s in handoff])
    cfd = load("04_diffuser/cfd/numerical_validation.json")
    independent = load("07_verification/system_replay.json")
    if independent["shared_sha256"] != input_sha:
        raise RuntimeError("Wait for final independent replay of the active shared input")
    f_gates = load("07_verification/gate_results.json")
    if f_gates["shared_sha256"] != input_sha:
        raise RuntimeError("Wait for the final independent gate ledger")
    profile_source_status = next((g["status"] for g in f_gates["gates"] if g["id"] == "CFD_pressure_profile_single_source"), "INSUFFICIENT")
    strict_coordinate_failures = independent["local_root_agreement_summary"]["predeclared_rtol_1e_8_atol_1e_9_mismatches"]
    geometry_release = load("06_geometry/FINAL_GEOMETRY_VERIFICATION.json")
    if geometry_release["parameters_sha256"] != input_sha or any(c["parameter_sha256"] != input_sha for c in cfd["cases"]):
        raise RuntimeError("Wait for final geometry and actual CFD case provenance")
    geometry_pass = geometry_release["parameters_sha256"] == input_sha and geometry_release["all_saved_physical_cutaway_fluid_meshes_positive_closed"] and all(v["passed"] for v in geometry_release["independent_glb_count_bounds_role_checks"])
    for f in ("minimal_rotor_clearance_screen.json", "performance_rotor_clearance_screen.json"):
        screen = load("07_verification/" + f)
        geometry_pass = geometry_pass and screen["parameters_sha256"] == input_sha and not screen["any_surface_intersections"] and all(r["blade_vertices_inside_wall_confirmed_three_rays"] == 0 and r["wall_vertices_inside_rotor_confirmed_three_rays"] == 0 for r in screen["rows"])
    failures = cfd.get("attempted_final_cases", 9)
    cfd_text = f"실제 OpenFOAM 부분모델 {failures}건을 실행했으나 채택 가능한 CFD 결과는 0건이다."
    now = datetime.now(timezone.utc).isoformat()
    old = load("00_audit/baseline_audit.json")
    gate_rows = [
        {"id": "baseline_version", "status": "PASS", "meaning": "시작 시 HEAD/지정 BLEND 해시 일치; 최종 보존 감사는 별도 파일", "evidence": "00_audit/baseline_audit.json"},
        {"id": "CFD_physical_BC_single_source", "status": profile_source_status, "meaning": "최종 공유 Pt/Tt/선회/pout와 ±1% 전압분포·SST입구·Pr를 실제9개 case dictionary와 대조. 수치법 설정은 각 case로 보존", "evidence": "07_verification/cfd_contract_audit.json;shared/parameters.json"},
        {"id": "conditional_network_numerics", "status": "PASS", "meaning": "가정 맵 아래 질량/압력/에너지/유량 용량 방정식 근의 잔차; 실험 검증 아님", "evidence": "02_system/results/results.json;07_verification/system_replay.json"},
        {"id": "independent_local_root_coordinates", "status": "FAIL" if strict_coordinate_failures else "PASS", "meaning": f"사전 max(rtol1e-8×|값|,atol1e-9) 좌표 일치에서 {len(strict_coordinate_failures)}/27개 실패. 최대 상대차2.32e-8; 저장 입력 산술/방정식 잔차 통과와 별개", "evidence": "07_verification/system_replay.json;07_verification/ACCEPTANCE_KO.md"},
        {"id": "S3_S4_momentum_static_feed", "status": "INSUFFICIENT", "meaning": "C의 잔류 선회/정압 분포를 D의 저속 저장소에 전달하지 않음. 손실 없는 거의 완전한 정압 회복을 입증한 부품 없음", "evidence": "08_integration/interface_gap_review.json;02_system/results"},
        {"id": "nominal_self_sustaining", "status": "FAIL", "meaning": "탐색한 명목 맵/TIT 범위에서 외부 축동력 0인 자립 운전점을 확보하지 못함. 전 영역 불가능 판정 아님", "evidence": "02_system/results/case_summary.csv"},
        {"id": "full360_geometry", "status": "PASS" if geometry_pass else "FAIL", "meaning": "주어진 조건부 메시의 닫힘/변환/부품과 냉간 rotor-stator 교차0 검사. 실제 씰/지지/열간간극 또는 충분한 유량을 입증하지 않음", "evidence": "06_geometry/FINAL_GEOMETRY_VERIFICATION.json;07_verification/*geometry*;07_verification/*rotor_clearance*"},
        {"id": "component_CFD", "status": "FAIL", "meaning": "9건 모두 negative-T solver fatal; 수렴/관심량/수지 기준 미통과", "evidence": "04_diffuser/cfd/numerical_validation.json"},
        {"id": "CFD_grid_accuracy", "status": "INSUFFICIENT", "meaning": "3개 체계 격자는 만들었지만 수렴해 없음. GCI/오차막대 산출 불가", "evidence": "04_diffuser/cfd/failure_summary.csv"},
        {"id": "measured_maps", "status": "INSUFFICIENT", "meaning": "후보 압축기/터빈 실제 맵, 서지여유, 누설/손실 측정 미확보", "evidence": "01_requirements/REQUIREMENTS_KO.md"},
        {"id": "reacting_thermal_life", "status": "INSUFFICIENT", "meaning": "반응/분무/열 연계 CFD 및 화염안정/출구패턴/금속온도 실험 미수행", "evidence": "05_combustor/required_evidence.json"},
        {"id": "rotor_release", "status": "INSUFFICIENT", "meaning": "재료, FEA, 피로/고유진동, 열팽창, 밸런싱 및 봉쇄 근거 없음; 어느 rpm도 운전 허가 아님", "evidence": "03_compressor/report_KO.md"},
        {"id": "historical_mission", "status": "INSUFFICIENT", "meaning": "30kg/15m/s/600s/50만원은 과거 목표로 보존. 현재 합격 요구로 재확정되지 않음", "evidence": "01_requirements/REQUIREMENTS_KO.md"},
    ]
    write_json("08_integration/gate_results.json", {"schema": "C5 gate ledger 1", "shared_revision": cfg["revision"], "shared_sha256": input_sha, "status_meaning": "Each gate has a separate scope. PASS does not promote downstream INSUFFICIENT/FAIL gates.", "gates": gate_rows})
    gate_table = table(["평가 대상", "판정", "범위"], [[g["id"], g["status"], g["meaning"]] for g in gate_rows])
    source_rows = [
        ["HECC 공개 실험·배치", "[GT2023-103128](https://ntrs.nasa.gov/citations/20230008978), DOI [10.1115/GT2023-103128](https://doi.org/10.1115/GT2023-103128)", "설계 파라미터 표, Metal/Plastic Inlet Performance 절", "임펠러 PR5.1과 stage4.55의 경계 구별; C5 보정 성능맵 아님"],
        ["HECC 형상·제조", "[NASA/CR-2014-218114/REV1](https://ntrs.nasa.gov/citations/20180001471)", "Table2 p41; §4.4 p45; §6.1 pp63–64; AppendixC pp213–283", "hot/no-fillet 설계 좌표와 5축 제조 과정. 본 후보는 새 조건부 loft"],
        ["HECC 데이터 규약", "[NASA/TM-20240003692/REV1](https://ntrs.nasa.gov/citations/20250000831)", "§4.1 p6; §§4.5–4.6 p9; Table3 p10; §6.1 pp11–12", "실험은 As-Manufactured. 공개 Design-Intent/실물/열변형 좌표를 혼용하지 않음"],
        ["CC3 해석/실험 비교", "[NASA/TM-2013-216566](https://ntrs.nasa.gov/citations/20140009583)", "Table1; Figs3,8–14; Conclusion", "난류모델별 효율 약7%p 차이, 벽 역류·박리 영향. C5 서지/효율을 확정하지 않음"],
        ["수치 검증", "[NASA verification assessment](https://www.grc.nasa.gov/www/wind/valid/tutorial/verassess.html)", "Consistency/iterative/spatial/temporal convergence 항목", "잔차·격자오차·실험 일치의 구별"],
        ["공간 수렴", "[NASA spatial convergence](https://www.grc.nasa.gov/www/wind/valid/tutorial/spatconv.html)", "Observed Order/Asymptotic Range/GCI", "수렴하지 않은 C5 3격자에 GCI를 적용하지 않음"],
        ["라이너 공기홀 Cd", "[NACA TN-3663](https://ntrs.nasa.gov/citations/19930084890)", "pp1–2,6–7,12–14 Appendix", "평행유동·차압·t/D 적용성. Cd=.65는 설계 가정; 작은 냉각홀은 실험 범위 밖"],
        ["실험 연소기", "[NASA TM X-2857](https://ntrs.nasa.gov/citations/19730020186)", "pp1–2,5–7; Figs3,6; Summary of Results", "디퓨저 포함 압손, 실제 스월러/분사기/온도패턴 시험; C5로 수치 이전하지 않음"],
        ["금속온도 열수지", "[NASA TM X-2711](https://ntrs.nasa.gov/citations/19730007232)", "pp1–2,6–8 eqs1–2", "가스와 벽 온도 구별. C5 열 시나리오 계수는 미교정"],
        ["분사기 정격", "[Danfoss Oil Nozzles OD](https://assets.danfoss.com/documents/567602/AI106986454275en-010401.pdf)", "AI106986454275en-010401 pp1–2", "정격7bar/3.4cSt/820kgm⁻³, 유량만 비교. C5 실제 분무 성능 미검증"],
    ]
    source_table = table(["핵심 주장", "1차 출처", "위치", "적용/한계"], source_rows)
    (HERE / "EVIDENCE_INDEX_KO.md").write_text("# 통합 문헌 근거 색인\n\n" + source_table + "\n\n전체 열람 본문·실패·정확한 위치와 조건은 `03_compressor/sources/`, `04_diffuser/sources.md`, `05_combustor/sources/`, `07_verification/SOURCE_AUDIT_KO.md`를 따른다. 추출 텍스트는 원본 PDF/그래프/바이너리 성능맵과 다르며, 원문 페이지 이미지에서 수치를 디지털화한 자료라고 주장하지 않는다.\n")

    report = f'''# C5 압축기–디퓨저–연소실 통합 설계·검토

**로컬 검토용 조건부 설계, {cfg["revision"]}. 작동 엔진의 제작 확정 도면이 아니다.**

두 개의 새 full360 후보를 만들고 압축기–디퓨저/복귀–연소실을 공통 스테이션과 반복 계산으로 연결했다. 최소 변경안은 D140/외경180mm를 유지하고, 외형 확대 후보는 D160/외경254mm로 디퓨저와 복귀 굽힘 공간을 확보한다. 무베인 디퓨저를 현재 선택했다. 기존 베인 후보의 6° 입구각은 낙관적 최소 통과면적 계산부터 부족하며, 12° 대안도 상세 목 형상과 입사각 검증 전에는 확정하지 않는다.

현재 근거는 **가정 아래 스칼라 수지 계산이 닫힌다**는 수준이다. 디퓨저의 잔류 선회를 연소기 저장소에 전달하는 운동량/정압 회복은 미입증이고, 명목 터빈 범위에서 자립점을 확보하지 못했으며, 냉간 CFD는 수치 실패했다. 독립 근 좌표의 엄격한 일치 기준도13/27개에서 실패했다. 평균 가스온도·홀 연결·계산 잔차로 화염 안정이나 고온 수명을 입증하지 않는다.

## 1. 기준·변경 통제·실행 범위

시작 HEAD는 `{old["head"]}`이며 지정한 기준 BLEND SHA-256은 `{old["source_blend_sha256"]}`으로 사용자 제공 값과 일치했다. 시작 작업트리는 깨끗했고 적용되는 AGENTS.md는 발견되지 않았다. 원본 C1–C4는 보존하고 새 파일은 이 C5 폴더에만 작성했다. 종료 시 전체 기존 파일을 다시 대조한 결과는 `00_audit/final_preservation_audit.json`을 따른다. 이 작업에서는 커밋·푸시·외부 게시를 수행하지 않는다.

공통 입력은 `shared/parameters.json` 하나이며 이 보고서의 입력 SHA-256은 `{input_sha}`이다. 총괄만 공유값을 통합하고 A–F의 파일 소유권은 `TEAM_KO.md`에 기록했다. 과거/수정 중 입력은 감사용 스냅샷일 뿐 활성 입력이 아니다. 보고서 표는 최종 A 원시 JSON에서 재생성하며 수정 전 결과와 섞지 않는다.

실행 자원은 CPU5개, RAM 약17.6GiB, Python3.12.14/NumPy2.3.5/SciPy1.17.0/Blender4.3.2/OpenFOAMv1912이다. 세부 발견 경로/버전과 실제 실행 로그를 보존했다. 회전체 3D CFD·반응/분무/열 연계 CFD를 실행했다고 주장하지 않는다. 0D/1D는 빠른 탐색과 대안 비교, CAD는 실제 공간/간섭/단위, 제한된 냉간 CFD는 수치 모델의 실행 가능성을 확인하는 역할로 나눴다. 소프트웨어 구매비는 발생하지 않았으며 외주 가공·계측·제작 원가는 확정하지 않았다.

## 2. 현재 요구와 미정 입력

확정된 목적은 세 구성요소의 근거 있는 연결 평가와 재현 가능한 로컬 자료다. 총질량30kg·15m/s·600초·50만원은 **과거 목표**로 보존하며 현재 합격 요구로 재확정하지 않았다. 가속시간·주행저항·경사·항력면적이 없으므로 요구추력은 `null`이다. 속도 m/s를 힘 N으로 취급하지 않는다.

실제 압축기·터빈 맵, 냉간/열간 간극, 재료/밸런싱, 씰 누설/회전 원판 풍손, 분사기/연료 물성, 라이너 Cd·교차유동·냉각 효과는 미확보다. 누락의 영향과 확보법은 `01_requirements/REQUIREMENTS_KO.md` 및 `08_integration/UNRESOLVED_AND_TESTS_KO.md`에 남긴다. 불확실한 상세 치수는 조건부 선택값이며 제작 공차나 운전 허가값이 아니다.

## 3. 기존 자료를 직접 감사한 결론

기존 날개는 설명용 형상으로 성능맵이 없다. C4의20개 경로는 선택한 직선/공간의 고체 비충돌 검사이며 유량·압손·실제 유선이 아니다. 기준 BLEND는 표시용 반절개다. 절개로 생긴 빈 면을 새 물리 유로로 사용하지 않았다.

기존 C3 CFD는 x551–650mm 배기 말단의 비회전·비반응 부분모델이며 압축기–연소기 전체를 해석하지 않았다. F는 이전 원시 phi/primitive를 다시 읽어 D33의 약4.9% 불일치도 확인했다. 이전의 성공 문구를 C5 성능 증거로 재사용하지 않았다.

기존 C2의 압력비/효율은 **압축기+디퓨저/복귀 전체** 경계이다. C5는 임펠러 S1→S2와 디퓨저/복귀 S2→S3를 따로 정의했다. 기존 stage 압력비에서 새 디퓨저 손실을 다시 차감하는 중복 계산을 금지했다.

## 4. 공통 운전점·스테이션·수지

SI 기준 +X를 축 방향으로 하고 중심은 Y=Z=0이다. 기존 좌표 중심 Z90mm에서의 변환과 Blender m↔mm를 명시했다. 상세 전압/정압·전온/정온·선회/유속·면적·평균법은 `shared/INTERFACES_KO.md`와 `02_system/results/station_states.csv`에 있다. S1 임펠러 입구 → S2 임펠러 출구 → S3 디퓨저/복귀/플리넘 출구 → S4 분배 전 연소기 공기 → S5 연소기 출구/터빈 입구 → S6 터빈 혼합 출구 → S7 노즐 입구로 구분한다.

전상태는 절대 좌표계의 국부 상태/질량 flux 평균을 기본으로 하고 로터 상대속도 W=C−U를 별도 기록한다. `ṁcorr=ṁ√(Tt/Tref)/(Pt/Pref)`와 `Ncorr=N/√(Tt/Tref)`의 기준을 함께 기록했다. 정온과 전온, 국부 전압 평균과 평균 primitive로 재구성한 전압은 구별한다.

두 대표 hot 근의 실제 S1–S5 공통 상태표는 `02_system/results/common_interface_state_packet.json`/`.csv`다. 좌표/측정면/유효·기하 면적/정·전상태/속도 성분/평균·출처와 미정 `null`을 포함한다. S3와 D저장소 S4를 서로 다른 가정으로 표시해 누락을 숨기지 않는다.

외기101325Pa/288.15K, 비교 V0=0, 입구 전압 회복.99는 계산 선택이다. cp_air1005/cp_gas1150J/(kgK), R287J/(kgK)의 일정물성 근사와 엔탈피 기준298.15K를 공개했다. 진짜 연소가스 물성표가 아니다.

질량은 `ṁair=ṁprimary+ṁmix+ṁdilution+ṁcool+ṁseal`로 닫고, 씰2%는 연료 분사 전 외부 누설로 계산한다. 라이너 냉각21%는 터빈을 우회하지 않고 S5 전에 재합류한다. 터빈 가스는 `0.98ṁair+ṁfuel`이다. 연료 LHV43MJ/kg·연소효율.97·방출열의 외부손실2%·축 기계효율.95·보조동력150W는 가정이다. 새 원판 뒤 공동의 실제 누설·풍손·발열이 이 숫자로 예측된 것은 아니다.

압축기 Euler 일과 요구동력을 계산하고, 하류 손실/터빈 CdA/노즐 용량으로 바뀌는 유량을 반복해 찾는다. 같은 N에서 압력·유량·열·축동력 장부를 평가한다. 입구 전상태와 하류 압력을 주며 유량은 응답으로 둔다. 유량과 모든 입출구 압력을 동시에 원하는 값으로 강제하지 않는다. 터빈은 맵 없이 CdA=.0007m²(범위.0004–.0010), ηtt=.60(.45–.75)의 대체모델이다. 이 가정 근은 실제 자립 운전점이 아니다.

## 5. 후보 형상과 압축기

{geometry_table}

eye·hub/shroud 자오면 표, span별 금속각, 정상 두께 분포, 출구 폭(8/6mm), splitter 시작점, 날개 수·간극을 공유값으로 관리한다. 새 3D loft는 그 표의 적분으로 만들었으며 HECC를 축소해 성능이 이전된 형상이 아니다. 정상 두께를 포함한 표면 간섭을 검사했고, 검사에서 나온 실패와 수정 전 모델도 보존한다. 원판 뒤 공동·씰은 조건부 인터페이스로 명시하며 베어링·씰·터빈 상세 설계 완료로 표현하지 않는다.

최종 냉간 메시의 날개·hub/backplate·shaft와 정지 고체 교차는 두 안 모두0이다. 실제 원판 뒤 공동·덮개와 R12mm 미정 씰 포트를 만들었다. 최소안 축이 배기 중심체와 겹친 부분은 실제 blind bore로 수정했다. R8.3mm/X474–485.3mm는 공유 shaft반경8mm와 끝485mm에 기존 명목간극.3mm를 더해 유도한 생성 규칙이며 검증된 열간 간극은 아니다. 코어 유체와 이 별도 hot cavity의 미정 경계를 구분한다.

부품 기준점은 최소안52krpm/.20kg/s, 확대안48krpm/.27kg/s다. 각각 임펠러 S1→S2 압력비 약2.409/2.716, 요구동력22.963/34.420kW, eye 상대 Mach .581/.650이다. **아래 연결 계산의 실제 유량과 다르다.** 효율 .72/.75와 slip .84/.88은 설계 가정이다. 유량·회전수 범위793개 행의 대체모델 탐색과 계수 민감도를 남겼지만 이는 측정 성능맵이나 서지선이 아니다. 수식 범위 밖을 계산 실패/미정으로 남겼다.

공개 HECC와의 유사성 검토에서 동일 유입 물성 가정의 Reynolds 비는 D140/.252, D160/.304 수준이며 gap/b=.0375/.05는 참고 HECC .02와 다르다. 상대 Mach·유량계수·거칠기·실측 간극·제작법·hot/cold 형상 차이 때문에 문헌 효율을 직접 이전하지 않는다. HECC 원문은 단조/5축 가공·검사·피로/진동 검증을 포함한다. 보유 선반·판재 절단·용접만으로 이번 3D 회전체의 제조 가능성과50만원 제작을 확정하지 않았다. 가공/외주 견적과 실재료 구조 검토가 필요하다.

## 6. 디퓨저·복귀·플리넘 대안

무베인 방식은 선회를 유지하며 마찰·혼합·박리·복귀 손실을 줄여야 하고, 베인 방식은 정압 회복 기회를 늘리는 대신 목 초크·입사각·좁은 유량 범위·제작 공차를 추가한다. 둘을 같은 손실 정의에서 비교했다. S2의 비균일 속도(COV .20), 선회, 국부 전압 분포를 입력으로 사용하며 실제 rotor wake 분포가 측정된 것은 아니다. ROM의 COV=.20과 CFD의 선회 진폭±.20(RMS COV≈.1414)은 별개 입력이다.

최소안 r3/r2=78/70=1.114는 짧고 복귀가 miter/대각 형상이므로 충분한 압력 회복을 전제하지 않는다. 확대안 r3/r2=112/80=1.40, 외측12mm/내측4mm 굽힘 공간 때문에 외경254mm가 필요하다. 외경230mm를 유지하면서 r3=112mm와 굽힘을 함께 넣는 안은 기하적으로 배제했다. 굽힘의 최대 외경을 방사 디퓨저 출구 반경으로 바꿔 부르지 않았다.

12개·두께1mm·LE반경86.4mm·높이6mm의 6° 베인은 낙관적인 최소 면적조차 .000268m², sonic 통과량 약.145kg/s라 .27kg/s 기준에 미달한다. 12° 조건부 대안은 .000605m²/약.327kg/s로 개선되지만 표면 두께/실제 법선 목/경계층/선단반경/입사각/맵이 미정이다. 따라서 선택 CAD에는 베인을 설치하지 않았다. 이 수치는 낙관적 용량 선별이고 실제 성능 입증이 아니다.

복귀부·플리넘·연료관 투영 막힘/혼합을 ROM 손실에 포함했다. 원판 뒤 공동은 추가 유로로 명시하되 그 회전 풍손·씰 교환 유량은 계산하지 않았다. 단면적 또는 연결선 하나로 필요한 공기가 충분하다고 결론 내리지 않는다.

### 추가로 발견한 S3→S4 선회·정압 전달 문제

{handoff_table}

C의 출구는 상당한 선회를 남기지만 D는 같은 전압/전온에서 저속·무선회 저장소를 가정한다. 두 면은 사실상 같은 플리넘 단면에 배치되어 있다. 최소안에서 이 가정은 약17.59kPa의 정압 상승, 즉 남은 total–static 압력차의 약99.85% 회복을 암묵적으로 요구한다. 선택 CAD에는 이를 실현·계측한 de-swirl/recovery 부품이 없다. 총압·질량·전엔탈피 근의 잔차가 작아도 이 운동량/분포 접속은 검증되지 않는다.

따라서 A의 `component_compatible=true`는 **현재 D 내부의 오리피스/압력 장부 검사**에 한한다. S3→S4 실제 유입이 충분하다는 판정이 아니다. 표의 연결 근과 연료/홀 분배는 저속 저장소 가정을 포함한 대체모델 결과로 제한한다. 실제 C 출구 정압/선회를 사용한 홀 공급망, 손실을 포함한 recovery/mixing 부품 또는 측정 분포로 다시 연결해야 한다. 진단 원시는 `08_integration/interface_gap_review.json`과 A/F 독립 감사에 남긴다.

## 7. 연소실·연료·열

공기28%/17%/32%/21%를 1차/혼합/희석/냉각의 목표 분율로 두고2%는 씰 외부 누설로 구분했다. 새 후보 각각232개 관통홀은 실제 고체에서 뚫었으며 기준 형상의 full360 명목40개(표시 반절개20개)와 구분한다. 8개 중공 연료 stem은 위치·통로 표현이다. 펌프/환형 매니폴드/스월러/실제 atomizer 내부가 완성된 연료계는 아니다.

구멍은 Cd·유효면적·가용 정압차의 병렬 유량망으로 풀었다. 홀 sizing 참조 .20kg/s/220kPa/400K/Δp5kPa는 계산 기준이며 시스템 유량을 강제하지 않는다. 확대 후보는 .27/.20=1.35배 net 면적이며 dome은 stem 막힘을 뺀 면적으로 배율을 적용했다. Cd=.65(.55–.75)는 미측정이다. 홀의 유량 분배와 연소기 총압손6%는 같은 양이 아니며 중복 정의를 피했다.

최소안 1100K 조건부 연결 상태를 세 홀 구성에 공통 적용하면 필요한 정압차는 기준/최소/확대 각각 약2.279/3.611/1.963kPa다. 이것은 **같은 공기 상태에서 홀 기하만 비교한 값**이며 세 엔진의 독립 운전점을 뜻하지 않는다. 얇은 내측 공급 annulus는 R41–44mm, 폭3mm라 교차유속과 공급 정압 고갈을 따로 검토했다. 미교정 감도에서 1차 분율은 약.29–.31, 냉각 .2005–.2069로 목표와 달라진다. 원형 공기홀이 film cooling을 달성했다는 근거는 없다.

저장 메시의 홀은32각형이라 원형 설계 면적보다 약.641% 작다. D는 실제 E 삼각형 면적을 별도로 넣어 최소/확대 홀 차압이 약1.32%/1.31% 증가함을 계산했다. 이 기하 근사 오차와 미측정 Cd/선회/냉각 불확실성을 구별한다. 실제 C 정압을 저속 저장소 proxy로 넣은 별도 민감도는 같은 명목 liner 정압에서 전방 유량이 나오지 않고, 유량을 다시 맞추면 liner 정압이 명목 S5보다 낮아진다. 실제 유량0/역류가 관측됐다는 뜻이 아니라 현재 접속 가정의 부족을 드러내는 계산이다.

최소안 명목 hot 조건의 연료는 약3.210g/s이고 외부 열손실은 약2.678kW다. 이것은 LHV·효율·평균 TIT로 닫힌 에너지 장부이며 실제 증발/SMD/화염 유지 검증이 아니다. 분무 Δp/유량/밀도 장부는 후보 비교일 뿐 실제 분사기 선정은 보류했다. 재순환 형상·혼합·체류/증발 시간·화염 고정·PF와 최고 국부 TIT는 실험/반응해석이 필요하다. 243개 벽 열수지 시나리오는 계수 불확실성의 영향이며 금속온도 예측 신뢰구간이나 수명 계산이 아니다.

## 8. 반복 연결 결과와 공정한 비교

### 명목 hot 탐색의 대표점: TIT1100K

{hot_table}

각 후보 고유 회전수/노즐/유로를 사용한 **조건부 연결 근**으로, 같은 N/기하 비교가 아니다. 외부 요구동력은 압축기+150W−터빈의 기계손실 후 공급축동력이다. 표시 숫자는 수치 재현을 위한 값이며 실측 정확도를 뜻하지 않는다. 명목27개 근, 민감도37개 근이 얻어졌고 수지 기준은 통과했지만, 탐색한 명목 TIT850–1100K에서는 외부 축 요구가0인 자립점이 없다. 터빈 맵 범위 밖 가능성이나 추가 입력이 부족한 영역은 별도 미정이다.

### 냉간 외부 구동 조건부 연결 근

{cold_table}

이 냉간값은 같은 하류 대체 터빈/노즐을 통과시키는 수식 결과다. 실제 사용할 구동기 정격이나 제작된 코어의 성능을 확정하지 않는다.

### 같은 N52krpm·공기.20kg/s·임펠러 효율.72·slip.84로 형상만 비교

{equal_table}

실제 효율을 동일하게 만들기 위해 대체맵의 유량 penalty를 보상했다는 개입을 원시 JSON에 기록했다. 각 후보 실제 맵 운전점이 아니다. 큰 임펠러는 head와 요구동력을 늘리지만 시스템 효율 개선을 보여주지 않는다. 서로 다른 부품 기준점의 수치를 단순 연결해 유리한 엔진처럼 보고하지 않았다.

## 9. 실행한 CFD, 수치 실패와 오차

{cfd_text} 기준/최소/확대의 각1000/2250/4950 격자, 정지 축대칭 wedge의 **S2→S3** 영역이다. 실제 압축기 로터·베인·연료 stem·라이너 공기홀·회전 원판 뒤 공동·연소실 반응을 해상하지 않았다. full CAD와 해석 형상의 대응/제외항은 C 보고서에 기록했다. 표시 절개면을 CFD 누설 경계로 사용하지 않았다.

최종은 Euler 시간차분의 transient rhoPimpleFoam/SST/noSlip, 유입 평균 Pt2=241949Pa의 ±1% 정현파/Tt2=402.511K와 ±20% 선회 정현파(연속 RMS COV≈.1414), 출구 정압180kPa, 유량 응답 조건이다. 유입 k340m²/s²/ω10000s⁻¹와 Pr=.71까지 최종 공통 입력에서 읽으며 모두 미측정 모델 가정이다. R1.2에서 코드에 남았던 전압 진폭 등을 R1.3에서 중앙화하고 실제9건을 재실행했다. 전온에서 정온을 빼는 일관 초기화와 작은 초기 음향 Courant를 적용해도9건 모두 약2–34µs 안에 negative-T fatal로 종료했다. checkMesh의 Mesh OK만으로 해석을 채택하지 않았다. 기준 형상은 비직교성이 약84–87°로 높고 최소안은 miter 품질 경고가 있으며, 확대안의 더 좋은 격자만으로 성능 우위를 판단하지 않았다.

초기 porous 손실 대체의 잘못된 선회 drag, GAMG/PCG·steady/LTS·transient 등 실패 이력도 입력·로그와 함께 보존했다. 계산 실패는 실제 서지/화염 불안정의 증거가 아니다. 관심 물리량 이력·경계 수지·원시 필드·독립 후처리 일치는 확인하되, 저장된 마지막 짧은 transient 장을 정상 압력 회복률로 사용하지 않는다.

세 격자 모두 미수렴이므로 관측 차수·GCI·외삽·격자 독립성을 산출하지 않았다. CFD의 시간 민감도/벽 y+·적정 벽해상도/반응·분무·회전 토크·완전 열수지는 아직 근거 부족이다. F가 원시 경계 질량·대류 엔탈피·저장 질량을 독립 재계산한 일치는 **후처리 검산**이다. 계산이 물리를 정확히 예측했다는 뜻이 아니다.

## 10. 품질 게이트와 독립 재현

{gate_table}

사전 기준 원본은 `02_system/NUMERICAL_GATES_KO.md`, `04_diffuser/cfd_gates_predeclared.json`, `07_verification/ACCEPTANCE_KO.md`이다. 잔차 허용치는 수치 장부의 선별 기준이며 미확정 임무 성능 오차나 모델형식 오차의 상한이 아니다. 임무 판단 여유가 없으므로 성능 합격오차를 임의로 정의하지 않았다. 결과를 통과시키기 위해 기준을 낮추지 않았다.

F는 설계/주 계산을 작성하지 않고 별도 식과 근 찾기, Blender의 새 프로세스 추출 및 원시 CFD 필드를 사용했다. B793행 중 저장 수치가 있는618행을 재계산했고 나머지175행의 해 부재를 독립 전역 탐색으로 증명하지 않았다. A의 저장 입력 산술·에너지 장부와 국소근 수렴은 통과했지만, 별도 방법으로 찾은 근 좌표는 사전 `max(상대1e−8×|값|,절대1e−9)` 기준에서13/27개가 실패했다(순수 상대1e−8 초과14개 중1개는 절대 허용치 이내). 최대 상대차는 약2.32e−8이다. 초기 검산의1e−5 좌표 기준은 사전 고정 근거가 없어 철회하고 진단용으로만 남겼다. 결과를 통과시키려고 기준을 완화하지 않는다.

`reproduce.py`의 PASS는 수치와 이 FAIL 판정까지 재현했다는 뜻이며 전체 품질 합격이 아니다. 같은 상수물성/슬립/손실/대체맵 가정은 공유하므로 수식 일치가 모델 가정을 검증하지는 않는다. 원시 소스·추출 텍스트의 한계와 수치/형상/실험 상태를 각각 남긴다.

## 11. 열어볼 자료와 재현

전체 읽기 순서는 `README_KO.md`, 상세 부품 근거는 `02_system/`, `03_compressor/`, `04_diffuser/`, `05_combustor/`, 독립 결과는 `07_verification/`이다. 모델과 치수 단면/분해/분배도, GLB 변환 검사는 `06_geometry/README_KO.md`에 모았다. 물리 full360, 표시용 cutaway, 유체 full-annulus 파일을 구분한다. 실제 turbine/NGV/씰/atomizer가 없는 부분은 경계/조건부 상세다.

수치 재현 명령과 의존성은 `REPRODUCE_KO.md`를 따른다. `shared/freeze_parameters.py`는 초안 통합의 역사적 도구이며 일반 재현 시 동결 입력을 덮어쓰지 않는다. 해시/버전은 `SHA256SUMS`, `08_integration/version.json` 및 부품 manifest를 확인한다. 완성된 geometry를 실제 작동/600초 내구/예산 합격 도면으로 승격하지 않는다.

## 12. 생성 모델과 도면

![후보 치수 단면도](06_geometry/images/dimensions_and_sections.png)

![실제 메시의 공동·조건부 간극·미정 인터페이스](06_geometry/images/backface_cavity_sections.png)

![외형 확대 후보 분해도](06_geometry/images/performance_candidate_exploded.png)

![공기 분배와 미확정 경계](06_geometry/images/air_distribution.png)

그림 치수는 공통 입력에서 생성하며 조건부/경계 부품의 상태는 E 보고서와 그림 범례를 따른다. 미정 씰 포트는 계산 경계이고 실제 씰 부품이 아니다.

## 13. 핵심 출처와 적용 범위

{source_table}

원문은 연결 도구가 반환한 추출 텍스트를 보존했다. 원본 NASA 바이너리 PDF/HECC archive/실제 측정 성능맵 전체를 다운로드한 것과 구별한다. 페이지 단절이 없는 자료는 추측 페이지 대신 검증 가능한 절/표/그림 제목을 기록했다. 자세한 적용 조건·미열람 범위·접근 실패는 `08_integration/EVIDENCE_INDEX_KO.md`와 각 sources 장부에 있다.
'''
    (ROOT / "DESIGN_REVIEW_KO.md").write_text(report)
    readme = f'''# C5 Integrated Core — 로컬 검토 묶음

**{cfg["revision"]} · 조건부 통합 설계/계산 자료. 작동 엔진의 제작 확정 도면이 아닙니다.**

압축기–디퓨저/복귀–연소실을 연결해 두 후보를 구성했습니다. 최소안은 길이650/외경180/임펠러140mm, 확대 후보는 길이650/외경254/임펠러160mm입니다. 확대한 외형은 실제 방사 디퓨저와 복귀 굽힘 공간을 위한 선택이며 효율 향상이 입증된 것은 아닙니다. 명목 계산은 축동력이 부족하고, S3→S4 선회/정압 회복은 미입증이며 냉간 CFD9건은 모두 수치 실패했습니다. 독립 근 좌표의 엄격 일치도13/27개에서 실패했습니다. 전체 보고서에서 통과/실패/근거 부족을 나눠 확인할 수 있습니다.

## 읽기 순서

1. [통합 설계·검토 보고서](DESIGN_REVIEW_KO.md) — 결과, 수지, 대안, 한계. [HTML](DESIGN_REVIEW_KO.html)/[PDF](DESIGN_REVIEW_KO.pdf)도 같은 내용입니다.
2. [모델·치수도·로컬 뷰어](06_geometry/README_KO.md) — full360 / 표시 절개 / 유체 모델을 분리합니다.
3. [요구·가정·미정 입력](01_requirements/REQUIREMENTS_KO.md), [공통 인터페이스](shared/INTERFACES_KO.md), [공통 입력](shared/parameters.json).
4. [A 시스템](02_system/report_KO.md), [B 압축기](03_compressor/report_KO.md), [C 디퓨저/CFD](04_diffuser/report_KO.md), [D 연소기](05_combustor/report_KO.md).
5. [독립 검증](07_verification/README_KO.md), [게이트 장부](08_integration/gate_results.json), [문헌 색인](08_integration/EVIDENCE_INDEX_KO.md).
6. [재현 명령](REPRODUCE_KO.md), [미해결·다음 측정](08_integration/UNRESOLVED_AND_TESTS_KO.md), [버전](08_integration/version.json), [파일 해시](SHA256SUMS).

## Blender 빠른 경로

[로컬 3D 뷰어](06_geometry/viewer/dist/index.html)에서 두 후보와 기존 기준을 전환하고 GLB를 저장할 수 있습니다. [치수 단면도](06_geometry/images/dimensions_and_sections.png), [공동·간극 확대](06_geometry/images/backface_cavity_sections.png), [분해도](06_geometry/images/performance_candidate_exploded.png), [공기 분배도](06_geometry/images/air_distribution.png)도 바로 열 수 있습니다.

| 구분 | 최소 변경안 | 외형 확대 후보 |
|---|---|---|
| full360 물리 형상 | [minimal full360](06_geometry/candidate/minimal_change/minimal_change_physical_full360.blend) | [performance full360](06_geometry/candidate/performance_candidate/performance_candidate_physical_full360.blend) |
| 표시용 절개 | [minimal cutaway](06_geometry/candidate/minimal_change/minimal_change_presentation_cutaway.blend) | [performance cutaway](06_geometry/candidate/performance_candidate/performance_candidate_presentation_cutaway.blend) |
| 유체영역 | [minimal fluid](06_geometry/candidate/minimal_change/minimal_change_fluid_full_annulus.blend) | [performance fluid](06_geometry/candidate/performance_candidate/performance_candidate_fluid_full_annulus.blend) |

물리 형상은 전체360°의 비절개 고체입니다. 누락된 실제 터빈/씰/분사기는 조건부 경계로 표시하며 완성 엔진을 뜻하지 않습니다. 유체의 수학적 입출구/씰 인터페이스 cap과 표시 절개는 다릅니다. 자세한 포트 및 제외 부품은 E/F 감사를 확인하십시오.

원본 기준 SHA-256 `{old["source_blend_sha256"]}` · 현재 공통 입력 SHA-256 `{input_sha}`. C1–C4 원본은 보존합니다. 이 작업에서는 GitHub push/게시를 하지 않습니다. 팀의 실제 생성 설정과 파일 소유권은 [TEAM_KO.md](TEAM_KO.md)에 기록했습니다.
'''
    (ROOT / "README_KO.md").write_text(readme)
    alternatives = '''# 대안 선택 기록

| 선택 | 채택/보류 이유 | 바뀌면 다시 평가할 사항 |
|---|---|---|
| 최소 변경안 D140/OD180 | 기존 패키징 유지의 비용/공간 영향을 비교하기 위한 후보. 짧은 방사부와 miter는 성능 위험 | 압력 회복/박리/분포/제조 모서리 및 재료 강도 |
| D160/OD254 확대 후보 | r3/r2=1.40과 유한한 복귀 굽힘 공간을 실제로 넣기 위함. 더 큰 head/동력 | 효율/터빈 매칭/중량/가공견적/회전강도 |
| OD230 확대 후보 기각 | r3=112mm, 굽힘, 케이스3mm를 동시에 수용하지 못함 | 반경/굽힘/날개 폭 중 변경하고 전체 재계산 |
| 무베인 디퓨저 우선 | 실측 분포/맵이 없을 때 베인 목과 입사각을 확정하지 않음 | 마찰/선회/박리/복귀 손실의 측정 및 냉간 CFD |
| 6° 베인 기각 | 낙관적 목의 sonic 용량도 목표 참조.27kg/s 미달 | 실제 법선 목, 선단/후단, 가용 Pt/Tt |
| 12° 베인 조건부 | 낙관적 면적은 늘지만 경계층/실제 목/입사각/맵 미정 | detailed profile→실측/검증 CFD, 필요하면 수·높이·각 변경 |
| 얇은 라이너/232홀 | 분배/냉각을 별도 변수로 만들고 면적/차압 장부를 닫기 위한 후보 | Cd 교정, 내측3mm공급 손실, 화염/열/냉각 검증 |
| 실제 터빈/분사기 상세 보류 | 임의 날개/구멍으로 성능을 확정하지 않음 | 실측 맵/분무자료/열 및 구조 검토 |

현재 선택은 제작 승인이나 순위 확정이 아니다. 명목 자립 근 미확보/CFD 미통과가 최종 성능 결론을 제한한다.
'''
    (HERE / "ALTERNATIVES_KO.md").write_text(alternatives)
    changes = [
        ["geometry", "half-display conceptual source", "full360 separate physical/cutaway/fluid", "C1-C4 untouched; display void excluded"],
        ["compressor", "symbolic blades; no map", "conditional meridional/metal-angle/normal-thickness loft", "no transferred HECC efficiency; mechanical hold"],
        ["scope", "C2 stage compressor PR", "S1-S2 impeller + S2-S3 diffuser/return", "avoid double loss"],
        ["package", "650/180/D140 mm conceptual", "minimal650/180/D140; enlarged650/254/D160", "real bend space; more power/uncertain manufacture"],
        ["combustor", "20 half-display holes / nominal40 full", "232 through-holes per candidate + cold feed and conditional closure", "Cd/uniform plenum and flame assumptions unvalidated"],
        ["fuel", "8 placeholders", "8 hollow stem positions; atomizer/manifold unresolved", "not complete fuel system"],
        ["backface", "not evaluated", "explicit clearance cavity/seal-interface candidate", "windage/leak/pressure/thermal/strength unresolved"],
        ["CFD", "C3 exhaust-only", "C5 S2-S3 transient3variantsx3grids", "all9failed; no whole-core/rotor/reacting validation"],
        ["acceptance", "historic30kg15m/s600s500kKRW", "historic targets distinguished from active analysis scope", "no invented acceleration or thrust requirement"],
    ]
    with (HERE / "changes_vs_C3.csv").open("w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["area", "before", "C5", "impact_limit"]); w.writerows(changes)
    test_plan = '''# 미해결 항목·확보할 데이터·다음 시험

이 목록은 미확보 입력과 완료 조건이다. 이번 묶음에서 시험을 실행했다고 주장하지 않는다. 수치/형상/실측 각각을 독립 판정한다. 실제 장치의 회전·연소 조건은 재료/구조/봉쇄/계측을 포함하는 별도 검토 후 정해야 하며 여기의 계산 rpm/TIT는 허용치가 아니다.

| 우선·입력 | 왜 필요한가 | 확보 방법과 기록 | 후속 판정 |
|---|---|---|---|
| 1 실제 회전체 재료·제조·공차 | 계산 head가 회전 강도/피로/열간 간극을 보장하지 않음 | 재료 증명, 3D 측정, FE 회전/열/고유진동, 밸런싱·봉쇄 검토, 외주 견적 | 회전체 사용 범위가 정해져야 회전 시험 조건 확정 |
| 1 S3→S4 선회/정압 전달 | C 잔류선회를 D 저속저장소로 전달하지 않아 약13–18kPa 암묵 회복이 생김 | 실제 방향/압력 traverse, 손실/벽토크를 포함한 회복·혼합 설계 및 홀 입구 crossflow망 | Pt/Tt 장부만의 근을 실제 유동 호환 근으로 승격하지 않음 |
| 1 원판 뒤 공동·베어링·씰 | 새 공간의 실제 seal CdA/풍손/열은 미정 | 공동 압력 포트·온도·누설 질량/축토크 계측, 씰/지지 형상 설계 | 2%누설/150W가 실제인지 교정하고 전체 재매칭 |
| 1 압축기 맵 | 현재 효율/slip/유량 범위가 가정 | 교정 질량유량·입구 total·S2/S3 rake/torque/N를 같은 위치/평균법으로 취득, 측정 불확도·열유입 보정 | 반복 운전점/초크·서지여유는 실물/비정상 자료로 판단 |
| 1 터빈/NGV 실제 용량·효율 | 고정 CdA/eta는 동일 N 실제 맵이 아님 | 공급자 맵 또는 승인된 냉간/가열 rig 계측; corrected N/flow/PR/T 정의 | 압축기/노즐/누설/aux와 자립점 재계산 |
| 2 디퓨저/복귀 분포 | 선회·비균일·박리/역류와 전압손 | 원주·span 압력/방향 rake, 동일 Pt/Tt/N/flow 비교; 계측 지지 손실 기록 | 최소/확대/베인 대안의 차이와 오차막대 |
| 2 CFD 안정성과 경계 | 현재 9건 모두 수치 실패 | 단순화한 직선 annulus→방사부→turn별로 경계/초기화/난류/비직교/출구 반사를 분리, analytic/검증된 공개 rig부터 수치 검증 | 각 단계 질량/열/관심량 수렴 후에만3격자/시간 민감도 |
| 2 홀 Cd·내측3mm공급 | Cd와 균일플리넘 가정이 분배를 바꿈 | 실제 라이너 coupon에서 Δp–flow–crossflow, annulus/홀 전후 정압·전압 | 실측 CdA와 공급망으로 분배/총압손 재계산 |
| 2 실제 연료·분사기 | stem은 atomizer가 아니며 유량정격은 SMD/증발을 보장하지 않음 | 연료 점도/밀도/LHV; 후압·Δp·온도별 유량/분무각/SMD·벽젖음 | 재순환/체류/증발/혼합 시간을 같은 조건에서 평가 |
| 3 연소·출구 패턴·벽 온도 | 냉간이나 평균 TIT로 안정/수명 검증 불가 | 승인된 hot rig의 lightoff/blowout/동압, exit traverse PF/최고T, 금속온도/열유속·손상 기록 | 실제 터빈 허용 분포/금속응력과 함께 판단 |
| 별도 임무·예산 | 과거 수치의 적용 여부 미확정 | 총질량/속도·운전시간/경사·가속/항력·구름저항 및 단일/3엔진 예산 재확인, 실견적 | 요구추력·출력·연료/배터리와 예산 합격 기준을 새로 정함 |

공기/연료·축동력·열·압력 측정은 센서 교정/위치/표본시간/반복/공분산을 포함해 불확도를 전파한다. 수지 폐합 잔차와 계측 정확도, CFD 공간/시간/반복 오차, 모델형식 오차는 분리한다. 임무 여유가 확정되면 허용 오차 예산을 계산 전에 다시 설정하고 변경 이력을 보존한다.
'''
    (HERE / "UNRESOLVED_AND_TESTS_KO.md").write_text(test_plan)
    version = {"generated_utc": now, "shared_revision": cfg["revision"], "shared_sha256": input_sha, "base_HEAD": old["head"], "source_blend_sha256": old["source_blend_sha256"], "local_only": True, "committed_or_pushed_by_task": False, "report_data_source": "02_system/results/results.json", "report_generator_sha256": sha(Path(__file__)), "interpretation": "conditional design/calculation package; no certified operating engine or successful C5 CFD"}
    write_json("08_integration/version.json", version)
    print(json.dumps({"revision": cfg["revision"], "shared_sha256": input_sha, "generated": ["README_KO.md", "DESIGN_REVIEW_KO.md", "08_integration/*"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
