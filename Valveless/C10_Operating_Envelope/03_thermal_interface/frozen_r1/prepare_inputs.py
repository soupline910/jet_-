#!/usr/bin/env python3
"""Prepare declared sensitivity inputs only; no thermal calculation."""
import hashlib,json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
common_path=ROOT.parent/'00_basis/common_parameters.json'
common=json.loads(common_path.read_text())
shared=common['shared_lance_sensitivity']
defaults={
    "ambient_K":293.15,"initial_K":293.15,"inlet_fuel_K":293.15,
    "on_s":600.0,"end_s":1200.0,"cooling_tau_s":180.0,
    "cold_length_m":0.30,"exposed_length_m":shared['exposed_length_m'],"ID_m":shared['bore_m'],"OD_m":shared['bore_m']+2*shared['wall_m'],
    "mass_flow_kg_s":0.0005,"rho_metal_kg_m3":7800.0,"cp_metal_J_kgK":472.0,
    "k_mode":"tabulated_clamped","k_constant_W_mK":19.0,
    "k_table_K":[293.15,773.15,1073.15],"k_table_W_mK":[15.0,19.0,24.0],
    "fuel_cp_J_kgK":2000.0,"h_internal_W_m2K":200.0,
    "h_cold_W_m2K":8.0,"h_hot_W_m2K":150.0,"h_hot_off_W_m2K":10.0,
    "hot_gas_K":1500.0,"radiating_wall_K":1000.0,"mount_wall_K":1000.0,
    "emissivity_tube":0.8,"cold_hot_view_factor":0.0,
    "shell_contact_W_K":0.1,"block_joint_W_K":10.0,
    "block_capacity_J_K":50.0,"block_area_m2":0.004,"block_h_W_m2K":8.0,
    "block_emissivity":0.3,"block_hot_view_factor":0.0,"block_internal_UA_W_K":0.05,
    "endface_hot_transfer":True,"screen_cold_metal_K":323.15
}
profiles={
 "mild":{"hot_gas_K":1100.0,"radiating_wall_K":800.0,"mount_wall_K":800.0,"h_hot_W_m2K":50.0},
 "central":{"hot_gas_K":1500.0,"radiating_wall_K":1000.0,"mount_wall_K":1000.0,"h_hot_W_m2K":150.0},
 "severe":{"hot_gas_K":1800.0,"radiating_wall_K":1300.0,"mount_wall_K":1300.0,"h_hot_W_m2K":300.0}
}
cases=[]
for profile,p in profiles.items():
 for lc in shared['cold_standoff_length_m']:
  for q in shared['mean_flow_comparison_kg_s']:
   cases.append({"id":f"primary_{profile}_L{round(lc*100):02d}_q{round(q*1e5):03d}","kind":"primary_conditional",**p,"cold_length_m":lc,"mass_flow_kg_s":q})
for q in [.00025,.0005,.0012]:cases.append({"id":f"short_L05_q{round(q*1e5):03d}","kind":"short_challenge","cold_length_m":.05,"mass_flow_kg_s":q})
for profile,p in profiles.items():
 for lc in shared['cold_standoff_length_m']:
  cases.append({"id":f"stagnant_{profile}_L{round(lc*100):02d}","kind":"no_start_no_flow",**p,"cold_length_m":lc,"mass_flow_kg_s":0.0})
extras=[
 ("rad_bypass_F001",{"cold_hot_view_factor":.01,"block_hot_view_factor":.01}),
 ("rad_bypass_F010",{"cold_hot_view_factor":.1,"block_hot_view_factor":.1}),
 ("weak_external_cooling",{"h_cold_W_m2K":.5,"block_h_W_m2K":.5}),
 ("large_mount_heat_bridge",{"shell_contact_W_K":1.0}),
 ("hi50",{"h_internal_W_m2K":50.0}),
 ("hi500",{"h_internal_W_m2K":500.0}),
 ("k15",{"k_mode":"constant","k_constant_W_mK":15.0}),
 ("k24",{"k_mode":"constant","k_constant_W_mK":24.0}),
 ("cp650",{"cp_metal_J_kgK":650.0}),
 ("fuel_cp3000",{"fuel_cp_J_kgK":3000.0}),
 ("ID3_OD6",{"ID_m":.003,"OD_m":.006}),
 ("ID6_OD8",{"ID_m":.006,"OD_m":.008}),
 ("small_cold_block",{"block_capacity_J_K":10.0}),
 ("large_cold_block",{"block_capacity_J_K":200.0}),
 ("low_emissivity",{"emissivity_tube":.2})
]
for name,p in extras:cases.append({"id":name,"kind":"one_factor_conditional",**p})
for lc in shared['cold_standoff_length_m']:
 for q in [0.0,shared['mean_flow_comparison_kg_s'][0]]:
  cases.append({"id":f"adverse_L{round(lc*100):02d}_q{round(q*1e5):03d}","kind":"combined_adverse_conditional",**profiles['severe'],"cold_length_m":lc,"mass_flow_kg_s":q,"cold_hot_view_factor":.1,"block_hot_view_factor":.1,"h_cold_W_m2K":.5,"block_h_W_m2K":.5,"shell_contact_W_K":1.,"block_capacity_J_K":10.})
cases.extend([
 {"id":"long_on_1200s","kind":"duration_sensitivity","on_s":1200.,"end_s":2400.},
 {"id":"slow_soak_900s","kind":"shutdown_boundary_sensitivity","cold_length_m":.1,"mass_flow_kg_s":.00025,"cooling_tau_s":900.,"end_s":3600.}
])
data={"revision":"C10-C-R1","status":"ASSUMED_BOUNDARIES_NOT_ACTUAL_ENGINE", "defaults":defaults,"cases":cases,
 "common_parameters_sha256_at_preparation":hashlib.sha256(common_path.read_bytes()).hexdigest(),
 "source_geometry_status":"shared candidate dimensions, not C7 service-stub/injector dimensions",
 "production":{"dx_m":.005,"dt_s":1.0},
 "convergence":{"sentinel_ids":["primary_central_L10_q025","rad_bypass_F010","adverse_L10_q000"],"dx_m":[.01,.005,.0025],"dt_s":[2.0,1.0,.5],"horizon_end_s":[1200.,2400.],"horizon_peak_absolute_K":1.0},
 "pilot":{"case_id":"primary_central_L10_q025","end_s":30.,"accepted_step_limit":200,"wall_s_limit":180},
 "runtime":{"case_wall_s_limit":1800.,"campaign_wall_s_limit":7200.},
 "gates":{"uniform_K":1e-8,"internal_NTU_K":1e-9,"lumped_relative":.003,"steady_fin_relative":.0025,"energy_relative":1e-6,"energy_step_relative":1e-6,"gas_energy_relative":1e-10,"newton_residual_W_per_node":1e-8,"extrema_K":1e-6,"refinement_absolute_K":1.0,"refinement_relative_rise":.005,"classification_must_agree":True},
 "model_exclusions":["actual autonomous combustion","pressure coupling","reverse hot gas intrusion","seal internal temperatures","creep/fatigue/weld qualification","propane reaction/pyrolysis","trapped gas pressure","post1200s peak guarantee"],
 "input_provenance":{"geometry":"root/feed aligned candidate; not C7 injector","k_rho_cp20":"Outokumpu Therma Table14; k only interpolated through800C then numerically clamped, cp472 and rho7800 held at20C values","cp650_fuelcp_hi_heatBC_views_block":"explicit sensitivity assumptions, not measurements"}}
(ROOT/'inputs.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
print(f"Prepared {len(cases)} conditional cases; no solver run")
