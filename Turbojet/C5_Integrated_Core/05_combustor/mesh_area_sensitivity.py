"""Compare circular port areas with E's actual saved-triangle throat areas.

Equivalent circular diameters reproduce measured polygonal open areas only for
this separate flow sensitivity. Authoritative geometry and cycle API are intact.
"""
import copy
import hashlib
import json
import math
from pathlib import Path

import combustor_model as model


def run():
    folder = Path(__file__).resolve().parent
    parameters = folder.parent / "shared" / "parameters.json"
    raw = parameters.read_bytes()
    config = json.loads(raw)
    fingerprint = hashlib.sha256(raw).hexdigest()
    state_path = folder.parent / "02_system" / "results" / "common_state_for_D.json"
    state = json.loads(state_path.read_text())
    if state["shared_input_sha256"] != fingerprint:
        raise ValueError("A common boundary is stale")
    rows, provenance = [], []
    hole_segments = config["geometry"]["mesh"]["hole_segments"]
    regular_polygon_ratio = math.sin(2*math.pi/hole_segments)/(2*math.pi/hole_segments)
    for variant in ("minimal_change", "performance_candidate"):
        path = folder.parent / "06_geometry" / "candidate" / variant / "actual_hole_checks.json"
        evidence = json.loads(path.read_text())
        blend = path.parent / (variant + "_physical_full360.blend")
        if evidence["parameters_sha256"] != fingerprint:
            raise ValueError("E saved-hole checks are stale: " + variant)
        if evidence["source_blend_sha256"] != hashlib.sha256(blend.read_bytes()).hexdigest():
            raise ValueError("E saved-hole checks do not match current BLEND: " + variant)
        if not evidence["all_holes_and_wall_controls_pass"]:
            raise ValueError("E hole or wall-negative control failed: " + variant)
        original = config["variants"][variant]["combustor"]
        altered = copy.deepcopy(original)
        measured = {r["row"]: r for r in evidence["rows"]}
        for port in altered["geometry"]["hole_rows"]:
            row = measured[port["name"]]
            if row["count"] != port["count"]:
                raise ValueError("E hole count mismatch")
            area = row["actual_planar_throat_net_area_m2"]
            stem = port.get("blockage_diameter_m", 0.0)
            port["diameter_m"] = math.sqrt(4*area/(port["count"]*math.pi)+stem*stem)
        args = (state["mdot_air_kg_s"],state["Pt4_Pa"],state["Tt4_K"],state["Tt5_K"])
        nominal = model.evaluate(*args,original)
        polygon = model.evaluate(*args,altered)
        nominal_dp = nominal["network"]["hole_delta_p_static_Pa"]
        polygon_dp = polygon["network"]["hole_delta_p_static_Pa"]
        row = {"variant": variant, "saved_holes_checked": evidence["actual_holes_tested"],
               "nominal_circle_net_area_m2": evidence["nominal_total_circular_area_m2"],
               "actual_saved_triangle_throat_net_area_m2": evidence["actual_total_throat_net_area_m2"],
               "area_relative_difference": evidence["actual_total_throat_net_area_m2"]/evidence["nominal_total_circular_area_m2"]-1,
               "hole_polygon_segments": hole_segments,
               "regular_inscribed_polygon_area_ratio": regular_polygon_ratio,
               "nominal_hole_static_dp_Pa": nominal_dp,"actual_area_hole_static_dp_Pa": polygon_dp,
               "hole_dp_relative_difference": polygon_dp/nominal_dp-1,
               "actual_area_pressure_compatible_necessary_only": polygon["admissible"],
               "maximum_air_fraction_absolute_change": max(abs(nominal["air_split"][z]["fraction_of_S4"]-polygon["air_split"][z]["fraction_of_S4"])
                    for z in nominal["air_split"]),
               "scope": "Saved triangle area sensitivity only; same uncalibrated Cd and common-reservoir assumptions, not additional CFD or physical validation"}
        rows.append(row)
        provenance.append({"variant": variant,"hole_checks_path":str(path.relative_to(folder.parent)),
                           "hole_checks_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                           "physical_blend_sha256":evidence["source_blend_sha256"]})
    model.write_csv(folder / "results" / "saved_mesh_area_sensitivity.csv", rows)
    result = {"shared_parameters_sha256":fingerprint,"common_state":state,"E_evidence":provenance,"results":rows}
    (folder / "results" / "saved_mesh_area_sensitivity.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
    return result


if __name__ == "__main__":
    run()
