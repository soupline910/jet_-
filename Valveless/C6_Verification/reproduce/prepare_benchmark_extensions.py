#!/usr/bin/env python3
"""Prepare benchmark refinements/restart branches; no external executable run."""
from pathlib import Path
import copy
import datetime
import hashlib
import json
import shutil

from prepare_cases import REPO, prepare_fixture, sha, dump


def copied(name, dt=None, end=None):
    parent = REPO / 'Valveless/C6_Verification/cases/tube_simplewave_n100'
    target = parent.with_name(name)
    if target.exists():
        raise RuntimeError(f'Existing case preserved: {target}')
    target.mkdir()
    for sub in ['0', 'constant', 'system']:
        shutil.copytree(parent / sub, target / sub)
    text = (target / 'system/controlDict').read_text()
    if dt is not None:
        assert 'deltaT 2e-06;' in text
        text = text.replace('deltaT 2e-06;', f'deltaT {dt:.12g};')
    if end is not None:
        assert 'endTime 0.0004;' in text
        text = text.replace('endTime 0.0004;', f'endTime {end:.12g};')
    (target / 'system/controlDict').write_text(text)
    fixture = json.loads((parent / 'fixture_manifest.json').read_text())
    fixture.update(case=str(target), dt_s=dt if dt is not None else 2e-6,
                   endTime_s=end if end is not None else .0004)
    fixture['accepted_steps'] = round(fixture['endTime_s'] / fixture['dt_s'])
    fixture['parent_case'] = str(parent)
    fixture['new_case_files'] = {str(p.relative_to(target)): sha(p) for p in target.rglob('*') if p.is_file()}
    fixture['files'] = fixture.pop('new_case_files')
    fixture['commands'] = [['rhoPimpleFoam', '-case', str(target)]]
    if 'restart' in name:
        fixture['restart_plan'] = {
            'segment1_steps': 100, 'segment2_steps': 100,
            'segment1_endTime_s': .0002, 'segment2_endTime_s': .0004,
            'before_segment2_dictionary_changes': {'startFrom': 'latestTime', 'endTime': .0004},
            'preserve_checkpoint_tree_including_old_fields_and_uniform_time': True,
            'do_not_compare_duplicate_boundary_sample_twice': True,
            'equivalent_continuous_case': str(parent),
            'state_proof': 'list and hash actual written oldTime fields; compare p,T,U,rho,phi plus source energy/mass sums',
            'long_run_claim': 'blocked until comparison passes; no assertion that unsaved h/T old states exist'}
    dump(target / 'fixture_manifest.json', fixture)
    return target


def main():
    contract = {
        'declared_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'scope': 'native v1912 periodic simplewave numerical verification only',
        'spatial_levels': [50, 100, 200], 'common_dt_s': 2e-6, 'common_end_s': .0004,
        'time_levels_s': [2e-6, 1e-6], 'time_refinement_cells': 100,
        'waveform_gate': 'max-time p/U L2 against exact conservative cell averages <=1%; no fit or phase shift',
        'G_gate': 'source matched periodic BDF aggregate / analytic nonzero initial Ea <=1%',
        'mass_gate': 'source matched periodic BDF aggregate / analytic initial perturbation L1 <=0.5%',
        'restart': {
            'continuous_steps': 200, 'split_steps': [100, 100], 'same_dt_s': 2e-6,
            'physics_scales': {'p_Pa': 1., 'U_m_s': '1/(rho0*c0)', 'rho_kg_m3': '1/c0^2',
                              'T_K': 'T0*(gamma-1)/(gamma*p0)'},
            'max_normalized_primitive_difference': 1e-6,
            'absolute_floors': {'p_Pa': 1e-9, 'U_m_s': 1e-12, 'rho_kg_m3': 1e-12, 'T_K': 1e-9},
            'budget_difference_relative_initial_Ea': .01,
            'judgment': 'every declared field/budget must pass; actual oldTime evidence required; fail blocks checkpoint continuation claim'},
        'GCI': 'eligibility separately assessed, not automatic from three levels; 0.4ms is not modal record',
        'source_energy': 'viscous work absent from EEqn; inviscid periodic fixture has no external work/heat',
        'original_failure_variants': 'these are verification fixtures and do not consume/change the <=2 original engine retry definitions'}
    out = REPO / 'Valveless/C6_Verification/qoi_contracts/native_refinement_restart_v1.json'
    dump(out, contract)
    prepare_fixture(200, 'simplewave')
    cases = [copied('tube_simplewave_n100_half_dt', dt=1e-6),
             copied('tube_simplewave_n100_restart', end=.0002)]
    print(json.dumps({'contract': str(out), 'cases': [str(p) for p in cases]}))


if __name__ == '__main__':
    main()
