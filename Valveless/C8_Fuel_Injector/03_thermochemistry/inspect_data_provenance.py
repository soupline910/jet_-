#!/usr/bin/env python3
"""Read installed data identities and two 300 K saturation limits; no sweep."""
import hashlib
import importlib.util
import json
from pathlib import Path

import CoolProp.CoolProp as CP

HERE = Path(__file__).resolve().parent
extension_files = {}
for module in ["cantera._cantera", "CoolProp.CoolProp"]:
    path = Path(importlib.util.find_spec(module).origin)
    extension_files[module] = {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                               "size_bytes": path.stat().st_size}
pairs = {}
for key in ["betaT", "gammaT", "betaV", "gammaV", "F", "BibTeX", "function"]:
    errors = []
    for a, b in [("106-97-8", "74-98-6"), ("74-98-6", "106-97-8")]:
        try:
            pairs[key] = {"CAS_order": [a, b], "value": CP.get_mixture_binary_pair_data(a, b, key)}
            break
        except Exception as exc:
            errors.append(str(exc))
    else:
        pairs[key] = {"status": "not_exposed_by_installed_API", "errors": errors}
record = {"scope": "Data provenance readback after final run; not an additional thermodynamic sweep",
          "CoolProp_version": CP.get_global_param_string("version"),
          "CoolProp_git_revision": CP.get_global_param_string("gitrevision"),
          "compiled_extensions": extension_files,
          "CoolProp_config": json.loads(CP.get_config_as_json_string()),
          "Propane_nButane_binary_pair_parameters": pairs}
(HERE / "data_provenance_supplement.json").write_text(json.dumps(record, indent=2) + "\n")
rows = []
for fluid in ["Propane", "n-Butane"]:
    pressure = CP.PropsSI("P", "T", 300.0, "Q", 0, fluid)
    rows.append({"fluid": fluid, "temperature_K": 300.0,
                 "pure_saturation_pressure_Pa_abs": pressure,
                 "pure_saturation_pressure_bar_abs": pressure / 1e5,
                 "interpretation": "Pure-fluid stable vapor at this T requires P below saturation; real feed phase and heat transfer still need measurement."})
limits = {"scope": "Two purefluid property evaluations requested for gas-map phase-screen, not a new sweep or reservoir transient",
          "CoolProp_version": CP.get_global_param_string("version"), "rows": rows}
(HERE / "gas_phase_limits_300K.json").write_text(json.dumps(limits, indent=2) + "\n")
print(json.dumps({"binary_pair_parameters": pairs, "gas_phase_limits": rows}))
