"""Independent signed-nozzle/finite-plenum raw-output verification.

No primary module import. Nozzle algebra uses exit Mach, density and velocity.
Uniform-grid Simpson weights are constructed here, without scipy.integrate.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

from independent_algorithms import nozzle_via_exit_mach

HERE = Path(__file__).resolve().parent
C8 = HERE.parent
FEED = C8/"04_feed_dynamics"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rows(path):
    with Path(path).open(newline="") as f:
        return list(csv.DictReader(f))


def raw(path):
    with gzip.open(path, "rt") as f:
        names = f.readline().strip().split(",")
        data = np.loadtxt(f, delimiter=",")
    return dict(zip(names, data.T))


def integrate_uniform(t, values):
    n = len(t)-1
    if n <= 0 or n % 2:
        raise ValueError("Independent Simpson requires an even positive interval count")
    step = (t[-1]-t[0])/n
    return float(step/3*(values[0]+values[-1]+4*np.sum(values[1:-1:2])+2*np.sum(values[2:-1:2])))


def statistics(t, q):
    duration = t[-1]-t[0]
    mean = integrate_uniform(t, q)/duration
    acrms = math.sqrt(max(0.0, integrate_uniform(t, (q-mean)**2)/duration))
    forward = integrate_uniform(t, np.maximum(q, 0))/duration
    reverse = integrate_uniform(t, np.maximum(-q, 0))/duration
    return {"mean": mean, "AC_rms": acrms, "mean_forward_fuel": forward,
            "mean_reverse_air": reverse,
            "reverse_duration_fraction": integrate_uniform(t, (q < 0).astype(float))/duration}


def flux_mach(pup, tup, pdn, rgas, gamma):
    pup, tup, pdn, rgas, gamma = np.broadcast_arrays(pup, tup, pdn, rgas, gamma)
    ratio = pdn/pup
    rcrit = (2/(gamma+1))**(gamma/(gamma-1))
    choked = ratio <= rcrit
    mach_squared = np.where(choked, 1.0,
        2/(gamma-1)*np.expm1(-(gamma-1)/gamma*np.log(ratio)))
    mach = np.sqrt(np.maximum(mach_squared, 0.0))
    texit = tup/(1+(gamma-1)/2*mach_squared)
    pexit = pup*(texit/tup)**(gamma/(gamma-1))
    velocity = mach*np.sqrt(gamma*rgas*texit)
    rho = pexit/(rgas*texit)
    return rho*velocity, choked, texit, pexit, velocity


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", type=Path, default=FEED/"results")
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--solve-selected", action="store_true",
                    help="Root-scheduled independent DOP853 m,T integration for three finite cases")
    args = ap.parse_args()
    result_dir = args.results
    input_path = result_dir/"inputs_frozen.json"
    gate_path = result_dir/"gates_frozen.json"
    # An older attempted pilot may not have frozen copies; full campaign audit
    # requires exact copies, so no silent fallback to current live inputs.
    inp = json.loads(input_path.read_text())
    json.loads(gate_path.read_text())
    properties_path = result_dir/"properties.json"
    props = json.loads(properties_path.read_text())["gases"]
    igates = json.loads((HERE/"gates.json").read_text())
    manifest_path = result_dir/"run_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    failures, maxima, quasi_receipts, plenum_receipts = [], {}, [], []
    separate_ODE = []
    raw_hashes = []

    def check(metric, value, limit, case):
        value = float(value)
        if metric not in maxima or value > maxima[metric]["value"]:
            maxima[metric] = {"value": value, "limit": limit, "case": case}
        if not math.isfinite(value) or value > limit:
            failures.append({"metric": metric, "value": value, "limit": limit, "case": case})

    if sha(input_path) != manifest["input_sha256"] or sha(gate_path) != manifest["gates_sha256"]:
        failures.append({"metric": "frozen_input_gate_hash_match", "pass": False})
    pref, area = inp["scales"]["p_ref_abs_Pa"], inp["scales"]["CdA_ref_m2"]
    air = props["reverse_air"]
    reconstructed_stats = {}
    quasi_rows = rows(result_dir/"quasi_summary.csv")
    for r in quasi_rows:
        path = FEED/r["raw_path"]
        dat = raw(path)
        raw_hashes.append({"path": str(path.relative_to(C8)), "sha256": sha(path), "rows": len(dat["t_s"])})
        gas = props[r["gas"]]
        forward = dat["p_supply_abs_Pa"] >= dat["p_back_abs_Pa"]
        pu = np.maximum(dat["p_supply_abs_Pa"], dat["p_back_abs_Pa"])
        pd = np.minimum(dat["p_supply_abs_Pa"], dat["p_back_abs_Pa"])
        tu = np.where(forward, gas["Tref"], air["Tref"])
        rg = np.where(forward, gas["R"], air["R"])
        gamma = np.where(forward, gas["gamma"], air["gamma"])
        cp = np.where(forward, gas["cp"], air["cp"])
        href = np.where(forward, gas["h_const"], air["h_const"])
        flux, choke, te, pe, ve = flux_mach(pu, tu, pd, rg, gamma)
        q = np.where(forward, 1, -1)*area*flux
        qref = float(r["qref_kg_s"])
        cid = r["id"]
        check("signed_nozzle_raw_normalized_max_error", np.max(np.abs(q-dat["mdot_signed_kg_s"]))/qref, 1e-7, cid)
        check("donor_selector_raw_mismatch", np.max(np.abs((~forward).astype(int)-dat["donor0_fuel_1_air"])), 0, cid)
        check("donor_R_relative_error", np.max(np.abs(rg-dat["donor_R_J_kgK"])/rg), 1e-10, cid)
        check("donor_gamma_relative_error", np.max(np.abs(gamma-dat["donor_gamma"])/gamma), 1e-10, cid)
        check("donor_h0_relative_error", np.max(np.abs(cp*tu+href-dat["donor_h0_J_kg"])/np.maximum(np.abs(cp*tu+href),cp*tu)), 1e-10, cid)
        check("exit_h_plus_KE_scaled_error", np.max(np.abs(cp*te+href+ve*ve/2-(cp*tu+href))/np.maximum(np.abs(cp*tu+href),cp*tu)), 1e-12, cid)
        nsp = int(r["steps_per_cycle"])
        count = inp["quasi_steady"]["statistics_cycles"]*nsp
        tlast, qlast = dat["t_s"][-count-1:], dat["mdot_signed_kg_s"][-count-1:]
        stat = statistics(tlast, qlast)
        reconstructed_stats[cid] = stat
        for key in ("mean", "AC_rms", "mean_forward_fuel", "mean_reverse_air"):
            check("quasi_summary_"+key+"_scaled_error", abs(stat[key]-float(r[key]))/qref, 1e-9, cid)
        check("quasi_reverse_duration_summary_error", abs(stat["reverse_duration_fraction"]-float(r["reverse_duration_fraction"])), 1e-9, cid)
        choke_fraction = integrate_uniform(tlast, dat["choked"][-count-1:])/(tlast[-1]-tlast[0])
        check("quasi_choke_duration_summary_error", abs(choke_fraction-float(r["choked_duration_fraction"])), 1e-9, cid)
        quasi_receipts.append({"case": cid, "recomputed_statistics": stat,
                               "negative_sample_count": int(np.sum(dat["mdot_signed_kg_s"] < 0)),
                               "independent_nozzle_negative_sample_count": int(np.sum(q < 0))})
        del dat

    # Re-evaluate dt mean/RMS changes from independently reconstructed raw stats.
    for r in quasi_rows:
        if int(r["steps_per_cycle"]) != 1600:
            continue
        fine = reconstructed_stats[r["id"]]
        med = reconstructed_stats[r["id"].rsplit("_n", 1)[0]+"_n800"]
        scale = max(abs(fine["mean"]), float(r["qref_kg_s"])*1e-6)
        check("quasi_dt_mean_relative", abs(fine["mean"]-med["mean"])/scale, .002, r["id"])
        check("quasi_dt_ACrms_relative", abs(fine["AC_rms"]-med["AC_rms"])/scale, .002, r["id"])

    frequency_statistics = []
    for r in rows(result_dir/"quasi_frequency_invariance.csv"):
        frequency = float(r["frequency_Hz"])
        choice = inp["quasi_steady"]["frequency_raw_additional_case"]
        path = result_dir/"raw_quasi"/f"frequency_check_propane_s{choice['supply_p_over_pref']:g}_a{choice['amplitude_over_pref']:g}_f{frequency:g}.csv.gz"
        dat = raw(path)
        raw_hashes.append({"path": str(path.relative_to(C8)), "sha256": sha(path), "rows": len(dat["t_s"])})
        count = inp["quasi_steady"]["statistics_cycles"]*1600
        stat = statistics(dat["t_s"][-count-1:], dat["mdot_signed_kg_s"][-count-1:])
        frequency_statistics.append({"frequency_Hz": frequency, **stat})
    means = np.array([r["mean"] for r in frequency_statistics])
    acrms = np.array([r["AC_rms"] for r in frequency_statistics])
    check("quasi_frequency_mean_spread", np.ptp(means)/abs(means[0]), 1e-10, "50_100_200_Hz")
    check("quasi_frequency_ACrms_spread", np.ptp(acrms)/abs(acrms[0]), 1e-10, "50_100_200_Hz")

    finite_rows = json.loads((result_dir/"plenum_summary.json").read_text())
    gas = props["propane"]
    cfg = inp["finite_plenum"]
    ps, ts = cfg["supply_p_over_pref"]*pref, cfg["supply_T_K"]
    saved_last = {}
    for r in finite_rows:
        path = FEED/r["raw_path"]
        dat = raw(path)
        raw_hashes.append({"path": str(path.relative_to(C8)), "sha256": sha(path), "rows": len(dat["t_s"])})
        t, mass, u = dat["t_s"], dat["m_kg"], dat["U_J"]
        temperature = (u/mass-gas["h_const"])/gas["cv"]
        pressure = mass*gas["R"]*temperature/r["V_m3"]
        cid = r["id"]
        check("plenum_eos_pressure_relative", np.max(np.abs(pressure-dat["p_plenum_abs_Pa"])/pressure), 1e-10, cid)
        check("plenum_U_temperature_relative", np.max(np.abs(temperature-dat["T_plenum_K"])/temperature), 1e-10, cid)
        domain = np.all((mass > 0) & (temperature > 0) & (ps > pressure) & (pressure > dat["p_back_abs_Pa"]))
        if not domain:
            failures.append({"metric": "plenum_accepted_state_domain", "case": cid, "pass": False})
        flux_in = flux_mach(ps, ts, pressure, gas["R"], gas["gamma"])[0]
        flux_out = flux_mach(pressure, temperature, dat["p_back_abs_Pa"], gas["R"], gas["gamma"])[0]
        qi = flux_in*cfg["outlet_CdA_m2"]*cfg["inlet_CdA_over_outlet_CdA"]
        qo = flux_out*cfg["outlet_CdA_m2"]
        qref = r["q_equilibrium_kg_s"]
        check("plenum_qin_map_normalized_error", np.max(np.abs(qi-dat["qin_signed_kg_s"]))/qref, 1e-7, cid)
        check("plenum_qout_map_normalized_error", np.max(np.abs(qo-dat["qout_signed_kg_s"]))/qref, 1e-7, cid)
        ein = dat["qin_signed_kg_s"]*(gas["cp"]*ts+gas["h_const"])
        eout = dat["qout_signed_kg_s"]*(gas["cp"]*temperature+gas["h_const"])
        mass_scale = max(mass[0], integrate_uniform(t, np.abs(dat["qin_signed_kg_s"])+np.abs(dat["qout_signed_kg_s"])))
        energy_scale = max(abs(u[0]), mass[0]*gas["cv"]*ts, integrate_uniform(t,np.abs(ein)+np.abs(eout)))
        sensible = u-gas["h_const"]*mass
        si = dat["qin_signed_kg_s"]*gas["cp"]*ts
        so = dat["qout_signed_kg_s"]*gas["cp"]*temperature
        sensible_scale = max(sensible[0], integrate_uniform(t, np.abs(si)+np.abs(so)))
        massres = abs(mass[-1]-mass[0]-integrate_uniform(t, dat["qin_signed_kg_s"]-dat["qout_signed_kg_s"]))/mass_scale
        energyres = abs(u[-1]-u[0]-integrate_uniform(t, ein-eout))/energy_scale
        sensres = abs(sensible[-1]-sensible[0]-integrate_uniform(t, si-so))/sensible_scale
        # Finest raw quadrature is a physical-balance verification. Coarser
        # values are reported for convergence without changing declared gates.
        if r["steps_per_cycle"] == 1600:
            check("plenum_finest_mass_quadrature", massres, 1e-7, cid)
            check("plenum_finest_U_quadrature", energyres, 1e-7, cid)
            check("plenum_finest_shifted_energy_quadrature", sensres,
                  igates["reference_invariant_plenum_energy"]["finest_resolution_scaled_residual_max"], cid)
        count = cfg["statistics_cycles"]*r["steps_per_cycle"]
        last = statistics(t[-count-1:], dat["qout_signed_kg_s"][-count-1:])
        prev = statistics(t[-2*count-1:-count], dat["qout_signed_kg_s"][-2*count-1:-count])
        mean_drift = abs(last["mean"]-prev["mean"])/max(abs(last["mean"]), qref*1e-9)
        rms_drift = abs(last["AC_rms"]-prev["AC_rms"])/max(last["AC_rms"], qref*1e-6)
        if r["steps_per_cycle"] == 1600:
            check("plenum_finest_periodic_mean_drift", mean_drift, .001, cid)
            check("plenum_finest_periodic_ACrms_drift", rms_drift, .001, cid)
        saved_last[(r["amplitude"], r["tau_f"], r["steps_per_cycle"])] = {
            "q": dat["qout_signed_kg_s"][-count-1:].copy(),
            "p": pressure[-count-1:].copy(), "T": temperature[-count-1:].copy(), "qref": qref}
        if args.solve_selected and r["amplitude"] == .6 and r["steps_per_cycle"] == 1600:
            # Independent state variables are m,T (not primary m,U), adaptive
            # DOP853 (not primary fixed RK4); formation h cancels analytically.
            donor = {"gamma": gas["gamma"], "R_J_kg_K": gas["R"],
                     "h_const_J_kg": gas["h_const"]}
            area_out = cfg["outlet_CdA_m2"]
            area_in = area_out*cfg["inlet_CdA_over_outlet_CdA"]
            stage_margins = [math.inf, math.inf, math.inf, math.inf]

            def independent_rhs(ti, state):
                mm, tt = state
                pp = mm*gas["R"]*tt/r["V_m3"]
                pb = pref*(1+r["amplitude"]*math.sin(2*math.pi*cfg["frequency_Hz"]*ti))
                stage_margins[0] = min(stage_margins[0], ps-pp)
                stage_margins[1] = min(stage_margins[1], pp-pb)
                stage_margins[2] = min(stage_margins[2], mm)
                stage_margins[3] = min(stage_margins[3], tt)
                if min(ps-pp, pp-pb, mm, tt) <= 0:
                    raise ValueError("Independent DOP853 left pure-fuel unidirectional domain")
                qin = nozzle_via_exit_mach(ps, ts, donor, pp, tt, donor, area_in, 1.0)["mdot_kg_s"]
                qout = nozzle_via_exit_mach(pp, tt, donor, pb, 600.0, donor, area_out, 1.0)["mdot_kg_s"]
                dtemp = (qin*(gas["cp"]*ts-gas["cv"]*tt)-qout*gas["R"]*tt)/(mm*gas["cv"])
                return [qin-qout, dtemp]

            compare_times = t[-count-1:]
            solution = solve_ivp(independent_rhs, (float(t[0]), float(t[-1])),
                [r["initial_m_kg"], ts], method="DOP853", t_eval=compare_times,
                rtol=1e-9, atol=[1e-13, 1e-8], max_step=1/(cfg["frequency_Hz"]*40))
            if not solution.success:
                failures.append({"metric": "separate_DOP853_success", "case": cid, "message": solution.message})
            independent_m, independent_t = solution.y
            independent_p = independent_m*gas["R"]*independent_t/r["V_m3"]
            independent_pb = pref*(1+r["amplitude"]*np.sin(2*math.pi*cfg["frequency_Hz"]*compare_times))
            independent_q = flux_mach(independent_p, independent_t, independent_pb, gas["R"], gas["gamma"])[0]*area_out
            differences = {}
            for label, independent, primary in (("p", independent_p, pressure[-count-1:]),
                    ("T", independent_t, temperature[-count-1:]),
                    ("q", independent_q, dat["qout_signed_kg_s"][-count-1:])):
                scale = max(float(np.sqrt(np.mean(primary**2))), abs(float(np.mean(primary))))
                delta = float(np.sqrt(np.mean((independent-primary)**2))/scale)
                check("separate_DOP853_"+label+"_waveform_RMS", delta, .002, cid)
                differences[label] = delta
            separate_ODE.append({"primary_case": cid, "algorithm": "adaptive DOP853 on m,T; analytic sensible-energy derivative; Mach-derived restriction flow",
                "rtol": 1e-9, "atol_m_kg": 1e-13, "atol_T_K": 1e-8,
                "max_step_s": 1/(cfg["frequency_Hz"]*40), "nfev": int(solution.nfev),
                "success": bool(solution.success), "message": solution.message,
                "last10_relative_RMS_differences": differences,
                "minimum_evaluated_inlet_pressure_margin_Pa": stage_margins[0],
                "minimum_evaluated_outlet_pressure_margin_Pa": stage_margins[1],
                "minimum_evaluated_mass_kg": stage_margins[2], "minimum_evaluated_temperature_K": stage_margins[3],
                "sample_times_s": compare_times[::160].tolist(),
                "sample_independent_pressure_Pa": independent_p[::160].tolist(),
                "sample_independent_temperature_K": independent_t[::160].tolist(),
                "sample_independent_qout_kg_s": independent_q[::160].tolist()})
        plenum_receipts.append({"case": cid, "accepted_raw_states": len(t),
                                "independent_mass_residual": massres, "independent_U_residual": energyres,
                                "independent_shifted_sensible_residual": sensres,
                                "independent_mean_drift": mean_drift, "independent_ACrms_drift": rms_drift,
                                "minimum_accepted_inlet_pressure_margin_Pa": float(np.min(ps-pressure)),
                                "minimum_accepted_outlet_pressure_margin_Pa": float(np.min(pressure-dat["p_back_abs_Pa"])),
                                "accepted_state_domain_pass": bool(domain),
                                "RK_stage_scope": "Internal RK stages are not raw accepted states; primary stage-minimum diagnostics are reviewed, not independently replayed here."})
        del dat
    for (amplitude, tau, nsp), fine in saved_last.items():
        if nsp != 1600:
            continue
        medium = saved_last[(amplitude, tau, 800)]
        for key in ("q", "p", "T"):
            ref = fine[key][::2]
            val = medium[key]
            scale = max(float(np.sqrt(np.mean(ref**2))), abs(float(np.mean(ref))), fine["qref"]*1e-9 if key == "q" else 1e-30)
            check("plenum_dt_"+key+"_waveform_RMS", np.sqrt(np.mean((val-ref)**2))/scale, .002, f"a{amplitude}_tau{tau}")
            check("plenum_dt_"+key+"_mean", abs(np.mean(val)-np.mean(ref))/scale, .002, f"a{amplitude}_tau{tau}")

    # Catalog prediction from independent Mach flux; exactly one declared fit.
    b, gas = inp["manufacturer_benchmark"], props["benchmark_air"]
    pstd = b["std_and_outlet_p_psia"]*b["psi_to_Pa"]
    pin = pstd+np.array(b["inlet_psig"])*b["psi_to_Pa"]
    flux = flux_mach(pin, b["air_T_K"], pstd, gas["R"], gas["gamma"])[0]
    density = pstd/(gas["R"]*b["air_T_K"])
    actual = np.array(b["catalog_SLPM"])
    fit = b["inlet_psig"].index(b["fit_point_psig"])
    cda = actual[fit]/60000*density/flux[fit]
    prediction = cda*flux/density*60000
    held = np.arange(len(pin)) != fit
    caterr = float(np.max(np.abs(prediction[held]/actual[held]-1)))
    check("manufacturer_heldout_relative_error", caterr, .10, "B60_air_conditional_boundary_assumptions")
    primary_bench = rows(result_dir/"manufacturer_holdout.csv")
    check("manufacturer_predictions_vs_primary_relative", max(abs(q-float(r["predicted_SLPM"]))/q for q,r in zip(prediction,primary_bench)), 1e-10, "B60")
    complete = manifest.get("phase") == "campaign" and manifest["required_numerical_gates_pass"]
    result = {"schema": "C8_independent_feed_audit_v1", "observed_utc": datetime.now(timezone.utc).isoformat(),
              "algorithm": "exit-Mach/rho/velocity nozzle algebra; independently constructed uniform Simpson quadrature; raw EOS/U and shifted-energy reconstruction",
              "dependencies": "No primary module imports. Shared Cantera-derived R/cp/h_const and same ideal-gas constant-cp assumptions; NumPy shared numerical dependency. Not an independent property or actual chamber model.",
              "input_hashes": {str(p.relative_to(C8)): sha(p) for p in [input_path, gate_path, properties_path, manifest_path, HERE/"gates.json", Path(__file__)]},
              "raw_file_hashes": raw_hashes, "quasi_case_count": len(quasi_receipts),
              "plenum_case_count": len(plenum_receipts), "maxima": maxima,
              "quasi_reconstructions": quasi_receipts, "plenum_reconstructions": plenum_receipts,
              "frequency_reconstructions": frequency_statistics,
              "separate_DOP853_reproductions": separate_ODE,
              "independent_catalog_CdA_m2": cda, "independent_catalog_heldout_max_error": caterr,
              "primary_campaign_complete": complete, "failure_count": len(failures), "failures": failures,
              "pass": not failures and complete}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False)+"\n")
    print(json.dumps({"quasi_cases": len(quasi_receipts), "plenum_cases": len(plenum_receipts),
                      "raw_files": len(raw_hashes), "failure_count": len(failures),
                      "pass": result["pass"], "output": str(args.output)}))
    return 0 if result["pass"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
