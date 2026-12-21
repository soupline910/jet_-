#!/usr/bin/env python3
"""Independent dimensional/conservation checks, not experimental validation."""
import hashlib
import copy
import json
import math
from pathlib import Path
from compressor_model import evaluate

HERE = Path(__file__).resolve().parent
config_path = HERE.parent / "shared" / "parameters.json"
raw = config_path.read_bytes()
config = json.loads(raw)
result = json.loads((HERE / "results" / "results.json").read_text())
assert result["config_sha256"] == hashlib.sha256(raw).hexdigest()
checks = []
for name, st in result["references"].items():
    cc = copy.deepcopy(config["variants"][name]["compressor"])
    cc["diagnostic_air_viscosity"] = copy.deepcopy(config["system"]["properties"]["diagnostic_air_viscosity"])
    m = st["inputs"]["mdot_air_kg_s"]
    cp, gas_r = cc["cp_air_J_kgK"], cc["R_air_J_kgK"]
    omega = st["inputs"]["N_rpm"] * math.pi / 30
    cr, ct = st["Cr2_m_s"], st["Ctheta2_m_s"]
    residuals = {
        "mass_relative": abs(st["rho2_kg_m3"] * cr * st["A2_effective_m2"] - m) / m,
        "energy_relative": abs(cp * (st["Tt2_K"] - st["Tt1_K"]) - st["dh_J_kg_air"]) / st["dh_J_kg_air"],
        "Euler_relative": abs(st["U2_m_s"] * ct - st["dh_J_kg_air"]) / st["dh_J_kg_air"],
        "torque_power_relative": abs(st["torque_N_m"] * omega - st["power_W"]) / st["power_W"],
        "static_total_energy_relative": abs(cp * (st["Tt2_K"] - st["Ts2_K"]) - .5 * (cr*cr+ct*ct)) / st["dh_J_kg_air"],
        "ideal_gas_relative": abs(st["rho2_kg_m3"] * gas_r * st["Ts2_K"] - st["Ps2_Pa"]) / st["Ps2_Pa"],
    }
    entropy_change = cp * math.log(st["Tt2_K"] / st["Tt1_K"]) - gas_r * math.log(st["Pt2_Pa"] / st["Pt1_Pa"])
    assert max(residuals.values()) < 1e-10
    assert entropy_change >= 0
    assert st["A_eye_effective_assumed_m2"] < st["eye_strip_metal_projection_m2"] < st["A_eye_geometric_m2"]
    assert st["rotor_screen"]["allowed_N_rpm"] is None
    assert st["pressure_scope"] == "impeller_only"
    tests = []
    for bad_m, bad_n in [(0,52000),(-.1,52000),(.2,0),(float("nan"),52000)]:
        bad = evaluate(bad_m,bad_n,result["Pt1_Pa"],result["Tt1_K"],cc)
        assert bad["status"] == "invalid" and bad["Pt2_Pa"] is None
        json.dumps(bad,allow_nan=False)
        tests.append("nonphysical_input_rejected")
    high = evaluate(5,cc["N_ref_rpm"],result["Pt1_Pa"],result["Tt1_K"],cc)
    assert not high["valid"] and high["Pt2_Pa"] is None
    checks.append({"variant":name,"pass":True,"residuals":residuals,
                   "entropy_change_J_kgK":entropy_change,"invalid_input_cases":len(tests)+1})
output = {"config_sha256":result["config_sha256"],"scope":"equation and dimensional verification only; no rig or material validation",
          "checks":checks,"passed":all(x["pass"] for x in checks)}
(HERE / "results" / "verification.json").write_text(json.dumps(output,indent=2)+"\n")
print(json.dumps(output,indent=2))
