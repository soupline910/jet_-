#!/usr/bin/env python3
"""Replay the actual initial-field serialization contract without changing raw inputs."""
from pathlib import Path
import json, hashlib
import numpy as np
from foam_ascii import mesh, fields
B = Path(__file__).resolve().parent
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    source = B / "cfd/execution_provenance"
    assert sha(B / "cold_case.py") == sha(source / "cold_case.py")
    assert sha(B / "foam_ascii.py") == sha(source / "foam_ascii.py")
    output = []
    for case in (B / "cfd/cases").iterdir():
        if not (case / "constant/polyMesh/points").exists():
            continue
        manifest = json.loads((case / "case_manifest.json").read_text())
        m = mesh(case)
        f = fields(case, "0", m)
        e, pulse, d = manifest["environment"], manifest["pulse"], manifest["case_physical"]
        p = e["pressure_Pa"] + pulse["amplitude_Pa"] * np.exp(-.5 * ((m["C"][:,0] - d["chamber_center_m"]) / pulse["sigma_m"]) ** 2)
        T = e["temperature_K"] * (p / e["pressure_Pa"]) ** ((e["gamma"] - 1) / e["gamma"])
        serial_p = np.asarray([float(format(x, ".14g")) for x in p])
        serial_T = np.asarray([float(format(x, ".14g")) for x in T])
        np.savetxt(case / "initial_centres_reconstructed_from_mesh.csv", m["C"], delimiter=",", header="x_m,y_m,z_m; reconstructed_after_run_from_preserved_executed_parser_not_solver_C_field", fmt="%.17g", comments="")
        row = {
            "case": case.name,
            "centroids_origin": "Reconstructed after run from actual polyMesh using byte-identical executed foam_ascii.py; no writeCellCentres field was used",
            "initial_p_serialization": "float(format(p_ambient + amplitude*exp(-0.5*((C_x-center)/sigma)^2), '.14g'))",
            "initial_T_serialization": "T computed from unrounded p, then '.14g'",
            "max_abs_pressure_error_vs_unrounded_Gaussian_Pa": float(np.max(np.abs(f["p"]["internal"] - p))),
            "max_abs_pressure_error_vs_executed_serialization_Pa": float(np.max(np.abs(f["p"]["internal"] - serial_p))),
            "max_abs_T_error_vs_executed_serialization_K": float(np.max(np.abs(f["T"]["internal"] - serial_T))),
            "absolute_pressure_half_quantum_Pa": 5e-9,
            "raw_initial_p_sha256": sha(case / "0/p"),
            "raw_initial_T_sha256": sha(case / "0/T"),
            "cold_case_source_sha256": sha(source / "cold_case.py"),
            "mesh_parser_source_sha256": sha(source / "foam_ascii.py"),
        }
        assert row["max_abs_pressure_error_vs_executed_serialization_Pa"] == 0
        assert row["max_abs_T_error_vs_executed_serialization_K"] == 0
        (case / "initialization_serialization_contract.json").write_text(json.dumps(row, indent=2) + "\n")
        output.append(row)
    (B / "results/initialization_serialization_audit.json").write_text(json.dumps({"actual_input_contract": "PASS", "ideal_unrounded_Gaussian_difference_retained": True, "cases": output}, indent=2) + "\n")
    print(json.dumps(output, indent=2))
if __name__ == "__main__":
    main()

