#!/usr/bin/env python3
"""C11 conditional restriction capacity, not an engine or injector qualification.

SI calculations; Cantera NASA7 ideal-gas propane; fixed composition; no reactions.
The copied C9 effective areas were inferred from AIR charts. Transferring them to
propane and varying backpressure/temperature is a model assumption, not new data.
"""
from __future__ import annotations
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import time

import cantera as ct
import numpy as np
import scipy
from scipy.optimize import brentq, minimize_scalar

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
REPO = ROOT.parents[1]

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def save(p, value):
    Path(p).write_text(json.dumps(value, ensure_ascii=False, indent=2,
                                allow_nan=False) + '\n')

def csvsave(p, rows):
    with Path(p).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def state(gas):
    return dict(T_K=float(gas.T), p_Pa_abs=float(gas.P),
                h_J_kg=float(gas.enthalpy_mass), s_J_kg_K=float(gas.entropy_mass),
                rho_kg_m3=float(gas.density), a_m_s=float(gas.sound_speed),
                cp_J_kg_K=float(gas.cp_mass), cv_J_kg_K=float(gas.cv_mass))

def sonic(gas, T0, p0):
    gas.TP = T0, p0
    initial = state(gas)
    R = ct.gas_constant / gas.mean_molecular_weight
    def equation(T):
        gas.TP = T, p0
        return initial['h_J_kg'] - gas.enthalpy_mass - gas.sound_speed**2/2
    tstar = brentq(equation, gas.min_temp + 1e-6, T0, xtol=1e-10, rtol=1e-14)
    gas.TP = tstar, p0
    pstar = p0 * math.exp((gas.entropy_mass - initial['s_J_kg_K']) / R)
    gas.TP = tstar, pstar
    critical = state(gas)
    u = math.sqrt(2 * (initial['h_J_kg'] - critical['h_J_kg']))
    critical.update(u_m_s=u, M=u/critical['a_m_s'],
                    G_kg_m2_s=critical['rho_kg_m3']*u, pstar_over_p0=pstar/p0)
    critical['entropy_error_over_R'] = abs(critical['s_J_kg_K']-initial['s_J_kg_K'])/R
    critical['energy_error_over_kinetic'] = abs(initial['h_J_kg']-critical['h_J_kg']-critical['a_m_s']**2/2)/max(1.,critical['a_m_s']**2/2)
    # Independent scalar maximum of rho*sqrt(2*(h0-h)) on an isentrope.
    # This is a second numerical route using the SAME property library.
    def negative_flux(r):
        gas.SP = initial['s_J_kg_K'], p0*r
        return -gas.density*math.sqrt(max(0.,2*(initial['h_J_kg']-gas.enthalpy_mass)))
    opt = minimize_scalar(negative_flux, bounds=(.45,.75), method='bounded',
                          options={'xatol':1e-12})
    critical['maximum_flux_ratio'] = float(opt.x)
    critical['maximum_flux_relative_difference'] = abs(-opt.fun/critical['G_kg_m2_s']-1)
    return initial, critical

def forward_state(gas, initial, critical, pb):
    p0 = initial['p_Pa_abs']
    if pb >= p0:
        return {'regime':'OUT_OF_SCOPE_REVERSE_OR_NO_FORWARD', 'G_kg_m2_s':None,
                'exit_T_K':None,'exit_p_Pa_abs':None,'u_m_s':None,'M':None,
                'entropy_error_over_R':None,'energy_error_over_kinetic':None}
    if pb <= critical['p_Pa_abs']:
        return {'regime':'IDEAL_CHOKED', 'G_kg_m2_s':critical['G_kg_m2_s'],
                'exit_T_K':critical['T_K'],'exit_p_Pa_abs':critical['p_Pa_abs'],
                'u_m_s':critical['u_m_s'],'M':critical['M'],
                'entropy_error_over_R':critical['entropy_error_over_R'],
                'energy_error_over_kinetic':critical['energy_error_over_kinetic']}
    # Native SP uses its own internal tolerance. Explicitly solve the SAME
    # entropy equation to meet the already frozen project entropy-error gate.
    def entropy_residual(T):
        gas.TP = T, pb
        return gas.entropy_mass - initial['s_J_kg_K']
    t = brentq(entropy_residual, critical['T_K']*(1-1e-12),
               initial['T_K']*(1+1e-12), xtol=1e-10, rtol=1e-14)
    gas.TP = t, pb
    q = state(gas)
    u = math.sqrt(2*(initial['h_J_kg']-q['h_J_kg']))
    R = ct.gas_constant/gas.mean_molecular_weight
    return {'regime':'IDEAL_UNCHOKED','G_kg_m2_s':q['rho_kg_m3']*u,
            'exit_T_K':q['T_K'],'exit_p_Pa_abs':q['p_Pa_abs'],
            'u_m_s':u,'M':u/q['a_m_s'],
            'entropy_error_over_R':abs(q['s_J_kg_K']-initial['s_J_kg_K'])/R,
            'energy_error_over_kinetic':abs(initial['h_J_kg']-q['h_J_kg']-u*u/2)/max(1.,u*u/2)}

def main():
    started=time.perf_counter()
    inputs=json.loads((HERE/'inputs.json').read_text())
    gates=json.loads((ROOT/'00_basis/gates_prerun.json').read_text())
    source=REPO/inputs['source_effective_area']
    catalog={x['sku']:x for x in json.loads(source.read_text())}
    species=next(s for s in ct.Species.list_from_file('nasa_gas.yaml') if s.name=='C3H8')
    gas=ct.Solution(thermo='ideal-gas',species=[species])
    meta={'name':species.name,'composition':dict(species.composition),
          'thermo_coeffs':list(map(float,species.thermo.coeffs)),
          'Tmin_K':species.thermo.min_temp,'Tmax_K':species.thermo.max_temp,
          'p_ref_Pa_abs':species.thermo.reference_pressure,
          'MW_kg_kmol':gas.mean_molecular_weight,'R_universal_J_kmol_K':ct.gas_constant,
          'reactions':gas.n_reactions,'transport':'none'}
    out=HERE/'results'
    save(out/'inputs_frozen.json',inputs)
    save(out/'gates_frozen.json',gates)
    save(out/'property_model.json',meta)
    checks=[]
    def check(name,value,limit):
        checks.append({'id':name,'value':float(value),'limit':float(limit),
                       'pass':bool(value<=limit)})
    g=gates['gates']
    sonics=[]; rows=[]
    for T0 in inputs['stagnation_T_K']:
        for pgbar in inputs['stagnation_gauge_pressure_bar']:
            p0=inputs['ambient_p_Pa_abs']+pgbar*1e5
            initial,crit=sonic(gas,T0,p0)
            sid=f'T{T0}_gauge{pgbar}'
            check(sid+':sonic',abs(crit['M']-1),g['sonic_M_abs_error'])
            check(sid+':entropy',crit['entropy_error_over_R'],g['entropy_relative_error'])
            check(sid+':energy',crit['energy_error_over_kinetic'],g['enthalpy_kinetic_relative_error'])
            check(sid+':max_flux',crit['maximum_flux_relative_difference'],g['max_flux_vs_sonic_relative_error'])
            check(sid+':property_domain',float(not(meta['Tmin_K']<=crit['T_K']<=meta['Tmax_K'])),0)
            _,twice=sonic(gas,T0,2*p0)
            check(sid+':pressure_scaling',abs(twice['G_kg_m2_s']/(2*crit['G_kg_m2_s'])-1),g['pressure_scaling_relative_error'])
            sonics.append({'id':sid,'reservoir':initial,'critical':crit})
            eps = 1-inputs['near_ratio_for_continuity']
            near_choke = forward_state(gas,initial,crit,crit['p_Pa_abs']*(1+eps))
            check(sid+':continuity_near_choke',abs(near_choke['G_kg_m2_s']/crit['G_kg_m2_s']-1),g['max_flux_vs_sonic_relative_error'])
            for pbbar in inputs['backpressure_bar_abs']:
                pb=pbbar*1e5
                f=forward_state(gas,initial,crit,pb)
                if f['G_kg_m2_s'] is not None:
                    fid=sid+f':pb{pbbar}'
                    check(fid+':forward_entropy',f['entropy_error_over_R'],g['entropy_relative_error'])
                    check(fid+':forward_energy',f['energy_error_over_kinetic'],g['enthalpy_kinetic_relative_error'])
                    check(fid+':forward_property_domain',float(not(meta['Tmin_K']<=f['exit_T_K']<=meta['Tmax_K'])),0)
                for sku in inputs['SKUs']:
                    c=catalog[sku]; knots=c['all14_p0_knots_Pa_abs']
                    if not(knots[0]<=p0<=knots[-1]):raise ValueError('CdA extrapolation forbidden')
                    cda=float(np.interp(p0,knots,c['all14_CdA_knots_m2']))
                    mdot=None if f['G_kg_m2_s'] is None else cda*f['G_kg_m2_s']
                    if mdot is not None:
                        check(sid+f':pb{pbbar}:'+sku+':area_scaling',abs((2*cda*f['G_kg_m2_s'])/(2*mdot)-1),g['mass_flux_scaling_relative_error'])
                    rows.append({'SKU':sku,'physical_bore_mm':c['bore_mm'],
                        'T0_K_assumed':T0,'p0_Pa_abs_assumed':p0,
                        'p0_bar_gauge_assumed':pgbar,'pb_Pa_abs_assumed':pb,
                        'pb_over_p0':pb/p0,'critical_ratio':crit['pstar_over_p0'],
                        'p_critical_Pa_abs':crit['p_Pa_abs'],
                        'CdA_air_transferred_m2':cda,'mdot_kg_s_model':mdot,
                        'mdot_g_s_model':None if mdot is None else 1000*mdot,**f,
                        'actual_demand':False,'fuel_calibrated':False})
    # Analytic validation problem: calorically perfect fictitious ideal gas.
    sp=ct.Species('X',{'N':2})
    sp.thermo=ct.ConstantCp(100,5000,ct.one_atm,[298.15,0,0,3.5*ct.gas_constant])
    cg=ct.Solution(thermo='ideal-gas',species=[sp])
    i,c=sonic(cg,500.,300000.)
    gamma=1.4;R=ct.gas_constant/cg.mean_molecular_weight
    expected_r=(2/(gamma+1))**(gamma/(gamma-1))
    expected_G=300000*math.sqrt(gamma/(R*500))*(2/(gamma+1))**((gamma+1)/(2*(gamma-1)))
    check('constant_cp:critical_ratio',abs(c['pstar_over_p0']/expected_r-1),g['constant_cp_analytic_critical_ratio_relative_error'])
    check('constant_cp:flux',abs(c['G_kg_m2_s']/expected_G-1),g['constant_cp_analytic_flux_relative_error'])
    baseline=json.loads((ROOT/'00_basis/baseline.json').read_text())
    for item in baseline['files']:
        check('baseline_unchanged:'+item['path'],float(sha(REPO/item['path'])!=item['sha256']),0)
    save(out/'constant_cp_analytic.json',{'initial':i,'critical':c,'expected_ratio':expected_r,'expected_G':expected_G})
    csvsave(out/'capacity_envelope.csv',rows)
    save(out/'sonic_states.json',sonics)
    save(out/'checks.json',{'execution_status':'RUN_COMPLETED','numerical_verdict':'PASS' if all(x['pass'] for x in checks) else 'FAIL','checks':checks,'actual_engine_validated':False,'propane_hardware_calibrated':False})
    summary={'states_sonic':len(sonics),'capacity_cases':len(rows),
        'choked_cases':sum(x['regime']=='IDEAL_CHOKED' for x in rows),
        'unchoked_cases':sum(x['regime']=='IDEAL_UNCHOKED' for x in rows),
        'reverse_or_no_forward_outside_scope':sum(x['regime'].startswith('OUT_OF_SCOPE') for x in rows),
        'reference_293K_2bar_gauge':[{k:r[k] for k in ['SKU','physical_bore_mm','T0_K_assumed','p0_Pa_abs_assumed','pb_Pa_abs_assumed','critical_ratio','p_critical_Pa_abs','mdot_g_s_model','regime']} for r in rows if r['T0_K_assumed']==293.15 and r['p0_bar_gauge_assumed']==2 and r['pb_Pa_abs_assumed']==1e5],
        'temperature_flux_ratio_573_over_293_at_2bar_gauge':next(x['critical']['G_kg_m2_s'] for x in sonics if x['id']=='T573.15_gauge2.0')/next(x['critical']['G_kg_m2_s'] for x in sonics if x['id']=='T293.15_gauge2.0'),
        'scope':'quasistatic ideal restriction capacity. p0 is local upstream stagnation pressure; not regulator dial pressure. Air-inferred CdA transferred to propane is unvalidated. No line, dynamic chamber, combustion or metal temperature solved.',
        'actual_required_fuel_kg_s':None,'actual_backpressure_Pa_abs':None,'actual_joint_temperature_K':None,'complete_hardware_choice':None}
    save(out/'summary.json',summary)
    nasa=next(Path(d)/'nasa_gas.yaml' for d in ct.get_data_directories() if (Path(d)/'nasa_gas.yaml').exists())
    save(out/'run_receipt.json',{'execution_status':'RUN_COMPLETED','numerical_verdict':'PASS' if all(x['pass'] for x in checks) else 'FAIL',
        'wall_s':time.perf_counter()-started,'peak_process_RSS_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'python':platform.python_version(),'Cantera':ct.__version__,'numpy':np.__version__,'scipy':scipy.__version__,
        'OMP_NUM_THREADS':os.environ.get('OMP_NUM_THREADS'),'OPENBLAS_NUM_THREADS':os.environ.get('OPENBLAS_NUM_THREADS'),
        'code_sha256':sha(Path(__file__)),'input_sha256':sha(HERE/'inputs.json'),'prerun_gates_sha256':sha(ROOT/'00_basis/gates_prerun.json'),
        'catalog_source_sha256':sha(source),'NASA_file_sha256':sha(nasa),'property_model_sha256':sha(out/'property_model.json'),
        'experiment_status':'NOT_RUN','actual_engine_solver':False})
    print(json.dumps(summary,indent=2))
    if not all(x['pass'] for x in checks):raise SystemExit(2)

if __name__=='__main__':main()
