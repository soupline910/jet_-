"""OFFLINE CONTRACT MODEL ONLY. No hardware interfaces or operating limits.

The model represents logical requests, never real fuel flow or actuator state.
Completion tags are synthetic events, not operating instructions or approvals.
"""

from dataclasses import dataclass, fields
from enum import Enum


class State(str, Enum):
    OFF = "OFF"
    INHIBITED = "INHIBITED"
    READY = "READY"
    PURGE = "PURGE"
    CRANK = "CRANK"
    IGNITION_PROVE = "IGNITION_PROVE"
    STABILIZE = "STABILIZE"
    RUN = "RUN"
    COOLDOWN = "COOLDOWN"
    FAULT_LATCH = "FAULT_LATCH"


class SensorStatus(str, Enum):
    UNKNOWN = "UNKNOWN"
    OK = "OK"
    LOST = "LOST"
    STALE = "STALE"
    IMPLAUSIBLE = "IMPLAUSIBLE"


SENSOR_NAMES = ("rpm", "temperature", "fuel_pressure", "lube", "voltage")


@dataclass(frozen=True)
class InputTags:
    rotor_envelope: bool = False
    thermal_envelope: bool = False
    fuel_envelope: bool = False
    lubrication_defined: bool = False
    electrical_defined: bool = False
    timing_defined: bool = False
    test_configuration_defined: bool = False


@dataclass(frozen=True)
class HardwareFlags:
    estop_released: bool = False
    circuit_continuity_ok: bool = False
    watchdog_healthy: bool = False
    overspeed_clear: bool = False
    temperature_trip_clear: bool = False
    undervoltage_clear: bool = False


@dataclass(frozen=True)
class CompletionTag:
    attempt_id: int
    phase: State


@dataclass(frozen=True)
class Frame:
    power: bool = False
    input_tags: InputTags = InputTags()
    hardware: HardwareFlags = HardwareFlags()
    sensors: tuple[SensorStatus, ...] = tuple(SensorStatus.UNKNOWN for _ in SENSOR_NAMES)
    lube_confirmed: bool = False
    fuel_closed_verified: bool = False
    rotor_stopped: bool = False
    thermal_safe: bool = False
    flame_confirmed: bool = False
    stage_timeout: bool = False
    arm: bool = False
    start: bool = False
    stop: bool = False
    reset: bool = False
    completion: CompletionTag | None = None


@dataclass(frozen=True)
class Snapshot:
    state: State
    attempt_id: int
    abstract_fuel_request: bool
    abstract_fuel_gate: bool
    independent_cut: bool
    auxiliary_required: bool
    reason: str


def independent_gate(request: bool, frame: Frame) -> bool:
    """Abstract independent series isolation, without physical valve dynamics."""
    return (request is True and frame.power is True
            and all(getattr(frame.hardware, f.name) is True
                    for f in fields(HardwareFlags)))


class Controller:
    FUEL_PHASES = frozenset({State.IGNITION_PROVE, State.STABILIZE, State.RUN})
    ACTIVE_PHASES = frozenset({State.READY, State.PURGE, State.CRANK,
                               State.IGNITION_PROVE, State.STABILIZE, State.RUN})

    def __init__(self):
        self.attempt_id = 0
        self.state = State.OFF
        self.fault_latched = False
        self._was_powered = False
        self._last_arm = False
        self._last_start = False
        self._last_reset = False

    @staticmethod
    def _design_valid(frame: Frame) -> bool:
        return all(getattr(frame.input_tags, f.name) is True for f in fields(InputTags))

    @staticmethod
    def _sensors_valid(frame: Frame) -> bool:
        return (len(frame.sensors) == len(SENSOR_NAMES)
                and all(status is SensorStatus.OK for status in frame.sensors))

    @staticmethod
    def _hardware_valid(frame: Frame) -> bool:
        return independent_gate(True, frame)

    def _precheck(self, frame: Frame) -> bool:
        return (self._design_valid(frame) and self._sensors_valid(frame)
                and self._hardware_valid(frame) and frame.lube_confirmed
                and frame.fuel_closed_verified and frame.rotor_stopped
                and frame.thermal_safe and not frame.stop and not frame.reset)

    def _snapshot(self, frame: Frame, reason: str) -> Snapshot:
        request = (self.state in self.FUEL_PHASES and not self.fault_latched)
        hardware_clear = self._hardware_valid(frame)
        return Snapshot(
            self.state, self.attempt_id, request,
            independent_gate(request, frame), not hardware_clear,
            (self.state in {State.PURGE, State.CRANK, State.IGNITION_PROVE,
                            State.STABILIZE, State.RUN}
             or not (frame.rotor_stopped and frame.thermal_safe)), reason,
        )

    def _fault(self, frame: Frame, reason: str) -> Snapshot:
        self.fault_latched = True
        self.state = State.FAULT_LATCH
        return self._snapshot(frame, reason)

    def step(self, frame: Frame) -> Snapshot:
        """Consume one synthetic event; a step has no wall-clock duration."""
        arm_edge = frame.arm and not self._last_arm
        start_edge = frame.start and not self._last_start
        reset_edge = frame.reset and not self._last_reset
        self._last_arm, self._last_start, self._last_reset = (
            frame.arm, frame.start, frame.reset)

        if frame.power is not True:
            if self.state in self.ACTIVE_PHASES or self.state == State.COOLDOWN:
                self.fault_latched = True
            self._was_powered = False
            self.state = State.OFF
            return self._snapshot(frame, "POWER_OFF")

        if not self._was_powered:
            self._was_powered = True
            self.state = State.FAULT_LATCH if self.fault_latched else State.INHIBITED
            return self._snapshot(frame, "BOOT_COMMANDS_CONSUMED")

        if self.state in self.ACTIVE_PHASES:
            if not self._hardware_valid(frame):
                return self._fault(frame, "INDEPENDENT_CHAIN_TRIP")
            if not self._design_valid(frame):
                return self._fault(frame, "DESIGN_INPUT_INVALID")
            if not self._sensors_valid(frame):
                return self._fault(frame, "REQUIRED_SENSOR_INVALID")
            if not frame.lube_confirmed:
                return self._fault(frame, "LUBRICATION_UNCONFIRMED")
            if frame.stage_timeout:
                return self._fault(frame, "STAGE_TIMEOUT")
            if self.state in {State.STABILIZE, State.RUN} and not frame.flame_confirmed:
                return self._fault(frame, "FLAME_LOSS")
            if self.state in {State.READY, State.PURGE, State.CRANK} and not frame.fuel_closed_verified:
                return self._fault(frame, "PRE_FUEL_ISOLATION_UNCONFIRMED")
            if frame.reset:
                return self._fault(frame, "RESET_DURING_ACTIVE_PHASE")

        if self.fault_latched:
            self.state = State.FAULT_LATCH
            if (reset_edge and not frame.start and not frame.arm and not frame.stop
                    and self._design_valid(frame) and self._sensors_valid(frame)
                    and self._hardware_valid(frame) and frame.lube_confirmed
                    and frame.fuel_closed_verified and frame.rotor_stopped
                    and frame.thermal_safe and not frame.stage_timeout):
                self.fault_latched = False
                self.state = State.INHIBITED
                return self._snapshot(frame, "RESET_TO_INHIBITED_ONLY")
            return self._snapshot(frame, "FAULT_REMAINS_LATCHED")

        if frame.stop and self.state in self.ACTIVE_PHASES:
            self.state = State.COOLDOWN
            return self._snapshot(frame, "NORMAL_STOP_FUEL_OFF")

        if self.state == State.COOLDOWN:
            if frame.rotor_stopped and frame.thermal_safe and frame.fuel_closed_verified:
                self.state = State.INHIBITED
                return self._snapshot(frame, "COOLDOWN_EVIDENCE_COMPLETE")
            return self._snapshot(frame, "COOLDOWN_EVIDENCE_INCOMPLETE")

        if self.state == State.INHIBITED:
            if arm_edge and self._precheck(frame):
                self.state = State.READY
                return self._snapshot(frame, "PRECHECK_COMPLETE")
            return self._snapshot(frame, "START_INHIBITED")

        if self.state == State.READY:
            if start_edge and not frame.reset:
                self.attempt_id += 1
                self.state = State.PURGE
                return self._snapshot(frame, "NEW_SYNTHETIC_ATTEMPT")
            return self._snapshot(frame, "WAIT_FRESH_START_EDGE")

        tag = frame.completion
        matches = (tag is not None and tag.attempt_id == self.attempt_id
                   and tag.phase == self.state)
        next_phase = {
            State.PURGE: State.CRANK,
            State.CRANK: State.IGNITION_PROVE,
            State.IGNITION_PROVE: State.STABILIZE,
            State.STABILIZE: State.RUN,
        }
        if matches and self.state in next_phase:
            if self.state == State.IGNITION_PROVE and not frame.flame_confirmed:
                return self._snapshot(frame, "WAIT_IGNITION_PROOF")
            self.state = next_phase[self.state]
            return self._snapshot(frame, "MATCHING_SYNTHETIC_STAGE_EVENT")

        return self._snapshot(frame, "WAIT_MATCHING_SYNTHETIC_EVENT")
