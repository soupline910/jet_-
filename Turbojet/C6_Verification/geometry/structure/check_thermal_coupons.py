#!/usr/bin/env python3
"""Independent .dat parser / analytic field check. Does not import deck writer."""
import hashlib
import json
from pathlib import Path
import re
import argparse

BASE=Path(__file__).resolve().parent
FLOAT=r'[-+]?(?:\d+\.\d*|\d*\.\d+|\d+)(?:[EeDd][-+]?\d+)?'


def table(path):
    result={'temperature':[],'displacement':[],'stress':[],'heat_flux':[]};mode=None
    result['rounding_bounds']={k:[] for k in result}
    for line in path.read_text(errors='replace').splitlines():
        lower=line.lower()
        if 'temperatures' in lower:mode='temperature';continue
        if 'displacements' in lower:mode='displacement';continue
        if 'stresses' in lower:mode='stress';continue
        if 'heat flux' in lower or 'heatflux' in lower:mode='heat_flux';continue
        if not line.strip():continue
        values=re.findall(FLOAT,line)
        if mode and re.match(r'^\s*\d+\s',line):
            try:
                result[mode].append([float(x.replace('D','E').replace('d','e')) for x in values])
                bounds=[]
                for token in values[(1 if mode in ['temperature','displacement'] else 2):]:
                    # Scientific %E uses a nonzero normalized mantissa for
                    # every representable nonzero value. Its printed zero
                    # carries no 0.5e-6 absolute rounding interval at exponent0.
                    if float(token.replace('D','E').replace('d','e'))==0.0:
                        bounds.append(0.0);continue
                    mantissa,_,exponent=token.upper().replace('D','E').partition('E')
                    decimals=len(mantissa.split('.')[1]) if '.' in mantissa else 0
                    bounds.append(.5*10**((int(exponent) if exponent else 0)-decimals))
                result['rounding_bounds'][mode].append(bounds)
            except ValueError:pass
    return result


ap=argparse.ArgumentParser();ap.add_argument('--attempt');ap.add_argument('--manifest',type=Path,default=BASE/'coupon_manifest.json');args=ap.parse_args()
manifest=json.loads(args.manifest.read_text());p=manifest['parameters'];g=manifest['predeclared_gates'];cases=[]
for case in manifest['cases']:
    folder=(BASE/'coupon_attempts'/args.attempt/case['id']) if args.attempt else Path(case['directory']);execution_path=folder/'execution.json'
    if not execution_path.exists():
        cases.append({'id':case['id'],'execution':'NOT_RUN_RESOURCE','numerical':'NOT_ASSESSED','reason':'Native job not admitted/executed yet'});continue
    execution=json.loads(execution_path.read_text());meta=json.loads((folder/'mesh_contract.json').read_text());dat=folder/'model.dat'
    if execution['exit_code']!=0 or not dat.exists():
        cases.append({'id':case['id'],'execution':execution['execution'],'numerical':'NOT_ASSESSED','reason':'Native parser/solution did not complete; inspect log'});continue
    data=table(dat);coordinates={r[0]:r[1:] for r in meta['nodes']};checks={}
    if case['kind']=='conduction':
        errors=[abs(row[1]-(300+100*coordinates[int(row[0])][0]/.1)) for row in data['temperature'] if len(row)==2]
        flux=[row[-3:] for row in data['heat_flux'] if len(row)>=5]
        checks={'temperature_rows':len(errors),'expected_temperature_rows':len(coordinates),
            'maximum_temperature_absolute_error_K':max(errors,default=None),
            'heat_flux_integration_point_rows':len(flux),'expected_heat_flux_integration_point_rows':len(meta['elements'])*8,
            'maximum_heat_flux_relative_error':max((max(abs(v[0]+30000),abs(v[1]),abs(v[2]))/30000 for v in flux),default=None)}
        nt_rounding=max((x for row in data['rounding_bounds']['temperature'] for x in row),default=0.)
        flux_rounding=max((x for row in data['rounding_bounds']['heat_flux'] for x in row),default=0.)
        checks['temperature_max_print_rounding_bound_K']=nt_rounding
        checks['temperature_error_plus_print_rounding_K']=(checks['maximum_temperature_absolute_error_K'] or 0)+nt_rounding
        checks['heat_flux_max_print_rounding_bound_W_m2']=flux_rounding
        checks['heat_flux_error_plus_print_rounding_relative']=(checks['maximum_heat_flux_relative_error'] or 0)+flux_rounding/30000
        passed=(len(errors)==len(coordinates) and len(flux)==len(meta['elements'])*8
            and checks['temperature_error_plus_print_rounding_K']<=g['temperature_max_absolute_K']
            and checks['heat_flux_error_plus_print_rounding_relative']<=g['heat_flux_max_relative'])
    else:
        error=[]
        for row in data['displacement']:
            if len(row)!=4:continue
            expected=[1.2e-5*100*x for x in coordinates[int(row[0])]]
            error.append(max(abs(row[k+1]-expected[k]) for k in range(3)))
        stress=[row[-6:] for row in data['stress'] if len(row)>=8]
        checks={'displacement_rows':len(error),'expected_displacement_rows':len(coordinates),
            'maximum_displacement_absolute_error_m':max(error,default=None),
            'maximum_displacement_error_over_analytic_end_displacement':max(error,default=float('inf'))/.00012,
            'stress_integration_point_rows':len(stress),'expected_stress_integration_point_rows':len(meta['elements'])*8,
            'maximum_stress_absolute_Pa':max((abs(x) for row in stress for x in row),default=None),
            'maximum_stress_over_E_alpha_DT':max((abs(x) for row in stress for x in row),default=float('inf'))/240000000}
        u_rounding=max((x for row in data['rounding_bounds']['displacement'] for x in row),default=0.)
        stress_rounding=max((x for row in data['rounding_bounds']['stress'] for x in row),default=0.)
        checks['displacement_max_print_rounding_bound_m']=u_rounding
        checks['displacement_error_plus_print_rounding_over_end_displacement']=(max(error,default=float('inf'))+u_rounding)/.00012
        checks['stress_max_print_rounding_bound_Pa']=stress_rounding
        checks['stress_error_plus_print_rounding_over_E_alpha_DT']=(checks['maximum_stress_absolute_Pa']+stress_rounding)/240000000
        passed=(len(error)==len(coordinates) and len(stress)==len(meta['elements'])*8
            and checks['displacement_error_plus_print_rounding_over_end_displacement']<=g['displacement_max_relative_nonzero_reference']
            and checks['stress_error_plus_print_rounding_over_E_alpha_DT']<=g['stress_max_over_E_alpha_DT'])
    cases.append({'id':case['id'],'execution':'COMPLETED','numerical':'PASS' if passed else 'FAIL',
        'model_applicability':'APPLICABLE','experimental_validation':'NOT_APPLICABLE','checks':checks,
        'raw_dat_sha256':hashlib.sha256(dat.read_bytes()).hexdigest(),'deck_sha256':meta['deck_sha256'],
        'positive_analytic_element_jacobian':meta['minimum_analytic_Jacobian_m3']>0})
report={'schema':'C6_independent_thermal_coupon_readback_v1','execution':'COMPLETED' if all(c['execution']=='COMPLETED' for c in cases) else ('FAILED' if any(c['execution']=='FAILED' for c in cases) else 'NOT_RUN_RESOURCE'),
    'numerical':'PASS' if all(c['numerical']=='PASS' for c in cases) else ('FAIL' if any(c['numerical']=='FAIL' for c in cases) else 'NOT_ASSESSED'),
    'model_applicability':'APPLICABLE','experimental_validation':'NOT_APPLICABLE','cases':cases,
    'checker_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'scope':'Native scalar conduction and compatible stress-free thermal expansion of synthetic C3D8 coupon only. All gates include a conservative half-last-digit .dat print rounding bound; tiny arithmetic differences are not asserted solver accuracy. Exact linear fields: no GCI/observed-order claim, no actual-engine validation, no nonlinear contact/beam/FSI support claim.',
    'not_assessed':['native element Jacobian printout','actual engine material/loads/supports','temperature-dependent material','beam/modal/contact','fluid-solid mapping']}
result_base=BASE/'coupon_attempts'/args.attempt if args.attempt else BASE
result_base.mkdir(parents=True,exist_ok=True)
(result_base/'independent_coupon_results.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'execution':report['execution'],'numerical':report['numerical'],'cases':[(c['id'],c['numerical']) for c in cases]}))
