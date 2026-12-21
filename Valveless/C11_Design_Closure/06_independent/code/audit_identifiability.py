#!/usr/bin/env python3
"""Reconstruct the stored C11 examples without importing either main script.

Pure-Python interval summation checks the same discrete spatial quadrature.
An exact finite-sine sum checks the 8192-point positive-half-cycle mean.
No acoustic, combustion, or thermal governing equations are newly solved.
"""
import csv
import argparse
import hashlib
import json
import math
from pathlib import Path
import time

HERE=Path(__file__).resolve().parents[1]
C11=HERE.parent
REPO=C11.parents[1]
PRIMARY=C11/'03_identifiability'
C10=REPO/'Valveless/C10_Operating_Envelope'


def load(path):return json.loads(Path(path).read_text())
def csvread(path):
    with Path(path).open(newline='') as f:return list(csv.DictReader(f))
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--revision',choices=['r0','r1'],default='r1')
    args=parser.parse_args()
    data=(PRIMARY/'history/r0') if args.revision=='r0' else PRIMARY
    started=time.perf_counter()
    contract=load(data/'contract_prerun.json')
    report=load(data/'acoustic_scaling.json')
    thermal=load(data/'thermal_counterexamples.json')
    verification=load(data/'verification.json')
    mode_path=C10/'01_engine_airflow/results/campaign_r0/mode_shapes.csv'
    geometry_path=C10/'01_engine_airflow/results/campaign_r0/geometry_segments.csv'
    thermal_path=C10/'03_thermal_interface/results_campaign_r2/summary.csv'
    thermal_input_path=C10/'03_thermal_interface/inputs.json'
    mode=[x for x in csvread(mode_path) if x['profile']==contract['selection']['profile'] and int(x['mode'])==contract['selection']['mode']]
    geometry=csvread(geometry_path)
    thermal_source={x['id']:x for x in csvread(thermal_path)}
    thermal_inputs=load(thermal_input_path)
    thermal_results=load(C10/'03_thermal_interface/results_campaign_r2/results.json')
    checks=[]

    def check(id,value,limit):
        checks.append({'id':id,'value':value,'limit':limit,'pass':bool(math.isfinite(value) and value<=limit)})

    def relative(id,primary,independent,limit=1e-9):
        err=abs(primary-independent)/abs(independent) if independent else abs(primary-independent)
        check(id,err,limit)
        return err

    rho=contract['ambient_p_Pa_abs']/(contract['R_air_J_kg_K']*contract['temperature_K'])
    a2=contract['gamma_air']*contract['R_air_J_kg_K']*contract['temperature_K']
    norm=max(abs(float(x['p_shape'])) for x in mode)
    check('selected_mode_present',int(not mode),0)
    for j,x in enumerate(mode):
        relative(f'mode{j}:temperature',float(x['T_K_assumed']),contract['temperature_K'])
        relative(f'mode{j}:frequency',float(x['f_Hz']),float(mode[0]['f_Hz']))
    pressure_terms=[]
    kinetic_terms=[]
    by_part=[]
    for g in geometry:
        s0=float(g['s0_m']);length=float(g['length_m'])
        # C10 stores shared interface points only once, under the previous
        # part. Include those existing points without inventing/interpolating
        # a boundary value, so every geometric interval is integrated.
        samples=sorted([x for x in mode if s0-1e-12<=float(x['s_m'])<=s0+length+1e-12],key=lambda r:float(r['s_m']))
        check(g['part']+':at_least2samples',int(len(samples)<2),0)
        relative(g['part']+':s0',float(samples[0]['s_m']),s0)
        relative(g['part']+':length',float(samples[-1]['s_m'])-float(samples[0]['s_m']),length)
        samples_values=[]
        for x in samples:
            s=float(x['s_m'])
            radius=float(g['r0_m'])+(float(g['r1_m'])-float(g['r0_m']))*(s-s0)/length
            area=math.pi*radius**2
            p=float(x['p_shape'])/norm
            Q=float(x['Q_imag_per_Pa_m3_s'])/norm
            samples_values.append((s,area*p*p/(4*rho*a2),rho*Q*Q/(4*area)))
        pe=[];ke=[]
        for (s1,p1,k1),(s2,p2,k2) in zip(samples_values,samples_values[1:]):
            check(g['part']+f':increasing:{s1}',int(s2<=s1),0)
            pe.append((s2-s1)*(p1+p2)/2)
            ke.append((s2-s1)*(k1+k2)/2)
        pressure_terms.extend(pe);kinetic_terms.extend(ke)
        by_part.append({'part':g['part'],'unit_pressure_energy_J_per_Pa2':math.fsum(pe),
                        'unit_kinetic_energy_J_per_Pa2':math.fsum(ke),'samples':len(samples)})

    ep,ek=math.fsum(pressure_terms),math.fsum(kinetic_terms)
    inlet=min((x for x in mode if x['part']=='P006'),key=lambda r:float(r['s_m']))
    inlet_Q=abs(float(inlet['Q_imag_per_Pa_m3_s']))/norm
    N=contract['periodic_samples']
    check('sine_sum_even_N',N%2,0)
    # Exact sum_{j=1}^{N/2-1}sin(2*pi*j/N)=cot(pi/N).
    finite_mean_positive_sine=1/(N*math.tan(math.pi/N))
    normalized_signed_sine_mean=math.fsum(math.sin(2*math.pi*j/N) for j in range(N))/N
    acoustic_rows=[]
    for output in report['rows']:
        amp=output['pressure_amplitude_choice_Pa']
        check(f'{amp}:chosen_amplitude',int(amp not in contract['pressure_amplitude_Pa_choices']),0)
        expected_energy=(ep+ek)*amp**2
        expected_Q=inlet_Q*amp
        expected_gross=rho*expected_Q*finite_mean_positive_sine
        exact_gross=rho*expected_Q/math.pi
        relative(f'{amp}:internal_energy',output['internal_cycle_mean_acoustic_energy_J'],expected_energy)
        relative(f'{amp}:inlet_Q',output['inlet_volume_flow_amplitude_m3_s_proxy'],expected_Q)
        relative(f'{amp}:discrete_gross',output['linear_positive_half_cycle_mean_kg_s_proxy'],expected_gross)
        relative(f'{amp}:analytic_gross',output['analytic_positive_half_cycle_kg_s_proxy'],exact_gross)
        relative(f'{amp}:pressure_ratio',output['pressure_amplitude_over_ambient'],amp/contract['ambient_p_Pa_abs'])
        relative(f'{amp}:frequency',output['frequency_Hz'],float(mode[0]['f_Hz']))
        check(f'{amp}:signed_mean',abs(output['linear_signed_massflow_mean_kg_s'])/(rho*expected_Q),contract['gates']['sinusoidal_signed_mean_over_amplitude'])
        check(f'{amp}:independent_signed_mean',abs(normalized_signed_sine_mean),contract['gates']['sinusoidal_signed_mean_over_amplitude'])
        check(f'{amp}:finite_vs_continuous_gross',abs(expected_gross/exact_gross-1),contract['gates']['sinusoidal_gross_flow_quadrature_relative_error'])
        check(f'{amp}:demand_still_null',int(output['actual_fresh_air_or_fuel_demand'] is not None),0)
        acoustic_rows.append({'pressure_amplitude_Pa_assumed':amp,'pressure_energy_J':ep*amp**2,
                              'kinetic_energy_J':ek*amp**2,'internal_energy_J':expected_energy,
                              'Q_amplitude_m3_s_proxy':expected_Q,'positive_discrete_mean_kg_s_proxy':expected_gross,
                              'positive_continuous_mean_kg_s_proxy':exact_gross})
    check('exact3acoustic_rows',abs(len(report['rows'])-len(contract['pressure_amplitude_Pa_choices'])),0)
    for x in acoustic_rows[1:]:
        ratio=x['pressure_amplitude_Pa_assumed']/acoustic_rows[0]['pressure_amplitude_Pa_assumed']
        check(f'{ratio}:energy_scaling',abs(x['internal_energy_J']/acoustic_rows[0]['internal_energy_J']/ratio**2-1),contract['gates']['quadratic_scaling_relative_error'])

    selected_cases={x['id']:{**thermal_inputs['defaults'],**x} for x in thermal_inputs['cases']}
    thermal_rows=[]
    for output in thermal['rows']:
        cid=output['C10_case'];src=thermal_source[cid];inp=selected_cases[cid]
        for output_field,source_field in [('mass_flow_kg_s_assumed','mass_flow_kg_s'),('ID_m_assumed','ID_m'),('cold_length_m_assumed','cold_length_m')]:
            relative(cid+':'+output_field,output[output_field],float(src[source_field]))
            relative(cid+':input:'+output_field,output[output_field],inp[source_field])
        relative(cid+':block_C',output['block_peak_C_model'],float(src['block_peak_K'])-273.15)
        relative(cid+':fuel_C',output['fuel_out_peak_on_C_model'],float(src['fuel_out_peak_on_K'])-273.15)
        check(cid+':clamp_flag',int(output['property_clamp_used']!=src['k_nonphysical_clamp_used']),0)
        check(cid+':measurement_false',int(output['actual_measurements'] is not False),0)
        check(cid+':not_joint_prediction',int(output['not_a_joint_temperature_prediction'] is not True),0)
        thermal_rows.append({'id':cid,'source_summary':src,'merged_assumed_inputs':inp})
    central=selected_cases['primary_central_L30_q050']
    rad=selected_cases['rad_bypass_F010']
    changed={key:{'central':central.get(key),'radiation':rad.get(key)} for key in central
             if key not in ['id','kind'] and central.get(key)!=rad.get(key)}
    check('central_radiation_only_view_factors_differ',int(set(changed)!={'cold_hot_view_factor','block_hot_view_factor'}),0)
    check('thermal_new_simulation_false',int(thermal['new_thermal_simulation'] is not False),0)
    check('thermal_input_matches_C10_receipt',int(sha(thermal_input_path)!=thermal_results['input_sha256']),0)

    for field in ['actual_demand_identified','actual_pressure_amplitude_identified','actual_joint_temperature_identified']:
        check('claim:'+field,int(verification[field] is not False),0)
    for path,digest in verification['source_hashes'].items():
        check('source_hash:'+path,int(sha(REPO/path)!=digest),0)
    check('code_hash',int(sha(data/'run_demonstration.py')!=verification['code_sha256']),0)
    check('contract_hash',int(sha(data/'contract_prerun.json')!=verification['contract_sha256']),0)
    fails=[c for c in checks if not c['pass']]
    save(HERE/'raw'/f'identifiability_audit_{args.revision}.json',{'execution_status':'RUN_COMPLETED','primary_revision':args.revision,'numerical_verdict':'PASS' if not fails else 'FAIL',
         'checks':checks,'failure_count':len(fails),'failures':fails,'acoustic_rows':acoustic_rows,
         'unit_energy_by_part':by_part,'finite_positive_sine_mean':finite_mean_positive_sine,
         'finite_vs_continuous_positive_mean_relative_error':abs(math.pi*finite_mean_positive_sine-1),
         'thermal_rows':thermal_rows,'central_vs_rad_changed_assumptions':changed,
         'implementation':'Pure Python interval sums and exact finite sine sum; copied C10 outputs and merged source assumptions checked',
         'limits':['No new acoustic eigenproblem or reacting engine solved','Shared stored mode, geometry, and trapezoidal quadrature; reconstruction checks arithmetic only',
                   'Positive-half-cycle mass proxy cannot distinguish fresh air from reingested products',
                   'Thermal comparison reuses conditional C10 model outputs, not experiment or uncertainty bounds',
                   'Internal energy excludes external end inertance and is not combustion power'],
         'wall_s':time.perf_counter()-started,'code_sha256':sha(Path(__file__))})
    print(json.dumps({'numerical_verdict':'PASS' if not fails else 'FAIL','checks':len(checks),'failure_count':len(fails),
                      'unit_energy_J_Pa2':ep+ek,'positive_mean_quadrature_relative_error':abs(math.pi*finite_mean_positive_sine-1),
                      'central_vs_rad_changed_assumptions':changed},ensure_ascii=False,indent=2))
    if fails:raise SystemExit(2)


if __name__=='__main__':main()
