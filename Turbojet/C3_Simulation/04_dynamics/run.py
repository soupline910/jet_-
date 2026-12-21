#!/usr/bin/env python3
"""Run the demand-side cart model and write numerical evidence/figures (MIT)."""
from __future__ import annotations

import os
for _variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                  "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[_variable] = "1"

import csv
from dataclasses import asdict, replace
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import scipy

from model import ForceInput, Parameters, integrate, resistance
from verification import constant_force, quadratic_solution, run_verification

ROOT = Path(__file__).resolve().parent
SOURCE_RELATIVE_FILES = (
    "Turbojet/C2_Engineering/TEAM_BRIEF_KO.md",
    "Turbojet/C2_Engineering/01_load/report_KO.md",
    "Turbojet/C2_Engineering/01_load/results.json",
    "Turbojet/C2_Engineering/02_cycle/conditional_case_A.json",
    "Turbojet/C2_Engineering/02_cycle/interfaces.json",
    "Turbojet/C2_Engineering/06_controls_tests/report_KO.md",
)


def discover_repo() -> tuple[Path, dict]:
    """Locate the supplied C2 evidence without requiring a fixed path or Git.

    An explicit environment setting wins and must be valid. Otherwise search
    ancestors of this script, then the current working directory. The final
    conventional sibling-name lookup supports the original split workspace.
    """
    def normalize(candidate: Path) -> Path | None:
        candidate = candidate.expanduser().resolve()
        # Accept a project root, its Turbojet directory or C2_Engineering.
        for project in (candidate, candidate.parent, candidate.parent.parent):
            if all((project / name).is_file() for name in SOURCE_RELATIVE_FILES):
                return project
        return None

    for variable in ("TURBOJET_REPO", "REPO"):
        configured = os.environ.get(variable)
        if configured:
            project = normalize(Path(configured))
            if project is None:
                raise FileNotFoundError(
                    f"{variable} does not locate the six supplied Turbojet/C2_Engineering source files")
            return project, {"method": variable, "configured_path": configured}

    starts = (("ancestor_of_script", ROOT), ("ancestor_of_cwd", Path.cwd()))
    for method, start in starts:
        for candidate in (start, *start.parents):
            project = normalize(candidate)
            if project is not None:
                return project, {"method": method, "search_start": str(start)}
    for _, start in starts:
        for ancestor in (start, *start.parents):
            project = normalize(ancestor / "rocket-planer")
            if project is not None:
                return project, {"method": "conventional_workspace_sibling", "search_start": str(start)}
    raise FileNotFoundError(
        "Cannot find supplied Turbojet/C2_Engineering files; place them above this script "
        "or set TURBOJET_REPO to their project root")


REPO, REPO_DISCOVERY = discover_repo()
FLOW = 0.0024672
HOLD_SECONDS = 600.0
TARGET = 15.0
HOLD_FUEL = FLOW * HOLD_SECONDS
BASELINE_FORCE = 47.22975
ILLUSTRATIVE_CAP = 62.22975


def write_csv(path, data):
    if isinstance(data, dict):
        names = list(data)
        rows = ({name: float(data[name][i]) for name in names} for i in range(len(data[names[0]])))
    else:
        names = list(data[0])
        rows = data
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=names)
        writer.writeheader()
        writer.writerows(rows)


def save_run(name, run, extra):
    write_csv(ROOT / "results" / f"{name}.csv", run.sample())
    summary = run.summary()
    summary.update(extra)
    return summary


def source_snapshot():
    files = []
    for relative in SOURCE_RELATIVE_FILES:
        path = REPO / relative
        files.append({"path": str(path), "relative_path": relative,
                      "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    head = None
    git_info = {"available": False, "reason": None}
    try:
        top = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--show-toplevel"],
                             check=False, text=True, capture_output=True)
        if top.returncode != 0:
            git_info["reason"] = "source_directory_has_no_git_metadata"
        elif Path(top.stdout.strip()).resolve() != REPO.resolve():
            # A ZIP unpacked inside an unrelated checkout must not inherit
            # that parent's HEAD as if it identified the supplied source tree.
            git_info["reason"] = "source_root_is_not_git_toplevel"
        else:
            revision = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"],
                                      check=False, text=True, capture_output=True)
            if revision.returncode == 0 and revision.stdout.strip():
                head = revision.stdout.strip()
                git_info.update(available=True, reason="source_checkout_head_read")
            else:
                git_info["reason"] = "source_checkout_head_unavailable"
    except FileNotFoundError:
        git_info["reason"] = "git_executable_not_available"
    out = {"repo": str(REPO), "repo_discovery": REPO_DISCOVERY,
           "HEAD": head, "git_metadata_available": git_info["available"],
           "git_metadata": git_info,
           "access": "read-only source files; Git metadata optional; no repo files or git state written",
           "source_files": files}
    (ROOT / "provenance/local_sources.json").write_text(json.dumps(out, indent=2) + "\n")
    return out


def make_plots(runs, hold, demand_rows, convergence):
    plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.25,
                         "figure.dpi": 130, "savefig.dpi": 180, "axes.spines.top": False,
                         "axes.spines.right": False})
    colors = {"tailwind_5": "#15946c", "calm": "#1478bb", "headwind_5": "#d97d0d", "headwind_10": "#b84052"}
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4), constrained_layout=True)
    base = runs["fixed_47"].sample()
    mask = base["time_s"] <= 60
    axes[0].plot(base["time_s"][mask], base["speed_m_s"][mask], "--", color="#555555",
                 label="47.22975 N, calm: asymptotic 15 m/s")
    for name, run in runs.items():
        if name == "fixed_47":
            continue
        data = run.sample()
        label = {"tailwind_5": "tailwind 5 m/s", "calm": "calm", "headwind_5": "headwind 5 m/s",
                 "headwind_10": "headwind 10 m/s"}[name]
        axes[0].plot(data["time_s"], data["speed_m_s"], color=colors[name], label=f"62.22975 N, {label}")
        axes[1].plot(data["time_s"], data["distance_m"], color=colors[name], label=label)
        if run.end_time < 120:
            axes[0].scatter([run.end_time], [15], color=colors[name], zorder=5)
            axes[1].scatter([run.end_time], [data["distance_m"][-1]], color=colors[name], zorder=5)
    axes[0].axhline(15, color="black", linewidth=0.8)
    axes[0].set(xlabel="Time from rest (s)", ylabel="Ground speed (m/s)", xlim=(0, 60), ylim=(0, 18))
    axes[0].legend(fontsize=8, loc="lower right")
    axes[1].set(xlabel="Time from rest (s)", ylabel="Distance (m)", xlim=(0, 60), ylim=(0, 850))
    axes[1].legend(fontsize=8)
    fig.suptitle("Conditional force inputs, fixed mass 30 kg — no engine map or fuel prediction", fontsize=12)
    fig.savefig(ROOT / "plots/acceleration_and_wind.png")
    plt.close(fig)

    data = hold.sample()
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.3), constrained_layout=True)
    for wind, color in ((-5, colors["tailwind_5"]), (0, colors["calm"]),
                        (5, colors["headwind_5"]), (10, colors["headwind_10"])):
        rows = [row for row in demand_rows if row["wind_head_m_s"] == wind]
        axes[0].plot([row["hold_time_s"] for row in rows], [row["required_force_N"] for row in rows],
                     color=color, label=f"headwind {wind:+g} m/s")
    axes[0].axhline(ILLUSTRATIVE_CAP, color="#555555", linestyle="--", linewidth=1,
                    label="Assumed cap 62.22975 N")
    axes[0].set(xlabel="Independent hold-phase time (s)", ylabel="Required installed net force (N)", xlim=(0, 600))
    axes[0].legend(fontsize=8)
    zoom = axes[0].inset_axes([0.52, 0.35, 0.43, 0.22])
    zoom.plot(data["time_s"], data["installed_force_input_N"], color=colors["calm"])
    zoom.set(xlim=(0, 600), ylim=(46.9, 47.27), title="Calm demand (N)")
    zoom.tick_params(labelsize=7)
    axes[1].plot(data["time_s"], data["total_mass_kg"], color=colors["calm"])
    axes[1].set(xlabel="Independent hold-phase time (s)", ylabel="Total modeled mass (kg)", xlim=(0, 600))
    axes[1].text(0.06, 0.12, "0.0024672 kg/s × 600 s = 1.48032 kg\nOnly this phase has assigned mass flow.\nStart/acceleration fuel remains unknown.",
                 transform=axes[1].transAxes, fontsize=9,
                 bbox={"facecolor": "white", "alpha": 0.9, "edgecolor": "#dddddd"})
    fig.suptitle("Demand-side hold snapshot starts at 15 m/s, 30 kg; fuel accounting is not an engine control law", fontsize=11)
    fig.savefig(ROOT / "plots/hold_required_force_and_mass.png")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 4), constrained_layout=True)
    for ax, group, xkey, xlabel in ((axes[0], "rtol", "rtol", "Relative tolerance (rtol)"),
                                    (axes[1], "max_step", "max_step_s", "Maximum internal step (s)")):
        subset = [row for row in convergence if row["varied"] == group]
        ax.loglog([row[xkey] for row in subset], [row["max_speed_error_m_s"] for row in subset], "o-", color="#1478bb")
        ax.set(xlabel=xlabel, ylabel="Max speed error vs analytic (m/s)")
        ax.invert_xaxis()
    fig.suptitle("Actual solve_ivp RK45 convergence; common 0.05 s comparison grid")
    fig.savefig(ROOT / "plots/solver_convergence.png")
    plt.close(fig)


def main():
    started = time.perf_counter()
    for folder in ("results", "plots", "logs", "provenance"):
        (ROOT / folder).mkdir(exist_ok=True)
    local_sources = source_snapshot()
    provenance = json.loads((ROOT / "provenance/engine_install.json").read_text())
    expected = ROOT / ".venv"
    if str(expected) not in scipy.__file__:
        raise RuntimeError("Run with .venv/bin/python; system SciPy is not installation evidence")
    checks, convergence = run_verification(ROOT)
    base = Parameters()
    results = {}
    runs = {}
    runs["fixed_47"] = integrate(base, constant_force(BASELINE_FORCE), 600)
    results["fixed_47"] = save_run("fixed_47", runs["fixed_47"], {
        "interpretation": "Counterfactual constant installed net force; not predicted engine output",
        "mass_treatment": "fixed 30 kg for acceleration reference; actual acceleration fuel unknown",
        "actual_acceleration_fuel_kg": None,
        "exact_15m_s_arrival_time_s": None,
        "exact_15m_s_arrival_reason": "infinite: analytic tanh asymptote; numeric rounding to 15 is not an arrival",
        "relation_to_user_speed_requirement": "User requested around 15 m/s with no specified tolerance; exact asymptote is a mathematical property, not a physical requirement failure",
    })
    wind_rows = []
    for name, wind in (("tailwind_5", -5), ("calm", 0), ("headwind_5", 5), ("headwind_10", 10)):
        p = replace(base, wind_head_m_s=wind)
        required = sum(resistance(15, 30, p))
        can_reach = ILLUSTRATIVE_CAP > required
        run = integrate(p, constant_force(ILLUSTRATIVE_CAP), 120,
                        target_event_m_s=15 if can_reach else None)
        runs[name] = run
        terminal = math.sqrt((ILLUSTRATIVE_CAP-5.886) / (0.5*1.225*0.30)) - wind
        row = {"wind_head_m_s": wind, "force_input_N": ILLUSTRATIVE_CAP,
               "required_at_15_N": required, "terminal_speed_m_s": terminal,
               "finite_15_arrival_in_this_model": can_reach,
               "arrival_time_s": run.end_time if can_reach else None,
               "arrival_distance_m": float(run.solution.y[0, -1]) if can_reach else None,
               "assumption": "same prescribed installed force despite wind; not an engine response model"}
        wind_rows.append(row)
        results[f"force_cap_{name}"] = save_run(f"force_cap_{name}", run, {
            "interpretation": "Demand-side counterfactual force-cap acceleration; no RPM/throttle/fuel map",
            "actual_acceleration_fuel_kg": None, "mass_treatment": "fixed 30 kg reference; no zero-fuel claim",
            **row})
    write_csv(ROOT / "results/wind_sensitivity.csv", wind_rows)

    hold_params = replace(base, nonconsumed_mass_kg=30-HOLD_FUEL, allocated_mass_flow_kg_s=FLOW)
    force = ForceInput("IDEAL_DEMAND_SIDE_SPEED_HOLD", target_speed_m_s=15, cap_N=ILLUSTRATIVE_CAP)
    hold = integrate(hold_params, force, 600, initial_speed_m_s=15, allocated_fuel_kg=HOLD_FUEL)
    results["independent_600s_hold"] = save_run("independent_600s_hold", hold, {
        "interpretation": "Independent demand-side hold snapshot; ideal force actuator and independent mass-flow accounting",
        "starts_already_at_15_m_s": True,
        "initial_total_mass_kg": 30.0,
        "allocated_hold_fuel_kg": HOLD_FUEL,
        "nonconsumed_mass_is_not_verified_dry_mass": True,
        "initial_mass_timing": "30 kg at HOLD START in this isolated snapshot; startup/acceleration not propagated",
        "departure_total_mass_kg_user_requirement": 30.0,
        "startup_and_acceleration_consumption_kg": None,
        "simultaneous_capability_of_same_engine": "NOT_ESTABLISHED",
        "flow_and_force_not_coupled_by_engine_map": True,
        "fuel_flow_source": "C2 conditional A holding point, rounded to 0.0024672 kg/s; not measured",
    })
    demand_rows = []
    for wind in (-5, 0, 5, 10):
        p = replace(base, wind_head_m_s=wind)
        for t in np.linspace(0, 600, 61):
            mass = 30-FLOW*t
            rr, drag, grade = resistance(15, mass, p)
            required = rr+drag+grade
            demand_rows.append({"hold_time_s": float(t), "wind_head_m_s": wind,
                                "modeled_mass_kg": mass, "required_force_N": required,
                                "rolling_N": rr, "drag_N": drag,
                                "within_assumed_62_22975N_cap": required <= ILLUSTRATIVE_CAP,
                                "interpretation": "required force only; no claim of attainable engine output"})
    write_csv(ROOT / "results/hold_demand_vs_time_wind.csv", demand_rows)

    accel_options = []
    for grade, wheel in ((0.0, 0.0), (0.01, 0.0), (0.0, 1.0), (0.01, 1.0)):
        p = replace(base, grade_rise_per_run=grade, wheel_equivalent_mass_kg=wheel)
        run = integrate(p, constant_force(ILLUSTRATIVE_CAP), 120, target_event_m_s=15)
        accel_options.append({"grade_rise_per_run": grade, "wheel_equivalent_mass_kg": wheel,
                              "arrival_time_s": run.end_time, "arrival_distance_m": float(run.solution.y[0, -1]),
                              "required_at_15_steady_N": sum(resistance(15, 30, p)),
                              "condition": "conditional constant force 62.22975 N; fixed total mass 30 kg; acceleration fuel unknown"})
    write_csv(ROOT / "results/grade_wheel_acceleration.csv", accel_options)

    k = 0.5*1.225*0.30
    tau = 30/(k*15)
    approach = []
    for fraction in (0.90, 0.95, 0.99, 0.999):
        t = tau*math.atanh(fraction)
        _, x = quadratic_solution(np.array([t]), 30, BASELINE_FORCE-5.886, k)
        approach.append({"target_fraction": fraction, "speed_m_s": 15*fraction,
                         "arrival_time_s": t, "arrival_distance_m": float(x[0]),
                         "force_input_N": BASELINE_FORCE,
                         "status": "illustrative proximity threshold; user speed tolerance is unspecified"})
    write_csv(ROOT / "results/asymptotic_approach.csv", approach)

    # Direct differentiation of independently sampled velocity is an additional
    # force check. Exclude endpoints and use a fine grid; no RHS acceleration is
    # used as a proxy for a derivative in this residual.
    probe = runs["calm"]
    grid = np.linspace(0, probe.end_time, 12001)
    y = probe.solution.sol(grid)
    a_fd = np.gradient(y[1], grid, edge_order=2)
    independent_forces = 30*a_fd + 5.886 + k*y[1]**2 - ILLUSTRATIVE_CAP
    force_fd_error = float(np.max(np.abs(independent_forces[2:-2])))
    write_csv(ROOT / "results/force_balance_finite_difference.csv", {
        "time_s": grid[2:-2:20], "force_residual_N": independent_forces[2:-2:20]})
    if force_fd_error > 1e-4:
        raise AssertionError("independent finite-difference force balance failed")

    source_A = json.loads((REPO / "Turbojet/C2_Engineering/02_cycle/conditional_case_A.json").read_text())
    full_A_flow = source_A["points"][0]["fuel_mass_flow_kg_s"]
    output = {
        "scope": "Open-source demand-side cart ODE executed with a newly installed official SciPy wheel",
        "run_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "repo_HEAD_read_only": local_sources["HEAD"],
        "git_metadata_available": local_sources["git_metadata_available"],
        "source_repo_path": str(REPO), "source_repo_discovery": REPO_DISCOVERY,
        "engine": {"name": "SciPy solve_ivp", "version": scipy.__version__, "file": scipy.__file__,
                   "wheel_sha256": provenance["sha256_local"], "sha256_pypi_match": provenance["sha256_match"]},
        "runtime": {"python": sys.version, "numpy": np.__version__, "matplotlib": matplotlib.__version__,
                    "platform": platform.platform(), "thread_limit_per_library": 1},
        "input_types": {"user_requirements": {"departure_total_mass_kg": 30, "ground_speed_m_s": 15,
                                               "speed_requirement_text_KO": "15m/s 정도",
                                               "speed_tolerance_m_s": None,
                                               "hold_seconds_at_target": 600, "budget_KRW": 500000,
                                               "compressor": "DIY"},
                        "unmeasured_load_assumptions": asdict(base),
                        "conditional_force_inputs_N": [BASELINE_FORCE, ILLUSTRATIVE_CAP],
                        "conditional_600s_flow_kg_s": FLOW,
                        "C2_full_precision_conditional_A_flow_kg_s": full_A_flow,
                        "rounding_effect_over_600s_kg": (full_A_flow-FLOW)*600},
        "scenarios": results, "wind_sensitivity": wind_rows, "grade_wheel_sensitivity": accel_options,
        "proximity_thresholds": approach,
        "verification": {"scope": "numerical model only, not original physical requirements",
                         "number_of_checks": len(checks), "all_numerically_verified": True,
                         "checks_csv": "verification.csv", "convergence_csv": "convergence.csv",
                         "independent_force_finite_difference_max_abs_N": force_fd_error},
        "original_requirements_status": "NOT_ESTABLISHED",
        "original_requirements_missing_evidence": [
            "Measured DIY compressor/turbine matching and allowable speed/temperature",
            "Installed net thrust versus vehicle speed, ambient, wind and elapsed time",
            "Fuel/force map and startup/acceleration/stop fuel consumption",
            "Actual cart rolling/aerodynamic resistance, mass timing, wheels and braking",
            "Synchronized physical 15m/s 600s evidence and durability",
            "Complete priced BOM at or below 500000 KRW"],
        "no_RPM_or_fuel_control_loop": True,
        "elapsed_s": time.perf_counter()-started,
    }
    (ROOT / "results.json").write_text(json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False)+"\n")
    make_plots(runs, hold, demand_rows, convergence)
    runtime = {"argv": sys.argv, "interpreter": sys.executable, "wall_elapsed_s": time.perf_counter()-started,
               "results": "results.json", "numerical_checks": len(checks),
               "original_requirements_status": "NOT_ESTABLISHED"}
    (ROOT / "logs/run_summary.json").write_text(json.dumps(runtime, indent=2)+"\n")
    print(json.dumps({"numerical_checks": len(checks), "force_balance_fd_max_N": force_fd_error,
                      "arrival_calm_62_22975N_s": results["force_cap_calm"]["arrival_time_s"],
                      "arrival_calm_distance_m": results["force_cap_calm"]["arrival_distance_m"],
                      "hold_final_required_N": results["independent_600s_hold"]["final"]["installed_force_input_N"],
                      "original_requirements_status": "NOT_ESTABLISHED"}, indent=2))


if __name__ == "__main__":
    main()
