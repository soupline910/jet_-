#!/usr/bin/env python3
"""Audit E raw states using NASA7 algebra, mass sums and maximum flux.

No Cantera or author modules are imported. NASA coefficients, atomic weights and
ideal-gas assumptions are shared inputs, not independent physical validation.
The alternate throat algorithm maximizes G(T) on a frozen isentrope rather than
solving the author's sonic energy residual with brentq.
"""
import argparse
import hashlib
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
E = ROOT / "05_combustion_selection"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def independent_species_thermo(T, species, atomic_weights, gas_constant):
    coeffs = species["thermo_coeffs"]
    if len(coeffs) != 15 or species["thermo_class"] != "NasaPoly2":
        raise ValueError("Only the declared two-range NASA7 representation is supported")
    a = coeffs[1:8] if T > coeffs[0] else coeffs[8:15]
    mw = math.fsum(atomic_weights[e] * n for e, n in species["composition"].items())
    r = gas_constant / mw
    cp = r * (a[0] + T * (a[1] + T * (a[2] + T * (a[3] + T * a[4]))))
    h = r * (a[5] + T * (a[0] + T * (a[1] / 2 + T * (a[2] / 3
                   + T * (a[3] / 4 + T * a[4] / 5)))))
    s_ref = r * (a[6] + a[0] * math.log(T) + T * (a[1] + T * (a[2] / 2
                       + T * (a[3] / 3 + T * a[4] / 4))))
    return mw, r, cp, h, s_ref


def mixture(T, pressure, Y, metadata):
    """Use mass fractions and MW derived from atomic composition throughout."""
    atom = metadata["atomic_weights_kg_kmol"]
    R = metadata["R_J_kmol_K"]
    active = {n: y for n, y in Y.items() if y > 0}
    properties = {n: independent_species_thermo(T, metadata["species"][n], atom, R)
                  for n in active}
    inv_mw = math.fsum(active[n] / properties[n][0] for n in active)
    mw = 1 / inv_mw
    X = {n: active[n] / properties[n][0] / inv_mw for n in active}
    cp = math.fsum(active[n] * properties[n][2] for n in active)
    h = math.fsum(active[n] * properties[n][3] for n in active)
    s = math.fsum(active[n] * (properties[n][4] - properties[n][1]
        * math.log(X[n] * pressure / metadata["species"][n]["p_reference_Pa_abs"]))
        for n in active)
    ek = {e: math.fsum(active[n] * metadata["species"][n]["composition"].get(e, 0)
                      / properties[n][0] for n in active)
          for e in atom}
    em = {e: ek[e] * atom[e] for e in atom}
    r = R / mw
    return {"h": h, "s": s, "cp": cp, "cv": cp-r, "mw": mw, "r": r,
            "rho": pressure / (r*T), "X": X, "element_kmol_kg": ek,
            "element_mass_fraction": em}


def raw_states(node, location):
    if isinstance(node, dict):
        if {"T_K", "p_Pa_abs", "X", "Y"} <= set(node):
            yield location, node
            return
        for key, value in node.items():
            yield from raw_states(value, location + "/" + key)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from raw_states(value, location + "/" + str(index))


def max_element_difference(a, b):
    return max(abs(a.get(k, 0) - b.get(k, 0)) for k in set(a) | set(b))


def golden_flux_maximum(reservoir, metadata):
    """Find maximum isentropic mass flux, without a sonic/Mach root solve."""
    T0 = reservoir["T_K"]
    p0 = reservoir["p_Pa_abs"]
    Y = reservoir["Y"]
    base = mixture(T0, p0, Y, metadata)
    Tmin = max(metadata["species"][n]["Tmin_K"] for n, y in Y.items() if y > 0)
    lo = max(Tmin + 1e-5, 0.6*T0)
    hi = T0

    def flux(T):
        trial = mixture(T, p0, Y, metadata)
        kinetic = base["h"] - trial["h"]
        if kinetic <= 0:
            return -math.inf, None
        p = p0 * math.exp((trial["s"] - base["s"]) / base["r"])
        velocity = math.sqrt(2*kinetic)
        G = p / (base["r"]*T) * velocity
        return math.log(G), (G, p, velocity, trial)

    ratio = (math.sqrt(5)-1)/2
    x1 = hi-ratio*(hi-lo)
    x2 = lo+ratio*(hi-lo)
    v1 = flux(x1)[0]
    v2 = flux(x2)[0]
    for _ in range(120):
        if hi-lo < 1e-10:
            break
        if v1 < v2:
            lo, x1, v1 = x1, x2, v2
            x2 = lo+ratio*(hi-lo)
            v2 = flux(x2)[0]
        else:
            hi, x2, v2 = x2, x1, v1
            x1 = hi-ratio*(hi-lo)
            v1 = flux(x1)[0]
    T = (lo+hi)/2
    _, (G, p, velocity, trial) = flux(T)
    a = math.sqrt(trial["cp"]/trial["cv"]*base["r"]*T)
    return {"T_star_K": T, "p_star_Pa_abs": p, "mass_flux_kg_m2_s": G,
            "velocity_m_s": velocity, "Mach_at_maximum": velocity/a,
            "temperature_search_width_K": hi-lo}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["pilot_r0", "campaign_r0", "campaign_r2"], required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    start = time.monotonic()
    out = Path(args.out).resolve()
    if HERE not in out.parents or out.exists():
        raise ValueError("Output must be new and inside06_independent")
    stage = E / "raw" / args.stage
    primary_code = E/("code/run_preheat_screen_r1.py" if args.stage == "campaign_r2" else "code/run_preheat_screen.py")
    primary_input = E/("inputs_r2.json" if args.stage == "campaign_r2" else "inputs.json")
    paths = [primary_code, primary_input, E/"gates.json",
             HERE/"gates.json", stage/"models_metadata.json", stage/"thermo_states.jsonl",
             stage/"sonic_states.json", stage/"inputs_frozen_copy.json",
             stage/"gates_frozen_copy.json", stage/"artifact_manifest.json",
             stage/"nasa_gas_source.yaml", stage/"verification.json"]
    hashes = {str(p.relative_to(ROOT)): sha(p) for p in paths}
    metadata = load(stage/"models_metadata.json")
    combined = metadata["expanded"]
    fgate = load(HERE/"gates.json")["gates"]
    egate = load(stage/"gates_frozen_copy.json")
    primary = egate["numerical"]
    eind = egate["independent_review_requested"]
    inputs = load(stage/"inputs_frozen_copy.json")
    thermo = [json.loads(line) for line in (stage/"thermo_states.jsonl").read_text().splitlines()]
    sonic = load(stage/"sonic_states.json")
    manifest = load(stage/"artifact_manifest.json")
    hash_checks = [{"id": "F01:E_manifest:"+name,
                    "pass": sha(stage/name) == expected}
                   for name, expected in manifest.items()]
    coefficient_fields = ["composition", "thermo_class", "thermo_coeffs", "Tmin_K", "Tmax_K",
                          "p_reference_Pa_abs"]
    checks = hash_checks + [{"id": "F08:base_expanded_shared_coefficients",
        "pass": all(all(s[k] == combined["species"][n][k] for k in coefficient_fields)
                    for n, s in metadata["base"]["species"].items())}]
    metadata_mw_roundoff = {n: abs(s["MW_kg_kmol"]-combined["species"][n]["MW_kg_kmol"])
                           for n, s in metadata["base"]["species"].items()}
    state_rows = []
    range_rows = []
    for location, st in raw_states([thermo, sonic], "all_states"):
        active = [n for n, y in st["Y"].items() if y > 0]
        lower = max(combined["species"][n]["Tmin_K"] for n in active)
        upper = min(combined["species"][n]["Tmax_K"] for n in active)
        in_range = lower <= st["T_K"] <= upper
        range_rows.append({"location": location, "T_K": st["T_K"],
            "active_species_Tmin_K": lower, "active_species_Tmax_K": upper,
            "pass": in_range})
        checks.append({"id": "F08:active_species_T_range:"+location, "pass": in_range})
    for location, st in raw_states(thermo, "thermo"):
        p = mixture(st["T_K"], st["p_Pa_abs"], st["Y"], combined)
        scale = max(p["cp"]*st["T_K"], 1)
        error = {"h_abs_J_kg": abs(p["h"]-st["h_J_kg"]),
                 "h_relative_to_cpT": abs(p["h"]-st["h_J_kg"])/scale,
                 "s_abs_J_kg_K": abs(p["s"]-st["s_J_kg_K"]),
                 "cp_abs_J_kg_K": abs(p["cp"]-st["cp_frozen_J_kg_K"]),
                 "cv_abs_J_kg_K": abs(p["cv"]-st["cv_frozen_J_kg_K"]),
                 "MW_abs_kg_kmol": abs(p["mw"]-st["MW_kg_kmol"]),
                 "X_abs": max_element_difference(p["X"], st["X"]),
                 "element_reconstruction_abs": max_element_difference(
                     p["element_mass_fraction"], st["element_mass_fraction"]),
                 "element_kmol_reconstruction_abs": max_element_difference(
                     p["element_kmol_kg"], st["element_kmol_kg"])}
        ok = (error["h_abs_J_kg"] <= eind["independent_enthalpy_abs_J_kg_max"]
              and error["h_relative_to_cpT"] <= fgate["independent_NASA_h_relative_to_dynamic_energy_scale"]
              and error["s_abs_J_kg_K"] <= fgate["independent_NASA_s_absolute_J_kg_K"]
              and error["element_reconstruction_abs"] <= fgate["independent_element_mass_fraction_absolute"])
        state_rows.append({"location": location, **error, "pass": ok})
    sonic_state_rows = []
    for location, st in raw_states(sonic, "sonic"):
        p = mixture(st["T_K"], st["p_Pa_abs"], st["Y"], combined)
        error = {"h_abs_J_kg": abs(p["h"]-st["h_J_kg"]),
                 "h_relative_to_cpT": abs(p["h"]-st["h_J_kg"])/max(p["cp"]*st["T_K"], 1),
                 "s_abs_J_kg_K": abs(p["s"]-st["s_J_kg_K"]),
                 "cp_abs_J_kg_K": abs(p["cp"]-st["cp_frozen_J_kg_K"]),
                 "cv_abs_J_kg_K": abs(p["cv"]-st["cv_frozen_J_kg_K"]),
                 "MW_abs_kg_kmol": abs(p["mw"]-st["MW_kg_kmol"]),
                 "X_abs": max_element_difference(p["X"], st["X"]),
                 "element_reconstruction_abs": max_element_difference(
                     p["element_mass_fraction"], st["element_mass_fraction"]),
                 "element_kmol_reconstruction_abs": max_element_difference(
                     p["element_kmol_kg"], st["element_kmol_kg"])}
        ok = (error["h_abs_J_kg"] <= eind["independent_enthalpy_abs_J_kg_max"]
              and error["h_relative_to_cpT"] <= fgate["independent_NASA_h_relative_to_dynamic_energy_scale"]
              and error["s_abs_J_kg_K"] <= fgate["independent_NASA_s_absolute_J_kg_K"]
              and error["element_reconstruction_abs"] <= fgate["independent_element_mass_fraction_absolute"])
        sonic_state_rows.append({"location": location, **error, "pass": ok})
    state_rows.extend(sonic_state_rows)
    for row in state_rows:
        checks.append({"id": "F08:NASA_reconstruction:"+row["location"], "pass": row["pass"]})
    conservation_rows = []
    for row in thermo:
        case = row["case_id"]
        initial = row["streams"]["mixed_unreacted"]
        ini = mixture(initial["T_K"], initial["p_Pa_abs"], initial["Y"], combined)
        targets = {"base": row["HP_equilibrium"]}
        if row["fixed_products"] is not None:
            targets["fixed_products"] = row["fixed_products"]
        targets.update({name: v["state"] for name, v in row["variants"].items()})
        for name, st in targets.items():
            p = mixture(st["T_K"], st["p_Pa_abs"], st["Y"], combined)
            em = max_element_difference(ini["element_mass_fraction"], p["element_mass_fraction"])
            ek = max_element_difference(ini["element_kmol_kg"], p["element_kmol_kg"])
            eh = abs(p["h"]-row["streams"]["h_in_J_kg_mixture"])
            # Retain the author's declared enthalpy scale; the tighter F
            # reconstruction h gate above is not a redefinition of HP closure.
            hscaled = eh/max(abs(row["streams"]["h_in_J_kg_mixture"]), primary["enthalpy_scale_J_kg"])
            fpass = em <= fgate["independent_element_mass_fraction_absolute"]
            epass = (em <= primary["element_mass_fraction_abs_max"]
                     and ek <= primary["element_kmol_kg_abs_max"]
                     and hscaled <= primary["enthalpy_residual_scaled_max"])
            conservation_rows.append({"case_id": case, "variant": name,
                "element_mass_fraction_abs": em, "element_kmol_kg_abs": ek,
                "enthalpy_abs_J_kg": eh, "enthalpy_primary_scaled": hscaled,
                "F_element_gate_pass": fpass, "E_primary_conservation_gate_pass": epass})
            checks.append({"id": "F08:element_conservation:"+case+":"+name, "pass": fpass})
            checks.append({"id": "F08:E_primary_conservation:"+case+":"+name, "pass": epass})
    sonic_rows = []
    for item in sonic:
        alt = golden_flux_maximum(item["flow"]["reservoir"], combined)
        for kind in ["flow", "refined_flow"]:
            flow = item[kind]
            r0, st = flow["reservoir"], flow["sonic"]
            a = mixture(r0["T_K"], r0["p_Pa_abs"], r0["Y"], combined)
            b = mixture(st["T_K"], st["p_Pa_abs"], st["Y"], combined)
            a2 = b["cp"]/b["cv"]*b["r"]*st["T_K"]
            ke = a2/2
            energy_error = abs(a["h"]-b["h"]-ke)/max(ke, 1)
            entropy_error = abs(a["s"]-b["s"])
            flux_error = abs(alt["mass_flux_kg_m2_s"]/flow["mass_flux_ideal_kg_m2_s"]-1)
            limit = min(fgate["independent_sonic_flux_relative_difference"], eind["independent_sonic_G_relative_max"])
            ok = (flux_error <= limit and energy_error <= primary["sonic_energy_relative_max"]
                  and entropy_error <= min(fgate["independent_isentropic_entropy_absolute_J_kg_K"],
                                           primary["sonic_entropy_abs_J_kg_K_max"]))
            name = item["fuel_id"]+":"+str(item["fuel_T_K"])+":"+kind
            sonic_rows.append({"id": name, "primary_G_kg_m2_s": flow["mass_flux_ideal_kg_m2_s"],
                "alternate_maximum_flux": alt, "relative_G_difference": flux_error,
                "T_star_difference_K": abs(alt["T_star_K"]-st["T_K"]),
                "independent_raw_energy_relative_residual": energy_error,
                "independent_raw_entropy_abs_residual_J_kg_K": entropy_error, "pass": ok})
            checks.append({"id": "F08:sonic:"+name, "pass": ok})
    expected_cases = (len(inputs["fuel_references"])*len(inputs["fuel_T_K"])*len(inputs["phi"])
                      if args.stage.startswith("campaign_") else len(inputs["fuel_T_K"]))
    expected_sonic = len(inputs["fuel_T_K"])*(len(inputs["fuel_references"]) if args.stage.startswith("campaign_") else 1)
    checks.append({"id": "F08:required_case_counts", "pass": len(thermo)==expected_cases and len(sonic)==expected_sonic})
    fail = [c["id"] for c in checks if not c["pass"]]
    result = {"schema": "C10-independent-NASA7-and-flux-audit-v1",
        "utc": datetime.now(timezone.utc).isoformat(), "implementation_sha256": sha(__file__),
        "stage": args.stage, "input_hashes": hashes, "primary_functions_imported": False,
        "Cantera_imported": False,
        "methods": {"thermo": "NASA7 analytic polynomials in mass-fraction sums; molecular weights independently summed from atomic compositions",
                    "throat": "golden-section maximum of frozen isentropic G(T)=p(T)/(R*T)*sqrt(2*(h0-h(T)))",
                    "element_gate_interpretation": "F predeclared1e-10 applied to both raw coefficient reconstruction and initial-to-product conservation; E1e-8 retained separately",
                    "h_reconstruction_dynamic_scale": "cp*T sensible-energy scale, plus E independent0.1J/kg absolute gate"},
        "metadata_MW_absolute_roundoff_kg_kmol": metadata_mw_roundoff,
        "preserved_preceding_audit": "audit_thermo.py and audit_thermo_r1.py / raw/thermo_NASA_flux_audit_r0*.json; r2 adds campaign_r2 CLI/count handling and actual R2 code/input hash paths only; no NASA logic or gates changed",
        "active_species_temperature_ranges": range_rows,
        "state_reconstruction": state_rows, "conservation": conservation_rows,
        "sonic": sonic_rows, "checks": checks, "failed_checks": fail,
        "subverdicts": {"NASA_reconstruction": "PASS" if all(r["pass"] for r in state_rows) else "FAIL",
            "element_conservation_F1e-10": "PASS" if all(r["F_element_gate_pass"] for r in conservation_rows) else "FAIL",
            "E_primary_conservation": "PASS" if all(r["E_primary_conservation_gate_pass"] for r in conservation_rows) else "FAIL",
            "independent_sonic_maximum_flux": "PASS" if all(r["pass"] for r in sonic_rows) else "FAIL"},
        "all_checks_pass": not fail, "execution_status": "RUN_COMPLETED",
        "numerical_status": "PASS" if not fail else "FAIL",
        "model_status": "SHARED_NASA7_IDEAL_GAS_FROZEN_OR_HP_MODEL; no independent equilibrium minimizer, kinetics, phases, mixing or engine dynamics",
        "experimental_status": "NOT_RUN", "actual_engine_validated": False,
        "input_files_unchanged": all(sha(ROOT/p)==h for p,h in hashes.items()),
        "elapsed_wall_s": time.monotonic()-start}
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"out": str(out), "states": len(state_rows), "conservation_rows": len(conservation_rows),
        "sonic_comparisons": len(sonic_rows), "failed_check_count": len(fail), "subverdicts": result["subverdicts"],
        "max_element_conservation_abs": max(r["element_mass_fraction_abs"] for r in conservation_rows),
        "max_sonic_flux_relative_difference": max(r["relative_G_difference"] for r in sonic_rows),
        "input_files_unchanged": result["input_files_unchanged"], "wall_s": result["elapsed_wall_s"]}))
    # A failed scientific gate is a preserved numerical result, not an
    # execution exception. Return2 so the root receipt cannot mistake it for PASS.
    return 0 if not fail and result["input_files_unchanged"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
