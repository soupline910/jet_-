#!/usr/bin/env python3
"""Independent C6 algebraic/state/root audit; no producer/checker imports.

The model under audit is intentionally shared physics, so agreement verifies
arithmetic and local roots and does not provide experimental validation.
"""
from __future__ import annotations
from datetime import datetime,timezone
import hashlib
import json
import math
from pathlib import Path
import resource
import time
import numpy as np
from scipy import optimize

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
CORE=REPO/'Turbojet/C5_Integrated_Core'
OUT=REPO/'Turbojet/C6_Verification/independent_checks'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compare(a,b):
    error=abs(a-b)
    tolerance=max(1e-9,1e-8*max(abs(a),abs(b)))
    return {'status':'PASS' if error<=tolerance else 'FAIL','difference':a-b,'allowed_absolute':tolerance}


def static_state(pt,tt,speed,cp,R):
    T=tt-speed*speed/(2*cp)
    if T<=0 or pt<=0:
        raise ValueError('Nonphysical static state')
    p=pt*math.exp(cp/R*math.log(T/tt))
    return p,T,p/(R*T)


def passage_velocity(m,pt,tt,area,swirl,cp,R):
    gamma=cp/(cp-R)
    vmax2=(gamma-1)/(gamma+1)*(2*cp*tt-swirl**2)
    if vmax2<=0:
        raise ValueError('No admissible meridional passage capacity')
    vmax=math.sqrt(vmax2)
    def residual(velocity):
        return static_state(pt,tt,math.hypot(velocity,swirl),cp,R)[2]*area*velocity-m
    if residual(vmax)<0:
        raise ValueError('Passage exceeds subsonic capacity')
    return optimize.brentq(residual,0,vmax,xtol=5e-14,rtol=1e-14)


def compressor(m,n,pt1,tt1,c):
    cp,R=c['cp_air_J_kgK'],c['R_air_J_kgK']
    omega=n*math.pi/30
    tip=omega*c['D2_m']/2
    cot=1/math.tan(math.radians(c['beta2_from_tangent_deg']))
    projected_open=(math.pi*c['D2_m']-(c['blade_count_main']+c['blade_count_splitter'])*c['thickness_te_m']/math.sin(math.radians(c['beta2_from_tangent_deg'])))*c['b2_m']
    area=projected_open*c['blockage_exit']
    flow_reference=c['mdot_ref_kg_s']*n/c['N_ref_rpm']*(pt1/c['reference_Pt_Pa'])/(tt1/c['reference_Tt_K'])
    q=m/flow_reference
    efficiency=c['eta_tt_impeller_ref']-c['eta_penalty_quadratic']*(q-1)**2
    if efficiency<=0 or efficiency>1:
        raise ValueError('Compressor efficiency outside frozen model')
    def evaluate(cr):
        swirl=c['slip_factor']*(tip-cr*cot)
        head=tip*swirl
        tt=tt1+head/cp
        pt=pt1*math.exp(cp/R*math.log1p(efficiency*head/(cp*tt1)))
        ps,ts,rho=static_state(pt,tt,math.hypot(cr,swirl),cp,R)
        return rho*area*cr,{'Cr2':cr,'Ct2':swirl,'dh':head,'Pt2':pt,'Tt2':tt,'p2':ps,'T2':ts,'rho2':rho,'A2':area,'eta':efficiency,'flow_ratio':q}
    high=min(math.sqrt(2*cp*tt1),tip/cot)*.999
    def negative_capacity(cr):
        try:
            return -evaluate(cr)[0]
        except ValueError:
            return 1e6
    peak=optimize.minimize_scalar(negative_capacity,bounds=(0,high),method='bounded',options={'xatol':1e-10}).x
    if evaluate(peak)[0]<m:
        raise ValueError('Compressor flow above frozen capacity')
    cr=optimize.brentq(lambda x:evaluate(x)[0]-m,0,peak,xtol=5e-14,rtol=1e-14)
    return evaluate(cr)[1]


def diffuser(m,c2,c):
    cp,R=1005.,287.
    pt,tt=c2['Pt2'],c2['Tt2']
    radial2=passage_velocity(m,pt,tt,c2['A2'],c2['Ct2'],cp,R)
    V2=math.hypot(radial2,c2['Ct2'])
    rho2=static_state(pt,tt,V2,cp,R)[2]
    pressure_scale=.5*rho2*V2**2
    alpha=math.atan2(radial2,abs(c2['Ct2']))
    vaned=c.get('kind')=='vaned'
    tangential3=c2['Ct2']*c['r2_m']/c['r3_m']*c.get('swirl_retention',.35 if vaned else .96)
    blockage=c.get('vane_count_assumed',12)*c.get('vane_thickness_m',.001)/(2*math.pi*c['r3_m']) if vaned else 0.
    area3=2*math.pi*c['r3_m']*c.get('b3_m',c['b2_m'])*(1-blockage)
    radial3=passage_velocity(m,pt,tt,area3,tangential3,cp,R)
    V3=math.hypot(radial3,tangential3)
    rho3=static_state(pt,tt,V3,cp,R)[2]
    Kfr=c.get('Darcy_f',.024)*(c['r3_m']-c['r2_m'])/(max(math.sin(alpha),.05)*2*c['b2_m'])*((V2+V3)/(2*V2))**2
    Ksep=c.get('diffuser_separation_K',.04+max(0,area3/c2['A2']-1.35)**2*.15)
    loss_terms={'friction':Kfr*pressure_scale,'nonuniform':c.get('inlet_velocity_COV',.2)**2*pressure_scale,'separation':Ksep*pressure_scale}
    if vaned:
        incidence=math.degrees(alpha)-c.get('vane_design_inlet_angle_from_tangent_deg',7.4)
        loss_terms['vane_profile_incidence']=(c.get('vane_profile_K',.1)+c.get('vane_incidence_K_per_deg2',.002)*incidence**2)*pressure_scale
    aret=math.pi*(c['return_Ro_m']**2-c['return_Ri_m']**2)
    apl=math.pi*(c['plenum_Ro_m']**2-c['plenum_Ri_m']**2)
    open_fraction=1-c['fuel_projected_blockage_fraction']
    qret=m*m/(2*rho3*aret*aret)
    qpl=m*m/(2*rho3*apl*apl)
    qswirl=.5*rho3*tangential3*tangential3
    loss_terms.update({'turn':c.get('bend_K',.65)*qret,'return_swirl':c.get('return_swirl_drag_K',.12)*qswirl,
                       'expansion':(1-min(1,aret/apl))**2*qret,
                       'fuel_obstruction':((1/open_fraction-1)**2+c.get('fuel_drag_Cd',1.1)*(1-open_fraction)/open_fraction**2)*qpl,
                       'plenum_swirl':c.get('plenum_swirl_mix_fraction',.35)*qswirl})
    pt3=pt-sum(loss_terms.values())
    ct3=tangential3*c.get('plenum_exit_swirl_factor',.55)
    cr3=passage_velocity(m,pt3,tt,apl*open_fraction,ct3,cp,R)
    p3,T3,rho3=static_state(pt3,tt,math.hypot(cr3,ct3),cp,R)
    return {'Pt3':pt3,'Tt3':tt,'p3':p3,'T3':T3,'Cr3':cr3,'Ct3':ct3,'rho3':rho3,'loss':sum(loss_terms.values())}


def nozzle_mass(pt,tt,pback,area,cp,R):
    if pt<=pback:
        return {'m':0.,'p':pback,'T':tt,'U':0.,'choked':False}
    gamma=cp/(cp-R)
    critical=(2/(gamma+1))**(gamma/(gamma-1))
    pe=max(pback,pt*critical)
    ts=tt*(pe/pt)**(R/cp)
    u=math.sqrt(2*cp*(tt-ts))
    return {'m':pe/(R*ts)*u*area,'p':pe,'T':ts,'U':u,'choked':pe>pback}


def model(p,variant,n,m,p6,tit,cold):
    s=p['system'];v=p['variants'][variant];pr=s['properties']
    ca,R,tr=pr['cp_air_J_kg_K'],pr['R_J_kg_K'],pr['enthalpy_reference_K']
    cg=ca if cold else pr['cp_gas_J_kg_K']
    a=s['ambient'];tt1=a['temperature_K']+a['flight_velocity_m_s']**2/(2*ca)
    pt1=a['pressure_Pa']*(tt1/a['temperature_K'])**(ca/R)*s['inlet_total_pressure_recovery']
    c2=compressor(m,n,pt1,tt1,v['compressor'])
    d3=diffuser(m,c2,v['diffuser'])
    pt4=d3['Pt3']*v.get('combustor_inlet_total_pressure_recovery',1)
    tt4=d3['Tt3']
    cfg={**s['burner'],**v['combustor']}
    bypass=m*s['turbine_bypass_cooling_fraction_compressor_air'];m4=m-bypass
    leak=m4*cfg.get('seal_overboard_fraction',.02)
    core_air=m4-leak
    ref=cfg.get('design_reference',{})
    mr=cfg.get('mdot_ref_kg_s',ref.get('mdot_air_kg_s',.2));pref=cfg.get('Pt_ref_Pa',ref.get('Pt4_Pa',220000.));tref=cfg.get('Tt_ref_K',ref.get('Tt4_K',400.))
    loss=cfg.get('total_pressure_loss_fraction_ref',cfg.get('pressure_loss_fraction',.06))*(m4/mr)**2*(tt4/tref)*(pref/pt4)**2
    pt5=pt4*(1-loss)
    tt5=tt4 if cold else tit
    eta=cfg.get('eta_combustion',.97);lhv=cfg.get('fuel',{}).get('LHV_J_kg',43e6)
    heat_fraction=0 if cold else cfg.get('heat_loss_fraction_of_released_heat_ref',.02)
    ha,hg=ca*(tt4-tr),cg*(tt5-tr)
    fuel=0 if cold else core_air*(hg-ha)/(eta*lhv*(1-heat_fraction)-hg)
    hot=core_air+fuel;wall=heat_fraction*fuel*eta*lhv
    turbine=s['turbine'];eta_t=turbine['eta_tt_assumed']*(1-turbine.get('eta_speed_coefficient',0)*(n/turbine['N_ref_rpm']-1)**2)
    if p6<=0 or p6>=pt5 or fuel<0:
        raise ValueError('Nonphysical turbine/burner branch')
    tt6c=tt5*(1-eta_t*(1-(p6/pt5)**(R/cg)))
    mixed=hot+bypass;cp_mix=(hot*cg+bypass*ca)/mixed
    tt6=tr+(hot*cg*(tt6c-tr)+bypass*ca*(tt4-tr))/(mixed*cp_mix)
    pt6=p6*turbine.get('cooling_mix_total_pressure_recovery',1)
    pt7=pt6*s['exhaust_total_pressure_recovery']
    nc={**s['nozzle'],**v['nozzle']};A=nc.get('exit_area_m2',math.pi*nc['exit_diameter_m']**2/4)*nc['discharge_coefficient']
    noz=nozzle_mass(pt7,tt6,a['pressure_Pa'],A,cp_mix,R)
    At=turbine['effective_CdA_m2']*(1+turbine.get('capacity_speed_coefficient',0)*(n/turbine['N_ref_rpm']-1))
    capacity=nozzle_mass(pt5,tt5,p6,At,cg,R)['m']
    pc=m*c2['dh'];pg=hot*cg*(tt5-tt6c);shaft=pg*s['mechanical_efficiency'];external=pc+s['shaft_aux_power_W']-shaft
    return {'m_air':m,'Pt1':pt1,'Tt1':tt1,'Pt2':c2['Pt2'],'Tt2':c2['Tt2'],'Pt3':d3['Pt3'],'Tt3':d3['Tt3'],
            'Pt4':pt4,'Tt4':tt4,'Pt5':pt5,'Tt5':tt5,'Pt6_core':p6,'Tt6_core':tt6c,'Pt6':pt6,'Tt6':tt6,'Pt7':pt7,
            'fuel':fuel,'leak':leak,'hot_flow':hot,'bypass':bypass,'heat_loss':wall,'cp_mix':cp_mix,
            'compressor_W':pc,'turbine_gas_W':pg,'turbine_shaft_W':shaft,'external_W':external,
            'turbine_capacity_residual_kg_s':capacity-hot,'nozzle_capacity_residual_kg_s':noz['m']-mixed,
            'nozzle':noz,'S3_static':d3}


def raw_balances(p,case):
    s=p['system'];pr=s['properties'];tr=pr['enthalpy_reference_K'];ca=pr['cp_air_J_kg_K']
    raw=case['raw_point'];u,b,d=raw['up'],raw['burner'],raw['down']
    m=u['mdot'];fuel=b['fuel_kg_s'];outflow=b['hot_mdot_kg_s']+b['bypass_mdot_kg_s'];leak=b['leak_mdot_kg_s']
    cfg={**s['burner'],**p['variants'][case['summary']['variant']]['combustor']}
    lhv=cfg['fuel']['LHV_J_kg'];eta=cfg['eta_combustion'];n=u['speed'];omega=n*math.pi/30
    input_terms={'air_sensible_W':m*ca*(u['tt0']-tr),'fuel_LHV_W':fuel*lhv,'external_shaft_W':d['external_shaft_required_W']}
    output_terms={'nozzle_sensible_W':outflow*d['cp_mix']*(d['nozzle']['T_static_K']-tr),
                  'nozzle_kinetic_W':outflow*d['nozzle']['velocity_m_s']**2/2,
                  'leak_sensible_W':leak*ca*(u['tt4']-tr),'wall_heat_W':b['heat_loss_W'],
                  'unreleased_chemical_W':fuel*(1-eta)*lhv,'mechanical_loss_W':d['mechanical_loss_W'],'aux_W':d['shaft_aux_power_W']}
    ein=sum(input_terms.values());eout=sum(output_terms.values());eres=ein-eout
    gross=sum(abs(x) for x in list(input_terms.values())+list(output_terms.values()))
    mres=m+fuel-outflow-leak;mgross=abs(m)+abs(fuel)+abs(outflow)+abs(leak)
    shaft=d['external_shaft_required_W']+d['turbine_shaft_power_W']-u['compressor_power_W']-d['shaft_aux_power_W']
    terms={'input_terms':input_terms,'output_terms':output_terms,'energy_residual_W':eres,
           'energy_gross_abs_term_sum_W':gross,'energy_residual_over_gross':abs(eres)/gross,
           'energy_historical_denominator_W':max(abs(ein),abs(eout),1.),'energy_historical_relative':abs(eres)/max(abs(ein),abs(eout),1.),
           'mass_residual_kg_s':mres,'mass_gross_abs_term_sum_kg_s':mgross,'mass_residual_over_gross':abs(mres)/mgross,
           'shaft_residual_W':shaft,'shaft_gross_abs_term_sum_W':sum(abs(x) for x in [d['external_shaft_required_W'],d['turbine_shaft_power_W'],u['compressor_power_W'],d['shaft_aux_power_W']]),
           'omega_rad_s':omega,'compressor_torque_Nm':u['compressor_power_W']/omega,'turbine_torque_Nm':d['turbine_shaft_power_W']/omega,
           'external_torque_Nm':d['external_shaft_required_W']/omega,'station_enthalpy_checks':[]}
    for st in case['stations']:
        expected=st['mdot_kg_s']*st['cp_J_kg_K']*(st['Tt_K']-tr)
        terms['station_enthalpy_checks'].append({'station':st['station_id'],**compare(expected,st['enthalpy_flux_W'])})
    return terms


def case_audit(p,case):
    r=case['raw_point'];u,b,d=r['up'],r['burner'],r['down'];summary=case['summary']
    variant=summary['variant'];n=u['speed'];m=u['mdot'];p6=d['Pt6_core_Pa'];tit=b['Tt5_K'];cold=r['mode']=='cold_external_drive'
    zsaved=np.array([m/.1,p6/1e5])
    def residual(z):
        q=model(p,variant,n,z[0]*.1,z[1]*1e5,tit,cold)
        return np.array([q['turbine_capacity_residual_kg_s']/.1,q['nozzle_capacity_residual_kg_s']/.1])
    q=model(p,variant,n,m,p6,tit,cold)
    targets={'Pt1':u['pt1'],'Tt1':u['tt0'],'Pt2':u['compressor']['Pt2_Pa'],'Tt2':u['compressor']['Tt2_K'],
             'Pt3':u['pt3'],'Tt3':u['tt3'],'Pt4':u['pt4'],'Tt4':u['tt4'],'Pt5':b['Pt5_Pa'],'Tt5':b['Tt5_K'],
             'Pt6_core':d['Pt6_core_Pa'],'Tt6_core':d['Tt6_core_K'],'Pt6':d['Pt6_Pa'],'Tt6':d['Tt6_K'],'Pt7':d['Pt7_Pa'],
             'fuel':b['fuel_kg_s'],'leak':b['leak_mdot_kg_s'],'hot_flow':b['hot_mdot_kg_s'],'heat_loss':b['heat_loss_W'],
             'cp_mix':d['cp_mix'],'compressor_W':u['compressor_power_W'],'turbine_gas_W':d['turbine_gas_power_W'],
             'turbine_shaft_W':d['turbine_shaft_power_W'],'external_W':d['external_shaft_required_W']}
    checks={key:compare(q[key],value) for key,value in targets.items()}
    solutions=[]
    for factors in [[.997,1.003],[1.002,1.001],[.999,1.0001]]:
        sol=optimize.root(residual,zsaved*np.array(factors),method='hybr',options={'xtol':3e-12})
        solutions.append({'seed_factors':factors,'success':bool(sol.success),'message':str(sol.message),
                          'z':sol.x.tolist(),'residual_scaled':sol.fun.tolist(),'residual_max':float(max(abs(sol.fun))),
                          'dimensional':{'m_air_kg_s':float(sol.x[0]*.1),'Pt6_core_Pa':float(sol.x[1]*1e5)}})
    best=min(solutions,key=lambda x:x['residual_max']);zroot=np.array(best['z'])
    rsave=residual(zsaved);rroot=residual(zroot)
    jacobians=[]
    for fraction in [1e-5,1e-6,1e-7]:
        h=fraction*np.maximum(abs(zroot),1.)
        J=np.column_stack([(residual(zroot+np.eye(2)[i]*h[i])-residual(zroot-np.eye(2)[i]*h[i]))/(2*h[i]) for i in range(2)])
        singular=np.linalg.svd(J,compute_uv=False)
        correction=-np.linalg.solve(J,rsave-rroot)
        jacobians.append({'relative_difference_step':fraction,'steps_dimensionless':h.tolist(),'J':J.tolist(),
                          'singular_values':singular.tolist(),'condition_2_scaled':float(singular[0]/singular[-1]),
                          'determinant_scaled':float(np.linalg.det(J)),
                          'predicted_root_minus_saved_z':correction.tolist(),
                          'prediction_minus_actual_z':(correction-(zroot-zsaved)).tolist()})
    coordinate={key:compare(value,saved) for key,value,saved in [('m_air_kg_s',zroot[0]*.1,m),('Pt6_core_Pa',zroot[1]*1e5,p6)]}
    balances=raw_balances(p,case)
    historical_rel=balances['energy_historical_relative']
    conventional_pass=historical_rel<=p['system']['numerics']['energy_relative_tolerance'] and all(x['status']=='PASS' for x in balances['station_enthalpy_checks'])
    rawroot=best['residual_max']<1e-7 and best['success']
    coordinate_status='PASS' if all(x['status']=='PASS' for x in coordinate.values()) else 'FAIL'
    return {'case_id':summary['case_id'],'variant':variant,'mode':r['mode'],'N_rpm':n,'TIT_K':tit,
            'four_statuses':{'execution':'COMPLETED','numerical':'PASS' if rawroot and coordinate_status=='PASS' and conventional_pass and all(x['status']=='PASS' for x in checks.values()) else 'FAIL',
                             'model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE'},
            'fixed_saved_coordinates':{'m_air_kg_s':m,'Pt6_core_Pa':p6,'scaled_residual':rsave.tolist(),
                                       'capacity_residual_kg_s':[float(x*.1) for x in rsave],
                                       'capacity_residual_over_actual_throughflow':[float(rsave[0]*.1/q['hot_flow']),float(rsave[1]*.1/(q['hot_flow']+q['bypass']))]},
            'saved_state_comparisons':checks,'raw_state_whole_balances':balances,
            'independent_state':{k:v for k,v in q.items() if k not in ['nozzle']},
            'local_roots':solutions,'selected_root':best,'strict_coordinate_comparison':coordinate,'strict_coordinate_gate':coordinate_status,
            'local_root_convergence_gate':'PASS' if rawroot else 'FAIL','root_minus_saved_relative':(zroot/zsaved-1).tolist(),
            'three_seed_cluster_max_relative_spread':float(np.max(np.ptp(np.array([x['z'] for x in solutions]),axis=0)/abs(zroot))),
            'conditioning':jacobians,
            'identity_limit':'Same variant/N/mode/TIT and local three-seed cluster; nonzero local Jacobian supports a simple local root only, not global uniqueness or no roots outside saved search',
            'S3_to_S4':{'S3_static_Pa':q['S3_static']['p3'],'S4_total_Pa':q['Pt4'],
                         'S3_residual_swirl_m_s':q['S3_static']['Ct3'],
                         'unresolved_reservoir_static_recovery_Pa':q['Pt4']-q['S3_static']['p3'],
                         'interpretation':'S4 network starts from a total-state reservoir without transporting S3 residual swirl; this pressure difference is not demonstrated recoverable static pressure'}}


def main():
    started=time.monotonic();OUT.mkdir(parents=True,exist_ok=True)
    contract_sha=(HERE/'CHECK_CONTRACTS.sha256').read_text().split()[0]
    assert sha(HERE/'CHECK_CONTRACTS.json')==contract_sha
    source=CORE/'02_system/results/results.json';shared=CORE/'shared/parameters.json'
    raw=json.loads(source.read_text());p=json.loads(shared.read_text())
    historical_path=CORE/'07_verification/system_replay.json';historical=json.loads(historical_path.read_text())
    paths={'shared':shared,'saved_raw_states':source,'primary_integrated_code':CORE/'02_system/integrated_solver.py','historical_root_replay':historical_path}
    paths.update({k:Path(path) for k,path in raw['component_paths'].items()})
    provenance={key:{'path':str(path.relative_to(REPO)),'bytes':path.stat().st_size,'sha256':sha(path)} for key,path in paths.items()}
    version_checks={'shared':provenance['shared']['sha256']==raw['shared_input_sha256'],
                    'integrated_code':provenance['primary_integrated_code']['sha256']==raw['code_sha256']}
    version_checks.update({key:provenance[key]['sha256']==expected for key,expected in raw['component_sha256'].items()})
    cases=[]
    for case in raw['cases']:
        row=case_audit(p,case);cases.append(row)
        print(json.dumps({'case':row['case_id'],'coordinate':row['strict_coordinate_gate'],'condition':row['conditioning'][-1]['condition_2_scaled']}),flush=True)
    histcases=historical['cases']
    historical_fail=[row['case_id'] for row in histcases if row.get('local_independent_root',{}).get('coordinate_gate')=='FAIL']
    coordinate_fail=[row['case_id'] for row in cases if row['strict_coordinate_gate']=='FAIL']
    report={'schema':'C6-independent-turbojet-saved-state-v1','utc':datetime.now(timezone.utc).isoformat(),
            'code_sha256':sha(Path(__file__)),'contract_sha256':contract_sha,'provenance':provenance,'version_checks':version_checks,
            'historical_preserved':{'strict_coordinate_FAIL_cases':historical_fail,'count':len(historical_fail),'total':len(histcases),
                                    'source':str(historical_path.relative_to(REPO)),'policy':'Historical FAIL remains even if a new diagnostic has small residual'},
            'new_coordinate_FAIL_cases':coordinate_fail,'cases':cases,
            'four_statuses':{'execution':'COMPLETED','numerical':'FAIL' if coordinate_fail or not all(version_checks.values()) else 'PASS',
                             'model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE'},
            'summary':{'saved_state_arithmetic':'PASS' if all(c['status']=='PASS' for row in cases for c in row['saved_state_comparisons'].values()) else 'FAIL',
                       'local_root_convergence':'PASS' if all(row['local_root_convergence_gate']=='PASS' for row in cases) else 'FAIL',
                       'max_scaled_jacobian_condition':max(row['conditioning'][-1]['condition_2_scaled'] for row in cases),
                       'max_relative_coordinate_difference':max(abs(x) for row in cases for x in row['root_minus_saved_relative']),
                       'max_saved_whole_energy_residual_W':max(abs(row['raw_state_whole_balances']['energy_residual_W']) for row in cases),
                       'max_saved_whole_energy_residual_over_gross':max(row['raw_state_whole_balances']['energy_residual_over_gross'] for row in cases)},
            'limits':['Model physics are shared uncalibrated algebraic assumptions; this is numerical consistency, not experimental validation.',
                      'Only reported 27 local roots are replayed; no new exhaustive global root-absence claim.',
                      'No actual rotating CFD wall-torque evidence, measured maps, complete turbine/NGV geometry or hardware endurance proof.'],
            'resource':{'wall_seconds':time.monotonic()-started,'checker_max_rss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    (OUT/'saved_state_replay.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'summary':report['summary'],'historical_failed':len(historical_fail),'new_failed':len(coordinate_fail),'output':str(OUT/'saved_state_replay.json')}))


if __name__=='__main__':
    main()
