from pathlib import Path
import json, hashlib, datetime, subprocess

r = Path(__file__).resolve().parents[1]
out = r/'07_release'
b = r/'00_basis'
repo = r.parents[1]
def load(p): return json.loads((r/p).read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
paths = {
 'airflow':'01_engine_airflow/results/campaign_r0/gates.json',
 'feed':'02_feed_transient/results_campaign_r2/checks.json',
 'id6':'02_feed_transient/results_id6_r0/checks.json',
 'thermal':'03_thermal_interface/results_campaign_r2/results.json',
 'thermo':'05_combustion_selection/raw/campaign_r2/verification.json',
 'F_airflow':'06_independent/raw/airflow_FEM_audit_r0.json',
 'F_feed':'06_independent/raw/feed_ledger_audit_r2.json',
 'F_id6':'06_independent/raw/id6_raw_difference_audit_r1.json',
 'F_thermal':'06_independent/raw/thermal_ledger_audit_r1.json',
 'F_thermo':'06_independent/raw/thermo_NASA_flux_audit_r2.json',
 'F_connections':'06_independent/raw/connections_documentary_audit_r2.json'}
for k,p in paths.items():
 d=load(p)
 if k.startswith('F_'):
  assert not d.get('failed_checks'), (k,d.get('failed_checks'))
  assert d.get('all_checks_pass') or d.get('numerical_status')=='PASS' or d.get('documentary_consistency_status')=='PASS', (k,list(d))
source_checks=[]
for p,h in load('00_basis/baseline.json')['source_files'].items():
 source_checks.append({'path':p,'expected':h,'actual':sha(repo/p),'unchanged':h==sha(repo/p)})
assert all(x['unchanged'] for x in source_checks)
jobs=[json.loads(p.read_text()) for p in sorted((out/'jobs').glob('*/receipt.json'))]
status={
 'release':'C10-LOCAL-REVIEW-R2','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'git_HEAD':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),
 'execution_status':'RUN_COMPLETED',
 'execution_scope':'Local calculations and evidence package; retained failed attempts are separate job records',
 'numerical_verdict_current_reduced_models':'PASS','model_applicability':'CONDITIONAL_NOT_AN_INTEGRATED_HOT_ENGINE',
 'experimental_status':'NOT_RUN','actual_engine_validated':False,'hot_complete_assembly_released':False,
 'all_required_hardware_gates_pass':False,'actual_required_fuel_kg_s':None,'actual_chamber_pressure_trace':None,
 'actual_hot_temperature_trace':None,'actual_fuel_composition':None,'complete_landed_budget_KRW':None,
 'best_complete_hot_SKU_combination':None,'budget_target_KRW':500000,'engine_mass_used_as_optimization_objective':False,
 'priority_development_candidate':'Composition-verified propane vapor; cold calibrated metering; separate metal lance with verified shielding/thermal interface',
 'C9_restrictor_reference_set':['B-28-SS','B-39-SS','B-55-SS'],
 'ID6_lance_status':'Conditional two-point cold dynamic candidate; B55 own refinements; B39 no own refinement; no integrated hot validation',
 'conditions':{'main_feed':46,'main_feed_refinement':12,'main_feed_within_linear_domain':26,
 'main_feed_outside_linear_domain':20,'ID6_main':2,'ID6_refinement':6,'thermal_primary':62,
 'thermal_refinement_horizon':18,'thermal_project_50C_screen_pass':55,'thermal_project_50C_screen_fail':7,
 'thermal_k_property_clamp_cases':22,'thermo_HP':24,'thermo_variants':72,'thermo_fixed_products':16,'thermo_sonic':8},
 'evidence':{k:{'path':p,'sha256':sha(r/p)} for k,p in paths.items()},
 'retained_failures':['C9 B20 model gates','C9 original arbitrary0.15-1.5g/s full coverage',
 'C10 thermo R0 independent element1e-10 gate','C10 thermo R1 numerical convergence',
 'C10 7 conditional thermal 50C screens','C10 20 main feed linear-domain exclusions',
 'Serialized/path/CLI execution errors preserved in job logs and archived scripts'],
 'prior_baselines':source_checks,
 'resource_receipts':{'jobs':len(jobs),'total_wrapper_wall_s':sum(x['elapsed_wall_s'] for x in jobs),
 'failed_or_controlled_nonzero_jobs':sum(x['exit_code']!=0 for x in jobs),
 'peak_child_RSS_KiB':max(x['child_peak_RSS_KiB'] for x in jobs),'cpu_quota':4,'memory_limit_GiB':16,
 'not_counted':'lightweight source/document builds and agent runtime; wall sum is not total research duration'},
 'external_purchase_message_push_or_autonomous_service':False,'CAD_changed':False}
(out/'RELEASE_STATUS.json').write_text(json.dumps(status,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'status_written':True,'jobs':len(jobs),'wall_s':status['resource_receipts']['total_wrapper_wall_s']}))
