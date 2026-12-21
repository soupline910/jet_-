#!/usr/bin/env python3
"""C2 cart load calculations. Standard library only; no hardware test data.

Run: python /workspace/work/turbojet_c2/01_load/reproduce.py --check
Optional filled budget: --budget /absolute/path/to/copied_budget.csv
All generated files are written next to this script, never to the engine repo.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

OUT = Path(__file__).resolve().parent
M0 = 30.0
G = 9.81
RHO = 1.225
V = 15.0
HOLD = 600.0
CRR = 0.02
CDA = 0.30


def load(m_kg=M0, v_mps=V, crr=CRR, cda_m2=CDA, headwind_mps=0.0,
         a_mps2=0.0, rotational_equiv_mass_kg=0.0, grade=0.0):
    """Positive grade is uphill; positive wind is headwind.

    CdA is for longitudinal relative flow only. Crosswind/yaw dependence is
    intentionally not represented by this one dimensional model.
    Rotational equivalent mass is sum(I_i/r_i**2), added only to inertia.
    Engine net thrust already includes its ingestion momentum (ram drag).
    """
    if min(m_kg, v_mps, crr, cda_m2, rotational_equiv_mass_kg) < 0:
        raise ValueError("Mass, ground speed, coefficients and wheel inertia must be nonnegative")
    theta = math.atan(grade)
    vrel = v_mps + headwind_mps
    rr = crr * m_kg * G * math.cos(theta)
    aero = 0.5 * RHO * cda_m2 * vrel * abs(vrel)
    slope = m_kg * G * math.sin(theta)
    inertia = (m_kg + rotational_equiv_mass_kg) * a_mps2
    total = rr + aero + slope + inertia
    return dict(rolling_N=rr, aerodynamic_N=aero, grade_N=slope,
                inertia_N=inertia, required_net_thrust_N=total,
                useful_cart_power_W=total * v_mps)


def minimum_thrust_N(resistance_estimate_N, resistance_expanded_uncertainty_N,
                     mass_upper_kg, rotational_equiv_mass_upper_kg, a_required_mps2,
                     boundary_correction_N, boundary_correction_uncertainty_N):
    """Required upper bound, once all uncertainties/envelopes are justified.

    R is the measured road load at the same speed/environment/boundary.
    Positive correction means hot operating cart requires more thrust than
    the measured cold cart. Grade must already be in R or added explicitly.
    This simple bound assumes nonnegative acceleration and no double-counted
    uncertainty terms. Its coverage probability is NOT assigned here.
    """
    if min(resistance_expanded_uncertainty_N, mass_upper_kg,
           rotational_equiv_mass_upper_kg, a_required_mps2,
           boundary_correction_uncertainty_N) < 0:
        raise ValueError("Bounds and required acceleration must be nonnegative")
    return (resistance_estimate_N + resistance_expanded_uncertainty_N
            + boundary_correction_N + boundary_correction_uncertainty_N
            + (mass_upper_kg + rotational_equiv_mass_upper_kg) * a_required_mps2)


def tow_resistance_N(force_N, tow_angle_deg, m_kg, rotational_equiv_mass_kg,
                     a_mps2, grade):
    """Returns total resistance incl. aero/rolling but excluding grade.

    Tow angle must be zero for direct extrapolation to an untowed cart;
    a nonzero angle changes wheel normal loads and requires a separate
    correction. This equation alone does not supply that correction.
    """
    return (force_N * math.cos(math.radians(tow_angle_deg))
            - (m_kg + rotational_equiv_mass_kg) * a_mps2
            - m_kg * G * math.sin(math.atan(grade)))


def coastdown_resistance_N(m_kg, rotational_equiv_mass_kg, a_mps2, grade):
    """Signed a=dv/dt, normally negative. R excludes grade after correction."""
    return (-(m_kg + rotational_equiv_mass_kg) * a_mps2
            - m_kg * G * math.sin(math.atan(grade)))


def write_csv(name, rows, columns=None):
    if not rows and not columns:
        raise ValueError("Explicit columns needed for an empty table")
    with (OUT / name).open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=columns or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def make_mass_template():
    # Total row masses, not per-unit masses, are used by evaluate_budget.
    definitions = [
        ("D01", "카트 프레임·데크·조향 구조", "dry", "카트", "바퀴·제동·엔진 장착부 제외; 기존 7.596kg 받침은 카트 확정품이 아님"),
        ("D02", "바퀴·타이어·허브·베어링·축", "dry", "카트", "전체 수량 합계; 54km/h 정격 근거와 회전관성 별도"),
        ("D03", "주·비상 제동 장치", "dry", "카트/제어", "액추에이터·디스크·케이블/배관·전원 중복 여부 확인"),
        ("D04", "완성 엔진 건조 질량", "dry", "엔진", "케이싱·회전체·내부 매니폴드·베어링 포함; 외부 장치 포함 경계를 명시"),
        ("D05", "엔진 장착·열 차폐·검증된 방호", "dry", "카트/구조", "장착 볼트·브래킷 포함; 차폐가 파편 방호를 입증하지는 않음"),
        ("D06", "빈 연료 탱크·캡·벤트·고정부", "dry", "연료", "연료 질량 제외; 실제 용량·연료 적합성과 고정 방식 근거"),
        ("D07", "외부 연료 펌프·필터·밸브·배관", "dry", "연료", "엔진 건조 질량에 포함된 부품과 중복 금지"),
        ("D08", "윤활 계통 건조 부품", "dry", "엔진/연료", "별도 윤활계 없으면 N/A와 경계 근거; 혼합유는 연료에 한 번만 계상"),
        ("D09", "시동·점화 장치", "dry", "제어", "주행 전 분리 장비인지 탑재 장비인지 명시"),
        ("D10", "배터리·전력 변환", "dry", "제어", "주행 중 연료 차단/제동/시동 전력 포함 경계"),
        ("D11", "ECU·센서·기록·통신·배선", "dry", "제어", "속도·온도·RPM·압력·차단 장치를 빠뜨리지 않음"),
        ("D12", "탑재 계측·추가 고정물", "dry", "시험/카트", "시험 중 탑재되는 계측기도 출발 총질량 포함"),
        ("D13", "기타 실제 탑재물", "dry", "통합", "짐/밸러스트/체결재 등; 미기입을 0kg로 처리하지 않음"),
        ("F01", "시동·예열에 소모될 연료", "fuel", "연료/엔진", "출발을 점화 전으로 정의한 보수적 회계; 실제 질량 기준시점 명시"),
        ("F02", "가속에 소모될 연료", "fuel", "연료/엔진", "가속시간 미지정; 선택한 속도궤적의 유량을 적분"),
        ("F03", "15m/s 600초 유지에 소모될 연료", "fuel", "연료/엔진", "일정 유량일 때만 600*유량; 그 외 실측/검증 곡선 적분"),
        ("F04", "감속·정지 절차에 소모될 연료", "fuel", "연료/제어", "차단 이후 잔류 추력과 회전 감속 포함 운전 시나리오"),
        ("F05", "종료 시 사용 가능한 잔여 연료", "fuel", "연료/통합", "임의 비율을 넣지 않음; 계획·제어·시험 근거로 확정"),
        ("F06", "탱크·배관의 사용할 수 없는 잔량", "fuel", "연료", "픽업/경사/가속/배관 기준의 사용불가량; 0으로 숨기지 않음"),
        ("L01", "별도 탑재 윤활유·기타 유체", "fluid", "엔진/연료", "연료 혼합유에 이미 계상되면 중복 금지; N/A 사유 필요"),
    ]
    columns = ["row_id", "item_ko", "category", "owner", "input_status",
               "quantity", "start_mass_kg", "after_hold_mass_kg",
               "after_stop_mass_kg", "x_start_m", "y_start_m", "z_start_m",
               "x_after_hold_m", "y_after_hold_m", "z_after_hold_m",
               "evidence", "notes"]
    rows = []
    for row_id, item, category, owner, notes in definitions:
        row = dict.fromkeys(columns, "")
        row.update(row_id=row_id, item_ko=item, category=category, owner=owner,
                   input_status="UNVERIFIED", quantity=1, notes=notes)
        rows.append(row)
    template = OUT / "mass_budget_template.csv"
    if not template.exists():
        write_csv(template.name, rows, columns)
    return rows


def evaluate_budget(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    missing = []
    unproven = []
    totals = {"start_mass_kg": 0.0, "after_hold_mass_kg": 0.0,
              "after_stop_mass_kg": 0.0}
    for row in rows:
        rid = row.get("row_id", "UNNAMED")
        for key in totals:
            s = row.get(key, "").strip()
            if not s:
                missing.append(f"{rid}.{key}")
                continue
            x = float(s)
            if x < 0 or not math.isfinite(x):
                raise ValueError(f"Invalid mass: {rid}.{key}")
            totals[key] += x
        if row.get("input_status") not in {"MEASURED", "VERIFIED_SOURCE", "N/A_JUSTIFIED"} or not row.get("evidence", "").strip():
            unproven.append(rid)
    all_filled = not missing
    return {
        "status": "UNPROVEN" if missing or unproven else ("MASS_LIMIT_MET" if totals["start_mass_kg"] <= M0 else "MASS_LIMIT_EXCEEDED"),
        "missing_mass_fields": missing,
        "unverified_or_unsourced_rows": unproven,
        "partial_known_subtotals_kg": totals,
        "complete_total_kg": totals if all_filled else None,
        "unallocated_start_mass_kg": M0 - totals["start_mass_kg"],
        "warning": "Known subtotal and unallocated mass are NOT proof that blank components fit. CG and mass phase checks remain independent."
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--budget", type=Path)
    args = parser.parse_args()
    base = load()
    low_drag = load(crr=0.01, cda_m2=0.10)
    grid = []
    for crr in [0.005, 0.01, 0.02, 0.03, 0.05]:
        for cda in [0.05, 0.10, 0.20, 0.30, 0.50]:
            grid.append(dict(Crr=crr, CdA_m2=cda, mass_kg=M0,
                             speed_mps=V, headwind_mps=0.0,
                             **load(crr=crr, cda_m2=cda),
                             evidence_status="ASSUMED_SENSITIVITY_NOT_MEASURED"))
    winds = []
    for w in [-5.0, 0.0, 5.0, 10.0]:
        winds.append(dict(headwind_mps=w, relative_air_speed_mps=V+w,
                          ground_speed_mps=V, **load(headwind_mps=w),
                          evidence_status="ASSUMED_SENSITIVITY_NOT_OPERATING_LIMIT"))
    accels = []
    for t in [5.0, 10.0, 30.0, 60.0, 120.0]:
        accels.append(dict(acceleration_time_s=t, uniform_acceleration_mps2=V/t,
                           acceleration_distance_m=0.5*V*t,
                           total_time_to_end_hold_s=t+HOLD,
                           distance_to_end_hold_m=0.5*V*t+V*HOLD,
                           **load(a_mps2=V/t),
                           evidence_status="EXAMPLE_NOT_ASSIGNED_REQUIREMENT;NO_WHEEL_INERTIA_OR_BURN_DURING_RAMP"))
    burns = []
    for rate_gps in [1.0, 2.0, 5.0, 10.0, 20.0]:
        burned = rate_gps * HOLD / 1000.0
        mf = M0 - burned
        burns.append(dict(hold_only_flow_gps=rate_gps, hold_fuel_burned_kg=burned,
                          end_mass_kg_if_hold_starts_at_30kg=mf,
                          max_other_start_mass_kg_before_startup_accel_reserve=mf,
                          hold_start_required_N=base["required_net_thrust_N"],
                          hold_end_required_N=load(m_kg=mf)["required_net_thrust_N"],
                          evidence_status="FLOW_ASSUMED_NOT_ENGINE_DATA;STARTUP_ACCEL_RESERVE_EXCLUDED"))
    wheels = []
    for diameter in [0.10, 0.15, 0.20, 0.30]:
        wheels.append(dict(diameter_m=diameter,
                           rpm_at_15mps=60*V/(math.pi*diameter),
                           revolutions_in_600s=V*HOLD/(math.pi*diameter),
                           required_tread_speed_kmh=3.6*V,
                           evidence_status="KINEMATICS_ONLY_NOT_A_WHEEL_SELECTION"))
    brakes = []
    for t in [2.0, 5.0, 10.0]:
        brakes.append(dict(constant_deceleration_time_s=t,
                           deceleration_mps2=V/t,
                           braking_distance_m=0.5*V*t,
                           translational_inertial_braking_force_N=M0*V/t,
                           translational_energy_J=0.5*M0*V**2,
                           evidence_status="EXAMPLE_NOT_OPERATING_LIMIT;NO_RESIDUAL_THRUST_OR_WHEEL_ROTATION"))
    template_rows = make_mass_template()
    budget_path = args.budget or (OUT / "mass_budget_template.csv")
    budget = evaluate_budget(budget_path)
    interface_fuel_examples = [{
        "candidate": "A_CONDITIONAL_CYCLE_FROM_ROOT",
        "hold_fuel_kg": 1.48,
        "hold_mean_flow_gps": 1.48/HOLD*1000,
        "max_other_mass_kg_before_other_fuel_phases": M0-1.48,
        "hold_end_load_N_if_hold_starts_at_30kg": load(m_kg=M0-1.48)["required_net_thrust_N"],
        "load_decrease_from_1_48kg_burn_N": CRR*G*1.48,
        "remaining_mass_if_7_596kg_frame_is_actually_carried_kg": M0-1.48-7.596,
        "evidence_status": "ROOT_SUPPLIED_CONDITIONAL_CALCULATION;NOT_HARDWARE_TEST;FRAME_NOT_SELECTED"
    }]
    for density_kg_per_L in [0.78, 0.80, 0.82]:
        fuel_L = 240/1000 * HOLD/60
        fuel_kg = fuel_L*density_kg_per_L
        interface_fuel_examples.append({
            "candidate": "JETCAT_P60_SE_COMPARISON_ONLY",
            "quoted_flow_ml_per_min_from_root": 240,
            "hold_fuel_volume_L": fuel_L,
            "assumed_density_kg_per_L": density_kg_per_L,
            "hold_fuel_kg": fuel_kg,
            "quoted_engine_mass_kg_from_root": 0.845,
            "quoted_static_thrust_N_from_root": 63,
            "max_other_mass_kg_before_other_fuel_phases": M0-fuel_kg,
            "max_remaining_mass_after_quoted_engine_and_hold_fuel_kg": M0-fuel_kg-0.845,
            "hold_end_load_N_if_hold_starts_at_30kg": load(m_kg=M0-fuel_kg)["required_net_thrust_N"],
            "evidence_status": "ROOT_REPORTED_MANUFACTURER_VALUES_NOT_REVERIFIED_BY_LOAD_ROLE;DENSITY_ASSUMED;NO_MOVING_THRUST_CLAIM;NOT_DIY"
        })
    results = {
        "scope": "REQUIREMENTS_AND_SENSITIVITY_ONLY;NO_HARDWARE_TEST;NOT_A_RELEASED_CART_DESIGN",
        "project_review_date_KST": "2026-10-21",
        "inputs": {"total_start_mass_kg": M0, "g_mps2": G, "air_density_kg_m3": RHO,
                   "target_ground_speed_mps": V, "target_ground_speed_kmh": 3.6*V,
                   "hold_duration_s": HOLD, "Crr_assumed": CRR, "CdA_assumed_m2": CDA,
                   "headwind_mps_assumed": 0.0, "grade_assumed": 0.0,
                   "wheel_rotational_equivalent_mass_assumed_kg_for_baseline": 0.0,
                   "acceleration_time_requirement_s": None,
                   "evidence": "TEAM_BRIEF_KO.md supplies target values and illustrative coefficients; none of the drag coefficients are measured."},
        "baseline": base,
        "low_drag_example": low_drag,
        "acceleration_30s_endpoint": load(a_mps2=V/30),
        "hold_distance_m": V*HOLD,
        "initial_translational_kinetic_energy_J": 0.5*M0*V**2,
        "hold_cart_work_J_if_mass_constant": base["required_net_thrust_N"]*V*HOLD,
        "local_sensitivities": {
            "dT_dCrr_N_per_unit": M0*G,
            "dT_dCdA_N_per_m2": 0.5*RHO*V**2,
            "dT_dheadwind_N_per_mps_at_zero_wind": RHO*CDA*V,
            "dT_dmass_N_per_kg_hold": CRR*G,
            "dT_drot_equiv_mass_N_per_kg_at_30s_ramp": V/30,
            "uphill_1percent_example": load(grade=0.01),
            "two_direction_average_with_5mps_steady_wind_N": (load(headwind_mps=5)["required_net_thrust_N"] + load(headwind_mps=-5)["required_net_thrust_N"])/2,
            "two_direction_average_wind_bias_N": 0.5*RHO*CDA*5**2,
        },
        "load_sensitivity": grid, "wind_sensitivity": winds,
        "acceleration_sensitivity": accels, "fuel_burn_sensitivity": burns,
        "wheel_kinematics": wheels, "braking_sensitivity": brakes,
        "interface_fuel_examples": interface_fuel_examples,
        "mass_budget": budget,
        "measurement_status": "NO_MEASURED_CART_RESISTANCE;NO_THRUST_SELECTION_CAN_BE_CLOSED",
        "simultaneous_requirements_status": {
            "30kg_complete_mass": "UNPROVEN",
            "15mps_for_600s": "UNPROVEN",
            "complete_build_under_KRW500000": "UNPROVEN;NO_PRICES_ESTIMATED_BY_LOAD_ROLE",
            "DIY_compressor": "NOT_VERIFIED_BY_LOAD_ROLE",
            "all_four_together": "UNPROVEN"
        },
        "required_other_owner_inputs": [
            "Installed net thrust vs airspeed/throttle/atmosphere, lower bound and 600s derating",
            "Fuel flow time history at startup, acceleration, cruise, shutdown; fluid density and unusable fuel",
            "Complete engine/fuel/control/containment dry masses with nonoverlapping boundaries",
            "Cart dimensions, full/empty CG, wheel inertia/rating, brake/steering test evidence",
            "Documented speed tolerance, wind/route envelope and uncertainty coverage for final acceptance"
        ],
        "template_rows": len(template_rows),
    }
    write_csv("load_sensitivity.csv", grid)
    write_csv("wind_sensitivity.csv", winds)
    write_csv("acceleration_sensitivity.csv", accels)
    write_csv("mass_burn_sensitivity.csv", burns)
    write_csv("wheel_kinematics.csv", wheels)
    write_csv("braking_sensitivity.csv", brakes)
    # Fuel interfaces have different fields, so use the union of field names.
    interface_columns = list(dict.fromkeys(k for row in interface_fuel_examples for k in row))
    write_csv("interface_fuel_examples.csv", interface_fuel_examples, interface_columns)
    with (OUT / "results.json").open("w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    if args.check:
        assert math.isclose(base["rolling_N"], 5.886, abs_tol=1e-12)
        assert math.isclose(base["aerodynamic_N"], 41.34375, abs_tol=1e-12)
        assert math.isclose(base["required_net_thrust_N"], 47.22975, abs_tol=1e-12)
        assert math.isclose(results["acceleration_30s_endpoint"]["required_net_thrust_N"], 62.22975, abs_tol=1e-12)
        assert math.isclose(low_drag["required_net_thrust_N"], 16.72425, abs_tol=1e-12)
        assert V*HOLD == 9000 and 0.5*M0*V**2 == 3375
        # Independent work-energy consistency for a cold, level, unpowered coastdown point.
        a = -base["required_net_thrust_N"] / M0
        assert math.isclose(coastdown_resistance_N(M0, 0, a, 0), base["required_net_thrust_N"], abs_tol=1e-12)
        assert math.isclose(tow_resistance_N(base["required_net_thrust_N"], 0, M0, 0, 0, 0), base["required_net_thrust_N"], abs_tol=1e-12)
        assert math.isclose(results["local_sensitivities"]["two_direction_average_with_5mps_steady_wind_N"] - base["required_net_thrust_N"], results["local_sensitivities"]["two_direction_average_wind_bias_N"], abs_tol=1e-12)
        assert all(math.isclose(x["rpm_at_15mps"]*HOLD/60, x["revolutions_in_600s"], abs_tol=1e-9) for x in wheels)
        assert len(grid) == 25 and len(winds) == 4 and len(accels) == 5
        # Template must remain unresolved; filling no masses cannot produce PASS.
        if args.budget is None:
            assert budget["status"] == "UNPROVEN"
        print("CALCULATION_CHECKS_PASS; no physical cart or engine validation performed")
    print(json.dumps({"hold_N": base["required_net_thrust_N"],
                      "30s_endpoint_N": results["acceleration_30s_endpoint"]["required_net_thrust_N"],
                      "distance_hold_m": V*HOLD, "mass_budget_status": budget["status"],
                      "output_dir": str(OUT)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
