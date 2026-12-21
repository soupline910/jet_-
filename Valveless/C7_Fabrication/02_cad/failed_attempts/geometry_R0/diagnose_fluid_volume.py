"""Queued root-cause diagnostic: fixed versus adaptive B-rep integration."""
from pathlib import Path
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
    result = {'master_sha256': '5adbf2ca6ae907b9981a5b7ec6bb808f1223be3f0bb75e996c4f7e158dfb1447',
              'expected_analytic_fluid_mm3': expected,
              'independent_verifier_expected_mm3': 8034030.7223007,
              'service_quadrature': model['service_analytic_corrections'],
              'integration_hypothesis': 'CadQuery default volume uses non-adaptive OCCT overload; trimmed cylinder intersection may need adaptive integration. No geometry/tolerance gate changed.',
              'shapes': rows, 'elapsed_seconds': time.monotonic() - start}
    out = base / 'failed_attempts/geometry_R0/integration_diagnostic.json'
    out.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
