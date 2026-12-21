#!/usr/bin/env python3
"""Prepare copied historical cases and analytic fixtures. Never run a solver.

All edits occur below the requested C6 directory. Historical endTime is retained.
The root campaign supervisor owns admission, process launch and accepted-step cap.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import shutil
import sys

import numpy as np

REPO = Path(__file__).resolve().parents[3]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def dump(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def prepare_historical(engine):
    origin = REPO / engine / 'C5_Integrated_Pulsejet/03_gas_exchange/cfd/cases/coarse'
    root = REPO / engine / 'C6_Verification/cases'
    for variant in ['exact_coarse', 'dt_half', 'outer8']:
        target = root / variant
        if target.exists():
            raise RuntimeError(f'Preserved existing case: {target}')
        target.mkdir(parents=True)
        for sub in ['0', 'constant', 'system']:
            shutil.copytree(origin / sub, target / sub)
        for name in ['case_manifest.json', 'initial_profile.json']:
            shutil.copyfile(origin / name, target / name)
        changed = None
        if variant == 'dt_half':
            p = target / 'system/controlDict'
            old = p.read_text()
            assert old.count('deltaT 2e-06;') == 1
            p.write_text(old.replace('deltaT 2e-06;', 'deltaT 1e-06;'))
            changed = {'path': 'system/controlDict', 'change': 'deltaT 2e-6 -> 1e-6 only'}
        if variant == 'outer8':
            p = target / 'system/fvSolution'
            old = p.read_text()
            assert old.count('nOuterCorrectors 4;') == 1
            p.write_text(old.replace('nOuterCorrectors 4;', 'nOuterCorrectors 8;'))
            changed = {'path': 'system/fvSolution', 'change': 'nOuterCorrectors 4 -> 8 only'}
        pairs = []
        for file in sorted(target.rglob('*')):
            if file.is_file():
                rel = file.relative_to(target)
                pairs.append({'path': str(rel), 'source_sha256': sha(origin / rel),
                              'prepared_sha256': sha(file), 'bytes': file.stat().st_size})
        differences = [x['path'] for x in pairs if x['source_sha256'] != x['prepared_sha256']]
        assert differences == ([] if changed is None else [changed['path']])
        dump(target / 'c6_preparation_manifest.json', {
            'origin': str(origin), 'variant': variant, 'changed': changed,
            'original_endTime_s': 0.02, 'scope': 'prepared; no solver launched',
            'pilot': 'supervisor caps at 200 accepted steps or 180 wall seconds; coverage truncation',
            'historical_manifest_is_source_record': True,
            'copied_mesh': 'same bytes; no blockMesh required for this case', 'files': pairs})


def exact_simple_wave(x, t, p0=101325.0, T0=293.15, R=287.05, gamma=1.4,
                      amplitude=1.0, length=1.0):
    """Exact periodic inviscid isentropic simple wave before characteristic crossing."""
    rho0 = p0 / (R * T0)
    c0 = math.sqrt(gamma * R * T0)
    k = 2 * math.pi / length
    xi = np.asarray(x, dtype=float) - c0 * t
    for _ in range(12):
        p = p0 + amplitude * np.cos(k * xi)
        ratio = p / p0
        c = c0 * ratio ** ((gamma - 1) / (2 * gamma))
        u = 2 * (c - c0) / (gamma - 1)
        dpdxi = -amplitude * k * np.sin(k * xi)
        dcdxi = c * (gamma - 1) / (2 * gamma) * dpdxi / p
        speed_derivative = (gamma + 1) / (gamma - 1) * dcdxi
        xi -= (xi + (u + c) * t - x) / (1 + speed_derivative * t)
    p = p0 + amplitude * np.cos(k * xi)
    rho = rho0 * (p / p0) ** (1 / gamma)
    c = c0 * (p / p0) ** ((gamma - 1) / (2 * gamma))
    u = 2 * (c - c0) / (gamma - 1)
    return rho, rho * u, p / (gamma - 1) + 0.5 * rho * u * u


def cell_reference(n, time, kind):
    p0, T0, R, gamma = 101325.0, 293.15, 287.05, 1.4
    rho0 = p0 / (R * T0)
    x = (np.arange(n) + 0.5) / n
    if kind == 'uniform':
        rho = np.full(n, rho0)
        mom = rho * 0.05
        total = np.full(n, p0 / (gamma - 1)) + 0.5 * rho * 0.05 ** 2
    else:
        points, weights = np.polynomial.legendre.leggauss(8)
        xg = x[:, None] + points[None, :] / (2 * n)
        vals = exact_simple_wave(xg, time)
        rho, mom, total = [np.sum(a * weights, axis=1) / 2 for a in vals]
    velocity = mom / rho
    pressure = (gamma - 1) * (total - 0.5 * rho * velocity ** 2)
    temp = pressure / (R * rho)
    return x, pressure, temp, velocity, rho, total


def prepare_fixture(n, kind):
    root = REPO / 'Valveless/C6_Verification/cases' / f'tube_{kind}_n{n}'
    if root.exists():
        raise RuntimeError(f'Preserved existing fixture: {root}')
    cold = module(REPO / 'Valveless/C5_Integrated_Pulsejet/03_gas_exchange/cold_case.py', 'c6_cold_prepare')
    params = {'engines': {'valveless': {'stations_m': [[0, .025], [1, .025]],
               'chamber_center_m': .5, 'annular_inlet_step': False}},
              'environment': {'pressure_Pa': 101325, 'temperature_K': 293.15,
               'R_J_kgK': 287.05, 'gamma': 1.4, 'mu_Pas': 0, 'Pr': .71},
              'pulse': {'amplitude_Pa': 1, 'sigma_m': .05}}
    cold.generate(params, 'valveless', root, 1 / n, 1, 2e-6, .0004)
    mesh = root / 'system/blockMeshDict'
    text = mesh.read_text()
    text = text.replace('inlet { type patch;',
        'inlet { type cyclic; neighbourPatch outlet; transform translational; separationVector (1 0 0);')
    text = text.replace('outlet { type patch;',
        'outlet { type cyclic; neighbourPatch inlet; transform translational; separationVector (-1 0 0);')
    mesh.write_text(text)
    x, p, T, U, rho, total = cell_reference(n, 0, kind)
    wedge = 'wedgeLow {type wedge;}\nwedgeHigh {type wedge;}\naxis {type empty;}'
    cyclic = 'inlet {type cyclic;}\noutlet {type cyclic;}\n'
    def scalar(values):
        return 'nonuniform List<scalar>\n%d\n(\n%s\n)' % (n, '\n'.join(format(z, '.17g') for z in values))
    cold.field(root / '0', 'p', '[1 -1 -2 0 0 0 0]', scalar(p),
               cyclic + 'wall {type zeroGradient;}\n' + wedge)
    cold.field(root / '0', 'T', '[0 0 0 1 0 0 0]', scalar(T),
               cyclic + 'wall {type zeroGradient;}\n' + wedge)
    uv = 'nonuniform List<vector>\n%d\n(\n%s\n)' % (n, '\n'.join(f'({z:.17g} 0 0)' for z in U))
    cold.field(root / '0', 'U', '[0 1 -1 0 0 0 0]', uv,
               cyclic + 'wall {type slip;}\n' + wedge, 'volVectorField')
    control = root / 'system/controlDict'
    text = control.read_text().replace('writeControl runTime;writeInterval 0.00005;',
         'writeControl timeStep;writeInterval 1;').replace('writePrecision 12;', 'writePrecision 17;')
    control.write_text(text)
    fmanifest = {
        'kind': kind, 'case': str(root), 'n': n, 'length_m': 1, 'diameter_m': .05,
        'dt_s': 2e-6, 'endTime_s': .0004, 'accepted_steps': 200,
        'reference': '8-point Gauss conservative cell averages, primitive reconstruction uses average conservative state',
        'uniform_U_m_s': .05 if kind == 'uniform' else None,
        'amplitude_Pa': 1 if kind == 'simplewave' else 0,
        'EOS': 'perfectGas, p=rho*R*T', 'viscosity_Pas': 0,
        'boundary': 'cyclic x ends, rigid slip adiabatic wedge wall; fixed mesh',
        'initialization': 'no imposed continuing forcing; exact simple-wave characteristic solution for simplewave',
        'scope': 'analytic fixed-CV verification fixture, no actual engine or experimental validation',
        'files': {str(p.relative_to(root)): sha(p) for p in root.rglob('*') if p.is_file()},
        'commands': [['blockMesh', '-case', str(root)], ['checkMesh', '-case', str(root), '-allGeometry', '-allTopology'],
                     ['rhoPimpleFoam', '-case', str(root)]]}
    dump(root / 'fixture_manifest.json', fmanifest)
    references = root.parent.parent / 'raw/analytic_reference'
    references.mkdir(parents=True, exist_ok=True)
    for t in [0, .0002, .0004]:
        a = cell_reference(n, t, kind)
        np.savetxt(references / f'{kind}_n{n}_t{t:.8f}.csv', np.column_stack(a), delimiter=',',
                   header='x_m,p_Pa,T_K,Ux_m_s,rho_kg_m3,total_energy_density_J_m3', comments='')
    return fmanifest


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--historical', choices=['Valveless', 'Valved'])
    p.add_argument('--fixture', choices=['uniform', 'simplewave'])
    p.add_argument('--n', type=int, default=50)
    a = p.parse_args()
    if a.historical:
        prepare_historical(a.historical)
    if a.fixture:
        out = prepare_fixture(a.n, a.fixture)
        print(json.dumps({k: out[k] for k in ['case', 'accepted_steps', 'dt_s']}))
