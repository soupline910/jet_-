"""Open-source cart demand-side dynamics model (MIT).

No compressor/turbine map, RPM, fuel controller or real-engine thrust prediction
exists here. Installed net thrust is an explicitly conditional force input.
The rolling-resistance model is for forward travel only; static friction and
reverse travel are outside its domain.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from typing import Any

import numpy as np
from scipy.integrate import solve_ivp

STATE_NAMES = (
    "distance_m", "speed_m_s", "allocated_fuel_remaining_kg",
    "thrust_work_J", "rolling_work_J", "drag_work_J", "grade_work_J", "mass_energy_term_J",
    "thrust_impulse_Ns", "rolling_impulse_Ns", "drag_impulse_Ns", "grade_impulse_Ns", "mass_momentum_term_Ns",
)


@dataclass(frozen=True)
class Parameters:
    nonconsumed_mass_kg: float = 30.0
    g_m_s2: float = 9.81
    rho_kg_m3: float = 1.225
    Crr: float = 0.02
    CdA_m2: float = 0.30
    wind_head_m_s: float = 0.0
    grade_rise_per_run: float = 0.0
    wheel_equivalent_mass_kg: float = 0.0
    linear_drag_Ns_m: float = 0.0
    allocated_mass_flow_kg_s: float = 0.0

    def __post_init__(self) -> None:
        for name in ("nonconsumed_mass_kg", "g_m_s2", "rho_kg_m3", "Crr", "CdA_m2",
                     "wheel_equivalent_mass_kg", "linear_drag_Ns_m", "allocated_mass_flow_kg_s"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be nonnegative")
        if self.nonconsumed_mass_kg <= 0:
            raise ValueError("positive nonconsumed mass required")

    @property
    def theta_rad(self) -> float:
        return math.atan(self.grade_rise_per_run)


@dataclass(frozen=True)
class ForceInput:
    kind: str
    constant_force_N: float | None = None
    target_speed_m_s: float | None = None
    cap_N: float | None = None
    gain_N_per_m_s: float = 30.0

    def value(self, speed: float, mass: float, p: Parameters) -> float:
        if self.kind == "CONDITIONAL_CONSTANT_INSTALLED_FORCE":
            if self.constant_force_N is None:
                raise ValueError("constant force missing")
            return self.constant_force_N
        if self.kind == "IDEAL_DEMAND_SIDE_SPEED_HOLD":
            if self.target_speed_m_s is None or self.cap_N is None:
                raise ValueError("target/cap missing")
            target_load = sum(resistance(self.target_speed_m_s, mass, p))
            requested = target_load + self.gain_N_per_m_s * (self.target_speed_m_s - speed)
            return min(self.cap_N, max(0.0, requested))
        raise ValueError(f"unsupported force input: {self.kind}")


def resistance(speed: float, mass: float, p: Parameters) -> tuple[float, float, float]:
    """Return rolling, signed aerodynamic+linear drag, and grade forces.

    Positive forces oppose forward travel. A tailwind faster than the cart gives
    a negative aerodynamic force. Rolling force is a forward-travel load and is
    applied from t=0 as a moving-limit approximation, not a stiction model.
    """
    relative = speed + p.wind_head_m_s
    rolling = p.Crr * mass * p.g_m_s2 * math.cos(p.theta_rad)
    drag = 0.5 * p.rho_kg_m3 * p.CdA_m2 * relative * abs(relative)
    drag += p.linear_drag_Ns_m * speed
    grade = mass * p.g_m_s2 * math.sin(p.theta_rad)
    return rolling, drag, grade


def rhs(p: Parameters, force: ForceInput):
    def evaluate(t: float, state: np.ndarray) -> np.ndarray:
        _, speed, fuel = state[:3]
        mass = p.nonconsumed_mass_kg + fuel
        rolling, drag, grade = resistance(float(speed), float(mass), p)
        thrust = force.value(float(speed), float(mass), p)
        acceleration = (thrust - rolling - drag - grade) / (mass + p.wheel_equivalent_mass_kg)
        mass_dot = -p.allocated_mass_flow_kg_s
        # Installed net force already contains the propulsion-system momentum
        # boundary. Do not add -v*dm/dt or an additional inlet ram-drag force.
        return np.array([
            speed, acceleration, mass_dot,
            thrust * speed, rolling * speed, drag * speed, grade * speed,
            0.5 * mass_dot * speed**2,
            thrust, rolling, drag, grade, mass_dot * speed,
        ], dtype=float)
    return evaluate


@dataclass
class Run:
    params: Parameters
    force: ForceInput
    solution: Any
    initial: np.ndarray
    solver_settings: dict

    @property
    def end_time(self) -> float:
        return float(self.solution.t[-1])

    def sample(self, interval_s: float = 0.1) -> dict[str, np.ndarray]:
        count = max(1, int(math.ceil(self.end_time / interval_s)))
        time = np.linspace(0.0, self.end_time, count + 1)
        y = self.solution.sol(time)
        mass = self.params.nonconsumed_mass_kg + y[2]
        forces = np.array([resistance(float(v), float(m), self.params)
                           for v, m in zip(y[1], mass)])
        thrust = np.array([self.force.value(float(v), float(m), self.params)
                           for v, m in zip(y[1], mass)])
        acceleration = (thrust - forces.sum(axis=1)) / (mass + self.params.wheel_equivalent_mass_kg)
        kinetic = 0.5 * (mass + self.params.wheel_equivalent_mass_kg) * y[1]**2
        kinetic0 = 0.5 * (self.params.nonconsumed_mass_kg + self.initial[2]
                          + self.params.wheel_equivalent_mass_kg) * self.initial[1]**2
        energy_residual = kinetic - kinetic0 - (y[3] - y[4] - y[5] - y[6] + y[7])
        momentum = (mass + self.params.wheel_equivalent_mass_kg) * y[1]
        momentum0 = (self.params.nonconsumed_mass_kg + self.initial[2]
                     + self.params.wheel_equivalent_mass_kg) * self.initial[1]
        momentum_residual = momentum - momentum0 - (y[8] - y[9] - y[10] - y[11] + y[12])
        return {
            "time_s": time,
            **{name: y[index] for index, name in enumerate(STATE_NAMES)},
            "total_mass_kg": mass, "installed_force_input_N": thrust,
            "rolling_force_N": forces[:, 0], "drag_force_N": forces[:, 1],
            "grade_force_N": forces[:, 2], "acceleration_m_s2": acceleration,
            "kinetic_energy_J": kinetic, "energy_residual_J": energy_residual,
            "momentum_residual_Ns": momentum_residual,
        }

    def summary(self) -> dict:
        s = self.sample()
        return {
            "params": asdict(self.params), "force_input": asdict(self.force),
            "solver_settings": self.solver_settings,
            "solver_success": bool(self.solution.success), "solver_message": self.solution.message,
            "nfev": self.solution.nfev, "accepted_steps": len(self.solution.t) - 1,
            "end_time_s": self.end_time,
            "final": {name: float(values[-1]) for name, values in s.items()},
            "max_abs_energy_residual_J": float(np.max(np.abs(s["energy_residual_J"]))),
            "max_abs_momentum_residual_Ns": float(np.max(np.abs(s["momentum_residual_Ns"]))),
        }


def integrate(p: Parameters, force: ForceInput, duration_s: float, *,
              initial_speed_m_s: float = 0.0, allocated_fuel_kg: float = 0.0,
              initial_distance_m: float = 0.0, target_event_m_s: float | None = None,
              method: str = "RK45", rtol: float = 1e-9, atol: float = 1e-11,
              max_step_s: float = 1.0) -> Run:
    if initial_speed_m_s < 0 or allocated_fuel_kg < 0 or duration_s <= 0:
        raise ValueError("forward nonnegative initial state and positive duration required")
    if p.allocated_mass_flow_kg_s * duration_s > allocated_fuel_kg + 1e-12:
        raise ValueError("allocated fuel exhausted before integration end")
    state = np.zeros(len(STATE_NAMES), dtype=float)
    state[:3] = initial_distance_m, initial_speed_m_s, allocated_fuel_kg
    events = None
    if target_event_m_s is not None:
        def target_event(t, y):
            return y[1] - target_event_m_s
        target_event.terminal = True
        target_event.direction = 1
        events = target_event
    solution = solve_ivp(rhs(p, force), (0.0, duration_s), state,
                         method=method, rtol=rtol, atol=atol,
                         max_step=max_step_s, dense_output=True, events=events)
    if not solution.success:
        raise RuntimeError(solution.message)
    if np.min(solution.y[1]) < -1e-9:
        raise RuntimeError("reverse travel is outside the rolling model domain")
    return Run(p, force, solution, state, {
        "method": method, "rtol": rtol, "atol": atol,
        "max_step_s": max_step_s, "dense_output": True,
        "output_sample_interval_s": 0.1,
    })
