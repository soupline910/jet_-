#!/usr/bin/env python3
"""Read completed results only; apply separate phase mask and make review tables."""
import csv
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
OUT=HERE/"results_r1"

def read_csv(path):
    with path.open() as f:
        return list(csv.DictReader(f))

def write_csv(path,rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

quasi=read_csv(OUT/"quasi_summary.csv")
phase=read_csv(HERE/"phase_validity_supplement.csv")
phase_mask={(r["gas"],float(r["supply_p_over_pref"])):r["gas_state_comparison_mask"]=="True" for r in phase}
fine=[r for r in quasi if int(r["steps_per_cycle"])==1600]
table=[]
for r in fine:
    valid_phase=phase_mask[(r["gas"],float(r["supply_p_over_pref"]))]
    reverse=float(r["reverse_mass_kg"])>0
    conditional=valid_phase and not reverse
    table.append({"gas":r["gas"],"supply_p_over_pref":r["supply_p_over_pref"],"amplitude":r["amplitude"],
                  "stable_gas_phase_mask":valid_phase,"mean_forward_fuel_per_ref_CdA_kg_s":r["mean_forward_fuel"],
                  "mean_reverse_air_per_ref_CdA_kg_s":r["mean_reverse_air"],"net_total_mass_per_ref_CdA_kg_s":r["mean"],
                  "reverse_duration_fraction":r["reverse_duration_fraction"],"choked_duration_fraction":r["choked_duration_fraction"],
                  "AC_RMS_over_reference_flow":r["flow_AC_rms_over_qref"],
                  "conditional_CdA_mm2_per_1g_s_forward_fuel":r["normalized_CdA_mm2_per_1g_s_forward_fuel"] if conditional else None,
                  "status":"CONDITIONAL_SCALE_ONLY_NOT_C7_DEMAND" if conditional else ("UNRELEASED_PHASE_INVALID" if not valid_phase else "UNRELEASED_AIR_REVERSAL"),
                  "flow_is_retained_or_burned_fuel":False})
write_csv(HERE/"conditional_normalized_sizing.csv",table)
plenum=json.loads((OUT/"plenum_summary.json").read_text())
fine_plenum=[r for r in plenum if r["steps_per_cycle"]==1600]
ref=read_csv(OUT/"plenum_refinement.csv")
qref=read_csv(OUT/"quasi_refinement.csv")
summary={"campaign_manifest":json.loads((OUT/"run_manifest.json").read_text()),
         "raw_quasi_count":len(list((OUT/"raw_quasi").glob("*.csv.gz"))),"raw_plenum_count":len(list((OUT/"raw_plenum").glob("*.csv.gz"))),
         "quasi_screening_condition_count":len(fine),"finite_screening_condition_count":len(fine_plenum),
         "quasi_stable_gas_conditions_after_phase_mask":sum(r["stable_gas_phase_mask"] for r in table),
         "quasi_conditional_area_normalizations":sum(r["status"]=="CONDITIONAL_SCALE_ONLY_NOT_C7_DEMAND" for r in table),
         "max_fine_independent_residuals":{key:max(r[key] for r in fine_plenum) for key in ("mass_independent_simpson_residual","energy_independent_simpson_residual","sensible_energy_independent_simpson_residual")},
         "max_all_resolution_algebraic_residuals":{key:max(r[key] for r in plenum) for key in ("mass_algebraic_residual","energy_algebraic_residual","sensible_energy_algebraic_residual")},
         "max_medium_fine_waveform_relative_RMS":max(float(r[key]) for r in ref for key in r if key.startswith("medium_to_fine") and key.endswith("waveform_rel_RMS")),
         "max_quasi_refinement":{key:max(float(r[key]) for r in qref) for key in ("mean_relative_error","AC_rms_relative_error","reverse_fraction_absolute_error","choke_fraction_absolute_error")},
         "min_finite_inlet_pressure_margin_over_pref":min(r["min_ps_minus_p_over_pref"] for r in plenum),
         "min_finite_outlet_pressure_margin_over_pref":min(r["min_p_minus_pb_over_pref"] for r in plenum),
         "max_periodic_mean_drift":max(r["mean_drift_last_vs_previous10"] for r in fine_plenum),
         "max_periodic_AC_RMS_drift":max(r["AC_rms_drift_last_vs_previous10"] for r in fine_plenum),
         "phase_invalid_supply_conditions":[r for r in phase if r["gas_state_comparison_mask"]!="True"],
         "scope":"postprocessing only; all flow rates scale with arbitrary CdA_ref=1e-6m2; no actual C7 demand/setpoint/bore/SKU"}
audit_path=HERE.parent/"06_independent/raw/feed_campaign_audit.json"
independent_report=HERE.parent/"06_independent/REPORT_KO.md"
audit=json.loads(audit_path.read_text())
dop_keys=("separate_DOP853_p_waveform_RMS","separate_DOP853_T_waveform_RMS","separate_DOP853_q_waveform_RMS")
summary["independent_review"]={
    "status":"PASS" if audit["pass"] and audit["failure_count"]==0 else "FAIL",
    "observed_utc":audit["observed_utc"],"failure_count":audit["failure_count"],
    "audit_path":str(audit_path.relative_to(HERE.parent)),"audit_sha256":hashlib.sha256(audit_path.read_bytes()).hexdigest(),
    "report_path":str(independent_report.relative_to(HERE.parent)),"report_sha256":hashlib.sha256(independent_report.read_bytes()).hexdigest(),
    "raw_history_files_reviewed":len(audit["raw_file_hashes"]),
    "raw_history_states_reviewed":sum(r["rows"] for r in audit["raw_file_hashes"]),
    "separate_DOP853_reproductions":len(audit["separate_DOP853_reproductions"]),
    "DOP853_max_p_T_q_waveform_relative_RMS":max(audit["maxima"][k]["value"] for k in dop_keys),
    "DOP853_waveform_relative_RMS_limit":min(audit["maxima"][k]["limit"] for k in dop_keys),
    "maxima":{k:audit["maxima"][k] for k in ("signed_nozzle_raw_normalized_max_error","donor_selector_raw_mismatch","plenum_finest_mass_quadrature","plenum_finest_U_quadrature","plenum_finest_shifted_energy_quadrature",*dop_keys)},
    "algorithm":audit["algorithm"],"independence_limits":audit["dependencies"],
    "scope":"declared numerical model implementation/raw balances PASS; physical C7 performance unverified"}
(HERE/"result_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n")

# A phase-masked companion figure uses only completed raw-summary values.
# Preserve original campaign figure and provide this one for physical comparison.
fig,ax=plt.subplots(figsize=(8,4.5),constrained_layout=True)
for name,label in (("propane","Propane"),("n_butane","n-Butane"),("methane","Methane")):
    rows=[r for r in table if r["gas"]==name and float(r["amplitude"])==.6]
    valid=[r for r in rows if r["stable_gas_phase_mask"]]
    line,=ax.plot([float(r["supply_p_over_pref"]) for r in valid],[float(r["AC_RMS_over_reference_flow"]) for r in valid],"o-",label=label)
    invalid=[r for r in rows if not r["stable_gas_phase_mask"]]
    if invalid:
        ax.scatter([float(r["supply_p_over_pref"]) for r in invalid],[float(r["AC_RMS_over_reference_flow"]) for r in invalid],marker="x",s=85,color=line.get_color(),label="n-Butane: excluded liquid state")
        ax.annotate("Gas-only math point excluded\n300 K, 3 bar: pure n-butane liquid",(3,0),xytext=(2.03,.29),arrowprops={"arrowstyle":"->","color":"gray"},fontsize=8)
ax.set(xlabel="Screening ps / pref (pref=100 kPa scale)",ylabel="Signed gas flow AC RMS / mean-pressure flow",title="Phase-screened gas comparison: prescribed amplitude 0.6 pref")
ax.legend(fontsize=8)
fig.suptitle("No C7 operating point; reverse donor is 600 K air; no mixing/performance inference",fontsize=10)
fig.savefig(HERE/"phase_masked_flow_comparison.png",dpi=150)
plt.close(fig)

paths=[HERE.parent/"00_basis/DESIGN_SCOPE_KO.md",HERE.parent.parent/"C7_Fabrication/01_parameters/master.json",HERE.parent.parent/"C7_Fabrication/05_systems/SYSTEMS_SPEC_KO.md",HERE.parent/"02_injectors/evidence/pages/okeefe_b60.md",HERE.parent/"03_thermochemistry/gas_phase_limits_300K.json",audit_path,independent_report]
ledger={"source_files":[{"path":str(p),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in paths],
        "property_source":json.loads((OUT/"properties.json").read_text()),
        "formula_basis":"direct ideal-gas isentropic continuity/energy derivation in MODEL_PLAN_KO.md; constant cp screening only",
        "catalog_location":"okeefe_b60.md lines72–74 standard reference; lines104–106 SLPM table; lines124–126 generic data status",
        "catalog_url":"https://catalog.okeefecontrols.com/item/precision-metal-orifices-npt-connections/precision-metal-orifices-npt-hex-nipple/b-60-ss",
        "nasa_data_reference":"installed Cantera3.2.0 nasa_gas.yaml description cites NASA TM-4513, https://ntrs.nasa.gov/citations/19940013151; local data read directly, original NASA PDF not read in this task",
        "supplement_script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(HERE/"source_ledger.json").write_text(json.dumps(ledger,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({k:summary[k] for k in ("raw_quasi_count","raw_plenum_count","max_fine_independent_residuals","max_medium_fine_waveform_relative_RMS")},indent=2))
