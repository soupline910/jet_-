#!/usr/bin/env python3
"""Prepare synthetic CalculiX conduction/expansion verification, without run.

All dimensions and material constants below belong to an analytic verification
coupon. They do not assign missing hardware material, temperature or supports.
"""
import hashlib
import json
from pathlib import Path
import argparse

BASE=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--variant');args=ap.parse_args()
INPUT_BASE=BASE/'coupon_inputs'/args.variant if args.variant else BASE/'coupons'
L=.1;W=.001;E=2e11;NU=.3;ALPHA=1.2e-5;K=30.;T0=293.15;DT=100.
cases=[]
for n in [4,8,16]:
    def nid(i,j,k):return 4*i+2*k+j+1
    nodes=[(nid(i,j,k),L*i/n,W*j,W*k) for i in range(n+1) for k in range(2) for j in range(2)]
    elements=[(i+1,nid(i,0,0),nid(i+1,0,0),nid(i+1,1,0),nid(i,1,0),nid(i,0,1),nid(i+1,0,1),nid(i+1,1,1),nid(i,1,1)) for i in range(n)]
    sets={'NALL':[p[0] for p in nodes],'LEFT':[p[0] for p in nodes if p[1]==0],
          'RIGHT':[p[0] for p in nodes if p[1]==L],'Y0':[p[0] for p in nodes if p[2]==0],
          'Z0':[p[0] for p in nodes if p[3]==0]}
    common=['*HEADING','C6 synthetic analytic verification only; SI m N Pa K','*NODE']
    common += [','.join([str(p[0])]+[format(x,'.17g') for x in p[1:]]) for p in nodes]
    common += ['*ELEMENT,TYPE=C3D8,ELSET=EALL']+[','.join(map(str,p)) for p in elements]
    for name,ids in sets.items():
        common += [f'*NSET,NSET={name}']+[','.join(map(str,ids[i:i+16])) for i in range(0,len(ids),16)]
    for kind in ['conduction','expansion']:
        out=INPUT_BASE/f'{kind}_n{n}';out.mkdir(parents=True,exist_ok=True)
        if kind=='conduction':
            lines=common+['*MATERIAL,NAME=SYNTHETIC','*CONDUCTIVITY',str(K),'*SOLID SECTION,ELSET=EALL,MATERIAL=SYNTHETIC',
                '*BOUNDARY','LEFT,11,11,300.','RIGHT,11,11,400.','*STEP','*HEAT TRANSFER,STEADY STATE','1.,1.',
                '*NODE PRINT,NSET=NALL','NT','*EL PRINT,ELSET=EALL','HFL','*NODE FILE','NT','*EL FILE','HFL','*END STEP']
        else:
            lines=common+['*MATERIAL,NAME=SYNTHETIC','*ELASTIC',f'{E},{NU}',f'*EXPANSION,ZERO={T0}',str(ALPHA),
                '*SOLID SECTION,ELSET=EALL,MATERIAL=SYNTHETIC','*INITIAL CONDITIONS,TYPE=TEMPERATURE',f'NALL,{T0}',
                '*BOUNDARY','LEFT,1,1,0.','Y0,2,2,0.','Z0,3,3,0.','*STEP','*STATIC','1.,1.','*TEMPERATURE',f'NALL,{T0+DT}',
                '*NODE PRINT,NSET=NALL','U','*EL PRINT,ELSET=EALL','S','*NODE FILE','U','*EL FILE','S','*END STEP']
        deck=out/'model.inp';text='\n'.join(lines)+'\n'
        if deck.exists() and deck.read_text()!=text:raise RuntimeError('Refusing to replace different coupon deck')
        deck.write_text(text)
        metadata={'kind':kind,'n_axial':n,'element_type':'C3D8','nodes':nodes,'elements':elements,
            'minimum_analytic_Jacobian_m3':(L/n*W*W)/8,'deck_sha256':hashlib.sha256(deck.read_bytes()).hexdigest()}
        (out/'mesh_contract.json').write_text(json.dumps(metadata,indent=2)+'\n')
        cases.append({'id':f'C6_{kind}_n{n}','directory':str(out),'deck_sha256':metadata['deck_sha256'],'kind':kind})
manifest={'schema':'C6_analytic_thermal_coupon_v1','declared_before_native_results':True,
    'material':'Synthetic constant isotropic verification values only; no actual engine property assignment',
    'parameters':{'L_m':L,'width_m':W,'E_Pa':E,'nu':NU,'alpha_tangent_and_secant_K_inv':ALPHA,'k_W_mK':K,'stress_free_reference_K':T0,'uniform_expansion_temperature_K':T0+DT},
    'analytic':{'conduction_T_K':'300+100*x/0.1','conduction_qx_W_m2':-K*100/L,'conduction_total_heat_W':K*W*W*100/L,
        'expansion_u_m':'alpha*100*[x,y,z]','expansion_end_u_x_m':ALPHA*DT*L,'expansion_stress_Pa':0},
    'predeclared_gates':{'temperature_max_absolute_K':1e-4,'heat_flux_max_relative':1e-5,'displacement_max_relative_nonzero_reference':1e-5,
        'displacement_reference_m':ALPHA*DT*L,'stress_max_over_E_alpha_DT':1e-6,'stress_reference_Pa':E*ALPHA*DT,
        'native_solver_exit_code':0,'positive_analytic_element_jacobian':True},
    'refinement':'n=4/8/16 axial; exact linear patch-test fields. No observed-order/GCI claim when roundoff/exact representation dominates.',
    'execution':'READY','numerical':'NOT_ASSESSED','model_applicability':'APPLICABLE','experimental_validation':'NOT_APPLICABLE',
    'cases':cases,'native_keyword_status':'Expected CalculiX 2.20 syntax; successful parser/solution readback required before support is claimed',
    'resource_estimate':{'serial_incremental_RAM_bytes':268435456,'output_peak_bytes':10485760,'deadline_s':180},
    'not_assessed':['beam/modal','nonlinear contact','actual engine FE','actual metal temperature','fluid to solid force/work mapping','hot life']}
manifest['input_variant']=args.variant or 'initial'
manifest['syntax_change_scope']='NSET rows contain at most16node IDs; same node coordinates, connectivity, material, BC, equations and thresholds as initial deck'
dest=BASE/('coupon_manifest_'+args.variant+'.json' if args.variant else 'coupon_manifest.json')
dest.write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'prepared':len(cases),'manifest':str(dest)}))
