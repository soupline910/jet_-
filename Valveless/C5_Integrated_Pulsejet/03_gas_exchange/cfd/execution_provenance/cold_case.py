#!/usr/bin/env python3
"""Bounded cold axisymmetric pulse test. No combustion, reed motion, or U curvature."""
from pathlib import Path
import argparse, json, math, hashlib
import numpy as np
FHEAD=lambda cls,obj:f"FoamFile\n{{ version 2.0; format ascii; class {cls}; object {obj}; }}\n"
def put(p,t): p.parent.mkdir(parents=True,exist_ok=True);p.write_text(t)
def field(p,name,dim,internal,bc,cls='volScalarField'):
 put(p/name,FHEAD(cls,name)+f"dimensions {dim};\ninternalField {internal};\nboundaryField\n{{\n{bc}\n}}\n")
def build_mesh(S,dx,nr,step=False):
 angle=math.radians(2.5);vertices=[];cache={};blocks=[];faces={k:[] for k in ['inlet','outlet','wall','wedgeLow','wedgeHigh','axis']}
 def v(x,r,sgn):
  p=(x,r*math.cos(angle),sgn*r*math.sin(angle));key=tuple(round(z,14)for z in p)
  if key not in cache:cache[key]=len(vertices);vertices.append(p)
  return cache[key]
 def quadblock(x0,x1,a0,a1,b0,b1,nrad,left=None,right=None,bottom=False,top=False):
  # a,b are inner/outer radii at upstream/downstream stations.
  lo=[v(x0,a0,-1),v(x1,a1,-1),v(x1,b1,-1),v(x0,b0,-1)];hi=[v(x0,a0,1),v(x1,a1,1),v(x1,b1,1),v(x0,b0,1)]
  base_nx=max(4,int(round((x1-x0)/.01/4))*4);nx=int(round(base_nx*(.01/dx)));vs=lo+hi
  blocks.append("hex ("+' '.join(map(str,vs))+f") ({nx} {nrad} 1) simpleGrading (1 1 1)")
  faces['wedgeLow'].append(tuple(lo[::-1]));faces['wedgeHigh'].append(tuple(hi))
  if bottom:faces['axis'].append((vs[0],vs[4],vs[5],vs[1]))
  if top:faces['wall'].append((vs[3],vs[2],vs[6],vs[7]))
  if left:faces[left].append((vs[0],vs[3],vs[7],vs[4]))
  if right:faces[right].append((vs[1],vs[5],vs[6],vs[2]))
 if step:
  # Fixed-open 110 mm D82 sleeve; annular sudden expansion at s=.11 m.
  inletR=S[0][1];chamberR=max(r for x,r in S);alpha=inletR/chamberR
  j=next(i for i in range(1,len(S))if S[i][0]==S[i-1][0]and S[i][1]>S[i-1][1])
  for i,((x0,r0),(x1,r1)) in enumerate(zip(S[:j-1],S[1:j])):
   quadblock(x0,x1,0,0,r0,r1,nr,left='inlet'if i==0 else None,bottom=True,top=True)
  rest=S[j:];nouter=int(round(nr/2))
  for i,((x0,r0),(x1,r1)) in enumerate(zip(rest[:-1],rest[1:])):
   quadblock(x0,x1,0,0,alpha*r0,alpha*r1,nr,right='outlet'if i==len(rest)-2 else None,bottom=True)
   quadblock(x0,x1,alpha*r0,alpha*r1,r0,r1,nouter,left='wall'if i==0 else None,right='outlet'if i==len(rest)-2 else None,top=True)
 else:
  for i,((x0,r0),(x1,r1))in enumerate(zip(S[:-1],S[1:])):
   quadblock(x0,x1,0,0,r0,r1,nr,left='inlet'if i==0 else None,right='outlet'if i==len(S)-2 else None,bottom=True,top=True)
 txt=FHEAD('dictionary','blockMeshDict')+"convertToMeters 1;\nvertices (\n"+'\n'.join('(%s)'%' '.join(f'{v:.15g}'for v in p)for p in vertices)+"\n);\nblocks (\n"+'\n'.join(blocks)+"\n);\nedges ();\nboundary\n(\n"
 for k,fs in faces.items():
  typ='wedge'if k.startswith('wedge')else'wall'if k=='wall'else'empty'if k=='axis'else'patch'
  txt+=f"{k} {{ type {typ}; faces ("+' '.join('(%s)'%' '.join(map(str,f))for f in fs)+"); }\n"
 return txt+");\nmergePatchPairs ();\n"


def load_parameters(path):
 raw=json.loads(Path(path).read_text())
 if 'cold_cfd' not in raw:return raw
 c=raw['cold_cfd'];kind=raw['engine_kind']
 assert c['wedge_angle_deg']==5 and c['wall_velocity']=='slip' and c['wall_heat']=='adiabatic'
 assert c['mouth_p']=='fixed_ambient' and c['mouth_U']=='pressureInletOutletVelocity' and c['mouth_T']=='inletOutlet_ambient'
 assert c['initial_pulse']['support']=='all_cells' and c['radiation_end_correction_m']==0
 e={'pressure_Pa':c['ambient_static_p_Pa'],'temperature_K':c['ambient_static_T_K'],'R_J_kgK':c['R_J_kgK'],'gamma':c['gamma'],'mu_Pas':c['mu_Pa_s'],'Pr':c['Pr']}
 d={'stations_m':c['stations_m'],'chamber_center_m':c['chamber_center_m'],'annular_inlet_step':kind=='valved'}
 return {'environment':e,'pulse':c['initial_pulse'],'engines':{kind:d},'shared_source':{'path':str(Path(path).resolve()),'sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),'frozen_cold_cfd':c}}
def generate(params,engine,case,dx,nr,dt,end):
 d=params['engines'][engine];e=params['environment'];S=d['stations_m'];theta=math.radians(5);a=theta/2
 case=Path(case);(case/'system').mkdir(parents=True,exist_ok=True)
 put(case/'system/blockMeshDict',build_mesh(S,dx,nr,d.get('annular_inlet_step',False)))
 p0=e['pressure_Pa'];T0=e['temperature_K'];R=e['R_J_kgK'];g=e['gamma'];cp=g*R/(g-1)
 put(case/'constant/thermophysicalProperties',FHEAD('dictionary','thermophysicalProperties')+f"""thermoType
{{ type hePsiThermo; mixture pureMixture; transport const; thermo hConst; equationOfState perfectGas; specie specie; energy sensibleEnthalpy; }}
mixture {{
 specie {{ molWeight {8314.4700665/R:.15g}; }}
 thermodynamics {{ Cp {cp:.15g}; Hf 0; }}
 transport {{ mu {e['mu_Pas']:.15g}; Pr {e['Pr']:.15g}; }}
}}
""")
 put(case/'constant/turbulenceProperties',FHEAD('dictionary','turbulenceProperties')+"simulationType laminar;\n")
 wedge="wedgeLow {type wedge;}\nwedgeHigh {type wedge;}\naxis {type empty;}"
 field(case/'0','p','[1 -1 -2 0 0 0 0]',f"uniform {p0}",f"inlet {{type fixedValue;value uniform {p0};}}\noutlet {{type fixedValue;value uniform {p0};}}\nwall {{type zeroGradient;}}\n"+wedge)
 field(case/'0','T','[0 0 0 1 0 0 0]',f"uniform {T0}",f"inlet {{type inletOutlet;inletValue uniform {T0};value uniform {T0};}}\noutlet {{type inletOutlet;inletValue uniform {T0};value uniform {T0};}}\nwall {{type zeroGradient;}}\n"+wedge)
 field(case/'0','U','[0 1 -1 0 0 0 0]',"uniform (0 0 0)","inlet {type pressureInletOutletVelocity;value uniform (0 0 0);}\noutlet {type pressureInletOutletVelocity;value uniform (0 0 0);}\nwall {type slip;}\n"+wedge,'volVectorField')
 put(case/'system/fvSchemes',FHEAD('dictionary','fvSchemes')+"""ddtSchemes { default backward; }
gradSchemes { default Gauss linear; }
divSchemes {
 default none;
 div(phi,U) Gauss linear;
 div(phi,h) Gauss linear;
 div(phi,K) Gauss linear;
 div(phid,p) Gauss linear;
 div(((rho*nuEff)*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes { default corrected; }
""")
 put(case/'system/fvSolution',FHEAD('dictionary','fvSolution')+"""solvers {
 "(rho|rhoFinal)" {solver diagonal;}
 p {solver PCG;preconditioner DIC;tolerance 1e-10;relTol 0;}
 pFinal {solver PCG;preconditioner DIC;tolerance 1e-10;relTol 0;}
 "(U|h|UFinal|hFinal)" {solver smoothSolver;smoother symGaussSeidel;tolerance 1e-11;relTol 0;}
}
PIMPLE {nOuterCorrectors 4;nCorrectors 2;nNonOrthogonalCorrectors 1;momentumPredictor yes;transonic no;}
""")
 probes=[(d['chamber_center_m'],0.00001,0),(S[0][0]+0.01,S[0][1]*.5,0),(S[-1][0]-.01,S[-1][1]*.5,0)]
 put(case/'system/controlDict',FHEAD('dictionary','controlDict')+f"""application rhoPimpleFoam;
startFrom startTime;startTime 0;stopAt endTime;endTime {end:.12g};deltaT {dt:.12g};
writeControl runTime;writeInterval 0.00005;purgeWrite 0;
writeFormat ascii;writePrecision 12;writeCompression off;timePrecision 12;
runTimeModifiable false;adjustTimeStep no;
""")
 manifest={'engine':engine,'case_physical':d,'environment':e,'pulse':params['pulse'],'dx_target_m':dx,'nr':nr,'dt_s':dt,'end_s':end,'wedge_degrees':5,'full_circle_factor':2*math.pi/math.sin(theta),'wall':'slip adiabatic','boundary':'ambient static p; pressureInletOutletVelocity; ambient inflow static T','model':'stationary laminar perfect gas; no heat addition/reeds/U curvature/radiation'}
 manifest['shared_source']=params.get('shared_source',{});manifest['OpenFOAM_v1912_universal_RR_J_kmolK']=8314.4700665;manifest['molWeight_kg_kmol']=8314.4700665/R;manifest['numerics']={'PIMPLE_outer_correctors':4,'pressure_correctors':2,'nonorthogonal_correctors':1,'time_scheme':'backward','convective_scheme':'Gauss linear','functionObjects':'disabled_known_sha1_runtime_failure'};manifest['generator_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest();put(case/'case_manifest.json',json.dumps(manifest,indent=2)+'\n')
def initialize(params,engine,case):
 case=Path(case);d=params['engines'][engine];e=params['environment']
 import re
 from foam_ascii import mesh
 C=mesh(case)['C']
 pulse=params['pulse'];pp=pulse['amplitude_Pa']*np.exp(-.5*((C[:,0]-d['chamber_center_m'])/pulse['sigma_m'])**2)
 p=e['pressure_Pa']+pp;T=e['temperature_K']*(p/e['pressure_Pa'])**((e['gamma']-1)/e['gamma'])
 for name,val in [('p',p),('T',T)]:
  t=(case/'0'/name).read_text();start=t.index('internalField');end=t.index(';',start)+1
  internal='internalField nonuniform List<scalar>\n%d\n(\n'%len(val)+'\n'.join(f'{x:.14g}' for x in val)+'\n);'
  put(case/'0'/name,t[:start]+internal+t[end:])
 put(case/'initial_profile.json',json.dumps({'count':len(p),'p_min':float(p.min()),'p_max':float(p.max()),'T_min':float(T.min()),'T_max':float(T.max()),'isentropic':True},indent=2)+'\n')
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('mode',choices=['generate','initialize']);a.add_argument('--parameters',required=True);a.add_argument('--engine',required=True);a.add_argument('--case',required=True);a.add_argument('--dx',type=float,default=.01);a.add_argument('--nr',type=int,default=8);a.add_argument('--dt',type=float,default=2e-6);a.add_argument('--end',type=float,default=.02);o=a.parse_args();p=load_parameters(o.parameters)
 if o.mode=='generate':generate(p,o.engine,o.case,o.dx,o.nr,o.dt,o.end)
 else:initialize(p,o.engine,o.case)

