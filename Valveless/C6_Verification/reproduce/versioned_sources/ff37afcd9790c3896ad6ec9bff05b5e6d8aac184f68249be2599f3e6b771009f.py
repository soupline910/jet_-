#!/usr/bin/env python3
"""Standalone scientific figures from persisted C6 data, no solver execution."""
from pathlib import Path
import hashlib
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter
import numpy as np

REPO = Path(__file__).resolve().parents[3]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    folder = REPO / 'Valveless/C6_Verification/postprocess/native_tube'
    sources = [folder / f'tube_simplewave_n{n}_summary.json' for n in [50, 100, 200]]
    data = [json.loads(p.read_text()) for p in sources]
    halfp = folder / 'tube_simplewave_n100_half_dt_summary.json'
    half = json.loads(halfp.read_text()); sources.append(halfp)
    figures = REPO / 'Valveless/C6_Verification/postprocess/figures'
    figures.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.7), constrained_layout=True)
    n = [50, 100, 200]
    for key, label, marker in [('maximum_p_relative_L2', 'Pressure waveform', 'o'),
                               ('maximum_U_relative_L2', 'Velocity waveform', 's')]:
        axes[0].loglog(n, [100 * x[key] for x in data], marker=marker, label=label)
    axes[0].set(xlabel='Axial cells N (h = 1 m / N)', ylabel='Maximum relative L2 error [%]',
                title='Direct analytic waveform error')
    axes[0].set_xticks(n, [str(v) for v in n]); axes[0].grid(alpha=.25)
    axes[0].xaxis.set_minor_formatter(NullFormatter())
    axes[0].legend()
    axes[1].plot(n, [100 * x['G_BDF_storage_relative_initial_Ea'] for x in data], 'o-', label='dt = 2 microseconds')
    axes[1].plot([100], [100 * half['G_BDF_storage_relative_initial_Ea']], 'D', label='N100, dt = 1 microsecond')
    axes[1].axhline(1, color='firebrick', ls='--', label='Declared 1% gate')
    axes[1].set(xlabel='Axial cells N', ylabel='BDF storage residual / initial Ea [%]',
                title='Source h-form energy: no GCI claim', ylim=(0, 1.1))
    axes[1].set_xticks(n); axes[1].grid(alpha=.25); axes[1].legend(fontsize=8)
    fig.suptitle('Computed analytic-tube fixture: L=1 m, A=1 Pa, 0-0.4 ms; fixed mesh')
    for ext in ['png', 'svg']:
        fig.savefig(figures / ('native_refinement.' + ext), dpi=180)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.7), constrained_layout=True)
    cold_sources = []
    for axis, engine in zip(axes, ['Valveless', 'Valved']):
        p = REPO / engine / 'C6_Verification/postprocess/coarse_raw_replay.csv'
        cold_sources.append(p)
        d = np.genfromtxt(p, delimiter=',', names=True)
        for field, label in [('G_E_minus_h0M_ambient_J', 'Ambient G = E-h0 M + constant'),
                              ('Ea_quadratic_J', 'Positive quadratic Ea'),
                              ('G_minus_T0_rho_sprime_J', 'G - T0 integral(rho s-prime)')]:
            axis.plot(1000 * d['time_s'], 1e6 * d[field], label=label,
                      linestyle='--' if field == 'G_minus_T0_rho_sprime_J' else '-',
                      linewidth=1.2 if field == 'G_minus_T0_rho_sprime_J' else 1.8)
        axis.set(xlabel='Saved time [ms]', ylabel='Energy [microjoules]', title=engine + ' coarse cold surrogate')
        axis.grid(alpha=.25)
    axes[0].legend(fontsize=8)
    fig.suptitle('Computed minimum_change cold wedge: ambient G and acoustic norm, 0-20 ms')
    for ext in ['png', 'svg']:
        fig.savefig(figures / ('G_vs_Ea_cold_surrogates.' + ext), dpi=180)
    plt.close(fig)
    retry_sources = []
    retry_packets = []
    for engine in ['Valveless', 'Valved']:
        path = REPO / engine / 'C6_Verification/postprocess/retry_finite_window_comparison.json'
        if path.exists():
            packet = json.loads(path.read_text())
            if len(packet['results']) == 3:
                retry_sources.append(path)
                retry_packets.append((engine, packet))
    if len(retry_packets) == 2:
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.7), constrained_layout=True)
        for axis, (engine, packet) in zip(axes, retry_packets):
            values = [100 * r['source_h_energy_relative_initial_Ea'] for r in packet['results']]
            axis.bar([r['case'] for r in packet['results']], values,
                     color=['#52667a', '#b1743e', '#387969'])
            for i, value in enumerate(values):
                axis.text(i, value * 1.14, f'{value:.4g}%', ha='center', fontsize=9)
            axis.axhline(1, color='firebrick', ls='--', label='Unchanged 1% gate')
            axis.set(yscale='log', ylabel='Source h-form residual / initial Ea [%]',
                     title=engine + ': saved-endpoint energy only', ylim=(min(values) / 2, max(values) * 2))
            axis.grid(axis='y', alpha=.25); axis.legend(fontsize=8)
        fig.suptitle('Computed minimum_change fixed cold wedge, 0-20 ms; original FAIL preserved')
        for ext in ['png', 'svg']:
            fig.savefig(figures / ('retry_energy_sensitivity.' + ext), dpi=180)
        plt.close(fig)
    manifest = {'figures_are': 'calculated from raw-replay/analytic native output, not explanatory geometry drawings',
        'sources_sha256': {str(p.relative_to(REPO)): sha(p) for p in sources + cold_sources + retry_sources},
        'outputs_sha256': {p.name: sha(p) for p in figures.glob('*') if p.is_file() and p.name != 'figure_manifest.json'},
        'scope': 'native0.4ms mathematical test and historical20ms cold surrogate; units/time/candidate in figure',
        'code_sha256': sha(__file__)}
    (figures / 'figure_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'outputs': list(manifest['outputs_sha256'])}))


if __name__ == '__main__':
    main()
