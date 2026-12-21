#!/usr/bin/env python3
"""Generate connected cold S2->S3 axisymmetric subregions, OpenFOAM v1912.
Default uses frozen inner/outer wall polylines and ends at the plenum.
An optional failed-model trial retains a downstream DarcyForchheimer source;
it does not implement normal-port CdA under swirl. Individual holes, vanes,
rotor blades, fuel pipes and reacting flow are NOT explicitly resolved.
"""
import argparse,hashlib,json,math,pathlib
BASE=pathlib.Path(__file__).resolve().parent
PT=TT=CT=POUT=CP=R=MU=PRANDTL=SWIRL_AMPLITUDE=PT_AMPLITUDE=INLET_K=INLET_OMEGA=None
POROUS=False;SHARED=None

def hdr(obj,cls='dictionary'):
 return f'FoamFile\n{{ version 2.0; format ascii; class {cls}; object {obj}; }}\n'
def wr(p,s):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s)
def vec(a):return '('+' '.join(f'{x:.13g}' for x in a)+')'
def field_list(a,typ='scalar'):return f'nonuniform List<{typ}>\n{len(a)}\n(\n'+'\n'.join(vec(x) if typ=='vector' else f'{x:.13g}' for x in a)+'\n)'

def create(out,name,cfg,npath,nr):
 d=out/name/f'{npath}x{nr}'
 stations=[[[float(x),float(r)] for x,r in pair] for pair in cfg['fluid_stations_xr_m']]
 # Add collinear vertices to pair shared CAD walls without changing surfaces.
 if name=='performance_candidate':
  inn=cfg['inner_wall_xr_m'];outer=cfg['outer_wall_xr_m'];stations=[[a,b] for a,b in zip(inn[:14],outer[:14])]
  stations.extend([[a,[a[0],.124]] for a in inn[14:]])
 elif name=='minimal_change':
  inn=cfg['inner_wall_xr_m'];stations=[[inn[0],[.134,.070]],[inn[1],[.134,.078]],[inn[2],[.140,.084]],[inn[3],[inn[3][0],.084]],[inn[4],[inn[4][0],.084]],[inn[5],[inn[5][0],.084]]]
 # Homogenized cold-port resistance after physical plenum end. It is a source
 # extension in the same annulus, not a claim that the actual dome is open.
 end=stations[-1];Lpor=.020
 if POROUS:stations.append([[end[0][0]+Lpor,end[0][1]],[end[1][0]+Lpor,end[1][1]]])
 lengths=[math.hypot((b[0][0]+b[1][0]-a[0][0]-a[1][0])/2,(b[0][1]+b[1][1]-a[0][1]-a[1][1])/2) for a,b in zip(stations,stations[1:])]
 if name=='performance_candidate' and not POROUS:
  base=[20]+[2]*12+[10,36,10];counts=[max(2,round(x*npath/100)) for x in base]
 else:counts=[max(2,round(npath*l/sum(lengths))) for l in lengths]
 # Exact total count, retaining fixed segment topology across all grids.
 while sum(counts)<npath:counts[max(range(len(counts)),key=lambda i:lengths[i]/counts[i])]+=1
 while sum(counts)>npath:counts[max((i for i in range(len(counts)) if counts[i]>2),key=lambda i:counts[i]/lengths[i])]-=1
 theta=math.radians(2.5);co=math.cos(theta);si=math.sin(theta)
 points=[]
 for sign in [-1,1]:
  for inner,outer in stations:
   for x,r in [inner,outer]:points.append((x,r*co,sign*r*si))
 nvert2=2*len(stations)
 blocks=[];innerfaces=[];outerfaces=[];low=[];high=[]
 for i,n in enumerate(counts):
  a=2*i;b=a+2
  vs=[a,b,b+1,a+1,a+nvert2,b+nvert2,b+1+nvert2,a+1+nvert2]
  zone=' coldRestriction' if POROUS and i==len(counts)-1 else ''
  blocks.append(f'hex ({" ".join(map(str,vs))}){zone} ({n} {nr} 1) simpleGrading (1 1 1)')
  innerfaces.append((vs[0],vs[4],vs[5],vs[1]));outerfaces.append((vs[3],vs[2],vs[6],vs[7]));low.append(tuple(vs[:4][::-1]));high.append(tuple(vs[4:]))
 inlet=(0,1,nvert2+1,nvert2);a=2*(len(stations)-1);outlet=(a,a+nvert2,a+1+nvert2,a+1)
 faces=lambda fs:' '.join('('+' '.join(map(str,f))+')' for f in fs)
 mesh=hdr('blockMeshDict')+'convertToMeters 1;\nvertices (\n'+'\n'.join(vec(p) for p in points)+'\n);\nblocks (\n'+'\n'.join(blocks)+f'''\n);
edges ();
boundary
(
 inlet {{ type patch; faces ({faces([inlet])}); }}
 outlet {{ type patch; faces ({faces([outlet])}); }}
 innerWall {{ type wall; faces ({faces(innerfaces)}); }}
 outerWall {{ type wall; faces ({faces(outerfaces)}); }}
 wedgeLow {{ type wedge; faces ({faces(low)}); }}
 wedgeHigh {{ type wedge; faces ({faces(high)}); }}
);
mergePatchPairs ();
'''
 wr(d/'system/blockMeshDict',mesh)
 wr(d/'system/controlDict',hdr('controlDict')+'''application rhoSimpleFoam;
startFrom startTime;
startTime 0;
stopAt endTime;
endTime 6000;
deltaT 1;
writeControl timeStep;
writeInterval 500;
purgeWrite 0;
writeFormat ascii;
writePrecision 12;
writeCompression off;
runTimeModifiable true;
''')
 wr(d/'system/fvSchemes',hdr('fvSchemes')+'''ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; }
divSchemes
{
 default none;
 div(phi,U) bounded Gauss upwind;
 div(phi,h) bounded Gauss upwind;
 div(phi,K) bounded Gauss upwind;
 div(phi,k) bounded Gauss upwind;
 div(phi,omega) bounded Gauss upwind;
 div(phid,p) Gauss upwind;
 div(((rho*nuEff)*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes { default corrected; }
wallDist { method meshWave; }
''')
 wr(d/'system/fvSolution',hdr('fvSolution')+'''solvers
{
 p { solver PCG; preconditioner DIC; tolerance 1e-8; relTol 0.01; }
 "(U|h|k|omega)" { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-9; relTol 0.02; }
}
SIMPLE { nNonOrthogonalCorrectors 1; consistent yes; transonic no; pMinFactor .5; pMaxFactor 2; }
relaxationFactors { fields { p .15; rho .15; } equations { U .3; h .3; k .3; omega .3; } }
''')
 wr(d/'constant/thermophysicalProperties',hdr('thermophysicalProperties')+f'''thermoType
{{ type hePsiThermo; mixture pureMixture; transport const; thermo hConst; equationOfState perfectGas; specie specie; energy sensibleEnthalpy; }}
mixture
{{
 specie {{ molWeight {8314.46261815324/R:.14g}; }}
 thermodynamics {{ Cp {CP}; Hf 0; }}
 transport {{ mu {MU:.13g}; Pr {PRANDTL:.13g}; }}
}}
''')
 wr(d/'constant/turbulenceProperties',hdr('turbulenceProperties')+'''simulationType RAS;
RAS { RASModel kOmegaSST; turbulence on; printCoeffs on; }
''')
 area=math.pi*(end[1][1]**2-end[0][1]**2)
 cda=.001775 if name=='baseline' else .001415845
 # DarcyForchheimer f gives dP=.5rho f L |U| U. Axial only: homogeneous
 # parallel cold ports are represented by an axial pressure loss, not swirl drag.
 fcoef=(area/cda)**2/Lpor
 if POROUS:wr(d/'constant/fvOptions',hdr('fvOptions')+f'''coldPorts
{{
 type explicitPorositySource;
 active yes;
 explicitPorositySourceCoeffs
 {{
  selectionMode cellZone;
  cellZone coldRestriction;
  type DarcyForchheimer;
  DarcyForchheimerCoeffs
  {{
   d (0 0 0);
   f ({fcoef:.13g} 0 0);
   coordinateSystem {{ type cartesian; origin (0 0 0); coordinateRotation {{ type axesRotation; e1 (1 0 0); e2 (0 1 0); }} }}
  }}
 }}
}}
''')
 common='wedgeLow { type wedge; }\nwedgeHigh { type wedge; }\n'
 pt=[PT*(1-PT_AMPLITUDE*math.cos(2*math.pi*(i+.5)/nr)) for i in range(nr)]
 ct=[CT*(1-SWIRL_AMPLITUDE*math.cos(2*math.pi*(i+.5)/nr)) for i in range(nr)]
 wr(d/'0/p',hdr('p','volScalarField')+f'''dimensions [1 -1 -2 0 0 0 0];
internalField uniform 185000;
boundaryField
{{
 inlet {{ type totalPressure; p0 {field_list(pt)}; gamma {CP/(CP-R):.13g}; psi thermo:psi; value uniform 165000; }}
 outlet {{ type fixedMean; meanValue {POUT}; value uniform {POUT}; }}
 innerWall {{ type zeroGradient; }}
 outerWall {{ type zeroGradient; }}
 {common}
}}
''')
 wr(d/'0/T',hdr('T','volScalarField')+f'''dimensions [0 0 0 1 0 0 0];
internalField uniform 380;
boundaryField
{{
 inlet {{ type totalTemperature; T0 uniform {TT}; gamma {CP/(CP-R):.13g}; value uniform 357; }}
 outlet {{ type inletOutlet; inletValue uniform 380; value uniform 380; }}
 innerWall {{ type zeroGradient; }}
 outerWall {{ type zeroGradient; }}
 {common}
}}
''')
 wr(d/'0/U',hdr('U','volVectorField')+f'''dimensions [0 1 -1 0 0 0 0];
internalField uniform (25 25 200);
boundaryField
{{
 inlet {{ type pressureInletOutletVelocity; tangentialVelocity {field_list([(0,0,x) for x in ct],'vector')}; value uniform (0 40 {CT}); }}
 outlet {{ type pressureInletOutletVelocity; value uniform (20 0 200); }}
 innerWall {{ type noSlip; }}
 outerWall {{ type noSlip; }}
 {common}
}}
''')
 for namefield,dim,val,walltype,wallval in [('k','[0 2 -2 0 0 0 0]',INLET_K,'kqRWallFunction',INLET_K),('omega','[0 0 -1 0 0 0 0]',INLET_OMEGA,'omegaWallFunction',INLET_OMEGA),('nut','[0 2 -1 0 0 0 0]',0,'nutkWallFunction',0),('alphat','[1 -1 -1 0 0 0 0]',0,'compressible::alphatWallFunction',0)]:
  if namefield in ['k','omega']:
   inlet=f'type fixedValue; value uniform {val};';outbc=f'type inletOutlet; inletValue uniform {val}; value uniform {val};'
  else:inlet=f'type calculated; value uniform {val};';outbc=inlet
  wr(d/'0'/namefield,hdr(namefield,'volScalarField')+f'''dimensions {dim};
internalField uniform {val};
boundaryField
{{
 inlet {{ {inlet} }}
 outlet {{ {outbc} }}
 innerWall {{ type {walltype}; value uniform {wallval}; }}
 outerWall {{ type {walltype}; value uniform {wallval}; }}
 {common}
}}
''')
 meta={'variant':name,'scope':'stationary axisymmetric physical S2->S3 subregion, no resolved rotor/combustion/vane/fuelpipe; D restriction connected by reduced-order network only' if not POROUS else 'FAILED MODELING TRIAL: axial DarcyForchheimer source uses fullspeed times Ux and is not a normalport CdA law','physical_profile':'same straight-segment meridional wall polylines as shared CAD, with collinear station splits','physical_plenum_end_x_m':end[0][0],'porous_extension_length_m':Lpor if POROUS else 0.,'porous_CdA_m2':cda if POROUS else None,'porous_axial_f_per_m':fcoef if POROUS else None,'inlet_Pt_mean_Pa':PT,'inlet_Tt_K':TT,'inlet_swirl_mean_m_s':CT,'inlet_swirl_amplitude_fraction':SWIRL_AMPLITUDE,'inlet_Pt_amplitude_fraction':PT_AMPLITUDE,'inlet_profile':'cosine across impeller axial outlet height, conditional nonuniformity (not measured jet/wake)','outlet_static_Pa':POUT,'massflow_prescribed':False,'walls':'noSlip adiabatic SST kOmega wall functions','wedge_angle_deg':5,'full_annulus_scale':2*math.pi/math.sin(math.radians(5)),'npath':npath,'nr':nr,'cells':npath*nr,'segment_counts':counts,'stations_xr_m':stations,'CP_J_kgK':CP,'R_J_kgK':R,'mu_Pa_s':MU,'parameter_source_path':str(SHARED),'parameter_source_sha256':hashlib.sha256(SHARED.read_bytes()).hexdigest() if SHARED else None}
 meta['mu_Pa_s']=MU;meta['Prandtl_number']=PRANDTL;meta['inlet_swirl_amplitude_fraction']=SWIRL_AMPLITUDE;meta['inlet_Pt_amplitude_fraction']=PT_AMPLITUDE;meta['inlet_turbulent_k_m2_s2']=INLET_K;meta['inlet_turbulent_omega_s_inv']=INLET_OMEGA;meta['inlet_tangential_COV_continuum']=SWIRL_AMPLITUDE/math.sqrt(2);meta['physical_boundary_source']='shared system.cold_CFD_common_comparison and system.properties.cfd_air_viscosity';meta['nonuniformity_mapping_note']='Shared legacy inlet_velocity_COV was a 20 percent nonuniformity amplitude choice for this cosine CFD BC. Actual tangential RMS COV is amplitude/sqrt(2); ROM mixing COV=.20 is a separate uncalibrated assumption.'
 wr(d/'case_metadata.json',json.dumps(meta,indent=2)+'\n')
 return d

def main():
 global PT,TT,CT,POUT,POROUS,SHARED,CP,R,MU,PRANDTL,SWIRL_AMPLITUDE,PT_AMPLITUDE,INLET_K,INLET_OMEGA
 p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,default=BASE/'cfd'/'cases');p.add_argument('--variant',action='append');p.add_argument('--level',action='append',help='npathxnr');p.add_argument('--shared',type=pathlib.Path,default=BASE.parent/'shared'/'parameters.json');p.add_argument('--porous-failed-trial',action='store_true');args=p.parse_args();POROUS=args.porous_failed_trial;SHARED=args.shared
 shared=json.loads(SHARED.read_text());bc=shared['system']['cold_CFD_common_comparison'];PT,TT,CT,POUT=bc['Pt2_Pa'],bc['Tt2_K'],bc['Ctheta2_m_s'],bc['outlet_static_pressure_Pa'];CP=shared['system']['properties']['cp_air_J_kg_K'];R=shared['system']['properties']['R_J_kg_K'];MU=shared['system']['properties']['cfd_air_viscosity']['mu_Pa_s'];PRANDTL=shared['system']['properties']['cfd_air_viscosity']['Prandtl_number'];SWIRL_AMPLITUDE=bc['inlet_swirl_amplitude_fraction'];PT_AMPLITUDE=bc['inlet_total_pressure_amplitude_fraction'];INLET_K=bc['inlet_turbulent_k_m2_s2'];INLET_OMEGA=bc['inlet_turbulent_omega_s_inv'];cfg={'variants':{n:v['diffuser'] for n,v in shared['variants'].items()}}
 for name in args.variant or ['baseline','minimal_change','performance_candidate']:
  for lev in args.level or ['100x10','150x15','225x22']:
   nx,nr=map(int,lev.split('x'));print(create(args.out,name,cfg['variants'][name],nx,nr))

if __name__=='__main__':main()
