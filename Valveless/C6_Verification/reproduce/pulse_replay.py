#!/usr/bin/env python3
"""C6 primary-side replay of frozen pulse models and raw cold fields.

Uses the historical producer ASCII reader and original low-order model functions.
This is explicitly NOT the separately authored independent V&V implementation.
Never writes to C1-C5, archives, ThreeJS, geometry/ or independent_checks/.
"""
from pathlib import Path
import argparse
import csv
import datetime
import hashlib
import importlib.util
import json
import math
import re
import resource
import shutil
import sys
import time

import numpy as np

REPO = Path(__file__).resolve().parents[3]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for a in iter(lambda: f.read(1024 * 1024), b''):
            h.update(a)
    return h.hexdigest()


def dump(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2,
                                   allow_nan=False, default=lambda v: v.item()) + '\n')


def table(path, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with Path(path).open('w', newline='') as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def trap(y, t):
    return float(np.trapezoid(y, t))


def field_replay(engine, out, case_path=None):
    base = REPO / engine / 'C5_Integrated_Pulsejet'
    cold = base / '03_gas_exchange'
    parser = module(cold / 'foam_ascii.py', 'c6_producer_foam_' + engine)
    case = Path(case_path).resolve() if case_path else cold / 'cfd/cases/coarse'
    manifest = json.loads((case / 'case_manifest.json').read_text())
    m = parser.mesh(case)
    env = manifest['environment']
    p0, T0, R, gamma = [env[k] for k in ['pressure_Pa', 'temperature_K', 'R_J_kgK', 'gamma']]
    rho0 = p0 / (R * T0)
    cv, cp = R / (gamma - 1), gamma * R / (gamma - 1)
    h0 = cp * T0
    cp_dictionary = float(re.search(r'\bCp\s+([^;]+);', (case / 'constant/thermophysicalProperties').read_text())[1])
    h0_source = cp_dictionary * T0
    factor = manifest['full_circle_factor']
    V = m['V'] * factor
    stations = manifest['case_physical']['stations_m']
    maxr = max(s[1] for s in stations)
    cends = [s[0] for s in stations if abs(s[1] - maxr) < 1e-9]
    chamber = (m['C'][:, 0] >= min(cends)) & (m['C'][:, 0] <= max(cends))
    times = sorted([p.name for p in case.iterdir() if p.is_dir() and re.fullmatch(parser.NUM, p.name)], key=float)
    rows = []
    file_records = []
    archive = json.loads((REPO / 'Shared/ReviewData' / engine / 'manifest.json').read_text())['files']
    for time_name in times:
        f = parser.fields(case, time_name, m)
        p, T, U = [f[k]['internal'] for k in ['p', 'T', 'U']]
        rho = f['rho']['internal'] if 'rho' in f else p / (R * T)
        K = 0.5 * np.sum(U * U, axis=1)
        sprime = cv * np.log(T / T0) - R * np.log(rho / rho0)
        G = float(np.dot(cv * rho * (T - T0) - R * T0 * (rho - rho0) + rho * K, V))
        G_h_form = float(np.dot(cp_dictionary * rho * (T - T0) - (p - p0) + rho * K, V))
        entropy = float(T0 * np.dot(rho * sprime, V))
        row = {'time_s': float(time_name), 'M_kg': float(np.dot(rho, V)),
            'delta_M_from_ambient_kg': float(np.dot(rho - rho0, V)),
            'E_J': float(np.dot(p / (gamma - 1) + rho * K, V)),
            'G_E_minus_h0M_ambient_J': G,
            'G_source_h_form_J': G_h_form,
            'observed_R_median_J_kgK': float(np.median(p / (rho * T))),
            'Ea_quadratic_J': float(np.dot((p - p0) ** 2 / (2 * gamma * p0) + rho0 * K, V)),
            'T0_rho_sprime_integral_J': entropy,
            'G_minus_T0_rho_sprime_J': G - entropy,
            'pch_gauge_Pa': float(np.dot(p[chamber] - p0, V[chamber]) / V[chamber].sum()),
            'p_min_Pa': float(p.min()), 'T_min_K': float(T.min()),
            'max_sprime_J_kgK': float(np.max(np.abs(sprime))),
            'mass_out_kg_s': 0., 'gross_mass_kg_s': 0., 'H_out_W': 0.,
            'G_H_out_W': 0., 'heat_out_W': 0., 'historical_viscous_work_out_W': 0.,
            'source_G_H_out_W': 0., 'source_heat_out_W': 0.,
            'quadratic_linear_boundary_work_W': 0.}
        for port in ['inlet', 'outlet']:
            q = m['patches'][port]
            ids = np.arange(q['start'], q['start'] + q['n'])
            owners = m['owner'][ids]
            Sf = m['Sf'][ids]
            area = np.linalg.norm(Sf, axis=1)
            normal = Sf / area[:, None]
            delta = m['Cf'][ids] - m['C'][owners]
            dn = np.einsum('ij,ij->i', delta, normal)
            pp, tt, uu = [f[k][port] for k in ['p', 'T', 'U']]
            rr = f['rho'][port] if 'rho' in f else pp / (R * tt)
            kk = 0.5 * np.sum(uu * uu, axis=1)
            primitive = rr * np.einsum('ij,ij->i', uu, Sf) * factor
            phi = f['phi'][port] * factor if 'phi' in f else primitive
            row[port + '_out_kg_s'] = float(phi.sum())
            row['mass_out_kg_s'] += float(phi.sum())
            row['gross_mass_kg_s'] += float(np.abs(phi).sum())
            row['H_out_W'] += float(np.dot(phi, cp * tt + kk))
            row['G_H_out_W'] += float(np.dot(phi, cp * (tt - T0) + kk))
            row['source_G_H_out_W'] += float(np.dot(phi, cp_dictionary * (tt - T0) + kk))
            row['heat_out_W'] += float(np.sum(-env['mu_Pas'] * cp / env['Pr'] *
                                     (tt - T[owners]) / dn * area * factor))
            row['source_heat_out_W'] += float(np.sum(-env['mu_Pas'] * cp_dictionary / env['Pr'] *
                                     (tt - T[owners]) / dn * area * factor))
            du_dx = (uu[:, 0] - U[owners, 0]) / delta[:, 0]
            tau_xx = 4 / 3 * env['mu_Pas'] * du_dx
            row['historical_viscous_work_out_W'] += float(np.sum(-tau_xx * normal[:, 0] * uu[:, 0] * area * factor))
            row['quadratic_linear_boundary_work_W'] += float(np.dot(pp - p0, np.einsum('ij,ij->i', uu, Sf)) * factor)
        rows.append(row)
        for key in ['p', 'T', 'U', 'rho', 'phi']:
            path = case / time_name / key
            if path.exists():
                name = str(path.relative_to(REPO))
                hs = sha(path)
                expected = archive.get(name)
                file_records.append({'path': name, 'bytes': path.stat().st_size, 'sha256': hs,
                    'archive_sha256': expected['sha256'] if expected else None,
                    'archive_match': hs == expected['sha256'] if expected else None})
    arr = lambda key: np.array([r[key] for r in rows])
    t = arr('time_s')
    E0 = rows[0]['Ea_quadratic_J']
    grossM = trap(arr('gross_mass_kg_s'), t)
    Fg_source = arr('source_G_H_out_W') + arr('source_heat_out_W')
    Fg_historical = arr('G_H_out_W') + arr('heat_out_W') + arr('historical_viscous_work_out_W')
    fe_source = arr('H_out_W') + arr('heat_out_W')
    dg = rows[-1]['G_E_minus_h0M_ambient_J'] - rows[0]['G_E_minus_h0M_ambient_J']
    dg_h_form = rows[-1]['G_source_h_form_J'] - rows[0]['G_source_h_form_J']
    de = rows[-1]['E_J'] - rows[0]['E_J']
    dm = rows[-1]['M_kg'] - rows[0]['M_kg']
    mass_defect = dm + trap(arr('mass_out_kg_s'), t)
    historical_defect = dg + trap(Fg_historical, t)
    source_defect = dg_h_form + trap(Fg_source, t)
    summary = {'source_case': str(case), 'nCells': m['ncells'], 'saved_times': len(rows),
        'window_s': [float(t[0]), float(t[-1])], 'source_parser_sha256': sha(cold / 'foam_ascii.py'),
        'independent_implementation': False, 'initial_Ea_J': E0,
        'G_initial_J': rows[0]['G_E_minus_h0M_ambient_J'], 'Ea_final_J': rows[-1]['Ea_quadratic_J'],
        'G_final_J': rows[-1]['G_E_minus_h0M_ambient_J'],
        'G_source_h_form_initial_J': rows[0]['G_source_h_form_J'],
        'G_source_h_form_final_J': rows[-1]['G_source_h_form_J'],
        'initial_rho_convention': 'p/(nominal R*T) because 0/rho absent; actual native RR constant source audit separate',
        'Cp_dictionary_J_kgK': cp_dictionary,
        'entropy_term_final_J': rows[-1]['T0_rho_sprime_integral_J'],
        'available_energy_final_J': rows[-1]['G_minus_T0_rho_sprime_J'],
        'mass_residual_kg': mass_defect, 'gross_mass_kg': grossM,
        'mass_residual_relative_gross': abs(mass_defect) / grossM,
        'total_energy_nominal_p_gamma_residual_J': de + trap(fe_source, t),
        'total_energy_source_h_form_residual_J': source_defect + h0_source * mass_defect,
        'total_energy_source_h_form_residual_relative_grossH': abs(source_defect + h0_source * mass_defect) / (h0_source * grossM),
        'historical_G_residual_J': historical_defect, 'historical_G_relative_initial_Ea': abs(historical_defect) / E0,
        'source_EEqn_h_form_G_residual_J': source_defect, 'source_EEqn_h_form_G_relative_initial_Ea': abs(source_defect) / E0,
        'source_EEqn_nominal_EOS_G_residual_J': dg + trap(Fg_source, t),
        'historical_viscous_boundary_integral_J': trap(arr('historical_viscous_work_out_W'), t),
        'quadratic_Ea_change_J': rows[-1]['Ea_quadratic_J'] - E0,
        'quadratic_linear_boundary_work_J': trap(arr('quadratic_linear_boundary_work_W'), t),
        'G_vs_Ea_initial_difference_J': rows[0]['G_E_minus_h0M_ambient_J'] - E0,
        'G_vs_Ea_final_difference_J': rows[-1]['G_E_minus_h0M_ambient_J'] - rows[-1]['Ea_quadratic_J'],
        'endpoint_sampling_50us_vs_100us_G_relative_initial_Ea': abs(trap(Fg_source, t) - trap(Fg_source[::2], t[::2])) / E0,
        'substep_conservation_assessed': False,
        'fields_hashed': len(file_records),
        'archive_fields_checked': sum(r['archive_sha256'] is not None for r in file_records),
        'fields_without_archive_path_reference': sum(r['archive_sha256'] is None for r in file_records),
        'archive_mismatches': [r for r in file_records if r['archive_match'] is False],
        'historical_threshold': .01,
        'historical_gate': 'PASS' if abs(historical_defect) / E0 <= .01 else 'FAIL',
        'source_matched_gate_same_threshold': 'PASS' if abs(source_defect) / E0 <= .01 else 'FAIL'}
    table(out / 'coarse_raw_replay.csv', rows)
    dump(out / 'coarse_raw_replay_summary.json', summary)
    dump(out / 'coarse_raw_archive_hashes.json', file_records)
    windows = []
    for end in [.01, .015, .02]:
        keep = t <= end + 1e-13
        tt, pp = t[keep], arr('pch_gauge_Pa')[keep]
        projection = np.trapezoid(pp * np.exp(-2j * math.pi * 100 * tt), tt) / end
        windows.append({'window_end_s': end, 'pressure_RMS_Pa': math.sqrt(trap(pp * pp, tt) / end),
            'projection_100Hz_real_Pa': float(projection.real), 'projection_100Hz_imag_Pa': float(projection.imag),
            'projection_amplitude_Pa': float(2 * abs(projection)), 'projection_phase_deg': float(np.angle(projection, deg=True)),
            'projection_definition': 'C=integral(pprime*exp(-iwt))/window; displayed one-sided projected amplitude=2*abs(C)',
            'record_resolution_Hz': 1 / end, 'claim': 'finite-window metric only; no mode/decay/mean-engine claim'})
    table(out / 'finite_window_diagnostics.csv', windows)
    f0 = parser.fields(case, '0', m)
    ideal_prime = manifest['pulse']['amplitude_Pa'] * np.exp(-.5 * ((m['C'][:, 0] - manifest['case_physical']['chamber_center_m']) / manifest['pulse']['sigma_m']) ** 2)
    ideal_p = p0 + ideal_prime
    saved_p = f0['p']['internal']
    serialized_p = np.array([float(format(a, '.14g')) for a in ideal_p])
    serialized17 = np.array([float(format(a, '.17g')) for a in ideal_p])
    error = np.abs((saved_p - p0) - ideal_prime)
    strict_limit = np.maximum(1e-8 * np.abs(ideal_prime), 1e-9)
    ideal_T = T0 * (ideal_p / p0) ** ((gamma - 1) / gamma)
    serialized_T = np.array([float(format(a, '.14g')) for a in ideal_T])
    serial = {'nCells': m['ncells'], 'ideal_pprime_strict_fail_cells': int(np.count_nonzero(error > strict_limit)),
        'ideal_pprime_max_error_Pa': float(error.max()), 'saved_p_matches_exact_14g_cells': int(np.count_nonzero(saved_p == serialized_p)),
        'saved_T_matches_exact_14g_cells': int(np.count_nonzero(f0['T']['internal'] == serialized_T)),
        'new17g_absolute_double_roundtrip_max_error_Pa': float(np.abs(serialized17 - ideal_p).max()),
        'new17g_pprime_strict_fail_cells': int(np.count_nonzero(np.abs(serialized17 - p0 - ideal_prime) > strict_limit)),
        'new17g_is_offline_version_demonstration_not_historical_run': True,
        'zero_U_interpretation': 'valid standing/split-pulse initial state; not a pure one-way travelling pulse',
        'saved_initial_velocity_max_m_s': float(np.max(np.abs(f0['U']['internal'])))}
    dump(out / 'initialization_serialization_replay.json', serial)
    return summary


def low_order(engine, out):
    base = REPO / engine / 'C5_Integrated_Pulsejet'
    root = json.loads((base / 'shared/parameters.json').read_text())
    code = module(base / '02_system/acoustic_network.py', 'c6_network_' + engine)
    original = json.loads((base / '02_system/results/results.json').read_text())
    out.mkdir(parents=True, exist_ok=True)
    tests = code.analytic_verification(root['system'], out)
    rows = []
    for old in original['cases']:
        net = code.build_network(root, root['candidates'][old['candidate']], .01, old['boundary'])
        mode = code.eigen_data(net)
        _, response = code.harmonic_response(net, root['system']['boundary']['radiation_reference_frequency_Hz'])
        for key in ['fundamental_Hz', 'damped_fundamental_Hz', 'modal_decay_s_inv']:
            value = mode[key]
            rows.append({'candidate': old['candidate'], 'boundary': old['boundary'], 'qoi': key,
                'recomputed': value, 'historical': old[key], 'absolute_difference': abs(value - old[key]),
                'tolerance': max(1e-9, 1e-8 * abs(old[key])),
                'status': 'PASS' if abs(value - old[key]) <= max(1e-9, 1e-8 * abs(old[key])) else 'FAIL'})
        for key in ['tail_over_inlet_phase_deg', 'tail_over_inlet_amplitude_ratio']:
            value = response[key]
            rows.append({'candidate': old['candidate'], 'boundary': old['boundary'], 'qoi': key,
                'recomputed': value, 'historical': old[key], 'absolute_difference': abs(value - old[key]),
                'tolerance': max(1e-9, 1e-8 * abs(old[key])),
                'status': 'PASS' if abs(value - old[key]) <= max(1e-9, 1e-8 * abs(old[key])) else 'FAIL'})
    table(out / 'mode_transfer_recomputed.csv', rows)
    net = code.build_network(root, root['candidates']['minimum_change'], .01, 'fixed_open')
    mode = code.eigen_data(net)
    code.write_json(out / 'minimum_change_fixed_open_mesh.json', code.mesh_packet(net))
    run = code.run_transient(net, 1e-5, .12, out / 'minimum_change_fixed_open_recomputed', mode=mode, full_fields=False)
    dump(out / 'minimum_change_fixed_open_recomputed_summary.json', run)
    thermal = module(base / '05_combustion_thermal/combustion_thermal_model.py', 'c6_thermal_' + engine)
    thout = out.parent / 'thermal_conditional'
    thout.mkdir(parents=True, exist_ok=True)
    summary = thermal.scalar_outputs(root, root['geometry'], root['combustion_thermal'], thout)
    dump(thout / 'summary_recomputed.json', summary)
    dump(thout / 'analytic_equation_checks.json', thermal.self_checks())
    if engine == 'Valved':
        reed = module(base / '04_valve_structure/code/reed_model.py', 'c6_reed')
        valve = root['valve']
        co = reed.coefficients(valve['baseline'], valve['material'])
        from scipy.integrate import quad
        whole = valve['baseline']['width_m'] * valve['baseline']['free_length_m'] * quad(lambda r: float(reed.mode(r)), 0, 1)[0]
        dump(out.parent / 'valve_modal_recomputed.json', {'coefficients': co,
            'whole_leaf_swept_area_per_reed_m2': whole,
            'whole_leaf_to_force_area_ratio': whole / co['Aeff_per_reed_m2'],
            'stop_tip_over_L': valve['baseline']['stop_lift_m'] / valve['baseline']['free_length_m'],
            'linear_model_limit': .05, 'model_applicability': 'FAIL_AT_3MM_STOP',
            'coupled_FSI': False, 'Cd_leakage_damping_calibrated': False})
    return {'mode_transfer_rows': len(rows), 'mode_transfer_status_counts': {s: sum(r['status'] == s for r in rows) for s in ['PASS', 'FAIL']},
        'analytic_checks': len(tests), 'analytic_all_pass': all(x['pass'] for x in tests), 'passive_run': run}


def source_ledger(engine, out):
    base = REPO / engine / 'C5_Integrated_Pulsejet'
    entries = []
    for rel, role in [
        ('shared/parameters.json', 'authoritative frozen assumptions, not measured inputs'),
        ('DESIGN_REVIEW_KO.md', 'historical report; not independently verified by reading'),
        ('08_integration/gate_results.json', 'historical status strings copied unchanged'),
        ('08_integration/UNRESOLVED_AND_TESTS_KO.md', 'historical missing inputs; Valveless valve boilerplate excluded'),
        ('02_system/acoustic_network.py', 'producer model imported for primary recomputation'),
        ('02_system/NUMERICAL_GATES_KO.md', 'unchanged low-order numerical thresholds'),
        ('03_gas_exchange/cold_case.py', 'historical generator / isentropic Gaussian zero-U initialization'),
        ('03_gas_exchange/foam_ascii.py', 'producer parser reused; not independent'),
        ('03_gas_exchange/analyze_cold.py', 'historical ledger definition includes viscous boundary work'),
        ('03_gas_exchange/run_plan_predeclared.json', 'original four-case numerical plan'),
        ('05_combustion_thermal/combustion_thermal_model.py', 'conditional scalar equation recomputation'),
        ('05_combustion_thermal/INPUT_PROVENANCE_KO.md', 'measurement/assumption distinctions'),
        ('07_verification/ACCEPTANCE_KO.md', 'historical strict scalar and energy gate definitions')]:
        p = base / rel
        entries.append({'path': str(p.relative_to(REPO)), 'sha256': sha(p), 'role': role})
    src = REPO / 'Shared/C6_Verification/sources/OpenFOAM_v1912/applications/solvers/compressible/rhoPimpleFoam'
    for name in ['EEqn.H', 'pEqn.H', 'rhoPimpleFoam.C', 'createFields.H', 'UEqn.H']:
        p = src / name
        if p.exists():
            entries.append({'path': str(p.relative_to(REPO)), 'sha256': sha(p), 'role': 'same-version native solver source; read without compiling'})
    dump(out / 'source_ledger.json', entries)
    hist = out.parent / 'historical_gates'
    hist.mkdir(exist_ok=True)
    shutil.copyfile(base / '08_integration/gate_results.json', hist / 'c5_integrated_gate_results.json')
    return entries


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--engine', choices=['Valveless', 'Valved'], required=True)
    p.add_argument('--skip-fields', action='store_true')
    p.add_argument('--skip-low-order', action='store_true')
    p.add_argument('--case', type=Path, help='Read a new case instead of historical coarse, never modify it')
    p.add_argument('--output-label', help='New subdirectory below C6/postprocess')
    a = p.parse_args()
    out = REPO / a.engine / 'C6_Verification/postprocess'
    if a.output_label:
        out = out / a.output_label
    out.mkdir(parents=True, exist_ok=True)
    contract = REPO / a.engine / 'C6_Verification/qoi_contracts/pulse_contract_v1.json'
    assert contract.exists()
    start = time.perf_counter()
    manifest = {'engine': a.engine, 'command': sys.argv, 'contract_sha256': sha(contract),
        'code_sha256': sha(__file__), 'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'implementation_independence': 'primary producer parser and model reused; independent checker separate',
        'execution': 'RUNNING'}
    snapshots = Path(__file__).parent / 'versioned_sources'
    snapshots.mkdir(exist_ok=True)
    snapshot = snapshots / (manifest['code_sha256'] + '.py')
    if not snapshot.exists():
        shutil.copyfile(__file__, snapshot)
    manifest['code_snapshot_path'] = str(snapshot)
    dump(out / 'execution_manifest.json', manifest)
    source_ledger(a.engine, out)
    if not a.skip_fields:
        manifest['raw_replay'] = field_replay(a.engine, out, a.case)
    if not a.skip_low_order:
        manifest['low_order_recompute'] = low_order(a.engine, out / 'low_order')
    manifest.update(execution='COMPLETED', elapsed_s=time.perf_counter() - start,
        ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    manifest['process_peak_RSS_KiB'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    manifest['output_hashes'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'execution_manifest.json'}
    dump(out / 'execution_manifest.json', manifest)
    print(json.dumps({'engine': a.engine, 'execution': manifest['execution'], 'elapsed_s': manifest['elapsed_s'],
                      'raw_gate': manifest.get('raw_replay', {}).get('historical_gate'),
                      'low_order': manifest.get('low_order_recompute', {}).get('mode_transfer_status_counts')}))


if __name__ == '__main__':
    main()
