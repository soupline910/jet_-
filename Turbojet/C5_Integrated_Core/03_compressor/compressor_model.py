#!/usr/bin/env python3
"""C5 conditional centrifugal-impeller model. No measured map or speed permission.

The public evaluate API takes ONLY caller-provided component configuration.
CLI numerical inputs come from the root-owned shared/parameters.json.
Absolute total inlet S1 -> absolute total impeller exit S2; C's diffuser loss
must be applied once downstream. sigma convention is explicitly multiplicative:
Ctheta2 = sigma * (U2 - Cr2*cot(beta2)), not a fitted named slip correlation.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import math
from pathlib import Path
from typing import Any


class ModelInputError(ValueError):
    pass


def _positive(config: dict, name: str, allow_zero: bool = False) -> float:
    value = float(config[name])
    if not math.isfinite(value) or (value < 0 if allow_zero else value <= 0):
        raise ModelInputError(f"{name} must be finite and {'nonnegative' if allow_zero else 'positive'}")
    return value


def _bisect(fun, lo: float, hi: float, iterations: int = 70) -> float:
    flo, fhi = fun(lo), fun(hi)
    if flo == 0:
        return lo
    if fhi == 0:
        return hi
    if not math.isfinite(flo) or not math.isfinite(fhi) or flo * fhi > 0:
        raise ModelInputError("root is not bracketed")
    for _ in range(iterations):
        mid = (lo + hi) / 2
        fm = fun(mid)
        if flo * fm <= 0:
            hi = mid
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2


def _failure(reason: str, inputs: dict, status: str = "invalid") -> dict:
    inputs = {key: value if isinstance(value, (int, float)) and math.isfinite(value) else None
              for key, value in inputs.items()}
    return {
        "status": status,
        "valid": False,
        "pressure_scope": "impeller_only",
        "model_type": "uncalibrated_adiabatic_Euler_velocity_triangle",
        "reasons": [reason],
        "Pt2_Pa": None, "Tt2_K": None, "PR_impeller": None,
        "dh_J_kg_air": None, "power_W": None,
        "eta_tt_impeller": None,
        "inputs": inputs,
        "mechanical_permission": "HOLD_NO_ALLOWED_RPM_OR_TEMPERATURE",
    }


def evaluate(mdot_air_kg_s: float, N_rpm: float, Pt1_Pa: float,
             Tt1_K: float, config: dict) -> dict[str, Any]:
    """Return a conditional impeller-only state or an explicit invalid branch.

    Geometry is SI; beta2 is from backward tangent toward outward meridional
    direction, so beta=90 deg is a radial exit. Zero inlet prewhirl is assumed.
    Out-of-envelope mathematical solutions retain diagnostics but valid=False.
    A steady root/failure is never called surge, stall, or stable operation.
    """
    inputs = {"mdot_air_kg_s": mdot_air_kg_s, "N_rpm": N_rpm,
              "Pt1_Pa": Pt1_Pa, "Tt1_K": Tt1_K}
    try:
        for key, value in inputs.items():
            if not math.isfinite(float(value)) or float(value) <= 0:
                raise ModelInputError(f"{key} must be finite and positive")
        m, n, p1, t1 = (float(inputs[k]) for k in
                         ("mdot_air_kg_s", "N_rpm", "Pt1_Pa", "Tt1_K"))
        if config.get("pressure_scope", "impeller_only") != "impeller_only":
            raise ModelInputError("this module supports impeller_only; embedded losses must not be silently added")
        cp = _positive(config, "cp_air_J_kgK")
        gas_r = _positive(config, "R_air_J_kgK")
        if cp <= gas_r:
            raise ModelInputError("cp must exceed R")
        gamma = cp / (cp - gas_r)
        d2 = _positive(config, "D2_m")
        r2 = d2 / 2
        rh = _positive(config, "eye_hub_radius_m")
        rt = _positive(config, "eye_tip_radius_m")
        if not rh < rt < r2:
            raise ModelInputError("eye_hub_radius < eye_tip_radius < exit_radius required")
        b2 = _positive(config, "b2_m")
        tle = _positive(config, "thickness_le_m")
        tte = _positive(config, "thickness_te_m")
        gap = _positive(config, "tip_clearance_m", allow_zero=True)
        zmain = int(config["blade_count_main"])
        zsplit = int(config["blade_count_splitter"])
        if zmain < 2 or zsplit < 0:
            raise ModelInputError("blade counts invalid")
        z2 = zmain + zsplit
        beta = math.radians(float(config["beta2_from_tangent_deg"]))
        if not 0 < beta <= math.pi / 2:
            raise ModelInputError("0 < beta2 <= 90 deg required")
        sigma = _positive(config, "slip_factor")
        if sigma > 1:
            raise ModelInputError("multiplicative slip coefficient must not exceed 1")
        eye_block = _positive(config, "blockage_eye")
        exit_block = _positive(config, "blockage_exit")
        if eye_block > 1 or exit_block > 1:
            raise ModelInputError("area multipliers must not exceed 1")
        pref = _positive(config, "reference_Pt_Pa")
        tref = _positive(config, "reference_Tt_K")
        nref = _positive(config, "N_ref_rpm")
        mref = _positive(config, "mdot_ref_kg_s")
        theta, delta = t1 / tref, p1 / pref
        nc_ratio = n / math.sqrt(theta) / nref
        mscale = mref * (n / nref) * delta / theta
        flow_ratio = m / mscale
        eta = float(config["eta_tt_impeller_ref"]) - float(config["eta_penalty_quadratic"]) * (flow_ratio - 1)**2
        if not 0 < eta <= 1:
            raise ModelInputError("conditional eta(q) is outside (0,1]; no clamping applied")
        aeye_geom = math.pi * (rt * rt - rh * rh)
        if config.get("blockage_eye_scope") not in {
            "aerodynamic_only_after_explicit_nominal_LE_metal_projection",
            "aerodynamic_only_multiply_explicit_geometric_metal_open_fraction_once",
        }:
            raise ModelInputError("eye blockage scope must explicitly separate metal projection and aerodynamic area multiplier")
        beta1_metal_hub = math.radians(float(config["beta1_metal_hub_deg"]))
        beta1_metal_tip = math.radians(float(config["beta1_metal_tip_deg"]))
        if not 0 < beta1_metal_hub <= math.pi / 2 or not 0 < beta1_metal_tip <= math.pi / 2:
            raise ModelInputError("nominal LE metal angles must lie in (0,90] deg")
        nstrips = 200
        dr = (rt - rh) / nstrips
        eye_projection = 0.0
        eye_relative_throat = 0.0
        min_pitch_open = math.inf
        for i in range(nstrips):
            radius = rh + (i + 0.5) * dr
            span = (radius - rh) / (rt - rh)
            betai = beta1_metal_hub + span * (beta1_metal_tip - beta1_metal_hub)
            circum = 2 * math.pi * radius
            eye_projection += (circum - zmain * tle / math.sin(betai)) * dr
            eye_relative_throat += (circum * math.sin(betai) - zmain * tle) * dr
            min_pitch_open = min(min_pitch_open, circum / zmain * math.sin(betai) - tle)
        if min_pitch_open <= 0 or eye_projection <= 0:
            raise ModelInputError("nominal leading-edge strip throat is closed by blade thickness")
        projection_fraction = eye_projection / aeye_geom
        aeye = eye_projection * eye_block
        a2_geom = math.pi * d2 * b2
        pitch2 = math.pi * d2 / z2
        throat2_single = b2 * (pitch2 * math.sin(beta) - tte)
        if throat2_single <= 0:
            raise ModelInputError("exit normal interblade throat is closed by blade thickness")
        a2_metal = z2 * throat2_single / math.sin(beta)
        a2 = a2_metal * exit_block
        omega = n * 2 * math.pi / 60
        u2, ueye, uhub = omega * r2, omega * rt, omega * rh
        axial_sonic_v = math.sqrt(2 * cp * t1 * (gamma - 1) / (gamma + 1))

        def eye_mass(v):
            ts = t1 - v * v / (2 * cp)
            ps = p1 * (ts / t1)**(gamma / (gamma - 1))
            return ps / (gas_r * ts) * v * aeye

        eye_capacity = eye_mass(axial_sonic_v)
        if m >= eye_capacity:
            result = _failure("assumed eye area cannot pass requested mass on the subsonic absolute inlet branch", inputs)
            result["eye_sonic_capacity_kg_s"] = eye_capacity
            return result
        c1 = _bisect(lambda v: eye_mass(v) - m, 0.0, axial_sonic_v)
        ts1 = t1 - c1 * c1 / (2 * cp)
        ps1 = p1 * (ts1 / t1)**(gamma / (gamma - 1))
        rho1 = ps1 / (gas_r * ts1)
        a1 = math.sqrt(gamma * gas_r * ts1)
        beta1_hub = math.atan2(c1, uhub)
        beta1_tip = math.atan2(c1, ueye)

        def exit_state(cr):
            ct = sigma * (u2 - cr / math.tan(beta))
            dh = u2 * ct
            tt = t1 + dh / cp
            pressure_base = 1 + eta * dh / (cp * t1)
            if dh <= 0 or pressure_base <= 0:
                return None
            pt = p1 * pressure_base**(gamma / (gamma - 1))
            ts = tt - (cr * cr + ct * ct) / (2 * cp)
            if ts <= 0:
                return None
            ps = pt * (ts / tt)**(gamma / (gamma - 1))
            rho = ps / (gas_r * ts)
            return {"Cr2_m_s": cr, "Ctheta2_m_s": ct, "dh_J_kg_air": dh,
                    "Tt2_K": tt, "Pt2_Pa": pt, "Ts2_K": ts,
                    "Ps2_Pa": ps, "rho2_kg_m3": rho,
                    "mass_capacity_kg_s": rho * cr * a2}

        # Find the first positive-going mass root on the low-Cr branch. A finite
        # scan also exposes insufficient area; no PR or speed is adjusted to fit.
        cap_hi = min(math.sqrt(2 * cp * t1) * 0.999,
                     u2 * math.tan(beta) / sigma * 0.999 if beta < math.pi / 2 - 1e-8
                     else math.sqrt(2 * cp * t1) * 0.999)
        previous_cr, previous_residual = 0.0, -m
        bracket = None
        largest_capacity = 0.0
        for step in range(1, 501):
            cr = cap_hi * step / 500
            st = exit_state(cr)
            if st is None:
                continue
            cap = st["mass_capacity_kg_s"]
            largest_capacity = max(largest_capacity, cap)
            residual = cap - m
            if previous_residual <= 0 <= residual:
                bracket = (previous_cr, cr)
                break
            previous_cr, previous_residual = cr, residual
        if bracket is None:
            result = _failure("no low-Cr continuity root for assumed exit area/head/eta; not evidence of surge", inputs)
            result["maximum_scanned_exit_capacity_kg_s"] = largest_capacity
            return result
        cr2 = _bisect(lambda cr: exit_state(cr)["mass_capacity_kg_s"] - m, *bracket)
        out = exit_state(cr2)
        ct2, dh = out["Ctheta2_m_s"], out["dh_J_kg_air"]
        a2sound = math.sqrt(gamma * gas_r * out["Ts2_K"])
        mach_rel_eye = math.hypot(c1, ueye) / a1
        mach2 = math.hypot(cr2, ct2) / a2sound
        mrel_limit = float(config["mach_relative_eye_limit"])
        axial_limit_sq = (mrel_limit * mrel_limit * gamma * gas_r * t1 - ueye * ueye) / (1 + mrel_limit * mrel_limit * gamma * gas_r / (2 * cp))
        if axial_limit_sq > 0:
            vlimit = min(math.sqrt(axial_limit_sq), axial_sonic_v)
            min_eye_area = m / (eye_mass(vlimit) / aeye)
        else:
            vlimit, min_eye_area = None, None
        reasons = []
        if not float(config["flow_ratio_min"]) <= flow_ratio <= float(config["flow_ratio_max"]):
            reasons.append("flow ratio outside deliberately restricted uncalibrated model envelope")
        if not float(config["speed_ratio_min"]) <= nc_ratio <= float(config["speed_ratio_max"]):
            reasons.append("corrected speed outside deliberately restricted model envelope")
        if mach_rel_eye > mrel_limit:
            reasons.append("relative eye Mach exceeds declared screening limit")
        if mach2 > float(config["mach_exit_absolute_limit"]):
            reasons.append("absolute exit Mach exceeds declared low-order screening limit")
        if min_pitch_open <= 0:
            reasons.append("strip estimate of leading-edge relative throat is closed")
        warnings = ["unmeasured sigma and eta, zero prewhirl, uniform exit, constant properties, no 3D losses or map calibration",
                    "steady solution is not a stall/surge boundary or stability margin",
                    "tip gap is geometric cold assumption, not verified hot clearance"]
        incidence_hub = math.degrees(beta1_hub - beta1_metal_hub)
        incidence_tip = math.degrees(beta1_tip - beta1_metal_tip)
        if max(abs(incidence_hub), abs(incidence_tip)) > 5:
            warnings.append("zero-prewhirl inlet triangle differs from nominal LE metal angle by more than 5 deg; incidence is unresolved, not a diagnosed stall")
        if config.get("blade_geometry_symbolic"):
            warnings.append("baseline symbolic blade family has no aerodynamic or material definition; this is a hypothetical surrogate comparison")
        # Injected by load_shared()/system adapter from the one authoritative
        # system.properties.diagnostic_air_viscosity definition.
        viscosity_law = config["diagnostic_air_viscosity"]
        mu_ref = _positive(viscosity_law, "mu_ref_Pa_s")
        mu_tref = _positive(viscosity_law, "T_ref_K")
        mu_s = _positive(viscosity_law, "S_K", allow_zero=True)
        mu1 = mu_ref * (ts1 / mu_tref)**1.5 * (mu_tref + mu_s) / (ts1 + mu_s)
        re_d = rho1 * u2 * d2 / mu1
        density = float(config["screen_material_density_kg_m3"])
        nu = float(config["screen_poisson_ratio"])
        characteristic_stress = density * u2 * u2
        disk_center_stress = (3 + nu) / 8 * characteristic_stress
        alpha = float(config["screen_thermal_alpha_1_K"])
        expansion = [{"rotor_deltaT_K": float(dt),
                      "free_radial_growth_m": alpha * r2 * float(dt)}
                     for dt in config["screen_rotor_deltaT_K"]]
        result = {
            "status": "outside_model_envelope" if reasons else "conditional_model_solution",
            "valid": not reasons,
            "pressure_scope": "impeller_only",
            "model_type": "uncalibrated_adiabatic_Euler_velocity_triangle",
            "geometry_status": config.get("status", "unspecified"),
            "reasons": reasons, "warnings": warnings, "inputs": inputs,
            "Pt1_Pa": p1, "Tt1_K": t1, **out,
            "PR_impeller": out["Pt2_Pa"] / p1,
            "eta_tt_impeller": eta,
            "power_W": m * dh,
            "torque_N_m": m * dh / omega,
            "U2_m_s": u2,
            "Cax1_m_s": c1,
            "Ps1_Pa": ps1, "Ts1_K": ts1,
            "rho1_kg_m3": rho1,
            "Mach_axial_eye": c1 / a1,
            "Mach_relative_eye_tip": mach_rel_eye,
            "Mach_tip_speed_over_inlet_sound": u2 / a1,
            "Mach_absolute_exit": mach2,
            "Mach_relative_exit": math.hypot(cr2, u2 - ct2) / a2sound,
            "alpha2_from_radial_deg": math.degrees(math.atan2(ct2, cr2)),
            "beta1_zero_incidence_hub_deg": math.degrees(beta1_hub),
            "beta1_zero_incidence_tip_deg": math.degrees(beta1_tip),
            "incidence_hub_deg_triangle_minus_metal": incidence_hub,
            "incidence_tip_deg_triangle_minus_metal": incidence_tip,
            "A_eye_geometric_m2": aeye_geom,
            "A_eye_effective_assumed_m2": aeye,
            "A_eye_minimum_for_declared_Mrel_limit_m2": min_eye_area,
            "eye_sonic_capacity_kg_s": eye_capacity,
            "eye_strip_metal_projection_m2": eye_projection,
            "eye_strip_metal_open_fraction": projection_fraction,
            "eye_strip_relative_normal_throat_m2": eye_relative_throat,
            "eye_minimum_strip_pitch_normal_open_m": min_pitch_open,
            "A2_geometric_m2": a2_geom,
            "A2_metal_open_m2": a2_metal,
            "A2_effective_m2": a2,
            "exit_single_passage_normal_throat_m2": throat2_single,
            "tip_clearance_over_b2": gap / b2,
            "flow_ratio_q": flow_ratio,
            "corrected_speed_ratio": nc_ratio,
            "model_mdot_range_kg_s": [mscale * float(config["flow_ratio_min"]), mscale * float(config["flow_ratio_max"])],
            "phi_exit_Cr_over_U": cr2 / u2,
            "head_coefficient_dh_over_U2": dh / (u2 * u2),
            "Re_inlet_rho_U2_D2_over_mu": re_d,
            "mu_inlet_Pa_s": mu1,
            "diagnostic_air_viscosity_model": copy.deepcopy(viscosity_law),
            "roughness_scenarios": [{"k_m": float(k), "k_over_D2": float(k) / d2,
                                      "k_over_b2": float(k) / b2}
                                     for k in config["roughness_height_scenarios_m"]],
            "rotor_screen": {
                "status": "not_a_strength_clearance_or_speed_release",
                "hypothetical_density_kg_m3": density,
                "characteristic_rho_U2_MPa": characteristic_stress / 1e6,
                "solid_uniform_disk_center_stress_MPa": disk_center_stress / 1e6,
                "formula": "sigma_r(0)=sigma_theta(0)=(3+nu)/8*rho*omega^2*R^2; thin uniform solid disk, no bore/blades/thermal stress",
                "free_expansion_scenarios": expansion,
                "allowed_N_rpm": None,
                "remaining": ["certified material and temperature-dependent allowables", "actual disk/bore/fillet/attachment geometry", "blade centrifugal/bending loads", "thermal fields and constrained growth", "3D stress and fatigue/modal response", "balance/runout and containment review"],
            },
            "mechanical_permission": "HOLD_NO_ALLOWED_RPM_OR_TEMPERATURE",
            "definition": "Ctheta2=sigma*(U2-Cr2*cot(beta2)); dh=U2*Ctheta2; Pt2/Pt1=(1+eta*dh/(cp*Tt1))^(gamma/(gamma-1)); continuity solved with absolute static state",
        }
        return result
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError) as exc:
        return _failure(str(exc), inputs)


def load_shared(path: Path) -> tuple[dict, dict[str, dict]]:
    root = json.loads(path.read_text())
    variants = root["variants"]
    out = {}
    for name, variant in variants.items():
        cfg = copy.deepcopy(variant["compressor"])
        cfg["diagnostic_air_viscosity"] = copy.deepcopy(root["system"]["properties"]["diagnostic_air_viscosity"])
        out[name] = cfg
    return root, out


def _ref_inlet(root: dict) -> tuple[float, float]:
    sys = root["system"]
    ambient = sys["ambient"]
    cp = sys["properties"]["cp_air_J_kg_K"]
    gas_r = sys["properties"]["R_J_kg_K"]
    gamma = cp / (cp - gas_r)
    temperature = ambient["temperature_K"] + ambient["flight_velocity_m_s"]**2 / (2 * cp)
    pressure = ambient["pressure_Pa"] * (temperature / ambient["temperature_K"])**(gamma / (gamma - 1)) * sys["inlet_total_pressure_recovery"]
    return pressure, temperature


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).parents[1] / "shared" / "parameters.json")
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "results")
    args = parser.parse_args()
    raw = args.config.read_bytes()
    root, variants = load_shared(args.config)
    pt1, tt1 = _ref_inlet(root)
    args.out.mkdir(parents=True, exist_ok=True)
    refs, points, sweep, sensitivity = {}, [], [], []
    for name, cfg in variants.items():
        mref, nref = cfg["mdot_ref_kg_s"], cfg["N_ref_rpm"]
        ref = evaluate(mref, nref, pt1, tt1, cfg)
        refs[name] = ref
        points.append({"variant": name, "N_rpm": nref, "mdot_kg_s": mref,
                       **{k: ref.get(k) for k in ["status", "PR_impeller", "eta_tt_impeller", "dh_J_kg_air", "power_W", "U2_m_s", "Cax1_m_s", "Cr2_m_s", "Ctheta2_m_s", "Mach_relative_eye_tip", "Mach_absolute_exit", "A_eye_effective_assumed_m2", "A2_effective_m2", "tip_clearance_over_b2", "Re_inlet_rho_U2_D2_over_mu"]}})
        speeds = sorted(set(root["system"]["exploration"]["N_rpm"] + [nref]))
        for speed in speeds:
            # Same speed set for cross-variant comparison; q bounds remain explicit.
            for i in range(61):
                mdot = root["system"]["exploration"]["mdot_search_bounds_kg_s"][0] + i / 60 * (root["system"]["exploration"]["mdot_search_bounds_kg_s"][1] - root["system"]["exploration"]["mdot_search_bounds_kg_s"][0])
                result = evaluate(mdot, speed, pt1, tt1, cfg)
                sweep.append({"variant": name, "N_rpm": speed, "mdot_kg_s": mdot,
                              **{key: result.get(key) for key in ["status", "valid", "PR_impeller", "Pt2_Pa", "Tt2_K", "eta_tt_impeller", "dh_J_kg_air", "power_W", "Cr2_m_s", "Ctheta2_m_s", "Mach_relative_eye_tip", "Mach_absolute_exit", "flow_ratio_q"]},
                              "reasons": "; ".join(result.get("reasons", []))})
        for eta in cfg["eta_bounds"]:
            for sigma in cfg["slip_bounds"]:
                trial = copy.deepcopy(cfg)
                trial["eta_tt_impeller_ref"], trial["slip_factor"] = eta, sigma
                result = evaluate(mref, nref, pt1, tt1, trial)
                sensitivity.append({"variant": name, "eta_assumed": eta, "sigma_assumed": sigma,
                                    **{k: result.get(k) for k in ["status", "PR_impeller", "power_W", "dh_J_kg_air", "Pt2_Pa", "Tt2_K", "Mach_absolute_exit"]}})
    result = {"schema": "c5.compressor.results.v1", "config_file": str(args.config.resolve()),
              "config_sha256": hashlib.sha256(raw).hexdigest(),
              "pressure_scope": "impeller_only", "not_measured_map": True,
              "Pt1_Pa": pt1, "Tt1_K": tt1, "references": refs,
              "property_models": {"diagnostic_air_viscosity": copy.deepcopy(root["system"]["properties"]["diagnostic_air_viscosity"])},
              "surge_or_stall_margin": None, "allowed_N_rpm": None,
              "source_geometry": "NASA HECC/CC3 are separate reference benchmarks; new candidate geometry is designer-selected"}
    (args.out / "results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    _write_csv(args.out / "variant_reference_points.csv", points)
    _write_csv(args.out / "reduced_order_speed_flow_sweep.csv", sweep)
    _write_csv(args.out / "eta_slip_sensitivity.csv", sensitivity)
    print(json.dumps({"config_sha256": result["config_sha256"], "reference_points": points,
                      "sweep_rows": len(sweep), "sensitivity_rows": len(sensitivity)}, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
