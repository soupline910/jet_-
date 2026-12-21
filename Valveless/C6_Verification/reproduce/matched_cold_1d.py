#!/usr/bin/env python3
"""Fresh matched-boundary 1D auxiliary, preserving all C5 files.

No physical U/port-bank model is substituted for the straight cold CFD model.
This produces differences, not a validation or GCI pass.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import math
import resource
import sys
import time

import numpy as np

from prepare_cases import REPO, sha, dump


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--engine', choices=['Valveless', 'Valved'], required=True)
    args = ap.parse_args()
    base = REPO / args.engine / 'C5_Integrated_Pulsejet'
    params = base / 'shared/parameters.json'
    root = json.loads(params.read_text())
    out = REPO / args.engine / 'C6_Verification/postprocess/matched_cold_1d'
    out.mkdir(parents=True, exist_ok=True)
    codepath = base / '02_system/acoustic_network.py'
    s = importlib.util.spec_from_file_location('c6_matched_' + args.engine, codepath)
    code = importlib.util.module_from_spec(s); sys.modules[s.name] = code; s.loader.exec_module(code)
    contract = {'definition': 'fresh original cold_cfd.equivalent_network; fixedopen ambient p, zero radiation/end correction/momentum loss,100Pa sigma0.05m Gaussian on full path,zero initialQ',
        'window_s': [0, .02], 'dx_m': .01, 'dt_s': [2e-6, 1e-6],
        'pressure': 'whole chamber volume-average gauge pprime,Pa',
        'flow': 'rho0*Qprime acoustic signed mass,positive chamber to each mouth,not bulk mean transport',
        'comparison': 'sqrt(integral((CFD-1D)^2)/integral(1D^2)) on401CFDsavedtimes; linear interpolation only; no free phase/amplitude fit',
        'threshold': None, 'validation_claim': False, 'source_parameters_sha256': sha(params)}
    dump(out / 'predeclared_contract.json', contract)
    start = time.perf_counter()
    net = code.build_network(root, {'network': root['cold_cfd']['equivalent_network']}, .01,
                             'fixed_open', loss_rate=0., radiation_scale=0., end_factor=0.)
    code.write_json(out / 'mesh.json', code.mesh_packet(net))
    runs = {}
    for dt, label in [(2e-6, 'dt2us'), (1e-6, 'dt1us')]:
        runs[label] = code.run_transient(net, dt, .02, out / label,
            full_fields=False, initial_support='full_straightened_path')
    comparisons = []
    for case, label in [('exact_coarse', 'dt2us'), ('dt_half', 'dt1us')]:
        cfdpath = out.parent / case / 'coarse_raw_replay.csv'
        if not cfdpath.exists():
            continue
        cfd = np.genfromtxt(cfdpath, delimiter=',', names=True)
        one = np.genfromtxt(out / (label + '.csv'), delimiter=',', names=True)
        t = cfd['time_s']
        if abs(t[-1] - .02) > 1e-12:
            raise RuntimeError('Incomplete CFD window')
        row = {'CFD_case': case, 'oneD_reference': label, 'CFD_history_sha256': sha(cfdpath)}
        for an, bn, metric in [('chamber_volumeavg_p_prime_Pa', 'pch_gauge_Pa', 'pressure'),
            ('inlet_mouth_mass_prime_kg_s', 'inlet_out_kg_s', 'inlet_signed_mass'),
            ('tail_mouth_mass_prime_kg_s', 'outlet_out_kg_s', 'tail_signed_mass')]:
            a = np.interp(t, one['time_s'], one[an]); b = cfd[bn]
            row[metric + '_relative_L2'] = math.sqrt(float(np.trapezoid((b - a) ** 2, t) / np.trapezoid(a ** 2, t)))
        comparisons.append(row)
    result = {'engine': args.engine, 'fresh_runs': runs, 'comparisons': comparisons,
        'code_sha256': sha(__file__), 'producer_code_sha256': sha(codepath), 'parameters_sha256': sha(params),
        'command': sys.argv, 'wall_s': time.perf_counter() - start,
        'process_peak_RSS_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'execution': 'COMPLETED', 'numerical': 'INSUFFICIENT', 'model_applicability': 'CONDITIONAL',
        'experimental_validation': 'NOT_AVAILABLE', 'reason': 'differences combine nonlinear/transverse/viscous/discretization/model terms; CFD acoustic energy gate fails; threshold null',
        'physical_geometry': 'same straight fixed-open cold surrogate only; no actualU,sixports,reed,FSI,hot/thrust claim'}
    dump(out / 'execution_manifest.json', result)
    print(json.dumps({'engine': args.engine, 'wall_s': result['wall_s'], 'comparisons': comparisons}))


if __name__ == '__main__':
    main()
