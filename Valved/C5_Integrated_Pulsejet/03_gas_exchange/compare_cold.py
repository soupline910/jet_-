#!/usr/bin/env python3
"""Compare executed cold cases using the predeclared gates; never manufacture a GCI."""
from pathlib import Path
import argparse,json,math,re,hashlib,csv
import numpy as np
from foam_ascii import mesh,fields,NUM
B=Path(__file__).resolve().parent
def hist(p):return np.genfromtxt(p,delimiter=',',names=True)
def l2diff(a,b,t):return math.sqrt(float(np.trapezoid((a-b)**2,t)/max(np.trapezoid(b*b,t),1e-30)))
def mesh_indicators(c):
 m=mesh(c);pts=m['points'];dx=np.diff(np.unique(np.round(pts[:,0],12)));dx=dx[dx>1e-10];dr=[]
 for x in np.unique(pts[:,0]):
  rr=np.unique(np.round(np.linalg.norm(pts[pts[:,0]==x,1:],axis=1),12));d=np.diff(rr);dr.extend(d[d>1e-10])
 man=json.loads((c/'case_manifest.json').read_text());e=man['environment'];cs=math.sqrt(e['gamma']*e['R_J_kgK']*e['temperature_K']);log=(c/'log.rhoPimpleFoam').read_text();co=[float(x)for x in re.findall(r'Courant Number mean: '+NUM+r' max: ('+NUM+')',log)];ch=(c/'log.checkMesh').read_text()
 return {'min_axial_spacing_m':float(dx.min()),'min_radial_node_spacing_m':float(min(dr)),'acoustic_courant_c_dt_over_min_dx_dr':float(cs*man['dt_s']/min(dx.min(),min(dr))),'max_logged_convective_Courant':max(co)if co else None,'max_nonorthogonality_deg':float(re.search(r'Mesh non-orthogonality Max: ('+NUM+')',ch)[1]),'max_skewness':float(re.search(r'Max skewness = ('+NUM+')',ch)[1])}
def main():
 a=argparse.ArgumentParser();a.add_argument('--cases-root',type=Path,default=B/'cfd/cases');a.add_argument('--output-root',type=Path,default=B/'results');o=a.parse_args();out=o.output_root;out.mkdir(parents=True,exist_ok=True);names=['coarse','medium','fine','medium_half_dt'];rs={};hs={};input_hash=json.loads((o.cases_root/'coarse/case_manifest.json').read_text())['shared_source']['sha256'];current_release_hash=hashlib.sha256((B.parent/'shared/parameters.json').read_bytes()).hexdigest()
 for n in names:
  c=o.cases_root/n;assert json.loads((c/'case_manifest.json').read_text())['shared_source']['sha256']==input_hash;r=json.loads((c/'results.json').read_text());r.update(mesh_indicators(c));h=hist(c/'history.csv');hs[n]=h
  checks={'exit0':r['exitcode']==0,'mesh':r['mesh_OK']and r['max_nonorthogonality_deg']<65 and r['max_skewness']<4,'end20ms':abs(r['final_s']-.02)<1e-12,'positive_bounded':r['p_min_Pa']>100000 and r['p_max_Pa']<102650 and r['T_min_K']>290 and r['T_max_K']<296 and r['Mach_max']<.01,'EOS':r['EOS_R_max_relative_error']<1e-8,'linear_residual':r['max_final_linear_residual']<1e-8,'continuity':r['max_abs_cumulative_continuity']<1e-7,'acoustic_courant_heuristic':r['acoustic_courant_c_dt_over_min_dx_dr']<.6,'mass_storage':r['mass_error_relative_gross_throughput']<.005,'total_energy_gross_enthalpy':r['energy_error_relative_gross_total_enthalpy']<.01,'gauge_energy_B_5pct':r['gauge_energy_error_relative_initial_linear_acoustic_energy']<.05,'gauge_energy_F_1pct':r['gauge_energy_error_relative_initial_linear_acoustic_energy']<.01}
  checks={k:bool(v)for k,v in checks.items()};r['gates']=checks;r['all_local_gates_pass']=all(v for k,v in checks.items()if k!='gauge_energy_F_1pct');r['all_independent_gates_pass']=all(checks.values());rs[n]=r
 comparisons={}
 for key,lo,hi in [('spatial_medium_fine','medium','fine'),('temporal_medium_half_dt','medium','medium_half_dt')]:
  a1,b1=hs[lo],hs[hi];t=b1['t_s'];aa=np.interp(t,a1['t_s'],a1['pch_mean_gauge_Pa']);bb=b1['pch_mean_gauge_Pa'];p=l2diff(aa,bb,t);q=abs(rs[lo]['gross_mass_throughput_kg']-rs[hi]['gross_mass_throughput_kg'])/rs[hi]['gross_mass_throughput_kg'];limit=.05 if key.startswith('spatial')else .01
  comparisons[key]={'relative_L2_chamber_pressure':p,'relative_gross_mass_throughput':q,'limit':limit,'pass':p<limit and q<limit,'history_sampling_s':.00005}
 prior=B.parent/'02_system/results/minimum_change__fixed_open__ambient_mouth_CFD_comparator.csv';network=None
 if prior.exists() and input_hash==current_release_hash:
  ah=hist(prior);bh=hs['fine'];t=bh['t_s'];network={'source':str(prior.relative_to(B.parent)),'source_sha256':hashlib.sha256(prior.read_bytes()).hexdigest(),'not_experimental_validation':True,'same_pressure_release_Gaussian_auxiliary_only':True,'chamber_pressure_relative_L2':l2diff(bh['pch_mean_gauge_Pa'],np.interp(t,ah['time_s'],ah['chamber_volumeavg_p_prime_Pa']),t)}
  for port,ap in [('inlet','inlet_mouth_mass_prime_kg_s'),('outlet','tail_mouth_mass_prime_kg_s')]:
   aa=np.interp(t,ah['time_s'],ah[ap]);bb=bh[port+'_net_out_kg_s'];network[port+'_mass_flux_relative_L2']=l2diff(bb,aa,t);lags=np.arange(-40,41);corr=[np.dot(aa[max(0,k):len(aa)+min(0,k)],bb[max(0,-k):len(bb)-max(0,k)])for k in lags];network[port+'_global_crosscorrelation_lag_s']=-float(lags[int(np.argmax(corr))]*.00005)
  network['lag_sampling_uncertainty_s']=.000025;network['lag_note']='Global waveform alignment over20ms; positive lag means CFD delayed relative to A. Not single-mode phase or frequency identification.'
 failed={n:[k for k,v in r['gates'].items()if not v]for n,r in rs.items()};reasons=[]
 if any(not rs[n]['all_independent_gates_pass']for n in ['coarse','medium','fine']):reasons.append('One or more predeclared independent/heuristic gates fail; completed solves do not establish valid acoustic-energy convergence.')
 if not comparisons['temporal_medium_half_dt']['pass']:reasons.append('Temporal sensitivity gate fails.')
 if not comparisons['spatial_medium_fine']['pass']:reasons.append('Spatial history/throughput sensitivity gate fails.')
 # Even if all gate checks pass, scalar asymptotic/order checks must precede GCI; this review records no GCI without them.
 gc={'status':'NOT_REPORTED','reasons':reasons or ['No demonstrated asymptotic monotonic scalar sequence; no inferred GCI from mesh count alone.'],'grid_refinement_ratio':1.5,'Fs':1.25}
 result={'status':'EXECUTED_COLD_SURROGATE_NOT_ENGINE_VALIDATION','cases':rs,'comparisons':comparisons,'network_crosscheck':network,'GCI':gc,'failed_gates':failed,'accepted_independent_cases':sum(r['all_independent_gates_pass']for r in rs.values()),'input_sha256':input_hash,'pressure_sampling_note':'50us saved histories give±25us peak timing resolution;20ms window gives50Hz Fourier spacing, no precise mode frequency claimed.'}
 (out/'numerical_validation.json').write_text(json.dumps(result,indent=2)+'\n')
 cols=['case','nCells','pch_RMS_Pa','gross_mass_throughput_kg','mass_error_relative_gross_throughput','energy_error_relative_gross_total_enthalpy','gauge_energy_error_relative_initial_linear_acoustic_energy','acoustic_courant_c_dt_over_min_dx_dr','all_independent_gates_pass']
 with(out/'case_comparison.csv').open('w')as f:w=csv.DictWriter(f,fieldnames=cols,extrasaction='ignore');w.writeheader();w.writerows(rs.values())
 print(json.dumps({'failed_gates':failed,'comparisons':comparisons,'network_crosscheck':network},indent=2))
if __name__=='__main__':main()

