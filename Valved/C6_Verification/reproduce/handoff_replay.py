#!/usr/bin/env python3
"""Replay the saved one-way handoff and explicit acoustic port-cell storage.

No producer verification imports. This is primary audit work, not a resolved
moving-valve model or a new thermodynamic finite-storage valve solver.
"""
from pathlib import Path
import hashlib
import json
import math

import numpy as np

REPO = Path(__file__).resolve().parents[3]
BASE = REPO / 'Valved/C5_Integrated_Pulsejet'
OUT = REPO / 'Valved/C6_Verification/postprocess'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    root = json.loads((BASE / 'shared/parameters.json').read_text())
    a = root['system']['ambient']
    rho = a['p0_Pa'] / a['R_J_kgK'] / a['T0_K']
    meshp = BASE / '02_system/results/minimum_change__fixed_open__mesh.json'
    statep = BASE / '02_system/results/minimum_change__fixed_open.npz'
    reedp = BASE / '04_valve_structure/results/network_oneway_baseline_dt10us.csv'
    mesh = json.loads(meshp.read_text())
    z = np.load(statep)
    p, q, t = z['pressure_prime_Pa'], z['volume_flow_m3_s'], z['time_s']
    seat = next(i for i, c in enumerate(mesh['cells']) if c['segment_id'] == 'seat_six_port_area_equivalent')
    down = next(f for f in mesh['faces'] if f['target'] == seat and mesh['cells'][f['source']]['segment_id'] == 'cassette_downstream_plenum')
    up = next(f for f in mesh['faces'] if f['source'] == seat and f['target'] >= 0 and mesh['cells'][f['target']]['segment_id'] == 'cassette_upstream_plenum')
    idd, idu = down['id'], up['id']
    md = -rho * q[:, idd]
    reed = np.genfromtxt(reedp, delimiter=',', names=True)
    mr = np.interp(t, reed['time_s'], reed['mdot_into_chamber_kg_s'])
    gross_a = float(np.trapezoid(np.abs(md), t))
    gross_c = float(np.trapezoid(np.abs(mr), t))
    C = z['C_m3_Pa'][seat]
    massprime = rho * C * p[:, seat]
    mass_out = rho * (q[:, idu] - q[:, idd])
    mass_defect = float(massprime[-1] - massprime[0] + np.trapezoid(mass_out, t))
    cell_E = .5 * C * p[:, seat] ** 2 + .5 * down['target_half_inertance'] * q[:, idd] ** 2 + .5 * up['source_half_inertance'] * q[:, idu] ** 2
    dt = np.diff(t)
    pm = (p[1:] + p[:-1]) / 2
    qm = (q[1:] + q[:-1]) / 2
    dq = np.diff(q, axis=0) / dt[:, None]
    decay = root['system']['loss']['momentum_decay_rate_s_inv']
    rd = decay * down['source_half_inertance']
    ru = decay * up['source_half_inertance']
    pd = pm[:, down['source']] - down['source_half_inertance'] * dq[:, idd] - rd * qm[:, idd]
    pu = pm[:, seat] - up['source_half_inertance'] * dq[:, idu] - ru * qm[:, idu]
    outward_energy = float(np.dot(dt, pu * qm[:, idu] - pd * qm[:, idd]))
    cell_loss = float(np.dot(dt, decay * (down['target_half_inertance'] * qm[:, idd] ** 2 + up['source_half_inertance'] * qm[:, idu] ** 2)))
    e_defect = float(cell_E[-1] - cell_E[0] + outward_energy + cell_loss)
    result = {'scope': 'saved one-way actual-seat pressure handoff; finite acoustic bank cell storage diagnostic only',
        'raw_hashes': {str(p.relative_to(REPO)): sha(p) for p in [meshp, statep, reedp]},
        'network_gross_seat_acoustic_mass_kg': gross_a, 'reed_gross_transferred_mass_kg': gross_c,
        'reed_to_network_ratio': gross_c / gross_a,
        'relative_L2_flow_mismatch': math.sqrt(float(np.trapezoid((md - mr) ** 2, t) / np.trapezoid(md ** 2, t))),
        'upstream_gross_acoustic_mass_kg': float(np.trapezoid(abs(rho * q[:, idu]), t)),
        'bank_cell_mass_storage_change_kg': float(massprime[-1] - massprime[0]),
        'bank_cell_integrated_outward_mass_kg': float(np.trapezoid(mass_out, t)),
        'bank_cell_mass_residual_kg': mass_defect,
        'bank_cell_acoustic_energy_change_J': float(cell_E[-1] - cell_E[0]),
        'bank_cell_outward_acoustic_work_J': outward_energy, 'bank_cell_acoustic_loss_J': cell_loss,
        'bank_cell_acoustic_energy_residual_J': e_defect,
        'threshold': None, 'engineering_PASS': False,
        'meaning': 'port flows differ by explicit storage; an identical shared-interface flux still uses equal opposite signs. This is not a calibrated finite-storage thermodynamic valve or FSI.',
        'execution': 'COMPLETED', 'numerical': 'INSUFFICIENT', 'model_applicability': 'CONDITIONAL',
        'experimental_validation': 'NOT_AVAILABLE', 'coupling_closure': False, 'code_sha256': sha(__file__)}
    (OUT / 'handoff_and_bank_storage_replay.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
