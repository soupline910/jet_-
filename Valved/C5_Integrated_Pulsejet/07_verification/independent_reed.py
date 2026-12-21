#!/usr/bin/env python3
"""Reed verification with closed-form mode integrals and matrix exponentials.

Does not import the producer model. This is conditional numerical replay,
not an independent material or coupled-fluid validation.
"""
from pathlib import Path
import json,math,hashlib
import numpy as np
from scipy.optimize import brentq
from scipy.linalg import expm

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
RTOL=1e-8;ATOL=1e-9

def close(a,b):return bool(abs(a-b)<=max(ATOL,RTOL*max(abs(a),abs(b))))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def coefficients(s,material):
    # Characteristic root solved independently, rather than copying the primary constant.
    beta=brentq(lambda x:math.cos(x)*math.cosh(x)+1,1,2,xtol=1e-14)
    sigma=(math.cosh(beta)+math.cos(beta))/(math.sinh(beta)+math.sin(beta))
    norm=math.cosh(beta)-math.cos(beta)-sigma*(math.sinh(beta)-math.sin(beta))
    def phi(r):return (math.cosh(beta*r)-math.cos(beta*r)-sigma*(math.sinh(beta*r)-math.sin(beta*r)))/norm
    def integral(r):return (math.sinh(beta*r)-math.sin(beta*r)-sigma*(math.cosh(beta*r)+math.cos(beta*r)))/(beta*norm)
    L=s['free_length_m'];b=s['width_m'];t=s['thickness_m'];E=material['E_Pa'];rho=material['rho_kg_m3']
    # Exact normalized first cantilever mode has modal mass fraction 1/4.
    m=rho*b*t*L/4;omega=beta**2*t/L**2*math.sqrt(E/(12*rho));k=m*omega**2
    r0=s['port_start_m']/L;r1=(s['port_start_m']+s['port_length_m'])/L
    intphi=L*(integral(r1)-integral(r0));aeff=s['port_width_m']*intphi
    perimeter=s['port_width_m']*phi(r1)+2*intphi
    return dict(m_kg=m,k_N_m=k,c_Ns_m=2*s['damping_ratio']*m*omega,omega_rad_s=omega,f1_Hz=omega/(2*math.pi),
                Aeff_per_reed_m2=aeff,Aseat_total_m2=s['count']*s['port_width_m']*s['port_length_m'],
                curtain_per_tip_per_reed_m=perimeter,mass_full_per_reed_kg=4*m,
                stress_per_tip_Pa_m=E*t*beta**2/(norm*L**2),preload_force_per_reed_N=s['preload_pressure_Pa']*aeff,
                static_dp_for_stop_Pa=s['preload_pressure_Pa']+k*s['stop_lift_m']/aeff,
                tip_for_seat_limited_area_m=s['port_width_m']*s['port_length_m']/perimeter,
                curtain_to_seat_at_stop=min(1,perimeter*s['stop_lift_m']/(s['port_width_m']*s['port_length_m'])),modal_mass_fraction=.25)

def replay_trace(path,events_path,spec,material,gas,forcing,capture_velocity=0.0,boundary_pressure=None):
    a=np.genfromtxt(path,delimiter=',',names=True);t=a['time_s'];dt=np.diff(t);n=spec['count'];c=coefficients(spec,material)
    events=np.genfromtxt(events_path,delimiter=',',names=True)
    events=np.atleast_1d(events)
    if events.size==1 and np.isnan(events['time_s'][0]):events=events[:0]
    event_checks=[]
    for event in events:
        expected=n*c['m_kg']*(event['preimpact_velocity_m_s']**2-event['postimpact_velocity_m_s']**2)/2
        event_checks.append(dict(time_s=float(event['time_s']),preimpact_velocity_m_s=float(event['preimpact_velocity_m_s']),postimpact_velocity_m_s=float(event['postimpact_velocity_m_s']),loss_J=float(expected),loss_pass=close(expected,event['loss_J']),
                                 restitution_pass=close(event['postimpact_velocity_m_s'],-spec['restitution']*event['preimpact_velocity_m_s']) or (event['postimpact_velocity_m_s']==0 and abs(spec['restitution']*event['preimpact_velocity_m_s'])<capture_velocity),numerical_capture=bool(event['postimpact_velocity_m_s']==0 and spec['restitution']!=0)))
    q=a['tip_lift_m'];v=a['tip_velocity_m_s'];fp=np.array([forcing((x+y)/2) for x,y in zip(t[:-1],t[1:])])*c['Aeff_per_reed_m2']
    pressure_work=np.sum(n*fp*np.diff(q));pressure_work_saved=float(a['pressure_work_cum_J'][-1])
    mech=n*(c['m_kg']*v*v/2+c['k_N_m']*q*q/2+c['preload_force_per_reed_N']*q)
    dp=a['delta_p_upstream_minus_downstream_Pa'];area=np.minimum(c['Aseat_total_m2'],np.maximum(q,0)*n*c['curtain_per_tip_per_reed_m'])+spec['leakage_area_total_m2']
    tup=np.where(dp>=0,gas['T_ambient_K'],gas['T_chamber_K']);pup=np.where(dp>=0,a['p_upstream_absolute_Pa'],a['p_downstream_absolute_Pa'])
    rho=pup/(gas['R_J_kgK']*tup);Q=spec['discharge_coefficient']*area*np.sign(dp)*np.sqrt(2*np.abs(dp)/rho);mdot=rho*Q
    cp=gas['gamma']*gas['R_J_kgK']/(gas['gamma']-1)
    H=mdot*cp*tup
    comparisons={k:dict(max_abs_error=float(np.max(abs(calc-a[k]))),pass_all=bool(np.all(abs(calc-a[k])<=np.maximum(ATOL,RTOL*np.maximum(abs(calc),abs(a[k])))))) for k,calc in [
        ('mechanical_energy_J',mech),('Q_into_chamber_m3_s',Q),('mdot_into_chamber_kg_s',mdot),('Hdot_into_chamber_W',H),('swept_volume_rate_m3_s',n*c['Aeff_per_reed_m2']*v)]}
    # Independent constant-load dynamics via augmented matrix exponential; split at saved impacts.
    A=np.array([[0.,1.,0.],[-c['k_N_m']/c['m_kg'],-c['c_Ns_m']/c['m_kg'],1/c['m_kg']],[0,0,0]])
    nodes,weights=np.polynomial.legendre.leggauss(10);cache={};damping=0.;worstq=worstv=0.;event_index=0;flowacc=np.zeros(5);flowhistory=[flowacc.copy()]
    for i,h in enumerate(dt):
        dpm=fp[i]/c['Aeff_per_reed_m2'];pu,pd=boundary_pressure((t[i]+t[i+1])/2) if boundary_pressure else (gas['p_ambient_Pa'],gas['p_ambient_Pa']-dpm)
        density=(pu if dpm>=0 else pd)/(gas['R_J_kgK']*(gas['T_ambient_K'] if dpm>=0 else gas['T_chamber_K']))
        upwind_T=gas['T_ambient_K'] if dpm>=0 else gas['T_chamber_K']
        pos=t[i];end=t[i+1];state=np.array([q[i],v[i],fp[i]-c['preload_force_per_reed_N']]);boundaries=[]
        while event_index<len(events) and events['time_s'][event_index]<=end+1e-12:
            if events['time_s'][event_index]>pos+1e-12:boundaries.append(events[event_index])
            event_index+=1
        parts=[(float(ev['time_s']),ev) for ev in boundaries]+[(end,None)]
        for stop,event in parts:
            seg=max(0.,stop-pos)
            held=(state[0]<=1e-14 and abs(state[1])<1e-12 and state[2]<=0) or (state[0]>=spec['stop_lift_m']-1e-14 and abs(state[1])<1e-12 and state[2]>=c['k_N_m']*spec['stop_lift_m'])
            if not held and seg>0:
                # Cache by rounded segment length: typical saved steps repeat exactly.
                key=round(seg,16)
                if key not in cache:
                    cache[key]=(expm(A*seg),[expm(A*((x+1)*seg/2)) for x in nodes])
                step,quad=cache[key]
                sampled=np.array([M@state for M in quad]);velocities=sampled[:,1]
                damping+=n*c['c_Ns_m']*float(np.dot(weights,velocities**2))*seg/2
                state=step@state
            else:sampled=np.tile(state,(len(nodes),1))
            qnodes=np.clip(sampled[:,0],0,spec['stop_lift_m']);flowarea=np.minimum(c['Aseat_total_m2'],qnodes*n*c['curtain_per_tip_per_reed_m'])+spec['leakage_area_total_m2']
            massnodes=spec['discharge_coefficient']*flowarea*np.sign(dpm)*math.sqrt(2*abs(dpm)*density)
            quadint=lambda values:float(np.dot(weights,values))*seg/2
            flowacc+=np.array([quadint(massnodes),quadint(np.maximum(massnodes,0)),quadint(np.maximum(-massnodes,0)),quadint(massnodes*cp*upwind_T),quadint(massnodes/density*dpm)])
            pos=stop
            if event is not None:
                worstq=max(worstq,abs(state[0]-event['boundary_lift_m']));worstv=max(worstv,abs(state[1]-event['preimpact_velocity_m_s']))
                state[:2]=[event['boundary_lift_m'],event['postimpact_velocity_m_s']]
        worstq=max(worstq,abs(state[0]-q[i+1]));worstv=max(worstv,abs(state[1]-v[i+1]));flowhistory.append(flowacc.copy())
    flowhistory=np.array(flowhistory)
    flowcomparisons={}
    for j,key in enumerate(['mass_net_cum_kg','mass_in_cum_kg','mass_reverse_cum_kg','enthalpy_net_cum_J','flow_loss_cum_J']):
        err=np.abs(flowhistory[:,j]-a[key]);tol=np.maximum(ATOL,RTOL*np.maximum(abs(flowhistory[:,j]),abs(a[key])));flowcomparisons[key]=dict(max_abs_error=float(max(err)),pass_all=bool(np.all(err<=tol)))
    loss=sum(x['loss_J'] for x in event_checks);ledger=float(mech[-1]-mech[0]-pressure_work+damping+loss)
    scale=abs(pressure_work)+damping+loss+float(max(mech))+1e-30
    return dict(trace=path.name,saved_rows=len(a),dt_min_s=float(min(dt)),dt_max_s=float(max(dt)),contact_events=len(events),
                pressure_work_J=float(pressure_work),pressure_work_pass=close(pressure_work,pressure_work_saved),
                damping_quadrature_J=float(damping),damping_pass=close(damping,a['damping_loss_cum_J'][-1]),
                contact_loss_J=float(loss),contact_pass=close(loss,a['contact_loss_cum_J'][-1]) and all(x['loss_pass'] and x['restitution_pass'] for x in event_checks),
                independent_mechanical_ledger_residual_J=ledger,independent_mechanical_ledger_relative=abs(ledger)/scale,
                energy_gate_pass=abs(ledger)/scale<=.01,independent_state_max_q_error_m=worstq,independent_state_max_v_error_m_s=worstv,
                snapshot_comparisons=comparisons,flow_integral_comparisons=flowcomparisons,event_checks=event_checks,
                min_tip_m=float(min(q)),max_tip_m=float(max(q)),linear_tip_over_length=float(max(q)/spec['free_length_m']),
                model_scope='Prescribed midpoint-constant pressure, first linear mode, lumped impacts; no two-way FSI or material-life validation.')

def main():
    folder=ROOT/'04_valve_structure';inp=folder/'inputs/valve_model.json';saved=folder/'results/summary.json'
    if not saved.exists():raise SystemExit('Producer summary not available; no verification conclusion written.')
    cfg=json.loads(inp.read_text());s=json.loads(saved.read_text());models={'baseline':cfg['baseline']}|{k:cfg['baseline']|v for k,v in cfg['alternatives'].items()}
    modal=[]
    for name,spec in models.items():
        calc=coefficients(spec,cfg['material']);stored=s['modal'][name]
        modal.append(dict(name=name,independent=calc,comparisons={k:dict(saved=stored[k],absolute_error=abs(x-stored[k]),pass_all=close(x,stored[k])) for k,x in calc.items()}))
    traces=[];bench=cfg['benchmark'];forcing=lambda t:bench['pressure_difference_amplitude_Pa']*math.sin(2*math.pi*bench['frequency_Hz']*t)
    capture=s['manifest']['contact_capture_velocity_m_s']
    manifest=s['manifest'];forcing_net=None;boundary_net=None
    if manifest.get('network_sha256'):
        network_path=Path(manifest['network_path'])
        if not network_path.exists() or sha(network_path)!=manifest['network_sha256']:raise RuntimeError('Network pressure handoff hash mismatch')
        net=np.genfromtxt(network_path,delimiter=',',names=True)
        offset=cfg['gas']['p_ambient_Pa'] if manifest['network_pressure_kind']=='perturbation' else 0.
        boundary_net=lambda t:(float(np.interp(t,net['time_s'],net[manifest['network_upstream_column']]))+offset,float(np.interp(t,net['time_s'],net[manifest['network_downstream_column']]))+offset)
        forcing_net=lambda t:float(np.interp(t,net['time_s'],net[manifest['network_upstream_column']])-np.interp(t,net['time_s'],net[manifest['network_downstream_column']]))
    for path in sorted((folder/'results').glob('*.csv')):
        if path.stem.endswith(('_cycles','_contacts')) or path.name=='case_comparison.csv':continue
        spec=cfg['baseline'].copy();activeforcing=forcing;activeboundary=None
        if path.stem.startswith('alternative_'):spec=models[path.stem[len('alternative_'):]]
        elif path.stem.startswith('sensitivity_'):
            key=next(k for k in cfg['sensitivity'] if path.stem.startswith('sensitivity_'+k+'_'))
            spec[key]=float(path.stem[len('sensitivity_'+key+'_'):])
        elif path.stem.startswith('network_'):
            if forcing_net is None:raise RuntimeError('Network trace absent')
            activeforcing=forcing_net;activeboundary=boundary_net
        traces.append(replay_trace(path,path.with_name(path.stem+'_contacts.csv'),spec,cfg['material'],cfg['gas'],activeforcing,capture,activeboundary))
    beta=brentq(lambda x:math.cos(x)*math.cosh(x)+1,1,2,xtol=1e-14);sigma=(math.cosh(beta)+math.cos(beta))/(math.sinh(beta)+math.sin(beta));norm=math.cosh(beta)-math.cos(beta)-sigma*(math.sinh(beta)-math.sin(beta))
    mean_phi=(math.sinh(beta)-math.sin(beta)-sigma*(math.cosh(beta)+math.cos(beta))+2*sigma)/(beta*norm)
    leaf_area=cfg['baseline']['width_m']*cfg['baseline']['free_length_m']*mean_phi;port_area=coefficients(cfg['baseline'],cfg['material'])['Aeff_per_reed_m2']
    swept_scope=dict(port_pressure_generalized_area_per_reed_m2=port_area,whole_free_leaf_modal_swept_area_per_reed_m2=leaf_area,whole_leaf_over_port_area_ratio=leaf_area/port_area,
                     pressure_work_scope='Port-footprint uniform differential-pressure ROM assumption',swept_volume_scope='N*Aeff*q is power-conjugate effective-piston ROM volume, not actual whole-leaf CAD swept volume or closed FSI work')
    r=dict(input_sha256=sha(inp),producer_code_sha256=sha(folder/'code/reed_model.py'),producer_summary_sha256=sha(saved),producer_input_matches_manifest=sha(inp)==s['manifest']['input_sha256'],producer_code_matches_manifest=sha(folder/'code/reed_model.py')==s['manifest']['solver_sha256'],producer_shared_matches_manifest=sha(ROOT/'shared/parameters.json')==s['manifest']['shared_sha256'],
           independent_code_sha256=sha(Path(__file__)),modal=modal,traces=traces,pressure_work_and_swept_volume_scope=swept_scope,
           modal_pass=all(v['pass_all'] for x in modal for v in x['comparisons'].values()),
           scalar_work_pass=all(x['pressure_work_pass'] and x['damping_pass'] and x['contact_pass'] and all(v['pass_all'] for v in x['snapshot_comparisons'].values()) and all(v['pass_all'] for v in x['flow_integral_comparisons'].values()) for x in traces),
           energy_pass=all(x['energy_gate_pass'] for x in traces),
           hot_fatigue='INSUFFICIENT: no actual temperature/load spectrum/material-contact-life validation')
    (HERE/'reed_replay.json').write_text(json.dumps(r,ensure_ascii=False,indent=2,default=lambda x:x.item())+'\n')
    print(json.dumps({k:r[k] for k in ['modal_pass','scalar_work_pass','energy_pass','hot_fatigue']}))

if __name__=='__main__':main()
