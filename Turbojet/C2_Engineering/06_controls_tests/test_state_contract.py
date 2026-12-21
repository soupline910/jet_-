"""Tests exercise abstract logic only; no physical ECU or actuator is tested.

Fault injection must fail if fuel permission remains true, reset restarts,
old events advance a new attempt, or a missing design tag allows a start.
"""

import dataclasses
import itertools
import unittest

from state_contract import (
    CompletionTag, Controller, Frame, HardwareFlags, InputTags,
    SENSOR_NAMES, SensorStatus, State, independent_gate,
)


def nominal_frame(**changes):
    """Synthetic valid inputs, never a real engine configuration."""
    frame = Frame(
        power=True,
        input_tags=InputTags(**{f.name: True for f in dataclasses.fields(InputTags)}),
        hardware=HardwareFlags(**{f.name: True for f in dataclasses.fields(HardwareFlags)}),
        sensors=tuple(SensorStatus.OK for _ in SENSOR_NAMES),
        lube_confirmed=True,
        fuel_closed_verified=True,
        rotor_stopped=True,
        thermal_safe=True,
    )
    return dataclasses.replace(frame, **changes)


def reach(state):
    ctrl = Controller()
    ctrl.step(nominal_frame())  # Boot consumes any held command.
    if state == State.INHIBITED:
        return ctrl
    ctrl.step(nominal_frame(arm=True))
    if state == State.READY:
        return ctrl
    ctrl.step(nominal_frame(start=True))
    if state == State.PURGE:
        return ctrl
    for phase, target in (
        (State.PURGE, State.CRANK),
        (State.CRANK, State.IGNITION_PROVE),
        (State.IGNITION_PROVE, State.STABILIZE),
        (State.STABILIZE, State.RUN),
    ):
        ctrl.step(nominal_frame(
            completion=CompletionTag(ctrl.attempt_id, phase),
            flame_confirmed=phase in {State.IGNITION_PROVE, State.STABILIZE},
        ))
        if target == state:
            return ctrl
    raise AssertionError(f"unsupported fixture state: {state}")


class ContractTests(unittest.TestCase):
    def assert_fuel_off(self, snapshot):
        self.assertFalse(snapshot.abstract_fuel_request)
        self.assertFalse(snapshot.abstract_fuel_gate)

    def test_defaults_power_off_and_no_commands(self):
        snapshot = Controller().step(Frame())
        self.assertEqual(snapshot.state, State.OFF)
        self.assert_fuel_off(snapshot)

    def test_all_missing_input_tags_block_start(self):
        for field in dataclasses.fields(InputTags):
            with self.subTest(tag=field.name):
                ctrl = Controller()
                tags = dataclasses.replace(nominal_frame().input_tags, **{field.name: False})
                ctrl.step(nominal_frame(input_tags=tags))
                snapshot = ctrl.step(nominal_frame(input_tags=tags, arm=True, start=True))
                self.assertEqual(snapshot.state, State.INHIBITED)
                self.assert_fuel_off(snapshot)

    def test_unknown_or_incomplete_sensor_vector_blocks_arm(self):
        for sensors in [(), nominal_frame().sensors[:-1], Frame().sensors]:
            with self.subTest(sensors=sensors):
                ctrl = Controller()
                ctrl.step(nominal_frame())
                snapshot = ctrl.step(nominal_frame(sensors=sensors, arm=True))
                self.assertEqual(snapshot.state, State.INHIBITED)
                self.assert_fuel_off(snapshot)

    def test_healthy_sequence_needs_matching_completion_for_each_stage(self):
        for state in (State.READY, State.PURGE, State.CRANK):
            with self.subTest(state=state):
                ctrl = reach(state)
                snapshot = ctrl.step(nominal_frame())
                self.assertEqual(snapshot.state, state)
                self.assert_fuel_off(snapshot)
        snapshot = reach(State.RUN).step(nominal_frame(flame_confirmed=True))
        self.assertEqual(snapshot.state, State.RUN)
        self.assertTrue(snapshot.abstract_fuel_gate)

    def test_all_sensor_faults_remove_fuel_and_latch(self):
        for state, index, status in itertools.product(
            (State.IGNITION_PROVE, State.STABILIZE, State.RUN),
            range(len(SENSOR_NAMES)),
            (SensorStatus.LOST, SensorStatus.STALE, SensorStatus.IMPLAUSIBLE, SensorStatus.UNKNOWN),
        ):
            with self.subTest(state=state, sensor=SENSOR_NAMES[index], status=status):
                ctrl = reach(state)
                sensors = list(nominal_frame().sensors)
                sensors[index] = status
                snapshot = ctrl.step(nominal_frame(sensors=tuple(sensors), flame_confirmed=True))
                self.assertEqual(snapshot.state, State.FAULT_LATCH)
                self.assert_fuel_off(snapshot)
                self.assert_fuel_off(ctrl.step(nominal_frame(flame_confirmed=True, start=True)))

    def test_lubrication_unconfirmed_blocks_start_and_running_fuel(self):
        ctrl = Controller()
        ctrl.step(nominal_frame())
        snapshot = ctrl.step(nominal_frame(arm=True, lube_confirmed=False))
        self.assertEqual(snapshot.state, State.INHIBITED)
        self.assert_fuel_off(snapshot)
        ctrl = reach(State.RUN)
        snapshot = ctrl.step(nominal_frame(lube_confirmed=False, flame_confirmed=True))
        self.assertEqual(snapshot.state, State.FAULT_LATCH)
        self.assert_fuel_off(snapshot)

    def test_lost_design_tag_while_running_latches(self):
        ctrl = reach(State.RUN)
        tags = dataclasses.replace(nominal_frame().input_tags, fuel_envelope=False)
        snapshot = ctrl.step(nominal_frame(input_tags=tags, flame_confirmed=True))
        self.assertEqual(snapshot.state, State.FAULT_LATCH)
        self.assert_fuel_off(snapshot)

    def test_each_independent_fault_vetoes_even_stuck_on_request(self):
        for field in dataclasses.fields(HardwareFlags):
            with self.subTest(fault=field.name):
                hardware = dataclasses.replace(nominal_frame().hardware, **{field.name: False})
                frame = nominal_frame(hardware=hardware, flame_confirmed=True)
                self.assertFalse(independent_gate(True, frame))
                snapshot = reach(State.RUN).step(frame)
                self.assertEqual(snapshot.state, State.FAULT_LATCH)
                self.assert_fuel_off(snapshot)

    def test_power_loss_vetoes_stuck_on_request(self):
        self.assertFalse(independent_gate(True, nominal_frame(power=False)))

    def test_power_loss_and_restore_never_restart(self):
        ctrl = reach(State.RUN)
        self.assert_fuel_off(ctrl.step(nominal_frame(power=False, flame_confirmed=True)))
        snapshot = ctrl.step(nominal_frame(start=True, arm=True, flame_confirmed=True))
        self.assertEqual(snapshot.state, State.FAULT_LATCH)
        self.assert_fuel_off(snapshot)

    def test_normal_stop_removes_fuel_before_cooldown_complete(self):
        ctrl = reach(State.RUN)
        snapshot = ctrl.step(nominal_frame(stop=True, rotor_stopped=False,
                                           thermal_safe=False, flame_confirmed=True))
        self.assertEqual(snapshot.state, State.COOLDOWN)
        self.assertTrue(snapshot.auxiliary_required)
        self.assert_fuel_off(snapshot)

    def test_auxiliary_need_survives_power_loss_in_model(self):
        snapshot = reach(State.RUN).step(nominal_frame(power=False, rotor_stopped=False,
                                                     thermal_safe=False))
        self.assertTrue(snapshot.auxiliary_required)
        self.assert_fuel_off(snapshot)

    def test_motion_phases_always_flag_auxiliary_service_needed(self):
        for state in (State.CRANK, State.IGNITION_PROVE, State.STABILIZE, State.RUN):
            with self.subTest(state=state):
                snapshot = reach(state).step(nominal_frame(flame_confirmed=True))
                self.assertTrue(snapshot.auxiliary_required)

    def test_cooldown_requires_stopped_cool_and_closed_evidence(self):
        for changes in ({"rotor_stopped": False}, {"thermal_safe": False},
                        {"fuel_closed_verified": False}):
            with self.subTest(changes=changes):
                ctrl = reach(State.RUN)
                ctrl.step(nominal_frame(stop=True, rotor_stopped=False, thermal_safe=False,
                                       flame_confirmed=True))
                snapshot = ctrl.step(nominal_frame(**changes))
                self.assertEqual(snapshot.state, State.COOLDOWN)
                self.assert_fuel_off(snapshot)
        ctrl = reach(State.RUN)
        ctrl.step(nominal_frame(stop=True, rotor_stopped=False, flame_confirmed=True))
        snapshot = ctrl.step(nominal_frame())
        self.assertEqual(snapshot.state, State.INHIBITED)
        self.assert_fuel_off(snapshot)

    def test_reset_alone_clears_to_inhibited_without_fuel(self):
        ctrl = reach(State.RUN)
        ctrl.step(nominal_frame(stage_timeout=True, flame_confirmed=True))
        snapshot = ctrl.step(nominal_frame(reset=True))
        self.assertEqual(snapshot.state, State.INHIBITED)
        self.assert_fuel_off(snapshot)
        self.assert_fuel_off(ctrl.step(nominal_frame(start=True)))

    def test_reset_during_fuel_phase_cuts_fuel_and_cannot_clear_same_step(self):
        for state in (State.IGNITION_PROVE, State.STABILIZE, State.RUN):
            with self.subTest(state=state):
                ctrl = reach(state)
                snapshot = ctrl.step(nominal_frame(reset=True, flame_confirmed=True))
                self.assertEqual(snapshot.state, State.FAULT_LATCH)
                self.assert_fuel_off(snapshot)
                self.assertEqual(ctrl.step(nominal_frame(reset=True)).state, State.FAULT_LATCH)

    def test_unconfirmed_isolation_before_ignition_latches(self):
        for state in (State.READY, State.PURGE, State.CRANK):
            with self.subTest(state=state):
                snapshot = reach(state).step(nominal_frame(fuel_closed_verified=False))
                self.assertEqual(snapshot.state, State.FAULT_LATCH)
                self.assert_fuel_off(snapshot)

    def test_reset_rejected_if_start_held_or_unclosed_hot_or_moving(self):
        for changes in ({"start": True}, {"arm": True}, {"stop": True},
                        {"fuel_closed_verified": False}, {"thermal_safe": False},
                        {"rotor_stopped": False}):
            with self.subTest(changes=changes):
                ctrl = reach(State.RUN)
                ctrl.step(nominal_frame(stage_timeout=True, flame_confirmed=True))
                snapshot = ctrl.step(nominal_frame(reset=True, **changes))
                self.assertEqual(snapshot.state, State.FAULT_LATCH)
                self.assert_fuel_off(snapshot)

    def test_stop_wins_over_simultaneous_start_or_completion(self):
        ctrl = reach(State.CRANK)
        snapshot = ctrl.step(nominal_frame(stop=True, start=True,
            completion=CompletionTag(ctrl.attempt_id, State.CRANK)))
        self.assertEqual(snapshot.state, State.COOLDOWN)
        self.assert_fuel_off(snapshot)

    def test_active_fault_wins_over_reset_or_normal_stop(self):
        ctrl = reach(State.RUN)
        hardware = dataclasses.replace(nominal_frame().hardware, estop_released=False)
        snapshot = ctrl.step(nominal_frame(hardware=hardware, reset=True, stop=True,
                                           flame_confirmed=True))
        self.assertEqual(snapshot.state, State.FAULT_LATCH)
        self.assert_fuel_off(snapshot)

    def test_boot_consumes_held_arm_and_start(self):
        ctrl = Controller()
        for _ in range(3):
            snapshot = ctrl.step(nominal_frame(arm=True, start=True))
            self.assertEqual(snapshot.state, State.INHIBITED)
            self.assert_fuel_off(snapshot)

    def test_start_held_before_arm_does_not_start_after_arm(self):
        ctrl = Controller()
        ctrl.step(nominal_frame(start=True))
        snapshot = ctrl.step(nominal_frame(start=True, arm=True))
        self.assertEqual(snapshot.state, State.READY)
        snapshot = ctrl.step(nominal_frame(start=True))
        self.assertEqual(snapshot.state, State.READY)
        ctrl.step(nominal_frame())
        self.assertEqual(ctrl.step(nominal_frame(start=True)).state, State.PURGE)

    def test_old_attempt_or_wrong_stage_tag_cannot_advance(self):
        for tag in (CompletionTag(0, State.PURGE), CompletionTag(1, State.CRANK)):
            with self.subTest(tag=tag):
                ctrl = reach(State.PURGE)
                snapshot = ctrl.step(nominal_frame(completion=tag))
                self.assertEqual(snapshot.state, State.PURGE)
                self.assert_fuel_off(snapshot)

    def test_staging_timeout_removes_fuel(self):
        for state in (State.PURGE, State.CRANK, State.IGNITION_PROVE, State.STABILIZE):
            with self.subTest(state=state):
                snapshot = reach(state).step(nominal_frame(stage_timeout=True,
                                                          flame_confirmed=True))
                self.assertEqual(snapshot.state, State.FAULT_LATCH)
                self.assert_fuel_off(snapshot)

    def test_failed_ignition_does_not_advance_without_flame_confirmation(self):
        ctrl = reach(State.IGNITION_PROVE)
        snapshot = ctrl.step(nominal_frame(completion=CompletionTag(ctrl.attempt_id,
                                                                  State.IGNITION_PROVE)))
        self.assertEqual(snapshot.state, State.IGNITION_PROVE)
        snapshot = ctrl.step(nominal_frame(stage_timeout=True))
        self.assertEqual(snapshot.state, State.FAULT_LATCH)
        self.assert_fuel_off(snapshot)

    def test_flame_loss_after_ignition_latches(self):
        for state in (State.STABILIZE, State.RUN):
            with self.subTest(state=state):
                snapshot = reach(state).step(nominal_frame(flame_confirmed=False))
                self.assertEqual(snapshot.state, State.FAULT_LATCH)
                self.assert_fuel_off(snapshot)


if __name__ == "__main__":
    unittest.main()
