#!/usr/bin/env python3
"""Independent ASCII postprocessing of actual OpenFOAM fields and face phi."""
import argparse,csv,json,math,pathlib,re
import numpy as np
BASE=pathlib.Path(__file__).resolve().parent
NUM=r'[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?'
def block(text,key):
 m=re.search(r'\b'+re.escape(key)+r'\s*\{',text)
 if not m:return ''
 a=m.end();i=a;n=1
 while n:
  if text[i]=='{':n+=1
  elif text[i]=='}':n-=1
  i+=1
 return text[a:i-1]
def listbody(text):
 m=re.search(r'\n\s*(\d+)\s*\n\(\s*\n(.*?)\n\)\s*',text,re.S)
 if not m:raise ValueError('No list body')
 return int(m[1]),m[2]
def value(text,key,n,vector=False):
 m=re.search(r'\b'+re.escape(key)+r'\s+(uniform|nonuniform)\s+(.+)',text,re.S)
 if not m:return None
 if m[1]=='uniform':
  a=np.array([float(x) for x in re.findall(NUM,m[2].split(';',1)[0])]);return np.tile(a,(n,1)) if vector else np.full(n,float(a[0]))
 m2=re.search(r'List<\w+>\s+(\d+)\s*\((.*?)\)\s*;',m[2],re.S)
 if not m2:raise ValueError('Malformed nonuniform')
 a=np.array([float(x) for x in re.findall(NUM,m2[2])]);return a.reshape((-1,3)) if vector else a
def mesh(case):
 d=case/'constant/polyMesh';_,t=listbody((d/'points').read_text());pts=np.array([float(x) for x in re.findall(NUM,t)]).reshape((-1,3));_,t=listbody((d/'faces').read_text());faces=[np.array([int(x) for x in s.split()]) for s in re.findall(r'\d+\(([^)]+)\)',t)]
 _,t=listbody((d/'owner').read_text());own=np.array([int(x) for x in re.findall(r'\d+',t)]);_,t=listbody((d/'neighbour').read_text());nei=np.array([int(x) for x in re.findall(r'\d+',t)])
 patches={};bt=(d/'boundary').read_text()
 for n in ['inlet','outlet','innerWall','outerWall','wedgeLow','wedgeHigh']:
  b=block(bt,n);patches[n]={'n':int(re.search(r'nFaces\s+(\d+)',b)[1]),'start':int(re.search(r'startFace\s+(\d+)',b)[1])}
 sf=[];cf=[]
 for face in faces:
  ps=pts[face];sf.append(.5*np.cross(ps,np.roll(ps,-1,axis=0)).sum(axis=0));cf.append(ps.mean(axis=0))
 nc=int(own.max())+1;cellpts=[set() for _ in range(nc)]
 for i,face in enumerate(faces):
  cellpts[own[i]].update(face)
  if i<len(nei):cellpts[nei[i]].update(face)
 centers=np.array([pts[list(s)].mean(axis=0) for s in cellpts])
 sf=np.array(sf);cf=np.array(cf);contrib=np.sum(sf*cf,axis=1)/3;vol=np.bincount(own,weights=contrib,minlength=nc)-np.bincount(nei,weights=contrib[:len(nei)],minlength=nc)
 return {'points':pts,'faces':faces,'owner':own,'neighbour':nei,'Sf':sf,'Cf':cf,'C':centers,'V':vol,'patches':patches,'ncells':nc}
def timestring(time):
 return str(time) if isinstance(time,str) else format(time,'.12g')
def fields(case,time,m):
 out={}
 for name in ['p','T','rho','U','phi','k','omega','nut']:
  p=case/timestring(time)/name
  if not p.exists():continue
  t=p.read_text();vec=name=='U';data={'internal':value(t,'internalField',m['ncells'],vec)};b=block(t,'boundaryField')
  for patch,inf in m['patches'].items():
   v=value(block(b,patch),'value',inf['n'],vec)
   if v is None:
    if name=='phi':raise ValueError('phi patch missing value')
    v=data['internal'][m['owner'][inf['start']:inf['start']+inf['n']]]
   data[patch]=v
  out[name]=data
 return out
def statistics(p,T,rho,U,phi,sf,scale,cp=1005.,R=287.):
 a=np.linalg.norm(sf,axis=1);speed=np.linalg.norm(U,axis=1);Tt=T+speed*speed/(2*cp);Pt=p*(Tt/T)**(cp/R);w=np.abs(phi);g=cp/(cp-R);un=np.sum(U*sf,axis=1)/a;pphi=rho*un*a
 # signed orientation of every section is forward, including inlet.
 av=lambda x:float(np.average(x,weights=w)) if w.sum()>0 else float('nan')
 neg=phi<0;pos=phi>0
 # Equivalent uniform forward mass-flux area, bounded by gross area.
 j=np.maximum(phi,0)/a
 aeff=float(np.sum(j*a)**2/np.sum(j*j*a)) if np.any(j) else 0.
 return {'mdot_kg_s':float(phi.sum()*scale),'gross_forward_mdot_kg_s':float(phi[pos].sum()*scale),'reverse_mdot_kg_s':float(-phi[neg].sum()*scale),'reverse_flux_fraction':float(-phi[neg].sum()/phi[pos].sum()) if np.any(pos) else None,'reverse_area_fraction':float(a[neg].sum()/a.sum()),'area_m2':float(a.sum()*scale),'forward_effective_area_m2':aeff*scale,'effective_to_gross_area':aeff/float(a.sum()),'primitive_phi_relative':float(pphi.sum()/phi.sum()-1),'p_Pa':av(p),'T_K':av(T),'Pt_Pa':av(Pt),'Tt_K':av(Tt),'speed_m_s':av(speed),'Mach':av(speed/np.sqrt(g*R*T)),'Ctheta_m_s':av(U[:,2]),'total_enthalpy_flux_W':float(np.sum(phi*(cp*T+speed*speed/2))*scale)}
def section(case,time,m,f,which):
 meta=json.loads((case/'case_metadata.json').read_text());scale=meta['full_annulus_scale'];cp=meta['CP_J_kgK'];R=meta['R_J_kgK']
 if which in ['inlet','outlet']:
  inf=m['patches'][which];sl=slice(inf['start'],inf['start']+inf['n']);sgn=-1 if which=='inlet' else 1
  return statistics(*[f[n][which] for n in ['p','T','rho','U']],sgn*f['phi'][which],sgn*m['Sf'][sl],scale,cp,R)
 x={'plenum':meta['physical_plenum_end_x_m'],'return':.166 if meta['variant'].startswith('performance') else .150}.get(which)
 ni=len(m['neighbour']);mask=(np.abs(m['Cf'][:ni,0]-x)<1e-9)&(np.abs(m['Sf'][:ni,0])>1e-10)
 idx=np.where(mask)[0]
 if not len(idx):return None
 own=m['owner'][idx];nei=m['neighbour'][idx];sign=np.sign(m['Sf'][idx,0]);sf=m['Sf'][idx]*sign[:,None]
 arr=[.5*(f[n]['internal'][own]+f[n]['internal'][nei]) for n in ['p','T','rho','U']]
 return statistics(*arr,f['phi']['internal'][idx]*sign,sf,scale,cp,R)
def evaluate(case,time,m=None):
 meta=json.loads((case/'case_metadata.json').read_text());cp,R,mu=meta['CP_J_kgK'],meta['R_J_kgK'],meta['mu_Pa_s'];m=m or mesh(case);f=fields(case,time,m);s={n:section(case,time,m,f,n) for n in ['inlet','plenum','outlet']};i,o,p=s['inlet'],s['outlet'],s['plenum'];q=i['Pt_Pa']-i['p_Pa'];p=p or o
 vals={'iteration':float(time),'sections':s,'mdot_kg_s':o['mdot_kg_s'],'mass_balance_relative':(o['mdot_kg_s']-i['mdot_kg_s'])/i['mdot_kg_s'],'convective_h0_flux_balance_relative':o['total_enthalpy_flux_W']/i['total_enthalpy_flux_W']-1,'Cp_S2_S3':(p['p_Pa']-i['p_Pa'])/q,'omega_S2_S3':(i['Pt_Pa']-p['Pt_Pa'])/q,'Pt_loss_S2_S3_Pa':i['Pt_Pa']-p['Pt_Pa'],'Pt_loss_S3_out_Pa':p['Pt_Pa']-o['Pt_Pa'],'internal_min_p_Pa':float(f['p']['internal'].min()),'internal_min_T_K':float(f['T']['internal'].min()),'internal_max_Mach':float((np.linalg.norm(f['U']['internal'],axis=1)/np.sqrt(cp/(cp-R)*R*f['T']['internal'])).max())}
 yp=[]
 for patch in ['innerWall','outerWall']:
  inf=m['patches'][patch];idx=np.arange(inf['start'],inf['start']+inf['n']);own=m['owner'][idx];normal=m['Sf'][idx]/np.linalg.norm(m['Sf'][idx],axis=1)[:,None];y=np.abs(np.sum((m['C'][own]-m['Cf'][idx])*normal,axis=1));k=f['k']['internal'][own];rho=f['rho']['internal'][own]
  yplus=.09**.25*np.sqrt(np.maximum(k,0))*y*rho/mu;yp.extend(yplus)
 vals['yPlus_wall_function_estimate']={'definition':'Cmu^.25*sqrt(k_owner)*normal cell-wall distance/nu_owner; independent fallback because stock yPlus function hits C3 known sha1 runtime error','min':float(np.min(yp)),'median':float(np.median(yp)),'max':float(np.max(yp)),'fraction_30_to_300':float(np.mean((np.array(yp)>=30)&(np.array(yp)<=300)))}
 scale=json.loads((case/'case_metadata.json').read_text())['full_annulus_scale'];rho=f['rho']['internal'];temp=f['T']['internal'];speed2=np.sum(f['U']['internal']**2,axis=1)
 vals['stored_mass_kg']=float(np.sum(rho*m['V'])*scale);vals['stored_internal_plus_kinetic_energy_J']=float(np.sum(m['V']*(rho*(cp*temp+speed2/2)-f['p']['internal']))*scale)
 return vals
def main():
 p=argparse.ArgumentParser();p.add_argument('--cases',type=pathlib.Path,default=BASE/'cfd'/'cases');p.add_argument('--out',type=pathlib.Path,default=BASE/'cfd');args=p.parse_args();results=[]
 for case in sorted(args.cases.glob('*/*')):
  if not (case/'case_metadata.json').exists():continue
  times=sorted((x.name for x in case.iterdir() if x.is_dir() and re.fullmatch(NUM,x.name) and float(x.name)>0),key=float)
  if not times:
   results.append({'case':str(case),'metadata':json.loads((case/'case_metadata.json').read_text()),'status':'FAIL_NO_SAVED_POSITIVE_TIME','failure_logs':[str(p.name) for p in case.glob('log.*')]});continue
  try:
   m=mesh(case);series=[evaluate(case,t,m) for t in times];r=dict(series[-1]);r.update(case=str(case),metadata=json.loads((case/'case_metadata.json').read_text()),time_series=series);r['saved_time_units']='seconds' if 'time_step_s' in r['metadata'] else 'SIMPLE iteration index';r['legacy_iteration_key_definition']='For true transient cases iteration is the stored physical time in seconds, not iteration count'
   if len(series)>1:
    prev=series[-2];r['last_saved_change']={k:(r[k]/prev[k]-1 if prev[k] else None) for k in ['mdot_kg_s','Cp_S2_S3','omega_S2_S3']}
    if 'time_step_s' in r['metadata']:
     dt=float(r['iteration'])-float(prev['iteration']);storage=(r['stored_mass_kg']-prev['stored_mass_kg'])/dt;net=.5*sum(z['sections']['inlet']['mdot_kg_s']-z['sections']['outlet']['mdot_kg_s'] for z in [prev,r]);estore=(r['stored_internal_plus_kinetic_energy_J']-prev['stored_internal_plus_kinetic_energy_J'])/dt;hnet=.5*sum(z['sections']['inlet']['total_enthalpy_flux_W']-z['sections']['outlet']['total_enthalpy_flux_W'] for z in [prev,r]);r['transient_storage_ledger']={'dM_dt_kg_s':storage,'interval_trapezoid_mdot_in_minus_out_kg_s':net,'coarse_saved_interval_mass_residual_kg_s':storage-net,'d_internal_plus_kinetic_energy_dt_W':estore,'interval_trapezoid_convective_h0_in_minus_out_W':hnet,'unclosed_energy_difference_W':estore-hnet,'scope':'Storage is included, but coarse saved-interval quadrature, inlet/outlet diffusive enthalpy and modeled turbulent flux are not fully integrated. No full energy-conservation claim; failed transients cannot establish a steady balance.'}
   logpath=case/('log.rhoPimpleFoam' if (case/'log.rhoPimpleFoam').exists() else 'log.rhoSimpleFoam');log=logpath.read_text();r['solver_ended']=bool(re.search(r'\nEnd\s*$',log));r['final_initial_residuals']={}
   for field,ini in re.findall(r'Solving for (\w+), Initial residual = ('+NUM+r')',log):r['final_initial_residuals'][field]=float(ini)
   r['mesh_OK']='Mesh OK.' in (case/'log.checkMesh').read_text();r['acceptance']={'solver_completed':r['solver_ended'],'mass_pass':abs(r['mass_balance_relative'])<.005,'monitor_pass':len(series)>=3 and all(x is not None and abs(x)<.01 for x in r.get('last_saved_change',{}).values()),'primitive_phi_pass':all(abs(s['primitive_phi_relative'])<.02 for s in [r['sections']['inlet'],r['sections']['outlet']]),'positive_p_T':r['internal_min_p_Pa']>0 and r['internal_min_T_K']>0}
   r['status']='PASS_SCREENING' if all(r['acceptance'].values()) else 'FAIL_OR_INSUFFICIENT_NOT_CONVERGED'
   results.append(r)
  except Exception as e:results.append({'case':str(case),'analysis_error':str(e)})
 args.out.mkdir(parents=True,exist_ok=True);(args.out/'results.json').write_text(json.dumps({'scope':'Actual nonreacting S2->S3 connected downstream OpenFOAM fields. Final true-transient runs failed; retained snapshots are diagnostics and are not converged stationary performance. No resolved rotor/full-engine CFD.','results':results},indent=2)+'\n')
 rows=[]
 for r in results:
  if 'metadata' not in r or 'mdot_kg_s' not in r:continue
  rows.append({'variant':r['metadata']['variant'],'cells':r['metadata']['cells'],**{k:r[k] for k in ['iteration','mdot_kg_s','mass_balance_relative','Cp_S2_S3','omega_S2_S3','Pt_loss_S2_S3_Pa','Pt_loss_S3_out_Pa']},'inlet_reverse_flux_fraction':r['sections']['inlet']['reverse_flux_fraction'],'outlet_primitive_phi_relative':r['sections']['outlet']['primitive_phi_relative'],'mass_pass':r['acceptance']['mass_pass'],'monitor_pass':r['acceptance']['monitor_pass']})
 if rows:
  with (args.out/'grid_results.csv').open('w',newline='') as f:w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
 print(json.dumps(rows,indent=2))
if __name__=='__main__':main()
