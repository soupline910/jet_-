#!/usr/bin/env python3
"""Reproduce the combustion/fuel conditional screen using only the standard library.
No hardware tests, CFD, combustion simulation, nozzle SMD model or certified design.
"""
from __future__ import annotations
import argparse
import csv
import json
import math
from pathlib import Path

US_GAL_M3 = 0.003785411784
BAR_PA = 100000.0


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    columns = list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def nozzle_dp_for_mass(mass_kg_s: float, count: int, gph: float,
                       density_kg_m3: float, capacity_multiplier: float = 1.0) -> float:
    """Constant Cd density correction only; unknown viscosity/spray effects excluded."""
    reference_mass_kg_s = gph * US_GAL_M3 / 3600.0 * 820.0 * count
    return 7.0 * BAR_PA * (mass_kg_s / (reference_mass_kg_s * capacity_multiplier)) ** 2 * 820.0 / density_kg_m3


def laminar_pipe(q_m3_s: float, density: float, nu_m2_s: float,
                 length_m: float, inside_diameter_m: float) -> dict:
    area = math.pi * inside_diameter_m ** 2 / 4.0
    velocity = q_m3_s / area
    reynolds = velocity * inside_diameter_m / nu_m2_s
    mu = density * nu_m2_s
    dp = 128.0 * mu * length_m * q_m3_s / (math.pi * inside_diameter_m ** 4)
    return {'velocity_m_s': velocity, 'Re': reynolds,
            'pressure_loss_Pa_if_laminar': dp,
            'laminar_formula_applicable_screen': reynolds < 2000.0}


def calculate(a: dict) -> tuple[dict, dict[str, list[dict]]]:
    p = a['cycle_point']
    fa = a['fuel_assumptions']
    fs = a['fuel_system_assumptions']
    nref = a['nozzle_reference']
    rho = fa['density_kg_m3']
    mf = p['fuel_mass_flow_kg_s']
    q = mf / rho
    mass_hold = mf * fa['hold_seconds']
    volume_hold_L = q * fa['hold_seconds'] * 1000.0
    tank = a['tank_example_assumptions']
    # An unknown acceleration quantity is excluded from this illustrative lower
    # bound, never represented as a measured/selected zero consumption.
    acceleration_extra_L = tank['acceleration_extra_volume_L']
    tank_demand_L = volume_hold_L * (1.0 + tank['hold_reserve_fraction']) + tank['start_additional_volume_L'] + (acceleration_extra_L if acceleration_extra_L is not None else 0.0)
    gross_tank_L = tank_demand_L / (tank['max_fill_fraction_of_gross'] - tank['unusable_fraction_of_gross'])
    departure_fuel_mass_kg = gross_tank_L * tank['max_fill_fraction_of_gross'] * rho / 1000.0
    hold = {
        'fuel_mass_flow_kg_s': mf, 'fuel_mass_flow_kg_h': mf * 3600.0,
        'fuel_volume_flow_mL_min': q * 60000000.0,
        'fuel_mass_600s_kg': mass_hold, 'fuel_volume_600s_L': volume_hold_L,
        'fuel_density_assumed_kg_m3': rho,
        'fuel_LHV_power_W': p['fuel_LHV_power_W'],
        'overall_equivalence_ratio_if_stoich_fa_0p0684': p['fuel_air_ratio'] / 0.0684,
        'hold_only_nonfuel_mass_budget_kg': 30.0 - mass_hold,
        'tank_example_requested_usable_volume_L': tank_demand_L,
        'tank_example_minimum_gross_volume_L': gross_tank_L,
        'tank_example_departure_fuel_mass_kg': departure_fuel_mass_kg,
        'tank_example_nonfuel_mass_budget_kg': 30.0 - departure_fuel_mass_kg,
        'tank_example_is_a_selected_tank': False,
        'startup_and_acceleration_closed': False,
        'actual_acceleration_extra_volume_L': acceleration_extra_L,
        'unknown_acceleration_fuel_excluded_from_example': acceleration_extra_L is None,
    }
    pressure_metadata = {
        'Pc_proxy_abs_bar': fs['combustor_local_static_proxy_Pa'] / BAR_PA,
        'Pc_proxy_source': 'cycle_A_Pt3_as_conservative_steady_local_static_upper_proxy_NOT_measurement',
        'Pc_proxy_does_not_cover_pressure_oscillations': True,
        'ambient_abs_bar': fs['ambient_abs_pressure_Pa'] / BAR_PA,
        'tank_static_abs_bar': fs['fuel_tank_static_abs_pressure_Pa'] / BAR_PA,
        'downstream_loss_assumed_bar': fs['downstream_line_filter_valve_loss_assumed_Pa'] / BAR_PA,
        'suction_loss_assumed_bar': fs['suction_loss_assumed_Pa'] / BAR_PA,
        'nozzle_scaling_assumes_constant_Cd': True,
        'BFP_manufacturer_pressure_reference_confirmed': False,
        'BFP_comparison_interpretation': '12bar_as_gauge_limit_with_vented_atmospheric_tank_only_pending_manufacturer_confirmation',
    }
    nozzles = []
    for count, gph in [(4, .60), (6, .40), (8, .20), (8, .25), (8, .30), (8, .35), (8, .40)]:
        dp = nozzle_dp_for_mass(mf, count, gph, rho)
        pout_abs = fs['combustor_local_static_proxy_Pa'] + dp + fs['downstream_line_filter_valve_loss_assumed_Pa']
        pump_inlet_abs = fs['fuel_tank_static_abs_pressure_Pa'] - fs['suction_loss_assumed_Pa']
        nozzles.append({
            'count_comparison_only': count, 'individual_reference_USgal_h_at_7bar': gph,
            'density_assumed_kg_m3': rho, 'target_individual_mass_g_s': mf / count * 1000.0,
            'target_individual_volume_mL_min': q / count * 60000000.0,
            'nozzle_dp_required_bar_Cd_constant_only': dp / BAR_PA,
            'fuel_outlet_abs_bar': pout_abs / BAR_PA,
            'fuel_outlet_gauge_bar': (pout_abs - fs['ambient_abs_pressure_Pa']) / BAR_PA,
            'pump_differential_required_bar': (pout_abs - pump_inlet_abs) / BAR_PA,
            'not_a_selected_count_or_spray_pattern': True,
            'viscosity_and_atomization_validated': False,
            **pressure_metadata,
        })
    nominal_dp = nozzle_dp_for_mass(mf, nref['assumed_count_for_C1_comparison_only'], .30, rho)
    tolerance = []
    for baseline in ['7bar_USgalh', '10bar_specified_mass']:
        for mult in [.94, 1.0, 1.06]:
            if baseline == '7bar_USgalh':
                dp = nominal_dp / mult ** 2
            else:
                reference_mass = nref['alternate_specified_mass_kg_h'] * 8 / 3600.0
                dp = nref['alternate_differential_pressure_Pa'] * (mf / (reference_mass * mult)) ** 2 * nref['alternate_density_kg_m3'] / rho
            pout_abs = fs['combustor_local_static_proxy_Pa'] + dp + fs['downstream_line_filter_valve_loss_assumed_Pa']
            tolerance.append({'baseline': baseline, 'all_nozzle_capacity_multiplier_comparison': mult,
                              'nozzle_dp_bar_Cd_constant_only': dp / BAR_PA,
                              'pump_out_gauge_bar_at_assumed_losses_and_Pc': (pout_abs - fs['ambient_abs_pressure_Pa']) / BAR_PA,
                              'BFP_12bar_kerosene_limit_exceeded_under_gauge_interpretation': (pout_abs - fs['ambient_abs_pressure_Pa']) > 12 * BAR_PA,
                              'viscosity_and_spray_validated': False,
                              'assumed_count_only': 8, 'individual_USgal_h_at_7bar': .30,
                              'density_assumed_kg_m3': rho, **pressure_metadata})
    turndown = [{'fraction_of_nominal_demand_only': frac,
                 'fuel_mass_kg_h': mf * frac * 3600.0,
                 'required_nozzle_dp_bar_constant_Cd': nominal_dp * frac ** 2 / BAR_PA,
                 'not_a_validated_engine_operating_point': True,
                 'assumed_count_only': 8, 'individual_USgal_h_at_7bar': .30,
                 'density_assumed_kg_m3': rho, **pressure_metadata}
                for frac in [.25, .5, 1.0, 1.25, 1.5]]
    separate_rows = []
    if a.get('separately_resized_case_comparison'):
        other = a['separately_resized_case_comparison']
        separate_dp = nozzle_dp_for_mass(other['fuel_mass_flow_kg_s'], 8, .30, rho)
        pout_abs = fs['combustor_local_static_proxy_Pa'] + separate_dp + fs['downstream_line_filter_valve_loss_assumed_Pa']
        pump_inlet_abs = fs['fuel_tank_static_abs_pressure_Pa'] - fs['suction_loss_assumed_Pa']
        separate_rows.append({
            **other,
            'assumed_count_for_comparison_only': 8,
            'individual_reference_USgal_h_at_7bar': .30,
            'density_assumed_kg_m3': rho,
            'required_nozzle_dp_bar_Cd_constant_only': separate_dp / BAR_PA,
            'pump_outlet_abs_bar': pout_abs / BAR_PA,
            'pump_outlet_gauge_bar': (pout_abs - fs['ambient_abs_pressure_Pa']) / BAR_PA,
            'pump_differential_required_bar': (pout_abs - pump_inlet_abs) / BAR_PA,
            'X04_17bar_catalog_max_insufficient_under_these_assumptions': pout_abs - pump_inlet_abs > 17.0 * BAR_PA,
            'not_valid_for_actual_acceleration_schedule_or_tank_consumption': True,
            **pressure_metadata,
        })
    g = a['geometry_assumptions_from_C1']
    gas_area = math.pi * (g['liner_gas_outer_radius_m'] ** 2 - g['liner_gas_inner_radius_m'] ** 2)
    volume = gas_area * g['liner_gas_length_m']
    rho_cold = p['Pt3_Pa'] / (287.0 * p['Tt3_K'])
    rho_hot = p['Pt4_Pa'] / (287.0 * p['Tt4_K'])
    geometry = {
        'unperforated_nominal_full_annular_gas_area_m2': gas_area,
        'nominal_annular_volume_L': volume * 1000.0,
        'cold_density_proxy_kg_m3': rho_cold, 'hot_density_proxy_kg_m3': rho_hot,
        'cold_uniform_bulk_transit_ms': rho_cold * volume / p['air_mass_flow_kg_s'] * 1000.0,
        'hot_uniform_bulk_transit_ms': rho_hot * volume / p['hot_gas_mass_flow_kg_s'] * 1000.0,
        'cold_uniform_bulk_velocity_m_s': p['air_mass_flow_kg_s'] / (rho_cold * gas_area),
        'hot_uniform_bulk_velocity_m_s': p['hot_gas_mass_flow_kg_s'] / (rho_hot * gas_area),
        'note': 'Uses total P,T as low-Mach static proxies and full geometric volume. No recirculation-zone residence time, flame stability, or evaporation guarantee.'
    }
    cone = []
    for angle in [60, 80]:
        for wall, distance in [('outer', g['liner_gas_outer_radius_m'] - g['nozzle_axis_radius_m']), ('inner', g['nozzle_axis_radius_m'] - g['liner_gas_inner_radius_m'])]:
            axial = distance / math.tan(math.radians(angle / 2.0))
            cone.append({'nominal_free_cone_angle_deg': angle, 'wall': wall,
                         'radial_distance_mm': distance * 1000.0,
                         'geometric_intersection_distance_downstream_mm': axial * 1000.0,
                         'assumption': 'Straight freely expanding cone, no gas shear/evaporation/droplet dynamics; geometric warning only, not actual impingement prediction.'})
    pattern = []
    for pf in [.10, .20, .25, .40]:
        tmax = p['Tt4_K'] + pf * (p['Tt4_K'] - p['Tt3_K'])
        pattern.append({'assumed_pattern_factor': pf, 'mean_TIT_K': p['Tt4_K'], 'inlet_Tt3_K': p['Tt3_K'],
                        'peak_gas_temperature_K': tmax, 'peak_gas_temperature_C': tmax - 273.15,
                        'not_metal_temperature': True})
    primary = []
    for fraction in [.15, .20, .25, .30, .40]:
        primary.append({'assumed_primary_air_fraction': fraction,
                        'primary_air_mass_kg_s': p['air_mass_flow_kg_s'] * fraction,
                        'primary_zone_equivalence_ratio_if_all_fuel_here': p['fuel_air_ratio'] / (fraction * .0684),
                        'not_an_air_split_recommendation': True})
    effective_area = []
    for fraction in [.005, .01, .02, .05]:
        dp = p['Pt3_Pa'] * fraction
        acd = p['air_mass_flow_kg_s'] / math.sqrt(2.0 * rho_cold * dp)
        effective_area.append({'assumed_plenum_to_liner_static_dp_fraction_Pt3': fraction,
                               'assumed_static_dp_Pa': dp,
                               'whole_airflow_effective_CdA_mm2': acd * 1e6,
                               'not_total_pressure_loss_or_hole_geometry': True})
    pipes = []
    for dmm in [1.6, 2.0, 2.6, 4.0, 4.572]:
        for nu in [1.3e-6, 3.4e-6]:
            result = laminar_pipe(q, rho, nu, 1.0, dmm / 1000.0)
            pipes.append({'assumed_line_ID_mm': dmm, 'assumed_line_length_m': 1.0,
                          'assumed_nu_cSt': nu * 1e6, **result,
                          'excludes_fittings_filter_valve_manifold': True})
    battery = a['battery_example_assumptions']
    loads = [
        {'load': 'pump_catalog_max_plus_valve_controls', 'assumed_W': battery['pump_max_catalog_input_W'] + battery['valve_assumed_W'] + battery['controls_assumed_W'], 'assumed_s': battery['hold_s']},
        {'load': 'starter', 'assumed_W': battery['starter_assumed_W'], 'assumed_s': battery['starter_assumed_s']},
        {'load': 'igniter', 'assumed_W': battery['igniter_assumed_W'], 'assumed_s': battery['igniter_assumed_s']},
        {'load': 'cooldown', 'assumed_W': battery['cooling_assumed_W'], 'assumed_s': battery['cooling_assumed_s']},
    ]
    for load in loads:
        load['energy_Wh'] = load['assumed_W'] * load['assumed_s'] / 3600.0
    delivered_Wh = sum(load['energy_Wh'] for load in loads)
    nameplate_Wh = delivered_Wh / (battery['aggregate_delivery_efficiency'] * battery['usable_fraction'])
    batt = {'assumed_delivered_energy_Wh': delivered_Wh, 'nameplate_energy_lower_bound_with_assumptions_Wh': nameplate_Wh,
            '24V_example_capacity_Ah_energy_only': nameplate_Wh / 24.0,
            'starter_24V_example_current_A_without_other_simultaneous_loads': battery['starter_assumed_W'] / (24.0 * battery['aggregate_delivery_efficiency']),
            'not_a_selected_battery_or_actual_starter': True}
    residual = [{'assumed_hot_metal_mass_kg': mass, 'assumed_cp_J_kg_K': 500.0,
                 'assumed_metal_deltaT_K': dt, 'sensible_heat_J': mass * 500.0 * dt,
                 'not_gas_TIT_and_not_actual_cooldown_load': True}
                for mass in [1.0, 2.0, 4.0] for dt in [300.0, 600.0]]
    costs = [
        {'component': 'Danfoss 0.30x60S retail benchmark; supplier stock only 1', 'comparison_quantity': 8,
         'currency': 'GBP', 'unit_price_ex_local_VAT': 9.10, 'line_ex_local_VAT': 72.80,
         'line_budget_KRW_ex_tax_shipping': 72.80 * a['currency_budget_assumptions_KRW_per_unit']['GBP'],
         'source': 'S03', 'actual_quote_or_sufficient_stock': False},
        {'component': 'Burkert 6013 152675 shortlist', 'comparison_quantity': 1,
         'currency': 'EUR', 'unit_price_ex_local_VAT': 72.68, 'line_ex_local_VAT': 72.68,
         'line_budget_KRW_ex_tax_shipping': 72.68 * a['currency_budget_assumptions_KRW_per_unit']['EUR'],
         'source': 'S11', 'actual_quote_or_sufficient_stock': False},
    ]
    cost = {'two_component_benchmark_subtotal_KRW_ex_tax_shipping': sum(x['line_budget_KRW_ex_tax_shipping'] for x in costs),
            'budget_500000_remaining_before_all_unpriced_items_KRW': 500000.0 - sum(x['line_budget_KRW_ex_tax_shipping'] for x in costs),
            'complete_procurement_total_available': False}
    assert math.isclose(mf * 600.0, mass_hold)
    assert math.isclose(nozzle_dp_for_mass(mf / 2, 8, .30, rho), nominal_dp / 4, rel_tol=1e-12)
    assert fs['combustor_local_static_proxy_Pa'] > fs['ambient_abs_pressure_Pa']
    assert all(x['fuel_outlet_abs_bar'] > x['fuel_outlet_gauge_bar'] for x in nozzles)
    return ({'scope': a['scope'], 'cycle_source': a['cycle_source'], 'cycle_source_sha256': a['cycle_source_sha256'],
             'pressure_interpretation_for_independent_reuse': pressure_metadata,
             'conditional_interfaces': p, 'hold_and_tank': hold, 'geometry_bulk_screen': geometry,
             'nozzle_comparisons': nozzles, 'nozzle_reference_and_tolerance_sensitivity': tolerance,
             'fuel_demand_turndown_sensitivity': turndown, 'pattern_factor_sensitivity': pattern,
             'separately_resized_case_not_a_same_engine_acceleration_point': separate_rows,
             'primary_air_fraction_sensitivity': primary, 'cold_effective_area_sensitivity': effective_area,
             'spray_cone_geometry_only': cone, 'line_hydraulic_sensitivity': pipes,
             'battery_example': batt, 'residual_heat_sensitivity': residual,
             'cost_benchmark': cost, 'hardware_test_performed': False, 'CFD_performed': False,
             'selected_complete_fuel_system': False,
             'verification': 'Python unit conversions, mass/time bookkeeping, pressure reference bookkeeping, square-root scaling relation assertions only.'},
            {'nozzle_comparisons.csv': nozzles, 'nozzle_tolerance.csv': tolerance,
             'turndown_sensitivity.csv': turndown, 'pattern_factor.csv': pattern,
             'separate_case_pressure.csv': separate_rows,
             'primary_air_sensitivity.csv': primary, 'effective_area_sensitivity.csv': effective_area,
             'spray_cone_geometry.csv': cone, 'line_hydraulics.csv': pipes,
             'battery_example.csv': loads, 'residual_heat.csv': residual, 'cost_benchmark.csv': costs})


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', type=Path, default=Path(__file__).with_name('inputs_snapshot.json'))
    parser.add_argument('--output-dir', type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    a = json.loads(args.inputs.read_text(encoding='utf-8'))
    result, tables = calculate(a)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / 'results.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for name, rows in tables.items():
        write_csv(args.output_dir / name, rows)
    print(json.dumps({'conditional_fuel_kg_h': result['hold_and_tank']['fuel_mass_flow_kg_h'],
                      'conditional_600s_fuel_L': result['hold_and_tank']['fuel_volume_600s_L'],
                      'nozzle_8x0p30_dp_bar_density_only': result['nozzle_comparisons'][4]['nozzle_dp_required_bar_Cd_constant_only'],
                      'selected_system': False, 'CSV_files': len(tables)}, ensure_ascii=False))

if __name__ == '__main__':
    main()
