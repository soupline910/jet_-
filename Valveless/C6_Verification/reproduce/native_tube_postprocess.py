#!/usr/bin/env python3
"""Read the new native periodic fixtures; no solver execution.

Primary-side producer parser is reused for internal fields/mesh only. Paired
cyclic faces are internal interfaces, not two independent external ports.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import importlib.util
import json
import math
import re
import shutil
import sys

import numpy as np

REPO = Path(__file__).resolve().parents[3]


def module(path, name):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    sys.modules[name] = m
    s.loader.exec_module(m)
    return m


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(case):
    case = Path(case).resolve()
    fixture = json.loads((case / 'fixture_manifest.json').read_text())
    control = (case / 'system/controlDict').read_text()
    expected_end = float(re.search(r'\bendTime\s+([^;]+);', control)[1])
    actual_dt = float(re.search(r'\bdeltaT\s+([^;]+);', control)[1])
    parser = module(REPO / 'Valveless/C5_Integrated_Pulsejet/03_gas_exchange/foam_ascii.py', 'c6_native_parser')
    exact = module(Path(__file__).with_name('prepare_cases.py'), 'c6_native_reference')
    mesh = parser.mesh(case)
    n, kind = fixture['n'], fixture['kind']
    times = sorted([p.name for p in case.iterdir() if p.is_dir() and re.fullmatch(parser.NUM, p.name)], key=float)
    p0, T0, R, gamma = 101325., 293.15, 287.05, 1.4
    rho0 = p0 / (R * T0)
    cv = R / (gamma - 1)
    cp = float(re.search(r'\bCp\s+([^;]+);', (case / 'constant/thermophysicalProperties').read_text())[1])
    V = mesh['V'] * (2 * math.pi / math.sin(math.radians(5)))
    # Nonzero initial perturbation mass L1 and Ea are fixed reference scales.
    _, pr, Tr, ur, rhor, er = exact.cell_reference(n, 0, kind)
    Ea0 = float(np.dot((pr - p0) ** 2 / (2 * gamma * p0) + .5 * rho0 * ur ** 2, V))
    mass_scale = float(np.dot(np.abs(rhor - rho0), V))
    rows = []
    for name in times:
        f = parser.fields(case, name, mesh)
        p, T, U = [f[k]['internal'] for k in ['p', 'T', 'U']]
        rho = f['rho']['internal'] if 'rho' in f else p / (R * T)
        xx, pr, Tr, ur, rhor, er = exact.cell_reference(n, float(name), kind)
        K = .5 * np.sum(U ** 2, axis=1)
        G_eos_substitution = float(np.dot(cv * rho * (T - T0) - R * T0 * (rho - rho0) + rho * K, V))
        G = float(np.dot(cp * rho * (T - T0) - (p - p0) + rho * K, V))
        row = {'time_s': float(name), 'mass_kg': float(np.dot(rho, V)), 'G_J': G,
            'G_EOS_substitution_J': G_eos_substitution,
            'observed_R_median_J_kgK': float(np.median(p / (rho * T))),
            'Ea_J': float(np.dot((p - p0) ** 2 / (2 * gamma * p0) + rho0 * K, V)),
            'p_error_max_Pa': float(np.max(np.abs(p - pr))),
            'T_error_max_K': float(np.max(np.abs(T - Tr))),
            'rho_error_max_kg_m3': float(np.max(np.abs(rho - rhor))),
            'Ux_error_max_m_s': float(np.max(np.abs(U[:, 0] - ur))),
            'transverse_U_max_m_s': float(np.max(np.abs(U[:, 1:])))}
        if kind == 'uniform':
            row.update(p_normalized_drift=row['p_error_max_Pa'] / p0,
                T_normalized_drift=row['T_error_max_K'] / T0,
                rho_normalized_drift=row['rho_error_max_kg_m3'] / rho0,
                U_normalized_drift=float(np.max(np.linalg.norm(U - np.array([.05, 0, 0]), axis=1))) / .05)
        else:
            row.update(p_relative_L2=float(np.linalg.norm(p - pr) / np.linalg.norm(pr - p0)),
                U_relative_L2=float(np.linalg.norm(U[:, 0] - ur) / np.linalg.norm(ur)))
        rows.append(row)
    out = REPO / 'Valveless/C6_Verification/postprocess/native_tube'
    out.mkdir(parents=True, exist_ok=True)
    with (out / (case.name + '_history.csv')).open('w', newline='') as f:
        w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
    G = np.array([r['G_J'] for r in rows])
    M = np.array([r['mass_kg'] for r in rows])
    # This is a sampled field aggregate of the native source equation; nonlinear
    # PIMPLE stage values and phi*h face interpolation are not serialized.
    bdf_G = G[-1] - G[0] + .5 * ((G[-1] - G[-2]) - (G[1] - G[0])) if len(G) > 2 else None
    bdf_M = M[-1] - M[0] + .5 * ((M[-1] - M[-2]) - (M[1] - M[0])) if len(M) > 2 else None
    summary = {'case': str(case), 'kind': kind, 'nCells': mesh['ncells'], 'saved_times': len(rows),
        'analyzed_time_window_s': [rows[0]['time_s'], rows[-1]['time_s']],
        'analyzed_duration_s': rows[-1]['time_s'] - rows[0]['time_s'],
        'final_time_s': rows[-1]['time_s'], 'expected_final_time_s': expected_end,
        'actual_deltaT_s': actual_dt, 'actual_controlDict_sha256': sha(case / 'system/controlDict'),
        'implementation_independence': 'primary-side producer parser and exact reference generator; independent checker required',
        'Ea_initial_J': Ea0, 'initial_mass_perturbation_L1_kg': mass_scale,
        'delta_G_J': float(G[-1] - G[0]), 'BDF2_aggregate_G_storage_J': float(bdf_G),
        'delta_mass_kg': float(M[-1] - M[0]), 'BDF2_aggregate_mass_storage_kg': float(bdf_M),
        'source_flux': 'periodic paired interfaces cancel globally; no wall heat/viscous flux in inviscid fixture',
        'full_native_stage_budget_claim': False,
        'fixture_manifest_sha256': sha(case / 'fixture_manifest.json'),
        'postprocessor_sha256': sha(__file__), 'reference_generator_sha256': sha(Path(__file__).with_name('prepare_cases.py')),
        'qoi_contract_sha256': sha(REPO / 'Valveless/C6_Verification/qoi_contracts/pulse_contract_v1.json'),
        'claim_scope': (f"{rows[0]['time_s'] * 1000:g}–{rows[-1]['time_s'] * 1000:g} ms "
                        'fixed-mesh waveform and sampled storage verification; '
                        'no restart-equivalence/modal/decay/engine validation')}
    if kind == 'uniform':
        drift = {k: max(r[k] for r in rows) for k in ['p_normalized_drift', 'T_normalized_drift', 'rho_normalized_drift', 'U_normalized_drift']}
        summary['maximum_normalized_drifts'] = drift
        summary['gates'] = {k: 'PASS' if v <= 1e-8 else 'FAIL' for k, v in drift.items()}
    else:
        pe = max(r['p_relative_L2'] for r in rows)
        ue = max(r['U_relative_L2'] for r in rows)
        ge = abs(bdf_G) / Ea0
        me = abs(bdf_M) / mass_scale
        summary.update(maximum_p_relative_L2=pe, maximum_U_relative_L2=ue,
            G_BDF_storage_relative_initial_Ea=ge, mass_BDF_storage_relative_initial_perturbation=me,
            gates={'pressure': 'PASS' if pe <= .01 else 'FAIL', 'velocity': 'PASS' if ue <= .01 else 'FAIL',
                   'G_source_equation_aggregate': 'PASS' if ge <= .01 else 'FAIL',
                   'mass_source_equation_aggregate': 'PASS' if me <= .005 else 'FAIL'})
    summary.update(execution='COMPLETED' if len(rows) == round(expected_end / actual_dt) + 1 and abs(rows[-1]['time_s'] - expected_end) < 1e-12 else 'FAILED',
        numerical='PASS' if all(s == 'PASS' for s in summary['gates'].values()) else 'FAIL',
        model_applicability='APPLICABLE', experimental_validation='NOT_APPLICABLE')
    snapshots = Path(__file__).parent / 'versioned_sources'
    snapshots.mkdir(exist_ok=True)
    snapshot = snapshots / (summary['postprocessor_sha256'] + '.py')
    if not snapshot.exists():
        shutil.copyfile(__file__, snapshot)
    summary['postprocessor_snapshot_path'] = str(snapshot)
    summary['Cp_dictionary_J_kgK'] = cp
    summary['initial_rho_convention'] = 'p/(nominal R*T) if no stored0/rho; native_RR_source_audit.json records exact runtime RR'
    (out / (case.name + '_summary.json')).write_text(json.dumps(summary, indent=2, allow_nan=False) + '\n')
    print(json.dumps(summary))
    return summary


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('cases', nargs='+')
    a = p.parse_args()
    for c in a.cases:
        run(c)
