#!/usr/bin/env python3
"""Equation/interface audits; a code PASS never changes failed-CFD verdict."""
import hashlib,json,pathlib,math
from analyze_cfd import block,value
import numpy as np
BASE=pathlib.Path(__file__).resolve().parent

def main():
 shared=BASE.parent/'shared/parameters.json';root=json.loads(shared.read_text());sha=hashlib.sha256(shared.read_bytes()).hexdigest();d=json.loads((BASE/'results/loss_comparison.json').read_text());checks=[]
 assert d['parameter_sha256']==sha
 for row in d['nominal_reference_points']:
  b=row['B_reference'];r=row['result'];m=b['inputs']['mdot_air_kg_s'];i=r['inlet'];a=r['areas'];components=sum(c['delta_Pt_Pa'] for c in r['components']);checks.append({'variant':row['variant'],'Cr_B_to_C_difference_m_s':i['Cr2_m_s']-b['Cr2_m_s'],'S2_mass_residual_kg_s':i['rho_kg_m3']*i['Cr2_m_s']*a['impeller_effective_m2']-m,'loss_component_sum_residual_Pa':components-r['loss_Pa'],'Cp_plus_omega':r['Cp']+r['omega_qtotal']})
  assert abs(i['Cr2_m_s']-b['Cr2_m_s'])<1e-8
  assert abs(checks[-1]['S2_mass_residual_kg_s'])<1e-10
  assert abs(components-r['loss_Pa'])<1e-8
  assert r['Tt3_K']==b['Tt2_K']
  assert 0<r['p3_Pa']<=r['Pt3_Pa']<b['Pt2_Pa']
  assert r['Cp']+r['omega_qtotal']<=1+1e-10
  assert 0<a['plenum_effective_m2']<=a['plenum_gross_m2']
  assert all(c['delta_Pt_Pa']>=0 for c in r['components'])
 vanes={r['variant']:r['result'].get('vane_geometric_capacity_screen') for r in d['nominal_reference_points']}
 assert vanes['performance_vaned']['optimistic_sonic_capacity_kg_s']<.27
 assert vanes['performance_vaned_12deg']['optimistic_sonic_capacity_kg_s']>.27
 cfd=json.loads((BASE/'cfd/numerical_validation.json').read_text());assert cfd['accepted_CFD_cases']==0 and cfd['attempted_final_cases']==9
 assert all(r['solver_exit']!=0 and r['status']=='FAIL_NO_CONVERGED_SOLUTION' for r in cfd['cases'])
 assert all(r['parameter_sha256']==sha for r in cfd['cases'])
 bc=root['system']['cold_CFD_common_comparison'];transport=root['system']['properties']['cfd_air_viscosity'];physical_checks=[]
 for case in sorted((BASE/'cfd/cases').glob('*/*')):
  if not (case/'case_metadata.json').exists():continue
  meta=json.loads((case/'case_metadata.json').read_text());nr=meta['nr'];pin=block(block((case/'0/p').read_text(),'boundaryField'),'inlet');actual_p0=value(pin,'p0',nr);expected_p0=np.array([bc['Pt2_Pa']*(1-bc['inlet_total_pressure_amplitude_fraction']*math.cos(2*math.pi*(i+.5)/nr)) for i in range(nr)]);err=float(np.max(np.abs(actual_p0-expected_p0)))
  assert err<1e-6
  for field,key in [('k','inlet_turbulent_k_m2_s2'),('omega','inlet_turbulent_omega_s_inv')]:
   inlet=block(block((case/'0'/field).read_text(),'boundaryField'),'inlet');assert np.all(value(inlet,'value',nr)==bc[key]);assert meta[key]==bc[key]
  thermo=(case/'constant/thermophysicalProperties').read_text();assert f"Pr {transport['Prandtl_number']:.13g};" in thermo
  assert meta['Prandtl_number']==transport['Prandtl_number'] and meta['inlet_Pt_amplitude_fraction']==bc['inlet_total_pressure_amplitude_fraction']
  physical_checks.append({'case':str(case.relative_to(BASE)),'inlet_p0_max_reconstruction_difference_Pa':err,'k_omega_Pr_shared_match':True})
 geom=json.loads((BASE/'cfd/geometry_correspondence.json').read_text());assert geom['shared_sha256']==sha;assert all(r['matches_frozen_polyline_to_1nm'] for r in geom['results'])
 out={'shared_sha256':sha,'implementation_equation_interface_audits':'PASS','checks':checks,'single_source_CFD_boundary_transport_checks':physical_checks,'aerodynamic_CFD_validation':'HOLD_FAILED_ALL_9','GCI':'NOT_COMPUTED_INVALID_FAILED_SOLUTIONS','scope':'Internal consistency and retained failure provenance only; no physical validation from these assertions'};(BASE/'results/verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({'equation_interface_audits':'PASS','CFD_validation':'HOLD_FAILED_ALL_9'}))

if __name__=='__main__':main()
