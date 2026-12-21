"""Independent limiting-case and conservation checks for the screening module.

These checks verify implementation/bookkeeping, not experimental accuracy.
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path

import combustor_model as model


def run(config):
    c = model._config(config)
    checks = []

    def check(name, condition, evidence):
        if not condition:
            raise AssertionError((name, evidence))
        checks.append({"name": name, "pass": True, "evidence": evidence})

    hot = model.evaluate(.2, 220000, 400, 1100, c)
    cold = model.evaluate(.2, 220000, 400, 400, c, cold=True)
    check("supply_split_including_cooling_and_leak_closes",
          abs(sum(x["mdot_kg_s"] for x in hot["air_split"].values()) - .2) < 1e-12,
          hot["network"]["mass_residual_kg_s"])
    check("air_fuel_gas_leak_mass_closes", abs(hot["mass_balance"]["residual_kg_s"]) < 1e-12,
          hot["mass_balance"])
    check("hot_chemical_sensible_wall_leak_energy_closes",
          abs(hot["energy_balance"]["relative_residual"]) < 1e-12,
          hot["energy_balance"])
    check("cold_zero_fuel_and_same_species_energy_limit",
          cold["fuel_kg_s"] == 0 and abs(cold["energy_balance"]["relative_residual"]) < 1e-12,
          cold["energy_balance"])
    # At vanishing dp, compressible orifice flux must approach Bernoulli flux.
    rho = 220000 / (287 * 400)
    bernoulli = math.sqrt(2 * rho * 1.0)
    compressible = model.orifice_flux(220000, 400, 219999)
    check("orifice_small_dp_Bernoulli_limit",
          abs(compressible / bernoulli - 1) < 1e-5,
          {"compressible": compressible, "independent_Bernoulli": bernoulli})
    check("orifice_chokes_without_artificial_flow_growth",
          math.isclose(model.orifice_flux(220000, 400, 0),
                       model.orifice_flux(220000, 400, 50000), rel_tol=1e-12),
          model.orifice_flux(220000, 400, 0))
    # Independently compute the analytic sonic capacity gamma=cp/(cp-R).
    gamma = 1005 / (1005 - 287)
    analytic = 220000 / math.sqrt(400) * math.sqrt(gamma / 287) * (
        2 / (gamma + 1)) ** ((gamma + 1) / (2 * (gamma - 1)))
    rejected = model.static_from_total(analytic * .01 * 1.01, 220000, 400, .01)
    check("subsonic_plane_rejects_above_analytic_choked_capacity",
          not rejected["admissible"], rejected)
    lower_cd = copy.deepcopy(c)
    for row in lower_cd["geometry"]["hole_rows"]:
        row["Cd"] *= .85
    low = model.evaluate(.2, 220000, 400, 1100, lower_cd)
    check("fixed_flow_lower_Cd_requires_more_static_dp",
          low["network"]["hole_delta_p_static_Pa"] > hot["network"]["hole_delta_p_static_Pa"],
          {"nominal_dp": hot["network"]["hole_delta_p_static_Pa"],
           "lower_Cd_dp": low["network"]["hole_delta_p_static_Pa"]})
    primary_cd = copy.deepcopy(c)
    for row in primary_cd["geometry"]["hole_rows"]:
        if row["zone"] == "primary":
            row["Cd"] *= .85
    primary_low = model.evaluate(.2, 220000, 400, 1100, primary_cd)
    check("zone_Cd_changes_backsolved_fraction_instead_of_forcing_target",
          primary_low["air_split"]["primary"]["fraction_of_S4"] <
          hot["air_split"]["primary"]["fraction_of_S4"],
          {"nominal": hot["air_split"]["primary"],
           "lower_primary_Cd": primary_low["air_split"]["primary"]})
    conflicting = copy.deepcopy(c)
    conflicting["total_pressure_loss_fraction_ref"] = .001
    conflict = model.evaluate(.2, 220000, 400, 1100, conflicting)
    check("tiny_total_loss_conflicting_with_fixed_ports_is_flagged",
          not conflict["pressure_compatibility"]["admissible"] and
          conflict["unresolved_required_axial_static_drop_Pa"] < 0,
          conflict["unresolved_required_axial_static_drop_Pa"])
    unphysical = copy.deepcopy(c)
    unphysical["total_pressure_loss_fraction_ref"] = 1.1
    failed = model.evaluate(.2, 220000, 400, 1100, unphysical)
    check("loss_above_unity_is_not_silently_capped", not failed["admissible"] and failed["Pt5_Pa"] is None,
          {"loss_fraction": failed["loss_fraction"], "Pt5_Pa": failed["Pt5_Pa"]})
    tw = model.wall_temperature(1800, 400, 160, 160, .3, .3)
    check("thin_wall_radiation_convection_energy_balance",
          abs(tw["balance_residual_W_m2"]) < 1e-7 and 400 < tw["metal_temperature_scenario_K"] < 1800,
          tw)
    check("unknown_spray_is_not_filled_by_hydraulic_scaling",
          all(x["SMD_um"] is None for x in model.injector_hydraulic_scenarios(hot, c)),
          "Every hydraulic comparison leaves SMD and actual spray angle null")
    return {"all_pass": True, "check_count": len(checks), "checks": checks,
            "scope": "Mathematical limits and conservation only; not a flow/combustion/thermal validation"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--parameters", type=Path, default=Path(__file__).with_name("proposed_parameters.json"))
    parser.add_argument("--variant")
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("verification.json"))
    args = parser.parse_args()
    parameter_bytes = args.parameters.read_bytes()
    data = json.loads(parameter_bytes)
    if args.variant:
        data = data["variants"][args.variant]
    result = run(data)
    result["input_parameters_sha256"] = hashlib.sha256(parameter_bytes).hexdigest()
    result["variant"] = args.variant
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"all_pass": result["all_pass"], "checks": result["check_count"], "out": str(args.out)}))
