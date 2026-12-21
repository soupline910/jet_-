#!/usr/bin/env python3
"""Independent, cheap system screens; no fuel setting or operating-engine model."""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OUT = HERE / 'results'
SIGMA = 5.670374419e-8


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def table(path, rows):
    with Path(path).open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def monotone_root(fun, lo, hi, iterations=96):
    """Bracketed increasing continuous function; exact endpoints retained."""
    flo, fhi = fun(lo), fun(hi)
    if flo == 0:
        return lo
    if fhi == 0:
        return hi
    if flo > 0 or fhi < 0:
        raise ValueError((lo, hi, flo, fhi))
    for _ in range(iterations):
        mid = (lo + hi) / 2
        if mid == lo or mid == hi:
            break
        if fun(mid) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def solve_heat(ri, ro, length, tg, ta, hg, ho, eh, eo, kw, insulation, ki):
    """Solve for Q; separately invert monotone external heat transfer for Ts."""
    ai = 2 * math.pi * ri * length
    rs = ro + insulation
    ao = 2 * math.pi * rs * length
    rw = math.log(ro / ri) / (2 * math.pi * kw * length)
    rins = math.log(rs / ro) / (2 * math.pi * ki * length)

    def cold(ts):
        return ao * (ho * (ts-ta) + eo * SIGMA * (ts**4-ta**4))

    def hot(ti):
        return ai * (hg * (tg-ti) + eh * SIGMA * (tg**4-ti**4))

    # Ts <= Tg for all physical roots. Q upper bound also keeps the inverse valid.
    q_upper = min(cold(tg), hot(ta))

    def states(q):
        ts = monotone_root(lambda x: cold(x)-q, ta, tg)
        to = ts + q*rins
        ti = to + q*rw
        return ti, to, ts

    q = monotone_root(lambda x: x-hot(states(x)[0]), 0.0, q_upper)
    ti, to, ts = states(q)
    return dict(inner_metal_K=ti, outer_metal_K=to, insulation_outer_K=ts,
                heat_to_environment_W=q, metal_resistance_K_W=rw,
                insulation_resistance_K_W=rins,
                balance_residual_W_m2=(hot(ti)-q)/ai,
                cold_balance_residual_W=cold(ts)-q,
                wall_temperature_drop_K=ti-to)


def main():
    started = time.perf_counter()
    OUT.mkdir(exist_ok=True)
    param = ROOT/'Valveless/C5_Integrated_Pulsejet/shared/parameters.json'
    p = json.loads(param.read_text())
    master_path = ROOT/'Valveless/C7_Fabrication/01_parameters/master.json'
    master = json.loads(master_path.read_text())
    nominal_thickness_m = master['fabrication']['wall_nominal_mm']/1000
    g = p['geometry']['variants']['minimum_change']
    th = p['combustion_thermal']['thermal']
    checks = []

    def check(name, value, limit, relation='less_equal', scope='equation_and_input_check_only'):
        passed = value <= limit if relation == 'less_equal' else bool(value)
        checks.append(dict(name=name, value=value, limit=limit, passed=passed, scope=scope))

    def frustum(l, d0, d1):
        return math.pi*l*(d0*d0+d0*d1+d1*d1)/12

    net = p['candidates']['minimum_change']['network']
    segments = []
    for branch, pieces in net.items():
        for s in pieces:
            l, d0, d1 = s['length_m'], s['diameter_start_m'], s['diameter_end_m']
            segments.append(dict(branch=branch, segment=s['id'], length_m=l,
                                 inlet_diameter_m=d0, outlet_diameter_m=d1,
                                 ideal_internal_volume_m3=frustum(l, d0, d1),
                                 provenance='C5_nominal_internal_gaspath; not complete CAD volume'))
    volume = sum(s['ideal_internal_volume_m3'] for s in segments)
    chamber = next(s['ideal_internal_volume_m3'] for s in segments if s['segment']=='chamber')
    check('cylinder_volume_against_independent_radius_expression',
          abs(chamber-math.pi*g['chamber']['inner_radius_m']**2*.3)/chamber, 1e-12)
    bend_volume = next(s['ideal_internal_volume_m3'] for s in segments if s['segment']=='U_centerline_straightened')
    half_torus = math.pi**2*g['return_bend']['centerline_radius_m']*g['return_bend']['inner_radius_m']**2
    check('half_torus_volume_against_swept_centerline_expression', abs(bend_volume-half_torus)/half_torus, 1e-12)
    table(OUT/'ideal_gaspath_segments.csv', segments)
    dump(OUT/'geometry_screen.json', {
        'provenance':'C5 design geometry, not measurement or actual complete CAD integration',
        'selected_candidate':'minimum_change', 'ideal_segment_volume_m3':volume,
        'straight_chamber_volume_m3':chamber,
        'centerline_series_length_m':sum(s['length_m'] for s in segments),
        'inlet_to_chamber_area_ratio':(g['inlet']['inner_radius_m']/g['chamber']['inner_radius_m'])**2,
        'tail_to_chamber_area_ratio':(g['tail']['inner_radius_m']/g['chamber']['inner_radius_m'])**2,
        'excluded':'service dead leg, displaced injector solid, weld bead, tolerances; no watertightness claim'})

    ri, length = g['chamber']['inner_radius_m'], .3
    rows, capacity = [], []
    diffusivity = th['material_k_W_mK']/(th['material_rho_kg_m3']*th['material_cp_J_kgK'])
    thickness_cases = [(.004, 'C5_historical_chamber'),(.001, 'C7_R0_historical_comparison'),
                       (nominal_thickness_m, 'current_master_'+master['revision'])]
    for thick, role in thickness_cases:
        ro = ri + thick
        mass = math.pi*(ro**2-ri**2)*length*th['material_rho_kg_m3']
        capacity.append(dict(wall_thickness_m=thick, design_role=role, chamber_inner_radius_m=ri,
                             chamber_outer_radius_m=ro,
                             chamber_wall_mass_kg=mass,
                             chamber_wall_heat_capacity_J_K=mass*th['material_cp_J_kgK'],
                             areal_heat_capacity_J_m2K=th['material_rho_kg_m3']*th['material_cp_J_kgK']*thick,
                             diffusivity_m2_s=diffusivity,
                             thickness_diffusion_time_proxy_s=thick**2/diffusivity,
                             harmonic_penetration_250Hz_m=math.sqrt(diffusivity/(math.pi*250)),
                             provenance='C5 constant generic wall properties; current thickness read from C7 master; no310S hot alloy approval'))
        for ins in [0.0, .005, .01]:
            solved = solve_heat(ri,ro,length,1300.,th['ambient_K'],100.,25.,.3,.6,15.,ins,.1)
            rows.append(dict(wall_thickness_m=thick, design_role=role, insulation_m=ins, local_gas_K=1300.,
                             ambient_K=th['ambient_K'], gas_h_W_m2K=100., external_h_W_m2K=25.,
                             hot_effective_emissivity=.3, outer_emissivity=.6,
                             wall_k_W_mK=15., insulation_k_W_mK=.1, **solved,
                             provenance='independent conditional steady cylinder; not measured metal temperature'))
    table(OUT/'thermal_wall_sensitivity.csv',rows)
    table(OUT/'wall_capacity_sensitivity.csv',capacity)
    check('max_thermal_balance_W_m2',max(abs(r['balance_residual_W_m2']) for r in rows),1e-4)
    check('physical_surface_temperature_order', all(th['ambient_K'] <= r['insulation_outer_K'] <= r['outer_metal_K'] <= r['inner_metal_K'] <= 1300 for r in rows), True, 'truth')
    linear = solve_heat(.056,.057,.3,1300.,293.15,100.,25.,0.,0.,15.,0.,.1)
    analytic = (1300.-293.15)/(1/(2*math.pi*.056*.3*100)+math.log(.057/.056)/(2*math.pi*15*.3)+1/(2*math.pi*.057*.3*25))
    check('linear_no_radiation_series_resistance_relative',abs(linear['heat_to_environment_W']-analytic)/analytic,1e-9)
    iso = solve_heat(.056,.057,.3,293.15,293.15,100.,25.,.3,.6,15.,0.,.1)
    check('isothermal_zero_heat_W',abs(iso['heat_to_environment_W']),0.)

    stored_thermal = ROOT/'Valveless/C5_Integrated_Pulsejet/05_combustion_thermal/results/thermal_scenarios.csv'
    old_rows = list(csv.DictReader(stored_thermal.open()))
    worst_temp = 0.
    for r in rows:
        if r['wall_thickness_m'] != .004:
            continue
        old = [o for o in old_rows if o['variant']=='minimum_change' and all(math.isclose(float(o[k]),r[k],abs_tol=1e-12) for k in ['local_gas_K','gas_h_W_m2K','external_h_W_m2K','hot_effective_emissivity','insulation_m'])]
        if len(old)!=1:
            raise ValueError('C5 thermal match is not unique')
        worst_temp = max(worst_temp,*(abs(r[k]-float(old[0][k])) for k in ['inner_metal_K','outer_metal_K','insulation_outer_K']))
    check('independent_C5_4mm_temperature_replay_max_K',worst_temp,1e-5)
    check('wall_diffusion_time_4_to_1mm_ratio',abs(capacity[0]['thickness_diffusion_time_proxy_s']/capacity[1]['thickness_diffusion_time_proxy_s']-16),1e-12)
    check('wall_diffusion_time_4_to_current_master_ratio',abs(capacity[0]['thickness_diffusion_time_proxy_s']/capacity[-1]['thickness_diffusion_time_proxy_s']-(.004/nominal_thickness_m)**2),1e-12)

    acoustic = ROOT/'Valveless/C5_Integrated_Pulsejet/02_system/results/sensitivities.csv'
    ar = list(csv.DictReader(acoustic.open()))
    temps = [r for r in ar if r['case']=='minimum_change__fixed_open' and r['parameter']=='uniform_temperature_K']
    base = next(r for r in temps if float(r['value'])==293.15)
    f0 = float(base['fundamental_Hz'])
    acoustic_check = []
    for row in temps:
        T, stored = float(row['value']), float(row['fundamental_Hz'])
        scaled = f0*math.sqrt(T/293.15)
        acoustic_check.append(dict(uniform_gas_temperature_K=T, archived_passive_frequency_Hz=stored,
                                   ideal_sqrt_T_scaling_Hz=scaled,
                                   relative_difference=abs(scaled-stored)/stored,
                                   provenance='archived C5 passive stationary uniform ideal-gas network; not operating frequency'))
    table(OUT/'uniform_temperature_acoustic_check.csv',acoustic_check)
    check('passive_uniform_temperature_frequency_scaling_relative',max(r['relative_difference'] for r in acoustic_check),1e-9)

    expansion=[]
    for target, a in [(100.,16e-6),(400.,18e-6)]:
        for feature,L in [('support_separation_reference',.644),('fixed_station_to_tail_mouth_reference',1.4-.308)]:
            expansion.append(dict(feature=feature, length_m=L, reference_temperature_C=20.,
                                  uniform_metal_temperature_C=target, mean_secant_alpha_per_K=a,
                                  free_growth_m=L*a*(target-20.),
                                  provenance='Outokumpu_Table13_4307_reference; C6 support stations; no extrapolation above400C; not slider release'))
    table(OUT/'sourced_temperature_endpoint_free_expansion.csv', expansion)

    dump(OUT/'verification.json',{
        'execution':'COMPLETED','numerical':'PASS' if all(c['passed'] for c in checks) else 'FAIL',
        'model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE',
        'scope':'independent equation checks and archived scenario replay only; no fuel selection, no hot engine or life release',
        'checks':checks})
    inputs=[param, master_path, stored_thermal, acoustic, HERE/'CALCULATION_PLAN_KO.md',Path(__file__),
            ROOT/'Valveless/C6_Verification/geometry/structure/material_support_load_ledger.json',
            ROOT/'Valveless/C5_Integrated_Pulsejet/04_valve_structure/results/source_confirmation/S3_table13_numbered_excerpt.txt']
    dump(OUT/'calculation_manifest.json',{
        'command':'python Valveless/C7_Fabrication/05_systems/check_system_sensitivities.py',
        'C7_master_revision':master['revision'], 'C7_nominal_thickness_m':nominal_thickness_m,
        'python':platform.python_version(),'wall_seconds':time.perf_counter()-started,
        'full_CFD_executed':False, 'fuel_operating_setting_calculated':False,
        'inputs':[{'path':str(f.relative_to(ROOT)),'sha256':sha(f)} for f in inputs],
        'outputs':[{'path':str(f.relative_to(ROOT)),'sha256':sha(f)} for f in sorted(OUT.iterdir()) if f.is_file() and f.name!='calculation_manifest.json']})
    print(json.dumps({'checks':len(checks),'failures':sum(not c['passed'] for c in checks),
                      'scope':'equations_and_archived_scenarios_only','full_CFD':False},ensure_ascii=False))
    return 0 if all(c['passed'] for c in checks) else 1


if __name__=='__main__':
    sys.exit(main())
