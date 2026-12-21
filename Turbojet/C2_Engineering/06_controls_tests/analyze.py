"""Reproduce calculations and OFFLINE logic evidence inside this folder only.

There is no real-time loop, hardware interface, engine schedule or numerical
engine operating limit. All dimensional examples are explicitly hypothetical.
"""

import csv
import dataclasses
import io
import json
import math
from pathlib import Path
import unittest

from state_contract import (
    CompletionTag, Controller, Frame, HardwareFlags, InputTags,
    SENSOR_NAMES, SensorStatus, State, independent_gate,
)

BASE = Path(__file__).resolve().parent


def write_csv(name, rows):
    with (BASE / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def synthetic_frame(**changes):
    base = Frame(
        power=True,
        input_tags=InputTags(**{f.name: True for f in dataclasses.fields(InputTags)}),
        hardware=HardwareFlags(**{f.name: True for f in dataclasses.fields(HardwareFlags)}),
        sensors=tuple(SensorStatus.OK for _ in SENSOR_NAMES),
        lube_confirmed=True, fuel_closed_verified=True,
        rotor_stopped=True, thermal_safe=True,
    )
    return dataclasses.replace(base, **changes)


def synthetic_run_controller(target=State.RUN):
    ctrl = Controller()
    ctrl.step(synthetic_frame())
    ctrl.step(synthetic_frame(arm=True))
    ctrl.step(synthetic_frame(start=True))
    for phase, result in ((State.PURGE, State.CRANK), (State.CRANK, State.IGNITION_PROVE),
                          (State.IGNITION_PROVE, State.STABILIZE), (State.STABILIZE, State.RUN)):
        ctrl.step(synthetic_frame(completion=CompletionTag(ctrl.attempt_id, phase),
                                 flame_confirmed=phase in {State.IGNITION_PROVE, State.STABILIZE}))
        if result == target:
            return ctrl
    raise AssertionError(target)


def logic_artifacts():
    rows = []
    for state in (State.IGNITION_PROVE, State.STABILIZE, State.RUN):
        for index, name in enumerate(SENSOR_NAMES):
            for status in (SensorStatus.LOST, SensorStatus.STALE,
                           SensorStatus.IMPLAUSIBLE, SensorStatus.UNKNOWN):
                ctrl = synthetic_run_controller(state)
                sensor_states = list(synthetic_frame().sensors)
                sensor_states[index] = status
                snap = ctrl.step(synthetic_frame(sensors=tuple(sensor_states), flame_confirmed=True))
                assert snap.state == State.FAULT_LATCH and not snap.abstract_fuel_gate
                rows.append({"scope": "OFFLINE_SYNTHETIC_ONLY", "initial_state": state.value,
                             "injected_sensor": name, "injected_status": status.value,
                             "final_state": snap.state.value,
                             "abstract_fuel_request": int(snap.abstract_fuel_request),
                             "abstract_fuel_gate": int(snap.abstract_fuel_gate),
                             "reason": snap.reason})
    write_csv("sensor_fault_matrix.csv", rows)

    hardware_rows = []
    for state in (State.IGNITION_PROVE, State.STABILIZE, State.RUN):
        for field in dataclasses.fields(HardwareFlags):
            hw = dataclasses.replace(synthetic_frame().hardware, **{field.name: False})
            frame = synthetic_frame(hardware=hw, flame_confirmed=True)
            assert not independent_gate(True, frame)
            ctrl = synthetic_run_controller(state)
            snap = ctrl.step(frame)
            assert not snap.abstract_fuel_gate and snap.state == State.FAULT_LATCH
            hardware_rows.append({"scope": "OFFLINE_SYNTHETIC_ONLY", "initial_state": state.value,
                                  "injected_hardware_flag_false": field.name,
                                  "forced_request_test_result": int(independent_gate(True, frame)),
                                  "final_state": snap.state.value,
                                  "abstract_fuel_gate": int(snap.abstract_fuel_gate)})
    write_csv("independent_fault_matrix.csv", hardware_rows)

    ctrl = Controller()
    trace = []

    def event(name, **changes):
        snap = ctrl.step(synthetic_frame(**changes))
        trace.append({"scope": "OFFLINE_SYNTHETIC_ONLY", "step_index_no_time_unit": len(trace),
                      "synthetic_event": name, "attempt_id": snap.attempt_id,
                      "state": snap.state.value,
                      "abstract_fuel_request": int(snap.abstract_fuel_request),
                      "abstract_fuel_gate": int(snap.abstract_fuel_gate),
                      "independent_cut": int(snap.independent_cut),
                      "auxiliary_required": int(snap.auxiliary_required), "reason": snap.reason})

    event("boot")
    event("arm_edge", arm=True)
    event("fresh_start_edge", start=True)
    for phase in (State.PURGE, State.CRANK, State.IGNITION_PROVE, State.STABILIZE):
        event(f"synthetic_{phase.value}_complete",
              completion=CompletionTag(ctrl.attempt_id, phase),
              flame_confirmed=phase in {State.IGNITION_PROVE, State.STABILIZE})
    event("run_no_seconds_simulated", flame_confirmed=True)
    states = list(synthetic_frame().sensors)
    states[0] = SensorStatus.LOST
    event("rpm_sensor_lost", sensors=tuple(states), flame_confirmed=True,
          rotor_stopped=False, thermal_safe=False)
    event("start_while_fault_latched", start=True, flame_confirmed=True)
    event("reset_to_inhibited", reset=True)
    write_csv("simulation_trace.csv", trace)
    return {"sensor_injection_rows": len(rows), "independent_injection_rows": len(hardware_rows),
            "trace_rows": len(trace), "physical_ECU_verified": False,
            "real_time_deadline_verified": False, "real_actuator_verified": False,
            "operating_limits_supplied": False}


def calculations():
    mass, speed, rho, gravity = 30.0, 15.0, 1.225, 9.81
    scenarios = []
    for name, crr, cda in (("shared_baseline_assumptions", 0.02, 0.30),
                           ("shared_low_drag_assumptions", 0.01, 0.10)):
        rolling = crr * mass * gravity
        aero = 0.5 * rho * cda * speed**2
        scenarios.append({"basis": "ASSUMPTIONS_NOT_MEASUREMENTS", "scenario": name,
                          "mass_kg": mass, "speed_m_s": speed, "Crr": crr,
                          "CdA_m2": cda, "rho_kg_m3": rho, "g_m_s2": gravity,
                          "rolling_N": rolling, "aero_N": aero, "hold_N": rolling+aero,
                          "uniform_30s_accel_example_end_N": rolling+aero+mass*speed/30})
    assert math.isclose(scenarios[0]["hold_N"], 47.22975, abs_tol=1e-10)
    assert math.isclose(scenarios[0]["uniform_30s_accel_example_end_N"], 62.22975, abs_tol=1e-10)
    assert math.isclose(scenarios[1]["hold_N"], 16.72425, abs_tol=1e-10)
    write_csv("load_examples.csv", scenarios)

    force_components = {"calibration": .10, "repeatability": .10,
                        "alignment_mount": .10, "thermal_zero": .10, "hose_cable": .10}
    force_uc = math.sqrt(sum(x*x for x in force_components.values()))
    force_U = 2 * force_uc

    # Independent synthetic input uncertainties. Real covariance must be included.
    sensitivities = {"mass_kg": gravity*.02, "Crr": mass*gravity,
                     "rho_kg_m3": .5*.30*speed**2,
                     "CdA_m2": .5*rho*speed**2,
                     "ground_speed_m_s": rho*.30*speed,
                     "wind_m_s": rho*.30*speed,
                     "slope_rad_small_angle": mass*gravity,
                     "acceleration_m_s2": mass}
    standard_inputs = {"mass_kg": .05, "Crr": .002, "rho_kg_m3": .020,
                       "CdA_m2": .020, "ground_speed_m_s": .050,
                       "wind_m_s": .200, "slope_rad_small_angle": .0005,
                       "acceleration_m_s2": .010}
    contributions = {name: sensitivities[name]*value for name, value in standard_inputs.items()}
    demand_uc = math.sqrt(sum(x*x for x in contributions.values()))
    margin_mean = 50.0-scenarios[0]["hold_N"]
    margin_U = 2*math.sqrt(force_uc**2+demand_uc**2)

    flow_examples = []
    for interval in (10.0, 60.0):
        mdot = .003  # kg/s; illustrative bench arithmetic, not engine fuel rate.
        delta_mass = mdot*interval
        u_endpoint = .0005
        u_interval = .005
        u_flow = math.sqrt(2*u_endpoint**2/interval**2
                           + (delta_mass/interval**2*u_interval)**2)
        flow_examples.append({"basis": "HYPOTHETICAL_GRAVIMETRIC_EXAMPLE",
                              "mdot_kg_s": mdot, "interval_s": interval,
                              "delta_mass_kg": delta_mass,
                              "u_each_endpoint_kg": u_endpoint,
                              "u_interval_s": u_interval, "U_mdot_kg_s_k2": 2*u_flow,
                              "U_relative_percent_k2": 200*u_flow/mdot,
                              "meets_proposed_2_percent_mean_flow_target": 2*u_flow/mdot <= .02})
    write_csv("flow_uncertainty_examples.csv", flow_examples)

    time_U = 2*math.sqrt((600*20e-6/math.sqrt(3))**2+2*(.001/math.sqrt(3))**2)
    example_speed_guard = 15.0+.10+.5*.05/2
    return {"load_scenarios": scenarios, "minimum_qualified_travel_m": 15.0*600,
            "force_range_example": {"basis": "PROVISIONAL_ACQUISITION_ONLY_NOT_LOAD_RATING",
                                    "predicted_end_force_N": scenarios[0]["uniform_30s_accel_example_end_N"],
                                    "headroom_factor_assumption": 1.5,
                                    "required_example_positive_range_N": 1.5*scenarios[0]["uniform_30s_accel_example_end_N"],
                                    "candidate_example_range_N": [-100, 100],
                                    "actual_range_selection_blocked": True},
            "uncertainty_examples": {
                "basis": "ALL_COMPONENT_VALUES_ARE_EXAMPLE_ALLOCATIONS_NOT_CALIBRATION_RESULTS",
                "k": 2, "covariances_assumed_zero_for_examples": True,
                "force_standard_components_N": force_components,
                "force_uc_N": force_uc, "force_U_N": force_U,
                "demand_standard_inputs": standard_inputs,
                "demand_sensitivity_contributions_N": contributions,
                "demand_uc_N": demand_uc, "demand_U_N": 2*demand_uc,
                "hypothetical_measured_moving_thrust_N": 50.0,
                "hypothetical_thrust_minus_demand_mean_N": margin_mean,
                "hypothetical_margin_U_N": margin_U,
                "hypothetical_margin_lower_N": margin_mean-margin_U,
                "gravimetric_flow": flow_examples,
                "duration_clock_example": {"bounded_clock_error_ppm": 20,
                                           "bounded_each_trigger_error_s": .001,
                                           "uniform_distribution_assumed": True,
                                           "U_duration_s_k2": time_U,
                                           "speed_boundary_and_sensor_delay_not_included": True},
                "speed_between_samples_example": {"U_speed_m_s": .10,
                                                  "max_sample_gap_s": .05,
                                                  "hypothetical_absolute_accel_bound_m_s2": .5,
                                                  "required_measured_speed_m_s": example_speed_guard,
                                                  "actual_accel_bound_verified": False}}}


def registry():
    items = [
        ("CT01", "ECU·ADC·리셋안전 드라이버", "onboard", "control"),
        ("CT02", "독립 차단감시·래치·E-stop 회로", "onboard", "control"),
        ("CT03", "독립 RPM 감지 포함 2계통", "onboard", "control"),
        ("CT04", "온도 프로브·CJC·절연 입력", "onboard", "control"),
        ("CT05", "연료·챔버·윤활 압력 감지", "onboard", "fuel_lube_control_shared"),
        ("CT06", "연료 유량 계측·어댑터", "onboard_if_carried", "fuel_control_shared"),
        ("CT07", "정상닫힘 연료 차단밸브 2기능·펌프 차단", "onboard", "fuel_control_shared"),
        ("CT08", "퓨즈·배선·커넥터·케이스·EMI 대책", "onboard", "control"),
        ("CT09", "로컬 저장·속도·거리 계측", "onboard", "vehicle_control_shared"),
        ("CT10", "기동·제어·냉각/윤활용 전원", "onboard", "power_control_shared"),
        ("CT11", "고정 시험대·방호·로드 경로 설치", "ground_only_if_confirmed", "rotor_test_shared"),
        ("CT12", "전용 프로브·지그·캘리브레이션 소모품", "mixed", "test"),
        ("CT13", "시험 연료·오일·시험장/운반·재교정", "not_initial_onboard_unless_filled", "test_shared"),
    ]
    rows = [{"item_id": ident, "item": label, "cost_KRW": "",
             "onboard_mass_kg": "", "deployment": deploy, "cost_owner": owner,
             "basis": "UNSELECTED_UNQUOTED_NOT_ZERO", "verified_loan": False}
            for ident, label, deploy, owner in items]
    for ident, label in (("LN01", "기존 DAQ·로드셀·증폭기"),
                         ("LN02", "기존 기준저울·온도/압력 교정장비·오실로스코프")):
        rows.append({"item_id": ident, "item": label, "cost_KRW": 0,
                     "onboard_mass_kg": 0, "deployment": "ground_only_assumption",
                     "cost_owner": "school_loan_if_documented",
                     "basis": "UNCONFIRMED_ZERO_INCREMENTAL_LOAN_ASSUMPTION_ONLY",
                     "verified_loan": False})
    write_csv("cost_mass_register.csv", rows)
    return {"control_items_priced": False, "school_loan_confirmed": False,
            "zero_incremental_loan_cost_assumed_KRW": 0,
            "ground_only_borrowed_mass_on_cart_assumed_kg": 0,
            "control_total_cost_KRW": None, "control_onboard_mass_kg": None,
            "unknown_items_cannot_be_counted_as_zero": True,
            "shared_costs_require_single_owner_to_avoid_double_counting": True}


def main():
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.discover(str(BASE), pattern="test_*.py")
    outcome = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    (BASE / "verification.log").write_text(stream.getvalue(), encoding="utf-8")
    if not outcome.wasSuccessful():
        print(stream.getvalue())
        raise SystemExit(1)
    result = {
        "schema_version": "1.0",
        "review_date_KST": "2026-10-21",
        "scope": "C2_CONTROLS_MEASUREMENT_TEST_SPEC_AND_OFFLINE_LOGIC_ONLY",
        "requirements": {"initial_total_mass_kg": 30, "target_speed_m_s": 15,
                         "qualified_duration_s": 600, "total_budget_KRW": 500000,
                         "acceleration_time_s": None, "speed_tolerance_m_s": None},
        "actual_physical_evidence": {"cold_system_test_performed": False,
                                     "rotor_test_performed": False,
                                     "heated_powered_test_performed": False,
                                     "endurance_test_performed": False,
                                     "moving_test_performed": False,
                                     "physical_ECU_test_performed": False,
                                     "all_user_requirements_simultaneously_proven": False},
        "missing_operating_inputs": {"rpm_limit": None, "rpm_acceleration_limit": None,
                                     "TIT_limit_K": None, "EGT_limit_K": None,
                                     "pump_flow_pressure_map": None,
                                     "injector_delta_p_requirement_Pa": None,
                                     "verified_lubrication_limits": None,
                                     "physical_shutdown_deadline_s": None,
                                     "start_fuel_schedule": None},
        "actual_start_specification_status": "INHIBITED_MISSING_ENGINEERING_INPUTS",
        "simulation": {"unittest_methods": outcome.testsRun,
                       "failures": len(outcome.failures), "errors": len(outcome.errors),
                       **logic_artifacts()},
        "calculations": calculations(),
        "cost_mass": registry(),
        "qualification_evidence_status": "UNPROVEN",
        "source_register": "sources.md",
    }
    (BASE / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n",
                                       encoding="utf-8")
    print(json.dumps({"unittest_methods_passed": outcome.testsRun,
                      "sensor_fault_rows": result["simulation"]["sensor_injection_rows"],
                      "independent_fault_rows": result["simulation"]["independent_injection_rows"],
                      "actual_engine_start": result["actual_start_specification_status"],
                      "physical_performance_proven": False}, ensure_ascii=False))


if __name__ == "__main__":
    main()
