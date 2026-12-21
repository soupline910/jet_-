#!/usr/bin/env python3
"""Three fixed-condition diagnostic solves; root serial wrapper only."""
import argparse
import json
import time
from pathlib import Path

import cantera as ct

p = argparse.ArgumentParser()
p.add_argument("--output", type=Path, required=True)
a = p.parse_args()
if a.output.exists():
    raise FileExistsError(a.output)
root = Path(__file__).resolve().parent
run = root / "results/pilot"
rows = [json.loads(x) for x in (run / "equilibrium_states.jsonl").read_text().splitlines()]
base = next(r for r in rows if r["fuel_id"] == "ethanol" and r["basis_variant"] == "phase_correct"
            and r["sensitivity_variant"] == "base")
answers = []
for tag, solver, product_seed in [("original_reactant_Gibbs", "gibbs", False),
                                   ("baseline_product_Gibbs", "gibbs", True),
                                   ("original_reactant_VCS", "vcs", False)]:
    gas = ct.Solution(str(run / "data/ethanol_expanded.yaml"))
    composition = base["equilibrium_mole_fractions"] if product_seed else {"C2H5OH": 1, "O2": 3, "N2": 11.28}
    gas.TPX = 2000, 100000, composition
    initial = {e: gas.elemental_mass_fraction(e) for e in gas.element_names}
    started = time.perf_counter()
    row = {"tag": tag, "solver": solver, "species_count": gas.n_species,
           "T_K": 2000, "P_Pa": 100000, "rtol": 1e-9,
           "initial_element_mass_fractions": initial}
    try:
        gas.equilibrate("TP", solver=solver, rtol=1e-9, max_steps=2000, max_iter=200)
        row.update({"status": "converged", "final_T_K": gas.T,
                    "maximum_element_mass_fraction_difference": max(abs(gas.elemental_mass_fraction(e) - initial[e]) for e in gas.element_names),
                    "X": dict(zip(gas.species_names, map(float, gas.X)))})
    except Exception as exc:
        row.update({"status": "failed", "exception_type": type(exc).__name__, "exception": str(exc)})
    row["wall_elapsed_s"] = time.perf_counter() - started
    answers.append(row)
    print(json.dumps(row), flush=True)
a.output.write_text(json.dumps(answers, indent=2) + "\n")
