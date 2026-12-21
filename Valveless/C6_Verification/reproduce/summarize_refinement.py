#!/usr/bin/env python3
"""Quantify native analytic error and finite-window engine retry changes."""
from pathlib import Path
import csv
import json
import math

import numpy as np

REPO = Path(__file__).resolve().parents[3]


def read(p):
    return json.loads(Path(p).read_text())


def native():
    folder = REPO / 'Valveless/C6_Verification/postprocess/native_tube'
    cases = [read(folder / f'tube_simplewave_n{n}_summary.json') for n in [50, 100, 200]]
    finer_time = read(folder / 'tube_simplewave_n100_half_dt_summary.json')
    rows = []
    for metric in ['maximum_p_relative_L2', 'maximum_U_relative_L2', 'G_BDF_storage_relative_initial_Ea']:
        errors = [c[metric] for c in cases]
        rows.append({'qoi': metric, 'N50': errors[0], 'N100': errors[1], 'N200': errors[2],
            'analytic_error_ratio_order50to100': math.log(errors[0] / errors[1]) / math.log(2),
            'analytic_error_ratio_order100to200': math.log(errors[1] / errors[2]) / math.log(2),
            'N100_dt_half': finer_time[metric],
            'GCI_status': 'GCI_INELIGIBLE',
            'reason': 'separate native analytic error observation; no established three-level time/iterative/roundoff asymptotic regime for this QOI; G energy error nonmonotonic'})
    obj = {'scope': 'uniform1m periodic simplewave; axial refinement dimension1, h=1/N, not N^(-1/3)',
        'physical_window_s': [0, .0004], 'phase_or_amplitude_fit': False,
        'spatial_cells': [50, 100, 200], 'spatial_common_dt_s': 2e-6,
        'temporal_cells': 100, 'temporal_dt_s': [2e-6, 1e-6],
        'rows': rows, 'mode_decay_claim': False,
        'execution': 'COMPLETED', 'numerical': 'PASS' if all(c['numerical'] == 'PASS' for c in cases + [finer_time]) else 'FAIL',
        'model_applicability': 'APPLICABLE', 'experimental_validation': 'NOT_APPLICABLE'}
    (folder / 'refinement_summary.json').write_text(json.dumps(obj, indent=2) + '\n')
    return obj


def retries(engine):
    folder = REPO / engine / 'C6_Verification/postprocess'
    reference_path = folder / 'exact_coarse/coarse_raw_replay.csv'
    if not reference_path.exists():
        return None
    base = np.genfromtxt(reference_path, delimiter=',', names=True)
    t = base['time_s']
    results = []
    for case in ['exact_coarse', 'dt_half', 'outer8']:
        path = folder / case / 'coarse_raw_replay.csv'
        if not path.exists():
            continue
        current = np.genfromtxt(path, delimiter=',', names=True)
        if len(current) != len(base) or not np.allclose(current['time_s'], t, rtol=0, atol=1e-14):
            raise RuntimeError(f'Incomplete/different output window: {path}')
        row = {'case': case, 'window_s': [float(t[0]), float(t[-1])], 'phase_amplitude_fit': False}
        for qoi in ['pch_gauge_Pa', 'inlet_out_kg_s', 'outlet_out_kg_s']:
            x, y = base[qoi], current[qoi]
            row[qoi + '_relative_L2_change'] = math.sqrt(float(np.trapezoid((x - y) ** 2, t) / np.trapezoid(x ** 2, t)))
            row[qoi + '_RMS'] = math.sqrt(float(np.trapezoid(y ** 2, t) / (t[-1] - t[0])))
        def projection(y):
            return np.trapezoid(y * np.exp(-2j * math.pi * 100 * t), t) / (t[-1] - t[0])
        a, b = projection(base['pch_gauge_Pa']), projection(current['pch_gauge_Pa'])
        row['p100Hz_amplitude_relative_change'] = abs(b) / abs(a) - 1
        row['p100Hz_phase_change_deg'] = float(np.angle(b / a, deg=True))
        s = read(folder / case / 'coarse_raw_replay_summary.json')
        row['historical_energy_relative_initial_Ea'] = s['historical_G_relative_initial_Ea']
        row['source_h_energy_relative_initial_Ea'] = s['source_EEqn_h_form_G_relative_initial_Ea']
        row['source_h_energy_gate'] = s['source_matched_gate_same_threshold']
        row['finite_window_comparison_engineering_status'] = 'NOT_ASSESSED'
        row['reason'] = 'report direct finite-window numbers; contract has no new engineering threshold for these retry changes; no precise mode/GCI/thrust inference'
        results.append(row)
    obj = {'engine': engine, 'reference': 'new exact_coarse20ms', 'results': results,
        'mode_decay_claim': False, 'GCI_status': 'GCI_INELIGIBLE',
        'GCI_reason': 'cold energy gate fails or variants change dt/iteration rather than three spatial grids',
        'scope': 'numerical one-change retry diagnostic, same minimum_change surrogate and original forcing/BC'}
    (folder / 'retry_finite_window_comparison.json').write_text(json.dumps(obj, indent=2) + '\n')
    return obj


if __name__ == '__main__':
    print(json.dumps({'native': native(), 'retry_engines': {e: retries(e) for e in ['Valveless', 'Valved']}}))
