"""Regenerate C7 nominal CAD from the root-owned frozen master.

Run from repository root; see README.md. Heavy execution uses the root queue.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time
import traceback

import parameters

CAD = Path(__file__).resolve().parent
REPO = CAD.parents[2]


def stamp() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--master', type=Path, required=True)
    parser.add_argument('--expected-sha', required=True)
    parser.add_argument('--out', type=Path, default=CAD)
    parser.add_argument('--features-only', action='store_true', help='Pure parameter/feature contract; no CAD kernel')
    parser.add_argument('--skip-mesh', action='store_true', help='Exact CAD and STEP only')
    args = parser.parse_args()
    start = time.monotonic()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    master = parameters.load_master(args.master, args.expected_sha)
    baseline_path = REPO / master['source']['parameters_path']
    baseline_sha = hashlib.sha256(baseline_path.read_bytes()).hexdigest()
    if baseline_sha != master['source']['parameters_sha256']:
        raise ValueError('Preserved C5 parameter SHA256 differs from master baseline')
    features = parameters.drawing_features(master)
    features['master_sha256'] = args.expected_sha
    for part in features['parts'].values():
        lo, hi = part['analytic_local_bounds_mm']
        origin = part['origin_mm']
        part['analytic_assembly_bounds_mm'] = [[point[j] + origin[j] for j in range(3)] for point in [lo, hi]]
    if args.features_only:
        features['geometry_generation_status'] = 'ANALYTIC_FEATURE_CONTRACT; exact run pending'
        (out / 'drawing_features.json').write_text(json.dumps(features, indent=2) + '\n')
        print('FEATURES_ONLY_PASS', out / 'drawing_features.json', flush=True)
        return
    from geometry import build_geometry
    from export_cad import export_exact, export_visual, sha256, write_json
    try:
        model = build_geometry(master)
        exact = export_exact(master, model, out, args.expected_sha)
        visual = None if args.skip_mesh else export_visual(master, model, out, args.expected_sha)
        audit_path = REPO / 'Valveless/C5_Integrated_Pulsejet/06_geometry/candidate/minimum_change/minimum_change_open_solid_audit.json'
        audit = json.loads(audit_path.read_text())
        old_main = audit['interface']['main_bore']['volume_m3'] * 1e9
        new_main = sum(parameters.analytic_main_gas_volumes(master).values())
        write_json(out / 'baseline_volume_comparison.json', {
            'master_sha256': args.expected_sha, 'preserved_C5_parameters_sha256': baseline_sha,
            'source_audit': str(audit_path.relative_to(REPO)), 'source_audit_sha256': sha256(audit_path),
            'C5_saved_faceted_main_volume_mm3': old_main, 'exact_nominal_main_volume_mm3': new_main,
            'faceted_minus_exact_mm3': old_main - new_main,
            'faceted_minus_exact_relative': old_main / new_main - 1,
            'interpretation': 'Nominal inner diameters/stations preserved. Exact torus/cylinder/cone surfaces replace faceted C5 approximation; volume difference is reported, not hidden.',
        })
        source_files = ['parameters.py', 'geometry.py', 'export_cad.py', 'generate.py',
                        'blender_exports.py', 'glb_reader.py', 'verify_glb.py']
        manifest = {
            'schema': 'c7_cad_generation_manifest_v1', 'created_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
            'master': str(args.master), 'master_sha256': args.expected_sha, 'revision': master['revision'],
            'source_baseline_sha256': baseline_sha,
            'generator_sources': {name: sha256(CAD / name) for name in source_files},
            'python_version': sys.version.split()[0],
            'exact_step_readback_pass': exact['step_readback']['all_pass'],
            'analytic_validation_pass': exact['catalog']['analytic_validation']['all_pass'],
            'visual_payloads_created': visual is not None,
            'elapsed_seconds': time.monotonic() - start,
            'hot_engine_released': False, 'fabrication_process_released': False,
        }
        write_json(out / 'generation_manifest.json', manifest)
        print('C7_CAD_GENERATION_PASS', json.dumps(manifest), flush=True)
    except Exception:
        failed = out / 'failed_attempts' / stamp()
        failed.mkdir(parents=True)
        (failed / 'traceback.txt').write_text(traceback.format_exc())
        for filename in ['part_catalog.json', 'step_readback.json', 'analytic_validation.json', 'exact_vs_faceted.json']:
            path = out / filename
            if path.exists():
                shutil.copy2(path, failed / filename)
        write_json(failed / 'attempt.json', {'master_sha256': args.expected_sha, 'master': str(args.master),
                                           'elapsed_seconds': time.monotonic() - start, 'argv': sys.argv})
        raise


if __name__ == '__main__':
    main()
