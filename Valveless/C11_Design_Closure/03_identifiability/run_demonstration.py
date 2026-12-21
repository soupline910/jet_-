#!/usr/bin/env python3
"""Recompute homogeneous scaling and retained thermal counterexamples."""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
C10=REPO/'Valveless/C10_Operating_Envelope'
def readcsv(p):
    with Path(p).open() as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

def main():
    c=json.loads((HERE/'contract_prerun.json').read_text())
    mp=C10/'01_engine_airflow/results/campaign_r0/mode_shapes.csv'
    gp=C10/'01_engine_airflow/results/campaign_r0/geometry_segments.csv'
    tp=C10/'03_thermal_interface/results_campaign_r2/summary.csv'
    mode=[r for r in readcsv(mp) if r['profile']==c['selection']['profile'] and int(r['mode'])==c['selection']['mode']]
    geometry={x['part']:x for x in readcsv(gp)}
    norm=max(abs(float(x['p_shape'])) for x in mode)
    rho=c['ambient_p_Pa_abs']/(c['R_air_J_kg_K']*c['temperature_K'])
    a2=c['gamma_air']*c['R_air_J_kg_K']*c['temperature_K']
    energies=[];checks=[];coverage=[];phase=np.arange(c['periodic_samples'])*2*np.pi/c['periodic_samples']
    for amplitude in c['pressure_amplitude_Pa_choices']:
        energy=0.
        for pid,g in geometry.items():
            part=[r for r in mode if r['part']==pid]
            # C10 stores each shared joint sample once, in the PREVIOUS part.
            # Recover that continuous p/Q endpoint before per-part integration.
            s0=float(g['s0_m']);s1=float(g['s1_m'])
            for endpoint in [s0,s1]:
                if all(abs(float(r['s_m'])-endpoint)>1e-12 for r in part):
                    match=min(mode,key=lambda r:abs(float(r['s_m'])-endpoint))
                    if abs(float(match['s_m'])-endpoint)>1e-12:raise ValueError('Missing shared joint sample')
                    part.append(match)
            part.sort(key=lambda r:float(r['s_m']))
            coverage.append({'amplitude_Pa':amplitude,'part':pid,'s0_expected_m':s0,'s1_expected_m':s1,
                's0_used_m':float(part[0]['s_m']),'s1_used_m':float(part[-1]['s_m']),
                'samples':len(part),'shared_interface_p_Q_continuous_assumption':True})
            for endpoint,used in [('start',float(part[0]['s_m'])),('end',float(part[-1]['s_m']))]:
                err=abs(used-(s0 if endpoint=='start' else s1))
                checks.append({'id':f'{amplitude}:{pid}:coverage_{endpoint}','value':err,
                    'limit':c['gates']['geometric_segment_endpoint_error_m'],
                    'pass':bool(err<=c['gates']['geometric_segment_endpoint_error_m'])})
            s=np.array([float(r['s_m']) for r in part]);L=float(g['length_m'])
            r0=float(g['r0_m']);dr=float(g['r1_m'])-r0
            A=np.pi*(r0+dr*(s-float(g['s0_m']))/L)**2
            pp=np.array([float(r['p_shape']) for r in part])*amplitude/norm
            QQ=np.array([float(r['Q_imag_per_Pa_m3_s']) for r in part])*amplitude/norm
            density=A*pp**2/(4*rho*a2)+rho*QQ**2/(4*A)
            energy+=float(np.trapezoid(density,s))
        inlet=next(r for r in mode if r['part']=='P006' and float(r['s_m'])==0)
        amp_Q=abs(float(inlet['Q_imag_per_Pa_m3_s'])*amplitude/norm)
        mt=rho*amp_Q*np.sin(phase)
        mean=float(np.mean(mt));gross=float(np.mean(np.maximum(mt,0)))
        analytic_gross=rho*amp_Q/np.pi
        row={'pressure_amplitude_choice_Pa':amplitude,'pressure_amplitude_over_ambient':amplitude/c['ambient_p_Pa_abs'],
            'frequency_Hz':float(inlet['f_Hz']),'internal_cycle_mean_acoustic_energy_J':energy,
            'inlet_volume_flow_amplitude_m3_s_proxy':amp_Q,'linear_signed_massflow_mean_kg_s':mean,
            'linear_positive_half_cycle_mean_kg_s_proxy':gross,'analytic_positive_half_cycle_kg_s_proxy':analytic_gross,
            'actual_fresh_air_or_fuel_demand':None}
        energies.append(row)
        err=abs(mean)/(rho*amp_Q)
        checks.append({'id':f'{amplitude}:zero_signed_mean','value':err,'limit':c['gates']['sinusoidal_signed_mean_over_amplitude'],'pass':bool(err<=c['gates']['sinusoidal_signed_mean_over_amplitude'])})
        err=abs(gross/analytic_gross-1)
        checks.append({'id':f'{amplitude}:positive_flow_quadrature','value':err,'limit':c['gates']['sinusoidal_gross_flow_quadrature_relative_error'],'pass':bool(err<=c['gates']['sinusoidal_gross_flow_quadrature_relative_error'])})
    base=energies[0]
    for x in energies[1:]:
        ratio=x['pressure_amplitude_choice_Pa']/base['pressure_amplitude_choice_Pa']
        err=abs(x['internal_cycle_mean_acoustic_energy_J']/base['internal_cycle_mean_acoustic_energy_J']/ratio**2-1)
        checks.append({'id':f'{ratio}:energy_scales_quadratically','value':err,'limit':c['gates']['quadratic_scaling_relative_error'],'pass':bool(err<=c['gates']['quadratic_scaling_relative_error'])})
    selected=['primary_central_L30_q050','rad_bypass_F010','primary_central_L30_q025','adverse_L30_q025']
    thermal=[]
    for x in readcsv(tp):
        if x['id'] in selected:
            thermal.append({'C10_case':x['id'],'mass_flow_kg_s_assumed':float(x['mass_flow_kg_s']),
                'ID_m_assumed':float(x['ID_m']),'cold_length_m_assumed':float(x['cold_length_m']),
                'block_peak_C_model':float(x['block_peak_K'])-273.15,
                'fuel_out_peak_on_C_model':float(x['fuel_out_peak_on_K'])-273.15,
                'property_clamp_used':x['k_nonphysical_clamp_used'],
                'actual_measurements':False,'not_a_joint_temperature_prediction':True})
    save(HERE/'acoustic_scaling.json',{'rows':energies,'scope':c['claim_limits'][:3]})
    save(HERE/'integration_coverage.json',{'rows':coverage,'scope':'Both endpoints of each geometric segment included; shared continuous p/Q restored from adjacent part'})
    save(HERE/'thermal_counterexamples.json',{'rows':thermal,'scope':c['claim_limits'][3], 'new_thermal_simulation':False})
    result={'execution_status':'RUN_COMPLETED','numerical_verdict':'PASS' if all(x['pass'] for x in checks) else 'FAIL',
        'checks':checks,'source_hashes':{str(p.relative_to(REPO)):sha(p) for p in [mp,gp,tp]},
        'code_sha256':sha(Path(__file__)),'contract_sha256':sha(HERE/'contract_prerun.json'),
        'actual_demand_identified':False,'actual_pressure_amplitude_identified':False,'actual_joint_temperature_identified':False}
    save(HERE/'verification.json',result)
    print(json.dumps({'acoustic_scaling':energies,'thermal_counterexamples':thermal,'numerical_verdict':result['numerical_verdict']},indent=2))
    if result['numerical_verdict']!='PASS':raise SystemExit(2)

if __name__=='__main__':main()
