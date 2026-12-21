"""Extra fixed-geometry audits and uncalibrated annulus-pressure sensitivity.

This does not replace the common-reservoir cycle API. It exposes how the actual
3mm inner feed can change the target air splits before a cold-flow calibration.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import combustor_model as m


def annulus_case(mdot, Pt, Tt, config, entry_K, darcy_f, depletion_weight):
    c = m._config(config)
    base = m.cold_network(mdot, Pt, Tt, c)
    if not base["admissible"]:
        return {"admissible": False}
    g = c["geometry"]
    pl = base["plenum"]
    pup, tup, rho = pl["p_Pa"], pl["T_K"], pl["rho_kg_m3"]
    inner_r0, inner_r1 = g["plenum_inlet_inner_radius_m"], g["inner_liner_inner_radius_m"]
    outer_r0, outer_r1 = g["outer_liner_outer_radius_m"], g["plenum_inlet_outer_radius_m"]
    if inner_r0 >= inner_r1 or outer_r0 >= outer_r1:
        return {"admissible": False,
                "reason": "Branch feed topology not defined by these dimensions; do not infer a zero baseline passage from the new candidate inner boundary"}
    groups = {surface: [r for r in m.port_table(c) if r["surface"] == surface]
              for surface in ("dome", "inner", "outer")}
    areas = {"inner": math.pi * (inner_r1 ** 2 - inner_r0 ** 2),
             "outer": math.pi * (outer_r1 ** 2 - outer_r0 ** 2)}
    dh = {"inner": 2 * (inner_r1-inner_r0), "outer": 2 * (outer_r1-outer_r0)}
    length = g["x_liner_end_m"] - g["x_dome_end_m"]
    coefficients = {surface: 1 + entry_K + darcy_f * length / dh[surface] * depletion_weight
                    for surface in ("inner", "outer")}
    cda = {surface: sum(r["CdA_m2"] for r in rows) for surface, rows in groups.items()}

    def branch_flow(surface, pg):
        lo, hi = 0.0, cda[surface] * m.orifice_flux(pup, tup, pg)
        for _ in range(70):
            flow = (lo + hi) / 2
            q = flow ** 2 / (2 * rho * areas[surface] ** 2)
            pb = max(1.0, pup - coefficients[surface] * q)
            predicted = cda[surface] * m.orifice_flux(pb, tup, pg)
            if flow > predicted:
                hi = flow
            else:
                lo = flow
        flow = (lo + hi) / 2
        q = flow ** 2 / (2 * rho * areas[surface] ** 2)
        return flow, pup - coefficients[surface] * q, q

    lo, hi = 0.0, pup
    target = mdot * (1-c.get("seal_overboard_fraction", .02))
    for _ in range(80):
        pg = (lo + hi) / 2
        dome = cda["dome"] * m.orifice_flux(pup, tup, pg)
        inner, _, _ = branch_flow("inner", pg)
        outer, _, _ = branch_flow("outer", pg)
        if dome + inner + outer > target:
            lo = pg
        else:
            hi = pg
    pg = (lo + hi) / 2
    inner, pi, qi = branch_flow("inner", pg)
    outer, po, qo = branch_flow("outer", pg)
    zone_flows = {z: 0.0 for z in ("primary", "mixing", "dilution", "cooling")}
    for surface, pb in (("dome", pup), ("inner", pi), ("outer", po)):
        for row in groups[surface]:
            zone_flows[row["zone"]] += row["CdA_m2"] * m.orifice_flux(pb, tup, pg)
    row = {"admissible": True, "entry_K_assumed": entry_K,
           "Darcy_f_assumed": darcy_f, "flow_depletion_weight_assumed": depletion_weight,
           "equivalent_liner_static_Pa": pg,
           "inner_annulus_area_m2": areas["inner"],
           "outer_annulus_area_m2": areas["outer"],
           "inner_feed_mdot_kg_s": inner, "outer_feed_mdot_kg_s": outer,
           "inner_feed_velocity_proxy_m_s": inner / rho / areas["inner"],
           "outer_feed_velocity_proxy_m_s": outer / rho / areas["outer"],
           "inner_mean_static_Pa": pi, "outer_mean_static_Pa": po,
           "inner_crossflow_dynamic_Pa": qi, "outer_crossflow_dynamic_Pa": qo,
           "mass_residual_kg_s": target-sum(zone_flows.values())}
    row.update({z+"_fraction_of_S4": flow/mdot for z, flow in zone_flows.items()})
    row["seal_overboard_fraction_of_S4"] = c.get("seal_overboard_fraction", .02)
    row["status"] = "uncalibrated branch acceleration+friction sensitivity, not an axial pressure field or test"
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--parameters", type=Path, default=m.ROOT.parent / "shared" / "parameters.json")
    parser.add_argument("--out", type=Path, default=m.ROOT / "results")
    parser.add_argument("--state", type=Path, help="Common S4 reference JSON; omission uses frozen .20kg/s/220kPa/400K sizing reference")
    args = parser.parse_args()
    raw = args.parameters.read_bytes()
    shared = json.loads(raw)
    state = json.loads(args.state.read_text()) if args.state else {"mdot_air_kg_s": .20, "Pt4_Pa": 220000, "Tt4_K": 400,
        "status": "frozen sizing reference NOT matched system state"}
    if state.get("shared_input_sha256") not in (None, hashlib.sha256(raw).hexdigest()):
        raise ValueError("Common state uses different shared parameters")
    args.out.mkdir(exist_ok=True, parents=True)
    all_coordinates = []
    rows = []
    annulus = []
    frozen = {"parameters_sha256": hashlib.sha256(raw).hexdigest(), "annulus_reference_state": state, "variants": {}}
    for variant, v in shared["variants"].items():
        c = v["combustor"]
        g = c["geometry"]
        ports = m.port_table(c)
        for port in ports:
            hole_r = port["diameter_m"] / 2
            if port["surface"] == "dome":
                radius = port["center_radius_m"]
                margin = min(radius-hole_r-g["inner_liner_outer_radius_m"],
                             g["outer_liner_inner_radius_m"]-radius-hole_r)
            else:
                radius = ((g["inner_liner_inner_radius_m"] + g["inner_liner_outer_radius_m"]) / 2
                          if port["surface"] == "inner" else
                          (g["outer_liner_inner_radius_m"] + g["outer_liner_outer_radius_m"]) / 2)
                margin = 2*radius*math.sin(math.pi/port["count"])-port["diameter_m"]
                margin = min(margin, port["x_m"]-hole_r-g["x_dome_end_m"],
                             g["x_liner_end_m"]-port["x_m"]-hole_r)
            if margin <= 0:
                raise ValueError((variant, port["name"], "Hole envelope violates nominal wall", margin))
            rows.append({"variant": variant, "row": port["name"], "surface": port["surface"],
                         "zone": port["zone"], "x_m": port["x_m"], "count_full360": port["count"],
                         "diameter_mm": port["diameter_m"]*1000,
                         "stem_blockage_diameter_mm": port.get("blockage_diameter_m", 0)*1000,
                         "net_geometric_area_mm2": port["geometric_open_area_m2"]*1e6,
                         "Cd_assumed": port["Cd"], "CdA_mm2": port["CdA_m2"]*1e6,
                         "nominal_geometric_margin_mm": margin*1000,
                         "not_manufacturing_tolerance": True})
            for i in range(port["count"]):
                angle = math.radians(port["phase_deg"]+360*i/port["count"])
                normal = ((1, 0, 0) if port["surface"] == "dome" else
                          (0, math.cos(angle), math.sin(angle)) if port["surface"] == "inner" else
                          (0, -math.cos(angle), -math.sin(angle)))
                all_coordinates.append({"variant": variant, "row": port["name"], "hole_index": i,
                    "surface": port["surface"], "zone": port["zone"],
                    "x_m": port["x_m"], "y_m": radius*math.cos(angle), "z_m": radius*math.sin(angle),
                    "air_direction_nx": normal[0], "air_direction_ny": normal[1], "air_direction_nz": normal[2],
                    "diameter_m": port["diameter_m"], "blockage_diameter_m": port.get("blockage_diameter_m",0)})
        frozen["variants"][variant] = {"count_full360": sum(p["count"] for p in ports),
            "net_area_m2": sum(p["geometric_open_area_m2"] for p in ports),
            "CdA_m2": sum(p["CdA_m2"] for p in ports),
            "source": "shared/parameters.json variant.combustor.geometry; areas recomputed from count/diameter/blockage"}
        if variant != "baseline":
            for entry in (0.0, 0.5, 1.0):
                for friction in (0.018, 0.024, 0.040):
                    for depletion in (1/3, 1.0):
                        a = annulus_case(state["mdot_air_kg_s"], state["Pt4_Pa"], state["Tt4_K"], c, entry, friction, depletion)
                        a["variant"] = variant
                        annulus.append(a)
    m.write_csv(args.out / "hole_groups_geometry.csv", rows)
    m.write_csv(args.out / "hole_coordinates_full360.csv", all_coordinates)
    m.write_csv(args.out / "annulus_pressure_sensitivity.csv", annulus)
    minc = frozen["variants"]["minimal_change"]
    perfc = frozen["variants"]["performance_candidate"]
    ratio = perfc["net_area_m2"] / minc["net_area_m2"]
    if not math.isclose(ratio, 1.35, rel_tol=1e-12):
        raise ValueError(("NET performance/minimum area is not frozen 1.35", ratio))
    frozen["performance_minimum_net_area_ratio"] = ratio
    frozen["hole_coordinates_count"] = len(all_coordinates)
    frozen["annulus_model_scope"] = "Sensitivity only. Candidate innerwall41mm/linerID44mm is the actual3mmfeed geometry; baseline central-feed topology is not replaced by this candidate assumption."
    (args.out / "geometry_audit.json").write_text(json.dumps(frozen,indent=2)+"\n")
    states_path = m.ROOT.parent / "02_system" / "results" / "reference_component_states.json"
    if states_path.exists():
        saved_states = json.loads(states_path.read_text())
        if saved_states["shared_input_sha256"] != frozen["parameters_sha256"]:
            raise ValueError("A reference component states use different shared parameters")
        replay = []
        for s in saved_states["states"]:
            c = shared["variants"][s["variant"]]["combustor"]
            r = m.evaluate(s["mdot_air_kg_s"],s["Pt4_Pa"],s["Tt4_K"],s["Tt5_K"],c,
                           cold=s["mode"] == "cold_external_drive")
            replay.append(dict(s, fuel_kg_s=r["fuel_kg_s"], Pt5_Pa=r["Pt5_Pa"],
                hot_mdot_kg_s=r["hot_mdot_kg_s"], leak_mdot_kg_s=r["leak_mdot_kg_s"],
                D_pressure_compatibility=r["admissible"], hole_static_dp_Pa=r["network"].get("hole_delta_p_static_Pa"),
                energy_residual_W=r["energy_balance"]["residual_W"],mass_residual_kg_s=r["mass_balance"]["residual_kg_s"]))
        m.write_csv(args.out / "A_component_states_replay.csv", replay)
    print(json.dumps(frozen,indent=2))


if __name__ == "__main__":
    main()
