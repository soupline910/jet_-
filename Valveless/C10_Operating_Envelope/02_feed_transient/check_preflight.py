#!/usr/bin/env python3
"""Light arithmetic/reporting checks only: no time-integration campaign.

This is the author's preflight, not the independent review in 06_independent.
"""
import inspect
import json
import math
from pathlib import Path

import numpy as np

import run_feed_transient as feed


def main():
    inp, gates, gas, models, curves, sources = feed.load()
    checks = {}
    details = {}
    shared = json.loads((Path(__file__).resolve().parent /
                         inp["shared_parameters_source"]).resolve().read_text())
    lance = shared["shared_lance_sensitivity"]
    checks["shared_cold_geometry_and_gas_basis_match"] = (
        inp["ambient_p_Pa_abs"] == shared["ambient_p_Pa_abs"]
        and gas["T"] == inp["T_K"] == shared["ambient_T_K"]
        and inp["lance"]["ID_m"] == lance["bore_m"]
        and inp["lance_length_sensitivity_m"] == lance["total_length_m"]
        and inp["mean_flow_comparison_targets_kg_s"] == lance["mean_flow_comparison_kg_s"])
    rows = feed.catalog_check(curves, models)
    checks["catalog_42_raw_points"] = len(rows) == 42 and max(
        r["relative_difference"] for r in rows
    ) <= gates["catalog_C9_CdA_reconstruction_relative_max"]
    max_mass, max_work, max_stationary = 0., 0., 0.
    for case in feed.campaign_cases():
        net = feed.Network(case, inp, gas, models[case["sku"]], 8)
        eq = net.eq
        max_stationary = max(max_stationary, eq["stationary_nozzle_relative_residual"],
                             eq["line_p2_relative_residual"])
        # Arbitrary signed acoustic state; this evaluates a derivative, never
        # advances the solver. Both layouts must obey their port/storage laws.
        t = 1.37 / case["f_Hz"]
        y = np.r_[37. * np.sin(np.arange(net.n)),
                  1e-6 * np.cos(np.arange(len(net.L)))]
        net.fix(t, y)
        dy = net.rhs(t, y)
        row = net.record(t, y)
        mass_left = float(net.C @ dy[:net.n])
        mass_right = row[2] - row[4]
        energy_left = float((net.W * y[:net.n]) @ dy[:net.n]
                            + (net.L / net.erho * y[net.n:]) @ dy[net.n:])
        energy_right = row[10] - row[11] - row[12]
        max_mass = max(max_mass, abs(mass_left - mass_right))
        max_work = max(max_work, abs(energy_left - energy_right))
    checks["stationary_residuals"] = max_stationary < 1e-9
    checks["instantaneous_mass_identity"] = max_mass < 1e-16
    checks["instantaneous_acoustic_work_identity"] = max_work < 1e-12
    details.update(max_stationary_residual=max_stationary,
                   max_mass_identity_abs_kg_s=max_mass,
                   max_acoustic_work_identity_abs_W=max_work)

    # Manufactured scalar history checks that the report preserves the actual
    # storage/port integrals and signed residual, rather than only a ratio.
    case = feed.make_case(a=0.)
    net = feed.Network(case, inp, gas, models[case["sku"]], 8)
    spc = 20
    t = np.arange(20 * spc + 1) / (spc * case["f_Hz"])
    raw = np.vstack([net.record(tt, np.zeros(net.n + len(net.L))) for tt in t])
    rate = 1e-5
    raw[:, 2] = net.q0 + rate * t
    raw[:, 7] = .5 * rate * t * t
    raw[-1, 7] += 1e-12
    raw[:, 8] = gas["h0"] * raw[:, 7]
    raw[:, 9] = 2.25 * t
    raw[:, 10:13] = [3., .5, .25]
    summary = feed.summarize(raw, net, spc, gates)
    required = ["mass_storage_change_kg", "mass_port_integral_kg",
                "mass_signed_residual_kg", "mass_normalizer_kg",
                "linear_enthalpy_storage_change_J", "linear_enthalpy_port_integral_J",
                "linear_enthalpy_signed_residual_J", "acoustic_energy_change_J",
                "acoustic_source_work_integral_J", "acoustic_chamber_work_integral_J",
                "acoustic_meter_work_integral_J", "acoustic_friction_integral_J",
                "acoustic_signed_residual_J", "previous_window_q_mean_kg_s",
                "last_window_q_mean_kg_s", "raw_window_start_s", "raw_window_end_s"]
    missing = [k for k in required if k not in summary]
    checks["raw_balance_and_window_components_preserved"] = not missing
    details["missing_summary_fields"] = missing
    if not missing:
        checks["manufactured_signed_mass_residual"] = math.isclose(
            summary["mass_signed_residual_kg"], 1e-12, abs_tol=1e-21)
        checks["manufactured_acoustic_residual"] = abs(
            summary["acoustic_signed_residual_J"]) < 1e-14

    checks["full_run_extrema_supported"] = "run_extrema" in inspect.signature(
        feed.summarize).parameters
    if checks["full_run_extrema_supported"]:
        extrema = {"max_pressure_perturbation_fraction": .051,
                   "max_total_Mach": .101,
                   "min_pressure_Pa_abs": 100000.,
                   "min_density_kg_m3": 1.7,
                   "max_pressure_Pa_abs": 302000.,
                   "min_meter_donor_Pa_abs": 300000.,
                   "max_meter_donor_Pa_abs": 302000.}
        s = feed.summarize(raw, net, spc, gates, run_extrema=extrema)
        checks["earlier_extrema_not_hidden_by_last20cycles"] = (
            s["max_pressure_perturbation_fraction"] == .051
            and s["max_total_Mach"] == .101
            and "PRESSURE_AMPLITUDE_GT5PCT" in s["domain_flags"]
            and "MACH_GT0P10" in s["domain_flags"])
    calibration = (Path(__file__).resolve().parent /
                   "../../C9_Component_Selection/04_system_simulation/input_proposal.json").resolve()
    checks["calibration_input_hashed"] = str(calibration) in sources
    encoder = getattr(feed, "json_text", None)
    checks["uniform_numpy_json_serializer"] = False
    checks["nonfinite_json_rejected"] = False
    if callable(encoder):
        payload = {"bool": np.bool_(True), "int": np.int64(3),
                   "float": np.float64(.25), "array": np.array([1., 2.]),
                   "complex": np.complex128(1+2j)}
        decoded = json.loads(encoder(payload))
        checks["uniform_numpy_json_serializer"] = decoded == {
            "bool": True, "int": 3, "float": .25, "array": [1., 2.],
            "complex": {"real": 1., "imag": 2.}}
        try:
            encoder({"invalid": np.float64(np.nan)})
        except ValueError:
            checks["nonfinite_json_rejected"] = True
    checks = {k: bool(v) for k, v in checks.items()}
    result = {"scope": "author lightweight preflight; no time integration; not independent review",
              "checks": checks, "details": details,
              "status": "PASS" if all(checks.values()) else "FAIL"}
    print(json.dumps(result, indent=2, default=feed.default))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
