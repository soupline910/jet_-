#!/usr/bin/env python3
"""Generate actual OpenFOAM axisymmetric compressible duct cases; SI throughout.
No operating point is discovered: boundary total conditions are conditional C2 assumptions.
"""
import pathlib,math,json
BASE=pathlib.Path(__file__).resolve().parent
PT=133245.65774953272;TT=991.9936932195413;PAMB=101325.;CP=1150.;R=287.
X0=.551;X1=.650;RI=(74-23*(551-460)/190)*.001

def hdr(obj,cls='dictionary'):
 return f'FoamFile\n{{ version 2.0; format ascii; class {cls}; object {obj}; }}\n'
def wr(p,s):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s)
def create(name,re,nx,nr):
 d=BASE/'cases'/name/f'{nx}x{nr}';theta=math.radians(2.5);co=math.cos(theta);si=math.sin(theta)
 pts=[(X0,0,0),(X1,0,0),(X1,re*co,-re*si),(X0,RI*co,-RI*si),(X1,re*co,re*si),(X0,RI*co,RI*si)]
 v='\n'.join('('+ ' '.join(f'{x:.13g}' for x in p)+')' for p in pts)
 mesh=hdr('blockMeshDict')+f'''convertToMeters 1;
vertices (\n{v}\n);
blocks (hex (0 1 2 3 0 1 4 5) ({nx} {nr} 1) simpleGrading (1 1 1));
edges ();
boundary
(
 inlet {{ type patch; faces ((0 3 5 0)); }}
 outlet {{ type patch; faces ((1 1 4 2)); }}
 wall {{ type wall; faces ((3 2 4 5)); }}
 wedgeLow {{ type wedge; faces ((0 1 2 3)); }}
 wedgeHigh {{ type wedge; faces ((0 5 4 1)); }}
 axis {{ type empty; faces ((0 0 1 1)); }}
);
mergePatchPairs ();
'''
 wr(d/'system/blockMeshDict',mesh)
 control=hdr('controlDict')+'''application rhoSimpleFoam;
startFrom startTime;
startTime 0;
stopAt endTime;
endTime 2500;
deltaT 1;
writeControl timeStep;
writeInterval 250;
purgeWrite 0;
writeFormat ascii;
writePrecision 11;
writeCompression off;
timeFormat general;
timePrecision 9;
runTimeModifiable true;

'''
 wr(d/'system/controlDict',control)
 wr(d/'system/fvSchemes',hdr('fvSchemes')+'''ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; }
divSchemes
{
 default none;
 div(phi,U) bounded Gauss linearUpwind grad(U);
 div(phi,h) bounded Gauss upwind;
 div(phi,K) bounded Gauss upwind;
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
 p { solver GAMG; tolerance 1e-9; relTol 0.05; smoother GaussSeidel; }
 "(U|h)" { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-10; relTol 0.05; }
}
SIMPLE
{
 nNonOrthogonalCorrectors 1;
 consistent yes;
 transonic no;
 residualControl { p 1e-8; U 1e-8; h 1e-8; }
}
relaxationFactors
{
 fields { p 0.3; rho 0.3; }
 equations { U 0.5; h 0.5; }
}
''')
 wr(d/'constant/thermophysicalProperties',hdr('thermophysicalProperties')+f'''thermoType
{{ type hePsiThermo; mixture pureMixture; transport const; thermo hConst; equationOfState perfectGas; specie specie; energy sensibleEnthalpy; }}
mixture
{{
 specie {{ molWeight {8314.46261815324/R:.14g}; }}
 thermodynamics {{ Cp {CP}; Hf 0; }}
 transport {{ mu 4e-5; Pr 0.7; }}
}}
''')
 wr(d/'constant/turbulenceProperties',hdr('turbulenceProperties')+'simulationType laminar;\n')
 bcommon='wedgeLow { type wedge; }\nwedgeHigh { type wedge; }\naxis { type empty; }\n'
 wr(d/'0/p',hdr('p','volScalarField')+f'''dimensions [1 -1 -2 0 0 0 0];
internalField uniform 118000;
boundaryField
{{
 inlet {{ type totalPressure; p0 uniform {PT}; gamma {CP/(CP-R)}; psi thermo:psi; value uniform 125000; }}
 outlet {{ type fixedValue; value uniform {PAMB}; }}
 wall {{ type zeroGradient; }}
 {bcommon}
}}
''')
 wr(d/'0/T',hdr('T','volScalarField')+f'''dimensions [0 0 0 1 0 0 0];
internalField uniform 970;
boundaryField
{{
 inlet {{ type totalTemperature; T0 uniform {TT}; gamma {CP/(CP-R)}; value uniform 980; }}
 outlet {{ type zeroGradient; }}
 wall {{ type zeroGradient; }}
 {bcommon}
}}
''')
 wr(d/'0/U',hdr('U','volVectorField')+f'''dimensions [0 1 -1 0 0 0 0];
internalField uniform (150 0 0);
boundaryField
{{
 inlet {{ type pressureInletOutletVelocity; value uniform (150 0 0); }}
 outlet {{ type zeroGradient; }}
 wall {{ type slip; }}
 {bcommon}
}}
''')
 meta={'name':name,'x_in_m':X0,'x_out_m':X1,'inlet_radius_m':RI,'outlet_radius_m':re,'wedge_angle_deg':5,'full_annulus_scale':72,'nx':nx,'nr':nr,'cells':nx*nr,'total_pressure_Pa':PT,'total_temperature_K':TT,'outlet_static_pressure_Pa':PAMB,'Cp_J_kgK':CP,'R_J_kgK':R,'gamma':CP/(CP-R),'mu_Pa_s':4e-5,'wall':'slip, adiabatic; not a boundary-layer/friction model','mdot_prescribed':False,'geometry':'C1 actual outer duct, x551..650; central cone x460..550 excluded' if name=='C1_downstream_D102' else 'Hypothetical D33-mm exit comparison; not C1, not a recommended modification'}
 wr(d/'case_metadata.json',json.dumps(meta,indent=2)+'\n')
 return str(d)
if __name__=='__main__':
 cases=[create(name,re,nx,nr) for name,re in [('C1_downstream_D102',.051),('hypothetical_D33',.0165)] for nx,nr in [(20,6),(30,9),(40,12)]]
 print('\n'.join(cases))
