"""Integration-time import of reviewed proposals. Runtime tools read parameters.json only.
Root owns this script and the resulting authoritative file. Re-running changes its hash.
"""
from pathlib import Path
import copy, json, math, hashlib, datetime, csv, sys

# This historical importer predates the reviewed R1.2 cavity/property amendment.
# Ordinary calculation/CAD reproduction must NOT overwrite the frozen authority.
if '--rebuild-historical-draft' not in sys.argv:
 raise SystemExit('Historical draft importer disabled by default. Read shared/CLARIFICATIONS_KO.md. Runtime reproduction reads parameters.json without rewriting it. Explicit --rebuild-historical-draft is only for recreating an obsolete draft in an isolated copy.')

ROOT=Path(__file__).resolve().parent.parent
def read(p):return json.loads((ROOT/p).read_text())
A=read('02_system/proposed_parameters.json');B=read('03_compressor/proposed_parameters.json')
C=read('04_diffuser/proposed_parameters.json');D=read('05_combustor/proposed_parameters.json')
E=read('06_geometry/proposed_parameters.json')
stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
p={'schema':'rocket-planer.c5.integrated.v1','revision':'C5-R1.1','frozen_utc':stamp,
 'status':'CONDITIONAL_EVALUATION_CANDIDATES_NOT_FABRICATION_RELEASE',
 'coordinate_system':{'SI_length':'m','CAD_m_to_mm':1000,'axis':'+X','centerline_y_m':0,'centerline_z_m':0,'C3_original_centerline_z_m':.090},
 'historical_targets':{'total_mass_kg':30,'speed_m_s':15,'duration_s':600,'budget_KRW':500000,'current_requirement_status':'not_reconfirmed_do_not_use_as_acceptance_requirements'},
 'baseline':{'git_commit':'0a861a5f580cd7b7ad486930a502c59ea69a4c64','blend_path':'Turbojet/C3_Simulation/01_geometry/corrected_variant/C3_local_fuel_clearance.blend','blend_sha256':'bdf6aa250309b77f3f68e3e2fbf6dc84f057f31976bced4c83e860defb4cb900'},
 'system':copy.deepcopy(A['system']),'stations':A['station_contract'],
 'pressure_scope_contract':A['component_pressure_scope'],'variants':{},
 'geometry':copy.deepcopy(E['geometry']),
 'uncertainty_policy':'Coefficient ranges are uncalibrated model assumptions; numerical convergence is separate from physical model validity.'}
p['system']['burner'].update({'total_pressure_loss_fraction_ref':.06,'total_pressure_loss_fraction_bounds':[.04,.08],'heat_loss_fraction_of_released_heat_ref':.02})
p['system']['geometry_only_equal_coefficients']={'N_rpm':52000.,'mdot_air_kg_s':.20,'compressor':{'eta_tt_impeller_ref':.72,'slip_factor':.84},'diffuser':{'Darcy_f':.024,'inlet_velocity_COV':.20,'bend_K':.35,'return_swirl_drag_K':.12,'plenum_swirl_mix_fraction':.35,'swirl_retention':.96,'diffuser_separation_K':.04,'fuel_drag_Cd':1.1}}
p['system']['cold_CFD_common_comparison']={'Pt2_Pa':241949.0,'Tt2_K':402.511,'Ctheta2_m_s':301.22,'inlet_velocity_COV':.20,'outlet_static_pressure_Pa':180000.,'status':'conditional component comparison boundary; mdot response; reference approximation to frozen minimal rotor state, exact evaluated state recorded by solver'}
loss=C['loss_assumptions']
names={'baseline':'baseline','minimal_change':'minimal_change','performance_candidate':'performance_candidate'}
for name,bname in names.items():
 comp=copy.deepcopy(B['common']);comp.update(B['variants'][bname])
 comp['blockage_eye']=.97;comp['blockage_eye_scope']='aerodynamic_only_multiply_explicit_geometric_metal_open_fraction_once'
 cname={'baseline':'baseline','minimal_change':'minimum_change','performance_candidate':'performance_vaneless'}[name]
 diff=copy.deepcopy(C['variants'][cname]);diff.update(loss)
 diff.update({'Darcy_f':loss['Darcy_f'],'inlet_velocity_COV':loss['inlet_velocity_COV'],
  'bend_K':{'baseline':.65,'minimal_change':.35,'performance_candidate':.22}[name],
  'return_swirl_drag_K':.12,'plenum_swirl_mix_fraction':.35,'swirl_retention':.96,'diffuser_separation_K':.04,'fuel_drag_Cd':1.1})
 diff['b2_m']=comp['b2_m']
 comb=copy.deepcopy(D['combustor'])
 shift={'baseline':0.,'minimal_change':.014,'performance_candidate':.037}[name]
 scale=1.35 if name=='performance_candidate' else 1.
 geom=comb['geometry']
 for key in ['x_dome_start_m','x_dome_end_m','x_liner_end_m']:geom[key]+=shift
 geom['case_inner_radius_m']=.124 if name=='performance_candidate' else .087
 geom['plenum_inlet_outer_radius_m']=diff['plenum_Ro_m']
 for row in geom['hole_rows']:
  row['x_m']+=shift
  blockage=row.get('blockage_diameter_m',0.)
  row['diameter_m']=math.sqrt(scale*(row['diameter_m']**2-blockage**2)+blockage**2)
  row['geometric_open_area_m2']*=scale
 for key in ['tip_x_m']:
  if key in geom.get('injectors',{}):geom['injectors'][key]+=shift
 comb['design_reference']=copy.deepcopy(D['design_reference']);comb['design_reference']['mdot_air_kg_s']=comp['mdot_ref_kg_s'];comb.update({'mdot_ref_kg_s':comp['mdot_ref_kg_s'],'Pt_ref_Pa':220000.,'Tt_ref_K':400.})
 if name=='baseline':
  comb['status']='C3 nominal360 reconstruction from halfcutaway; uncalibrated pressure/Cd proxy, no measured baseline performance'
  geom.update({'inner_liner_inner_radius_m':.041,'inner_liner_outer_radius_m':.045,'outer_liner_inner_radius_m':.070,'outer_liner_outer_radius_m':.074})
  geom['hole_rows']=[]
  for rid,surface,x,dia,zone,block in [('baseline_primary_dome','dome',.230,.014,'primary',.0032),('baseline_primary_outer','outer',.280,.007,'mixing',0.),('baseline_primary_inner','inner',.285,.006,'mixing',0.),('baseline_dilution_outer','outer',.350,.010,'dilution',0.),('baseline_dilution_inner','inner',.350,.008,'dilution',0.)]:
   geom['hole_rows'].append({'name':rid,'surface':surface,'x_m':x,'center_radius_m':.058 if surface=='dome' else None,'diameter_m':dia,'count':8,'phase_deg':15,'Cd':.65,'zone':zone,'blockage_diameter_m':block,'geometric_open_area_m2':8*math.pi*(dia*dia-block*block)/4,'full_360':True,'status':'nominal reconstruction of baseline half model'})

 else:comb['status']='conditional sized holes; static common pressure solved, Cd unmeasured; no proven flameholding or cooling'
 noz=copy.deepcopy(A['variant_nozzle_proposal'][name]);noz['exit_area_m2']=math.pi*noz['exit_diameter_m']**2/4
 p['variants'][name]={'status':comp['status'],'compressor':comp,'diffuser':diff,'combustor':comb,'nozzle':noz}

# Explicit candidate geometry projections are derived from the component entries in this SAME file.
for name in ['minimal_change','performance_candidate']:
 v=p['variants'][name];g=p['geometry']['variants'][name];bcad=B['candidate_geometry'][names[name]]
 c=v['compressor'];d=v['diffuser'];cg=v['combustor']['geometry'];g['status']='conditional_parameterized_candidate'
 g['case'].update({'inner_radius_m':.124 if name=='performance_candidate' else .087,'x1_m':.650})
 g['compressor'].update({'eye_x_m':bcad['global_LE_x_m'],'eye_hub_radius_m':c['eye_hub_radius_m'],'eye_tip_radius_m':c['eye_tip_radius_m'],'exit_front_x_m':.142-c['b2_m'],'exit_back_x_m':.142,'exit_radius_m':c['D2_m']/2,'backplate_x0_m':bcad['backplate_x_m'][0],'backplate_x1_m':bcad['backplate_x_m'][1],'blade_count':c['blade_count_main'],'splitter_count':c['blade_count_splitter'],'blade_thickness_m':c['thickness_te_m'],'tip_clearance_m':c['tip_clearance_m'],'blade_status':'new conditional metal-angle loft; not HECC scaled validated profile','blade_angle_table_deg':{k:bcad[k] for k in ['beta_hub_deg','beta_mid_deg','beta_shroud_deg']},'meridional':bcad,'angle_t':B['candidate_geometry']['t'],'thickness_t':B['candidate_geometry']['thickness_t'],'thickness_normal_m':B['candidate_geometry']['thickness_normal_m']})
 g['inlet'].update({'eye_x_m':bcad['global_LE_x_m'],'eye_tip_radius_m':c['eye_tip_radius_m']})
 if name=='minimal_change':
  outer=[[.134,.070],[.134,.078],[.140,.084],[.242,.084]]
  inner=[[.142,.070],[.145,.071],[.148,.074],[.154,.074],[.220,.041],[.242,.041]]
  g['diffuser']['bend_status']='miter/diagonal conditional turn; NOT a smooth pressure-recovery design'
 else:
  outer=[[.136,.080],[.136,.112]]+[[.148-.012*math.cos(math.pi*i/24),.112+.012*math.sin(math.pi*i/24)] for i in range(1,13)]+[[.265,.124]]
  inner=[[.142,.080],[.142,.112]]+[[.146-.004*math.cos(math.pi*i/24),.112+.004*math.sin(math.pi*i/24)] for i in range(1,13)]+[[.166,.110],[.235,.041],[.265,.041]]
  g['diffuser']['bend_status']='outer12mm/inner4mm quarterarc; nominal CAD design choice with3mmwall; CFD approximation documented separately'
 polygon=outer+list(reversed(inner))
 g['diffuser'].update({'status':'conditional selected vaneless shape','outer_wall_xr_m':outer,'inner_wall_xr_m':inner,'fluid_polygon_xr_m':polygon,'inlet_edge_indices':[len(polygon)-1,0],'outlet_edge_indices':[len(outer)-1,len(outer)]})
 d['fluid_polygon_xr_m']=polygon;d['outer_wall_xr_m']=outer;d['inner_wall_xr_m']=inner
 g['combustor'].update({'status':v['combustor']['status'],'dome_x0_m':cg['x_dome_start_m'],'dome_x1_m':cg['x_dome_end_m'],'liner_end_x_m':cg['x_liner_end_m'],'inner_liner_inner_radius_m':cg['inner_liner_inner_radius_m'],'inner_liner_outer_radius_m':cg['inner_liner_outer_radius_m'],'outer_liner_inner_radius_m':cg['outer_liner_inner_radius_m'],'outer_liner_outer_radius_m':cg['outer_liner_outer_radius_m'],'plenum_inner_radius_m':.041,'plenum_outer_radius_m':d['plenum_Ro_m'],'hole_rows':cg['hole_rows'],'aft_plenum_closure_thickness_m':.002,'aft_closure_status':'new conditional sealing architecture; leakage unmeasured'})
 g['combustor']['injectors'].update({'stem_outer_radius_m':.0016,'stem_inner_radius_m':.0008,'stem_x0_m':cg['x_dome_start_m']-.014,'tip_x_m':cg['x_dome_end_m']+.012,'status':'connected fuel placeholders; actual atomizer unresolved'})
 linerend=cg['x_liner_end_m'];turbend=linerend+.070
 g['turbine_interface'].update({'x0_m':linerend,'x1_m':turbend})
 g['exhaust'].update({'inner_wall_xr_m':[[turbend,.060],[min(turbend+.09,.60),.045],[.650,v['nozzle']['exit_diameter_m']/2]],'centerbody_xr_m':[[turbend,.021],[min(turbend+.09,.60),.008],[min(turbend+.10,.61),0.]],'status':'conditional fixed-area nozzle layout; turbine/NGV boundary-only no validated aerodynamic row'})
 g['case']['breaks_x_m']=[0.,.080,.160,cg['x_dome_start_m'],linerend,turbend,.650]

p['geometry']['status']='frozen_conditional_reference_C5_R1'
p['diffuser_alternatives']={'selected':'vaneless','vaned_alternative':copy.deepcopy(C['variants']['performance_vaned']),'rejected_OD230_reason':'r3=.112 plus finite bend allowance and3mmwall requires largercase; cannot use bendouterradius as radialdiffuserexit.'}
p['gates_predeclared']={'declared_utc':stamp,'0D_mass_relative':1e-8,'0D_energy_relative':1e-7,'root_relative':1e-6,'shaft_relative':1e-5,'CFD_mass_relative':.005,'CFD_energy_relative':.01,'CFD_last_window_drift_relative':.01,'CFD_finest_pair_QoI_change_relative':.05,'comparison_margin_note':'5% screening target resolves only proposed differences exceeding10%; smaller differences cannot decide alternative superiority. Physical requirement margin is unknown.','GCI_use':'only systematic same-topology/model/BC refinement, converged physical QoI, interpretable order/asymptotic evidence; else INSUFFICIENT','physical_validation':'INSUFFICIENT without maps/material/spray/hot tests; never inferred from small residuals'}
path=ROOT/'shared/parameters.json';path.write_text(json.dumps(p,ensure_ascii=False,indent=2)+'\n')
(ROOT/'shared/parameters.sha256').write_text(hashlib.sha256(path.read_bytes()).hexdigest()+'  parameters.json\n')
rows=[]
def walk(x,prefix=''):
 if isinstance(x,dict):
  for k,v in x.items():walk(v,prefix+'.'+k if prefix else k)
 elif isinstance(x,list):
  for i,v in enumerate(x):walk(v,f'{prefix}[{i}]')
 else:
  status='design_choice_or_uncalibrated_assumption'
  if prefix.startswith('historical_targets'):status='historical_not_reconfirmed'
  elif prefix.startswith('baseline'):status='observed_file_or_git'
  elif 'null'==str(x).lower() or x is None:status='unresolved'
  rows.append([prefix,x,status,'shared/parameters.json C5-R1; detailed source applicability in component source ledgers'])
walk(p)
with (ROOT/'shared/parameter_provenance.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['parameter_path','value','status','evidence']);w.writerows(rows)
print('FROZEN',path,'sha256',hashlib.sha256(path.read_bytes()).hexdigest(),'leaves',len(rows))
