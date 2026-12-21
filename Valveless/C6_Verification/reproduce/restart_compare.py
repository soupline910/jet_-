#!/usr/bin/env python3
"""Compare native continuous/split simplewave runs under frozen restart gates."""
from pathlib import Path
import importlib.util
import json
import math
import sys

import numpy as np

from prepare_cases import REPO, sha, dump


def main():
    s = importlib.util.spec_from_file_location('c6_restart_parser', REPO / 'Valveless/C5_Integrated_Pulsejet/03_gas_exchange/foam_ascii.py')
    parser = importlib.util.module_from_spec(s); s.loader.exec_module(parser)
    root = REPO / 'Valveless/C6_Verification'
    continuous = root / 'cases/tube_simplewave_n100'
    split = root / 'cases/tube_simplewave_n100_restart'
    mesh = parser.mesh(continuous)
    fc = parser.fields(continuous, '.0004' if (continuous / '.0004').exists() else '0.0004', mesh)
    fs = parser.fields(split, '.0004' if (split / '.0004').exists() else '0.0004', mesh)
    rho0 = 101325 / (287.05 * 293.15)
    c0 = math.sqrt(1.4 * 287.05 * 293.15)
    scales = {'p': 1., 'U': 1 / (rho0 * c0), 'rho': 1 / c0 ** 2,
              'T': 293.15 * .4 / (1.4 * 101325)}
    floors = {'p': 1e-9, 'U': 1e-12, 'rho': 1e-12, 'T': 1e-9}
    results = []
    for key in scales:
        diff = float(np.max(np.abs(fc[key]['internal'] - fs[key]['internal'])))
        limit = max(1e-6 * scales[key], floors[key])
        results.append({'field': key, 'max_absolute_difference': diff, 'physics_scale': scales[key],
                        'normalized_difference': diff / scales[key], 'tolerance': limit,
                        'status': 'PASS' if diff <= limit else 'FAIL'})
    inlet = mesh['patches']['inlet']
    area = float(np.linalg.norm(mesh['Sf'][inlet['start']]))
    phi_scale = area / c0
    for region in ['internal', 'inlet', 'outlet']:
        diff = float(np.max(np.abs(fc['phi'][region] - fs['phi'][region])))
        limit = max(1e-6 * phi_scale, 1e-15)
        results.append({'field': 'phi_' + region, 'max_absolute_difference': diff,
                        'physics_scale': phi_scale, 'normalized_difference': diff / phi_scale,
                        'tolerance': limit, 'status': 'PASS' if diff <= limit else 'FAIL'})
    checkpoint = split / '0.0002'
    states = [{'path': str(p.relative_to(REPO)), 'sha256': sha(p), 'bytes': p.stat().st_size}
              for p in sorted(checkpoint.rglob('*')) if p.is_file()]
    old_files = [p.name for p in checkpoint.iterdir() if p.is_file() and p.name.endswith('_0')]
    cp, T0, p0 = 1004.675, 293.15, 101325.
    V = mesh['V'] * 2 * math.pi / math.sin(math.radians(5))
    def G(f):
        rho, T, p, U = [f[k]['internal'] for k in ['rho', 'T', 'p', 'U']]
        return float(np.dot(cp * rho * (T - T0) - (p - p0) + .5 * rho * np.sum(U * U, axis=1), V))
    # The exact initial travelling-wave positive quadratic scale is fixed by
    # the serialized initial state, and is nonzero.
    f0 = parser.fields(continuous, '0', mesh)
    e0 = float(np.dot((f0['p']['internal'] - p0) ** 2 / (2 * 1.4 * p0) +
             .5 * rho0 * np.sum(f0['U']['internal'] ** 2, axis=1), V))
    eg = abs(G(fc) - G(fs)) / e0
    results.append({'field': 'final_G', 'max_absolute_difference': abs(G(fc) - G(fs)),
                    'physics_scale': e0, 'normalized_difference': eg, 'tolerance': .01 * e0,
                    'status': 'PASS' if eg <= .01 else 'FAIL'})
    all_pass = all(r['status'] == 'PASS' for r in results)
    summary = {'continuous_case': str(continuous), 'split_case': str(split), 'comparison_time_s': .0004,
        'checkpoint_time_s': .0002, 'segments_steps': [100, 100],
        'contract_sha256': sha(root / 'qoi_contracts/native_refinement_restart_v1.json'),
        'code_sha256': sha(__file__), 'results': results, 'checkpoint_files': states,
        'actual_oldTime_field_names': old_files,
        'T_or_h_oldTime_file_present': any((checkpoint / n).exists() for n in ['T_0', 'h_0']),
        'oldTime_support_claim': 'actual written files only; absence of h/T old fields disclosed',
        'execution': 'COMPLETED', 'numerical': 'PASS' if all_pass else 'FAIL',
        'model_applicability': 'APPLICABLE', 'experimental_validation': 'NOT_APPLICABLE',
        'long_checkpoint_equivalence_claim': all_pass,
        'scope': 'this fixed-mesh nonreacting periodic case only; no coupled/moving-valve restart claim'}
    dump(root / 'postprocess/native_tube/restart_comparison.json', summary)
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
