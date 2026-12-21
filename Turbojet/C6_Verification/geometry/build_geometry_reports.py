#!/usr/bin/env python3
"""Build scoped C6 geometry/material/load evidence and Korean handoff reports."""
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
PACKAGES={'Turbojet':'C5_Integrated_Core','Valveless':'C5_Integrated_Pulsejet','Valved':'C5_Integrated_Pulsejet'}


def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()


def save(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')


def self_intersection_scope(engine,inventory,classifications):
    """Describe only this engine's audited source files and retained pair data."""
    classified_by_model={m['model']:m for m in classifications['models']}
    coverage=[]
    for model in inventory['models']:
        initial=ROOT/model['run_directory']/'fresh_blend.json'
        suffix='_double_unit_scale' if model['scope']=='retained_original' else '_all_bvh_pairs'
        alternate=initial.parent.with_name(initial.parent.name+suffix)/initial.name
        freshpath=alternate if alternate.exists() else initial
        classified=classified_by_model[freshpath.parent.name]
        assert classified['fresh_readback_sha256']==sha(freshpath)
        fresh=json.loads(freshpath.read_text())
        checks=[o['self_intersection_candidate_check'] for o in fresh['mesh_objects']]
        assert all(c['execution']=='COMPLETED' for c in checks)
        total=sum(c['nonadjacent_BVH_overlap_pairs'] for c in checks)
        assert total==sum(o['BVH_candidate_total'] for o in classified['objects'])
        count=sum(o['classified_candidates'] for o in classified['objects'])
        unstored=sum(o['not_saved_candidates'] for o in classified['objects'])
        assert count+unstored==total
        kinds=Counter()
        for obj in classified['objects']:kinds.update(obj['classification_counts'])
        coverage.append({'id':model['id'],'source_scope':model['scope'],'role':model['role'],
            'fresh_evidence':str(freshpath.relative_to(ROOT)),
            'fresh_evidence_sha256':classified['fresh_readback_sha256'],
            'audited_mesh_objects':len(checks),'BVH_candidate_pairs':total,
            'classified_pairs':count,'unstored_pairs':unstored,'classification_counts':dict(kinds)})
    assert len(coverage)==len(classified_by_model)
    candidates=[c for c in coverage if c['source_scope']=='C5_P5_candidate']
    retained=[c for c in coverage if c['source_scope']=='retained_original']
    def counts(rows):
        return (sum(c['classified_pairs'] for c in rows),sum(c['BVH_candidate_pairs'] for c in rows),
                sum(c['unstored_pairs'] for c in rows))
    completed,total,unstored=counts(candidates)
    legacy_done,legacy_total,legacy_unstored=counts(retained)
    fluid='; '.join(f"{c['id']}: {c['classified_pairs']}/{c['BVH_candidate_pairs']} pairs" for c in candidates if c['role']=='fluid')
    scope=(f"{engine} local candidate coverage: {len(candidates)} files, "
        f"{sum(c['audited_mesh_objects'] for c in candidates)} mesh objects; "
        f"{completed}/{total} nonadjacent BVH candidate pairs classified, {unstored} unstored. "
        f"Local fluid files: {fluid}. Retained original coverage is separate: {len(retained)} file(s), "
        f"{legacy_done}/{legacy_total} pairs classified, {legacy_unstored} unstored. "
        "Contact/precision ambiguities remain unclassified; no comprehensive solid-overlap PASS.")
    return {'execution':'COMPLETED','numerical':'NOT_ASSESSED','evidence':'intersection_classification.json',
        'evidence_sha256':sha(ROOT/engine/'C6_Verification/geometry/intersection_classification.json'),
        'scope':scope,'candidate_coverage':candidates,'retained_original_coverage':retained,
        'limits':{'BVH_epsilon_m':0.0,'classification_distance_epsilon_m':classifications['declaration']['distance_epsilon_m'],
            'classification_area_floor_m2':classifications['declaration']['area_floor_m2'],
            'source_vertex_adjacent_pairs_excluded':True,
            'inter_object_solid_overlap_in_this_audit':False,
            'scope_note':'Per-object broadphase plus stored triangle-pair classification. Shared geometric vertices, edge/tolerance contacts and solid penetration volumes are not resolved by this audit; zero candidates is not a physical geometry PASS.'}}


def main():
    for engine,package in PACKAGES.items():
        base=ROOT/engine/'C6_Verification/geometry';old=ROOT/engine/package
        inv=json.loads((base/'model_inventory.json').read_text());params=json.loads((ROOT/inv['parameters_path']).read_text())
        summary=json.loads((base/'geometry_summary.json').read_text());gap=json.loads((base/'feature_gap_checks.json').read_text())
        classifications=json.loads((base/'intersection_classification.json').read_text())
        sampling_reports=[]
        for f in sorted((base/'region_sampling').glob('*/results.json')) if (base/'region_sampling').exists() else []:
            sampling_reports.append({'path':str(f.relative_to(ROOT)),'sha256':sha(f),'results':json.loads(f.read_text())})
        coupon_result_path=ROOT/'Turbojet/C6_Verification/geometry/structure/coupon_attempts/syntax_nset_wrap/independent_coupon_results.json'
        coupon_results=json.loads(coupon_result_path.read_text()) if coupon_result_path.exists() else None
        sampling_summary=[]
        for q in sampling_reports:
            r=q['results'];sampling_summary.append({'id':r['id'],'evidence':q['path'],'evidence_sha256':q['sha256'],
                'execution':r['execution'],'numerical':'INSUFFICIENT','model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE',
                'gas_face_offset_samples':r['gas_normal_offset_counts'].get('gas_face_offset_samples',0),
                'jointly_confirmed_gas_metal_overlap_points':r['gas_normal_offset_counts'].get('sampled_gas_metal_overlap',0),
                'ambiguous_gas_samples':r['gas_normal_offset_counts'].get('containment_ambiguous',0),
                'wall_plus_not_confirmed_metal_samples':r['gas_normal_offset_counts'].get('wall_plus_not_confirmed_inside_metal',0),
                'physical_inward_samples':r['solid_inward_sample_counts'].get('inward_samples',0),
                'sampled_solid_overlap_points':r['solid_inward_sample_counts'].get('sampled_solid_overlap',0),
                'physical_parts':len(r['solid_objects']),
                'scope':'All face centroids/3 offsets against all parts, finite sample diagnostic only. Uncertain tangencies and full volumetric complement are not PASS.'})
        save(base/'region_sampling_summary.json',{'engine':engine,'execution':'COMPLETED' if sampling_summary else 'TOOL_BLOCKED',
            'numerical':'INSUFFICIENT' if sampling_summary else 'NOT_ASSESSED','model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE',
            'cases':sampling_summary,'input_geometry_missing':False,'full_volumetric_partition_performed':False,
            'prerequisite_verification_missing':[] if sampling_summary else ['Reliable containment interpretation for source coordinate-degenerate/intersecting Turbojet surfaces'],
            'resource_admission_denied':False,
            'scope':'Supplied geometry was audited. Exact global complement/overlap/minimum-gap and semantic wall/contact partition remain unfinished verification.'})
        reports={}
        for row in summary['models']:
            reports[row['id']]=json.loads((ROOT/row['report']).read_text())
        # Source ledgers identify inspected bytes; archived claims remain source
        # statements, not results of a rerun of those producer tools.
        source_paths=[ROOT/'README.md',ROOT/engine/'README.md',old/'README_KO.md',old/'DESIGN_REVIEW_KO.md',
            old/'08_integration/gate_results.json',old/'08_integration/UNRESOLVED_AND_TESTS_KO.md',old/'shared/parameters.json',
            old/'06_geometry/README_KO.md',old/'06_geometry/FINAL_GEOMETRY_VERIFICATION.json',old/'06_geometry/report_KO.md',
            ROOT/'ThreeJS/README.md',ROOT/'ThreeJS/assets/engine_catalog.json',ROOT/'Shared/ReviewData/README_KO.md',
            ROOT/'Shared/ReviewData/index.json',ROOT/'Shared/ReviewData/restore_raw.py',ROOT/'Shared/ReviewData'/engine/'manifest.json']
        if engine=='Turbojet':
            source_paths += [old/'06_geometry/tools/generate_geometry.py',old/'06_geometry/tools/derive_cutaway.py',
                old/'06_geometry/tools/mesh_kernel.py',old/'06_geometry/tools/audit_export.py',old/'04_diffuser/cfd/geometry_correspondence.json',
                ROOT/'Turbojet/C3_Simulation/03_structure/scripts/rotor_fea.py']
        else:
            source_paths += [old/'06_geometry/tools/solid_model.py',old/'06_geometry/tools/import_scene.py',old/'06_geometry/tools/mesh_kernel.py',
                old/'06_geometry/tools/normalize_geometry.py',old/'06_geometry/normalized_geometry.json',old/'08_integration/interface_inventory.json',
                old/'04_valve_structure/report_KO.md',old/'04_valve_structure/code/structure_screen.py']
            source_paths += ([old/'04_valve_structure/inputs/structure_model.json'] if engine=='Valveless' else
                [old/'04_valve_structure/inputs/tube_structure_model.json',old/'04_valve_structure/inputs/valve_model.json',old/'04_valve_structure/code/reed_model.py'])
        source_ledger=[{'path':str(p.relative_to(ROOT)),'sha256':sha(p),'bytes':p.stat().st_size,
                        'use':'stored_source_claim_or_code; fresh independent geometry findings have their own evidence'} for p in source_paths if p.is_file()]
        save(base/'source_ledger.json',{'baseline_commit':inv['baseline_commit'],'sources':source_ledger,
            'source_preservation':'No C1-C5/P5/ThreeJS/archive edits. All source and output hash comparisons are independent from prior producer audit functions.'})
        save(base/'qoi_contracts.json',{'schema':'C6_geometry_QOI_v1','engine':engine,
            'fixed_frame':'Evaluated Blender world SI m; explicit glTF inverse [x,-z,y], no fitted transform',
            'time_window':'Static saved model state; no averaging/phase/time integration',
            'source_membership':'Every per-object vertex/triangle binary SHA256 in fresh_blend.json; original BLEND and GLB hashes in model_inventory.json',
            'qois':[
                {'name':'bidirectional complete surface distance bound','unit':'m','numerator':'max matched cyclic triangle corner Euclidean distance',
                 'denominator':None,'threshold':1e-7,'basis':'Representation gate tighter than reed/gap preservation thresholds','invalidity':'No complete oriented triangle bijection -> NOT_ASSESSED'},
                {'name':'bbox error','unit':'m','numerator':'max absolute min/max coordinate difference in fixed frame','denominator':None,'threshold':1e-7},
                {'name':'area relative difference','unit':'1','numerator_unit':'m^2','denominator_unit':'m^2',
                 'numerator':'abs(area_GLB-area_fresh_source)','denominator':'fresh source area','threshold':1e-5},
                {'name':'signed volume relative difference','unit':'1','numerator_unit':'m^3','denominator_unit':'m^3',
                 'numerator':'abs(V_GLB-V_fresh_source)','denominator':'abs(fresh source signed V)','threshold':1e-5,
                 'invalidity':'Near-zero volume is not an engine-volume or physical-solids PASS'},
                {'name':'closed-body exact-coordinate incidence','unit':'edge or face count','threshold':None,
                 'basis':'Report degenerate/duplicate/boundary/nonmanifold counts; no engineering PASS from closed manifold alone'},
                {'name':'selected opening patch','unit':'m^2, m, m^2 vector','numerator':'sum actual selected triangle area, area-weighted centroid and oriented area vector','denominator':'area only for centroid',
                 'threshold':None,'invalidity':'Source selector is a partial cap inventory; no complete wall/material partition'},
                {'name':'targeted feature gap','unit':'m','numerator':'fixed-axis plane separation from actual selected faces','denominator':None,'threshold':None,
                 'invalidity':'Does not establish global minimum distance or hot manufacturing clearance'}],
            'uncertainty_sources':['float32 source/export coordinate quantization','transform arithmetic','faceted versus analytic geometry','unknown manufacturing/thermal/material inputs'],
            'experimental_validation':'NOT_AVAILABLE'})
        if engine=='Turbojet':
            material={'rotor_shaft_blades_hub':'MISSING_INPUT actual C5 alloy/heat treatment/lot/temperature-dependent properties',
                'stationary_shell_liner_fuel_stems':'MISSING_INPUT actual alloy/lot/weld and thermal property assignment',
                'legacy_C3_reference_only':{'E_Pa':7e10,'nu':.33,'rho_kg_m3':2700,
                    'scope':'C3 rotor_fea.py numerical aluminium-like assumption in N/mm/tonne/MPa; not an actual C5 material assignment'},
                'E_T_k_cp_alpha_yield_fatigue_creep':None}
            support={'bearing_seal_axial_radial_constraints':None,'shaft_runout_balance_gyro_damping':None,
                'hardware_cold_hot_tolerance_stack':None,'preserved_nominal_gap_m':.0003,
                'cold_backface_plane_separations':gap['measurements'],
                'support_status':'MISSING_INPUT; rear pressure cover and R12mm gas cap are not a bearing or physical shaft seal'}
            stressfree={'actual_stress_free_reference_K':None,'actual_solid_temperature_field_K':None,'alpha_tangent_or_secant':None,
                'gas_temperature_to_metal_temperature':'Not assigned; actual wall thermal BC/CHT/radiation inputs missing'}
            pressure={'actual_FE_pressure_load':None,'absolute_ambient_Pa':101325.,'gauge_convention':'p_gauge=p_fluid_absolute-p_ambient_absolute on each exposed side; evaluate actual closed/open load path',
                'source_raw_to_FE_force_moment_work_mapping':'NOT_ASSESSED; no actual FE target/deformed surface supplied'}
            missing=['Actual C5 rotor/shaft/liner material and temperature-dependent range','Bearing/seal/support load path, fit, runout and manufacturing tolerances',
                'Physical turbine/NGV geometry, materials and interfaces','Metal temperature and stress-free reference','Actual pressure/rotation/load combination and force/moment/work-conserving FE mapping',
                'Blade/shaft fillet radii, weld/contact geometry, fatigue/creep and imbalance inputs']
        else:
            name='structure_model.json' if engine=='Valveless' else 'tube_structure_model.json'
            structure=json.loads((old/'04_valve_structure/inputs'/name).read_text())
            material={'tube_screen_reference':structure['material'],
                'scope':'Literature 304L/4307 constant/reference-temperature screening, not purchased lot or full physical per-part CAD assignment',
                'display_material_names':'Blender shell/fuelcap/reed/clamp/stop are color stages; no certified alloy follows from the display name',
                'cap_clamp_stop_actual_materials':None,'temperature_range_limit':'E20 and E400C, secant alpha20-100C /20-400C only; no extrapolation above400C'}
            support={'reference_source_only':structure['support'],'support_stiffness_scenario_N_m':structure['support_axial_stiffness_scenarios_N_m'],
                'actual_support_frame_in_new_physical_CAD':False,'actual_stiffness_friction_clearance_fasteners':None,
                'weld_locations_procedure_residual_stress_notch_radius':None,
                'actual_curved_tube_FE':'MISSING_INPUT geometry-to-weld/support/contact assignments, temperature and external loads'}
            stressfree={'actual_stress_free_reference_K':None,'screening_reference_temperature_C':structure['reference_temperature_C'],
                'screening_reference_is_assumption':True,'alpha_definition':'Mean/secant alpha over20-100C and20-400C; not a tangent alpha(T) curve',
                'actual_solid_temperature_field_K':None,'gas_temperature_to_metal_temperature':'Not assigned; thermal scenario temperatures are not measured metal loads'}
            pressure={'actual_FE_pressure_load':None,'absolute_ambient_Pa':101325.,'historical_gauge_pressure_amplitude_scenarios_Pa':structure['pressure_amplitude_scenarios_Pa'],
                'scenario_is_actual_operating_pressure':False,'gauge_convention':'Both sides reference the same ambient: only signed pressure difference creates this screen load; never apply101325Pa as a one-sided p-prime load',
                'open_end_force_scope':'Closed-end Lame axial equilibrium is a separate straight barrel mathematical screen; actual open-mouth/U-bend pressure/end forces and mounts remain unresolved',
                'source_raw_to_FE_force_moment_work_mapping':'NOT_ASSESSED'}
            missing=['Purchased material/heat-treatment/lot and validated temperature ranges','Actual body weld/support/frame/contact/fastener geometry and constraints',
                'Measured metal temperatures and stress-free reference','Actual signed pressure and thermal/vehicle/inertia load histories','Weld fatigue/notch radii, creep/oxidation and external-pressure/ovalization inputs']
            if engine=='Valved':
                valve=json.loads((old/'04_valve_structure/inputs/valve_model.json').read_text())
                material['reed_reference_only']=valve['material'];material['actual_cold_hot_allowable_Pa']=None
                support['reed_contact']={'geometry':'6 reeds,8mm clamp continuation, seat and stop retained',
                    'clamp_preload_fasteners_friction_seat_flatness_stop_contact_radius':None,
                    'damping_restitution_Cd_leakage':'Uncalibrated reduced-model assumptions; not contact/material qualification',
                    'closed_initial_gap_m':valve['baseline']['initial_gap_m'],'prescribed_tip_lift_m':.003,'tip_over_free_length':.1,
                    'linear_tip_over_length_limit':.05,'linear_large_lift_applicability':'FAIL; 0.10>0.05 preserved',
                    'same_deformed_surface_fluid_solid_kinematics':'NOT_ASSESSED; snapshots are prescribed geometry, no FSI motion/rollback/GCL'}
                support['stop_solid_overlap']={'evidence':'Valved/C6_Verification/geometry/stop_overlap_exact.json',
                    'positive_pairs_per_candidate_state':4,'pairwise_overlap_volume_sum_m3':2.7912066922567368e-8,
                    'source_span_m':.020,'source_column_pitch_m':.019,'common_band_m':.001,
                    'joint_common_part_weld_tie_intent':'UNDETERMINED; no automatic repair/union or disjoint-assembly PASS'}
                missing+=['Seat/clamp/stop contact laws and actual cold leakage/preload/friction','Nonlinear reed material and impact/temperature fatigue evidence','Actual reed/port fluid traction distribution and swept-volume work mapping']
            else:
                material['reed_material']='NOT_APPLICABLE';support['reed_contact_FSI']='NOT_APPLICABLE'
                missing+=['Actual U-bend support/thermal gradient and weld/ovalization model']
        materials={'engine':engine,'execution':'COMPLETED','numerical':'NOT_ASSESSED','model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE',
            'material_ledger':material,'support_contact_weld_ledger':support,'stress_free_and_temperature_ledger':stressfree,'load_ledger':pressure,
            'missing_input_requests':[{'input':s,'same_candidate_measurement_required':True,'affected_QOI':'stress/displacement/contact/hot clearance/life as applicable','required_uncertainty':'State calibration, spatial location/frame and measurement/material tolerance; no arbitrary probability distribution'} for s in missing],
            'native_actual_engine_FE':{'execution':'MISSING_INPUT','numerical':'NOT_ASSESSED','model_applicability':'UNDETERMINED','experimental_validation':'NOT_AVAILABLE'},
            'preserved_source_material_files':[r for r in source_ledger if 'structure' in r['path'] or 'parameters.json' in r['path']]}
        materials['separate_synthetic_thermal_tool_verification']={'evidence':str(coupon_result_path.relative_to(ROOT)),
            'execution':coupon_results['execution'] if coupon_results else 'PENDING','numerical':coupon_results['numerical'] if coupon_results else 'NOT_ASSESSED',
            'model_applicability':'APPLICABLE','experimental_validation':'NOT_APPLICABLE','scope':'Synthetic scalar conduction/free expansion only; does not fill hardware input gaps'}
        save(base/'structure/material_support_load_ledger.json',materials) if (base/'structure').exists() else ((base/'structure').mkdir(),save(base/'structure/material_support_load_ledger.json',materials))
        mapping=[];patches=[]
        for model in inv['models']:
            r=reports[model['id']];role=model['role'];physical=model['scope']=='C5_P5_candidate'
            reconstruction=[o['fresh_blend_comparison'].get('bidirectional_surface_distance_upper_bound_m') for o in r['objects']]
            entry={'id':model['id'],'blend':model['blend'],'blend_sha256':model['blend_hash_actual'],'glb':model['path'],'glb_sha256':model['glb_hash_actual'],
                'source_role':'Legacy retained display, no full physical/fluid role' if not physical else model['role_contract'],
                'scene_role_readback':r['scene_role_readback'],'role_alias_note':r.get('scene_role_semantic_alias'),
                'role_inferred_from_visibility':False,'fresh_evidence':r['fresh_blend_evidence'],'independent_report':next(q['report'] for q in summary['models'] if q['id']==model['id']),
                'reconstruction_surface_distance_bound_max_m':max((x for x in reconstruction if x is not None),default=None),
                'candidate_physical_mesh':'Not a CFD/FE volume mesh','CFD_correspondence':None,'FE_correspondence':'No native actual-engine FE deck; material/support/contact/load dependencies unresolved',
                'physical_completeness':'CONDITIONAL; no actual material/manufacturing/operation validation' if physical else 'UNDETERMINED: educational/cutaway original; baseline_proxy remains separate'}
            if engine=='Turbojet':
                entry['CFD_correspondence']='Historical C5 S2->S3 stationary wall-envelope model only; actual full fluid adds backface/shaft cavities and perforated combustor. No rotating blade passage/turbine. Existing CFD does not use this complete GLB boundary.'
            else:
                entry['CFD_correspondence']='Historical5degree straightened axisymmetric wedge only; actual U bend and service deadleg omitted' if engine=='Valveless' else 'Historical5degree fixed-open equivalent-port wedge only; actual6ports/seat/reeds/stop/deadleg and moving topology omitted'
            mapping.append(entry)
            for p in r['boundary_patches']:patches.append({'model_id':model['id'],**p})
        save(base/'boundary_model_correspondence.json',{'engine':engine,'coordinate_frame':'Blender evaluated world SI m, X engine axis; glTF inverse [x,-z,y]',
            'models':mapping,'boundary_patches':patches,'boundary_coverage':'Explicit computational mouth/inlet/outlet/seal cap selectors only. Not a complete gas-solid wall/contact partition. Every source face index/hash is retained in the independent report.',
            'unperformed_boundary_verification':['Complete per-face gas-solid partition/overlap/contact classification has not been computed; supplied geometry is present','Complete external shared-gas topology/radiation termination verification'],
            'target_model_definitions_still_required':['Actual-domain BC mapping (existing dictionaries belong to their specified surrogate scope)','Pressure gauge/absolute and rotating axis/sign conventions for target solver'],
            'bounded_region_sampling':[{'path':q['path'],'sha256':q['sha256']} for q in sampling_reports],
            'mesh_patch_validation':'NOT_ASSESSED: no new actual volume mesh generated; old meshes belong to their declared surrogate cases only'})
        readiness={'engine':engine,'actual_candidate_geometry_audit':{'execution':'COMPLETED','numerical':'INSUFFICIENT' if engine=='Turbojet' else 'PASS',
            'model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE',
            'PASS_scope_if_any':'Candidate exported oriented-triangle correspondence and readback incidence only; not physical solids/engine readiness'},
            'actual_3D_CFD_mesh':{'execution':'TOOL_BLOCKED','numerical':'NOT_ASSESSED','model_applicability':'UNDETERMINED','experimental_validation':'NOT_AVAILABLE',
                'tool_blocker':'Unready production-tool/geometry-to-mesh pipeline for these actual CAD domains; this does not mean all mesh tools are absent.',
                'input_geometry_missing':False,'resource_admission_denied':False,
                'prerequisite_verification_missing':(['Source coordinate-degenerate/intersecting surface diagnosis and hardware-preserving reconstruction eligibility'] if engine=='Turbojet' else [])+
                    (['Resolve separate/common-part/contact/weld interpretation of four positive-volume stop intersections per state'] if engine=='Valved' else [])+
                    ['Exact complete gas-metal boundary/complement classification beyond bounded samples','Verified per-face wall/opening/interface and material assignment','Prepared actual-domain mesh/deck pipeline and native quality readback'],
                'blockers':(['Original fluid/metal coordinate-degenerate triangles, nonmanifold coordinate incidence and classified crossings must be diagnosed without healing away features'] if engine=='Turbojet' else [])+
                    ['Independent complete fluid-metal complement/overlap/pocket/leak verification not performed; input geometry is supplied','Complete source-face boundary/material partition not yet computed and verified; target-domain BC mapping not prepared','Native mesher/checkMesh execution for these specific actual CAD domains not performed; no actual target mesh/startup pilot','No positive-cell/skewness/nonorthogonality/layer/y+ readback exists for these actual domains']},
            'actual_native_FE':materials['native_actual_engine_FE'],
            'self_intersection_audit':self_intersection_scope(engine,inv,classifications),
            'complete_gas_metal_partition':{'execution':'COMPLETED','numerical':'INSUFFICIENT','model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE',
                'assessment_scope':'Bounded supplied-geometry and region/partition audit; execution completion is not a complete partition proof.',
                'input_geometry_missing':False,'global_partition_proof_established':False,'resource_admission_denied':False,
                'reason':'Bounded audit completed and its findings/coverage recorded. Full volumetric/complement and all-face semantic partition proof remains unestablished; no resource-cap exhaustion or admission denial is claimed.',
                'prerequisite_verification_missing':['Exact complete gas-metal complement/overlap/pocket/leak verification','Resolution of ambiguous containment/contact samples','Complete per-face semantic boundary/material partition'],
                'bounded_sampling_evidence':[q['path'] for q in sampling_reports]},
            'completed_fluid_domain_audit':{'execution':'COMPLETED','numerical':'INSUFFICIENT','model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE',
                'input_geometry_missing':False,'bounded_region_sampling':sampling_summary,
                'remaining_work':'Exact complete volume/complement/solid-overlap, unresolved contact intent, source-face semantic partition and actual target mesh quality are unfinished verification, separate from absent hardware material/load inputs.'},
            'minimum_gap_audit':{'execution':'COMPLETED','numerical':'NOT_ASSESSED','evidence':'feature_gap_checks.json','scope':'Targeted plane/feature measurements; global surface minimum/contact remains unassessed'},
            'thermal_coupons':'Turbojet/C6_Verification/geometry/structure/coupon_manifest.json (separate synthetic verification; no actual engine FE claim)',
            'eligible_next_steps':['Diagnose source coordinate degeneracies and classifier findings; create any reconstruction as separate hash/version with all features preserved','Independent gas-solid complement, opening/deadleg connectivity and per-face patch/material assignment','Resource-admitted tiny actual mesh and quality readback before solver startup/refinement'],
            'all_source_files_preserved':all(json.loads((ROOT/m['run_directory']/'fresh_blend.json').read_text())['source_file_preserved'] for m in inv['models'])}
        if engine=='Valved':readiness['moving_valve_FSI']={'execution':'MISSING_INPUT','numerical':'NOT_ASSESSED','model_applicability':'UNDETERMINED','experimental_validation':'NOT_AVAILABLE',
            'dependencies':['Small-load beam/modal verification','Nonlinear actual leaf/clamp/seat/stop FE','Force/moment/work-conserving mapping','Native adapter element/connectivity compatibility','Cold actual single-reed/port two-way coupon','GCL/ALE uniform-state verification','Closure/rollback/restart/gap positivity and calibrated leakage']}
        if engine=='Valveless':readiness['moving_valve_FSI']={'execution':'COMPLETED','numerical':'NOT_APPLICABLE','model_applicability':'NOT_APPLICABLE','experimental_validation':'NOT_APPLICABLE','reason':'Valveless physical topology has no reed/valve'}
        if engine=='Valved':readiness['disjoint_named_stop_assembly_claim']={'execution':'COMPLETED','numerical':'NOT_ASSESSED','model_applicability':'FAIL','experimental_validation':'NOT_AVAILABLE',
            'evidence':'stop_overlap_exact.json','reason':'Four original named stop pairs overlap by positive volume in every candidate/state. This invalidates disjoint-part interpretation; a common-part/weld/tie interpretation remains undefined, not automatically an operating failure.'}
        save(base/'mesh_readiness.json',readiness)
        table=[]
        for q in summary['models']:
            r=reports[q['id']];v=sum(o['glb_metrics']['signed_volume_m3'] for o in r['objects']);a=sum(o['glb_metrics']['surface_area_m2'] for o in r['objects'])
            table.append(f"| `{q['id']}` | {q['objects']} / {q['triangles']} | {q['coordinate_pass_objects']}/{q['objects']} | {v:.9g} | {a:.9g} | {q['degenerate_faces']} / {q['nonmanifold_edges']} |")
        candidate_models=[r for r in reports.values() if r['scope']=='C5_P5_candidate']
        objects=sum(len(r['objects']) for r in candidate_models);passes=sum(o['fresh_blend_comparison']['numerical']=='PASS' for r in candidate_models for o in r['objects'])
        lines=[f'# {engine} C6 형상·경계·구조 입력 감사', '',
            f"기준 commit `{inv['baseline_commit']}`의 원본을 보존했다. 공통 입력 SHA256은 `{inv['parameters_sha256']}`이며, 후보 {inv['candidate_count']}개 BLEND/GLB와 원본 표시용 모델1개를 새 Blender 프로세스에서 열었다. 후보의 **전체 {passes}/{objects} 부품 삼각형 대응**을 별도 GLB 파서로 확인했다. 이 수치는 형상 표현 대응이며 CFD/FE/제작·운전 적합성 PASS가 아니다.", '',
            '## 실제 수행 및 상태', '',
            '| 분기 | execution | numerical | model_applicability | experimental_validation |',
            '|---|---|---|---|---|',
            '| 저장본 fresh reopen·원본 해시 보존 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |',
            '| 후보 BLEND–GLB 전체 삼각형/축/단위 대응 | COMPLETED | PASS | APPLICABLE | NOT_APPLICABLE |',
            f"| 좌표 위상/표면 건강 지표 | COMPLETED | {'INSUFFICIENT' if engine=='Turbojet' else 'PASS (표시한 범위)'} | CONDITIONAL | NOT_AVAILABLE |",
            '| 고체 겹침·기체/금속 partition의 제한된 감사 | COMPLETED | INSUFFICIENT | CONDITIONAL | NOT_AVAILABLE |',
            '| 실제3D CFD 체적 격자/품질 | TOOL_BLOCKED | NOT_ASSESSED | UNDETERMINED | NOT_AVAILABLE |',
            '| 실제 하드웨어 FE/열응력/수명 | MISSING_INPUT | NOT_ASSESSED | UNDETERMINED | NOT_AVAILABLE |', '',
            '## 모델별 새 검산', '',
            '체적은 부품별 signed volume의 합이다. 부품 간 겹침을 제거한 union volume이나 실측 질량으로 부르지 않는다. deg/nonman은 exact-coordinate incidence이며 split-normal 정점은 계산 중 좌표 식별에만 사용하고 원본을 수정하지 않았다.', '',
            '| 모델 identity | 부품/삼각형 | 완전 대응 부품 | signed volume m³ | 표면적 m² | deg/nonman |',
            '|---|---:|---:|---:|---:|---:|']+table+['',
            '위상에는 bbox·면적/체적·연결 성분·edge incidence·degenerate/duplicate faces와 면적 벡터를 계산했다. signed volume 양수/닫힌 manifold만으로 outward normals·실제 고체·유로 적합성을 승인하지 않았다. global minimum gap, complete overlap volume, every wall-normal orientation 및 trapped pocket/leak의 완전 검증은 NOT_ASSESSED다.', '',
            '## 축·단위·membership·오차', '',
            '현재 후보의 수치 좌표는m, scene scale=1이다. 원본 개념/C3 파일은mm좌표를 명시적으로0.001배 하며 scene display length를 추가로 곱하지 않는다. glTF world node matrix/TRS를 먼저 적용한 뒤 `[x,-z,y]`로 Blender frame에 돌린다. 가시성은 원래 flags를 기록한 뒤 메모리에서 켜고, 역할은 scene/object metadata·manifest·생성 코드로 확인했다. negative determinant·modifier·instance·collection도 fresh JSON에 남겼다.', '',
            '사전 export 좌표/bbox 공차0.1µm, 면적·체적 상대1e−5를 적용한다.0.152mm reed 보존 오차는1.52µm,0.3mm 명목간극은3µm다. 전체 oriented triangle bijection이 성립할 때 최대 대응 corner 거리로 양방향 전체 surface distance를 보수적으로 bound한다.1nm 해시 bin 경계가 다르면 사전0.1µm 범위의 좌표 mapping 후 **모든 oriented triangle multiset**을 대조하며 자유 정렬/스케일 맞춤/기준 완화를 하지 않았다. 해석 cube 검증은 `Turbojet/C6_Verification/geometry/math_verification/results.json`에 있다. [qoi_contracts.json](qoi_contracts.json)에 단위·분자/분모·무효 조건·threshold를 남겼다.', '',
            '원본 표시 모델에는 내보내기에서 명시적으로 제외한 common comparison frame4개가 fresh source에 추가로 있다. 원본의 cutaway/지원 프레임·상징 카세트를 full physical/fluid로 완성하지 않았고 `baseline_proxy`는 별도 수치 대체물이다. GLB 표현이 일치해도 원본의 물리적 폐합이나 CAD–실물 일치를 뜻하지 않는다.', '',
            '## 경계 및 모델 대응', '',
            '[boundary_model_correspondence.json](boundary_model_correspondence.json)에 실제 face index/hash·면적·centroid·법선 벡터·region·역할·BC 누락을 남겼다. 입출구 계산 cap은 금속벽이 아니다. 제한된 partition 감사는 완료했지만 전체 gas–metal partition proof는 성립하지 않았다. 실제 격자 분기의 TOOL_BLOCKED는 생산용 형상→격자 경로·face assignment·native mesh/deck 검증의 준비 미완료를 뜻하며, 자원 admission 거절이나7200초/메모리 상한 소진을 뜻하지 않는다. [mesh_readiness.json](mesh_readiness.json)의 prerequisite_verification_missing이 해소되기 전 실제3D solver/refinement/GCI로 승격하지 않는다.', '']
        if engine=='Turbojet':
            lines += ['두 후보의 fresh 저장 BLEND와 독립 GLB에서 모두 퇴화 삼각형/좌표 nonmanifold 지표가 재현됐다. fluid core의 degenerate faces는 최소안2145/성능안2293, exact-coordinate nonmanifold edges는1288/1514다. 최소안 물리 내측 return wall에도336 degenerate faces가 있다. 이는 내보내기만의 오차가 아니다. 원본을 자동 healing/union하거나 feature를 지우지 않았다.', '',
                '최소안 유체의 source triangle7321/48071은x≈0.402m 후단에서 proper crossing으로 분류됐고 교차 segment는1.962690mm다. 성능안 유체의 분류된 최대 교차는0.128446µm다. 블레이드에 나타난1–5nm 규모 교차는 수치 정밀도 수준과 분리해 기록했다. 최초100 pair 제한을 별도 fresh2-file readback으로 제거해 유체의154/145개 후보를 **모두** 분류했다. 최소안은9 proper/144 edge 또는 정밀도 미분류/1 shared-vertex 미분류, 성능안은4/139/2다. 단순 접촉·정밀도 미분류를0교차/PASS로 처리하지 않는다. 과거100pair 결과도 보존했다. 상세는 [intersection_classification.json](intersection_classification.json)이다.', '',
                '후면 평면 간극은 [feature_gap_checks.json](feature_gap_checks.json)의 두 후보 모두 명목0.3mm를3µm 보존 공차 안에서 재현했다. 이는 전체 rotor–stator 최소간극·열간 여유가 아니다. shaft/bearing/seal/runout/온도/제작공차는 누락됐다. R12mm 경계는 계산 포트이며 실제 씰이 아니다. 최소안 hot shaft cavity는 별도 영역이고, full core CFD는 회전 passage·실제터빈/NGV를 포함하지 않는다.', '',
                '기존 S2→S3 CFD는 meridional wall-envelope 부분 모델이며 뒤 공동·관통 홀·연소기·shaft hot cavity와 일치하지 않는다. 기존9건 negative-T 실패와 새 형상 진단은 별도 원인/범위로 유지한다.']
        elif engine=='Valveless':
            lines += ['두 후보의 표면 readback에서 boundary/nonmanifold/degenerate/duplicate 지표가0이며 부품별 BVH self 후보도0이었다. actual gas는 두 후보 각각1개 연결 성분이고 mouth 두 개는 모두+X방향이다. 이것만으로 금속 complement·누설·전체 최소간극을 PASS 처리하지 않는다.', '',
                '새 독립 체적은 최소안0.008030666991m³, 음향 배치안0.008173960241m³이다. 기존1D network 체적과의 차이는 faceting·서비스 dead leg·U직선화에서 비롯되는 모델 차이이며 지우지 않았다. 기존5° straight wedge는 실제 U굽힘·두 mouth의 방향·공유 외부방사를 해석한 결과가 아니다.', '',
                '밸브/리드/contact/FSI는 이 엔진에 NOT_APPLICABLE이다. 과거 공유 문서의 리드·FSI boilerplate는 원문을 보존하되 적용 제외했다. 구조에서 U굽힘을 직관 Lamé로 대체해 전체 강도 PASS로 부르지 않는다.']
        else:
            lines += ['두 후보 × 닫힘/들림 × 세 역할12파일을 개별 identity로 검사했다. 표면 boundary/nonmanifold/degenerate/duplicate 지표는0이다. 닫힘 gas는 각2영역, 지정3mm 들림 gas는 각1영역을 재현했다. lifted fluid의24 BVH 후보/모델은 edge touch/허용정밀도 미분류이며 proper crossing으로 확정하지 않았다. 이것은 전체 solid penetration/contact PASS가 아니다.', '',
                '실제6port·좌석 하류 pocket·0.152mm reed·8mm clamp 연속부·stop bridge·물리 서비스 cap을 보존했다. 개별 reed의 +X extrusion 두께를 직접 재측정했고 사전1.52µm 보존공차를 적용했다. 들림 형상은 첫 EB mode의 정적 지정 변위이고 실제 normal-thickness deformation·비선형 contact/impact·FSI 해가 아니다.3mm/30mm=0.10은 기존선형한계0.05를 위반한다.', '',
                '기존 equivalent-port fixed-open wedge는 실제6port/seat/pocket/reed/stop을 보존한 moving-gas 해가 아니다. pressure effective area와 swept-volume derivative를 동일 piston area로 치환하지 않는다. 실제 변형 표면·힘/모멘트/일 mapping·GCL/ALE·폐합/restart와 adapter element 지원을 통과한 뒤에만 actual single-reed cold coupon으로 진행한다.', '',
                '추가 ALL-part sampling은 네 상태 각각210개의 solid-overlap 표본을 확인했다. [stop_overlap_exact.json](stop_overlap_exact.json)의 별도 +X parity/직교 cell partition은 원래 stop mesh의 모든 좌표 평면을 보존하고 면적 동일·체적 상대차≤2.69e−13으로 원본 대응을 확인했다. 인접20mm폭 stop의19mm pitch 때문에 각 상태4쌍이 양의 체적으로 겹치며 합은2.791206692e−8m³다. 원본이 별도 부품인지 공통 stop/weld/tie인지 지정하지 않았으므로 **서로 분리된 조립체라는 해석은 성립하지 않는다**. 이를 임의 union/삭제하거나 전체 엔진의 물리적 실패로 과장하지 않았다.']
        lines += ['', '## 재료·지지·하중·열', '',
            '[material_support_load_ledger.json](structure/material_support_load_ledger.json)에 material/지지/contact/weld/stress-free/reference/압력 gauge를 분리했다. 실제 FE는 **MISSING_INPUT**이며 원본에 없는 fillet·재료·하중·지지를 보충하지 않았다. 양면 ambient를 빼지 않고 절대압을 한쪽 구조 하중으로 적용하지 않는다. gas T를 metal T에 대입하지 않는다. tangent α(T)와 문헌 평균/secant α의 정의를 혼용하지 않는다.', '',
            '문헌 room-temperature/400°C 상수는 허용응력·고온 피로/creep/용접수명의 증거가 아니다. 저차 선형 응력/팽창 장부와 실제 곡관·회전체·비선형 reed FE는 별개다. 원시 유동→실제 FE 힘·모멘트·일의 보존 mapping, sharp corner의 미정 반경/구조응력, shell thickness/offset/contact/Jacobian/분리부품 native readback은 남아 있다.', '',
            '별도 synthetic C3D8 열전도/자유열팽창 coupon은 CalculiX2.20에서 n4/8/16의6건을 실행하고 독립 .dat parser로 PASS를 확인했다. 게이트에는 출력의 반올림 한계도 포함하며 작은 산술 차이를 solver 정확도라고 부르지 않는다. 최초 library loader 실패와 NSET16개 제한의 parser 실패, 동일 물리/연결의 syntax 수정 이력은 보존했다. 이는 실제 엔진 재료·하중·수명 입력 누락을 해결하지 않는다. `Turbojet/C6_Verification/geometry/structure/REPORT_KO.md`와 `coupon_attempts/syntax_nset_wrap/independent_coupon_results.json`을 참조한다.', '',
            '## 실제 단면 및 부분 region 검사', '',
            '[actual_section_checks.json](actual_section_checks.json)은 triangle–plane crossing의 oriented contour 면적과 trace closure를 계산한다. 펄스제트의 원형부는 analytic circle보다 약0.04015% 작은 faceted section이며, Valved6port는0.00172799976182m²다. Turbojet의 두 내부 단면 trace에는 endpoint-degree 문제15/19개가 있어 면적을 진단값으로만 둔다.', '',
            '기체/금속 전체 partition과 모든 고체 겹침의 미검증은 제공된 형상이 없다는 뜻이 아니다. 이 campaign에서 수행하지 않은 검증 작업이며 input 누락과 구분한다. 부분 normal-offset sampling 결과가 있으면 `region_sampling/*/results.json` 및 compressed raw에 연결한다. 모든 physical part를 조회하더라도 유한 centroid/offset 표본으로 subface sliver·접선 접촉·전체 trapped pocket/leak·최소간극의 PASS를 주지 않는다.', '',
            '## 재현 및 근거', '',
            '```bash',
            'python Turbojet/C6_Verification/geometry/prepare_geometry_audit.py',
            '# 아래 Blender/native 작업은 총괄 queue/resource admission 뒤에만 새 output 경로에서 실행한다.',
            'python Turbojet/C6_Verification/geometry/run_fresh_blender.py --include-legacy --bvh-audit --deadline-s 1800',
            'python Turbojet/C6_Verification/geometry/verify_geometry_math.py',
            'python Turbojet/C6_Verification/geometry/analyze_geometry.py',
            'python Turbojet/C6_Verification/geometry/classify_bvh_candidates.py',
            'python Turbojet/C6_Verification/geometry/feature_gap_checks.py',
            'python Turbojet/C6_Verification/geometry/section_checks.py',
            'python Turbojet/C6_Verification/geometry/check_region_sampling_raw.py',
            'python Turbojet/C6_Verification/geometry/build_geometry_reports.py',
            '```', '',
            '27fresh Blender job의 실제 admission/log/peak는 `Shared/C6_Verification/resource_pilot/jobs/C6_GEOMETRY_FRESH.json` 및 log를 사용한다. 같은 evidence 디렉터리를 덮어쓰지 않으며 필요하면 별도 run suffix를 쓴다. [source_ledger.json](source_ledger.json), [model_inventory.json](model_inventory.json), [predeclared_gates.json](predeclared_gates.json), [geometry_summary.json](geometry_summary.json)에 입력·기하·코드·원시 binary field 연결이 있다. 이 담당자가 쓴 새 파서를 기존 producer와 별도 구현했다고 기록하며 독립 에이전트 검토로 부르지 않는다.']
        if sampling_summary:
            lines += ['', '## 완료된 normal-offset 표본 범위', '',
                '각 gas triangle centroid의±0.5/2/10µm 위치를 모든 physical part와 비교했다.3개 고정 ray parity가 모두 같을 때만 inside/outside로 인정하고,0.2µm 이내 표면·ray 한도·불일치는 AMBIGUOUS로 남겼다. float32 BVH의 ray전진1µm 한계 때문에 subµm gap/tangent 판정은 하지 않는다. 모든 physical face도3개 inward offset에서 모든 다른 part를 조회했다. 원본 형상을 바꾸지 않았다.', '',
                '| candidate/state | gas 표본 수 | 확인 gas+metal overlap | ambiguous gas | physical inward 표본 | solid overlap 표본 |',
                '|---|---:|---:|---:|---:|---:|']
            for r in sampling_summary:lines.append(f"| {r['id']} | {r['gas_face_offset_samples']} | {r['jointly_confirmed_gas_metal_overlap_points']} | {r['ambiguous_gas_samples']} | {r['physical_inward_samples']} | {r['sampled_solid_overlap_points']} |")
            lines += ['', '확인 gas+metal overlap0은 전체 overlap0/PASS가 아니다. wall-plus의 금속 미확인과 gas-minus 미확인은 ray ambiguity/표본/정밀도 영향과 실제 형상 문제를 아직 분리하지 않은 항목이다. Valved 들림의75개 metal-minus 표본은 gas-inside가 확인되지 않았으므로 gas–metal overlap으로 판정하지 않았다. raw 집계·전 face/offset coverage는 [region_sampling_raw_replay.json](region_sampling_raw_replay.json), 기하 containment 자체의 완전 독립 재해석은 별도다.']
        (base/'REPORT_KO.md').write_text('\n'.join(lines)+'\n')
        print(engine,'reports',len(mapping),'boundary caps',len(patches),'candidate corners',passes,objects)


if __name__=='__main__':main()
