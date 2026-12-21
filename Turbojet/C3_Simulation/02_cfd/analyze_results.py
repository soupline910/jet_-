#!/usr/bin/env python3
"""Read OpenFOAM ASCII mesh/fields; integrate retained boundary numerical phi.
No surrogate solver is used here. These are postprocessing calculations on actual CFD output.
"""
from pathlib import Path
import re,json,math,csv
import numpy as np
BASE=Path(__file__).resolve().parent
NUM=r'[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?'

def block(text,key):
 m=re.search(r'\b'+re.escape(key)+r'\s*\{',text)
 if not m:return ''
 a=m.end();level=1;i=a
 while level:
  if text[i]=='{':level+=1
  elif text[i]=='}':level-=1
  i+=1
 return text[a:i-1]

def listbody(text):
 m=re.search(r'\n\s*(\d+)\s*\n\(\s*\n(.*?)\n\)\s*',text,re.S)
 if not m:raise ValueError('No list body')
 return int(m[1]),m[2]

def field_value(text,key,n,vector=False):
 m=re.search(r'\b'+key+r'\s+(uniform|nonuniform)\s+(.+)',text,re.S)
 if not m:return None
 if m[1]=='uniform':
  v=m[2].split(';',1)[0];a=np.array([float(x) for x in re.findall(NUM,v)])
  return np.tile(a,(n,1)) if vector else np.full(n,float(a[0]))
 m2=re.search(r'List<\w+>\s+(\d+)\s*\((.*?)\)\s*;',m[2],re.S)
 if not m2:raise ValueError('Malformed nonuniform field')
 a=np.array([float(x) for x in re.findall(NUM,m2[2])])
 return a.reshape((-1,3)) if vector else a

def mesh(case):
 d=case/'constant/polyMesh';_,pt=listbody((d/'points').read_text());points=np.array([float(x) for x in re.findall(NUM,pt)]).reshape((-1,3))
 _,ft=listbody((d/'faces').read_text());faces=[np.array([int(x) for x in z.split()],int) for z in re.findall(r'\d+\(([^)]+)\)',ft)]
 _,ot=listbody((d/'owner').read_text());owner=np.array([int(x) for x in re.findall(r'\d+',ot)])
 patches={}
 for name in ['inlet','outlet','wall','wedgeLow','wedgeHigh','axis']:
  b=block((d/'boundary').read_text(),name);patches[name]={'n':int(re.search(r'nFaces\s+(\d+)',b)[1]),'start':int(re.search(r'startFace\s+(\d+)',b)[1])}
 areas=[];centers=[]
 for f in faces:
  p=points[f];areas.append(.5*np.cross(p,np.roll(p,-1,axis=0)).sum(axis=0));centers.append(p.mean(axis=0))
 return {'points':points,'faces':faces,'owner':owner,'patches':patches,'Sf':np.array(areas),'Cf':np.array(centers)}

def fields(case,time,m):
 out={}
 ncell=int(json.loads((case/'case_metadata.json').read_text())['cells'])
 for name in ['p','T','U','rho','phi']:
  p=case/str(time)/name
  if not p.exists():continue
  t=p.read_text();vec=name=='U';internal=field_value(t,'internalField',ncell,vec);b=block(t,'boundaryField');data={'internal':internal}
  for patch,info in m['patches'].items():
   if not info['n']:data[patch]=np.zeros((0,3)) if vec else np.zeros(0);continue
   f=block(b,patch);v=field_value(f,'value',info['n'],vec)
   if v is None:v=internal[m['owner'][info['start']:info['start']+info['n']]]
   data[patch]=v
  out[name]=data
 return out

def evaluate(case,time,m=None):
 meta=json.loads((case/'case_metadata.json').read_text());m=m or mesh(case);f=fields(case,time,m);cp=meta['Cp_J_kgK'];R=meta['R_J_kgK'];g=cp/(cp-R)
 th=math.radians(meta['wedge_angle_deg']);exact_scale=2*math.pi/math.sin(th);sector_scale=2*math.pi/th
 vals={};sector_E={}
 for patch in ['inlet','outlet']:
  info=m['patches'][patch];a=np.linalg.norm(m['Sf'][info['start']:info['start']+info['n']],axis=1);p=f['p'][patch];T=f['T'][patch];U=f['U'][patch];rho=f['rho'][patch];speed=np.linalg.norm(U,axis=1)
  phi=f['phi'][patch];primitive_phi=rho*np.sum(U*m['Sf'][info['start']:info['start']+info['n']],axis=1);w=np.abs(phi);h0=cp*T+.5*speed**2;T0=h0/cp;Mach=speed/np.sqrt(g*R*T);P0=p*(T0/T)**(g/(g-1));sector_E[patch]=float((phi*h0).sum())
  vals[patch]={'sector_mass_flow_signed_kg_s':float(phi.sum()),'primitive_rho_U_Sf_mass_flow_signed_kg_s':float(primitive_phi.sum()),'primitive_vs_numerical_phi_relative':float(primitive_phi.sum()/phi.sum()-1),'full_circle_mass_flow_signed_kg_s':float(phi.sum()*exact_scale),'mass_weighted_static_pressure_Pa':float(np.average(p,weights=w)),'area_weighted_static_pressure_Pa':float(np.average(p,weights=a)),'mass_weighted_static_temperature_K':float(np.average(T,weights=w)),'mass_weighted_total_temperature_K':float(np.average(T0,weights=w)),'mass_weighted_total_pressure_Pa':float(np.average(P0,weights=w)),'mass_weighted_speed_m_s':float(np.average(speed,weights=w)),'mass_weighted_axial_speed_m_s':float(np.average(U[:,0],weights=w)),'mass_weighted_Mach':float(np.average(Mach,weights=w)),'min_static_temperature_K':float(T.min()),'max_static_temperature_K':float(T.max()),'sector_area_m2':float(a.sum()),'sector_total_enthalpy_flux_signed_W':sector_E[patch],'EOS_max_R_difference_J_kgK':float(np.max(np.abs(p/rho/T-R))),'EOS_observed_R_J_kgK':float(np.mean(p/rho/T))}
 nout=vals['outlet']['sector_mass_flow_signed_kg_s'];nin=-vals['inlet']['sector_mass_flow_signed_kg_s'];masserr=(nout-nin)/nin
 energyerr=(sector_E['outlet']+sector_E['inlet'])/abs(sector_E['inlet'])
 ratio=meta['total_pressure_Pa']/meta['outlet_static_pressure_Pa'];Me=math.sqrt(2/(g-1)*(ratio**((g-1)/g)-1));Te=meta['total_temperature_K']/(1+.5*(g-1)*Me*Me);ue=Me*math.sqrt(g*R*Te);rho=meta['outlet_static_pressure_Pa']/(R*Te);mdot1d=rho*ue*math.pi*meta['outlet_radius_m']**2
 return {'time_index_SIMPLE_iteration':int(time),'sector_to_full_circle_area_factor':exact_scale,'naive_angular_factor':sector_scale,'sector_chord_area_over_exact_sector_area':math.sin(th)/th,'boundary':vals,'mass_balance_relative':masserr,'convective_total_enthalpy_flux_balance_relative':energyerr,'total_temperature_out_minus_in_K':vals['outlet']['mass_weighted_total_temperature_K']-vals['inlet']['mass_weighted_total_temperature_K'],'mass_flow_kg_s':nout*exact_scale,'mass_flow_naive_angular_scale_kg_s':nout*sector_scale,'ideal_1D_reference_not_CFD':{'exit_Mach':Me,'exit_static_temperature_K':Te,'exit_velocity_m_s':ue,'gas_mass_flow_kg_s':mdot1d},'mass_flow_vs_ideal_1D_relative':nout*exact_scale/mdot1d-1,'max_internal_out_of_plane_U_m_s':float(np.max(np.abs(f['U']['internal'][:,2])))}

def main():
 results=[]
 for name in ['C1_downstream_D102','hypothetical_D33']:
  for grid in ['20x6','30x9','40x12']:
   d=BASE/'cases'/name/grid;log=d/'log.rhoSimpleFoam'
   if not log.exists() or not re.search(r'\nEnd\s*$',log.read_text()):continue
   m=mesh(d);times=sorted(int(x.name) for x in d.iterdir() if x.name.isdigit() and int(x.name)>0);latest=times[-1];r=evaluate(d,latest,m);r['case']=str(d.relative_to(BASE));r['metadata']=json.loads((d/'case_metadata.json').read_text());r['mesh_OK']='Mesh OK.' in (d/'log.checkMesh').read_text();r['solver_ended']=True
   if len(times)>1:
    prev=evaluate(d,times[-2],m);r['stability']={'previous_iteration':times[-2],'latest_iteration':latest,'mass_flow_relative_change':r['mass_flow_kg_s']/prev['mass_flow_kg_s']-1,'outlet_T0_change_K':r['boundary']['outlet']['mass_weighted_total_temperature_K']-prev['boundary']['outlet']['mass_weighted_total_temperature_K']}
    old=fields(d,times[-2],m);new=fields(d,latest,m)
    for field in ['p','T','U']:
     r['stability'][field+'_relative_L2_change']=float(np.linalg.norm(new[field]['internal']-old[field]['internal'])/np.linalg.norm(new[field]['internal']))
   text=log.read_text();r['final_initial_residuals']={};r['final_linear_solve_residuals']={}
   for field,ini,fin in re.findall(r'Solving for (\w+), Initial residual = ('+NUM+r'), Final residual = ('+NUM+r')',text):r['final_initial_residuals'][field]=float(ini);r['final_linear_solve_residuals'][field]=float(fin)
   r['solver_CPU_seconds']=float(re.findall(r'ExecutionTime = ('+NUM+r') s',text)[-1]);r['mesh_metrics']={}
   mt=(d/'log.checkMesh').read_text()
   for k,pat in {'max_nonorthogonality_deg':r'Mesh non-orthogonality Max: ('+NUM+')','max_skewness':r'Max skewness = ('+NUM+')','max_aspect_ratio':r'Max aspect ratio = ('+NUM+')'}.items():
    mm=re.search(pat,mt);r['mesh_metrics'][k]=float(mm[1]) if mm else None
   results.append(r)
 for name in ['C1_downstream_D102','hypothetical_D33']:
  rows=[r for r in results if r['metadata']['name']==name]
  if rows:
   fine=rows[-1]['mass_flow_kg_s']
   for i,r in enumerate(rows):r['grid_change']={'mass_flow_vs_finest_relative':r['mass_flow_kg_s']/fine-1,'previous_to_this_relative':None if i==0 else r['mass_flow_kg_s']/rows[i-1]['mass_flow_kg_s']-1}
 out={'scope':'Actual OpenFOAM rhoSimpleFoam axisymmetric finite-volume compressible nonreacting subcomponent CFD; restored circular cutaway idealization. This is not whole-engine simulation or a discovered engine operating point.','solver':'OpenFOAM v1912 patch200626; Debian 1912.200626-3+b1; serial','case_count_completed':len(results),'results':results,'known_failed_runs':[{'case':'cases/C1_downstream_D102/40x12','log':'log.attempt01_functionObjects','failure':'sha1 IOstream failure only when runtime functionObjects enabled; excluded them and used independent ASCII postprocessing'},{'case':'cases/C1_downstream_D102/80x24','logs':['log.attempt01_uniformInitial','log.attempt02_mappedInitial','log.attempt03_reducedRelaxation','log.rhoSimpleFoam'],'failure':'Steady algorithm diverged; FPE/negative temperature. Not interpreted as physical engine instability, not included in valid grid sequence.'}]}
 (BASE/'results.json').write_text(json.dumps(out,indent=2)+'\n')
 cols=['shape','cells','mdot_kg_s','mdot_vs_1D_pct','T_exit_mass_K','V_exit_mass_m_s','Mach_exit_mass','mass_error_relative','h0_flux_error_relative','last_mdot_change_relative','outlet_primitive_phi_difference_pct']
 with (BASE/'grid_results.csv').open('w',newline='') as h:
  w=csv.writer(h);w.writerow(cols)
  for r in results:w.writerow([r['metadata']['name'],r['metadata']['cells'],r['mass_flow_kg_s'],100*r['mass_flow_vs_ideal_1D_relative'],r['boundary']['outlet']['mass_weighted_static_temperature_K'],r['boundary']['outlet']['mass_weighted_speed_m_s'],r['boundary']['outlet']['mass_weighted_Mach'],r['mass_balance_relative'],r['convective_total_enthalpy_flux_balance_relative'],r.get('stability',{}).get('mass_flow_relative_change'),100*r['boundary']['outlet']['primitive_vs_numerical_phi_relative']])
 print((BASE/'grid_results.csv').read_text())
if __name__=='__main__':main()
