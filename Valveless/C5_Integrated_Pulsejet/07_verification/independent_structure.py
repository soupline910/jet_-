#!/usr/bin/env python3
"""Independent straight-barrel and thermal support scenario arithmetic."""
from pathlib import Path
import csv,hashlib,json,math

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    folder=ROOT/'04_valve_structure';valved=ROOT.parent.name=='Valved';inp=folder/'inputs'/('tube_structure_model.json' if valved else 'structure_model.json');out=folder/'results'/('structure' if valved else '')
    cfg=json.loads(inp.read_text());summary=json.loads((out/'summary.json').read_text());sections={s['name']:s for s in cfg['sections']};material=cfg['material'];checks=[]
    def check(case,key,saved,calc):
        err=abs(saved-calc);tol=max(1e-9,1e-8*max(abs(saved),abs(calc)));checks.append(dict(case=case,key=key,saved=saved,independent=calc,error=err,tolerance=tol,passed=err<=tol))
    for i,r in enumerate(summary['pressure_rows']):
        s=sections[r['section']];p=r['pressure_amplitude_Pa'];a=s['inner_radius_m'];b=s['outer_radius_m'];L=s['length_m'];area=math.pi*(b-a)*(b+a)
        hoop=p*(b*b+a*a)/((b-a)*(b+a));axial=p*math.pi*a*a/area;vm=math.sqrt(3)*p*b*b/((b-a)*(b+a));thin=p*a/(b-a)
        expected=dict(wall_m=b-a,mass_kg=area*L*material['rho_kg_m3'],hoop_inner_amplitude_Pa=hoop,axial_closed_end_amplitude_Pa=axial,
                      radial_inner_amplitude_Pa=-p,von_mises_closed_end_amplitude_Pa=vm,thin_wall_hoop_Pa=thin,thin_wall_relative_error=abs(hoop-thin)/hoop)
        for k,v in expected.items():check('pressure_'+str(i),k,r[k],v)
    for i,r in enumerate(summary['thermal_rows']):
        s=sections[r['section']];T=r['uniform_metal_temperature_C'];alpha=material['alpha_mean_20_100C_K_inv'] if T==100 else material['alpha_mean_20_400C_K_inv'];E=material['E_20C_Pa'] if T==100 else material['E_400C_Pa'];strain=alpha*(T-cfg['reference_temperature_C'])
        check('thermal_'+str(i),'free_growth_m',r['free_growth_m'],strain*s['length_m']);check('thermal_'+str(i),'fully_restrained_linear_elastic_stress_Pa',r['fully_restrained_linear_elastic_stress_Pa'],E*strain)
    with (out/'support_stiffness_sensitivity.csv').open() as f:
        for i,r in enumerate(csv.DictReader(f)):
            s=sections[r['section']];T=float(r['uniform_metal_temperature_C']);alpha=material['alpha_mean_20_100C_K_inv'] if T==100 else material['alpha_mean_20_400C_K_inv'];E=material['E_20C_Pa'] if T==100 else material['E_400C_Pa'];strain=alpha*(T-cfg['reference_temperature_C']);area=math.pi*(s['outer_radius_m']-s['inner_radius_m'])*(s['outer_radius_m']+s['inner_radius_m']);ks=float(r['support_stiffness_N_m']);force=E*area*strain/(1+E*area/(s['length_m']*ks))
            for k,v in dict(axial_thermal_force_N=force,bar_thermal_stress_Pa=force/area,support_displacement_m=force/ks,free_growth_m=strain*s['length_m']).items():check('support_'+str(i),k,float(r[k]),v)
    result=dict(input_sha256=sha(inp),shared_sha256=sha(ROOT/'shared/parameters.json'),producer_code_sha256=sha(folder/'code/structure_screen.py'),independent_code_sha256=sha(Path(__file__)),
                checks=len(checks),arithmetic_pass=all(x['passed'] for x in checks),failures=[x for x in checks if not x['passed']],
                thin_wall_max_error=max(x['thin_wall_relative_error'] for x in summary['pressure_rows']),thin_wall_5percent_pass=max(x['thin_wall_relative_error'] for x in summary['pressure_rows'])<=.05,
                scope='Exact straight intact barrel + closed-end load scenario and series axial bar/support only; no open-pipe end-load justification, bend ovalization/buckling, weld/hot fatigue or mount validation.')
    (HERE/'structure_replay.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    with (HERE/'structure_scalar_checks.csv').open('w',newline='') as f:w=csv.DictWriter(f,list(checks[0]));w.writeheader();w.writerows(checks)
    print(json.dumps(result))

if __name__=='__main__':main()
