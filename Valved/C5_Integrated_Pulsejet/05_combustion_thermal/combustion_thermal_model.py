#!/usr/bin/env python3
"""Conditional pulsejet fuel/thermal ledgers. Standard library, no flame solver.

Every non-geometric physical coefficient is an explicit scenario, not a fit.
The acoustic replay consumes external forcing and cannot close a flame loop.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import sys
from datetime import datetime, timezone

SIGMA = 5.670374419e-8  # SI Stefan-Boltzmann constant


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


def write_csv(path, rows):
    assert rows
    with Path(path).open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def integrate(t, y):
    if len(t) != len(y) or len(t) < 2:
        raise ValueError('integral needs paired samples')
    if any(b <= a for a, b in zip(t[:-1], t[1:])):
        raise ValueError('time must increase')
    return math.fsum((b-a)*(u+v)*0.5 for a,b,u,v in zip(t[:-1], t[1:], y[:-1], y[1:]))


def energy_row(qchem, burn, extfrac, lhv, rho):
    qreleased = qchem * burn
    qunburned = qchem * (1 - burn)
    qexternal = qreleased * extfrac
    qgas = qreleased - qexternal
    mfuel = qchem / lhv
    return dict(chemical_power_W=qchem, burn_fraction=burn,
                external_fraction_of_released=extfrac, LHV_J_kg=lhv,
                liquid_density_kg_m3=rho, fuel_kg_s=mfuel,
                fuel_g_s=mfuel*1000, fuel_mL_min=mfuel/rho*1e6*60,
                released_power_W=qreleased, unburned_chemical_power_W=qunburned,
                external_heat_W=qexternal, remaining_gas_heating_W=qgas,
                chemical_ledger_residual_W=qchem-qunburned-qexternal-qgas,
                actual_fuel_identity='', actual_air_kg_s='', equivalence_ratio='',
                actual_mean_gas_temperature_K='', thrust_N='',
                provenance='choice_sensitivity_not_actual_fuel_flow')


def wall_case(ri, ro, length, tg, ta, hg, ho, eh, eo, kw, tins, kins):
    """Steady cylinder; all heat rates positive from gas to external ambient.

    Ts external surface, To metal exterior, Ti gas-facing metal surface.
    The external sink is explicit. This is not a transient boundary condition.
    """
    if not (0 < ri < ro and length > 0 and tg >= ta and kw > 0 and kins > 0):
        raise ValueError('inadmissible wall geometry/material/temperatures')
    if not (0 <= eh <= 1 and 0 <= eo <= 1 and hg > 0 and ho > 0 and tins >= 0):
        raise ValueError('inadmissible heat transfer parameters')
    ai = 2*math.pi*ri*length
    rs = ro + tins
    ao = 2*math.pi*rs*length
    rw = math.log(ro/ri)/(2*math.pi*kw*length)
    rins = math.log(rs/ro)/(2*math.pi*kins*length) if tins else 0.0

    def from_surface(ts):
        qcold = ao*(ho*(ts-ta) + eo*SIGMA*(ts**4-ta**4))
        ti = ts + qcold*(rw+rins)
        qhotconv = ai*hg*(tg-ti)
        qhotrad = ai*eh*SIGMA*(tg**4-ti**4)
        return qhotconv+qhotrad-qcold, ti, qcold, qhotconv, qhotrad

    lo, hi = ta, tg
    for _ in range(200):
        if hi-lo <= 1e-9:
            break
        mid = 0.5*(lo+hi)
        if from_surface(mid)[0] > 0:
            lo = mid
        else:
            hi = mid
    ts = 0.5*(lo+hi)
    residual, ti, q, qhc, qhr = from_surface(ts)
    to = ti-q*rw
    return dict(inner_area_m2=ai, outer_area_m2=ao,
                metal_resistance_K_W=rw, insulation_resistance_K_W=rins,
                inner_metal_K=ti, outer_metal_K=to, insulation_outer_K=ts,
                mean_metal_proxy_K=(ti+to)/2, heat_to_environment_W=q,
                hot_convection_W=qhc, hot_radiation_W=qhr,
                wall_balance_residual_W=residual,
                wall_balance_residual_W_m2=residual/ai,
                thermal_root_interval_K=hi-lo)


def self_checks():
    checks = []
    r = energy_row(5000, .9, .1, 43e6, 800)
    checks.append(('chemical_partition', abs(r['chemical_ledger_residual_W']) < 1e-8))
    checks.append(('fuel_volume_units', math.isclose(r['fuel_mL_min'], 8.720930232558139, rel_tol=1e-12)))
    cold = wall_case(.05, .054, .3, 293.15, 293.15, 100, 25, .3, .6, 15, 0, .1)
    checks.append(('isothermal_zero_heat', cold['heat_to_environment_W'] == 0 and cold['inner_metal_K'] == 293.15))
    bare = wall_case(.05, .054, .3, 1300, 293.15, 100, 25, .3, .6, 15, 0, .1)
    insulated = wall_case(.05, .054, .3, 1300, 293.15, 100, 25, .3, .6, 15, .01, .1)
    checks.append(('thermal_surface_order', 293.15 < bare['outer_metal_K'] < bare['inner_metal_K'] < 1300))
    checks.append(('insulation_reduces_heat_raises_metal', insulated['heat_to_environment_W'] < bare['heat_to_environment_W'] and insulated['inner_metal_K'] > bare['inner_metal_K']))
    checks.append(('finite_wall_heat_balance', abs(bare['wall_balance_residual_W_m2']) < 1e-4))
    linear = wall_case(.05, .054, .3, 1300, 293.15, 100, 25, 0, 0, 15, 0, .1)
    rw = math.log(.054/.05)/(2*math.pi*15*.3)
    expected = (1300-293.15)/(1/(2*math.pi*.05*.3*100)+rw+1/(2*math.pi*.054*.3*25))
    checks.append(('analytic_series_resistance', math.isclose(linear['heat_to_environment_W'], expected, rel_tol=1e-9)))
    checks.append(('D_squared_scaling', math.isclose((100e-6)**2/5e-7, 4*(50e-6)**2/5e-7, rel_tol=1e-14)))
    checks.append(('quarter_period_zero_Rayleigh', abs(math.cos(2*math.pi*250*.001)) < 1e-12))
    t = [i/4096/250 for i in range(4097)]
    for phi in [0, 60, 90, 180]:
        y = [100*math.sin(2*math.pi*250*x)*10*math.sin(2*math.pi*250*x-math.radians(phi)) for x in t]
        expected = 100*10/(2*250)*math.cos(math.radians(phi))
        checks.append((f'analytic_sinusoid_integral_{phi}', abs(integrate(t,y)-expected) < 1e-10))
    if not all(v for _,v in checks):
        raise AssertionError(checks)
    return {'scope':'analytical/numerical equation checks; not combustion validation',
            'checks':[{'name':n,'passed':v} for n,v in checks]}


def scalar_outputs(p, geom, a, out):
    ambient = p.get('system', {}).get('ambient', p.get('ambient', {}))
    p0 = float(ambient['p0_Pa'])
    gas_r = float(ambient['R_J_kgK'])
    gamma = float(ambient['gamma'])
    f = a['fuel']; th = a['thermal']; delay = a['delay']; tol = a['numerical_tolerances']
    erows = [energy_row(*x) for x in itertools.product(
        f['mean_chemical_power_W_scenarios'], f['burn_fraction_scenarios'],
        f['external_heat_fraction_of_released_scenarios'],
        f['LHV_J_kg_scenarios'], f['density_kg_m3_scenarios'])]
    write_csv(out/'chemical_energy_scenarios.csv', erows)
    trows, residences, penetration = [], [], []
    for variant,g in geom['variants'].items():
        c = g['chamber']; ri = c['inner_radius_m']; ro = c['outer_radius_m']; length = c['x1_m']-c['x0_m']
        volume = math.pi*ri**2*length
        for tg,hg,ho,eh,tins in itertools.product(th['local_gas_temperature_K_scenarios'],
                th['gas_heat_transfer_W_m2K_scenarios'], th['external_heat_transfer_W_m2K_scenarios'],
                th['effective_hot_radiation_emissivity_scenarios'],th['insulation_m_scenarios']):
            wr = wall_case(ri,ro,length,tg,th['ambient_K'],hg,ho,eh,th['outer_emissivity'],th['material_k_W_mK'],tins,th['insulation_k_W_mK'])
            rise = wr['mean_metal_proxy_K']-th['ambient_K']
            trows.append(dict(variant=variant,chamber_inner_radius_m=ri,chamber_outer_radius_m=ro,chamber_length_m=length,
                local_gas_K=tg,ambient_K=th['ambient_K'],gas_h_W_m2K=hg,external_h_W_m2K=ho,hot_effective_emissivity=eh,
                insulation_m=tins,wall_k_W_mK=th['material_k_W_mK'],insulation_k_W_mK=th['insulation_k_W_mK'],
                outer_emissivity=th['outer_emissivity'],**wr,
                free_axial_expansion_m=th['material_alpha_per_K']*rise*length,
                fully_biaxially_restrained_elastic_stress_proxy_Pa=th['material_E_Pa']*th['material_alpha_per_K']*rise/(1-th['material_nu']),
                geometry_provenance='root_normalized_nominal_geometry_not_measured_hot_shape',
                thermal_provenance='choice_scenarios_not_temperature_or_hot_life_prediction'))
        for temp,mflow in itertools.product(delay['bulk_gas_temperature_K_scenarios'],delay['gas_throughflow_kg_s_scenarios']):
            rho = p0/(gas_r*temp)
            residences.append(dict(variant=variant,nominal_straight_chamber_volume_m3=volume,
                assumed_mean_pressure_Pa=p0,assumed_bulk_temperature_K=temp,assumed_gas_R_J_kgK=gas_r,
                assumed_positive_throughflow_kg_s=mflow,assumed_bulk_density_kg_m3=rho,
                bulk_inventory_kg=rho*volume,bulk_inventory_over_throughflow_s=rho*volume/mflow,
                actual_particle_residence_s='',actual_evaporation_s='',
                provenance='choice_sensitivity_not_acoustic_Q_or_actual_residence'))
        for freq in delay['frequency_Hz_scenarios']:
            diffusivity = th['material_k_W_mK']/(th['material_rho_kg_m3']*th['material_cp_J_kgK'])
            depth = math.sqrt(diffusivity/(math.pi*freq))
            thick = ro-ri
            penetration.append(dict(variant=variant,material='generic_wall_scenario',frequency_Hz=freq,
                thickness_m=thick,k_W_mK=th['material_k_W_mK'],rho_kg_m3=th['material_rho_kg_m3'],cp_J_kgK=th['material_cp_J_kgK'],
                diffusivity_m2_s=diffusivity,thermal_diffusion_time_s=thick**2/diffusivity,
                harmonic_penetration_depth_m=depth,semiinfinite_amplitude_ratio_at_thickness=math.exp(-thick/depth),
                provenance='constant_property_scenario_not_finite_wall_or_reed_heat_load_prediction'))
    write_csv(out/'thermal_scenarios.csv',trows)
    # Compatibility screen for pairing otherwise independent scenarios. A cold
    # sensible-enthalpy reference, zero storage, no other heat input is explicit.
    # Negative residual is retained, not clipped into an apparent valid state.
    budgets=[]
    for wall_id,w in enumerate(trows):
        for qchem,burn in itertools.product(f['mean_chemical_power_W_scenarios'],f['burn_fraction_scenarios']):
            released=qchem*burn;unburned=qchem*(1-burn)
            remaining=released-w['heat_to_environment_W']
            budgets.append(dict(thermal_row_zero_based=wall_id,variant=w['variant'],
                chemical_power_W=qchem,burn_fraction=burn,released_power_W=released,
                unburned_chemical_W=unburned,wall_heat_to_environment_W=w['heat_to_environment_W'],
                remaining_sensible_outflow_budget_W=remaining,
                chemical_budget_residual_W=qchem-unburned-w['heat_to_environment_W']-remaining,
                nonnegative_remaining_heat_necessary_condition=remaining>=0,
                scope='zero_hot_inlet_zero_storage_no_other_heat_input_screen_only_not_operating_solution'))
    write_csv(out/'thermal_source_budget_screen.csv',budgets)
    write_csv(out/'bulk_residence_scenarios.csv',residences)
    # Supplier reference conditions are not a hot reed allowable or a temperature prediction.
    rr=a['reed_reference']
    reed_thicknesses=rr['thickness_m_scenarios'] if p['engine_kind']=='valved' else []
    for thick,freq in itertools.product(reed_thicknesses,delay['frequency_Hz_scenarios']):
        diffusivity = rr['k_W_mK']/(rr['rho_kg_m3']*rr['cp_J_kgK'])
        depth = math.sqrt(diffusivity/(math.pi*freq))
        penetration.append(dict(variant='reed_reference_only',material='Alleima_7C27Mo2_reference_temperatures',frequency_Hz=freq,
            thickness_m=thick,k_W_mK=rr['k_W_mK'],rho_kg_m3=rr['rho_kg_m3'],cp_J_kgK=rr['cp_J_kgK'],diffusivity_m2_s=diffusivity,
            thermal_diffusion_time_s=thick**2/diffusivity,harmonic_penetration_depth_m=depth,
            semiinfinite_amplitude_ratio_at_thickness=math.exp(-thick/depth),
            provenance='supplier_k20C_cp50to100C_not_hot_properties_no_actual_reed_exposure'))
    write_csv(out/'thermal_penetration_reference.csv',penetration)
    phases = []
    coeff = (gamma-1)/(gamma*p0)
    for freq,tau in itertools.product(delay['frequency_Hz_scenarios'],delay['heat_delay_s_scenarios']):
        phi=2*math.pi*freq*tau
        phases.append(dict(frequency_Hz=freq,cycle_s=1/freq,assumed_delay_s=tau,unwrapped_phase_deg=math.degrees(phi),
            pressure_heat_cosine=math.cos(phi),positive_correlation=math.cos(phi)>1e-12,
            Rayleigh_J_per_cycle_per_Pa_pressure_amplitude_per_W_heat_amplitude=coeff*math.cos(phi)/(2*freq),
            maximum_balanced_loss_W_per_Pa_pressure_amplitude_per_W_heat_amplitude=coeff*math.cos(phi)/2,
            provenance='phase_choice_not_measured_flame_response_or_self_excitation'))
    write_csv(out/'delay_phase_scenarios.csv',phases)
    evap=[]
    for diameter,constant,freq in itertools.product(delay['droplet_D_m_scenarios'],delay['D2_evaporation_K_m2_s_scenarios'],delay['frequency_Hz_scenarios']):
        ev=diameter**2/constant
        evap.append(dict(assumed_initial_drop_diameter_m=diameter,assumed_D2_constant_m2_s=constant,frequency_Hz=freq,
            calculated_D2_lifetime_s=ev,lifetime_over_cycle=ev*freq,
            actual_SMD_m='',actual_Dv90_m='',actual_K_m2_s='',actual_evaporation_s='',
            provenance='D_and_K_choices_not_atomizer_measurement'))
    write_csv(out/'evaporation_scenarios.csv',evap)
    return {'ambient_reference':dict(p0_Pa=p0,R_J_kgK=gas_r,gamma=gamma),
        'row_counts':dict(chemical=len(erows),thermal=len(trows),thermal_source_budget=len(budgets),bulk_residence=len(residences),phase=len(phases),evaporation=len(evap),penetration=len(penetration)),
        'chemical_max_abs_residual_W':max(abs(r['chemical_ledger_residual_W']) for r in erows),
        'wall_max_abs_residual_W_m2':max(abs(r['wall_balance_residual_W_m2']) for r in trows),
        'wall_max_root_interval_K':max(r['thermal_root_interval_K'] for r in trows),
        'scenario_min_inner_metal_K':min(r['inner_metal_K'] for r in trows),
        'scenario_max_inner_metal_K':max(r['inner_metal_K'] for r in trows),
        'scenario_min_heat_to_environment_W':min(r['heat_to_environment_W'] for r in trows),
        'scenario_max_heat_to_environment_W':max(r['heat_to_environment_W'] for r in trows),
        'thermal_source_budget_negative_remaining_rows':sum(not r['nonnegative_remaining_heat_necessary_condition'] for r in budgets),
        'thermal_source_screen_max_abs_ledger_residual_W':max(abs(r['chemical_budget_residual_W']) for r in budgets),
        'declared_tolerances':tol,
        'scalar_numerical_gate_pass':max(abs(r['chemical_ledger_residual_W']) for r in erows)<=tol['chemical_energy_absolute_W'] and max(abs(r['wall_balance_residual_W_m2']) for r in trows)<=tol['wall_flux_residual_W_m2'],
        'combustion_self_running':'INSUFFICIENT','thermal_life':'INSUFFICIENT',
        'actual_fuel_air_flow_atomization_delay_wall_temperature':None}


def acoustic_replay(root, ambient, out, parameter_sha, tol, code_path=None):
    """Read A time histories without importing A's equations or implementation.

    A must expose p as perturbation; absolute pressure cannot be silently reused.
    Optional aliases only adapt field names, not units or boundary conditions.
    """
    result=[]
    p0=ambient['p0_Pa'];gamma=ambient['gamma'];factor=(gamma-1)/(gamma*p0)
    aliases={
        't':['time_s','t_s'],
        'p':['chamber_volumeavg_p_prime_Pa','chamber_volumeavg_p_Pa','p_chamber_Pa','chamber_pressure_perturbation_Pa'],
        'q':['forcing_heat_release_prime_W','q_W','heat_release_perturbation_W','heat_release_W'],
        'r':['instantaneous_Rayleigh_power_W','Rayleigh_power_W','rayleigh_power_W'],
        'cr':['cumulative_Rayleigh_work_J','cumulative_rayleigh_J','Rayleigh_cumulative_J'],
        'e':['Eacoustic_J','EacousticJ','acoustic_energy_J'],
        'd':['dissipation_J','dissipationJ','cumulative_dissipation_J']}
    if root is None:
        write_json(out/'A_heat_source_replay.json',{'status':'INSUFFICIENT','reason':'A trace not provided','files':[]})
        return
    producer_manifest_path=Path(root)/'run_manifest.json'
    producer_manifest=json.loads(producer_manifest_path.read_text())
    if producer_manifest['parameters_sha256']!=parameter_sha:
        raise ValueError('A producer/shared parameter SHA mismatch')
    producer_code=Path(code_path) if code_path else Path(root).parent/'acoustic_network.py'
    if sha(producer_code)!=producer_manifest['solver_sha256']:
        raise ValueError('A producer code/manifest SHA mismatch')
    for path in sorted(Path(root).rglob('*__forced.csv')):
        with path.open(newline='') as f:
            reader=csv.DictReader(f); names=reader.fieldnames or []
            selected={k:next((n for n in v if n in names),None) for k,v in aliases.items()}
            if not all(selected[k] for k in ['t','p','q']):continue
            rows=list(reader)
        if len(rows)<2:continue
        val=lambda k:[float(r[selected[k]]) for r in rows]
        t=val('t');pressure=val('p');heat=val('q')
        power=[factor*pp*qq for pp,qq in zip(pressure,heat)]
        rayleigh=integrate(t,power)
        q_signed=integrate(t,heat);q_positive=integrate(t,[max(0,x) for x in heat]);q_negative=integrate(t,[min(0,x) for x in heat])
        row=dict(path=str(path.resolve()),sha256=sha(path),field_mapping=selected,samples=len(rows),start_s=t[0],end_s=t[-1],
            p_is='linear static-pressure perturbation Pa by producer contract',
            q_is='externally imposed heat-release perturbation W; not mean combustion',
            coefficient_per_Pa=factor,source_signed_thermal_energy_J=q_signed,source_positive_thermal_energy_J=q_positive,
            source_negative_thermal_energy_J=q_negative,source_mean_W=q_signed/(t[-1]-t[0]),
            source_mean_over_peak_amplitude=abs(q_signed)/(t[-1]-t[0])/max(max(map(abs,heat)),1e-30),
            near_zero_source_mean_window_gate_pass=abs(q_signed)/(t[-1]-t[0])/max(max(map(abs,heat)),1e-30)<=tol['cycle_zero_mean_fraction'],
            Rayleigh_acoustic_input_J_trapezoid=rayleigh,pressure_peak_abs_Pa=max(map(abs,pressure)),
            self_excitation='INSUFFICIENT',fuel_flow_kg_s=None,mean_gas_exchange_kg_s=None)
        if selected['r']:
            reported_power=val('r')
            row['max_pointwise_Rayleigh_power_difference_W']=max(abs(x-y) for x,y in zip(power,reported_power))
        if selected['cr']:
            cum=val('cr');reference=cum[-1]-cum[0]
            row['producer_cumulative_Rayleigh_increment_J']=reference
            row['trapezoid_minus_producer_cumulative_J']=rayleigh-reference
            row['integration_comparison_note']='endpoint trapezoid and producer midpoint ledgers may differ; no tolerance relaxation'
        if selected['e'] and selected['d']:
            e=val('e');d=val('d');residual=e[-1]-e[0]+d[-1]-d[0]-rayleigh
            row.update(acoustic_storage_increment_J=e[-1]-e[0],dissipation_increment_J=d[-1]-d[0],
                D_trapezoid_acoustic_ledger_residual_J=residual,
                D_trapezoid_relative_residual=abs(residual)/max(abs(e[-1]-e[0])+abs(d[-1]-d[0])+abs(rayleigh),1e-12))
        midpoint=['step_dt_s','step_mid_chamber_p_prime_Pa','step_mid_heat_release_prime_W','step_Rayleigh_work_J']
        if all(k in names for k in midpoint):
            exact=[float(r['step_dt_s'])*factor*float(r['step_mid_chamber_p_prime_Pa'])*float(r['step_mid_heat_release_prime_W']) for r in rows]
            ref=[float(r['step_Rayleigh_work_J']) for r in rows]
            row['Rayleigh_acoustic_input_J_exact_producer_midpoints']=math.fsum(exact)
            row['producer_step_Rayleigh_sum_J']=math.fsum(ref)
            row['max_midpoint_step_difference_J']=max(abs(x-y) for x,y in zip(exact,ref))
            row['exact_midpoint_vs_trapezoid_J']=math.fsum(exact)-rayleigh
            row['midpoint_arithmetic_gate_pass']=max(abs(x-y) for x,y in zip(exact,ref))<=max(tol['energy_absolute_J'],abs(math.fsum(ref))*tol['rayleigh_relative'])
            losses=['step_internal_loss_J','step_radiation_loss_J']
            if selected['e'] and all(k in names for k in losses):
                e=val('e');loss=math.fsum(float(r[k]) for r in rows for k in losses)
                residual=e[-1]-e[0]+loss-math.fsum(exact)
                denom=max(abs(e[-1]-e[0])+loss+abs(math.fsum(exact)),1e-12)
                row.update(exact_acoustic_storage_increment_J=e[-1]-e[0],exact_loss_sum_J=loss,
                    exact_midpoint_acoustic_ledger_residual_J=residual,exact_midpoint_ledger_relative_residual=abs(residual)/denom,
                    exact_acoustic_ledger_gate_pass=abs(residual)<=max(tol['energy_absolute_J'],denom*tol['energy_relative']))
        result.append(row)
    write_json(out/'A_heat_source_replay.json',{'status':'REPLAYED' if result else 'INSUFFICIENT',
        'scope':'external-source acoustic work and signed thermal-source ledger, no flame loop',
        'coefficient_equation':'(gamma-1)/(gamma*p0)',
        'producer_manifest_path':str(producer_manifest_path.resolve()),'producer_manifest_sha256':sha(producer_manifest_path),
        'producer_status':producer_manifest.get('status'),
        'producer_code_path':str(producer_code.resolve()),'producer_code_sha256':sha(producer_code),
        'producer_parameters_sha256':producer_manifest['parameters_sha256'], 'declared_tolerances':tol,'files':result})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parameters');parser.add_argument('--geometry');parser.add_argument('--assumptions')
    parser.add_argument('--acoustic-dir')
    parser.add_argument('--acoustic-code',help='A producer code path; default: acoustic-dir parent/acoustic_network.py')
    parser.add_argument('--out',default='results');parser.add_argument('--self-check',action='store_true')
    args=parser.parse_args()
    verification=self_checks()
    if args.self_check and not args.parameters:
        print(json.dumps(verification,indent=2));return
    if not args.parameters:parser.error('--parameters required')
    parameter_file=Path(args.parameters)
    p=json.loads(parameter_file.read_text())
    parameter_sha=sha(parameter_file)
    if args.geometry:
        geometry_file=Path(args.geometry);geom=json.loads(geometry_file.read_text())
        geometry_source=str(geometry_file.resolve());geometry_sha=sha(geometry_file)
    else:
        geom=dict(parameters_sha256=parameter_sha,variants=copy.deepcopy(p['geometry']['variants']))
        geometry_source='shared.parameters.geometry.variants';geometry_sha=parameter_sha
    if geom.get('parameters_sha256')!=parameter_sha:raise ValueError('geometry/shared input SHA mismatch')
    # Legacy chamber nominal dimensions equal minimum-change chamber dimensions.
    # This does not turn the old presentation half-cut model into a wet domain.
    if 'baseline_proxy' not in geom['variants']:
        baseline=copy.deepcopy(geom['variants']['minimum_change'])
        baseline['scope']='nominal full-cylinder straight chamber proxy only; original cutaway not fluid domain'
        baseline['provenance']='original generate_concepts.py chamber nominal dimensions equal minimum-change; transitions/reeds not represented here'
        geom['variants']={'baseline_proxy':baseline,**geom['variants']}
    if args.assumptions:
        a=json.loads(Path(args.assumptions).read_text());assumption_source=str(Path(args.assumptions).resolve())
    else:
        a=p['combustion_thermal'];assumption_source='shared.parameters.combustion_thermal'
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    snapshot={'parameters':p,'geometry':geom,'assumptions':a,'assumption_source':assumption_source}
    write_json(out/'inputs_snapshot.json',snapshot)
    write_json(out/'verification.json',verification)
    summary=scalar_outputs(p,geom,a,out)
    acoustic_replay(args.acoustic_dir,summary['ambient_reference'],out,parameter_sha,a['numerical_tolerances'],args.acoustic_code)
    write_json(out/'summary.json',summary)
    model_outputs=['chemical_energy_scenarios.csv','thermal_scenarios.csv','thermal_source_budget_screen.csv',
        'bulk_residence_scenarios.csv','thermal_penetration_reference.csv','delay_phase_scenarios.csv',
        'evaporation_scenarios.csv','inputs_snapshot.json','verification.json','summary.json','A_heat_source_replay.json']
    files={name:sha(out/name) for name in model_outputs}
    write_json(out/'run_manifest.json',dict(created_UTC=datetime.now(timezone.utc).isoformat(),python=sys.version,platform=platform.platform(),
        parameters_path=str(parameter_file.resolve()),parameters_sha256=parameter_sha,
        geometry_path=geometry_source,geometry_sha256=geometry_sha,
        assumptions_source=assumption_source,assumptions_sha256=sha(args.assumptions) if args.assumptions else parameter_sha,
        producer_code_path=str(Path(__file__).resolve()),producer_code_sha256=sha(__file__),
        output_sha256=files,scope='conditional_sensitivity_and_external_source_ledgers_not_engine_validation'))
    print(json.dumps(dict(parameters_sha256=parameter_sha,summary=summary),ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
