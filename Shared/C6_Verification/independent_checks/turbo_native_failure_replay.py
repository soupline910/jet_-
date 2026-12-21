#!/usr/bin/env python3
"""Read-only independent negative-T reproduction identity and saved-state audit."""
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess

import numpy as np

import raw_field_replay as foam

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT = REPO / 'Turbojet/C6_Verification/independent_checks'
SOURCE = REPO / 'Turbojet/C5_Integrated_Core/04_diffuser/cfd/cases/baseline/100x10'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Recorded:
    def __init__(self):
        self.files = {}

    def read(self, path):
        data = path.read_bytes()
        self.files[str(path.relative_to(REPO))] = {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
        return data


def main():
    assert sha(HERE / 'TURBO_FAILURE_CONTRACT.json') == (HERE / 'TURBO_FAILURE_CONTRACT.sha256').read_text().split()[0]
    foam.parser_selfcheck()
    evidence = Recorded()
    original = json.loads(evidence.read(REPO / 'Shared/ReviewData/Turbojet/manifest.json'))['files']
    sources = sorted([*SOURCE.joinpath('0').rglob('*'), *SOURCE.joinpath('constant').rglob('*'),
                      *SOURCE.joinpath('system').rglob('*'), SOURCE / 'case_metadata.json'])
    sources = [p for p in sources if p.is_file()]
    source_checks = []
    for path in sources:
        data = evidence.read(path); rel = str(path.relative_to(REPO)); expected = original.get(rel)
        h = hashlib.sha256(data).hexdigest()
        if expected:
            match = h == expected['sha256'] and len(data) == expected['bytes']
            source_checks.append({'path': rel, 'source_reference': 'original_raw_manifest', 'reference_sha256': expected['sha256'],
                                  'original_manifest_match': bool(match), 'identity_match': bool(match)})
        else:
            # Raw archives omit files already tracked in Git; never call an
            # absent manifest entry a data mismatch or accept it unchecked.
            baseline = subprocess.run(['git', 'show', '4074f119b0a5ab248ac49bd7eab3a0234c9f9a41:' + rel], cwd=REPO, capture_output=True, check=True).stdout
            expected_hash = hashlib.sha256(baseline).hexdigest()
            source_checks.append({'path': rel, 'source_reference': 'baseline_git_tracked_bytes', 'reference_sha256': expected_hash,
                                  'original_manifest_match': 'NOT_LISTED_TRACKED_FILE', 'identity_match': bool(h == expected_hash)})
    cases = []
    for case_id, job_id, changed in [('C6_T_NEGT_EXACT', 'C6_T_NEGT_EXACT_RUN1', None),
                                     ('C6_T_NEGT_DT_HALF', 'C6_T_NEGT_DT_HALF', 'system/controlDict'),
                                     ('C6_T_NEGT_OUTER4', 'C6_T_NEGT_OUTER4', 'system/fvSolution')]:
        case = REPO / 'Turbojet/C6_Verification/cases' / case_id
        checks = []
        for source in sources:
            rel = source.relative_to(SOURCE); old = evidence.read(source); new = evidence.read(case / rel)
            correct = old == new
            if str(rel) == changed:
                key = 'deltaT' if changed.endswith('controlDict') else 'nOuterCorrectors'
                pattern = rb'(\b' + key.encode() + rb'\s+)([^;]+)(;)'
                a, b = re.search(pattern, old), re.search(pattern, new)
                expected = float(a[2]) * (.5 if key == 'deltaT' else 2)
                correct = float(b[2]) == expected and re.sub(pattern, rb'\1VALUE\3', old) == re.sub(pattern, rb'\1VALUE\3', new)
            checks.append({'path': str(rel), 'same_bytes': old == new, 'expected_single_change_or_identity': bool(correct)})
        mesh = foam.mesh(case, evidence)
        field_rows = []; missing_initial = []
        times = []
        for folder in case.iterdir():
            if folder.is_dir():
                try: times.append((float(folder.name), folder))
                except ValueError: pass
        for t, folder in sorted(times):
            row = {'time_s': t, 'folder': folder.name, 'fields': {}}
            for name in ['p', 'T', 'rho', 'U']:
                path = folder / name
                if not path.exists():
                    assert t == 0 and name == 'rho'
                    missing_initial.append(name); continue
                values, boundary = foam.field(path, mesh['ncell'], mesh['patches'], name, evidence)
                finite = bool(np.all(np.isfinite(values)))
                explicit = [v for v in boundary.values() if v is not None and v.size]
                bfinite = all(np.all(np.isfinite(v)) for v in explicit)
                positive = name == 'U' or bool(np.all(values > 0))
                bpositive = name == 'U' or all(np.all(v > 0) for v in explicit)
                row['fields'][name] = {'internal_minimum': float(np.min(values)), 'internal_maximum': float(np.max(values)),
                                      'internal_finite': finite, 'internal_positive_if_scalar': positive,
                                      'explicit_boundary_finite': bool(bfinite), 'explicit_boundary_positive_if_scalar': bool(bpositive),
                                      'patch_values_not_saved': [k for k, v in boundary.items() if v is None]}
            field_rows.append(row)
        jobpath = REPO / 'Shared/C6_Verification/resource_pilot/jobs' / (job_id + '.json')
        job = json.loads(evidence.read(jobpath)); logpath = REPO / job['log']; log = evidence.read(logpath).decode()
        markers = re.findall(r'^Time =\s*(\S+)', log, re.M)
        fatal = re.findall(r'Negative initial temperature T0:\s*([-+0-9.eE]+)', log)
        control = (case / 'system/controlDict').read_text(); solution = (case / 'system/fvSolution').read_text()
        end = float(re.search(r'\bendTime\s+([^;]+)', control)[1])
        physical = all(all(v[k] for k in ['internal_finite', 'internal_positive_if_scalar', 'explicit_boundary_finite', 'explicit_boundary_positive_if_scalar']) for row in field_rows for v in row['fields'].values())
        identity = all(r['expected_single_change_or_identity'] for r in checks) and all(r['identity_match'] for r in source_checks)
        failed = job['returncode'] != 0 and fatal and float(fatal[0]) < 0 and float(markers[-1]) < end
        cases.append({'case_id': case_id, 'four_statuses': {'execution': 'FAILED' if failed else job['execution'], 'numerical': 'FAIL',
                                                         'model_applicability': 'CONDITIONAL', 'experimental_validation': 'NOT_AVAILABLE'},
                      'source_identity_status': 'PASS' if identity else 'FAIL', 'input_checks': checks,
                      'effective_deltaT_s': float(re.search(r'\bdeltaT\s+([^;]+)', control)[1]),
                      'effective_nOuterCorrectors': int(re.search(r'\bnOuterCorrectors\s+(\d+)', solution)[1]),
                      'minimum_cell_volume_m3': float(mesh['V'].min()), 'nCells': mesh['ncell'],
                      'previous_saved_fields_physical': physical, 'missing_initial_saved_fields': missing_initial,
                      'saved_states': field_rows, 'planned_endTime_s': end, 'last_log_time_s': float(markers[-1]),
                      'last_saved_time_s': max(t for t, _ in times), 'negative_iteration_T0_K': [float(v) for v in fatal],
                      'completed_step_log_markers': log.count('ExecutionTime ='), 'native_returncode': job['returncode'],
                      'raw_log_matches_recorded_sha256': sha(logpath) == job['log_sha256'],
                      'execution_record': str(jobpath.relative_to(REPO)), 'log': str(logpath.relative_to(REPO)),
                      'failure_inference': 'Negative thermo-iteration initial guess occurs in an unsaved aborting step. Prior saved physical fields do not establish that step full-state field or unique root cause.'})
    result = {'schema': 'C6-independent-turbo-native-failure-v1', 'utc': datetime.now(timezone.utc).isoformat(),
              'four_statuses': {'execution': 'COMPLETED', 'numerical': 'FAIL', 'model_applicability': 'CONDITIONAL', 'experimental_validation': 'NOT_AVAILABLE'},
              'source_input_manifest_checks': source_checks, 'cases': cases,
              'all_scoped_identity_and_log_checks_pass': all(c['source_identity_status'] == 'PASS' and c['raw_log_matches_recorded_sha256'] for c in cases),
              'provenance': [{'path': p, **d} for p, d in sorted(evidence.files.items())],
              'contract_sha256': sha(HERE / 'TURBO_FAILURE_CONTRACT.json'), 'code_sha256': sha(Path(__file__)),
              'independent_parser_sha256': sha(HERE / 'raw_field_replay.py'),
              'provenance_correction': 'Initial v1 diagnostic treated13 tracked files absent from raw manifest as FAIL. Their actual bytes and all21 C6 inputs matched source; current checker verifies those13 against baseline git bytes. Prior diagnostic and exact checker source preserved separately. No physical acceptance threshold changed.',
              'limits': ['Three selected baseline100x10 stationary cold-wedge executions only; no actual rotor or full-engine validation.',
                         'Failure reproduction arithmetic/identity PASS does not make native numerical solution PASS.',
                         'Positive previous saved outputs and negative unsaved thermo iteration are distinct; spatial first-invalid field and unique cause are not available.']}
    (OUT / 'negative_temperature_replay.json').write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'cases': [{k: c[k] for k in ['case_id', 'source_identity_status', 'previous_saved_fields_physical', 'negative_iteration_T0_K', 'last_log_time_s', 'four_statuses']} for c in cases]}))


if __name__ == '__main__':
    main()
