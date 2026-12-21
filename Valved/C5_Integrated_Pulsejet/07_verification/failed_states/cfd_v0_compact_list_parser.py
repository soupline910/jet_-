#!/usr/bin/env python3
"""Independent ASCII OpenFOAM raw-field replay. No primary reader imports.

Reads every saved snapshot, computes polyhedral cell volumes/centres from
oriented face tetrahedra, then integrates signed boundary flux and storage.
Mouth normal-viscous work uses the explicitly stated 1D normal-gradient
approximation; no claim of a complete reconstructed 3D stress field.
"""
from pathlib import Path
import csv,hashlib,json,math,re
import numpy as np

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;RTOL=1e-8;ATOL=1e-9
NUM=r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?'
def strip(s):return re.sub(r'//[^\n]*','',re.sub(r'/\*.*?\*/','',s,flags=re.S))
def brace(s,start):
    begin=s.index('{',start);level=1;i=begin+1
    while level:
        if s[i]=='{':level+=1
        elif s[i]=='}':level-=1
        i+=1
    return s[begin+1:i-1]
def listbody(s):
    found=re.search(r'\n\s*(\d+)\s*\n?\s*\(',s);assert found,'list header missing';start=found.end();depth=1;i=start
    while depth:
        if s[i]=='(':depth+=1
        elif s[i]==')':depth-=1
        i+=1
    return int(found.group(1)),s[start:i-1]
def array_values(s,key,n,width):
    match=re.search(r'\b'+re.escape(key)+r'\s+(uniform|nonuniform)\s+',s)
    if match is None:raise ValueError('Field '+key+' absent')
    rest=s[match.end():]
    if match.group(1)=='uniform':
        end=rest.index(';');v=np.array([float(x) for x in re.findall(NUM,rest[:end])]);assert len(v)==width
        return np.tile(v,(n,1)) if width>1 else np.full(n,v[0])
    count,body=listbody('\n'+rest);assert count==n,(count,n)
    values=np.fromstring(body.replace('(',' ').replace(')',' '),sep=' ');assert len(values)==count*width
    return values.reshape(count,width) if width>1 else values
def field(path,ncell,patches,width=1):
    raw=path.read_bytes();s=strip(raw.decode());internal=array_values(s,'internalField',ncell,width);boundary=brace(s,s.index('boundaryField'));out={}
    for name,p in patches.items():
        m=re.search(r'\b'+name+r'\s*\{',boundary)
        if not m:continue
        b=brace(boundary,m.start())
        if re.search(r'\bvalue\s+',b):out[name]=array_values(b,'value',p['nFaces'],width)
    return internal,out,hashlib.sha256(raw).hexdigest()
def mesh(case):
    folder=case/'constant/polyMesh';s=strip((folder/'points').read_text());n,body=listbody(s);points=np.fromstring(body.replace('(',' ').replace(')',' '),sep=' ').reshape(n,3)
    n,body=listbody(strip((folder/'faces').read_text()));faces=[]
    for k,values in re.findall(r'(\d+)\s*\(([^()]*)\)',body):
        ids=[int(x) for x in values.split()];assert len(ids)==int(k);faces.append(ids)
    assert n==len(faces)
    n,body=listbody(strip((folder/'owner').read_text()));owner=np.fromstring(body,sep=' ',dtype=int)
    n,body=listbody(strip((folder/'neighbour').read_text()));neighbour=np.fromstring(body,sep=' ',dtype=int)
    nc=int(max(owner.max(),neighbour.max()))+1;V=np.zeros(nc);centroids=np.zeros((nc,3));sf=[];cf=[]
    for face,ids in enumerate(faces):
        p=points[ids];tri=np.array([[p[0],p[i],p[i+1]] for i in range(1,len(p)-1)]);cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])/2;areas=np.linalg.norm(cross,axis=1)
        sf.append(cross.sum(axis=0));cf.append((areas[:,None]*tri.mean(axis=1)).sum(axis=0)/sum(areas))
        tv=np.einsum('ij,ij->i',tri[:,0],np.cross(tri[:,1],tri[:,2]))/6;moment=(tv[:,None]*tri.sum(axis=1)/4).sum(axis=0)
        V[owner[face]]+=sum(tv);centroids[owner[face]]+=moment
        if face<len(neighbour):V[neighbour[face]]-=sum(tv);centroids[neighbour[face]]-=moment
    assert min(V)>0
    centroids/=V[:,None];boundary=strip((folder/'boundary').read_text());patches={}
    for name,body in re.findall(r'([A-Za-z_][A-Za-z_0-9]*)\s*\{([^{}]*)\}',boundary):
        nf=re.search(r'\bnFaces\s+(\d+)',body);st=re.search(r'\bstartFace\s+(\d+)',body)
        if nf and st:patches[name]=dict(nFaces=int(nf.group(1)),startFace=int(st.group(1)))
    return dict(points=points,faces=faces,owner=owner,ncell=nc,V=V,C=centroids,Sf=np.array(sf),Cf=np.array(cf),patches=patches)
def compare(saved,calc):
    a=np.asarray(saved);b=np.asarray(calc);err=abs(a-b);return dict(max_abs_error=float(np.max(err)),pass_all=bool(np.all(err<=np.maximum(ATOL,RTOL*np.maximum(abs(a),abs(b))))))
def trap(y,t):return float(np.trapezoid(y,t))

def audit_case(case):
    m=mesh(case);meta=json.loads((case/'case_manifest.json').read_text());env=meta['environment'];pa=env['pressure_Pa'];ta=env['temperature_K'];R=env['R_J_kgK'];gamma=env['gamma'];cp=gamma*R/(gamma-1);cv=R/(gamma-1);h0=cp*ta;rho0=pa/(R*ta)
    factor=meta['full_circle_factor'];V=m['V']*factor;rows=[];hashes=[]
    for time in sorted([p for p in case.iterdir() if p.is_dir() and re.fullmatch(NUM,p.name)],key=lambda x:float(x.name)):
        p,pb,ph=field(time/'p',m['ncell'],m['patches']);T,Tb,Th=field(time/'T',m['ncell'],m['patches']);U,Ub,Uh=field(time/'U',m['ncell'],m['patches'],3)
        if (time/'rho').exists():rho,rhob,rh=field(time/'rho',m['ncell'],m['patches'])
        else:rho=p/(R*T);rhob={};rh='DERIVED_p_over_RT_initial_only'
        if (time/'phi').exists():phi,phib,pih=field(time/'phi',sum(len(x) for x in []) if False else sum(1 for _ in []) ,{},1) if False else (None,None,None)
        if (time/'phi').exists():
            # Surface internal list length equals number of internal faces.
            nr=0
            for patch in m['patches'].values():nr=max(nr,patch['startFace']+patch['nFaces'])
            ni=min(patch['startFace'] for patch in m['patches'].values());phi,phib,pih=field(time/'phi',ni,m['patches'])
        else:phib={name:np.zeros(b['nFaces']) for name,b in m['patches'].items()};pih='DERIVED_zero_initial_velocity'
        K=(U*U).sum(axis=1)/2;mass=float(rho@V);energy=float((rho*(cv*T+K))@V)
        # Stable ambient-subtracted form is algebraically E-h0M + constant.
        gauge=float((cv*rho*(T-ta)-R*ta*(rho-rho0)+rho*K)@V)
        acoustic=float((((p-pa)**2/(2*gamma*pa)+rho0*K))@V)
        row=dict(time_s=float(time.name),mass_kg=mass,energy_J=energy,gauge_relative_ambient_J=gauge,linear_acoustic_energy_J=acoustic,mass_out_kg_s=0.,gross_kg_s=0.,enthalpy_out_W=0.,gross_enthalpy_W=0.,gauge_enthalpy_out_W=0.,heat_out_W=0.,normal_viscous_work_out_W=0.,primitive_phi_abs_difference_kg_s=0.,EOS_R_max_rel=float(max(abs(p/(rho*T)/R-1))))
        for name in ['inlet','outlet']:
            patch=m['patches'][name];start=patch['startFace'];nf=patch['nFaces'];ids=np.arange(start,start+nf);owners=m['owner'][ids];sf=m['Sf'][ids];area=np.linalg.norm(sf,axis=1);normal=sf/area[:,None];delta=m['Cf'][ids]-m['C'][owners];dn=np.einsum('ij,ij->i',delta,normal)
            tt=Tb[name];uu=Ub[name];pr=pb[name];fl=phib[name]*factor;kk=(uu*uu).sum(axis=1)/2;primitive=(pr/(R*tt))*np.einsum('ij,ij->i',uu,sf)*factor
            adv=fl*(cp*tt+kk);heat=-env['mu_Pas']*cp/env['Pr']*(tt-T[owners])/dn*area*factor
            normal_stress=4*env['mu_Pas']/3*(uu[:,0]-U[owners,0])/delta[:,0];visc=-normal_stress*normal[:,0]*uu[:,0]*area*factor
            row['mass_out_kg_s']+=float(sum(fl));row['gross_kg_s']+=float(sum(abs(fl)));row['enthalpy_out_W']+=float(sum(adv));row['gross_enthalpy_W']+=float(sum(abs(adv)));row['gauge_enthalpy_out_W']+=float(sum(fl*(cp*(tt-ta)+kk)))
            row['heat_out_W']+=float(sum(heat));row['normal_viscous_work_out_W']+=float(sum(visc));row['primitive_phi_abs_difference_kg_s']+=float(sum(abs(fl-primitive)))
            row[name+'_gross_out_kg_s']=float(sum(np.maximum(fl,0)));row[name+'_gross_in_kg_s']=float(-sum(np.minimum(fl,0)))
        rows.append(row);hashes.append(dict(time=time.name,p=ph,T=Th,U=Uh,rho=rh,phi=pih))
    a={k:np.array([r[k] for r in rows]) for k in rows[0]};t=a['time_s'];masserr=a['mass_kg'][-1]-a['mass_kg'][0]+trap(a['mass_out_kg_s'],t);gross=trap(a['gross_kg_s'],t)
    flux=a['enthalpy_out_W']+a['heat_out_W']+a['normal_viscous_work_out_W'];gflux=a['gauge_enthalpy_out_W']+a['heat_out_W']+a['normal_viscous_work_out_W'];Eerr=a['energy_J'][-1]-a['energy_J'][0]+trap(flux,t);Gerr=a['gauge_relative_ambient_J'][-1]-a['gauge_relative_ambient_J'][0]+trap(gflux,t)
    saved=json.loads((case/'results.json').read_text());summary=dict(nCells=m['ncell'],nSaved=len(t),final_s=float(t[-1]),mass_balance_error_kg=float(masserr),mass_error_relative_gross_throughput=abs(masserr)/gross,
        energy_balance_error_J=float(Eerr),energy_error_relative_gross_total_enthalpy=abs(Eerr)/trap(a['gross_enthalpy_W'],t),gauge_energy_balance_error_J=float(Gerr),
        gauge_energy_error_relative_initial_linear_acoustic_energy=abs(Gerr)/a['linear_acoustic_energy_J'][0],initial_linear_acoustic_energy_J=a['linear_acoustic_energy_J'][0],
        primitive_phi_L1_relative_gross_throughput=trap(a['primitive_phi_abs_difference_kg_s'],t)/gross,EOS_R_max_relative_error=float(max(a['EOS_R_max_rel'])))
    checks={k:compare(saved[k],v) for k,v in summary.items() if k in saved};history=np.genfromtxt(case/'history.csv',delimiter=',',names=True)
    for k in ['mass_kg','energy_J','linear_acoustic_energy_J','enthalpy_out_W','gauge_enthalpy_out_W','heat_out_W','primitive_phi_abs_difference_kg_s']:
        checks['history_'+k]=compare(history[k],a[k])
    checks['history_viscous_work_out_W']=compare(history['viscous_work_out_W'],a['normal_viscous_work_out_W'])
    # Last half-window storage/flux check as separately predeclared final-window gate.
    j=len(t)//2;windowerr=a['mass_kg'][-1]-a['mass_kg'][j]+trap(a['mass_out_kg_s'][j:],t[j:]);windowgross=trap(a['gross_kg_s'][j:],t[j:])
    result=dict(case=case.name,shared_hash_match=meta['shared_source']['sha256']==hashlib.sha256((ROOT/'shared/parameters.json').read_bytes()).hexdigest(),raw_field_hashes=hashes,
        full_circle_factor=compare(factor,2*math.pi/math.sin(math.radians(meta['wedge_degrees']))),independent=summary,saved_arithmetic_checks=checks,
        arithmetic_pass=all(x['pass_all'] for x in checks.values()),mass_gate_pass=abs(masserr)/gross<=.005,final_window_mass_relative=abs(windowerr)/windowgross,final_window_mass_pass=abs(windowerr)/windowgross<=.01,
        full_energy_pass=summary['energy_error_relative_gross_total_enthalpy']<=.01,gauge_acoustic_scale_pass=summary['gauge_energy_error_relative_initial_linear_acoustic_energy']<=.01,
        sampling_gauge_50_vs_100us_relative=abs(trap(gflux,t)-trap(gflux[::2],t[::2]))/a['linear_acoustic_energy_J'][0],
        scope='Cold laminar slip-wall straightened fixed-open sleeve, 20ms initial isentropic pulse; normal-viscous-work approximation only. No actual curved U, six-port/reed motion, combustion, radiation or thrust.')
    with (HERE/(case.name+'_cfd_independent_history.csv')).open('w',newline='') as f:w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
    return result

def main():
    results=[]
    for case in sorted((ROOT/'03_gas_exchange/cfd/cases').iterdir()):
        if case.is_dir() and (case/'results.json').exists():
            result=audit_case(case);results.append(result);print(json.dumps(dict(case=case.name,arithmetic=result['arithmetic_pass'],gauge=result['independent']['gauge_energy_error_relative_initial_linear_acoustic_energy'])),flush=True)
    r=dict(independent_code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),cases=results,GCI='INSUFFICIENT unless three systematic converged solutions and asymptotic behaviour independently established')
    (HERE/'cfd_replay.json').write_text(json.dumps(r,ensure_ascii=False,indent=2,default=lambda x:x.item())+'\n')

if __name__=='__main__':main()
