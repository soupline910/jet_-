#!/usr/bin/env python3
"""Render archived C10-E data only; no solver or network calls."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "figures"
COLORS = ["#196C94", "#BA5826", "#397B58"]
LABELS = {"pure_propane_reference": "Pure propane reference",
          "vapor_80_20_reference": "80/20 mol% propane/n-butane reference"}


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=180, facecolor="white")
    fig.savefig(OUT / f"{name}.svg", facecolor="white", metadata={"Date": None})
    plt.close(fig)


def main():
    summary = json.loads((HERE / "results/summary.json").read_text())
    stage = HERE / "raw" / summary["selected_stage"]
    assert summary["HP_states"] == 24 and summary["variant_states"] == 72
    OUT.mkdir(exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titleweight": "bold", "svg.hashsalt": "C10-E-R2"})
    rows = summary["temperature_energy_tradeoff"]
    fig, axes = plt.subplots(1, 3, figsize=(12.4, 4.5), layout="constrained")
    settings = [
        ("sensible_gain_percent_LHV", "Sensible gain / LHV", "Percent of LHV (%)", (0, 1.5)),
        ("G_ratio_same_p0_area", "Ideal sonic mass-flux index", "Ratio to 293.15 K", (0.65, 1.025)),
        ("LHV_plus_sensible_power_ratio_same_p0_area", "LHV + sensible power index", "Ratio to 293.15 K", (0.65, 1.025)),
    ]
    for ax, (key, title, ylabel, limits) in zip(axes, settings):
        for i, fuel in enumerate(LABELS):
            selected = [r for r in rows if r["fuel_id"] == fuel]
            ax.plot([r["fuel_T_K"] for r in selected], [r[key] for r in selected],
                    marker="o" if i == 0 else "s", ms=5, color=COLORS[i],
                    linestyle="-" if i == 0 else "--", label=LABELS[fuel])
        ax.set(title=title, xlabel="Fuel / reservoir temperature (K)", ylabel=ylabel, ylim=limits)
        ax.set_xticks([293.15, 373.15, 473.15, 573.15], ["293", "373", "473", "573"])
        ax.grid(axis="y", alpha=0.2)
    axes[0].legend(loc="upper left", fontsize=8, frameon=False)
    fig.suptitle("Fuel preheat comparison at fixed ideal-meter pressure and area", fontsize=13)
    fig.supxlabel("p0 = 300 kPa absolute; frozen ideal gas; no Cd, line loss, phase or engine-flow prediction", fontsize=9)
    save(fig, "fuel_preheat_tradeoff")

    rows = read_csv(stage / "thermo_summary.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.7), sharey=True, layout="constrained")
    for ax, (fuel, title) in zip(axes, LABELS.items()):
        for i, phi in enumerate([0.8, 1.0, 1.2]):
            selected = [r for r in rows if r["fuel_id"] == fuel and float(r["phi"]) == phi]
            T = [float(r["fuel_T_K"]) for r in selected]
            ax.plot(T, [float(r["HP_T_K"]) for r in selected], color=COLORS[i],
                    marker="o", label=f"HP equilibrium, phi={phi:g}")
            if phi <= 1:
                ax.plot(T, [float(r["fixed_product_T_K"]) for r in selected],
                        color=COLORS[i], linestyle="--", marker="s", ms=4,
                        label=f"Fixed products, phi={phi:g}")
        ax.set(title=title, xlabel="Fuel temperature (K)", ylim=(2000, 2440))
        ax.set_xticks([293.15, 373.15, 473.15, 573.15], ["293", "373", "473", "573"])
        ax.grid(axis="y", alpha=0.2)
    axes[0].set_ylabel("Prescribed-model product temperature (K)")
    axes[1].legend(fontsize=8, frameon=False, loc="center right")
    fig.suptitle("HP equilibrium and fixed-product comparisons", fontsize=13)
    fig.supxlabel("p = 101.325 kPa absolute; air = 293.15 K; adiabatic homogeneous model; no actual gas/metal temperature", fontsize=9)
    save(fig, "equilibrium_temperature")

    history = [r for r in summary["historical_runs"] if r["stage"].startswith("campaign_")]
    fig, ax = plt.subplots(figsize=(8.8, 4.7), layout="constrained")
    values = [r["max_element_conservation_in_all_emitted_author_rows"] for r in history]
    ax.bar(range(3), values, width=0.52, color=["#BA5826", "#BA5826", "#397B58"], zorder=3)
    for i, value in enumerate(values):
        ax.text(i, value * 1.22, f"{value:.3g}", ha="center", va="bottom", fontsize=10)
    ax.axhline(1e-8, color="#526272", linestyle="--", label="E author gate: 1e-8")
    ax.axhline(1e-10, color="#5B467F", linestyle="--", label="F independent gate: 1e-10")
    ax.set(yscale="log", ylim=(1e-12, 4e-8), ylabel="Max absolute elemental mass-fraction drift",
           title="Conservation history, unchanged acceptance gates")
    ax.set_xticks(range(3), ["R0: 24/24 complete\nF conservation FAIL",
                            "R1: 2/24 complete\n22 case-path exceptions",
                            "R2: 24/24 complete\nF conservation PASS"])
    ax.legend(frameon=False, loc="upper right", fontsize=9)
    ax.grid(axis="y", alpha=0.2, zorder=0)
    fig.supxlabel("R1 maximum uses emitted diagnostic rows; missing required states cannot pass.", fontsize=9)
    save(fig, "element_conservation_history")
    provenance = {
        "schema": "C10-E-figure-sources-v1", "selected_stage": summary["selected_stage"],
        "renderer": "matplotlib " + matplotlib.__version__,
        "code_sha256": sha(Path(__file__)),
        "sources": {str(p.relative_to(HERE)): sha(p) for p in
                    [HERE / "results/summary.json", HERE / "results/fuel_preheat_tradeoff.csv",
                     HERE / "results/solver_history.json", stage / "thermo_summary.csv"]},
        "figures": {
            "fuel_preheat_tradeoff": "Two idealized gas compositions; four specified reservoir temperatures; ratios to each composition's own293.15K baseline; LHV+sensible index = G/Gcold * (1+delta_h/LHV).",
            "equilibrium_temperature": "24base HP and16fixed-product points; rich fixed-product comparison intentionally absent; connected points do not add resolved temperatures.",
            "element_conservation_history": "Maxima of all emitted author-check rows in each revision; R1 is incomplete. F verdict is cited from module06, not recomputed by this renderer."
        },
        "limit": "Figures show specified thermodynamic scenarios and numerical history, not actual supply, combustion dynamics, component ratings or experiments."
    }
    (OUT / "plot_sources.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"figures": 3, "formats": ["png", "svg"], "selected_stage": summary["selected_stage"]}))


if __name__ == "__main__":
    main()
