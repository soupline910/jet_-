#!/usr/bin/env python3
"""Supplementary phase interpretation; never modifies frozen gas-only model."""
import csv
import hashlib
import json
from pathlib import Path
import CoolProp
from CoolProp.CoolProp import PhaseSI, PropsSI

HERE=Path(__file__).resolve().parent
inp_path=HERE/"input_proposal.json"
inp=json.loads(inp_path.read_text())
thermo_source=HERE.parent/"03_thermochemistry/gas_phase_limits_300K.json"
source=json.loads(thermo_source.read_text())
fluid_map={"propane":"Propane","n_butane":"n-Butane","methane":"Methane"}
sat={r["fluid"]:r["pure_saturation_pressure_Pa_abs"] for r in source["rows"]}
rows=[]
for item in inp["gas_candidates"]:
    fuel,fluid,T=item["id"],fluid_map[item["id"]],item["T_K"]
    Tc=PropsSI("Tcrit",fluid)
    for ratio in inp["quasi_steady"]["supply_p_over_pref"]:
        pressure=ratio*inp["scales"]["p_ref_abs_Pa"]
        phase=PhaseSI("T",T,"P",pressure,fluid)
        gas_phase=phase in ("gas","supercritical_gas","supercritical")
        rows.append({"gas":fuel,"T_K":T,"supply_p_over_pref":ratio,"supply_p_abs_Pa":pressure,
                     "CoolProp_purefluid":fluid,"CoolProp_phase":phase,"critical_T_K":Tc,
                     "pure_Psat_at300K_Pa_abs":sat.get(fluid),"gas_state_comparison_mask":gas_phase,
                     "classification":"GAS_PHASE_SCREEN_ONLY" if gas_phase else "EXCLUDE_STABLE_GAS_COMPARISON",
                     "map_retained":True,"operating_recommendation":False})
with (HERE/"phase_validity_supplement.csv").open("w",newline="") as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
metadata={"role":"post-model supplementary phase interpretation, no frozen input/gate/numerical model change",
          "CoolProp_version":CoolProp.__version__,"backend":"HEOS default pure-fluid EOS",
          "inputs_sha256":hashlib.sha256(inp_path.read_bytes()).hexdigest(),
          "source":str(thermo_source),"source_sha256":hashlib.sha256(thermo_source.read_bytes()).hexdigest(),
          "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          "rows":rows,
          "limits":["pure fluids only; commercial LPG composition unknown", "phase mask does not validate constant cp, ideal EOS, continuous vapor withdrawal, regulator or hot feed", "T=300K only; reservoir cooling not modeled", "excluded n-butane3bar gas-only map remains a mathematical sensitivity; no physical vapor-supply ranking from it"]}
(HERE/"phase_validity_supplement.json").write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"rows":len(rows),"excluded":[r for r in rows if not r["gas_state_comparison_mask"]]},indent=2))
