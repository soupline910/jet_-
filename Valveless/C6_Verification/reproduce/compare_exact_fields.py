#!/usr/bin/env python3
"""Compare newly rerun exact cold case to preserved historical parsed fields."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import re

import numpy as np

REPO = Path(__file__).resolve().parents[3]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--engine', choices=['Valveless', 'Valved'], required=True)
    a = ap.parse_args()
    base = REPO / a.engine / 'C5_Integrated_Pulsejet'
    s = importlib.util.spec_from_file_location('c6_compare_parser', base / '03_gas_exchange/foam_ascii.py')
    parser = importlib.util.module_from_spec(s); s.loader.exec_module(parser)
    old = base / '03_gas_exchange/cfd/cases/coarse'
    new = REPO / a.engine / 'C6_Verification/cases/exact_coarse'
    mesh = parser.mesh(old)
    times_old = {float(p.name): p.name for p in old.iterdir() if p.is_dir() and re.fullmatch(parser.NUM, p.name)}
    times_new = {float(p.name): p.name for p in new.iterdir() if p.is_dir() and re.fullmatch(parser.NUM, p.name)}
    missing = sorted(set(times_old) - set(times_new))
    maxima = {k: 0. for k in ['pprime', 'Tprime', 'rho', 'U', 'phi']}
    failures = []
    raw_files = []
    region_comparisons = 0
    for t in sorted(set(times_old) & set(times_new)):
        fo = parser.fields(old, times_old[t], mesh)
        fn = parser.fields(new, times_new[t], mesh)
        for key in ['p', 'T', 'rho', 'U', 'phi']:
            if key not in fo or key not in fn:
                assert (key in fo) == (key in fn), (t, key)
                continue
            for region in ['internal', 'inlet', 'outlet']:
                x = fo[key][region]
                y = fn[key][region]
                if x is None or y is None:
                    assert x is None and y is None
                    continue
                label = {'p': 'pprime', 'T': 'Tprime'}.get(key, key)
                if key == 'p':
                    x, y = x - 101325, y - 101325
                if key == 'T':
                    x, y = x - 293.15, y - 293.15
                diff = np.abs(y - x)
                maxima[label] = max(maxima[label], float(diff.max(initial=0.)))
                count = int(np.count_nonzero(diff > np.maximum(1e-8 * abs(x), 1e-9)))
                region_comparisons += 1
                if count:
                    failures.append({'time_s': t, 'field': key, 'region': region, 'failed_values': count})
            po, pn = old / times_old[t] / key, new / times_new[t] / key
            bo, bn = po.read_bytes(), pn.read_bytes()
            # Header location/source-path differences do not change numeric data.
            payload_o = bo[bo.index(b'dimensions'):]
            payload_n = bn[bn.index(b'dimensions'):]
            raw_files.append({'time_s': t, 'field': key, 'old_sha256': hashlib.sha256(bo).hexdigest(),
                'new_sha256': hashlib.sha256(bn).hexdigest(), 'whole_file_equal': bo == bn,
                'after_dimensions_payload_equal': payload_o == payload_n})
    out = REPO / a.engine / 'C6_Verification/postprocess/exact_coarse'
    out.mkdir(parents=True, exist_ok=True)
    result = {'historical_case': str(old), 'new_case': str(new), 'saved_old_times': len(times_old),
        'saved_new_times': len(times_new), 'missing_times_s': missing,
        'parsed_region_comparisons': region_comparisons, 'max_absolute_differences': maxima,
        'failed_regions': failures, 'field_files_compared': len(raw_files),
        'whole_files_equal': sum(r['whole_file_equal'] for r in raw_files),
        'numeric_payloads_equal': sum(r['after_dimensions_payload_equal'] for r in raw_files),
        'threshold': 'per component max(1e-8*abs(historical perturbation for p/T or raw value for other fields),SI1e-9)',
        'implementation_independence': 'primary producer parser reused; separate V&V required',
        'execution': 'COMPLETED' if not missing else 'FAILED',
        'numerical': 'PASS' if not missing and not failures else 'FAIL',
        'model_applicability': 'APPLICABLE', 'experimental_validation': 'NOT_APPLICABLE',
        'code_sha256': sha(__file__), 'scope': 'exact saved-field reproduction only; not energy/physical validation'}
    (out / 'saved_field_comparison.json').write_text(json.dumps(result, indent=2) + '\n')
    (out / 'saved_field_comparison_hashes.json').write_text(json.dumps(raw_files, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
