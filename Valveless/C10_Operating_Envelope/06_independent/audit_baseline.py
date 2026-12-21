#!/usr/bin/env python3
"""Read-only C7/C9 reconstruction; writes only this independent directory.

No primary computation module is imported. Stored coefficients, source text,
tables and states are shared data, not independent experimental evidence.
"""
from __future__ import annotations

import csv
import hashlib
import itertools
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
C10 = HERE.parent
REPO = C10.parents[1]
C9 = REPO / "Valveless/C9_Component_Selection"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def union(intervals):
    """Closed interval union with no tolerance that could hide a gap."""
    out = []
    for lo, hi in sorted(intervals):
        if not out or lo > out[-1][1]:
            out.append([lo, hi])
        else:
            out[-1][1] = max(hi, out[-1][1])
    return out


def simpson_uniform(t, y):
    # An independent endpoint/odd/even quadrature, no primary integration API.
    dt = np.diff(t)
    if len(dt) % 2 or not np.allclose(dt, dt[0], rtol=0, atol=1e-12):
        raise ValueError("Uniform even interval count required")
    return float(dt[0] / 3 * (y[0] + y[-1] + 4 * sum(y[1:-1:2]) + 2 * sum(y[2:-1:2])))


def main():
    checks = []
    def check(id_, ok, evidence):
        checks.append({"id": id_, "pass": bool(ok), "evidence": evidence})

    baseline = read_json(C10 / "00_basis/baseline.json")
    baseline_rows = []
    for name, expected in baseline["source_files"].items():
        actual = sha(REPO / name)
        baseline_rows.append({"path": name, "expected_sha256": expected, "actual_sha256": actual})
        check("F01:" + name, actual == expected, baseline_rows[-1])
    master_path = REPO / "Valveless/C7_Fabrication/01_parameters/master.json"
    master = read_json(master_path)
    common = read_json(C10 / "00_basis/common_parameters.json")
    check("F01:common_C7_hash", common["geometry_sha256"] == sha(master_path), common["geometry_sha256"])
    missing = {k: common.get(k) for k in [
        "actual_fuel_composition", "actual_required_fuel_kg_s", "actual_chamber_pressure_trace",
        "actual_hot_gas_temperature_trace", "actual_tip_metal_temperature_trace"]}
    check("F04:actual_inputs_remain_missing", all(v is None for v in missing.values()), missing)

    # Six connected main-path members only. Cold capped service volume excluded.
    # Independent closed-form volume and axial/arc length, directly from master.
    geom = []
    for name, s in master["gaspath"].items():
        if name == "return_bend":
            length = s["centerline_radius_mm"] * 1e-3 * math.radians(s["angle_deg"])
        else:
            length = abs(s["x1_mm"] - s["x0_mm"]) * 1e-3
        if "inner_diameter_mm" in s:
            r0 = r1 = s["inner_diameter_mm"] * 0.0005
        else:
            r0 = s["inner_diameter_x0_mm"] * 0.0005
            r1 = s["inner_diameter_x1_mm"] * 0.0005
        vol = math.pi * length * (r0*r0 + r0*r1 + r1*r1) / 3
        geom.append({"name": name, "part_id": s["part_id"], "L_m": length,
                     "r0_m": r0, "r1_m": r1, "volume_m3": vol})
    geometry = {"segments": geom, "main_path_volume_m3": sum(x["volume_m3"] for x in geom),
                "main_path_centerline_length_m": sum(x["L_m"] for x in geom),
                "intake_mouth_area_m2": math.pi*(master["gaspath"]["intake_straight"]["inner_diameter_mm"]*0.0005)**2,
                "tail_mouth_area_m2": math.pi*(master["gaspath"]["tail"]["inner_diameter_mm"]*0.0005)**2,
                "scope": "Nominal main-path geometry, bend represented by arc length; no modal/flow amplitude inference; cold capped service stub excluded"}
    check("F05:cold_service_not_injector", master["service_interface"]["working_fuel_injector"] is False,
          master["service_interface"]["role"])

    # C9 finite sampled intervals: the raw intervals are data, merging/coverage
    # and every subset decision below are this implementation's own arithmetic.
    interval_path = C9 / "04_system_simulation/results_r0/robust_intervals_GOK.csv"
    rows = list(csv.DictReader(interval_path.open()))
    valid = {r["sku"]: (float(r["robust_min_g_s"]), float(r["robust_max_g_s"]))
             for r in rows if r["all_scenarios_valid"] == "True"}
    full = union(valid.values())
    subsets = []
    for n in range(1, len(valid)+1):
        for skus in itertools.combinations(sorted(valid), n):
            covered = union(valid[k] for k in skus)
            subsets.append({"skus": list(skus), "union_g_s": covered,
                            "preserves_eligible_union": covered == full,
                            "covers_original_0p15_to1p5": len(covered) == 1 and covered[0][0] <= 0.15 and covered[0][1] >= 1.5})
    preserving = [s for s in subsets if s["preserves_eligible_union"]]
    minimum_n = min(len(s["skus"]) for s in preserving)
    minimum_sets = [s["skus"] for s in preserving if len(s["skus"]) == minimum_n]
    check("F02:minimum_set", minimum_sets == [["B-28-SS", "B-39-SS", "B-55-SS"]], minimum_sets)
    check("F02:original_range_FAIL", not any(s["covers_original_0p15_to1p5"] for s in subsets), full)
    verification = read_json(C9 / "04_system_simulation/results_r0/verification.json")
    check("F02:B20_FAIL_not_erased", verification["all_required_pass"] is False and "B-20-SS" in verification["constant_model_failure_is_not_erased"], verification)

    # Source lineage. These are saved connector text/wrappers, not original
    # publisher HTML/PDF bytes and not a new external-source retrieval.
    source_rows = []
    injector_dir = C9 / "01_injector_catalog"
    ledger = read_json(injector_dir / "SOURCE_LEDGER.json")
    for source in ledger["sources"]:
        entry = {"source_id": source["source_id"], "url": source["url"], "scope": "saved extraction + saved connector wrapper"}
        for field, expected_field in [("page_text", "page_text_sha256"), ("raw_tool_response", "raw_tool_response_sha256")]:
            actual = sha(injector_dir/source[field]); expected = source[expected_field]
            entry[field] = {"path": source[field], "actual_sha256": actual, "expected_sha256": expected}
            check("F03:"+source["source_id"]+":"+field, actual == expected, entry[field])
        source_rows.append(entry)
    hardware_dir = C9 / "02_supply_hardware"
    for source in read_json(hardware_dir / "source_ledger.json"):
        p = hardware_dir / source["page_archive"]
        entry = {"source_id": source["source_id"], "url": source["url"], "page": str(p.relative_to(C9)),
                 "expected_sha256": source["page_text_sha256"], "actual_sha256": sha(p),
                 "raw_wrapper_current_sha256": sha(hardware_dir/source["raw_archive"]),
                 "scope": "saved extracted text; hardware ledger does not declare an original-document byte hash"}
        check("F03:"+source["source_id"]+":page", entry["actual_sha256"] == entry["expected_sha256"], entry)
        source_rows.append(entry)
    catalog = read_json(injector_dir / "air_curves.json")["catalog_records"]
    selected_source_checks = []
    for rec in catalog:
        if rec["sku"] not in ["B-28-SS", "B-39-SS", "B-55-SS"]:
            continue
        expected_bore = {"B-28-SS": 0.028, "B-39-SS": 0.039, "B-55-SS": 0.055}[rec["sku"]]
        t = (injector_dir / ("evidence/pages/okeefe_"+rec["sku"].lower()+".md")).read_text()
        point_section = t.split("## Air Flow at Pressure - Standard Cu. Ft. Per Hour (SCFH)", 1)[1].split("## ",1)[0]
        import re
        extracted = {float(p):float(q) for p,q in re.findall(r"([0-9.]+) psig: ([0-9.]+)", point_section)}
        table_equal = len(extracted) == 14 and all(extracted[p["pressure_psig"]] == p["air_scfh"] for p in rec["flow_points"])
        ok = (rec["bore_in"] == expected_bore and math.isclose(rec["bore_mm"], expected_bore*25.4, rel_tol=0, abs_tol=1e-14)
              and "303 SS" in t and t.count('1/8" NPT Male') == 2 and "4000 psig" in t
              and "70°F, 14.7 psia" in t and rec["maximum_temperature_C"] is None
              and rec["actual_propane_Cd"] is None and rec["flashback_arrestor_qualification"] is None
              and table_equal)
        row = {"sku": rec["sku"], "bore_mm": rec["bore_mm"], "raw_SCFH_points": extracted,
               "14_points_match_raw_saved_manufacturer_extraction": table_equal,
               "hot_rating": rec["maximum_temperature_C"], "propane_Cd": rec["actual_propane_Cd"],
               "limits": "No numeric hot-assembly rating/propane calibration/flashback approval in reviewed snapshots;4000psig is not a hot derating curve"}
        selected_source_checks.append(row); check("F03:exact_SKU:"+rec["sku"], ok, row)

    # Independent raw endpoint and energy reconstruction of the C9 targeted
    # tank example. This does not rerun its HEOS physical model.
    rawpath = C9 / "03_supply_limits/results/targeted_r0/raw_dt0p5.npz"
    data = np.load(rawpath)
    t = data["time_s"]
    q = 0.0012
    raw_tank = []
    outcome_path = C9 / "03_supply_limits/results/targeted_r0/outcomes_dt0p5.csv"
    outcomes = list(csv.DictReader(outcome_path.open()))
    for group_i, group_id in enumerate(data["case_id"]):
        m = data["m_kg"][:,group_i]; p = data["p_Pa"][:,group_i]
        u = data["U_J"][:,group_i]; h = data["hout_J_kg"][:,group_i]; qdot = data["Qdot_W"][:,group_i]
        heat = simpson_uniform(t, qdot); hout = simpson_uniform(t, q*h)
        delta_u = float(u[-1]-u[0])
        energy_res = abs(delta_u-heat+hout)/max(abs(delta_u),abs(heat),abs(hout),1)
        mass_res = float(max(abs(m-m[0]+q*t)))
        check("F06:C9_raw_mass:"+group_id, mass_res <= 1e-9, mass_res)
        check("F06:C9_raw_energy:"+group_id, energy_res <= 0.001, energy_res)
        for out in [r for r in outcomes if r["group_id"] == group_id]:
            # GOK p>=pd+1.5bar interpreted using nominal setting, as C9 did.
            threshold = float(out["outlet_setpoint_bar_g_assumed"])*1e5 + common["ambient_p_Pa_abs"] + 150000
            lower = np.flatnonzero(p <= threshold)
            cross = None
            if len(lower):
                i = int(lower[0])
                cross = float(t[i]) if i == 0 else float(t[i-1]+(threshold-p[i-1])/(p[i]-p[i-1])*(t[i]-t[i-1]))
            margin = float(p[-1]-threshold)
            stored_cross = float(out["first_pressure_crossing_s"]) if out["first_pressure_crossing_s"] else None
            row={"group_id":str(group_id),"sku":out["sku"],"m600_kg":float(m[-1]),"p600_Pa_abs":float(p[-1]),
                 "threshold_Pa_abs":threshold,"margin_Pa":margin,"crossing_s":cross,
                 "mass_max_abs_residual_kg":mass_res,"Qin_Simpson_J":heat,"Hout_Simpson_J":hout,
                 "deltaU_J":delta_u,"energy_dynamic_relative_residual":energy_res,
                 "scope":"Prescribed withdrawal raw ledger; threshold after crossing is diagnostic, not actual delivered flow;zero upstream loss;pd assumption unresolved"}
            raw_tank.append(row)
            check("F04:C9_pressure_threshold:"+group_id+out["sku"], abs(threshold-float(out["required_cylinder_bar_abs"])*1e5)<1e-6, row)
            check("F06:C9_margin:"+group_id+out["sku"], abs(margin-float(out["P600_margin_bar"])*1e5)<1e-6, row)
            check("F06:C9_crossing:"+group_id+out["sku"], (cross is None and stored_cross is None) or (cross is not None and stored_cross is not None and abs(cross-stored_cross)<1e-8), row)

    result = {"schema":"C10-independent-baseline-raw-audit-v1","utc":datetime.now(timezone.utc).isoformat(),
              "implementation_sha256":sha(__file__),"primary_functions_imported":False,
              "inputs":{"baseline_sha256":sha(C10/"00_basis/baseline.json"),"common_sha256":sha(C10/"00_basis/common_parameters.json"),
                        "C9_intervals_sha256":sha(interval_path),"C9_targeted_raw_sha256":sha(rawpath)},
              "baseline_hashes":baseline_rows,"actual_missing_inputs":missing,"geometry":geometry,
              "C9_intervals":{"valid":valid,"eligible_union":full,"minimum_preserving_sets":minimum_sets,"all_subsets":subsets,
                              "original_range_result":"FAIL_RETAINED","scope":"Finite72scenario tunable-setting intervals; not fixed-setting or actual demand guarantee"},
              "source_lineage":source_rows,"selected_exact_source_checks":selected_source_checks,
              "C9_targeted_raw_reconstruction":raw_tank,
              "budget_arithmetic_examples_KRW":{"partial7p1L":380996+46010+65230,"partial12L":380996+46010+96580,
                    "complete_landed_total":None,"actual_quote":False},
              "checks":checks,"all_required_checks_pass":all(c["pass"] for c in checks),
              "execution_status":"RUN_COMPLETED","numerical_status":"PASS" if all(c["pass"] for c in checks) else "FAIL",
              "model_status":"GEOMETRY_AND_STORED_C9_LEDGER_ONLY; SHARED_SOURCE_AND_EOS_LIMITATIONS",
              "experimental_status":"NOT_RUN","actual_engine_validated":False}
    out = HERE/"raw"/"baseline_raw_audit.json"; out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps({"output":str(out),"checks":len(checks),"failed":[c["id"] for c in checks if not c["pass"]],
                      "geometry":geometry,"minimum_sets":minimum_sets,"raw_tank_summary":[{k:r[k] for k in ["group_id","sku","margin_Pa","crossing_s","energy_dynamic_relative_residual"]} for r in raw_tank]},ensure_ascii=False,indent=2))
    raise SystemExit(0 if result["all_required_checks_pass"] else 1)


if __name__ == "__main__":
    main()
