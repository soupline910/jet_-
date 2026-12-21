#!/usr/bin/env python3
"""Independent audit of source-backed C3 artifacts. Standard library only.

Writes only beneath 05_validation. Never launches a solver or changes team cases.
Run after team artifacts are stable. Missing outputs remain pending, never PASS.
"""
from pathlib import Path
import csv
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from independent_cfd import audit_all as cfd_audit
from independent_structure import audit_all as structure_audit, audit_regressions
from independent_dynamics import audit as dynamics_audit
from audit_paths import find_repo

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
REPO = find_repo(ROOT)
REVIEWED = set()


def read(path):
    path = Path(path)
    text = path.read_text(errors='replace')
    REVIEWED.add(path)
    return text


def read_json(path):
    return json.loads(read(path))


def baseline():
    m, v, t, crr, cda, rho, g = 30., 15., 600., .02, .30, 1.225, 9.81
    rolling = crr * m * g
    drag = .5 * rho * cda * v*v
    force = rolling + drag
    c2 = read_json(REPO/'Turbojet/C2_Engineering/02_cycle/conditional_case_A.json')
    a = c2['points'][0]
    f = a['fuel_air_ratio']
    ma = a['air_mass_flow_kg_s']
    mf = ma*f
    mh = ma+mf
    area_c1 = math.pi*.051**2
    area_a = math.pi*(a['nozzle_equivalent_round_diameter_mm']*.001)**2/4
    cp, rg = c2['inputs']['gas_cp_J_kgK'], c2['inputs']['gas_constant_J_kgK']
    gamma = cp/(cp-rg)
    pr = a['Pt7_Pa']/a['exit_static_pressure_Pa']
    te = a['Tt5_K']*pr**(-(gamma-1)/gamma)
    ue = math.sqrt(2*cp*(a['Tt5_K']-te))
    stress = (3+.33)/8*2700.*(2*math.pi*30000/60)**2*.07**2
    return {
        'assumed_cart': {'mass_kg':m,'speed_m_s':v,'hold_s':t,'Crr':crr,'CdA_m2':cda,'rho_kg_m3':rho},
        'independent_load': {'rolling_N':rolling,'drag_N':drag,'hold_force_N':force,'cart_power_W':force*v,'constant_mass_hold_work_J':force*v*t,'hold_distance_m':v*t,'kinetic_energy_J':.5*m*v*v},
        'C2_conditional_A_arithmetic': {
            'not_engine_validation': True, 'gamma':gamma,'fuel_flow_kg_s':mf,
            'fuel_600s_kg':mf*t,'hot_flow_kg_s':mh,'mass_closure_kg_s':mh-a['hot_gas_mass_flow_kg_s'],
            'static_exit_T_from_total_K':te,'exit_velocity_from_enthalpy_m_s':ue,
            'exit_T_difference_K':te-a['exit_static_temperature_K'],
            'exit_velocity_difference_m_s':ue-a['exit_velocity_m_s'],
            'net_momentum_thrust_N':mh*ue-ma*v,
            'thrust_difference_N':mh*ue-ma*v-a['net_thrust_N'],
            'fuel_LHV_power_W':mf*c2['inputs']['fuel_LHV_J_kg'],
            'compressor_power_W':ma*a['compressor_work_J_per_kg_air'],
            'cart_to_fuel_power_ratio':force*v/(mf*c2['inputs']['fuel_LHV_J_kg'])},
        'independent_geometry': {'C1_exit_area_m2':area_c1,'conditional_A_area_m2':area_a,'C1_to_conditional_A_area_ratio':area_c1/area_a,'C1_cone_free_inlet_x_m':.551,'C1_cone_free_inlet_radius_m':.06298421052631579,'C1_exit_radius_m':.051},
        'independent_solid_disc': {'scope':'thin solid plane-stress reference only','R_m':.07,'rho_kg_m3':2700,'nu':.33,'rpm':30000,'centre_stress_Pa':stress,'rim_radial_stress_Pa':0.,'allowable_rpm':None}
    }


def main():
    OUT.mkdir(exist_ok=True)
    audit = {'schema_version':1,'audit_utc':datetime.now(timezone.utc).isoformat(),
             'scope':'Independent limited-solver verification and original-requirement scope audit; not full-engine validation',
             'original_requirements_verdict':'UNPROVEN', 'baseline':baseline(), 'team_artifacts':{}}
    geometry=read_json(OUT/'independent_geometry.json')
    cfd=cfd_audit(ROOT,read)
    structure=structure_audit(ROOT,read)
    regressions=audit_regressions(ROOT,read)
    for name,value in (('independent_cfd.json',cfd),('independent_structure.json',structure),('independent_structure_regressions.json',regressions)):
        (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    dynamics=dynamics_audit(ROOT,read)
    dynamics['independent_scipy_replay']=read_json(OUT/'independent_dynamics.json')['independent_scipy_replay']
    replay=read_json(OUT/'solver_replay.json')
    audit['independent_checks']={'saved_geometry':geometry,'cfd':cfd,'structure':structure,'structure_regressions':regressions,'dynamics':dynamics,'solver_replay':replay}
    variant=None
    if (OUT/'independent_variant.json').exists():
        variant=read_json(OUT/'independent_variant.json')
        audit['independent_checks']['local_geometry_variant']=variant
        for rel in ('variant_change_audit.json','regression_corrected_pass.json','regression_original_expected_fail.json','existing17_corrected.json'):
            p=ROOT/'01_geometry/corrected_variant'/rel
            if p.exists():read(p)
        REVIEWED.add(ROOT/'01_geometry/corrected_variant/C3_local_fuel_clearance.blend')
    if (OUT/'portability_check.json').exists():audit['portability']=read_json(OUT/'portability_check.json')
    audit['team_artifacts']={
      '01_geometry':{'status':'VERIFIED_SAVED_GEOMETRY_WITH_LIMITS','scope':'Saved concept mesh endpoints,24 inward-wound symbolic blades and two sample overlap witnesses independently confirmed'},
      '02_cfd':{'status':'REPRODUCED_WITH_UNRESOLVED_GRID_ERROR','scope':'Six downstream nonreacting slip-wall wedge cases; D33 rho-U-area vs phi mismatch4.895% at finest successful grid'},
      '03_structure':{'status':'NUMERICALLY_VERIFIED_LIMITED_LINEAR_ELASTIC_DISC','scope':'Six thin benchmark and five C1 rear-disc cases plus unit/axis regressions; no allowable RPM'},
      '04_dynamics':{'status':'NUMERICALLY_VERIFIED_DEMAND_SIDE_MODEL','scope':'Force input and ideal speed hold; no available-engine or physical-control evidence'}}
    req = read(REPO/'Turbojet/C2_Engineering/integration/requirements_matrix.csv')
    audit['C2_requirements'] = list(csv.DictReader(req.splitlines()))
    cost = read_json(REPO/'Turbojet/C2_Engineering/05_cost_sourcing/results.json')['original_diy']
    audit['unresolved_cost']={k:cost[k] for k in ('confirmed_new_purchase_or_outsource_price_rows','full_cash_total_krw','unquoted_required_count','unquoted_conditional_count')}
    control = read_json(REPO/'Turbojet/C2_Engineering/06_controls_tests/results.json')
    audit['unresolved_control']={'actual_physical_evidence':control['actual_physical_evidence'],'qualification_evidence_status':control['qualification_evidence_status']}
    audit['cfd_grid_diagnostics']=[]
    for name in ('C1_downstream_D102','hypothetical_D33'):
        cs=sorted((c for c in cfd if name in c['case']),key=lambda c:c['cells'])
        vals=[c['history_last_saved'][-1]['outlet']['full_flow_by_face_area_kg_s'] for c in cs]
        audit['cfd_grid_diagnostics'].append({'shape':name,'cells':[c['cells'] for c in cs],
          'directional_refinement_ratios':[math.sqrt(cs[i+1]['cells']/cs[i]['cells']) for i in range(len(cs)-1)],
          'full_circle_mdot_kg_s':vals,'last_grid_change_fraction':vals[-1]/vals[-2]-1,
          'last_rho_U_A_vs_phi_fraction':cs[-1]['history_last_saved'][-1]['outlet']['rho_U_area_vs_phi_relative_difference'],
          'formal_GCI_or_discretization_uncertainty_established':False})
    audit['structure_grid_diagnostics']=[]
    for prefix in ('verify_solid_cps8_n','verify_annulus_a8_cps8_n','c1_backplate_64gon_3d_n'):
        group=sorted((s for s in structure if s['name'].startswith(prefix) and (prefix!='c1_backplate_64gon_3d_n' or s['name'].endswith('_60000'))),key=lambda s:s['input_elements'])
        audit['structure_grid_diagnostics'].append({'group':prefix,'elements':[s['input_elements'] for s in group],
          'nodes':[s['input_nodes'] for s in group],'vm_max_MPa':[s['maximum_nodal_vm_MPa'] for s in group],
          'rim_ur_mm':[s['rim_ur_mean_mm'] for s in group],
          'sr_st_RMSE_relative_to_peak':[s['sr_st_RMSE_relative_to_peak'] for s in group],
          'maximum_stress_last_change_fraction':group[-1]['maximum_nodal_vm_MPa']/group[-2]['maximum_nodal_vm_MPa']-1})
    # Read the report, generating input source, provenance and actual failure logs
    # in addition to the raw input/results parsed above. Hashes enumerate every
    # text source actually loaded by this independent audit.
    for name in ('01_geometry','02_cfd','03_structure','04_dynamics'):
        for filename in ('report_KO.md','sources.md','results.json'):
            p=ROOT/name/filename
            if p.exists():read(p)
    for rel in (
      '01_geometry/audit.py','01_geometry/blender_audit.log','01_geometry/realmesh_audit.json',
      '01_geometry/fuel_lumen_obstruction_probe.json','01_geometry/sections.json',
      '02_cfd/generate_cases.py','02_cfd/analyze_results.py','02_cfd/grid_results.csv',
      '02_cfd/tools/installation.json','02_cfd/tools/foam_env.sh','02_cfd/log.end_to_end_reproduction',
      '02_cfd/cases/C1_downstream_D102/80x24/log.attempt01_uniformInitial',
      '02_cfd/cases/C1_downstream_D102/80x24/log.attempt02_mappedInitial',
      '02_cfd/cases/C1_downstream_D102/80x24/log.attempt03_reducedRelaxation',
      '02_cfd/failed_reproductions/functionObjects_sha1/log.failure_reproduced',
      '03_structure/scripts/rotor_fea.py','03_structure/scripts/verify_and_plot.py',
      '03_structure/verification_checks.json','03_structure/tools/installation.json',
      '03_structure/sources/debian_package_verification.json','03_structure/INSTALL_KO.md',
      '04_dynamics/model.py','04_dynamics/run.py','04_dynamics/verification.py',
      '04_dynamics/logs/pip_download.log','04_dynamics/logs/pip_install.log','04_dynamics/logs/run_stdout.json','04_dynamics/logs/run_stderr.log'):
        p=ROOT/rel
        if p.exists():read(p)
    for p in OUT.glob('*.py'):REVIEWED.add(p)
    for p in (OUT/'run_validation.sh',OUT/'independent_geometry.log',OUT/'replay_solvers.log',OUT/'independent_variant.log',OUT/'independent_debian_signature.log',OUT/'report_KO.md',OUT/'validation_matrix.csv'):
        if p.exists():read(p)
    for p in (OUT/'solver_replay').rglob('*.log'):read(p)
    packages=[]
    def digest(p):
        REVIEWED.add(p)
        return hashlib.sha256(p.read_bytes()).hexdigest()
    for item in read_json(ROOT/'02_cfd/tools/installation.json'):
        p=ROOT/'02_cfd/tools/downloads'/Path(item['url']).name
        observed=digest(p)
        packages.append({'package':item['package'],'sha256_recomputed':observed,'matches_saved_official_index':observed==item['expected_sha256']})
    ccx_packages=read_json(ROOT/'03_structure/sources/debian_package_verification.json')
    for item in ccx_packages['packages']:
        p=ROOT/'03_structure/tools/packages'/Path(item['Filename']).name
        observed=digest(p)
        packages.append({'package':item['Package'],'sha256_recomputed':observed,'matches_saved_official_index':observed==item['SHA256']})
    signed_release=read(ROOT/'03_structure/sources/debian_bookworm_Release')
    indexfile=ROOT/'03_structure/sources/debian_bookworm_Packages.xz'
    import re
    expected_index=re.search(r'([a-f0-9]{64})\s+\d+\s+main/binary-amd64/Packages.xz\s*$',signed_release,re.M)[1]
    audit['package_provenance']={'recomputed_packages':packages,'CalculiX_index_hash_matches_signed_Release':digest(indexfile)==expected_index,
      'independent_signature_log':'independent_debian_signature.log','signature_scope':'gpg --verify against installed Debian archive keyring returned0; Good signatures observed; no personal web-of-trust certification asserted'}
    sig=read_json(OUT/'independent_debian_signature.json')
    sigmatch=(sig['returncode']==0 and sig['good_signatures_observed']>0 and sig['signed_Release_sha256']==digest(ROOT/'03_structure/sources/debian_bookworm_Release') and sig['signature_sha256']==digest(ROOT/'03_structure/sources/debian_bookworm_Release.gpg'))
    audit['package_provenance']['independent_signature_record_matches_current_sources']=sigmatch
    REVIEWED.update((REPO/'Turbojet/03_turbojet_concept.blend',Path(dynamics['scipy_provenance']['wheel']),ROOT/'03_structure/tools/root/usr/bin/ccx',ROOT/'02_cfd/tools/openfoam/usr/bin/rhoSimpleFoam'))
    # Numerical criteria below are implementation diagnostics only.
    assertions={
      'geometry_source_hash_unchanged':geometry['source_sha256_before']==geometry['source_sha256_after']==hashlib.sha256((REPO/'Turbojet/03_turbojet_concept.blend').read_bytes()).hexdigest(),
      'six_CFD_cases_normal_and_mesh_OK':len(cfd)==6 and all(c['normal_End'] and c['mesh_OK'] for c in cfd),
      'CFD_phi_mass_closure_below_1e-6':all(c['history_last_saved'][-1]['mass_imbalance_fraction']<1e-6 for c in cfd),
      'CFD_convective_h0_closure_below_1e-6':all(c['history_last_saved'][-1]['convective_total_energy_imbalance_fraction']<1e-6 for c in cfd),
      'FEA_main_cases_raw_csv_match_below_1e-8':all(s['raw_frd_vs_team_csv_max_abs_numerical_difference']<1e-8 for s in structure),
      'FEA_main_cases_reaction_error_below_1e-3':all(max(c['relative_error'] for c in s['symmetry_plane_reaction_checks'].values())<1e-3 for s in structure),
      'dynamics_raw_csv_speed_error_below_1e-7':all(c['max_raw_csv_speed_error_m_s']<1e-7 for c in dynamics['constant_force'].values()),
      'dynamics_raw_csv_distance_error_below_1e-6':all(c['max_raw_csv_distance_error_m']<1e-6 for c in dynamics['constant_force'].values()),
      'dynamics_wheel_hash_matches_record':dynamics['scipy_provenance']['matches_saved_pypi_record'],
      'scipy_independent_rhs_replay_normal':dynamics['independent_scipy_replay']['normal_success'],
      'downloaded_package_hashes_match_official_records':all(p['matches_saved_official_index'] for p in packages),
      'CalculiX_index_matches_signed_Release':audit['package_provenance']['CalculiX_index_hash_matches_signed_Release'],
      'Debian_signature_verified_and_matches_current_sources':sigmatch}
    if variant is not None:assertions['derived_local_geometry_checks_true']=variant['all_local_checks_true']
    if 'portability' in audit:assertions['relocated_path_lookup_checks_true']=audit['portability']['all_passed']
    audit['implementation_diagnostic_assertions']=assertions
    audit['implementation_diagnostic_assertions_all_true']=all(assertions.values())
    audit['diagnostic_criteria_limit']='These are numerical implementation checks, not original requirement or hardware acceptance criteria. No CFD grid-independence assertion is made.'
    # Explicitly reviewed audit code and plan are included, generated outputs excluded.
    REVIEWED.update((Path(__file__),OUT/'validation_plan_KO.md'))
    (OUT/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
    with (OUT/'reviewed_files_sha256.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(('path','bytes','sha256'))
        for p in sorted(REVIEWED):
            b=p.read_bytes();w.writerow((str(p),len(b),hashlib.sha256(b).hexdigest()))
    print(json.dumps({'original_requirements_verdict':audit['original_requirements_verdict'],'independent_load':audit['baseline']['independent_load'],'reviewed_files':len(REVIEWED),'implementation_diagnostics':assertions,'team_status':{k:v['status'] for k,v in audit['team_artifacts'].items()}},ensure_ascii=False,indent=2))
    if not all(assertions.values()):raise SystemExit('A numerical implementation diagnostic failed; inspect audit.json')


if __name__=='__main__':
    main()
