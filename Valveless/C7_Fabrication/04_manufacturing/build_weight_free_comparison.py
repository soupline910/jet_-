#!/usr/bin/env python3
"""Weight-free process comparison. Quantities are scenarios, not performance tests."""
import csv
import hashlib
import json
import math
from pathlib import Path

H=Path(__file__).resolve().parent
mf=H.parent/"01_parameters"/"master.json"
m=json.loads(mf.read_text(encoding="utf-8"))
sha=hashlib.sha256(mf.read_bytes()).hexdigest()
p=json.loads((H/"manufacturing_proposal.json").read_text(encoding="utf-8"))
assert p["root_parameter_sha256"]==sha
assert m["user_requirements"]["engine_mass_optimization_required"] is False
cost=p["cost_model_assumptions"]
rho,cp,k=7800.,472.,15.
other_low=sum(cost[key+"_KRW_low_high"][0] for key in ["U_bend_lump_sum","rolling_outsource","TIG_consumables","fixture_material","inspection","delivery"])
other_high=sum(cost[key+"_KRW_low_high"][1] for key in ["U_bend_lump_sum","rolling_outsource","TIG_consumables","fixture_material","inspection","delivery"])
unitlo,unithi=cost["sheet_unit_KRW_per_kg_low_high"]
thickness=[]
texts={
 1.0:{"process":"lowest forming force among compared gauges; thin long tube and small cone need tight heat/fit control","TIG":"greatest burn-through and distortion sensitivity among these candidates as engineering judgment; coupon required","thermal":"lowest areal heat capacity; fastest material thermal response scale only, not measured engine warmup","decision":"R0 superseded; mass saving is not a reason to keep this gauge"},
 1.5:{"process":"middle ground between handling rigidity and small-cone/long-tube forming force; no roller capability is assumed","TIG":"more practical fit/heat-input margin than1.0mm by engineering judgment; actual WPS remains unknown","thermal":"1.5x areal heat capacity and through-wall conduction resistance at same reference properties; no hot-life proof","decision":"R1 provisional selected nominal gauge"},
 2.0:{"process":"stiffer handling, higher forming force and more material; small-end ID39 and long roll equipment require confirmation","TIG":"potentially greater burn-through margin; extra heat/filler can still produce distortion","thermal":"2x areal heat capacity; thicker wall does not monotonically lower thermal stress or improve self-running","decision":"not selected without a material/process quote or defect/thermal evidence that justifies added burden"},
 3.0:{"process":"thicker tube possible only if actual stock/tooling verified; planar cone forcing and bend power rise","TIG":"joint prep/filler/penetration workload increases; no automatic hot reliability","thermal":"3x areal heat capacity; higher transient through-wall gradients possible for fixed heat flux","decision":"uniform3mm sensitivity only; not literal C5 mixed3/4mm wall geometry"},
 4.0:{"process":"highest forming/material burden in this gauge set; no benefit assigned for weight","TIG":"larger penetration/prep demand; shop capability and consumable cost need real quotes","thermal":"4x areal heat capacity; constrained thermal strain is not removed by thickness","decision":"uniform4mm sensitivity only; not literal C5 mixed3/4mm wall geometry"}
}
for t in [1.,1.5,2.,3.,4.]:
 mass=cost["sheet_billable_area_m2"]*t*.001*rho
 row={"normal_t_mm":t,"main_shell_selection":t==m["fabrication"]["wall_nominal_mm"],
      "engine_mass_objective_weight":0,"U_nominal_OD_mm":59+2*t,"U_CLR_over_OD":90/(59+2*t),"U_OD_over_t":(59+2*t)/t,
      "areal_heat_capacity_J_m2K_reference20C":rho*cp*t*.001,
      "through_wall_conduction_resistance_m2K_W_reference20C":t*.001/k,
      "equal_material_local_flat_plate_bending_stiffness_ratio_to1mm":t**3,
      "property_scope":"S01_Table14 constants at20C; ratio/scenario only; no hot shell strength or lifetime prediction",
      "assumed_billable_sheet_area_m2":cost["sheet_billable_area_m2"],"assumed_billable_sheet_mass_kg_for_cost_only":mass,
      "sheet_cost_exVAT_low_high_KRW":[mass*unitlo,mass*unithi],
      "partial_cost_incl10pctVAT_holding_non_sheet_placeholders_unchanged_low_high_KRW":[(mass*unitlo+other_low)*1.1,(mass*unithi+other_high)*1.1],
      "cost_scope":"material-cost sensitivity only; same unquoted U/rolling/inspection placeholders, not a thickness-specific vendor estimate",
      "actual_minimum_wall_mm":None,"actual_metal_temperature_K":None,"measured_thrust_N":None,"demonstrated600s_hot_life":False,
      **texts[t]}
 thickness.append(row)
materials=[
 {"grade":"310S / UNS S31008 / EN1.4845","selected":True,
  "primary_source":"S01 Tables2/14/16/17, fabrication",
  "thermal_oxidation":"manufacturer describes good general and mildly cyclic oxidation resistance;1050C is EN10095 air guidance only",
  "microstructure_limit":"600-900C continuous exposure embrittlement susceptibility; no time/temperature life is assigned to this engine",
  "fabrication":"cold forming and TIG documented; ISO25 20 filler candidate; hot cracking and distortion still require coupons",
  "procurement":"sheet and tube dimensions, minimum order and local availability unknown; current price range is an analyst placeholder only",
  "reason":"provisional balance of documented high-temperature role and practical TIG/sheet route; no claim of best attainable thrust or lowest actual price"},
 {"grade":"304L / EN1.4307 reference","selected":False,
  "primary_source":"C5 preserved304L source ledger/Table7 andTable13 confirmation; supplied reference E/alpha range20-400C only",
  "thermal_oxidation":"no validated oxidation/creep/weld-life operating limit for this pulsejet is available in the adopted304L reference;304H data must not be relabelled304L",
  "fabrication":"standard austenitic sheet/tube TIG and forming candidate; actual procedure still required",
  "procurement":"potential purchasing/consumable simplification is a hypothesis to quote, not verified local stock or lower cost",
  "reason":"can be considered for a separately defined cold prototype; extra thickness does not establish hot oxidation/creep compatibility"},
 {"grade":"253 MA / UNS S30815 / EN1.4835","selected":False,
  "primary_source":"S01 Tables2/14/16/17 andS02 corrosion, welding and bending sections",
  "thermal_oxidation":"stronger published cyclic-oxidation/creep basis than310S in manufacturer test conditions;1150C is air guidance only",
  "microstructure_limit":"continuous600-850C embrittlement susceptibility remains; atmosphere and cold work/heat treatment matter",
  "fabrication":"higher strength can raise forming force; grade-specific filler/heat-treatment and TIG procedure required;253MA heat input/interpass advice is not a310S WPS",
  "procurement":"1.5mm small-lot sheet, exact U tube, matching filler, heat treatment and total quote unknown",
  "reason":"credible upgrade candidate if measured thermal duty calls for it and complete procurement/process quote fits budget; not assumed unobtainable or overpriced"}
]
bends=[
 {"route":"one_continuous_true180_mandrel_return","selected":True,
  "internal_geometry":"ID59 CLR90 angle180, finished centerline length pi*90; no tangent extensions retained",
  "process":"specialist mandrel support/trim/ovality/thickness mapping; actual vendor tooling and price unknown",
  "advantages":"one return part and no apex girth weld; fewer fit-up/inspection/distortion sites by construction",
  "limits":"cannot infer lower total cost or higher thrust; stock, forming strain, minimum wall and heat treatment must be checked"},
 {"route":"two_true90_CLR90_bends","selected":False,
  "internal_geometry":"can reproduce same nominal smooth semicircle only with matchingID/CLR/coplanarity/tangent join atX35 Y0 Z200 and zero added straight",
  "process":"one additional apex girth weld plus fit, purge, root inspection and local distortion control",
  "advantages":"may use a supplier's existing90-degree tooling or stock, but availability/savings are not verified",
  "limits":"standard nominal elbows do not proveCLR90/ID59; internal bead can add a local perturbation; quote must include extra weld and inspection; master revision required before substitution"}
]
out={"schema":"C7_weight_free_fabrication_selection_v1","root_master_revision":m["revision"],"root_master_sha256":sha,
 "user_priority":{"exact_quote":m["user_requirements"]["latest_user_quote"],"engine_mass_weight":0,"fabrication_and_performance_priority":True,"budget_target_KRW":500000,"fuel":None},
 "recommendation":{"normal_main_shell_mm":1.5,"grade":"310S / UNS S31008 / EN1.4845","bend":"single continuous180degree mandrel U","status":"ROOT_SELECTED_PROVISIONAL_NOMINAL_CANDIDATE_NOT_A_DEMONSTRATED_OPTIMUM","selection_basis":"manufacturing margin versus forming/material burden; preserve nominal internal path and avoid an added apex weld","changes_only_after_evidence":["actual exact-U and sheet/rolling quote","purchased lot and minimum finished wall","same-material TIG/cone/U/stub/cap coupons","separate measured gas and metal temperatures and signed pressure duty","functional thrust and600s verification"]},
 "no_performance_guarantee":"Same internal dimensions do not establish identical thermal wall behaviour, self-running, thrust or600s hot life. Those outcomes remain unknown.",
 "thickness_options":thickness,"literal_C5_thick_wall":{"chamber_radial_mm":4,"straight_and_U_radial_mm":3,"cone_radial_wall_mm":"varies3to4; not one constant-normal-gauge sheet","comparison":"retaining literal old external cone surfaces requires a different fabrication route or explicit exterior revision; weight is not used to reject it","actual_price_or_hot_life":None},
 "material_options":materials,"U_options":bends,
 "decision_reversal_conditions":["1.5mm exact-U forming unavailable or unacceptable thinning: reopen stock/gauge/process choice, do not silently accept failure","253MA complete qualified material/process quote within budget plus appropriate measured thermal need: reconsider grade","two90 exact-geometry total quote lower with qualified apex joint: compare then revise master","measured metal temperature/pressure outside310S qualified envelope: reject or redesign regardless of gauge"],
 "evidence_classes":{"geometry_and_reference_scaling":"calculated and reproducible","material_claims":"primary manufacturer sources with their scope","manufacturing_tradeoffs":"engineering judgment requiring coupons and supplier confirmation","costs":"analyst assumptions only, no quote","engine_performance_and_hot_life":"not measured"}}
(H/"weight_free_comparison.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
flat=[]
for r in thickness:
 flat.append({"normal_t_mm":r["normal_t_mm"],"engine_mass_objective_weight":0,"selected":r["main_shell_selection"],"U_OD_mm":r["U_nominal_OD_mm"],"U_CLR_over_OD":r["U_CLR_over_OD"],"U_OD_over_t":r["U_OD_over_t"],"C_areal_reference20C_J_m2K":r["areal_heat_capacity_J_m2K_reference20C"],"R_cond_reference20C_m2K_W":r["through_wall_conduction_resistance_m2K_W_reference20C"],"plate_bending_ratio_sameE":r["equal_material_local_flat_plate_bending_stiffness_ratio_to1mm"],"material_scenario_partial_inclVAT_low_KRW":r["partial_cost_incl10pctVAT_holding_non_sheet_placeholders_unchanged_low_high_KRW"][0],"material_scenario_partial_inclVAT_high_KRW":r["partial_cost_incl10pctVAT_holding_non_sheet_placeholders_unchanged_low_high_KRW"][1],"cost_status":"SCENARIO_ONLY_NON_SHEET_QUOTES_UNCHANGED_AND_UNVERIFIED","hot_life_or_thrust_proven":False})
with (H/"weight_free_thickness_comparison.csv").open("w",encoding="utf-8-sig",newline="") as f:
 w=csv.DictWriter(f,fieldnames=list(flat[0]));w.writeheader();w.writerows(flat)
print(json.dumps({"status":"comparison_written","thicknesses":len(thickness),"materials":len(materials),"U_routes":len(bends),"mass_weight":0,"master":m["revision"]}))
