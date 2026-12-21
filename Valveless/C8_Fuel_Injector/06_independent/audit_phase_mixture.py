"""Independent phase-interpretation algebra; no new EOS or tank solver."""
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
C8 = HERE.parent
THERMO = C8/"03_thermochemistry/results/campaign_r1"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    source = C8/"01_fuels/primary_properties.json"
    props = {r["id"]: r for r in json.loads(source.read_text())["fuels"]}
    phase = []
    for fid in ("propane", "n_butane"):
        fit = next(f for f in props[fid]["antoine"] if f["Tmin_K"] <= 300 <= f["Tmax_K"])
        psat = 1e5*10**(fit["A"]-fit["B"]/(300+fit["C"]))
        for pressure in (115000.0, 140000.0, 200000.0, 300000.0):
            phase.append({"fuel": fid, "temperature_K": 300.0, "supply_pressure_Pa_abs": pressure,
                          "NIST_Antoine_Psat_Pa_abs": psat,
                          "below_pure_saturation_pressure": pressure < psat,
                          "interpretation": "Necessary pure-reservoir gas-phase plausibility only; no constant-cp, jet-expansion, withdrawal or regulator validation."})
    with (THERMO/"saturation_properties.csv").open(newline="") as f:
        sat = {(r["fuel_id"], float(r["temperature_K"])): float(r["saturation_pressure_Pa_abs"])
               for r in csv.DictReader(f) if r["status"] == "ok"}
    file = THERMO/"binary_propane_nbutane_VLE.json"
    checks, failures = [], []
    for row in json.loads(file.read_text()):
        temperature = row["temperature_K"]
        pp, pb = sat[("propane", temperature)], sat[("n_butane", temperature)]
        x, y = row["bubble_liquid_x_propane"], row["bubble_vapor_y_propane"]
        bubble = row["bubble_pressure_Pa_abs_given_liquid_x"]
        dew = row["dew_pressure_Pa_abs_given_vapor_z"]
        sums = [row[a]+row[b] for a,b in (("bubble_liquid_x_propane", "bubble_liquid_x_n_butane"),
            ("bubble_vapor_y_propane", "bubble_vapor_y_n_butane"),
            ("dew_liquid_x_propane", "dew_liquid_x_n_butane"),
            ("dew_vapor_y_propane", "dew_vapor_y_n_butane"))]
        ok = (pb <= dew <= bubble <= pp and x <= y <= 1 and
              abs(x-row["nominal_propane_mole_fraction"]) <= 1e-12 and
              abs(row["dew_vapor_y_propane"]-row["nominal_propane_mole_fraction"]) <= 1e-12 and
              max(abs(v-1) for v in sums) <= 1e-12)
        ideal_p = x*pp+(1-x)*pb
        ideal_y = x*pp/ideal_p
        checks.append({"temperature_K": temperature, "given_liquid_x_propane": x,
                       "HEOS_bubble_pressure_Pa_abs": bubble, "HEOS_bubble_vapor_y_propane": y,
                       "ideal_Raoult_bubble_pressure_Pa_abs": ideal_p,
                       "ideal_Raoult_bubble_vapor_y_propane": ideal_y,
                       "HEOS_vs_ideal_pressure_relative_difference": bubble/ideal_p-1,
                       "HEOS_minus_ideal_vapor_y": y-ideal_y,
                       "pure_endpoint_order_and_composition_check_pass": ok})
        if not ok:
            failures.append(checks[-1])
    result = {"schema": "C8_independent_phase_mixture_audit_v1",
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Source-based pure phase interpretation and binary raw-label/composition/order checks. Raoult comparison is an ideal-mixture reference, not an alternative validated EOS or an acceptance threshold. No independent HEOS VLE solve, fuel-grade or tank transient validation.",
        "inputs_sha256": {str(p.relative_to(C8)): sha(p) for p in (source, file, THERMO/"saturation_properties.csv", Path(__file__))},
        "NIST_based_pure_gas_phase_screen": phase, "binary_mixture_checks": checks,
        "failure_count": len(failures), "failures": failures, "pass": not failures}
    destination = HERE/"raw/phase_mixture_audit.json"
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps({"pure_phase_points": len(phase), "binary_rows": len(checks),
                      "pass": result["pass"], "output": str(destination)}))
    return 0 if result["pass"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
