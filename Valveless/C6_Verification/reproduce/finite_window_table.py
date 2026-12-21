#!/usr/bin/env python3
"""Contract-consistent complex projection, with separate one-sided amplitude.

Older C6 primary tables used 2*C for their real/imag columns. Preserve them and
write a new explicit table; their phase, RMS and relative changes are unaffected.
"""
from pathlib import Path
import csv
import hashlib
import json
import math

import numpy as np

REPO = Path(__file__).resolve().parents[3]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    for engine in ['Valveless', 'Valved']:
        folder = REPO / engine / 'C6_Verification/postprocess'
        outputs = []
        for source in sorted(folder.rglob('coarse_raw_replay.csv')):
            d = np.genfromtxt(source, delimiter=',', names=True)
            if not len(d) or abs(float(d['time_s'][-1]) - .02) > 1e-12:
                continue
            rows = []
            for end in [.01, .015, .02]:
                keep = d['time_s'] <= end + 1e-13
                t, p = d['time_s'][keep], d['pch_gauge_Pa'][keep]
                c = np.trapezoid(p * np.exp(-2j * math.pi * 100 * t), t) / end
                rows.append({'window_end_s': end, 'pressure_RMS_Pa': math.sqrt(float(np.trapezoid(p * p, t) / end)),
                    'complex_projection_C_real_Pa': float(c.real), 'complex_projection_C_imag_Pa': float(c.imag),
                    'one_sided_projected_amplitude_2absC_Pa': float(2 * abs(c)),
                    'projection_phase_deg': float(np.angle(c, deg=True)), 'record_resolution_Hz': 1 / end,
                    'claim': 'finite-window metric; no free phase/amplitude fit or mode/decay claim'})
            target = source.with_name('finite_window_contract_consistent_v2.csv')
            with target.open('w', newline='') as f:
                w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
            outputs.append({'source': str(source.relative_to(REPO)), 'source_sha256': sha(source),
                'output': str(target.relative_to(REPO)), 'output_sha256': sha(target)})
        result = {'definition': 'C=integral(pprime*exp(-i*2*pi*100*t))dt/window; one-sided projected amplitude=2*abs(C)',
            'previous_v1': 'existing C6 finite_window_diagnostics real/imag columns before this correction were2*C; preserved byte-unchanged. Phase/RMS and relative amplitude/phase changes unaffected.',
            'threshold_change': False, 'numerical_engineering_PASS': False,
            'code_sha256': sha(__file__), 'outputs': outputs}
        (folder / 'finite_window_normalization_audit.json').write_text(json.dumps(result, indent=2) + '\n')
        print(engine, len(outputs))


if __name__ == '__main__':
    main()
