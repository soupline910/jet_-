"""Queued root-cause diagnostic: fixed versus adaptive B-rep integration."""
from pathlib import Path
import datetime as dt
import hashlib
import json
import time

from geometry import build_geometry
from parameters import load_master


def main():
    start = time.monotonic()
    base = Path(__file__).resolve().parent
    master = load_master(base.parent / '01_parameters/master.json')
    model = build_geometry(master)
    expected = model['analytic_fluid_volume_mm3']
    rows = {}
    for name, shape in [('fluid', model['fluid']), ('main_bore', model['main_bore']),
                        ('P001', model['world']['P001'])]:
        rows[name] = {'default_volume_mm3': shape.Volume(),
                      'adaptive_volumes_mm3': {str(tol): shape.Volume(tol) for tol in [1e-8, 1e-10, 1e-12, 1e-14]},
                      'valid': shape.isValid(), 'solid_count': len(shape.Solids())}
    rows['fluid']['default_minus_analytic_mm3'] = rows['fluid']['default_volume_mm3'] - expected
    rows['fluid']['adaptive_minus_analytic_mm3'] = {tol: value - expected for tol, value in rows['fluid']['adaptive_volumes_mm3'].items()}
    master_path = base.parent / '01_parameters/master.json'
    reference = json.loads((base.parent / '06_verification/independent_master_results.json').read_text())
    current_sha = hashlib.sha256(master_path.read_bytes()).hexdigest()
    if reference['master_sha256'] != current_sha:
        raise ValueError('Independent reference is not bound to current master')
    result = {'master_sha256': current_sha,
              'expected_analytic_fluid_mm3': expected,
              'independent_verifier_expected_mm3': reference['analytic_reference']['full_cold_fluid_volume_mm3_with_intruding_stub_and_capped_service'],
              'service_quadrature': model['service_analytic_corrections'],
              'integration_hypothesis': 'CadQuery default volume uses non-adaptive OCCT overload; trimmed cylinder intersection may need adaptive integration. No geometry/tolerance gate changed.',
              'shapes': rows, 'elapsed_seconds': time.monotonic() - start}
    out = base / 'diagnostics' / f"integration_{master['revision']}_{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
