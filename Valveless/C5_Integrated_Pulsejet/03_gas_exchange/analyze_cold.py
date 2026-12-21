#!/usr/bin/env python3
"""Audit actual transient OpenFOAM fields. Outward mass flux is positive."""
from pathlib import Path
import argparse,json,re,csv,math,hashlib
import numpy as np
from foam_ascii import mesh,fields,NUM
def trap(y,t):return float(np.trapezoid(y,t))
def times(c):return sorted([p.name for p in c.iterdir() if p.is_dir() and re.fullmatch(NUM,p.name)],key=float)
def analyze(c):
 c=Path(c);manifest=json.loads((c/'case_manifest.json').read_text());m=mesh(c);e=manifest['environment'];R=e['R_J_kgK'];g=e['gamma'];cp=g*R/(g-1);cv=R/(g-1);h0=cp*e['temperature_K'];factor=manifest['full_circle_factor'];V=m['V']*factor
 st=manifest['case_physical']['stations_m'];ctr=manifest['case_physical']['chamber_center_m'];maxr=max(x[1] for x in st);ch=[x[0] for x in st if abs(x[1]-maxr)<1e-9];mask=(m['C'][:,0]>=min(ch))&(m['C'][:,0]<=max(ch))
 ic=int(np.argmin(np.sum((m['C']-np.array([ctr,0.00001,0]))**2,axis=1)));rows=[];Rerr=0.
 for time in times(c):
  f=fields(c,time,m);p=f['p']['internal'];T=f['T']['internal'];U=f['U']['internal'];rho=f['rho']['internal'] if 'rho'in f else p/(R*T);K=.5*np.sum(U*U,axis=1);M=float(np.dot(rho,V));E=float(np.dot(rho*(cv*T+K),V));Eg=float(np.dot(rho*(cv*T+K-h0),V));Egs=float(np.dot(cv*rho*(T-e['temperature_K'])-R*e['temperature_K']*(rho-e['pressure_Pa']/(R*e['temperature_K']))+rho*K,V));Ma=np.sqrt(2*K)/np.sqrt(g*R*T)
  if 'rho'in f:Rerr=max(Rerr,float(np.max(np.abs(p/(rho*T)/R-1))))
  row={'t_s':float(time),'mass_kg':M,'energy_J':E,'gauge_energy_E_minus_h0M_J':Eg,'gauge_energy_ambient_referenced_J':Egs,'linear_acoustic_energy_J':float(np.dot((p-e['pressure_Pa'])**2/(2*g*e['pressure_Pa'])+.5*(e['pressure_Pa']/(R*e['temperature_K']))*np.sum(U*U,axis=1),V)),'pch_mean_gauge_Pa':float(np.dot(p[mask]-e['pressure_Pa'],V[mask])/V[mask].sum()),'pch_probe_gauge_Pa':float(p[ic]-e['pressure_Pa']),'p_min_Pa':float(p.min()),'p_max_Pa':float(p.max()),'T_min_K':float(T.min()),'T_max_K':float(T.max()),'Mach_max':float(Ma.max()),'enthalpy_out_W':0.,'gauge_enthalpy_out_W':0.,'heat_out_W':0.,'viscous_work_out_W':0.,'primitive_phi_abs_difference_kg_s':0.}
  for port in ['inlet','outlet']:
   q=m['patches'][port];ids=np.arange(q['start'],q['start']+q['n']);owners=m['owner'][ids];sf=m['Sf'][ids];area=np.linalg.norm(sf,axis=1);normal=sf/area[:,None];delta=m['Cf'][ids]-m['C'][owners];dn=np.einsum('ij,ij->i',delta,normal)
   pp=f['p'][port];tt=f['T'][port];uu=f['U'][port];rr=f['rho'][port] if 'rho'in f else pp/(R*tt);kk=.5*np.sum(uu*uu,axis=1);primitive=rr*np.einsum('ij,ij->i',uu,sf)*factor
   phi=f['phi'][port]*factor if 'phi'in f else primitive
   row[port+'_net_out_kg_s']=float(phi.sum());row[port+'_gross_out_kg_s']=float(np.maximum(phi,0).sum());row[port+'_gross_in_kg_s']=float(-np.minimum(phi,0).sum());row[port+'_primitive_out_kg_s']=float(primitive.sum());row['primitive_phi_abs_difference_kg_s']+=float(np.abs(phi-primitive).sum())
   row[port+'_inflow_area_fraction']=float(area[phi<0].sum()/area.sum());row[port+'_outflow_area_fraction']=float(area[phi>0].sum()/area.sum())
   row['enthalpy_out_W']+=float(np.dot(phi,cp*tt+kk));row['gauge_enthalpy_out_W']+=float(np.dot(phi,cp*(tt-e['temperature_K'])+kk))
   # Mouth planes lie on straight segments: n=±x, imposed U_t=0.
   # Heat flux uses exact one-sided orthogonal normal derivative; laminar constant conductivity.
   heat=-e['mu_Pas']*cp/e['Pr']*(tt-T[owners])/dn*area*factor
   du_dx=(uu[:,0]-U[owners,0])/delta[:,0];tau_xx=4/3*e['mu_Pas']*du_dx
   work=-tau_xx*normal[:,0]*uu[:,0]*area*factor
   row['heat_out_W']+=float(heat.sum());row['viscous_work_out_W']+=float(work.sum())
   ma2=np.sum(uu*uu,axis=1)/(g*R*tt);pt=pp*(1+(g-1)/2*ma2)**(g/(g-1));w=np.abs(phi)
   row[port+'_Pt_abs_flux_mean_Pa']=float(np.dot(pt,w)/w.sum()) if w.sum()>1e-20 else float(pp.mean())
  rows.append(row)
 t=np.array([r['t_s']for r in rows]);arr=lambda k:np.array([r[k]for r in rows])
 massflux=arr('inlet_net_out_kg_s')+arr('outlet_net_out_kg_s');gross=arr('inlet_gross_out_kg_s')+arr('inlet_gross_in_kg_s')+arr('outlet_gross_out_kg_s')+arr('outlet_gross_in_kg_s');through=trap(gross,t);M=arr('mass_kg');masserr=M[-1]-M[0]+trap(massflux,t)
 energyflux=arr('enthalpy_out_W')+arr('heat_out_W')+arr('viscous_work_out_W');gaugeflux=arr('gauge_enthalpy_out_W')+arr('heat_out_W')+arr('viscous_work_out_W');Eg=arr('gauge_energy_ambient_referenced_J');Egerr=Eg[-1]-Eg[0]+trap(gaugeflux,t);E=arr('energy_J');Eerr=E[-1]-E[0]+trap(energyflux,t)
 grossH=trap((arr('inlet_gross_out_kg_s')+arr('inlet_gross_in_kg_s')+arr('outlet_gross_out_kg_s')+arr('outlet_gross_in_kg_s'))*h0,t)
 log=(c/'log.rhoPimpleFoam').read_text();check=(c/'log.checkMesh').read_text() if(c/'log.checkMesh').exists()else'';res=[float(x)for x in re.findall(r'Final residual = ('+NUM+')',log)];cont=[float(x)for x in re.findall(r'cumulative = ('+NUM+')',log)]
 summary={'case':c.name,'nCells':m['ncells'],'nSaved':len(rows),'final_s':float(t[-1]),'exitcode':int((c/'exitcode').read_text()),'mesh_OK':'Mesh OK.'in check,'p_min_Pa':float(arr('p_min_Pa').min()),'p_max_Pa':float(arr('p_max_Pa').max()),'T_min_K':float(arr('T_min_K').min()),'T_max_K':float(arr('T_max_K').max()),'Mach_max':float(arr('Mach_max').max()),'EOS_R_max_relative_error':Rerr,'max_final_linear_residual':max(res)if res else None,'max_abs_cumulative_continuity':max(map(abs,cont))if cont else None,'mass_storage_change_kg':float(M[-1]-M[0]),'integrated_signed_mass_out_kg':trap(massflux,t),'gross_mass_throughput_kg':through,'mass_balance_error_kg':float(masserr),'mass_error_relative_gross_throughput':float(abs(masserr)/max(through,1e-30)),'mass_error_relative_initial_storage':float(abs(masserr)/M[0]),'energy_storage_change_J':float(E[-1]-E[0]),'integrated_total_energy_out_J':trap(energyflux,t),'energy_balance_error_J':float(Eerr),'energy_error_relative_gross_total_enthalpy':float(abs(Eerr)/max(grossH,1e-30)),'gauge_energy_formulation':'ambient-subtracted Cv*rho*(T-T0)-R*T0*(rho-rho0)+rho*K; old absolute E-h0M retained inhistory','gauge_energy_balance_error_J':float(Egerr),'gauge_energy_error_relative_initial_linear_acoustic_energy':float(abs(Egerr)/max(rows[0]['linear_acoustic_energy_J'],1e-30)),'initial_linear_acoustic_energy_J':rows[0]['linear_acoustic_energy_J'],'final_linear_acoustic_energy_J':rows[-1]['linear_acoustic_energy_J'],'pch_RMS_Pa':math.sqrt(trap(arr('pch_mean_gauge_Pa')**2,t)/(t[-1]-t[0])),'pch_final_Pa':float(arr('pch_mean_gauge_Pa')[-1]),'primitive_phi_L1_relative_gross_throughput':trap(arr('primitive_phi_abs_difference_kg_s'),t)/max(through,1e-30),'sampling_mass_integral_50_vs_100us_relative_gross':abs(trap(massflux,t)-trap(massflux[::2],t[::2]))/max(through,1e-30),'sampling_gauge_energy_integral_50_vs_100us_relative_initial_acoustic':abs(trap(gaugeflux,t)-trap(gaugeflux[::2],t[::2]))/max(rows[0]['linear_acoustic_energy_J'],1e-30)}
 for port in ['inlet','outlet']:
  for sense in ['out','in']:summary[port+'_gross_'+sense+'_kg']=trap(arr(port+'_gross_'+sense+'_kg_s'),t)
  peak=int(np.argmax(arr(port+'_net_out_kg_s')));summary[port+'_max_out_peak_time_s']=float(t[peak]);summary[port+'_max_out_kg_s']=float(arr(port+'_net_out_kg_s')[peak])
 with(c/'history.csv').open('w')as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 (c/'results.json').write_text(json.dumps(summary,indent=2)+'\n')
 return summary
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('cases',nargs='+');o=a.parse_args()
 for c in o.cases:print(json.dumps(analyze(c),indent=2))

