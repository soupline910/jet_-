#!/usr/bin/env python3
"""Make publication/exportable static plots of executed cold fields and histories."""
from pathlib import Path
import json, math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from foam_ascii import mesh, fields
B = Path(__file__).resolve().parent
def main():
    out = B / "figures"
    out.mkdir(exist_ok=True)
    v = json.loads((B / "results/numerical_validation.json").read_text())
    names = ["coarse", "medium", "fine", "medium_half_dt"]
    colors = ["#9a9a9a", "#4d79a3", "#173e66", "#ca7b2b"]
    fig, ax = plt.subplots(3, 1, figsize=(10, 8), sharex=True, constrained_layout=True)
    for name, color in zip(names, colors):
        h = np.genfromtxt(B / "cfd/cases" / name / "history.csv", delimiter=",", names=True)
        ax[0].plot(h["t_s"] * 1e3, h["pch_mean_gauge_Pa"], label=name, color=color, lw=1.1)
        ax[1].plot(h["t_s"] * 1e3, h["inlet_net_out_kg_s"] * 1e3, color=color, lw=1.1)
        ax[2].plot(h["t_s"] * 1e3, h["outlet_net_out_kg_s"] * 1e3, color=color, lw=1.1)
    source = B.parent / "02_system/results/minimum_change__fixed_open__ambient_mouth_CFD_comparator.csv"
    if source.exists():
        h = np.genfromtxt(source, delimiter=",", names=True)
        for i, field in enumerate(["chamber_volumeavg_p_prime_Pa", "inlet_mouth_mass_prime_kg_s", "tail_mouth_mass_prime_kg_s"]):
            ax[i].plot(h["time_s"] * 1e3, h[field] * (1 if i == 0 else 1e3), "--", color="#a74545", lw=.8, label="matched passive 1D auxiliary" if i == 0 else None)
    for a, label in zip(ax, ["Chamber mean p' [Pa]", "Inlet outward mass [g/s]", "Tail outward mass [g/s]"]):
        a.set_ylabel(label)
        a.axhline(0, color="black", lw=.5)
        a.grid(alpha=.18)
    ax[0].legend(ncol=3, fontsize=8)
    ax[-1].set_xlabel("Time [ms]")
    fig.suptitle(B.parents[1].name + ": passive cold pressure pulse; fixed-open surrogate")
    fig.savefig(out / "cold_pressure_and_signed_flux.png", dpi=180)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 4), constrained_layout=True)
    x = np.arange(4)
    width = .24
    for offset, field, label, color in [
        (-width, "mass_error_relative_gross_throughput", "Mass / gross mass transport", "#4d79a3"),
        (0, "energy_error_relative_gross_total_enthalpy", "Energy / gross enthalpy transport", "#60835f"),
        (width, "gauge_energy_error_relative_initial_linear_acoustic_energy", "Gauge energy / initial acoustic energy", "#ad6654"),
    ]:
        ax.bar(x + offset, [100 * v["cases"][n][field] for n in names], width=width, label=label, color=color)
    ax.set_yscale("log")
    ax.set_ylabel("Absolute ledger residual [% of stated denominator]")
    ax.set_xticks(x, names)
    ax.axhline(1, color="#8c2222", ls="--", lw=.8, label="Independent acoustic-energy gate 1%")
    ax.axhline(5, color="#7b6a48", ls=":", lw=.8, label="B diagnostic 5%")
    ax.legend(fontsize=7, ncol=2)
    ax.grid(axis="y", alpha=.15)
    fig.savefig(out / "conservation_denominators.png", dpi=180)
    plt.close(fig)
    case = B / "cfd/cases/fine"
    m = mesh(case)
    saved = sorted([p for p in case.iterdir() if p.is_dir() and p.name[0].isdigit()], key=lambda p: float(p.name))
    selected = [min(saved, key=lambda p: abs(float(p.name) - t)) for t in [.001, .005, .01]]
    fig, axs = plt.subplots(3, 1, figsize=(10, 5), constrained_layout=True, sharex=True)
    manifest = json.loads((case / "case_manifest.json").read_text())
    p0 = manifest["environment"]["pressure_Pa"]
    radius = np.linalg.norm(m["C"][:, 1:], axis=1)
    for a, path in zip(axs, selected):
        f = fields(case, path.name, m)
        pc = a.scatter(m["C"][:, 0], radius * 1e3, c=f["p"]["internal"] - p0, s=3, cmap="RdBu_r", vmin=-110, vmax=110, linewidths=0)
        a.set_ylabel("r [mm]")
        a.set_title(f"Saved actual fine-grid p' field at {float(path.name)*1e3:g} ms", fontsize=9)
    axs[-1].set_xlabel("Straightened coordinate s [m] — U curvature / reed bank excluded")
    fig.colorbar(pc, ax=axs, label="Static gauge pressure [Pa]", shrink=.9)
    fig.savefig(out / "actual_saved_pressure_fields.png", dpi=180)
    plt.close(fig)
if __name__ == "__main__":
    main()

