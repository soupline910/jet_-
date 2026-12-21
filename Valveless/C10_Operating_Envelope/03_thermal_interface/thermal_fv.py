#!/usr/bin/env python3
"""Conditional 1D conjugate lance thermal model. Not a hot assembly rating.

Metal/block energy: C dT/dt = L(k,T) T + s_mount + q_external - q_fuel.
Fuel uses exact constant-wall cell NTU transfer at positive prescribed mean flow.
Backward Euler, converged quasi-Newton radiation and temperature-dependent k.
No pressure/combustion/reversal closure. All geometric/heat BCs are assumptions.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,resource,time,traceback
from pathlib import Path
import numpy as np
from scipy.linalg import solve

ROOT=Path(__file__).resolve().parent
SIGMA=5.670374419e-8

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def json_default(value):
    """Preserve computed values when encoding NumPy scalars/arrays."""
    if isinstance(value,np.generic):return value.item()
    if isinstance(value,np.ndarray):return value.tolist()
    raise TypeError(f'{type(value).__name__} is not JSON serializable')

def json_text(value,**options):
    return json.dumps(value,default=json_default,allow_nan=False,**options)

def linear_increment(J,residual):
    """Solve active heat balances; an isolated steady temperature has no equation.

    Holding the increment of a fully isolated zero-power node at zero removes a
    free constant only. It does not add a heat sink or an ambient clamp.
    """
    isolated=np.all(J==0.,axis=1)&np.all(J==0.,axis=0)
    if np.any(np.abs(residual[isolated])>1e-12):
        raise ValueError('isolated steady node has nonzero power')
    active=~isolated;delta=np.zeros_like(residual)
    if np.any(active):delta[active]=solve(J[np.ix_(active,active)],-residual[active],assume_a='gen',check_finite=False)
    return delta

def mesh(p,dx):
    lc,lh=p['cold_length_m'],p['exposed_length_m']
    nc=max(1,math.ceil(lc/dx));nh=max(1,math.ceil(lh/dx))
    widths=np.r_[np.full(nc,lc/nc),np.full(nh,lh/nh)]
    faces=np.r_[0.,np.cumsum(widths)]
    x=(faces[:-1]+faces[1:])/2
    hot=np.arange(len(x))>=nc
    As=math.pi*(p['OD_m']**2-p['ID_m']**2)/4
    Ao=math.pi*p['OD_m']*widths
    if p['endface_hot_transfer']:Ao[-1]+=As
    cap=np.r_[p['rho_metal_kg_m3']*p['cp_metal_J_kgK']*As*widths,p['block_capacity_J_K']]
    return {'w':widths,'x':x,'n':len(x),'nc':nc,'hot':hot,'As':As,'Ao':Ao,'C':cap}

def k_values(T,p):
    if p['k_mode']=='constant':return np.full_like(T,p['k_constant_W_mK'])
    # Above/below the manufacturer's tabulated k range this is a numerical clamp,
    # explicitly flagged in results; it is not a certified high-temperature value.
    return np.interp(T,p['k_table_K'],p['k_table_W_mK'])

def conduction(T,p,m,wall_K,tip_dirichlet=None):
    n=m['n'];k=k_values(T[:n],p);w=m['w'];As=m['As']
    L=np.zeros((n+1,n+1));s=np.zeros(n+1);shell_g=np.zeros(n+1)
    def pair(i,j,g):
        L[i,i]-=g;L[j,j]-=g;L[i,j]+=g;L[j,i]+=g
    for i in range(n-1):
        gl=2*k[i]*As/w[i];gr=2*k[i+1]*As/w[i+1]
        gs=p['shell_contact_W_K'] if i==m['nc']-1 else 0.
        den=gl+gr+gs;pair(i,i+1,gl*gr/den)
        for j,g in [(i,gl*gs/den),(i+1,gr*gs/den)]:
            L[j,j]-=g;s[j]+=g*wall_K;shell_g[j]+=g
    # Finite upstream joint; the block is never a prescribed cold-temperature sink.
    gj=p['block_joint_W_K']
    if gj>0:pair(0,n,1/(w[0]/(2*k[0]*As)+1/gj))
    if tip_dirichlet is not None:
        g=2*k[-1]*As/w[-1];L[n-1,n-1]-=g;s[n-1]+=g*tip_dirichlet
    return L,s,shell_g

def fuel_operator(p,m,mdot):
    """q_to_fuel = H @ [Tmetal,Tblock] + b. Exact cell NTU heat exchange."""
    n=m['n'];H=np.zeros((n+1,n+1));b=np.zeros(n+1)
    if mdot<=0:return H,b,np.zeros(n+1),p['inlet_fuel_K']
    mc=mdot*p['fuel_cp_J_kgK'];ab=math.exp(-p['block_internal_UA_W_K']/mc)
    coeff=np.zeros(n+1);coeff[n]=1-ab;constant=ab*p['inlet_fuel_K']
    H[n,n]=mc*(1-ab);b[n]=-mc*(1-ab)*p['inlet_fuel_K']
    for i,wi in enumerate(m['w']):
        ai=math.exp(-p['h_internal_W_m2K']*math.pi*p['ID_m']*wi/mc)
        gi=mc*(1-ai)
        H[i,:]-=gi*coeff;H[i,i]+=gi;b[i]=-gi*constant
        coeff*=ai;coeff[i]+=1-ai;constant*=ai
    return H,b,coeff,constant

def environment(p,m,t):
    """Absolute temperatures: gas convection and radiating solid wall are distinct."""
    on=t<=p['on_s'];decay=1. if on else math.exp(-(t-p['on_s'])/p['cooling_tau_s'])
    Ta=p['ambient_K'];n=m['n'];hot=m['hot']
    Trad=Ta+(p['radiating_wall_K']-Ta)*decay
    Tmount=Ta+(p['mount_wall_K']-Ta)*decay
    h=np.where(hot,p['h_hot_W_m2K'] if on else p['h_hot_off_W_m2K'],p['h_cold_W_m2K'])
    Tg=np.where(hot,p['hot_gas_K'] if on else Ta,Ta)
    view=np.where(hot,1.,p['cold_hot_view_factor'])
    hA=np.r_[h*m['Ao'],p['block_h_W_m2K']*p['block_area_m2']]
    conv_source=np.r_[h*m['Ao']*Tg,p['block_h_W_m2K']*p['block_area_m2']*Ta]
    radcoef=np.r_[p['emissivity_tube']*SIGMA*m['Ao'],p['block_emissivity']*SIGMA*p['block_area_m2']]
    radsource=np.r_[view*Trad**4+(1-view)*Ta**4,p['block_hot_view_factor']*Trad**4+(1-p['block_hot_view_factor'])*Ta**4]
    return hA,conv_source,radcoef,radsource,Tmount,on

def simulate(p,dx=.005,dt=1.,end=None,uniform_override=False,tip_dirichlet=None,steady=False):
    started=time.monotonic()
    m=mesh(p,dx);n=m['n'];C=m['C'];end=p['end_s'] if end is None else end
    T=np.full(n+1,p['initial_K']);initial=T.copy();logs=[];profiles={}
    H_on,b_on,outc_on,outb_on=fuel_operator(p,m,p['mass_flow_kg_s'])
    H_off,b_off,outc_off,outb_off=fuel_operator(p,m,0.)
    cumulative_in=0.;cumulative_abs=0.;max_step_abs=0.;max_step_rel=0.;max_gas_rel=0.;max_iter=0;max_residual=0.
    Tmin=min(p['initial_K'],p['inlet_fuel_K'],p['ambient_K'])
    Tmax=max(p['initial_K'],p['inlet_fuel_K'],p['ambient_K'],p['hot_gas_K'],p['radiating_wall_K'],p['mount_wall_K'],tip_dirichlet or 0.)
    extrema_violation=0.;min_temperature=float(min(T));max_temperature=float(max(T))
    maxblock=T[-1];maxblock_t=0.;maxtube=max(T[:-1]);maxfuel=None
    count=1 if steady else int(round(end/dt))
    if not steady and (abs(count*dt-end)>1e-9 or abs(round(p['on_s']/dt)*dt-p['on_s'])>1e-9):
        raise ValueError('dt must divide end and on/off event times exactly')
    for step in range(1,count+1):
        now=time.monotonic()
        if now-started>p.get('_case_wall_s_limit',1800.) or now>p.get('_campaign_deadline',math.inf):
            raise TimeoutError(f"thermal runtime gate reached in {p.get('id')} at accepted step {step-1}")
        if step>p.get('_accepted_step_limit',math.inf):
            raise RuntimeError('pilot accepted-step gate exceeded')
        t=end if steady else step*dt;tm=t if steady else t-dt/2
        hA,conv,radcoef,radsource,Tmount,on=environment(p,m,tm)
        if uniform_override:
            # Uniform convection benchmark; block decoupled and adiabatic.
            hA[:n]=p['h_hot_W_m2K']*math.pi*p['OD_m']*m['w']
            conv[:n]=hA[:n]*p['hot_gas_K'];hA[n]=0.;conv[n]=0.;radcoef[:]=0.
        H,b,outc,outb=(H_on,b_on,outc_on,outb_on) if on else (H_off,b_off,outc_off,outb_off)
        capacity=np.zeros(n+1) if steady else C/dt;old=T.copy();new=T.copy()
        for iteration in range(1,41):
            L,s,sg=conduction(new,p,m,Tmount,tip_dirichlet)
            external=conv-hA*new+radcoef*(radsource-new**4)
            qfuel=H@new+b
            R=capacity*(new-old)-L@new-s-external+qfuel
            if np.max(np.abs(R))<1e-8:break
            J=np.diag(capacity+hA+4*radcoef*new**3)-L+H
            delta=linear_increment(J,R)
            # positivity damping is only a solver guard; physical extrema are checked separately.
            a=1.
            while np.min(new+a*delta)<=1.:a*=.5
            new+=a*delta
        else:raise RuntimeError(f"Newton failed {p.get('id')} t={t}: {max(abs(R))}")
        T=new;max_iter=max(max_iter,iteration);max_residual=max(max_residual,float(max(abs(R))))
        if not np.all(np.isfinite(T)):raise RuntimeError('nonfinite temperature')
        min_temperature=min(min_temperature,float(min(T)));max_temperature=max(max_temperature,float(max(T)))
        extrema_violation=max(extrema_violation,Tmin-float(min(T)),float(max(T))-Tmax)
        L,s,sg=conduction(T,p,m,Tmount,tip_dirichlet)
        qconv=conv-hA*T;qrad=radcoef*(radsource-T**4);external=qconv+qrad;qfuel=H@T+b
        shell=float(np.sum(sg*(Tmount-T)))
        tip=0. if tip_dirichlet is None else float(np.sum(L@T+s)-shell)
        Qin=float(external.sum()+shell+tip-qfuel.sum())
        # Sensible stored energy; no absolute-temperature reservoir is inserted.
        E=float(C@(T-initial));change=float(C@(T-old))
        if not steady:
            absolute_step=dt*(float(np.sum(abs(qconv))+np.sum(abs(qrad))+np.sum(abs(qfuel)))+abs(shell)+abs(tip))
            cumulative_in+=dt*Qin;cumulative_abs+=absolute_step
            max_step_abs=max(max_step_abs,abs(change-dt*Qin))
            max_step_rel=max(max_step_rel,abs(change-dt*Qin)/max(1.,absolute_step))
        fuel_out=float(outc@T+outb) if on and p['mass_flow_kg_s']>0 else None
        if fuel_out is not None:
            qbulk=p['mass_flow_kg_s']*p['fuel_cp_J_kgK']*(fuel_out-p['inlet_fuel_K'])
            max_gas_rel=max(max_gas_rel,abs(qbulk-qfuel.sum())/max(1.,abs(qbulk)))
            maxfuel=fuel_out if maxfuel is None else max(maxfuel,fuel_out)
        if T[-1]>maxblock:maxblock=float(T[-1]);maxblock_t=t
        maxtube=max(maxtube,float(max(T[:n])))
        logs.append([t,float(T[-1]),float(min(T[:n])),float(max(T[:n])),fuel_out,float(external.sum()),shell,float(qfuel.sum()),E,cumulative_in,E-cumulative_in,iteration,float(qconv.sum()),float(qrad.sum()),change-dt*Qin if not steady else None])
        if abs(t-p['on_s'])<1e-8 or abs(t-end)<1e-8:profiles[f't{t:g}']=T.copy()
    deltaE=float(C@(T-initial));rel=abs(deltaE-cumulative_in)/max(1.,cumulative_abs)
    # h_rad <= 4 eps sigma T_max^3 used only as a through-wall lumping diagnostic.
    wall_thickness=(p['OD_m']-p['ID_m'])/2
    h_rad=4*p['emissivity_tube']*SIGMA*max(maxtube,p['radiating_wall_K'])**3
    Bi=(max(p['h_hot_W_m2K'],p['h_cold_W_m2K'])+p['h_internal_W_m2K']+h_rad)*wall_thickness/min(p['k_table_W_mK'])
    # Ideal-gas cold residence estimate at 3barabs; actual pressure/density not supplied.
    volume=math.pi*p['ID_m']**2/4*sum(m['w']);rho_ref=300000/(188.56*p['inlet_fuel_K'])
    residence=None if p['mass_flow_kg_s']<=0 else rho_ref*volume/p['mass_flow_kg_s']
    at600=next((row for row in logs if abs(row[0]-p['on_s'])<1e-8),None)
    summary={"id":p.get('id','benchmark'),"kind":p.get('kind'),"steady":steady,"cells":n,"dx_target_m":dx,"dt_s":dt,"cold_length_m":p['cold_length_m'],"total_length_m":p['cold_length_m']+p['exposed_length_m'],"ID_m":p['ID_m'],"OD_m":p['OD_m'],"mass_flow_kg_s":p['mass_flow_kg_s'],"block_peak_K":maxblock,"block_peak_s":maxblock_t,"tube_peak_K":maxtube,"fuel_out_peak_on_K":maxfuel,"block_at600_K":None if at600 is None else at600[1],"fuel_out_at600_K":None if at600 is None else at600[4],"fuel_heat_at600_W":None if at600 is None else at600[7],"end_block_K":float(T[-1]),"conditional_cold_metal_screen":bool(maxblock<=p['screen_cold_metal_K']),"screen_is_component_rating":False,"hot_assembly_rating":"UNQUALIFIED","energy_cumulative_relative":None if steady else rel,"energy_step_max_abs_J":max_step_abs,"energy_step_max_relative":None if steady else max_step_rel,"energy_cumulative_abs_scale_J":cumulative_abs,"gas_energy_max_relative":max_gas_rel,"newton_max_iterations":max_iter,"newton_max_residual_W_per_node":max_residual,"extrema_violation_K":extrema_violation,"minimum_temperature_K":min_temperature,"maximum_temperature_K":max_temperature,"max_temperature_change_K":float(max(abs(T-initial))),"through_wall_Bi_diagnostic":float(Bi),"through_wall_lumped_scope":"approximation needs 2D/contact check if Bi>0.1; not assembly validation","k_above_table_used":bool(maxtube>max(p['k_table_K'])),"cold_residence_at3barabs_s":residence,"end_horizon_s":end,"on_horizon_s":p['on_s'],"accepted_steps":count,"wall_seconds":time.monotonic()-started,"actual_temperature_measurements":False}
    # A constant-k sensitivity does not use the interpolating/clamping operator.
    summary['k_above_table_used']=bool(p['k_mode']!='constant' and maxtube>max(p['k_table_K']))
    summary['k_below_table_used']=bool(p['k_mode']!='constant' and min_temperature<min(p['k_table_K']))
    summary['k_nonphysical_clamp_used']=bool(summary['k_above_table_used'] or summary['k_below_table_used'])
    summary['k_property_validation']='UNVALIDATED_CONSTANT_SENSITIVITY' if p['k_mode']=='constant' else 'NONPHYSICAL_NUMERICAL_CLAMP' if summary['k_nonphysical_clamp_used'] else 'TABULATED_INTERPOLATION_ONLY'
    return summary,logs,profiles,m,T

def analytic_checks(defaults,gates):
    checks={}
    p={**defaults,"id":"uniform","mass_flow_kg_s":0.,"shell_contact_W_K":0.,"h_hot_W_m2K":0.,"h_hot_off_W_m2K":0.,"h_cold_W_m2K":0.,"block_h_W_m2K":0.,"emissivity_tube":0.,"block_emissivity":0.,"initial_K":500.,"on_s":600.,"end_s":30.}
    s,_,_,_,T=simulate(p,dx=.01,dt=1.)
    checks['uniform']={"error_K":s['max_temperature_change_K'],"pass":bool(max(abs(T-500.))<=gates['uniform_K'])}
    p={**defaults};m=mesh(p,.005);H,b,co,con=fuel_operator(p,m,p['mass_flow_kg_s'])
    T=np.full(m['n']+1,600.);mc=p['mass_flow_kg_s']*p['fuel_cp_J_kgK']
    exact=600.+(p['inlet_fuel_K']-600.)*math.exp(-(p['block_internal_UA_W_K']+p['h_internal_W_m2K']*math.pi*p['ID_m']*sum(m['w']))/mc)
    e=abs(float(co@T+con)-exact)
    checks['internal_NTU']={"error_K":e,"pass":bool(e<=gates['internal_NTU_K'])}
    p={**defaults,"id":"lumped","mass_flow_kg_s":0.,"shell_contact_W_K":0.,"block_joint_W_K":0.,"block_h_W_m2K":0.,"emissivity_tube":0.,"block_emissivity":0.,"hot_gas_K":700.,"h_hot_W_m2K":50.,"end_s":120.,"on_s":600.,"endface_hot_transfer":False}
    s,log,_,m,_=simulate(p,dx=.01,dt=.25,uniform_override=True)
    tau=p['rho_metal_kg_m3']*p['cp_metal_J_kgK']*m['As']/(p['h_hot_W_m2K']*math.pi*p['OD_m'])
    e=max(abs(r[2]-(p['hot_gas_K']+(p['initial_K']-p['hot_gas_K'])*math.exp(-r[0]/tau))) for r in log)/(p['hot_gas_K']-p['initial_K'])
    checks['lumped_transient']={"max_relative_error":e,"time_constant_s":tau,"pass":bool(e<=gates['lumped_relative'])}
    p={**p,"id":"steadyfin","cold_length_m":.3,"exposed_length_m":.05,"h_hot_W_m2K":10.,"hot_gas_K":p['ambient_K'],"h_cold_W_m2K":10.,"k_mode":"constant","k_constant_W_mK":19.,"end_s":600.}
    s,_,_,m,T=simulate(p,dx=.0025,steady=True,uniform_override=True,tip_dirichlet=800.)
    beta=math.sqrt(10.*math.pi*p['OD_m']/(19.*m['As']));length=sum(m['w'])
    exact=p['ambient_K']+(800.-p['ambient_K'])*np.cosh(beta*m['x'])/math.cosh(beta*length)
    e=float(max(abs(T[:-1]-exact))/(800.-p['ambient_K']))
    checks['steady_fin']={"max_relative_error":e,"pass":bool(e<=gates['steady_fin_relative'])}
    return checks

def write_case(out,p,result):
    summary,log,profiles,m,T=result;summary={**summary,'id':p['id']};d=out/'raw';d.mkdir(parents=True,exist_ok=True)
    with (d/(p['id']+'.csv')).open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['time_s','block_metal_K','tube_min_K','tube_max_K','fuel_out_K_or_blank','external_net_W','mount_heat_W','fuel_heat_W','stored_sensible_change_J','net_integral_J','closure_J','newton_iterations','external_convection_W','external_radiation_W','step_closure_J_or_blank']);writer.writerows(log)
    np.savez_compressed(d/(p['id']+'_profiles.npz'),x_m=m['x'],cell_width_m=m['w'],**profiles)
    return summary

def numerical_gates(s,g):
    checks={
        'energy_cumulative':s['energy_cumulative_relative'] is None or s['energy_cumulative_relative']<=g['energy_relative'],
        'energy_step':s['energy_step_max_relative'] is None or s['energy_step_max_relative']<=g['energy_step_relative'],
        'gas_energy':s['gas_energy_max_relative']<=g['gas_energy_relative'],
        'newton_residual':s['newton_max_residual_W_per_node']<=g['newton_residual_W_per_node'],
        'physical_extrema':s['extrema_violation_K']<=g['extrema_K']
    }
    return {'checks':checks,'pass':bool(all(checks.values()))}

def refinement(data,out,production_results):
    rows=[];horizon_rows=[];passes=[];runs=[];allcases={c['id']:c for c in data['cases']};g=data['gates'];defs=data['defaults'];cfg=data['convergence']
    byid={s['id']:s for s in production_results}
    metrics=['block_peak_K','tube_peak_K','fuel_out_at600_K']
    for cid in cfg['sentinel_ids']:
        p={**defs,**allcases[cid]};sp=[];tm=[];cache={}
        def run_at(dx,dt):
            key=(dx,dt)
            if key not in cache:
                label={**p,'id':cid+f'_dx{dx:g}_dt{dt:g}'}
                cache[key]=write_case(out,label,simulate(p,dx=dx,dt=dt));runs.append(cache[key])
            return cache[key]
        for dx in cfg['dx_m']:
            sp.append(run_at(dx,min(cfg['dt_s'])))
        for dt in cfg['dt_s']:
            tm.append(run_at(min(cfg['dx_m']),dt))
        for label,seq in [('space',sp),('time',tm)]:
            a,b=seq[-2:];agree=a['conditional_cold_metal_screen']==b['conditional_cold_metal_screen'];ok=agree
            differences={}
            for metric in metrics:
                if a[metric] is None or b[metric] is None:
                    same=a[metric] is None and b[metric] is None
                    differences[metric]={'not_applicable':'zero prescribed flow' if same else 'MISMATCH'};ok=ok and same
                    continue
                delta=abs(a[metric]-b[metric]);limit=max(g['refinement_absolute_K'],g['refinement_relative_rise']*abs(b[metric]-defs['ambient_K']))
                differences[metric]={'delta_K':delta,'limit_K':limit};ok=ok and delta<=limit
            rows.append({'sentinel':cid,'axis':label,'runs':seq,'differences_last_two':differences,'classification_agrees':agree,'pass':bool(ok)})
            passes.append(ok)
        baseline=byid[cid]
        extended=write_case(out,{**p,'id':cid+'_end2400'},simulate(p,dx=data['production']['dx_m'],dt=data['production']['dt_s'],end=max(cfg['horizon_end_s'])))
        runs.append(extended);differences={metric:abs(baseline[metric]-extended[metric]) for metric in ['block_peak_K','tube_peak_K']}
        agree=baseline['conditional_cold_metal_screen']==extended['conditional_cold_metal_screen']
        ok=all(value<=cfg['horizon_peak_absolute_K'] for value in differences.values()) and agree
        horizon_rows.append({'sentinel':cid,'end_s':cfg['horizon_end_s'],'peak_difference_K':differences,'classification_agrees':agree,'late_end_block_K':extended['end_block_K'],'late_block_peak_s':extended['block_peak_s'],'pass':bool(ok)})
        passes.append(ok)
    numerical_pass=all(numerical_gates(s,g)['pass'] for s in runs)
    return {'checks':rows,'horizon_checks':horizon_rows,'numeric_balance_and_extrema_pass':numerical_pass,'computed_runs':runs,'pass':bool(all(passes) and numerical_pass)}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',default='results_r0');ap.add_argument('--pilot',action='store_true');args=ap.parse_args()
    start=time.monotonic();data=json.loads((ROOT/'inputs.json').read_text());out=ROOT/args.out;out.mkdir(exist_ok=False,parents=True)
    wall_limit=data['pilot']['wall_s_limit'] if args.pilot else data['runtime']['campaign_wall_s_limit']
    data['defaults'].update(_case_wall_s_limit=data['runtime']['case_wall_s_limit'],_campaign_deadline=start+wall_limit)
    if args.pilot:data['defaults']['_accepted_step_limit']=data['pilot']['accepted_step_limit']
    selected=[c for c in data['cases'] if c['id']==data['pilot']['case_id']] if args.pilot else data['cases'];results=[]
    receipt={'revision':data['revision'],'state':'RUNNING','pilot':args.pilot,'started_UTC':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'code_sha256':digest(__file__),'input_sha256':digest(ROOT/'inputs.json'),'gate_contract_sha256':digest(ROOT/'PLAN_INPUTS_GATES_KO.md'),'common_parameters_sha256_at_preparation':data['common_parameters_sha256_at_preparation'],'case_count_expected':len(selected),'stage':'primary','active_case':None,'completed_primary_cases':0,'wall_limit_s':wall_limit,'case_wall_limit_s':data['runtime']['case_wall_s_limit']}
    def save_receipt():
        receipt.update(wall_seconds=time.monotonic()-start,peak_RSS_MiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
        (out/'run_receipt.json').write_text(json_text(receipt,indent=2)+'\n')
    save_receipt()
    try:
        for c in selected:
            receipt['active_case']=c['id'];save_receipt()
            p={**data['defaults'],**c};r=simulate(p,dx=data['production']['dx_m'],dt=data['production']['dt_s'],end=data['pilot']['end_s'] if args.pilot else None)
            s=write_case(out,p,r);results.append(s)
            receipt['completed_primary_cases']=len(results);save_receipt()
            (out/'progress.json').write_text(json_text({'completed_primary_cases':results},indent=2)+'\n')
            print(json_text({'case':p['id'],'block_peak_C':s['block_peak_K']-273.15,'tube_peak_C':s['tube_peak_K']-273.15,'energy_rel':s['energy_cumulative_relative']}),flush=True)
        receipt.update(stage='analytic',active_case=None);save_receipt()
        analytic={} if args.pilot else analytic_checks(data['defaults'],data['gates'])
        receipt['stage']='refinement';save_receipt()
        convergence={'status':'NOT_RUN_PILOT'} if args.pilot else refinement(data,out,results)
        numeric=[{'id':s['id'],**numerical_gates(s,data['gates'])} for s in results]
        energyok=all(s['pass'] for s in numeric)
        allpass=None if args.pilot else bool(energyok and all(v['pass'] for v in analytic.values()) and convergence['pass'])
        status={'revision':data['revision'],'pilot':args.pilot,'code_sha256':receipt['code_sha256'],'input_sha256':receipt['input_sha256'],'gate_contract_sha256':receipt['gate_contract_sha256'],'case_count':len(results),'primary_numeric_gates':numeric,'numeric_energy_and_extrema_pass':energyok,'analytic_checks':analytic,'convergence':convergence,'all_predeclared_numeric_gates_pass':allpass,'actual_hot_assembly':'UNQUALIFIED','actual_input_status':'MISSING_INPUT','wall_seconds':time.monotonic()-start,'conditional_summary':results}
        (out/'results.json').write_text(json_text(status,indent=2,ensure_ascii=False)+'\n')
        with (out/'summary.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(results[0]));writer.writeheader();writer.writerows(results)
        receipt.update(state='PILOT_COMPLETE' if args.pilot and energyok else 'PASS_NUMERIC_CONDITIONAL' if allpass else 'FAIL_NUMERIC',stage='complete',active_case=None);save_receipt()
        print(json_text({'complete':True,'seconds':status['wall_seconds'],'all_numeric_pass':allpass,'primary_numeric_pass':energyok,'actual_hot_rating':'UNQUALIFIED'}),flush=True)
        if not energyok or allpass is False:raise SystemExit(2)
    except BaseException as exc:
        if not isinstance(exc,SystemExit) or exc.code!=2:receipt.update(state='FAILED_EXCEPTION',exception_type=type(exc).__name__,exception=str(exc),traceback=traceback.format_exc())
        save_receipt();raise

if __name__=='__main__':main()
