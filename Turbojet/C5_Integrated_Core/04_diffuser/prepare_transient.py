#!/usr/bin/env python3
"""Bounded final diagnostic: true time, acoustic CFL<.2, no fake steady claim."""
import argparse,json,math,pathlib,re
import numpy as np
from analyze_cfd import mesh,NUM
from generate_cfd_cases import hdr,field_list

def replace_internal(p,arr,vector=False):
 s=p.read_text();s=re.sub(r'internalField\s+uniform\s+[^;]+;',f'internalField {field_list(arr,"vector" if vector else "scalar")};',s,count=1);p.write_text(s)
def prepare(case,endtime=.0002):
 m=mesh(case);meta=json.loads((case/'case_metadata.json').read_text());st=np.array(meta['stations_xr_m']);cp,R=meta['CP_J_kgK'],meta['R_J_kgK'];g=cp/(cp-R);pt,tt,ct=meta['inlet_Pt_mean_Pa'],meta['inlet_Tt_K'],meta['inlet_swirl_mean_m_s'];r2=st[0,:,1].mean();centers=st.mean(axis=1)
 U=[];p=[];T=[];k=[];omega=[]
 for cc in m['C']:
  xr=np.array([cc[0],np.linalg.norm(cc[1:])]);best=None
  for i,(a,b) in enumerate(zip(centers,centers[1:])):
   delta=b-a;t=np.clip(np.dot(xr-a,delta)/np.dot(delta,delta),0,1);dist=np.linalg.norm(xr-(a+t*delta))
   if best is None or dist<best[0]:best=dist,i,t,delta/np.linalg.norm(delta)
  _,i,t,tan=best;pair=st[i]*(1-t)+st[i+1]*t;off=xr-pair[0];width=pair[1]-pair[0];s=np.clip(np.dot(off,width)/np.dot(width,width),0,1)
  ctheta=ct*r2/xr[1]*(1-meta['inlet_swirl_amplitude_fraction']*math.cos(2*math.pi*s));area=math.pi*abs(pair[1,1]**2-pair[0,1]**2) if abs(tan[0])>.8 else 2*math.pi*xr[1]*np.linalg.norm(width);area=max(area,2*math.pi*xr[1]*np.linalg.norm(width)*.5)
  um=.20/(1.7*area)*(1.15-.15*math.cos(2*math.pi*s));ur=um*tan[1];ux=um*tan[0];phi=math.atan2(cc[2],cc[1]);u=np.array([ux,ur*math.cos(phi)-ctheta*math.sin(phi),ur*math.sin(phi)+ctheta*math.cos(phi)]);v=np.linalg.norm(u);temp=tt-v*v/(2*cp)
  if temp<100:raise ValueError('nonphysical initial temperature')
  pres=pt*(temp/tt)**(cp/R);kt=1.5*(.05*v)**2;om=math.sqrt(kt)/(.09**.25*.003)
  U.append(u);p.append(pres);T.append(temp);k.append(kt);omega.append(om)
 for name,arr in [('U',U),('p',p),('T',T),('k',k),('omega',omega)]:replace_internal(case/'0'/name,arr,name=='U')
 # Acoustic dt based on minimum owner-cell normal height at every face.
 n=m['Sf']/np.linalg.norm(m['Sf'],axis=1)[:,None];h=np.abs(np.sum((m['C'][m['owner']]-m['Cf'])*n,axis=1));positive=h[h>1e-12];hmin=float(2*positive.min());vmax=float(np.linalg.norm(U,axis=1).max());amax=math.sqrt(g*R*max(T));dt=.15*hmin/(vmax+amax)
 (case/'system/controlDict').write_text(hdr('controlDict')+f'''application rhoPimpleFoam;
startFrom startTime;
startTime 0;
stopAt endTime;
endTime {endtime:.13g};
deltaT {dt:.13g};
writeControl adjustableRunTime;
writeInterval {endtime/100:.13g};
purgeWrite 0;
writeFormat ascii;
writePrecision 12;
writeCompression off;
timePrecision 12;
runTimeModifiable true;
adjustTimeStep no;
''')
 f=case/'system/fvSchemes';f.write_text(f.read_text().replace('default steadyState;','default Euler;'))
 (case/'system/fvSolution').write_text(hdr('fvSolution')+'''solvers
{
 "(rho|rhoFinal)" { solver diagonal; }
 p { solver PCG; preconditioner DIC; tolerance 1e-8; relTol .01; }
 pFinal { solver PCG; preconditioner DIC; tolerance 1e-9; relTol 0; }
 "(U|h|k|omega|UFinal|hFinal|kFinal|omegaFinal)" { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-9; relTol .01; }
}
PIMPLE { nOuterCorrectors 2; nCorrectors 2; nNonOrthogonalCorrectors 1; momentumPredictor yes; transonic no; }
relaxationFactors { equations { "(U|h|k|omega)" .7; } }
''')
 # Frozen outlet means a uniform local static pressure for the final diagnostic.
 f=case/'0/p';f.write_text(re.sub(r'outlet\s*\{[^}]+\}',f'outlet {{ type fixedValue; value uniform {meta["outlet_static_Pa"]}; }}',f.read_text()))
 meta['solver']='rhoPimpleFoam true transient Euler';meta['time_step_s']=dt;meta['end_time_s']=endtime;meta['initialization']='conditional .20kg/s used only for initial guess; Pt/Tt isentropic and r*Ctheta free vortex, not a boundary mass flow';meta['acoustic_Courant_upper_bound_initial']=dt*(vmax+amax)/hmin;meta['outlet_pressure_BC']='uniform fixedValue';meta['short_time_limit']='Not enough residence times unless independently established; stationarity gates apply, no automatic GCI'
 (case/'case_metadata.json').write_text(json.dumps(meta,indent=2)+'\n');print(json.dumps({'case':str(case),'dt_s':dt,'steps':math.ceil(endtime/dt),'min_cell_height_m':hmin,'initial_acoustic_Co':.15}))

if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('case',type=pathlib.Path);a.add_argument('--end-time',type=float,default=.0002);args=a.parse_args();prepare(args.case,args.end_time)
