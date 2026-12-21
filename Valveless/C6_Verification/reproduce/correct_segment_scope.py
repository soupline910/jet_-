#!/usr/bin/env python3
"""Correct a report identity/window without rerunning or replacing stored QOIs."""
from pathlib import Path
import csv
import datetime
import hashlib
import json
import shutil

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / 'Valveless/C6_Verification'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    native = BASE / 'postprocess/native_tube'
    original = native / 'tube_simplewave_n100_restart_summary.json'
    old = json.loads(original.read_text())
    history = native / 'tube_simplewave_n100_restart_history.csv'
    with history.open() as f:
        rows = list(csv.DictReader(f))
    window = [float(rows[0]['time_s']), float(rows[-1]['time_s'])]
    assert len(rows) == old['saved_times'] == 101
    assert window == [0.0, old['final_time_s']] == [0.0, 0.0002]
    preserved = native / 'diagnostic_history/scope_correction_round1' / original.name
    preserved.parent.mkdir(parents=True, exist_ok=True)
    if not preserved.exists():
        shutil.copyfile(original, preserved)
    assert sha(preserved) == sha(original)
    corrected = dict(old)
    corrected.update(
        result_identity='TUBE_SIMPLEWAVE_N100_SEGMENT1_WAVEFORM',
        analyzed_time_window_s=window, analyzed_duration_s=window[1] - window[0],
        claim_scope='0–0.2 ms SEGMENT1_WAVEFORM and sampled storage only; no restart-equivalence/modal/decay/engine validation',
        correction_of={'path': str(original.relative_to(ROOT)), 'sha256': sha(original)},
        correction_reason='ASTRA-R1-002: original fixed 0.4 ms wording exceeded this101-snapshot segment; all original QOIs/gates preserved',
        history_sha256=sha(history), correction_code_sha256=sha(__file__))
    new = native / 'tube_simplewave_n100_segment1_waveform_summary.json'
    new.write_text(json.dumps(corrected, indent=2, ensure_ascii=False) + '\n')
    record = {
        'finding_id': 'ASTRA-R1-002', 'disposition': 'CORRECTED_NO_SOLVER_RERUN',
        'recorded_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'original_preserved': {'path': str(original.relative_to(ROOT)), 'sha256': sha(original)},
        'history_preserved': {'path': str(history.relative_to(ROOT)), 'sha256': sha(history)},
        'correction': {'path': str(new.relative_to(ROOT)), 'sha256': sha(new)},
        'separate_restart_equivalence': {
            'path': str((native / 'restart_comparison.json').relative_to(ROOT)),
            'sha256': sha(native / 'restart_comparison.json'), 'numerical': 'FAIL'},
        'method': 'existing summary QOIs retained; identity/time coverage corrected from existing101-row history; postprocessor now derives scope from actual first/last time',
        'changed_source_sha256': {name: sha(BASE / 'reproduce' / name) for name in ('correct_segment_scope.py', 'native_tube_postprocess.py', 'write_reports.py')},
        'rerun_command': 'python Valveless/C6_Verification/reproduce/correct_segment_scope.py && python Valveless/C6_Verification/reproduce/write_reports.py'}
    (BASE / 'logs/astra_r1_002_disposition.json').write_text(json.dumps(record, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps(record, ensure_ascii=False))


if __name__ == '__main__':
    main()
