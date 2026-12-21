#!/usr/bin/env python3
"""Reproduce C2 rotor screening, NOT a rotor fabrication/operating specification.

Standard library only. Output is deterministic. No allowable strength, safe RPM,
fit, heat treatment, preload, tightening torque or spin-test speed is selected.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path


def write_csv(folder: Path, name: str, rows: list[dict]) -> None:
    if not rows:
        return
    with (folder / name).open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def calculate(additional_rpm: list[float]) -> dict:
    rpms = sorted(set([30000, 45000, 60000, 75000, 90000, 100000, 103000,
                       117000, 120000] + additional_rpm))
    if any(n <= 0 or not math.isfinite(n) for n in rpms):
        raise ValueError("RPM must be finite and positive")
    materials = {
        "generic_aluminium_assumption": {"density_kg_m3": 2700.0, "poisson": 0.33},
        "generic_nickel_alloy_assumption": {"density_kg_m3": 8200.0, "poisson": 0.30},
    }
    rotors = [
        ("C1_compressor_envelope", 0.140, "generic_aluminium_assumption"),
        ("C1_turbine_envelope", 0.120, "generic_nickel_alloy_assumption"),
    ]
    speed_rows = []
    imbalance_rows = []
    balance_grade_rows = []
    torque_rows = []
    for n in rpms:
        omega = 2 * math.pi * n / 60
        for name, diameter, material in rotors:
            p = materials[material]
            tip = omega * diameter / 2
            scale = p["density_kg_m3"] * tip ** 2
            speed_rows.append({
                "rotor": name, "rpm_screening_not_authorized": n,
                "diameter_m_packaging_only": diameter,
                "frequency_1x_Hz": n / 60,
                "tip_speed_m_s": tip,
                "material_assumption": material,
                "rho_U2_MPa_not_allowable": scale / 1e6,
                "ideal_solid_disc_centre_stress_MPa_not_actual_rotor": (3 + p["poisson"]) / 8 * scale / 1e6,
                "uniform_disc_kinetic_energy_J_per_kg": tip ** 2 / 4,
            })
        for unbalance_g_mm in [0.01, 0.1, 1.0, 2.0]:
            imbalance_rows.append({
                "rpm_screening_not_authorized": n,
                "unbalance_g_mm_assumed": unbalance_g_mm,
                "unbalance_kg_m": unbalance_g_mm * 1e-6,
                "harmonic_excitation_N_not_bearing_reaction": unbalance_g_mm * 1e-6 * omega ** 2,
            })
        for grade in [1.0, 2.5, 6.3]:
            for mass in [0.2, 0.5]:
                eccentricity_mm = grade / omega
                balance_grade_rows.append({
                    "rpm_screening_not_authorized": n,
                    "G_mm_s_example_not_acceptance_grade": grade,
                    "rotor_mass_kg_assumed": mass,
                    "specific_unbalance_um": eccentricity_mm * 1000,
                    "total_unbalance_g_mm_example_not_plane_allocation": mass * 1000 * eccentricity_mm,
                })
        torque = 14900 / omega
        for diameter in [0.008, 0.010, 0.016]:
            torque_rows.append({
                "rpm_screening_not_authorized": n,
                "compressor_power_W_conditional_cycle_example": 14900,
                "torque_N_m_without_startup_or_bearing_losses": torque,
                "solid_shaft_diameter_m_assumed": diameter,
                "ideal_torsional_surface_shear_MPa_without_bending_not_strength_approval":
                    16 * torque / (math.pi * diameter ** 3) / 1e6,
            })

    thermal_rows = []
    thermal_cases = [
        ("compressor_radius", 0.070, 23e-6, 100, "generic_aluminium_assumption"),
        ("compressor_radius", 0.070, 23e-6, 200, "generic_aluminium_assumption"),
        ("turbine_radius", 0.060, 13e-6, 400, "generic_nickel_alloy_assumption"),
        ("turbine_radius", 0.060, 13e-6, 600, "generic_nickel_alloy_assumption"),
        ("turbine_radius", 0.060, 13e-6, 800, "generic_nickel_alloy_assumption"),
        ("shaft_length", 0.300, 12e-6, 100, "generic_steel_assumption"),
        ("shaft_length", 0.300, 12e-6, 300, "generic_steel_assumption"),
        ("bearing_housing_length", 0.300, 23e-6, 50, "generic_aluminium_assumption"),
        ("bearing_housing_length", 0.300, 23e-6, 150, "generic_aluminium_assumption"),
    ]
    for part, length, alpha, delta_t, material in thermal_cases:
        thermal_rows.append({
            "dimension": part, "initial_dimension_m_assumed": length,
            "mean_alpha_per_K_assumed": alpha, "metal_delta_T_K_assumed": delta_t,
            "material_assumption": material,
            "linear_growth_mm_without_gradients_or_centrifugal_growth": length * alpha * delta_t * 1000,
            "provenance": "assumed_scalar_sensitivity_not_material_certificate",
        })
    # A sourced CTE conversion is kept separate from the generic assumptions.
    alpha_718 = 8.39e-6 * 1.8  # in/in/degF -> per K; Special Metals Table 5
    delta_t_718 = (1200 - 70) * 5 / 9
    thermal_rows.append({
        "dimension": "source_IN718_turbine_radius_example",
        "initial_dimension_m_assumed": 0.060,
        "mean_alpha_per_K_assumed": alpha_718,
        "metal_delta_T_K_assumed": delta_t_718,
        "material_assumption": "Special_Metals_IN718_Table5_sample_condition_only",
        "linear_growth_mm_without_gradients_or_centrifugal_growth": 0.060 * alpha_718 * delta_t_718 * 1000,
        "provenance": "S05_Table5_70F_to1200F_CTE_source_radius_assumed_not_specification",
    })

    gap_rows = []
    for shroud_delta in [50, 200, 600]:
        rotor_growth = 0.060 * 13e-6 * 600
        shroud_growth = 0.0605 * 17e-6 * shroud_delta
        gap_rows.append({
            "rotor_radius_m_assumed": 0.060,
            "shroud_bore_radius_m_assumed": 0.0605,
            "rotor_mean_alpha_per_K_assumed": 13e-6,
            "shroud_mean_alpha_per_K_assumed": 17e-6,
            "rotor_metal_delta_T_K_assumed": 600,
            "shroud_metal_delta_T_K_assumed": shroud_delta,
            "rotor_radius_growth_mm": rotor_growth * 1000,
            "shroud_radius_growth_mm": shroud_growth * 1000,
            "change_in_radial_gap_mm_thermal_only": (shroud_growth - rotor_growth) * 1000,
            "cold_gap_mm_required_from_design_not_selected": None,
        })
    axial_rows = []
    for shaft_delta, housing_delta in [(100, 50), (300, 50), (100, 150)]:
        shaft_growth = .300 * 12e-6 * shaft_delta
        housing_growth = .300 * 23e-6 * housing_delta
        axial_rows.append({
            "length_m_assumed": .300,
            "shaft_metal_delta_T_K_assumed": shaft_delta,
            "housing_metal_delta_T_K_assumed": housing_delta,
            "shaft_growth_mm": shaft_growth * 1000,
            "housing_growth_mm": housing_growth * 1000,
            "shaft_minus_housing_growth_mm": (shaft_growth - housing_growth) * 1000,
        })
    pressure_rows = []
    for dp in [50000, 100000, 200000]:
        area = math.pi * 0.140 ** 2 / 4
        pressure_rows.append({
            "disc_diameter_m_assumed": .140,
            "full_projected_area_m2_not_effective_pressure_area": area,
            "uniform_delta_p_Pa_assumed": dp,
            "delta_p_A_N_not_actual_net_axial_load": dp * area,
        })
    critical_rows = []
    for diameter in [.008, .010, .016]:
        for span in [.100, .200, .300, .405]:
            # Uniform simply-supported Euler-Bernoulli beam, self mass only.
            E, rho = 200e9, 7850.0
            area = math.pi * diameter ** 2 / 4
            I = math.pi * diameter ** 4 / 64
            omega1 = math.pi ** 2 / span ** 2 * math.sqrt(E * I / (rho * area))
            critical_rows.append({
                "shaft_diameter_m_assumed": diameter,
                "bearing_span_m_assumed": span,
                "E_Pa_assumed": E, "rho_kg_m3_assumed": rho,
                "bare_uniform_beam_first_bending_Hz": omega1 / (2 * math.pi),
                "bare_uniform_beam_sync_critical_rpm_NOT_actual_rotor": omega1 * 60 / (2 * math.pi),
            })

    lbf_to_N = 4.4482216152605
    bearing_rows = [
        {
            "manufacturer": "NSK", "designation": "7000CTYNSULP4",
            "source_id": "S01", "bore_mm": 10, "OD_mm": 26, "width_mm": 8,
            "contact_angle_deg": 15,
            "basic_dynamic_C_N": 6700, "basic_static_C0_N": 2490,
            "catalogue_grease_rpm_NOT_engine_approval": 63000,
            "catalogue_oil_air_rpm_NOT_engine_approval": 80000,
            "load_value_is_not_continuous_allowed_load": True,
            "preload_selected_N": None,
            "selection_status": "comparison_only_full_arrangement_thermal_and_lubrication_TBD",
        },
        {
            "manufacturer": "SKF", "designation": "7000 CD/HCP4A",
            "source_id": "S02", "bore_mm": 10, "OD_mm": 26, "width_mm": 8,
            "contact_angle_deg": 15,
            "basic_dynamic_C_N": 980 * lbf_to_N,
            "basic_static_C0_N": 373 * lbf_to_N,
            "catalogue_grease_rpm_NOT_engine_approval": 90000,
            "catalogue_oil_air_rpm_NOT_engine_approval": 140000,
            "load_value_is_not_continuous_allowed_load": True,
            "preload_selected_N": None,
            "selection_status": "comparison_only_rounded_imperial_loads_converted_hybrid_open_unlubricated_not_universally_matched",
        },
    ]
    speed_correction_rows = []
    for preload, factor in [("A", .81), ("B", .75), ("C", .65), ("D", .40)]:
        speed_correction_rows.append({
            "manufacturer": "SKF", "series": "70_D",
            "arrangement_example_not_selected": "DB_two_rigidly_preloaded_matched_bearings",
            "preload_class_example_not_selected": preload,
            "source_speed_factor": factor,
            "catalogue_grease_rpm_times_factor_example": 90000 * factor,
            "catalogue_oil_air_rpm_times_factor_example": 140000 * factor,
            "catalogue_full_conditions_still_required": True,
        })

    return {
        "metadata": {
            "scope": "SCREENING ONLY — NOT FOR FABRICATION OR OPERATION",
            "review_date_KST": "2026-10-21",
            "C1_diameters_are_packaging_assumptions": True,
            "rpm_grid_is_not_an_allowable_operating_range": True,
            "actual_rpm_rotor_material_fits_preload_hot_clearance_and_torque_are_unresolved": True,
            "CFD_FEA_rotordynamics_hardware_tests_performed": False,
            "power_input": "root conditional cycle example, compressor power 14.9 kW; no map/rpm fixed",
        },
        "source_urls": {
            "S01": "https://www.nsk.com/engineering/7000ctynsulp4-apn.html",
            "S02": "https://www.skf.com/us/products/super-precision-bearings/angular-contact-ball-bearings/productid-7000%20CD%2FHCP4A?failover=true",
            "S03": "https://www.skf.com/binaries/pub12/Images/0901d19680495562-Super-precision-bearings-catalogue---13383_2-EN_tcm_12-129877.pdf",
            "S04": "https://www.skf.com/us/products/rolling-bearings/principles-of-rolling-bearing-selection/bearing-selection-process/bearing-execution/selecting-internal-clearance-or-preload/selecting-preload",
            "S05": "https://www.specialmetals.com/documents/technical-bulletins/inconel/inconel-alloy-718.pdf",
            "S06": "https://www.gtba.co.uk/engine_designs/schreckling.php",
            "S07": "https://www.gtba.co.uk/engine_designs/kj66.php",
            "S08": "https://www.nsk.com/eu-en/products/data-sheets/grease-oil-air-lubrication/",
            "S09": "https://bearingshop.co.kr/amp/product/detail.html?product_no=11040",
            "S10": "https://bearingworks.co.kr/134/?idx=2882",
            "S11": "https://www.iso.org/standard/54074.html",
            "S12": "https://balancetechnology.com/resources/iso-21940-balance-tolerance-calculator/",
            "S13": "https://www.schaeffler.com/remotemedien/media/_shared_media/08_media_library/01_publications/schaeffler_2/catalogue_1/downloads_6/sp1_de_en.pdf",
        },
        "assumptions": {
            "rpm_grid": rpms, "stress_materials": materials,
            "C1_symbolic_shaft_diameter_mm": 16,
            "C1_symbolic_shaft_axial_extent_mm": 405,
            "C1_actual_bearing_positions": None,
            "rotor_allowable_rpm": None,
            "material_strength_allowables_MPa": None,
            "bearing_temperature_limit_C_selected": None,
            "hot_tip_clearance_mm_selected": None,
            "tightening_torque_N_m_selected": None,
        },
        "rotor_sensitivity": speed_rows,
        "imbalance_sensitivity": imbalance_rows,
        "balance_grade_examples": balance_grade_rows,
        "shaft_torque_sensitivity": torque_rows,
        "thermal_growth": thermal_rows,
        "thermal_gap_change_examples": gap_rows,
        "axial_differential_growth": axial_rows,
        "pressure_force_scale": pressure_rows,
        "bare_shaft_critical_speed_sensitivity": critical_rows,
        "bearing_catalogue_comparison": bearing_rows,
        "bearing_speed_correction_examples": speed_correction_rows,
        "sourced_material_reference": {
            "IN718_annealed_density_lb_in3": .296,
            "IN718_annealed_density_kg_m3_converted": .296 * .45359237 / .0254 ** 3,
            "IN718_mean_CTE_from70F_to1200F_per_F": 8.39e-6,
            "IN718_mean_CTE_from70F_to1200F_per_K_converted": alpha_718,
            "IN718_reference_not_fabrication_specification": True,
            "source_id": "S05",
        },
        "catalogue_price_reference_not_purchase_quote": {
            "source_id": "S09", "currency": "KRW", "display_price": 22280,
            "product_title_lists": ["7000CTYNSULP4", "7000A5TYNSULP4"],
            "exact_option_price_verified": False,
            "VAT_status": "unverified", "shipping_KRW": None,
            "quantity_or_set_definition": "unverified",
            "bearing_count_selected": None,
            "may_be_counted_as_approved_engine_BOM": False,
        },
        "requirements_assessment": {
            "directly_fabricated_compressor_C1": "unproven_no_released_aero_structural_material_or_test_package",
            "purchase_compressor_alternative_meets_user_DIY_fan": False,
            "50_manwon_all_in": "unproven_missing_machining_balance_material_lube_and_test_quotes",
            "600_second_continuous_operation": "unproven_no_hot_thermal_life_test",
            "cart_30kg_15m_s": "rotor_review_cannot_establish_net_thrust_or_total_mass",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--rpm", type=float, action="append", default=[],
                        help="add a sensitivity point; does NOT authorize operation")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    data = calculate(args.rpm)
    with (args.out / "results.json").open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    for key, value in data.items():
        if isinstance(value, list):
            write_csv(args.out, key + ".csv", value)
    print("Wrote results.json and 11 CSV tables. Screening only; no operating approval.")
    for n in [60000, 100000]:
        rows = [r for r in data["rotor_sensitivity"] if r["rpm_screening_not_authorized"] == n]
        print(f"{n:6d} rpm: compressor/turbine U = " +
              "/".join(f"{r['tip_speed_m_s']:.2f}" for r in rows) + " m/s")


if __name__ == "__main__":
    main()
