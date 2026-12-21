#!/usr/bin/env python3
"""Independent fuel/thermal/phase arithmetic and inner-temperature wall root."""
from pathlib import Path
import csv,hashlib,json,math
from scipy.optimize import brentq

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
SIGMA=5.670374419e-8;RTOL=1e-8;ATOL=1e-9
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load_rows(p):
    with p.open() as f:return list(csv.DictReader(f))

def main():
    folder=ROOT/'05_combustion_thermal';out=folder/'results';inputs=json.loads((out/'inputs_snapshot.json').read_text())
    shared=ROOT/'shared/parameters.json';assumptions=inputs['assumptions'];p=inputs['parameters'];checks=[];root_checks=[]
    def check(file,index,row,key,value):
        actual=float(row[key]);error=abs(actual-value);allowed=max(ATOL,RTOL*max(abs(actual),abs(value)))
        checks.append(dict(file=file.name,row=index,key=key,saved=actual,independent=value,abs_error=error,tolerance=allowed,passed=error<=allowed))
    for file in sorted(out.glob('*.csv')):
        if file.name=='chemical_energy_scenarios.csv':
            for i,r in enumerate(load_rows(file)):
                f={k:float(r[k]) for k in ['chemical_power_W','burn_fraction','external_fraction_of_released','LHV_J_kg','liquid_density_kg_m3']}
                chem=f['chemical_power_W'];burn=f['burn_fraction'];ext=f['external_fraction_of_released'];mf=chem/f['LHV_J_kg']
                expected=dict(fuel_kg_s=mf,fuel_g_s=mf*1000,fuel_mL_min=mf/f['liquid_density_kg_m3']*60e6,
                    released_power_W=chem*burn,unburned_chemical_power_W=chem*(1-burn),external_heat_W=chem*burn*ext,remaining_gas_heating_W=chem*burn*(1-ext))
                for k,v in expected.items():check(file,i,r,k,v)
                balance=chem-float(r['unburned_chemical_power_W'])-float(r['external_heat_W'])-float(r['remaining_gas_heating_W'])
                check(file,i,r,'chemical_ledger_residual_W',balance)
        elif file.name=='thermal_source_budget_screen.csv':
            for i,r in enumerate(load_rows(file)):
                released=float(r['chemical_power_W'])*float(r['burn_fraction']);unburned=float(r['chemical_power_W'])*(1-float(r['burn_fraction']));remaining=released-float(r['wall_heat_to_environment_W'])
                for k,x in dict(released_power_W=released,unburned_chemical_W=unburned,remaining_sensible_outflow_budget_W=remaining,chemical_budget_residual_W=float(r['chemical_power_W'])-unburned-float(r['wall_heat_to_environment_W'])-remaining).items():check(file,i,r,k,x)
        elif file.name=='thermal_scenarios.csv':
            for i,r in enumerate(load_rows(file)):
                v=lambda k:float(r[k]);ri=v('chamber_inner_radius_m');ro=v('chamber_outer_radius_m');L=v('chamber_length_m');tg=v('local_gas_K');ta=v('ambient_K')
                ai=2*math.pi*ri*L;rs=ro+v('insulation_m');ao=2*math.pi*rs*L
                rw=math.log(ro/ri)/(2*math.pi*v('wall_k_W_mK')*L);rins=math.log(rs/ro)/(2*math.pi*v('insulation_k_W_mK')*L)
                hot=lambda ti:ai*(v('gas_h_W_m2K')*(tg-ti)+v('hot_effective_emissivity')*SIGMA*(tg**4-ti**4))
                cold=lambda ts:ao*(v('external_h_W_m2K')*(ts-ta)+v('outer_emissivity')*SIGMA*(ts**4-ta**4))
                # Solve in inner metal temperature, using a separate physical bracket.
                lower=brentq(lambda ti:ti-ta-hot(ti)*(rw+rins),ta,tg,xtol=1e-11)
                ti=brentq(lambda x:hot(x)-cold(x-hot(x)*(rw+rins)),lower,tg,xtol=1e-10)
                q=hot(ti);to=ti-q*rw;ts=to-q*rins;mean=(ti+to)/2
                expected=dict(inner_area_m2=ai,outer_area_m2=ao,metal_resistance_K_W=rw,insulation_resistance_K_W=rins,
                    inner_metal_K=ti,outer_metal_K=to,insulation_outer_K=ts,mean_metal_proxy_K=mean,heat_to_environment_W=q,
                    hot_convection_W=ai*v('gas_h_W_m2K')*(tg-ti),hot_radiation_W=ai*v('hot_effective_emissivity')*SIGMA*(tg**4-ti**4))
                th=assumptions['thermal'];expected['free_axial_expansion_m']=th['material_alpha_per_K']*(mean-ta)*L
                expected['fully_biaxially_restrained_elastic_stress_proxy_Pa']=th['material_E_Pa']*th['material_alpha_per_K']*(mean-ta)/(1-th['material_nu'])
                for k,value in expected.items():check(file,i,r,k,value)
                saved_res=hot(v('inner_metal_K'))-cold(v('insulation_outer_K'))
                check(file,i,r,'wall_balance_residual_W',saved_res);check(file,i,r,'wall_balance_residual_W_m2',saved_res/ai)
                root_checks.append(dict(row=i,variant=r['variant'],independent_inner_K=ti,saved_inner_K=v('inner_metal_K'),
                    independent_inner_balance_W=hot(ti)-cold(ts),saved_balance_W_m2=saved_res/ai,energy_gate_pass=abs(saved_res)/max(abs(q),1e-30)<=.01,
                    imposed_gas_K=tg,heat_to_environment_W=q,claimed_actual_temperature=False))
        elif file.name=='bulk_residence_scenarios.csv':
            for i,r in enumerate(load_rows(file)):
                v=lambda k:float(r[k]);rho=v('assumed_mean_pressure_Pa')/v('assumed_gas_R_J_kgK')/v('assumed_bulk_temperature_K');mass=rho*v('nominal_straight_chamber_volume_m3')
                for k,x in dict(assumed_bulk_density_kg_m3=rho,bulk_inventory_kg=mass,bulk_inventory_over_throughflow_s=mass/v('assumed_positive_throughflow_kg_s')).items():check(file,i,r,k,x)
        elif file.name=='delay_phase_scenarios.csv':
            for i,r in enumerate(load_rows(file)):
                f=float(r['frequency_Hz']);tau=float(r['assumed_delay_s']);co=math.cos(2*math.pi*f*tau);g=p['system']['ambient']['gamma'];pa=p['system']['ambient']['p0_Pa'];beta=(g-1)/(g*pa)
                for k,x in dict(cycle_s=1/f,unwrapped_phase_deg=360*f*tau,pressure_heat_cosine=co,
                    Rayleigh_J_per_cycle_per_Pa_pressure_amplitude_per_W_heat_amplitude=beta*co/(2*f),maximum_balanced_loss_W_per_Pa_pressure_amplitude_per_W_heat_amplitude=beta*co/2).items():check(file,i,r,k,x)
        elif file.name=='evaporation_scenarios.csv':
            for i,r in enumerate(load_rows(file)):
                life=float(r['assumed_initial_drop_diameter_m'])**2/float(r['assumed_D2_constant_m2_s']);check(file,i,r,'calculated_D2_lifetime_s',life);check(file,i,r,'lifetime_over_cycle',life*float(r['frequency_Hz']))
        elif file.name=='thermal_penetration_reference.csv':
            for i,r in enumerate(load_rows(file)):
                alpha=float(r['k_W_mK'])/float(r['rho_kg_m3'])/float(r['cp_J_kgK']);thick=float(r['thickness_m']);depth=math.sqrt(alpha/(math.pi*float(r['frequency_Hz'])))
                for k,x in dict(diffusivity_m2_s=alpha,thermal_diffusion_time_s=thick**2/alpha,harmonic_penetration_depth_m=depth,semiinfinite_amplitude_ratio_at_thickness=math.exp(-thick/depth)).items():check(file,i,r,k,x)
    result=dict(shared_sha256=sha(shared),producer_code_sha256=sha(folder/'combustion_thermal_model.py'),independent_code_sha256=sha(Path(__file__)),
        producer_input_snapshot_sha256=sha(out/'inputs_snapshot.json'),producer_shared_snapshot_equal=json.loads(shared.read_text())==p,
        checks=len(checks),failures=[x for x in checks if not x['passed']],max_abs_error=max(x['abs_error'] for x in checks),
        all_scalar_arithmetic_pass=all(x['passed'] for x in checks),thermal_root_energy_pass=all(x['energy_gate_pass'] for x in root_checks),
        wall_root_checks=root_checks,source_scope='Explicit sensitivity coefficients; not measured flame phase, actual fuel flow, actual gas/reed temperature, stress allowable or hot life.')
    (HERE/'thermal_replay.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    # Full numerical comparison table remains local for audit, without bloating the summary.
    with (HERE/'thermal_scalar_checks.csv').open('w',newline='') as f:w=csv.DictWriter(f,list(checks[0]));w.writeheader();w.writerows(checks)
    print(json.dumps({k:result[k] for k in ['checks','all_scalar_arithmetic_pass','thermal_root_energy_pass','producer_shared_snapshot_equal']}))

if __name__=='__main__':main()
