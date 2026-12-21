"""Numerical verification against independent closed-form mechanical solutions.

Passing these checks verifies the ODE implementation/solver only. It does not
verify an engine, cart, DIY compressor, 600-second duty or project budget.
"""
from __future__ import annotations

import csv
from dataclasses import replace
import math
from pathlib import Path

import numpy as np

from model import ForceInput, Parameters, integrate


def constant_force(value: float) -> ForceInput:
    return ForceInput("CONDITIONAL_CONSTANT_INSTALLED_FORCE", constant_force_N=value)


def quadratic_solution(time, mass, effective_force, drag_k):
    terminal = math.sqrt(effective_force / drag_k)
    tau = mass / math.sqrt(effective_force * drag_k)
    z = np.asarray(time) / tau
    # Stable log(cosh(z)), even for the 600-second, z>50 case.
    logcosh = np.logaddexp(z, -z) - math.log(2)
    return terminal * np.tanh(z), mass / drag_k * logcosh


def run_verification(root: Path) -> tuple[list[dict], list[dict]]:
    checks: list[dict] = []

    def check(name, observed, tolerance, unit, description):
        observed = float(observed)
        checks.append({"check": name, "observed_abs_error": observed,
                       "tolerance": tolerance, "unit": unit,
                       "status": "NUMERICAL_VERIFIED" if observed <= tolerance else "NUMERICAL_FAILED",
                       "scope": description})

    clean = Parameters(Crr=0.0, CdA_m2=0.0, g_m_s2=0.0)
    grid = np.linspace(0, 50, 501)
    free = integrate(clean, constant_force(10.0), 50,
                     initial_speed_m_s=2, initial_distance_m=3, rtol=1e-11, atol=1e-12)
    y = free.solution.sol(grid)
    exact_v = 2 + (10 / 30) * grid
    exact_x = 3 + 2 * grid + (10 / 60) * grid**2
    check("constant_F_over_m_speed", np.max(np.abs(y[1] - exact_v)), 1e-9, "m/s",
          "No resistance, constant mass: v=v0+Ft/m")
    check("constant_F_over_m_distance", np.max(np.abs(y[0] - exact_x)), 1e-7, "m",
          "No resistance, constant mass: x=x0+v0*t+Ft^2/(2m)")

    linear = integrate(replace(clean, linear_drag_Ns_m=3.0), constant_force(45), 120,
                       rtol=1e-11, atol=1e-12)
    grid = np.linspace(0, 120, 1201)
    y = linear.solution.sol(grid)
    exact_v = 15 * (-np.expm1(-grid / 10))
    exact_x = 15 * (grid + 10 * np.expm1(-grid / 10))
    check("linear_drag_speed", np.max(np.abs(y[1] - exact_v)), 1e-7, "m/s",
          "m dv/dt=45-3v; terminal=15 m/s, tau=10 s")
    check("linear_drag_distance", np.max(np.abs(y[0] - exact_x)), 1e-6, "m",
          "Independent exponential closed-form position")

    baseline = Parameters()
    base_force = 47.22975
    k = 0.5 * baseline.rho_kg_m3 * baseline.CdA_m2
    effective = base_force - baseline.Crr * 30 * baseline.g_m_s2
    quadratic = integrate(baseline, constant_force(base_force), 120, rtol=1e-11, atol=1e-12)
    exact_v, exact_x = quadratic_solution(grid, 30, effective, k)
    y = quadratic.solution.sol(grid)
    check("quadratic_drag_speed", np.max(np.abs(y[1] - exact_v)), 1e-7, "m/s",
          "m dv/dt=(47.22975-5.886)-0.18375v^2; terminal=15 m/s")
    check("quadratic_drag_distance", np.max(np.abs(y[0] - exact_x)), 1e-6, "m",
          "Independent log(cosh) closed-form position")

    varying = integrate(replace(clean, nonconsumed_mass_kg=29, allocated_mass_flow_kg_s=0.01),
                        constant_force(10), 90, allocated_fuel_kg=1,
                        rtol=1e-11, atol=1e-12)
    variable_grid = np.linspace(0, 90, 901)
    mass = 30 - 0.01 * variable_grid
    log_ratio = np.log(30 / mass)
    exact_v = (10 / 0.01) * log_ratio
    exact_x = (10 / 0.01**2) * (0.01 * variable_grid - mass * log_ratio)
    y = varying.solution.sol(variable_grid)
    check("variable_mass_speed", np.max(np.abs(y[1] - exact_v)), 1e-8, "m/s",
          "Installed-net-force boundary: v=(F/q)ln(m0/(m0-qt)); no added rocket term")
    check("variable_mass_distance", np.max(np.abs(y[0] - exact_x)), 1e-6, "m",
          "Independent integral of variable-mass logarithmic velocity")

    with_wheels = integrate(replace(clean, wheel_equivalent_mass_kg=3), constant_force(11), 30,
                            rtol=1e-11, atol=1e-12)
    check("wheel_equivalent_inertia_speed", abs(with_wheels.solution.y[1, -1] - 10),
          1e-9, "m/s", "11 N / (30+3) kg for 30 s; wheel mass adds inertia only")

    full_force = 62.22975
    reach = integrate(baseline, constant_force(full_force), 120, target_event_m_s=15,
                      rtol=1e-11, atol=1e-12)
    effective = full_force - 5.886
    terminal = math.sqrt(effective / k)
    exact_t = 30 / math.sqrt(effective * k) * math.atanh(15 / terminal)
    exact_x = -30 / (2 * k) * math.log1p(-k * 15**2 / effective)
    check("target_event_time", abs(reach.end_time - exact_t), 1e-7, "s",
          "62.22975 N is a separate conditional force cap, not an engine throttle point")
    check("target_event_distance", abs(reach.solution.y[0, -1] - exact_x), 1e-6, "m",
          "Independent distance integral to 15 m/s")

    q = 0.0024672
    allocated = q * 600
    hold_params = replace(baseline, nonconsumed_mass_kg=30-allocated, allocated_mass_flow_kg_s=q)
    ideal = ForceInput("IDEAL_DEMAND_SIDE_SPEED_HOLD", target_speed_m_s=15, cap_N=62.22975)
    hold = integrate(hold_params, ideal, 600, initial_speed_m_s=15,
                     allocated_fuel_kg=allocated, rtol=1e-11, atol=1e-12)
    hold_samples = hold.sample()
    check("allocated_600s_fuel", abs(hold.solution.y[2, -1]), 1e-10, "kg",
          "The rounded conditional A flow is applied only during this 600-second hold snapshot")
    check("ideal_600s_hold_speed", np.max(np.abs(hold_samples["speed_m_s"] - 15)),
          1e-9, "m/s", "An ideal assumed force source supplies the time-varying demand")
    check("ideal_600s_hold_distance", abs(hold.solution.y[0, -1] - 9000), 1e-7, "m",
          "15 m/s times 600 s, with speed already 15 m/s at this scenario's t=0")
    check("variable_mass_energy_term", abs(hold.solution.y[7, -1] + 0.5 * allocated * 15**2),
          1e-8, "J", "Includes 0.5*m_dot*v^2 in d[0.5(m+Mrot)v^2]/dt")

    for name, run in (("free", free), ("linear", linear), ("quadratic", quadratic),
                      ("variable_mass", varying), ("wheel", with_wheels), ("hold", hold)):
        summary = run.summary()
        check(f"{name}_energy_balance", summary["max_abs_energy_residual_J"], 1e-5, "J",
              "Delta kinetic = Wthrust-Wrolling-Wdrag-Wgrade+integral(0.5*m_dot*v^2)")
        check(f"{name}_momentum_balance", summary["max_abs_momentum_residual_Ns"], 1e-6, "N*s",
              "Delta[(m+Mrot)v] = impulse(net force)+integral(m_dot*v)")

    convergence = []
    grid = np.linspace(0, 60, 1201)
    exact_v, exact_x = quadratic_solution(grid, 30, 47.22975-5.886, k)
    trials = [("rtol", value, 100.0) for value in (1e-4, 1e-7, 1e-10)]
    trials += [("max_step", 1e-3, value) for value in (5.0, 1.0, 0.2)]
    for varied, rtol, step in trials:
        candidate = integrate(baseline, constant_force(47.22975), 60,
                              rtol=rtol, atol=rtol*0.01, max_step_s=step)
        y = candidate.solution.sol(grid)
        convergence.append({"varied": varied, "method": "RK45", "rtol": rtol,
                            "atol": rtol*0.01, "max_step_s": step,
                            "output_comparison_grid_s": 0.05,
                            "max_speed_error_m_s": float(np.max(np.abs(y[1]-exact_v))),
                            "max_distance_error_m": float(np.max(np.abs(y[0]-exact_x))),
                            "nfev": candidate.solution.nfev,
                            "accepted_steps": len(candidate.solution.t)-1})
    for group in ("rtol", "max_step"):
        rows = [item for item in convergence if item["varied"] == group]
        check(f"{group}_refinement_speed_error_ratio", rows[-1]["max_speed_error_m_s"] /
              rows[0]["max_speed_error_m_s"], 0.01, "ratio",
              "Final refinement reduces max velocity error by at least 100 times")

    dop = integrate(baseline, constant_force(47.22975), 60, method="DOP853", rtol=1e-11, atol=1e-12)
    rk = integrate(baseline, constant_force(47.22975), 60, rtol=1e-11, atol=1e-12)
    check("RK45_vs_DOP853_speed", np.max(np.abs(rk.solution.sol(grid)[1]-dop.solution.sol(grid)[1])),
          1e-7, "m/s", "Cross-method comparison of two actual SciPy integrators")

    for filename, rows in (("verification.csv", checks), ("convergence.csv", convergence)):
        with (root / filename).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    if any(row["status"] != "NUMERICAL_VERIFIED" for row in checks):
        raise AssertionError("Numerical verification failed; inspect verification.csv")
    return checks, convergence
