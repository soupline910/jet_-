#!/usr/bin/env python3
"""Freeze completed pulse scope from stored evidence; no solver execution."""
from pathlib import Path
import datetime
import hashlib
import importlib.util
import json
import shutil

ROOT = Path(__file__).resolve().parents[3]
NOW = datetime.datetime.now(datetime.timezone.utc).isoformat()


def read(p):
    return json.loads(Path(p).read_text())


def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def dump(p, d):
    Path(p).write_text(json.dumps(d, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


def case_summary(engine):
    base = ROOT / engine / 'C6_Verification'
    rows = []
    prefix = 'VL' if engine == 'Valveless' else 'V'
    for case, suffix in [('exact_coarse', 'EXACT_COARSE'), ('dt_half', 'DT_HALF'), ('outer8', 'OUTER8')]:
        folder = base / 'postprocess' / case
        q = read(folder / 'coarse_raw_replay_summary.json')
        run = read(folder / 'execution_manifest.json')
        prep_path = base / 'cases' / case / 'c6_preparation_manifest.json'
        prep = read(prep_path)
        job_path = ROOT / 'Shared/C6_Verification/resource_pilot/jobs' / f'C6_{prefix}_{suffix}.json'
        job = read(job_path)
        assert run['execution'] == job['execution'] == 'COMPLETED'
        assert job['returncode'] == 0 and abs(float(job['last_logged_time']) - .02) < 1e-12
        assert job['completed_step_log_markers'] == (20000 if case == 'dt_half' else 10000)
        assert job['input_manifest']['sha256'] == sha(prep_path)
        assert q['saved_times'] == 401 and q['window_s'] == [0., .02]
        checked = 0
        changed = []
        for item in prep['files']:
            assert sha(base / 'cases' / case / item['path']) == item['prepared_sha256']
            checked += 1
            if item['source_sha256'] != item['prepared_sha256']:
                changed.append(item['path'])
        assert changed == ([] if case == 'exact_coarse' else ['system/controlDict'] if case == 'dt_half' else ['system/fvSolution'])
        led = folder / 'coarse_raw_archive_hashes.json'
        hashes = read(led)
        assert len(hashes) == q['fields_hashed'] == 2003
        rows.append({'case': case, 'execution': 'COMPLETED', 'numerical': q['source_matched_gate_same_threshold'],
            'numerical_scope': 'same1% saved-endpoint source-h energy gate only; strict ideal serialization assessed separately',
            'model_applicability': 'CONDITIONAL', 'experimental_validation': 'NOT_AVAILABLE',
            'window_s': q['window_s'], 'saved_times': q['saved_times'],
            'historical_formula_residual_relative_initial_Ea': q['historical_G_relative_initial_Ea'],
            'source_h_form_residual_relative_initial_Ea': q['source_EEqn_h_form_G_relative_initial_Ea'],
            'raw_QOI_summary': {'path': str((folder / 'coarse_raw_replay_summary.json').relative_to(ROOT)), 'sha256': sha(folder / 'coarse_raw_replay_summary.json')},
            'execution_receipt': {'path': str(job_path.relative_to(ROOT)), 'sha256': sha(job_path),
                'wall_s': job['wall_s'], 'accepted_steps': job['completed_step_log_markers'],
                'sampled_peak_tree_RSS_bytes': job['process_group_peak_rss_sampled_bytes']},
            'input_manifest_sha256': sha(prep_path), 'actual_input_files_rehashed': checked,
            'source_changed_input_paths': changed, 'raw_field_files': len(hashes),
            'raw_hash_ledger': {'path': str(led.relative_to(ROOT)), 'sha256': sha(led)},
            'raw_hash_assurance': 'primary streaming read hashes; separate independent replay reads original/new raw with independent parser',
            'substep_budget_proven': False, 'continuous_run': True, 'resumed_engine_run': False})
    exact = read(base / 'postprocess/exact_coarse/saved_field_comparison.json')
    assert exact['whole_files_equal'] == exact['field_files_compared'] == 2003
    assert all(v == 0 for v in exact['max_absolute_differences'].values())
    historical = base / 'historical_gates/c5_integrated_gate_results.json'
    original = ROOT / engine / 'C5_Integrated_Pulsejet/08_integration/gate_results.json'
    assert sha(historical) == sha(original)
    result = {'engine': engine, 'baseline_commit': '4074f119b0a5ab248ac49bd7eab3a0234c9f9a41',
        'recorded_utc': NOW, 'execution': 'COMPLETED', 'numerical': 'FAIL',
        'numerical_scope': 'original frozen coarse source-h/historical energy gate FAIL reproduced; each numerical variant is separately scoped',
        'model_applicability': 'CONDITIONAL', 'experimental_validation': 'NOT_AVAILABLE',
        'cases': rows, 'original_gate_preserved_sha256': sha(historical),
        'exact_saved_fields_byte_equal': 2003, 'exact_numeric_region_comparisons': exact['parsed_region_comparisons'],
        'strict_ideal_initialization_status': 'FAIL', 'exact_serialization_readback_status': 'PASS',
        'actual_engine_3D_claim': False, 'hot_autonomy_thrust_life_claim': False,
        'FSI_claim': False, 'long_restart_equivalence_claim': False,
        'independent_evidence_directory': str((base / 'independent_checks').relative_to(ROOT)),
        'root_resource_authority': 'Shared/C6_Verification/resource_pilot/summary.json'}
    dump(base / 'postprocess/C6_case_summary.json', result)
    hypotheses = read(base / 'hypothesis_ledger.json')
    hypotheses['recorded_utc'] = NOW
    for h in hypotheses['hypotheses']:
        if h['id'] == 'H3_TIME_DISCRETIZATION':
            h.update(status='TEMPORAL_SENSITIVITY_SUPPORTED_NOT_UNIQUE_CAUSE',
                baseline_source_h_relative_Ea=rows[0]['source_h_form_residual_relative_initial_Ea'],
                dt_half_source_h_relative_Ea=rows[1]['source_h_form_residual_relative_initial_Ea'],
                dt_half_over_baseline=rows[1]['source_h_form_residual_relative_initial_Ea']/rows[0]['source_h_form_residual_relative_initial_Ea'],
                scope_result='both baseline and dt_half fail unchanged1% gate; output cadence50us retained')
        if h['id'] == 'H4_OUTER_COUPLING':
            h.update(status='OUTER_ITERATION_SENSITIVITY_SUPPORTED_NOT_UNIQUE_CAUSE',
                baseline_source_h_relative_Ea=rows[0]['source_h_form_residual_relative_initial_Ea'],
                outer8_source_h_relative_Ea=rows[2]['source_h_form_residual_relative_initial_Ea'],
                outer8_over_baseline=rows[2]['source_h_form_residual_relative_initial_Ea']/rows[0]['source_h_form_residual_relative_initial_Ea'],
                scoped_energy_gate=rows[2]['numerical'],
                limitation='one-change evidence supports finite outer-coupling contribution; it does not uniquely isolate all splitting/truncation terms, establish every native-stage budget, or validate actual engine physics')
    dump(base / 'hypothesis_ledger.json', hypotheses)
    cost_path = base / 'logs/lightweight_cost_ledger.json'
    cost = read(cost_path)
    for case in ('exact_coarse', 'dt_half', 'outer8'):
        p = base / 'postprocess' / case / 'execution_manifest.json'
        r = read(p)
        item = {'path': str(p.relative_to(ROOT)), 'sha256': sha(p), 'kind': 'postprocessing_only',
            'elapsed_s': r['elapsed_s'], 'process_peak_RSS_KiB': r['process_peak_RSS_KiB'],
            'already_in_initial_aggregate': False}
        cost['rows'] = [v for v in cost['rows'] if v['path'] != item['path']] + [item]
    dump(cost_path, cost)
    return result


def freeze(engine):
    base = ROOT / engine / 'C6_Verification'
    statuses = read(base / 'status_table.json')
    assert not [s for s in statuses if s['execution'] in ('READY', 'RUNNING', 'QUEUED')]
    assert all(s['execution'] == 'COMPLETED' or s['reason'] for s in statuses)
    own = []
    for p in sorted(base.rglob('*')):
        if not p.is_file():
            continue
        rel = p.relative_to(base)
        if rel.parts[0] in ('geometry', 'independent_checks', 'cases', 'checkpoints') or '__pycache__' in rel.parts:
            continue
        if p.name in ('evidence_manifest.json', 'evidence_manifest.json.sha256', 'finalize_evidence.log'):
            continue
        own.append({'path': str(p.relative_to(ROOT)), 'bytes': p.stat().st_size, 'sha256': sha(p)})
    independent = []
    for name in ('exact_execution_replay.json', 'low_order_endpoint_replay.json', 'oneway_storage_replay.json', 'new_cases/dt_half/replay.json', 'new_cases/outer8/replay.json'):
        p = base / 'independent_checks' / name
        if p.exists():
            independent.append({'path': str(p.relative_to(ROOT)), 'sha256': sha(p),
                'scope': 'separate author/parser; each file declares its own mathematical and raw-state coverage'})
    result = {'engine': engine, 'recorded_utc': NOW, 'execution': 'COMPLETED',
        'owner_scope': 'engine C6 except geometry/ and independent_checks/; Shared owned by root',
        'scope': 'initial campaign report complete with scoped numerical FAIL/PASS and blocked physical branches, not engine validation',
        'baseline_commit': '4074f119b0a5ab248ac49bd7eab3a0234c9f9a41',
        'status_table_sha256': sha(base / 'status_table.json'), 'status_nodes': len(statuses),
        'nonterminal_nodes': [], 'owned_evidence_files': own, 'independent_refs': independent,
        'geometry_and_final_independent_hash_authority': 'root final cross-engine preservation/evidence manifest; mutable aggregate reports not duplicated here',
        'raw_fields': 'raw SHA files are included above; new cases are linked in postprocess/C6_case_summary.json; no duplicate raw copies',
        'solver_commands_and_budget': 'reproduce/COMMANDS_KO.md; Shared sequential-job receipts; thermal/matched cost upper bounds booked jointly once',
        'freeze_method': 'all targeted jobs/postprocessing terminal; input bytes rehashed against preparation and supervisor manifest; no stage/commit/push',
        'finalizer_code_sha256': sha(__file__)}
    p = base / 'evidence_manifest.json'
    dump(p, result)
    (base / 'evidence_manifest.json.sha256').write_text(sha(p) + '  evidence_manifest.json\n')
    return {'engine': engine, 'manifest': str(p.relative_to(ROOT)), 'sha256': sha(p), 'owned_evidence_files': len(own), 'status_nodes': len(statuses)}


def main():
    packets = [case_summary(e) for e in ('Valveless', 'Valved')]
    spec = importlib.util.spec_from_file_location('c6_final_reports', Path(__file__).with_name('write_reports.py'))
    reports = importlib.util.module_from_spec(spec); spec.loader.exec_module(reports)
    for engine in ('Valveless', 'Valved'):
        reports.write(engine)
    snapshot_dir = Path(__file__).parent / 'versioned_sources'
    for name in ('native_tube_postprocess.py', 'write_reports.py', 'make_figures.py', 'finalize_evidence.py'):
        p = Path(__file__).with_name(name)
        snapshot = snapshot_dir / (sha(p) + '.py')
        if not snapshot.exists():
            shutil.copyfile(p, snapshot)
    print(json.dumps({'freeze_receipts': [freeze(e) for e in ('Valveless', 'Valved')],
        'energy_results': {p['engine']: [(r['case'], r['source_h_form_residual_relative_initial_Ea'], r['numerical']) for r in p['cases']] for p in packets}}))


if __name__ == '__main__':
    main()
