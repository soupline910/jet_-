#!/usr/bin/env python3
"""Source-hashed common-condition and coupled-reference ROM comparisons."""
import argparse,copy,csv,hashlib,importlib.util,itertools,json,pathlib,math,sys
sys.dont_write_bytecode=True
from diffuser_model import evaluate
BASE=pathlib.Path(__file__).resolve().parent

def load_module(p):
 spec=importlib.util.spec_from_file_location('c5_b_for_diffuser',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def writecsv(p,rows):
 with p.open('w',newline='') as f:w=csv.DictWriter(f,list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
def main():
 p=argparse.ArgumentParser();p.add_argument('--shared',type=pathlib.Path,default=BASE.parent/'shared'/'parameters.json');p.add_argument('--out',type=pathlib.Path,default=BASE/'results');args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
 s=json.loads(args.shared.read_text());B=load_module(BASE.parent/'03_compressor'/'compressor_model.py');amb=s['system']['ambient'];pt1=amb['pressure_Pa']*s['system']['inlet_total_pressure_recovery'];tt1=amb['temperature_K'];bc=s['system']['cold_CFD_common_comparison'];nominal=[];common=[];sensitivity=[]
 variants={n:copy.deepcopy(v['diffuser']) for n,v in s['variants'].items()};variants['performance_vaned']=copy.deepcopy(s['diffuser_alternatives']['vaned_alternative']);
 # The alternative uses the same corrected OD254/b6/return geometry as selected;
 # only aerodynamic vane assumptions change. Shared older proposal geometry
 # keys are replaced explicitly by frozen selected geometry for a fair A/B test.
 va=s['diffuser_alternatives']['vaned_alternative'];vc=copy.deepcopy(variants['performance_candidate']);vc.update(kind='vaned',swirl_retention=va.get('swirl_retention',.35),vane_count_assumed=va['vane_count_assumed'],vane_thickness_m=va['vane_thickness_m'],vane_design_inlet_angle_from_tangent_deg=va['vane_design_inlet_angle_from_tangent_deg']);variants['performance_vaned']=vc
 vc12=copy.deepcopy(vc)
 if 'vaned_12deg_conditional' in s['diffuser_alternatives']:
  vc12.update(s['diffuser_alternatives']['vaned_12deg_conditional'])
 else:
  vc12.update(vane_design_inlet_angle_from_tangent_deg=12.,vane_inlet_radius_ratio=1.08,vane_exit_radius_m=.100,comparison_status='UNFROZEN PROPOSAL: not authoritative shared alternative')
 variants['performance_vaned_12deg']=vc12
 for n,cfg in variants.items():
  bn='performance_candidate' if n.startswith('performance_vaned') else n;comp=copy.deepcopy(s['variants'][bn]['compressor']);comp['diagnostic_air_viscosity']=copy.deepcopy(s['system']['properties']['diagnostic_air_viscosity']);mref=comp['mdot_ref_kg_s'];b=B.evaluate(mref,comp['N_ref_rpm'],pt1,tt1,comp);r=evaluate(mref,b['Pt2_Pa'],b['Tt2_K'],b,dict(cfg,name=n))
  if cfg['kind']=='vaned':
   rv=cfg['r2_m']*cfg.get('vane_inlet_radius_ratio',1.08);z=cfg['vane_count_assumed'];thick=cfg['vane_thickness_m'];beta=math.radians(cfg['vane_design_inlet_angle_from_tangent_deg']);ath=z*cfg['b2_m']*(2*math.pi*rv/z*math.sin(beta)-thick);g=1005/(1005-287);cap=ath*b['Pt2_Pa']/math.sqrt(b['Tt2_K'])*math.sqrt(g/287)*(2/(g+1))**((g+1)/(2*(g-1)))
   r['vane_geometric_capacity_screen']={'vane_count':z,'LE_radius_m':rv,'normal_thickness_m':thick,'inlet_angle_from_tangent_deg':math.degrees(beta),'normal_open_throat_m2':ath,'optimistic_sonic_capacity_kg_s':cap,'reference_flow_kg_s':mref,'capacity_margin_fraction':cap/mref-1,'verdict':'FAIL_GEOMETRIC_CAPACITY' if cap<mref else 'CONDITIONAL_CAPACITY_ONLY_NOT_A_PROFILE_DESIGN','assumption':'Uniform normal LE opening, no endwall blockage or prior loss; optimistic upper bound, no effective throat CFD'}
  nominal.append({'variant':n,'B_reference':b,'result':r})
  for m in [.10,.15,.20,.25,.30]:
   try:
    rr=evaluate(m,bc['Pt2_Pa'],bc['Tt2_K'],{'Ctheta2_m_s':bc['Ctheta2_m_s'],'A2_effective_m2':b['A2_effective_m2']},dict(cfg,name=n));common.append({'variant':n,'mdot_kg_s':m,'status':'conditional_ROM',**{k:rr[k] for k in ['Pt3_Pa','p3_Pa','loss_Pa','Cp','omega_qtotal']}})
   except ValueError as e:common.append({'variant':n,'mdot_kg_s':m,'status':'no_subsonic_ROM_branch','reason':str(e)})
  # Defined scenario envelope, not a probability interval or fitted error bar.
  keys=['Darcy_f','inlet_velocity_COV','bend_K','plenum_swirl_mix_fraction','fuel_projected_blockage_fraction'];bounds=[(.018,.040),(.10,.35),(.15,.80),(.10,.60),(0.,.20)]
  for vals in itertools.product(*bounds):
   cc=copy.deepcopy(cfg);cc.update(dict(zip(keys,vals)))
   try:
    rr=evaluate(mref,b['Pt2_Pa'],b['Tt2_K'],b,dict(cc,name=n));sensitivity.append({'variant':n,**dict(zip(keys,vals)),**{k:rr[k] for k in ['loss_Pa','loss_fraction_Pt2','Cp','omega_qtotal']},'status':'conditional_scenario'})
   except ValueError as e:sensitivity.append({'variant':n,**dict(zip(keys,vals)),'status':'no_subsonic_ROM_branch','reason':str(e)})
 summary=[]
 for row in nominal:
  n=row['variant'];r=row['result'];ss=[q for q in sensitivity if q['variant']==n and 'loss_Pa' in q];summary.append({'variant':n,'mdot_kg_s':row['B_reference']['inputs']['mdot_air_kg_s'],'Pt2_Pa':row['B_reference']['Pt2_Pa'],'Tt2_K':row['B_reference']['Tt2_K'],'Ctheta2_m_s':row['B_reference']['Ctheta2_m_s'],**{k:r[k] for k in ['Pt3_Pa','p3_Pa','loss_Pa','loss_fraction_Pt2','Cp','omega_qtotal']},'scenario_loss_min_Pa':min(q['loss_Pa'] for q in ss),'scenario_loss_max_Pa':max(q['loss_Pa'] for q in ss)})
 out={'parameter_path':str(args.shared),'parameter_sha256':hashlib.sha256(args.shared.read_bytes()).hexdigest(),'scope':'Uncalibrated screening loss ledger; no experimental/NASA efficiency transfer; no CFD calibration','station_contract':'B S1->S2 impeller-only, C S2->S3 once; no combustor loss','nominal_reference_points':nominal,'scenario_envelope_summary':summary}
 (args.out/'loss_comparison.json').write_text(json.dumps(out,indent=2)+'\n');writecsv(args.out/'reference_loss_comparison.csv',summary);writecsv(args.out/'common_boundary_loss_curves.csv',common);writecsv(args.out/'assumption_scenarios.csv',sensitivity)
 comps=[]
 for row in nominal:
  for c in row['result']['components']:comps.append({'variant':row['variant'],**c})
 writecsv(args.out/'loss_components.csv',comps)
 c=variants['performance_vaned_12deg'];r0=c['r2_m']*c.get('vane_inlet_radius_ratio',1.08);r1=c.get('vane_exit_radius_m',.100);ble=c['vane_design_inlet_angle_from_tangent_deg'];bte=c.get('vane_design_exit_angle_from_tangent_deg',45.);angle=0.;length=0.;centerline=[];count=200
 for j in range(count+1):
  t=j/count;radius=r0+(r1-r0)*t
  if j:
   rm=r0+(r1-r0)*(j-.5)/count;bm=math.radians(ble+(bte-ble)*(j-.5)/count);dr=(r1-r0)/count;angle+=dr/(rm*math.tan(bm));length+=dr/math.sin(bm)
  centerline.append({'r_m':radius,'theta_rad':angle,'beta_from_tangent_deg':ble+(bte-ble)*t,'Y_m':radius*math.cos(angle),'Z_m':radius*math.sin(angle)})
 chord=math.hypot(centerline[-1]['Y_m']-r0,centerline[-1]['Z_m']);pitch=2*math.pi*(r0+r1)/2/c['vane_count_assumed'];writecsv(args.out/'conditional_vaned_12deg_centerline.csv',centerline)
 cg={'status':'CONDITIONAL shared study alternative; no fabrication profile' if 'vaned_12deg_conditional' in s['diffuser_alternatives'] else 'UNFROZEN conditional proposal','parameter_sha256':hashlib.sha256(args.shared.read_bytes()).hexdigest(),'row_count':c['vane_count_assumed'],'inlet_radius_m':r0,'exit_radius_m':r1,'vaneless_gap_r2_to_LE_m':r0-c['r2_m'],'row_to_diffuser_exit_vaneless_length_m':c['r3_m']-r1,'height_m':c['b2_m'],'normal_thickness_assumed_m':c['vane_thickness_m'],'LE_angle_from_tangent_deg':ble,'TE_angle_from_tangent_deg':bte,'camberline_arc_length_m':length,'camberline_chord_m':chord,'pitch_at_mean_radius_m':pitch,'chord_to_pitch_solidity':chord/pitch,'swept_theta_deg':math.degrees(angle),'profile_hold':'LE radius, TE shape, surface thickness law, actual normal throat, boundary layers and incidence/stall range unresolved; no vane CAD/CFD claim'};(args.out/'conditional_vaned_12deg_geometry.json').write_text(json.dumps(cg,indent=2)+'\n');print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
