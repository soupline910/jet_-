#!/usr/bin/env python3
"""Similarity audit of a separate source benchmark; never transfers its map."""
import csv
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
raw = (HERE.parent / "shared" / "parameters.json").read_bytes()
config = json.loads(raw)
source = json.loads((HERE / "sources" / "primary_metadata.json").read_text())["hecc_as_manufactured_reference"]
inch = .0254
ref_d = 2 * source["average_exit_radius_in"] * inch
ref_b = source["exit_blade_height_in"] * inch
ref_gap = source["tip_clearance_in"] * inch
ref_m = source["inlet_mass_flow_lbm_s"] * .45359237
ref_u = math.pi * ref_d * source["N_rpm"] / 60
rows=[]
for name,variant in config["variants"].items():
    c=variant["compressor"]
    scale=c["D2_m"]/ref_d
    u=math.pi*c["D2_m"]*c["N_ref_rpm"]/60
    rows.append({"variant":name,"source":"H3 Table3, Sec5.2; reference benchmark only",
                 "reference_D2_m":ref_d,"reference_U2_m_s":ref_u,
                 "diameter_scale":scale,
                 "same_Mach_required_N_rpm":source["N_rpm"]/scale,
                 "same_Mach_similarity_mdot_kg_s":ref_m*scale**2,
                 "same_inlet_conditions_similarity_mdot_at_candidate_U_kg_s":ref_m*scale**2*u/ref_u,
                 "candidate_to_reference_flow_coefficient_ratio_same_inlet_properties":c["mdot_ref_kg_s"]/(ref_m*scale**2*u/ref_u),
                 "Re_ratio_same_inlet_rho_mu":u*c["D2_m"]/(ref_u*ref_d),
                 "candidate_U_over_reference_U":u/ref_u,
                 "reference_b_over_D":ref_b/ref_d,
                 "candidate_b_over_D":c["b2_m"]/c["D2_m"],
                 "reference_gap_over_b":ref_gap/ref_b,
                 "candidate_gap_over_b":c["tip_clearance_m"]/c["b2_m"],
                 "geometrically_scaled_reference_gap_m":ref_gap*scale,
                 "candidate_over_scaled_reference_gap":c["tip_clearance_m"]/(ref_gap*scale),
                 "map_or_efficiency_transfer_permitted":False})
with (HERE / "results" / "reference_similarity_audit.csv").open("w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
(HERE / "results" / "reference_similarity_audit.json").write_text(json.dumps({"config_sha256":hashlib.sha256(raw).hexdigest(),"source_parameters":source,"rows":rows,"limits":"Flow/Re ratios assume identical inlet density, viscosity and gas; no Reynolds correction or map transfer is asserted."},indent=2)+"\n")
print(json.dumps(rows,indent=2))
