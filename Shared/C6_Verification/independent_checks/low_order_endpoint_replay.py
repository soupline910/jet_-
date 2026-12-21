#!/usr/bin/env python3
"""Independent bounded replay from saved graph coefficients and endpoint state.

No acoustic_network or producer checker imports. The endpoint calculation uses
one dense Cayley map and binary matrix power, not the producer's repeated LU.
"""
import ast
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import resource
import struct
import time
import zipfile

import numpy as np
from scipy import linalg

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def vector(z, name):
    """Read the limited 1-D little-endian numeric NPY subset directly."""
    with z.open(name + '.npy') as f:
        assert f.read(6) == b'\x93NUMPY'
        version = tuple(f.read(2))
        assert version in [(1, 0), (2, 0)]
        size = struct.unpack('<H' if version == (1, 0) else '<I', f.read(2 if version == (1, 0) else 4))[0]
        header = ast.literal_eval(f.read(size).decode('latin1').strip())
        assert not header['fortran_order'] and len(header['shape']) == 1
        dtype = np.dtype(header['descr'])
        assert dtype.str in ['<f8', '<i4', '<i8'] and header['shape'][0] < 1000000
        data = f.read()
        assert len(data) == header['shape'][0] * dtype.itemsize
        return np.frombuffer(data, dtype=dtype).copy()


def compare(actual, expected, atol=1e-9, rtol=1e-8):
    actual, expected = np.asarray(actual), np.asarray(expected)
    diff = np.abs(actual - expected)
    return {'status': 'PASS' if np.all(diff <= atol + rtol * np.abs(expected)) else 'FAIL',
            'max_absolute_difference': float(np.max(diff)), 'rtol': rtol, 'atol': atol}


def process(engine):
    started = time.perf_counter()
    folder = REPO / engine / 'C6_Verification/postprocess/low_order'
    stem = folder / 'minimum_change_fixed_open_recomputed'
    meshpath = folder / 'minimum_change_fixed_open_mesh.json'
    modepath = folder / 'mode_transfer_recomputed.csv'
    manifest = folder.parent / 'execution_manifest.json'
    mesh = json.loads(meshpath.read_text())
    cells, faces = mesh['cells'], mesh['faces']
    n, m = len(cells), len(faces)
    with zipfile.ZipFile(stem.with_suffix('.npz')) as z:
        assert not any(name in z.namelist() for name in ['pressure_prime_Pa.npy', 'volume_flow_m3_s.npy'])
        raw = {key: vector(z, key) for key in ['time_s', 'C_m3_Pa', 'M_Pa_s2_m3', 'R_Pa_s_m3',
                                              'initial_scaled_state', 'final_scaled_state',
                                              'incidence_row', 'incidence_column', 'incidence_value']}
    assert n + m == len(raw['initial_scaled_state']) == len(raw['final_scaled_state'])
    B = np.zeros((n, m))
    for j, face in enumerate(faces):
        assert face['id'] == j
        B[face['source'], j] = -1
        if face['target'] >= 0:
            B[face['target'], j] = 1
    Braw = np.zeros_like(B)
    for r, c, v in zip(raw['incidence_row'], raw['incidence_column'], raw['incidence_value']):
        Braw[r, c] += v
    volumes = np.array([cell['volume_m3'] for cell in cells])
    C = volumes / (mesh['rho_kg_m3'] * mesh['sound_speed_m_s'] ** 2)
    M = np.array([f['source_half_inertance'] + f['target_half_inertance'] + f['end_inertance'] for f in faces])
    R = np.array([f['internal_resistance'] + f['radiation_resistance'] for f in faces])
    coefficients = {'C': compare(C, raw['C_m3_Pa']), 'M': compare(M, raw['M_Pa_s2_m3']),
                    'R': compare(R, raw['R_Pa_s_m3']), 'B': compare(B, Braw, 0, 0)}
    physical_coefficients = bool(np.all(C > 0) and np.all(M > 0) and np.all(R >= 0))
    A = B / np.sqrt(C[:, None] * M[None, :])
    J = np.block([[np.zeros((n, n)), A], [-A.T, -np.diag(R / M)]])
    symmetric = J + J.T
    offdiag = symmetric - np.diag(np.diag(symmetric))
    passive = bool(np.all(np.diag(symmetric) <= 0) and np.all(offdiag == 0))
    undamped = math.sqrt(float(linalg.eigvalsh(A @ A.T, subset_by_index=[0, 0])[0]))
    spectrum = linalg.eigvals(J)
    positive = spectrum[spectrum.imag > 0]
    eigen = positive[np.argmin(np.abs(positive - 1j * undamped))]
    chamber = np.array([i for i, c in enumerate(cells) if c['branch'] == 'chamber'])
    forcing = np.zeros(n + m)
    forcing[chamber] = volumes[chamber] / np.sqrt(C[chamber])
    omega = 2 * math.pi * 100
    harmonic = linalg.solve(1j * omega * np.eye(n + m) - J, forcing)
    hp = harmonic[:n] / np.sqrt(C)
    hq = harmonic[n:] / np.sqrt(M)

    def junction(branch):
        j, face = next((j, f) for j, f in enumerate(faces) if f['label'] == branch + '_chamber_junction')
        rs = face['internal_resistance'] * face['source_half_inertance'] / (face['source_half_inertance'] + face['target_half_inertance'])
        return hp[face['source']] - (1j * omega * face['source_half_inertance'] + rs) * hq[j]

    transfer = junction('tail') / junction('inlet')
    calculated = {'fundamental_Hz': undamped / (2 * math.pi),
                  'damped_fundamental_Hz': float(eigen.imag / (2 * math.pi)),
                  'modal_decay_s_inv': float(-eigen.real),
                  'tail_over_inlet_phase_deg': float(np.angle(transfer, deg=True)),
                  'tail_over_inlet_amplitude_ratio': float(abs(transfer))}
    modecomparisons = []
    with modepath.open() as f:
        for row in csv.DictReader(f):
            if row['candidate'] == 'minimum_change' and row['boundary'] == 'fixed_open':
                value = calculated[row['qoi']]
                modecomparisons.append({'qoi': row['qoi'], 'independent': value,
                                        'producer': float(row['recomputed']), 'historical': float(row['historical']),
                                        'producer_comparison': compare(value, float(row['recomputed'])),
                                        'historical_comparison': compare(value, float(row['historical']))})
    t = raw['time_s']
    dt = float(t[1] - t[0]); steps = len(t) - 1
    selected = ['time_s', 'forcing_heat_release_prime_W', 'step_Rayleigh_work_J',
                'acoustic_energy_J', 'cumulative_internal_loss_J', 'cumulative_radiation_loss_J',
                'cumulative_Rayleigh_work_J', 'linear_mass_perturbation_kg',
                'cumulative_outward_acoustic_mass_kg', 'energy_ledger_residual_J', 'mass_ledger_residual_kg',
                'step_internal_loss_J', 'step_radiation_loss_J', 'step_outward_acoustic_mass_kg',
                'chamber_volumeavg_p_prime_Pa', 'inlet_mouth_Q_out_m3_s', 'tail_mouth_Q_out_m3_s']
    history = {key: [] for key in selected}
    with stem.with_suffix('.csv').open() as f:
        for row in csv.DictReader(f):
            for key in selected:
                history[key].append(float(row[key]))
    history = {k: np.asarray(v) for k, v in history.items()}
    coverage = bool(steps == 12000 and abs(t[0]) < 1e-15 and abs(t[-1] - .12) < 1e-15
                    and len(history['time_s']) == len(t) and np.all(t == history['time_s'])
                    and np.allclose(np.diff(t), dt, rtol=1e-10, atol=1e-16))
    zero_forcing = bool(np.all(history['forcing_heat_release_prime_W'] == 0)
                        and np.all(history['step_Rayleigh_work_J'] == 0))
    identity = np.eye(n + m)
    cayley = linalg.solve(identity - .5 * dt * J, identity + .5 * dt * J)
    z0 = raw['initial_scaled_state']
    endpoint = np.linalg.matrix_power(cayley, steps) @ z0
    saved = raw['final_scaled_state']
    relative_state = float(linalg.norm(endpoint - saved) / linalg.norm(z0))
    p, q = endpoint[:n] / np.sqrt(C), endpoint[n:] / np.sqrt(M)
    endpoint_checks = {'scaled_state_L2_over_initial': relative_state,
                       'scaled_state_status': 'PASS' if relative_state <= 1e-8 else 'FAIL',
                       'p': compare(p, saved[:n] / np.sqrt(C)),
                       'q': compare(q, saved[n:] / np.sqrt(M)),
                       'energy_J': compare(.5 * endpoint @ endpoint, history['acoustic_energy_J'][-1]),
                       'chamber_average_Pa': compare(volumes[chamber] @ p[chamber] / volumes[chamber].sum(), history['chamber_volumeavg_p_prime_Pa'][-1])}
    for branch in ['inlet', 'tail']:
        j = next(j for j, face in enumerate(faces) if face['label'] == branch + '_mouth')
        endpoint_checks[branch + '_mouth_Q_m3_s'] = compare(q[j], history[branch + '_mouth_Q_out_m3_s'][-1])
    E = history['acoustic_energy_J']; mass = history['linear_mass_perturbation_kg']
    eledger = E - E[0] + history['cumulative_internal_loss_J'] + history['cumulative_radiation_loss_J'] - history['cumulative_Rayleigh_work_J']
    mledger = mass - mass[0] + history['cumulative_outward_acoustic_mass_kg']
    scalar_checks = {'energy_ledger_arithmetic': compare(eledger, history['energy_ledger_residual_J']),
                     'mass_ledger_arithmetic': compare(mledger, history['mass_ledger_residual_kg'])}
    for step, cumulative in [('step_internal_loss_J', 'cumulative_internal_loss_J'),
                              ('step_radiation_loss_J', 'cumulative_radiation_loss_J'),
                              ('step_Rayleigh_work_J', 'cumulative_Rayleigh_work_J'),
                              ('step_outward_acoustic_mass_kg', 'cumulative_outward_acoustic_mass_kg')]:
        scalar_checks[cumulative] = compare(np.cumsum(history[step]), history[cumulative])
    gates = {'coverage': 'PASS' if coverage else 'FAIL', 'zero_forcing': 'PASS' if zero_forcing else 'FAIL',
             'coefficient_signs': 'PASS' if physical_coefficients else 'FAIL', 'passive_operator': 'PASS' if passive else 'FAIL'}
    gates.update({'coefficient_' + k: v['status'] for k, v in coefficients.items()})
    gates.update({'mode_' + r['qoi']: 'PASS' if r['producer_comparison']['status'] == r['historical_comparison']['status'] == 'PASS' else 'FAIL' for r in modecomparisons})
    gates['endpoint'] = 'PASS' if endpoint_checks['scaled_state_status'] == 'PASS' and all(v['status'] == 'PASS' for v in endpoint_checks.values() if isinstance(v, dict)) else 'FAIL'
    gates['scalar_history_arithmetic'] = 'PASS' if all(v['status'] == 'PASS' for v in scalar_checks.values()) else 'FAIL'
    consumed = [stem.with_suffix('.npz'), stem.with_suffix('.csv'), meshpath, modepath, manifest]
    result = {'schema': 'C6-independent-low-order-endpoint-replay-v1', 'utc': datetime.now(timezone.utc).isoformat(),
              'engine': engine, 'candidate': 'minimum_change', 'boundary': 'fixed_open',
              'four_statuses': {'execution': 'COMPLETED', 'numerical': 'PASS' if all(x == 'PASS' for x in gates.values()) else 'FAIL',
                                'model_applicability': 'CONDITIONAL', 'experimental_validation': 'NOT_AVAILABLE'},
              'cells': n, 'faces': m, 'steps': steps, 'dt_s': dt, 'duration_s': float(t[-1]),
              'coefficient_checks': coefficients, 'mode_transfer': modecomparisons, 'endpoint': endpoint_checks,
              'scalar_history': scalar_checks, 'gates': gates,
              'own_scalar_energy_maximum_residual_over_initial': float(np.max(abs(eledger)) / E[0]),
              'producer_execution_manifest': str(manifest.relative_to(REPO)),
              'producer_execution_evidence_limit': 'Manifest and saved coverage; no separate stdout transcript from in-process call. Independent calculation proves bounded endpoint equivalence, not original intermediate full-state execution.',
              'provenance': [{'path': str(p.relative_to(REPO)), 'sha256': sha(p), 'bytes': p.stat().st_size} for p in consumed],
              'contract_sha256': sha(HERE / 'LOW_ORDER_ENDPOINT_CONTRACT.json'), 'code_sha256': sha(Path(__file__)),
              'wall_s': time.perf_counter() - started, 'process_max_rss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'limits': ['Only selected minimum_change fixed_open case in each engine; no independence claim for other candidate/boundary rows.',
                         'Saved archive has initial/final states only. Scalar step-term arithmetic does not independently reconstruct unsaved intermediate fields.',
                         'Shared linear acoustic model and NumPy/SciPy numerical kernels are not experimental engine validation, FSI closure, self-oscillation or mean transport.']}
    out = REPO / engine / 'C6_Verification/independent_checks/low_order_endpoint_replay.json'
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'engine': engine, 'statuses': result['four_statuses'], 'relative_endpoint': relative_state,
                      'mode': calculated, 'wall_s': result['wall_s'], 'rss_KiB': result['process_max_rss_KiB']}), flush=True)


if __name__ == '__main__':
    assert sha(HERE / 'LOW_ORDER_ENDPOINT_CONTRACT.json') == (HERE / 'LOW_ORDER_ENDPOINT_CONTRACT.sha256').read_text().split()[0]
    for engine in ['Valveless', 'Valved']:
        process(engine)
