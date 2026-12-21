#!/usr/bin/env python3
"""Independent acoustic raw-state, generalized-eigenproblem and phase replay.

Uses raw finite-volume graph data; imports no primary model functions.
Energy/mass identities verify this linear graph, not reacting mean transport.
"""
from pathlib import Path
import hashlib,json,math,csv,copy
import numpy as np
from scipy.linalg import eigh,eigvals
from scipy import sparse
from scipy.sparse.linalg import spsolve

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;RTOL=1e-8;ATOL=1e-9
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def comparison(saved,calc):
    a=np.asarray(saved,dtype=float);b=np.asarray(calc,dtype=float);error=np.abs(a-b);tol=np.maximum(ATOL,RTOL*np.maximum(np.abs(a),np.abs(b)))
    return dict(pass_all=bool(np.all(error<=tol)),max_absolute_error=float(np.max(error)),compared_values=int(error.size))
def cumulative(x):return np.r_[0.,np.cumsum(x)]

def independent_model(mesh,root):
    a=root['system']['ambient'];rho=a['p0_Pa']/a['R_J_kgK']/mesh['temperature_K'];c=math.sqrt(a['gamma']*a['R_J_kgK']*mesh['temperature_K'])
    cells=mesh['cells'];faces=mesh['faces'];vol=[];cellchecks=[]
    for cell in cells:
        ds=cell['ds_m'];r0=cell['radius_left_m'];r1=cell['radius_right_m'];rm=(r0+r1)/2
        volume=ds*math.pi*(r0*r0+4*rm*rm+r1*r1)/6
        def inertance(ra,rb,length):
            slope=(rb-ra)/length
            return rho*length/(math.pi*ra*rb) if abs(slope)<1e-12 else rho/math.pi/slope*(1/ra-1/rb)
        il=inertance(r0,rm,ds/2);ir=inertance(rm,r1,ds/2);vol.append(volume)
        cellchecks.append(dict(cell=cell['id'],volume=comparison(cell['volume_m3'],volume),left_inertance=comparison(cell['inertance_left_Pa_s2_m3'],il),right_inertance=comparison(cell['inertance_right_Pa_s2_m3'],ir)))
    B=np.zeros((len(cells),len(faces)));M=[];R=[]
    for j,face in enumerate(faces):
        B[face['source'],j]=-1
        if face['target']>=0:B[face['target'],j]=1
        M.append(face['source_half_inertance']+face['target_half_inertance']+face['end_inertance'])
        R.append(face['internal_resistance']+face['radiation_resistance'])
    C=np.array(vol)/(a['gamma']*a['p0_Pa']);M=np.array(M);R=np.array(R)
    K=(B/M)@B.T
    # Physical generalized stiffness/compliance formulation differs from producer scaled eigensolver.
    vals=eigh(K,np.diag(C),subset_by_index=[0,min(3,len(C)-1)],eigvals_only=True)
    frequencies=np.sqrt(np.maximum(vals,0))/(2*math.pi)
    state=np.block([[np.zeros((len(C),len(C))),B/C[:,None]],[-B.T/M[:,None],-np.diag(R/M)]])
    lam=eigvals(state);near=lam[(lam.imag>0)];damped=near[np.argmin(abs(near-2j*math.pi*frequencies[0]))]
    omega=2*math.pi*root['system']['boundary']['radiation_reference_frequency_Hz'];inv=1/(R+1j*omega*M)
    ch=np.array([i for i,cell in enumerate(cells) if cell['branch']=='chamber']);beta=(a['gamma']-1)/(a['gamma']*a['p0_Pa'])
    forcing=np.zeros(len(C));forcing[ch]=beta*np.array(vol)[ch]/sum(np.array(vol)[ch])
    p=np.linalg.solve(1j*omega*np.diag(C)+(B*inv)@B.T,forcing);q=-inv*(B.T@p)
    def pressure(branch):
        matches=[(j,e) for j,e in enumerate(faces) if e['label']==branch+'_chamber_junction']
        if not matches:return p[ch[0]]
        j,e=matches[0];fraction=e['source_half_inertance']/(e['source_half_inertance']+e['target_half_inertance'])
        return p[e['source']]-(1j*omega*e['source_half_inertance']+e['internal_resistance']*fraction)*q[j]
    transfer=pressure('tail')/pressure('inlet')
    return dict(C=C,M=M,R=R,B=B,vol=np.array(vol),ch=ch,rho=rho,c=c,cellchecks=cellchecks,frequencies=frequencies,
                damped_frequency=float(damped.imag/(2*math.pi)),decay=float(-damped.real),phase=float(np.angle(transfer,deg=True)),amplitude=float(abs(transfer)))

def replay_states(prefix,mesh,model,root):
    raw=np.load(prefix.with_suffix('.npz'));csvdata=np.genfromtxt(prefix.with_suffix('.csv'),delimiter=',',names=True)
    if 'pressure_prime_Pa' not in raw:
        # Endpoint storage and exact time-source work can still be independently checked;
        # internal Q² dissipation cannot be reconstructed from scalar loss columns.
        p=csvdata['step_mid_chamber_p_prime_Pa'];heat=csvdata['step_mid_heat_release_prime_W'];dt=csvdata['step_dt_s']
        a=root['system']['ambient'];beta=(a['gamma']-1)/(a['gamma']*a['p0_Pa']);work=cumulative((beta*p*heat*dt)[1:])
        z0=raw['initial_scaled_state'];z1=raw['final_scaled_state']
        return dict(case=prefix.name,full_raw_fields=False,scope='Endpoint acoustic storage and per-step prescribed Rayleigh work only; internal dissipation not independently replayable',
                    initial_energy=comparison(csvdata['acoustic_energy_J'][0],sum(z0*z0)/2),final_energy=comparison(csvdata['acoustic_energy_J'][-1],sum(z1*z1)/2),
                    rayleigh_work=comparison(csvdata['cumulative_Rayleigh_work_J'],work))
    p=raw['pressure_prime_Pa'];q=raw['volume_flow_m3_s'];t=raw['time_s'];dt=np.diff(t);C=raw['C_m3_Pa'];M=raw['M_Pa_s2_m3'];R=raw['R_Pa_s_m3']
    B=sparse.csr_matrix((raw['incidence_value'],(raw['incidence_row'],raw['incidence_column'])),shape=(len(C),len(M)))
    # Nominal full-state records use the exact separately saved mesh; refinements retain their own matrices.
    assert len(C)==len(mesh['cells']) and len(M)==len(mesh['faces'])
    pm=(p[:-1]+p[1:])/2;qm=(q[:-1]+q[1:])/2;vol=model['vol'];rho=model['rho'];sound=model['c'];ch=model['ch']
    energy=(p*p)@C/2+(q*q)@M/2
    ir=np.array([f['internal_resistance'] for f in mesh['faces']]);rr=np.array([f['radiation_resistance'] for f in mesh['faces']]);endm=np.array([f['end_inertance'] for f in mesh['faces']])
    internal=cumulative(dt*((qm*qm)@ir));radiation=cumulative(dt*((qm*qm)@rr));a=root['system']['ambient'];beta=(a['gamma']-1)/(a['gamma']*a['p0_Pa'])
    h=csvdata['step_mid_heat_release_prime_W'][1:];pavg=pm[:,ch]@vol[ch]/sum(vol[ch]);work=cumulative(dt*beta*pavg*h)
    qheat=cumulative(dt*h);mass_isentropic=p@vol/sound**2;mass_entropy=-(a['gamma']-1)*qheat/sound**2;mass=mass_isentropic+mass_entropy
    mouths=[i for i,f in enumerate(mesh['faces']) if f['target']==-1];massout=cumulative(dt*rho*np.sum(qm[:,mouths],axis=1))
    end_energy=(q*q)@endm/2;mouthwork=cumulative(dt*np.sum(((np.diff(q,axis=0)/dt[:,None])*endm+qm*rr)*qm,axis=1))
    energy_res=energy-energy[0]+internal+radiation-work;mass_res=mass-mass[0]+massout
    escale=max(float(energy[0]),float(max(abs(work))),float(max(internal+radiation)),1e-30)
    mscale=max(float(sum(dt*rho*np.sum(abs(qm[:,mouths]),axis=1))),1e-30)
    numerical=dict(energy=comparison(csvdata['acoustic_energy_J'],energy),internal_loss=comparison(csvdata['cumulative_internal_loss_J'],internal),
        radiation_loss=comparison(csvdata['cumulative_radiation_loss_J'],radiation),rayleigh_work=comparison(csvdata['cumulative_Rayleigh_work_J'],work),
        mass=comparison(csvdata['linear_mass_perturbation_kg'],mass),mass_isentropic=comparison(csvdata['isentropic_compressive_mass_proxy_kg'],mass_isentropic),
        mass_entropy=comparison(csvdata['thermal_entropy_mass_correction_kg'],mass_entropy),outward_mass=comparison(csvdata['cumulative_outward_acoustic_mass_kg'],massout),
        end_inertance_energy=comparison(csvdata['exterior_end_inertance_energy_J'],end_energy),
        total_mouthwork=comparison(csvdata['inlet_cumulative_physical_mouth_pressure_work_J']+csvdata['tail_cumulative_physical_mouth_pressure_work_J'],mouthwork))
    dp_source=np.zeros_like(pm);dp_source[:,ch]=beta*h[:,None]*vol[ch]/sum(vol[ch])
    continuity=np.diff(p,axis=0)*C/dt[:,None]-B.dot(qm.T).T-dp_source
    momentum=np.diff(q,axis=0)*M/dt[:,None]+B.T.dot(pm.T).T+qm*R
    return dict(case=prefix.name,full_raw_fields=True,samples=len(t),raw_npz_sha256=sha(prefix.with_suffix('.npz')),csv_sha256=sha(prefix.with_suffix('.csv')),
        coefficient_checks=dict(C=comparison(C,model['C']),M=comparison(M,model['M']),R=comparison(R,model['R']),B=comparison(B.toarray(),model['B'])),
        scalar_checks=numerical,independent_energy_max_residual_J=float(max(abs(energy_res))),energy_relative=float(max(abs(energy_res))/escale),
        independent_mass_max_residual_kg=float(max(abs(mass_res))),mass_residual_over_absolute_acoustic_throughput=float(max(abs(mass_res))/mscale),
        max_cell_compliance_ODE_residual_m3_s=float(abs(continuity).max()),max_face_momentum_ODE_residual_Pa=float(abs(momentum).max()),
        mouth_work_identity_residual_J=float(max(abs(mouthwork-(end_energy-end_energy[0])-radiation))),
        energy_gate_pass=bool(max(abs(energy_res))/escale<=.01),mass_gate_pass=bool(max(abs(mass_res))/mscale<=.005),
        initial_acoustic_energy_J=float(energy[0]),final_acoustic_energy_J=float(energy[-1]),
        scope='Linear pressure/volume-flow graph; isentropic density proxy plus imposed-heat entropy correction, not mean gas transport.')

def main():
    folder=ROOT/'02_system/results';shared=ROOT/'shared/parameters.json';root=json.loads(shared.read_text());results=json.loads((folder/'results.json').read_text());cases=[];allchecks=[]
    for row in results['cases']:
        name=row['candidate']+'__'+row['boundary'];mesh=json.loads((folder/(name+'__mesh.json')).read_text());model=independent_model(mesh,root)
        tests=dict(frequencies=comparison(row['frequencies_undamped_Hz'],model['frequencies']),damped_frequency=comparison(row['damped_fundamental_Hz'],model['damped_frequency']),
            decay=comparison(row['modal_decay_s_inv'],model['decay']),phase=comparison(row['tail_over_inlet_phase_deg'],model['phase']),amplitude=comparison(row['tail_over_inlet_amplitude_ratio'],model['amplitude']))
        replay=replay_states(folder/name,mesh,model,root);forced=folder/(name+'__forced.npz')
        if forced.exists():replay_forced=replay_states(forced.with_suffix(''),mesh,model,root)
        else:replay_forced=None
        modes=np.load(folder/(name+'__fundamental_mode.npz'));qmode=modes['Q_real_m3_s']+1j*modes['Q_imag_m3_s'];loss=float(np.sum(model['R']*abs(qmode)**2)/2)
        ray=[]
        with (folder/'rayleigh_prescribed_phase.csv').open() as f:
            for rr in csv.DictReader(f):
                if rr['case']!=name:continue
                phase=float(rr['q_relative_to_p_phase_deg']);pamp=float(rr['prescribed_chamber_pressure_peak_Pa']);qamp=float(rr['prescribed_heat_release_peak_W']);a=root['system']['ambient'];source=(a['gamma']-1)/(a['gamma']*a['p0_Pa'])*pamp*qamp*math.cos(math.radians(phase))/2
                ray.append(dict(phase_deg=phase,source=comparison(float(rr['Rayleigh_source_average_W']),source),loss=comparison(float(rr['passive_mode_loss_average_W']),loss),
                                work_cycle=comparison(float(rr['Rayleigh_work_J_per_cycle']),source/model['frequencies'][0]),source_W=source,loss_W=loss,self_excitation_proven=False))
        cases.append(dict(case=name,eigen_phase_tests=tests,cell_geometry_tests=model['cellchecks'],independent_fundamental_Hz=float(model['frequencies'][0]),
                          independent_damped_fundamental_Hz=model['damped_frequency'],independent_decay_s_inv=model['decay'],raw_replay=replay,forced_replay=replay_forced,rayleigh=ray))
    refinement=[];refinement_gates=[]
    with (folder/'refinement.csv').open() as f:
        for rr in csv.DictReader(f):
            dx=float(rr['dx_m']);dt=float(rr['dt_s']);name=rr['case']
            meshpath=folder/(name+'__dx_'+str(round(dx*1e6))+'um__mesh.json')
            mesh=json.loads(meshpath.read_text());workroot=copy.deepcopy(root)
            if rr['study']=='time':
                fr=workroot['system']['boundary']['radiation_reference_frequency_Hz']
                workroot['system']['boundary']['radiation_reference_frequency_Hz']=math.tan(math.pi*fr*dt)/(math.pi*dt)
            model=independent_model(mesh,workroot);freq=float(model['frequencies'][0])
            if rr['study']=='time':freq=math.atan(math.pi*freq*dt)/(math.pi*dt)
            refinement.append(dict(case=name,study=rr['study'],dx_m=dx,dt_s=dt,independent_frequency_Hz=freq,independent_phase_deg=model['phase'],independent_amplitude_ratio=model['amplitude'],
                frequency=comparison(float(rr['fundamental_Hz']),freq),phase=comparison(float(rr['phase_deg']),model['phase'])))
    for name in sorted({r['case'] for r in refinement}):
        for study in ['space','time']:
            rows=sorted([r for r in refinement if r['case']==name and r['study']==study],key=lambda r:r['dx_m'] if study=='space' else r['dt_s'],reverse=True)
            fine,medium=rows[-1],rows[-2];df=abs(fine['independent_frequency_Hz']/medium['independent_frequency_Hz']-1);dp=abs((fine['independent_phase_deg']-medium['independent_phase_deg']+180)%360-180);da=abs(fine['independent_amplitude_ratio']/medium['independent_amplitude_ratio']-1)
            refinement_gates.append(dict(case=name,study=study,frequency_relative_change=df,phase_change_deg=dp,amplitude_relative_change=da,pass_all=df<=.02 and dp<=5 and da<=.05))
    sensitivities=[]
    for saved in json.loads((folder/'sensitivity_results.json').read_text()):
        mesh=copy.deepcopy(json.loads((folder/(saved['case']+'__mesh.json')).read_text()));system=root['system'];baseT=mesh['temperature_K'];temp=saved['value'] if saved['parameter']=='uniform_temperature_K' else baseT
        ratio=baseT/temp;rho=root['system']['ambient']['p0_Pa']/root['system']['ambient']['R_J_kgK']/temp;sound=math.sqrt(root['system']['ambient']['gamma']*root['system']['ambient']['R_J_kgK']*temp)
        mesh['temperature_K']=temp;loss=saved['value'] if saved['parameter']=='momentum_decay_rate_s_inv' else system['loss']['momentum_decay_rate_s_inv'];end=saved['value'] if saved['parameter']=='end_correction_radius_factor' else system['boundary']['unflanged_end_correction_radius_factor'];rad=saved['value'] if saved['parameter']=='radiation_scale' else system['boundary']['radiation_resistance_scale']
        for cell in mesh['cells']:
            for key in ['inertance_left_Pa_s2_m3','inertance_right_Pa_s2_m3']:cell[key]*=ratio
        for edge in mesh['faces']:
            edge['source_half_inertance']*=ratio;edge['target_half_inertance']*=ratio;edge['internal_resistance']=loss*(edge['source_half_inertance']+edge['target_half_inertance'])
            if edge['target']==-1:
                radius=mesh['cells'][edge['source']]['radius_right_m'];area=math.pi*radius**2;edge['end_inertance']=rho*end*radius/area;edge['radiation_resistance']=rad*rho*sound/area*(2*math.pi*system['boundary']['radiation_reference_frequency_Hz']*radius/sound)**2/4
        m=independent_model(mesh,root)
        sensitivities.append(dict(case=saved['case'],parameter=saved['parameter'],value=saved['value'],checks=dict(fundamental=comparison(saved['fundamental_Hz'],m['frequencies'][0]),damped=comparison(saved['damped_fundamental_Hz'],m['damped_frequency']),decay=comparison(saved['modal_decay_s_inv'],m['decay']),phase=comparison(saved['tail_over_inlet_phase_deg'],m['phase']),amplitude=comparison(saved['tail_over_inlet_amplitude_ratio'],m['amplitude']))))
    auxiliaries=[]
    for path in sorted(folder.glob('*ambient_mouth_CFD_comparator*.npz')):
        raw=np.load(path)
        if 'pressure_prime_Pa' not in raw:
            z0=raw['initial_scaled_state'];z1=raw['final_scaled_state'];energy0=float(sum(z0*z0)/2);energy1=float(sum(z1*z1)/2)
            auxiliaries.append(dict(case=path.stem,full_raw_fields=False,endpoint_energy_relative=abs(energy1-energy0)/energy0,energy_pass=abs(energy1-energy0)/energy0<=.01,scope='Endpoint energy replay only; full fine-time auxiliary fields not retained'))
            continue
        p=raw['pressure_prime_Pa'];q=raw['volume_flow_m3_s'];C=raw['C_m3_Pa'];M=raw['M_Pa_s2_m3'];R=raw['R_Pa_s_m3'];t=raw['time_s'];dt=np.diff(t);a=root['system']['ambient'];rho=a['p0_Pa']/a['R_J_kgK']/a['T0_K']
        B=sparse.csr_matrix((raw['incidence_value'],(raw['incidence_row'],raw['incidence_column'])),shape=(len(C),len(M)));mouth=np.where(np.asarray(abs(B).sum(axis=0)).ravel()==1)[0];qm=(q[:-1]+q[1:])/2
        energy=(p*p)@C/2+(q*q)@M/2;diss=cumulative(dt*((qm*qm)@R));mass=p@C*rho;outflow=cumulative(dt*rho*np.sum(qm[:,mouth],axis=1));eres=energy-energy[0]+diss;mres=mass-mass[0]+outflow;scale=max(float(energy[0]),1e-30);through=max(float(sum(dt*rho*np.sum(abs(qm[:,mouth]),axis=1))),1e-30)
        auxiliaries.append(dict(case=path.stem,samples=len(t),max_R=float(max(R)),energy_relative=float(max(abs(eres))/scale),mass_relative_throughput=float(max(abs(mres))/through),energy_pass=bool(max(abs(eres))/scale<=.01),mass_pass=bool(max(abs(mres))/through<=.005),initial_fullpath_pressure_nonzero_cells=int(np.count_nonzero(p[0])),cells=len(C)))
    r=dict(shared_sha256=sha(shared),producer_input_sha256=results['input_sha256'],input_match=sha(shared)==results['input_sha256'],producer_code_sha256=sha(ROOT/'02_system/acoustic_network.py'),
        producer_declared_code_sha256=results['solver_sha256'],independent_code_sha256=sha(Path(__file__)),cases=cases,refinement=refinement,refinement_gates=refinement_gates,sensitivities=sensitivities,cold_CFD_auxiliary_raw_replay=auxiliaries,
        physical_model_validation='INSUFFICIENT: no measured loss/flame response, closed-loop nonlinear reed, hot flow or thrust model')
    (HERE/'acoustic_replay.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(json.dumps(dict(engine=root['engine_kind'],cases=len(cases),input_match=r['input_match'])))

if __name__=='__main__':main()
