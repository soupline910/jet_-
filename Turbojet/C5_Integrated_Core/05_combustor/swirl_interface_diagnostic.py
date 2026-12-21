"""Expose C's retained-swirl state versus D's unproved slow-reservoir state.

This diagnostic does not change either component model or the nominal cycle.
C static pressure used as a transverse reservoir is itself a limiting model;
it is not a substitute for crossflow Cd, turning or measured static recovery.
"""
import hashlib
import json
from pathlib import Path

import combustor_model as model


def run():
    folder = Path(__file__).resolve().parent
    shared_path = folder.parent / "shared" / "parameters.json"
    shared_bytes = shared_path.read_bytes()
    shared = json.loads(shared_bytes)
    input_hash = hashlib.sha256(shared_bytes).hexdigest()
    source = folder.parent / "02_system" / "results" / "results.json"
    source_bytes = source.read_bytes()
    a = json.loads(source_bytes)
    if a["shared_input_sha256"] != input_hash:
        raise ValueError("A results do not match current shared inputs")
    case = next(v for v in a["cases"] if v["summary"]["case_id"] == "C5A_0015")
    raw = case["raw_point"]
    c = raw["up"]["diffuser"]
    d = raw["burner"]["component_result"]
    upstream = c["outlet"]
    assumed = d["network"]["plenum"]
    cfg = shared["variants"]["minimal_change"]["combustor"]
    cpa, _, gas_r = model._properties(cfg)
    pfeed, tfeed = upstream["p_Pa"], upstream["T_K"]
    nominal_liner = d["network"]["equivalent_liner_static_pressure_Pa"]
    cda = sum(r["CdA_m2"] for r in model.port_table(cfg))
    target = d["core_air_mdot_kg_s"]
    fixed_liner_flow = cda*model.orifice_flux(pfeed,tfeed,nominal_liner,cpa,gas_r)
    capacity = cda*model.orifice_flux(pfeed,tfeed,0,cpa,gas_r)
    if target > capacity:
        raise ValueError("Actual-C-static feed proxy exceeds ideal choked capacity")
    low, high = 0.0, pfeed
    for _ in range(110):
        pg = (low+high)/2
        if cda*model.orifice_flux(pfeed,tfeed,pg,cpa,gas_r) > target:
            low = pg
        else:
            high = pg
    solved_liner = (low+high)/2
    exit_static = d["S5_static"]["p_Pa"]
    result = {
        "shared_input_sha256":input_hash,
        "source_path":"../02_system/results/results.json",
        "source_sha256_at_read":hashlib.sha256(source_bytes).hexdigest(),
        "source_case_selector":"cases[summary.case_id=='C5A_0015'].raw_point",
        "C_outlet":upstream,
        "C_plenum_effective_area_m2":c["areas"]["plenum_effective_m2"],
        "D_assumed_slow_plenum":assumed,
        "C_total_Pt_Pa":c["Pt3_Pa"],"C_total_Tt_K":c["Tt3_K"],
        "assumed_static_recovery_gap_Pa":assumed["p_Pa"]-pfeed,
        "assumed_static_recovery_gap_fraction_of_Pt":(assumed["p_Pa"]-pfeed)/c["Pt3_Pa"],
        "assumed_static_temperature_rise_K":assumed["T_K"]-tfeed,
        "assumed_static_enthalpy_rise_J_kg":cpa*(assumed["T_K"]-tfeed),
        "nominal_D_equivalent_liner_static_Pa":nominal_liner,
        "C_feed_minus_nominal_liner_static_Pa":pfeed-nominal_liner,
        "fixed_nominal_liner_forward_port_flow_static_reservoir_proxy_kg_s":fixed_liner_flow,
        "requested_through_air_kg_s":target,
        "C_static_feed_resolved_liner_static_Pa":solved_liner,
        "C_static_feed_resolved_hole_dp_Pa":pfeed-solved_liner,
        "nominal_D_S5_static_Pa":exit_static,
        "C_static_feed_required_axial_static_drop_to_nominal_S5_Pa":solved_liner-exit_static,
        "C_static_feed_compatible_with_nominal_S5_static":solved_liner >= exit_static,
        "momentum_recovery_interface_validated":False,
        "actual_deswirler_in_CAD":False,
        "interpretation":[
            "D's small axial-Mach state assumes most retained tangential kinetic head has become static pressure at nearly unchanged total pressure; no demonstrated recovery device, loss or flow field connects these states.",
            "The D component_compatible flag only tests its own equivalent-orifice and downstream-pressure bookkeeping. It is not an S3-to-S4 angular-momentum/static-recovery compatibility result.",
            "Static-reservoir use of C's actual p/T is a limiting sensitivity. The zero forward result at the nominal liner pressure does not establish actual zero flow or reverse flow; real turning/crossflow may use kinetic head and changes Cd.",
            "Re-solving the gas reservoir from C static feed at fixed flow exposes a negative axial pressure budget against nominal S5. No replacement matched operating point or measured pressure-recovery curve is claimed.",
            "Need measured/resolved residual swirl, plenum static and total pressure profiles, effective area/blockage, hole crossflow Cd, deswirl/turning/mixing losses and liner pressure before using the nominal air distribution as a physical result."
        ]}
    (folder / "results" / "C_to_D_swirl_interface_diagnostic.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
    return result


if __name__ == "__main__":
    run()
