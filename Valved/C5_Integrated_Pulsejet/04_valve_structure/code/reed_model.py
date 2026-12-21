#!/usr/bin/env python3
"""Reproducible conditional reed screen. SI throughout; no combustion model.

Each time step applies the midpoint pressure as a constant external load.
The damped linear oscillator is advanced analytically; impacts are localized,
and energy/flow integrals use 8-point Gauss quadrature on each free segment.
The signed orifice flux is diagnostic and does not alter the imposed pressure.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, pathlib, platform
import numpy as np
from scipy.integrate import quad, simpson
from scipy.linalg import eigh
from scipy.optimize import brentq

BETA = 1.875104068711961
SIGMA = (math.cosh(BETA)+math.cos(BETA))/(math.sinh(BETA)+math.sin(BETA))
NORM = math.cosh(BETA)-math.cos(BETA)-SIGMA*(math.sinh(BETA)-math.sin(BETA))
GL_X, GL_W = np.polynomial.legendre.leggauss(8)
CONTACT_CAPTURE_VELOCITY_M_S = 1e-6

def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()

def mode(r, derivative=0):
    r = np.asarray(r)
    if derivative == 0:
        return (np.cosh(BETA*r)-np.cos(BETA*r)-SIGMA*(np.sinh(BETA*r)-np.sin(BETA*r)))/NORM
    if derivative == 2:
        return BETA**2*(np.cosh(BETA*r)+np.cos(BETA*r)-SIGMA*(np.sinh(BETA*r)+np.sin(BETA*r)))/NORM
    raise ValueError(derivative)

def coefficients(spec, material):
    L,b,t = spec['free_length_m'],spec['width_m'],spec['thickness_m']
    E,rho = material['E_Pa'],material['rho_kg_m3']
    I=b*t**3/12
    mu=quad(lambda r: float(mode(r))**2,0,1,epsabs=1e-13)[0]
    ki=quad(lambda r: float(mode(r,2))**2,0,1,epsabs=1e-11)[0]
    m=rho*b*t*L*mu
    k=E*I/L**3*ki
    s0,s1=spec['port_start_m'],spec['port_start_m']+spec['port_length_m']
    intphi=quad(lambda s: float(mode(s/L)),s0,s1,epsabs=1e-14)[0]
    aeff=spec['port_width_m']*intphi
    # Three-edge aperture curtain, excluding the edge nearest the clamp.
    perimeter=spec['port_width_m']*float(mode(s1/L))+2*intphi
    omega=math.sqrt(k/m)
    return dict(m_kg=m,k_N_m=k,c_Ns_m=2*spec['damping_ratio']*math.sqrt(m*k),
        omega_rad_s=omega,f1_Hz=omega/(2*math.pi),Aeff_per_reed_m2=aeff,
        Aseat_total_m2=spec['count']*spec['port_width_m']*spec['port_length_m'],
        curtain_per_tip_per_reed_m=perimeter,
        mass_full_per_reed_kg=rho*b*t*L,
        stress_per_tip_Pa_m=E*t/2*float(mode(0,2))/L**2,
        preload_force_per_reed_N=spec['preload_pressure_Pa']*aeff,
        static_dp_for_stop_Pa=spec['preload_pressure_Pa']+k*spec['stop_lift_m']/aeff,
        tip_for_seat_limited_area_m=spec['port_width_m']*spec['port_length_m']/perimeter,
        curtain_to_seat_at_stop=min(1,perimeter*spec['stop_lift_m']/(spec['port_width_m']*spec['port_length_m'])),
        modal_mass_fraction=mu)

def fem_frequency(spec,material,ne):
    L=spec['free_length_m']/ne; b=spec['width_m'];t=spec['thickness_m']
    ei=material['E_Pa']*b*t**3/12; ml=material['rho_kg_m3']*b*t
    ke=ei/L**3*np.array([[12,6*L,-12,6*L],[6*L,4*L*L,-6*L,2*L*L],[-12,-6*L,12,-6*L],[6*L,2*L*L,-6*L,4*L*L]])
    me=ml*L/420*np.array([[156,22*L,54,-13*L],[22*L,4*L*L,13*L,-3*L*L],[54,13*L,156,-22*L],[-13*L,-3*L*L,-22*L,4*L*L]])
    K=np.zeros((2*(ne+1),)*2);M=K.copy()
    for i in range(ne):
        ix=np.arange(2*i,2*i+4);K[np.ix_(ix,ix)]+=ke;M[np.ix_(ix,ix)]+=me
    w2=eigh(K[2:,2:],M[2:,2:],subset_by_index=[0,0])[0][0]
    return math.sqrt(w2)/(2*math.pi)

def analytical(q0,v0,tau,force,c):
    alpha=c['c_Ns_m']/(2*c['m_kg']); w=c['omega_rad_s']
    wd=math.sqrt(w*w-alpha*alpha); qe=force/c['k_N_m']
    co=np.cos(wd*tau);si=np.sin(wd*tau);ex=np.exp(-alpha*tau)
    # Stable displacement increment near an impact: avoid qeq-qeq cancellation.
    one_minus=-np.expm1(-alpha*tau)-ex*(-2*np.sin(wd*tau/2)**2+alpha/wd*si)
    q=q0+(qe-q0)*one_minus+v0*ex*si/wd
    v=ex*(v0*co-(alpha*v0+w*w*(q0-qe))/wd*si)
    return q,v

def flux(q,dp,spec,c,gas,p_upstream_Pa=None,p_downstream_Pa=None):
    area=np.minimum(c['Aseat_total_m2'],np.maximum(q,0)*spec['count']*c['curtain_per_tip_per_reed_m'])+spec['leakage_area_total_m2']
    pu=gas['p_ambient_Pa'] if p_upstream_Pa is None else p_upstream_Pa
    pd=gas['p_ambient_Pa']-dp if p_downstream_Pa is None else p_downstream_Pa
    pup=pu if dp>=0 else pd
    tup=gas['T_ambient_K'] if dp>=0 else gas['T_chamber_K']
    rho=pup/(gas['R_J_kgK']*tup)
    Q=spec['discharge_coefficient']*area*np.sign(dp)*math.sqrt(2*abs(dp)/rho)
    mdot=rho*Q;cp=gas['gamma']*gas['R_J_kgK']/(gas['gamma']-1)
    return Q,mdot,mdot*cp*tup

def integrate(spec,mat,gas,forcing,tend,dtrequested,period=None,boundary_pressure=None):
    c=coefficients(spec,mat);n=spec['count'];stop=spec['stop_lift_m']
    if period:
        nper=round(period/dtrequested);dt=period/nper;nsteps=round(tend/period)*nper
    else:
        nsteps=round(tend/dtrequested);dt=tend/nsteps;nper=None
    # cumulative work, viscous loss, contact loss, signed mass, positive mass,
    # reverse mass magnitude, enthalpy, flow dissipation, swept volume.
    q=0.0;v=0.0;acc=np.zeros(9);rows=[];impacts=0;contact_events=[]
    E0=0.0;max_error=0.0
    for step in range(nsteps+1):
        time=step*dt;dp=float(forcing(time))
        pu,pd=boundary_pressure(time) if boundary_pressure else (gas['p_ambient_Pa'],gas['p_ambient_Pa']-dp)
        Q,mdot,Hdot=flux(q,dp,spec,c,gas,pu,pd)
        en=n*(.5*c['m_kg']*v*v+.5*c['k_N_m']*q*q+c['preload_force_per_reed_N']*q)
        err=en-E0-acc[0]+acc[1]+acc[2]
        max_error=max(max_error,abs(err))
        rows.append([time,dp,q,v,Q,mdot,Hdot,en,*acc,err,n*c['Aeff_per_reed_m2']*v,pu,pd,gas['T_ambient_K'],gas['T_chamber_K']])
        if step==nsteps: break
        dpm=float(forcing(time+dt/2));fp=c['Aeff_per_reed_m2']*dpm
        pum,pdm=boundary_pressure(time+dt/2) if boundary_pressure else (gas['p_ambient_Pa'],gas['p_ambient_Pa']-dpm)
        force=fp-c['preload_force_per_reed_N'];remaining=dt;elapsed=0.0
        for collision in range(64):
            held=(q<=1e-15 and v==0 and force<=0) or (q>=stop-1e-15 and v==0 and force>=c['k_N_m']*stop)
            hit=None;seg=remaining
            if not held:
                qe,ve=analytical(q,v,remaining,force,c)
                # dt is much smaller than a quarter natural period; prove it.
                if remaining*c['omega_rad_s']>=math.pi/4: raise RuntimeError('step too large for contact bracket')
                if qe<0:hit=0.0
                elif qe>stop:hit=stop
                if hit is not None:
                    def crossing(tau):return float(analytical(q,v,tau,force,c)[0])-hit
                    eps=min(remaining*1e-7,1e-12)
                    if q==hit:
                        # ignore the starting root when moving into the interval.
                        seg=brentq(crossing,eps,remaining,xtol=1e-15)
                    else:seg=brentq(crossing,0,remaining,xtol=1e-15)
            taus=(GL_X+1)*seg/2
            if held:
                qs=np.full_like(taus,q);vs=np.zeros_like(taus);q1,v1=q,v
            else:
                qs,vs=analytical(q,v,taus,force,c);q1,v1=map(float,analytical(q,v,seg,force,c))
            qs=np.clip(qs,0,stop)
            Qs,ms,hs=flux(qs,dpm,spec,c,gas,pum,pdm)
            integ=lambda vals: float(np.dot(GL_W,vals)*seg/2)
            acc[0]+=n*fp*(q1-q)
            acc[1]+=n*c['c_Ns_m']*integ(vs*vs)
            acc[3]+=integ(ms);acc[4]+=integ(np.maximum(ms,0));acc[5]+=integ(np.maximum(-ms,0))
            acc[6]+=integ(hs);acc[7]+=integ(dpm*Qs)
            acc[8]+=n*c['Aeff_per_reed_m2']*(q1-q)
            q,v=q1,v1;remaining-=seg;elapsed+=seg
            if hit is None or held:break
            q=hit
            rebound=-spec['restitution']*v
            if abs(rebound)<CONTACT_CAPTURE_VELOCITY_M_S:rebound=0.0
            loss=n*.5*c['m_kg']*(v*v-rebound*rebound)
            acc[2]+=loss;impacts+=1
            contact_events.append([time+elapsed,hit,v,rebound,loss,dt])
            v=rebound
            if remaining<=1e-15:break
        else:raise RuntimeError('contact iteration overflow')
    a=np.asarray(rows)
    # Drop the first half only for periodic benchmark statistics, never for
    # total conservation and event counts. Entire finite network transient kept.
    start=(len(a)-1)//2 if period else 0
    w=a[start:]; dledger=a[-1,8:17]-a[start,8:17]
    gross=abs(acc[0])+acc[1]+acc[2]+max(a[:,7])+1e-30
    massres=abs(acc[3]-acc[4]+acc[5])/(acc[4]+acc[5]+1e-30)
    hcp=gas['gamma']*gas['R_J_kgK']/(gas['gamma']-1)*gas['T_ambient_K']
    # Normalize a signed conservation residual by gross transported enthalpy;
    # the nearly cancelling net flux is not a meaningful numerical scale.
    hres=abs(acc[6]-acc[3]*hcp)/((acc[4]+acc[5])*hcp+1e-30) if gas['T_ambient_K']==gas['T_chamber_K'] else None
    summary=dict(actual_dt_s=dt,steps=nsteps,coefficients=c,peak_tip_m=float(w[:,2].max()),
        rms_tip_m=float(math.sqrt(np.mean(w[:,2]**2))),max_tip_over_length=float(w[:,2].max()/spec['free_length_m']),
        peak_modal_root_bending_Pa=float(w[:,2].max()*c['stress_per_tip_Pa_m']),
        retained_mass_net_kg=float(dledger[3]),retained_mass_in_kg=float(dledger[4]),retained_mass_reverse_kg=float(dledger[5]),
        retained_reverse_fraction=float(dledger[5]/(dledger[4]+1e-30)),retained_enthalpy_net_J=float(dledger[6]),
        work_pressure_total_J=float(acc[0]),damping_dissipation_total_J=float(acc[1]),contact_dissipation_total_J=float(acc[2]),
        flow_dissipation_total_J=float(acc[7]),swept_volume_net_m3=float(acc[8]),contact_events=impacts,
        energy_max_absolute_residual_J=max_error,energy_relative_residual=max_error/gross,
        signed_mass_ledger_relative_residual=massres,enthalpy_ledger_relative_residual=hres,
        min_tip_m=float(a[:,2].min()),max_tip_m=float(a[:,2].max()),
        pressure_difference_min_Pa=float(a[:,1].min()),pressure_difference_max_Pa=float(a[:,1].max()),
        model_status='ONE_WAY_PRESSURE_DRIVEN_NOT_FSI')
    cycles=[]
    if nper:
        for i in range(nsteps//nper):
            j0=i*nper;j1=(i+1)*nper;ds=a[j1,8:17]-a[j0,8:17]
            cycles.append(dict(cycle=i+1,t0_s=float(a[j0,0]),t1_s=float(a[j1,0]),
                pressure_work_J=float(ds[0]),damping_loss_J=float(ds[1]),contact_loss_J=float(ds[2]),
                mass_net_kg=float(ds[3]),mass_in_kg=float(ds[4]),mass_reverse_kg=float(ds[5]),
                enthalpy_net_J=float(ds[6]),flow_loss_J=float(ds[7]),swept_volume_m3=float(ds[8]),
                mechanical_energy_change_J=float(a[j1,7]-a[j0,7]),
                energy_residual_J=float(a[j1,7]-a[j0,7]-ds[0]+ds[1]+ds[2])))
    return summary,a,cycles,contact_events

HEADERS=['time_s','delta_p_upstream_minus_downstream_Pa','tip_lift_m','tip_velocity_m_s','Q_into_chamber_m3_s','mdot_into_chamber_kg_s','Hdot_into_chamber_W','mechanical_energy_J','pressure_work_cum_J','damping_loss_cum_J','contact_loss_cum_J','mass_net_cum_kg','mass_in_cum_kg','mass_reverse_cum_kg','enthalpy_net_cum_J','flow_loss_cum_J','swept_volume_cum_m3','energy_residual_J','swept_volume_rate_m3_s','p_upstream_absolute_Pa','p_downstream_absolute_Pa','T_upstream_assumed_K','T_downstream_assumed_K']

def write_csv(path,headers,rows):
    with pathlib.Path(path).open('w',newline='') as f:
        out=csv.writer(f);out.writerow(headers);out.writerows(rows)

def main():
    ap=argparse.ArgumentParser();here=pathlib.Path(__file__).resolve().parent.parent
    ap.add_argument('--input',type=pathlib.Path,default=here/'inputs/valve_model.json')
    ap.add_argument('--shared',type=pathlib.Path);ap.add_argument('--network-csv',type=pathlib.Path)
    ap.add_argument('--network-upstream-column',default='seat_upstream_p_prime_Pa')
    ap.add_argument('--network-downstream-column',default='seat_downstream_p_prime_Pa')
    ap.add_argument('--network-upstream-temperature-column',default='valve_upstream_T_K')
    ap.add_argument('--network-downstream-temperature-column',default='valve_downstream_T_K')
    ap.add_argument('--network-interfaces',type=pathlib.Path)
    ap.add_argument('--network-pressure-kind',choices=['perturbation','absolute'],default='perturbation')
    ap.add_argument('--network-time-column',default='time_s')
    ap.add_argument('--out',type=pathlib.Path,default=here/'results')
    args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    cfg=json.loads(args.input.read_text())
    if args.shared:
        shared=json.loads(args.shared.read_text())
        if cfg!=shared['valve']:raise ValueError('local valve input differs from authoritative shared snapshot')
        cfg=shared['valve']
        a=shared['system']['ambient'];g=cfg['gas']
        for key,value in [('p0_Pa',g['p_ambient_Pa']),('T0_K',g['T_ambient_K']),('R_J_kgK',g['R_J_kgK']),('gamma',g['gamma'])]:
            if a[key]!=value:raise ValueError('shared gas mismatch:'+key)
    base=cfg['baseline'];gas=cfg['gas'];mat=cfg['material'];bench=cfg['benchmark']
    sourcefiles=sorted((here/'sources').glob('*'))
    manifest=dict(input_sha256=sha(args.input),solver_sha256=sha(__file__),shared_sha256=sha(args.shared) if args.shared else None,
        shared_path=str(args.shared) if args.shared else None,network_sha256=sha(args.network_csv) if args.network_csv else None,
        network_path=str(args.network_csv) if args.network_csv else None,network_upstream_column=args.network_upstream_column,
        network_downstream_column=args.network_downstream_column,network_pressure_kind=args.network_pressure_kind,
        network_temperature_columns=[args.network_upstream_temperature_column,args.network_downstream_temperature_column],
        network_interfaces_path=str(args.network_interfaces) if args.network_interfaces else None,
        network_interfaces_sha256=sha(args.network_interfaces) if args.network_interfaces else None,
        contact_capture_velocity_m_s=CONTACT_CAPTURE_VELOCITY_M_S,
        python=platform.python_version(),numpy=np.__version__,sources={p.name:sha(p) for p in sourcefiles if p.is_file()},
        scope='conditional numerical screening; pressure imposed, flux diagnostic, no engine feedback')
    manifest['frozen_bundle_sha256']=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    (args.out/'input_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    models={'baseline':base}|{k:base|v for k,v in cfg['alternatives'].items()}
    modal={k:coefficients(v,mat) for k,v in models.items()}
    spatial=[];exact=modal['baseline']
    for ngrid in [17,33,65,129,257]:
        rr=np.linspace(0,1,ngrid);L=base['free_length_m'];b=base['width_m'];t=base['thickness_m']
        m=mat['rho_kg_m3']*b*t*L*simpson(mode(rr)**2,x=rr)
        k=mat['E_Pa']*b*t**3/12/L**3*simpson(mode(rr,2)**2,x=rr)
        spatial.append(dict(points=ngrid,m_relative_error=abs(m/exact['m_kg']-1),k_relative_error=abs(k/exact['k_N_m']-1)))
    fem=[dict(elements=ne,f1_Hz=fem_frequency(base,mat,ne)) for ne in [4,8,16,32]]
    for x in fem:x['relative_error']=abs(x['f1_Hz']/exact['f1_Hz']-1)
    f=bench['frequency_Hz'];period=1/f;tend=bench['cycles']/f
    forcing=lambda t:bench['pressure_difference_amplitude_Pa']*math.sin(2*math.pi*f*t)
    results={};curves={}
    for dt in bench['requested_steps_s']:
        name=f'benchmark_baseline_dt{round(dt*1e6)}us'
        s,a,cycles,events=integrate(base,mat,gas,forcing,tend,dt,period)
        results[name]=s;curves[name]=a
        write_csv(args.out/(name+'.csv'),HEADERS,a)
        write_csv(args.out/(name+'_cycles.csv'),list(cycles[0]),[list(x.values()) for x in cycles])
        write_csv(args.out/(name+'_contacts.csv'),['time_s','boundary_lift_m','preimpact_velocity_m_s','postimpact_velocity_m_s','loss_J','nominal_step_s'],events)
    reference_dt=bench['requested_steps_s'][-1]
    for name,spec in models.items():
        if name=='baseline':continue
        s,a,cycles,events=integrate(spec,mat,gas,forcing,tend,reference_dt,period);results['alternative_'+name]=s
        write_csv(args.out/('alternative_'+name+'.csv'),HEADERS,a)
        write_csv(args.out/('alternative_'+name+'_cycles.csv'),list(cycles[0]),[list(x.values()) for x in cycles])
        write_csv(args.out/('alternative_'+name+'_contacts.csv'),['time_s','boundary_lift_m','preimpact_velocity_m_s','postimpact_velocity_m_s','loss_J','nominal_step_s'],events)
    for key,values in cfg['sensitivity'].items():
        for value in values:
            name=f'sensitivity_{key}_{value:g}'
            s,a,cycles,events=integrate(base|{key:value},mat,gas,forcing,tend,reference_dt,period);results[name]=s
            write_csv(args.out/(name+'.csv'),HEADERS,a)
            write_csv(args.out/(name+'_cycles.csv'),list(cycles[0]),[list(x.values()) for x in cycles])
            write_csv(args.out/(name+'_contacts.csv'),['time_s','boundary_lift_m','preimpact_velocity_m_s','postimpact_velocity_m_s','loss_J','nominal_step_s'],events)
    if args.network_csv:
        trace=np.genfromtxt(args.network_csv,delimiter=',',names=True)
        tt=trace[args.network_time_column];ppup=trace[args.network_upstream_column];ppdn=trace[args.network_downstream_column]
        if tt[0]!=0 or np.any(np.diff(tt)<=0):raise ValueError('network requires monotonic time starting at0')
        # This frozen cold-air model has constant local temperatures. Reject a
        # different/hot trace rather than silently treating gas as cold air.
        if not np.allclose(trace[args.network_upstream_temperature_column],gas['T_ambient_K'],rtol=0,atol=1e-10):raise ValueError('network upstream temperature differs from frozen reference')
        if not np.allclose(trace[args.network_downstream_temperature_column],gas['T_chamber_K'],rtol=0,atol=1e-10):raise ValueError('network downstream temperature differs from frozen reference')
        offset=gas['p_ambient_Pa'] if args.network_pressure_kind=='perturbation' else 0.
        networkboundary=lambda t:(float(np.interp(t,tt,ppup))+offset,float(np.interp(t,tt,ppdn))+offset)
        networkforce=lambda t:float(np.interp(t,tt,ppup)-np.interp(t,tt,ppdn))
        for dt in bench['requested_steps_s']:
            name=f'network_oneway_baseline_dt{round(dt*1e6)}us'
            s,a,_,events=integrate(base,mat,gas,networkforce,float(tt[-1]),dt,boundary_pressure=networkboundary)
            results[name]=s;curves[name]=a
            write_csv(args.out/(name+'.csv'),HEADERS,a)
            write_csv(args.out/(name+'_contacts.csv'),['time_s','boundary_lift_m','preimpact_velocity_m_s','postimpact_velocity_m_s','loss_J','nominal_step_s'],events)
    gates={}
    tol=cfg['predeclared_gates']
    gates['energy_ledger']={'status':'PASS' if all(x['energy_relative_residual']<=tol['energy_relative_residual_max'] for x in results.values()) else 'FAIL','max_residual':max(x['energy_relative_residual'] for x in results.values())}
    gates['signed_flux_ledger']={'status':'PASS' if all(x['signed_mass_ledger_relative_residual']<=tol['interface_mass_enthalpy_relative_residual_max'] and x['enthalpy_ledger_relative_residual']<=tol['interface_mass_enthalpy_relative_residual_max'] for x in results.values()) else 'FAIL','definition':'same signed flux enters one reservoir and leaves other; prescribed reservoirs, not chamber continuity validation'}
    gates['spatial_modal']={'status':'PASS' if max(spatial[-1]['m_relative_error'],spatial[-1]['k_relative_error'])<tol['spatial_modal_relative_difference_max'] else 'FAIL','max_error':max(spatial[-1]['m_relative_error'],spatial[-1]['k_relative_error'])}
    gates['beam_fem']={'status':'PASS' if fem[-1]['relative_error']<tol['fem_first_frequency_relative_error_max'] else 'FAIL','error':fem[-1]['relative_error']}
    for family in ['benchmark_baseline','network_oneway_baseline']:
        keys=[f'{family}_dt{round(dt*1e6)}us' for dt in bench['requested_steps_s']]
        if keys[-1] not in results:continue
        # Metrics with zero values use an absolute engineering-independent numerical floor.
        comparisons=[]
        for key in keys[:-1]:
            dif={metric:abs(results[key][metric]-results[keys[-1]][metric])/max(abs(results[keys[-1]][metric]),floor) for metric,floor in [('rms_tip_m',1e-9),('retained_mass_in_kg',1e-12),('retained_mass_reverse_kg',1e-12),('contact_dissipation_total_J',1e-10)]}
            comparisons.append({'case':key,'relative_differences':dif})
        maxdif=max(max(x['relative_differences'].values()) for x in comparisons)
        gates[family+'_time']={'status':'PASS' if maxdif<=tol['time_refinement_metric_relative_difference_max'] else 'FAIL','max_difference':maxdif,'comparisons':comparisons}
        qrat=results[keys[-1]]['max_tip_over_length']
        gates[family+'_linear_deformation']={'status':'PASS' if qrat<=tol['linear_mode_tip_over_length_max'] else 'FAIL','tip_over_length':qrat,'limit':tol['linear_mode_tip_over_length_max']}
    gates['hot_fatigue']={'status':'INSUFFICIENT','reason':tol['hot_fatigue_release']}
    gates['self_running_FSI']={'status':'INSUFFICIENT','reason':tol['self_running_FSI']}
    gates['coupled_network_validation']={'status':'INSUFFICIENT','reason':'A fixed-open seat pressure drives C one-way; C moving-reed mass/enthalpy/swept-volume/work do not feed back to A; no coupled FSI validation'}
    gates['physical_flow_calibration']={'status':'INSUFFICIENT','reason':'Cd, leakage, damping, restitution, preload and temperature unmeasured for this cassette'}
    output=dict(manifest=manifest,modal=modal,spatial=spatial,beam_fem=fem,cases=results,gates=gates)
    (args.out/'summary.json').write_text(json.dumps(output,indent=2)+'\n')
    flat=[]
    fields=['case','f1_Hz','peak_tip_m','rms_tip_m','peak_modal_root_bending_Pa','retained_mass_in_kg','retained_mass_reverse_kg','retained_reverse_fraction','work_pressure_total_J','damping_dissipation_total_J','contact_dissipation_total_J','contact_events','energy_relative_residual']
    for name,s in results.items():flat.append([name,s['coefficients']['f1_Hz'],*[s[k] for k in fields[2:]]])
    write_csv(args.out/'case_comparison.csv',fields,flat)
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axs=plt.subplots(3,1,figsize=(9,8),sharex=True)
    for name,a in curves.items():
        if name.endswith('dt10us'):
            axs[0].plot(a[:,0],a[:,1],label=name);axs[1].plot(a[:,0],a[:,2]*1e3,label=name);axs[2].plot(a[:,0],a[:,5],label=name)
    for ax,label in zip(axs,['Imposed delta p [Pa]','Tip lift [mm]','Signed mass into chamber [kg/s]']):
        ax.set_ylabel(label);ax.grid(alpha=.25);ax.legend(fontsize=7)
    axs[-1].set_xlabel('Time [s]');fig.suptitle('One-way reed numerical diagnostics; not engine operating prediction')
    fig.tight_layout();fig.savefig(args.out/'reed_response.png',dpi=160);plt.close(fig)
    print(json.dumps({'frozen_bundle_sha256':manifest['frozen_bundle_sha256'],'modal_baseline':modal['baseline'],'gates':gates},indent=2))

if __name__=='__main__':main()
