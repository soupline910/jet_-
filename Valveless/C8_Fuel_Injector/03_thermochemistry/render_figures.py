#!/usr/bin/env python3
"""Plot archived data with bounded typography; no physical property/solver calls."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent


def render(run):
    out = HERE / "report_figures"
    out.mkdir(exist_ok=True)
    refs = json.loads((run / "fuel_properties.json").read_text())
    ids = [r["fuel_id"] for r in refs]
    with (run / "saturation_properties.csv").open() as f:
        saturation = list(csv.DictReader(f))
    states = [json.loads(x) for x in (run / "equilibrium_states.jsonl").read_text().splitlines()]
    colors = dict(zip(ids, ["#1867b3", "#5e4fa2", "#178768", "#d6811d", "#a64051"]))
    with plt.rc_context({"font.size": 10, "axes.titlesize": 11, "axes.labelsize": 10,
                         "xtick.labelsize": 9, "ytick.labelsize": 9, "legend.fontsize": 9}):
        fig, ax = plt.subplots(figsize=(8.5, 4.8), layout="constrained")
        for fid in ids:
            data = [r for r in states if r.get("fuel_id") == fid and r.get("sensitivity_variant") == "base"
                    and r.get("basis_variant") == "phase_correct" and r.get("air_temperature_K") == 300
                    and r.get("pressure_Pa") == 100000]
            data.sort(key=lambda r: r["phi"])
            ax.plot([r["phi"] for r in data], [r["equilibrium_temperature_K"] for r in data],
                    "o-", label=fid, color=colors[fid])
        ax.set(xlabel="Equivalence ratio phi", ylabel="Adiabatic equilibrium temperature (K)",
               title="Ideal-gas HP equilibrium; selected initial fuel phase\nFuel/air 300 K, 1 bar; thermodynamic screen")
        ax.legend(ncols=2); ax.grid(True, alpha=.2)
        fig.savefig(out / "equilibrium_temperature.png", dpi=180); plt.close(fig)
        fig, ax = plt.subplots(figsize=(8.5, 4.8), layout="constrained")
        for fid in ids:
            data = [r for r in saturation if r["fuel_id"] == fid and r["status"] == "ok"]
            if data:
                ax.semilogy([float(r["temperature_C"]) for r in data],
                            [float(r["saturation_pressure_bar_abs"]) for r in data],
                            "o-", label=fid, color=colors[fid])
        ax.axhline(1.01325, color="0.5", linestyle=":", label="1 atm")
        ax.set(xlabel="Ambient temperature (deg C)", ylabel="Saturation pressure (bar absolute)",
               title="Pure-fluid HEOS saturation\nMethane: above critical; dodecane at -20 C: below triple point")
        ax.legend(ncols=2); ax.grid(True, alpha=.2)
        fig.savefig(out / "saturation_pressure.png", dpi=180); plt.close(fig)
        fig, ax = plt.subplots(figsize=(8.5, 4.8), layout="constrained")
        xx = np.arange(len(ids)); width = .35
        ax.bar(xx - width / 2, [r["LHV_all_gas_ideal_MJ_kg"] for r in refs], width, label="All ideal gas fuel")
        ax.bar(xx + width / 2, [r["LHV_phase_correct_MJ_kg"] for r in refs], width, label="Selected inlet phase")
        ax.set(xticks=xx, xticklabels=["Propane", "n-Butane", "Ethanol", "n-Dodecane", "Methane"], ylabel="LHV at 300 K (MJ/kg)",
               title="Common 300 K calorific-value reference\nLiquid ethanol/dodecane phase enthalpy included")
        plt.setp(ax.get_xticklabels(), horizontalalignment="center")
        ax.legend(); ax.grid(axis="y", alpha=.2)
        fig.savefig(out / "calorific_phase_comparison.png", dpi=180); plt.close(fig)
    print(json.dumps({"source_results": str(run), "figures_directory": str(out), "number_of_figures": 3}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--results", type=Path, required=True)
    render(p.parse_args().results.resolve())
