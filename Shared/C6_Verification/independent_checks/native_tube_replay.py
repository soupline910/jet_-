#!/usr/bin/env python3
"""Independent native-tube cell-mean reference and raw-field replay."""
import argparse
import csv
from datetime import datetime,timezone
import hashlib
import json
import math
from pathlib import Path
import resource
import time
import numpy as np
from scipy.optimize import brentq
import raw_field_replay as reader

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
OUT=REPO/'Valveless/C6_Verification/independent_checks'
P0,T0,R,GAMMA=101325.,293.15,287.05,1.4
RHO0=P0/(R*T0)
C0=math.sqrt(GAMMA*R*T0)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Recorder:
    def __init__(self,case):
        self.case=case
        self.seen=set()
        self.count=0
        self.bytes=0
        self.issues=[]
        self.fixture=json.loads((case/'fixture_manifest.json').read_text())
        self.expected=self.fixture['files']
        self.file=(OUT/(case.name+'_consumed_files.csv')).open('w',newline='')
        self.writer=csv.writer(self.file)
        self.writer.writerow(['path','bytes','sha256','expected_fixture_input_sha256','input_match'])

    def read(self,path):
        path=Path(path)
        data=path.read_bytes()
        if path not in self.seen:
            self.seen.add(path)
            rel=str(path.relative_to(self.case))
            h=hashlib.sha256(data).hexdigest()
            expected=self.expected.get(rel)
            match='NOT_INPUT' if expected is None else 'PASS' if expected==h else 'FAIL'
            self.writer.writerow([str(path.relative_to(REPO)),len(data),h,expected or '',match])
            self.count+=1;self.bytes+=len(data)
            if match=='FAIL':self.issues.append(rel)
        return data

    def close(self):
        self.file.close()


def conservative_values(x,t,amplitude):
    k=2*math.pi
    def characteristic_speed(xi):
        c=C0*(1+amplitude/P0*math.cos(k*xi))**((GAMMA-1)/(2*GAMMA))
        return c+2*(c-C0)/(GAMMA-1)
    speed_lo=characteristic_speed(.5)
    speed_hi=characteristic_speed(0.)
    foot=np.empty_like(x)
    for index in np.ndindex(x.shape):
        point=float(x[index])
        if t==0:
            foot[index]=point
        else:
            equation=lambda xi:xi+characteristic_speed(xi)*t-point
            foot[index]=brentq(equation,point-speed_hi*t-1e-14,point-speed_lo*t+1e-14,xtol=5e-15,rtol=1e-14)
    pi=P0+amplitude*np.cos(k*foot)
    rho=RHO0*(pi/P0)**(1/GAMMA)
    c=C0*(pi/P0)**((GAMMA-1)/(2*GAMMA))
    u=2*(c-C0)/(GAMMA-1)
    total=pi/(GAMMA-1)+rho*u*u/2
    defect=np.max(abs(foot+(u+c)*t-x))
    return rho,rho*u,total,float(defect)


def cell_means(bounds,t,kind):
    if kind=='uniform':
        rho=np.full(len(bounds),RHO0)
        u=np.full(len(bounds),.05)
        p=np.full(len(bounds),P0)
        T=np.full(len(bounds),T0)
        total=p/(GAMMA-1)+rho*u*u/2
        return p,T,u,rho,total,0.
    nodes,weights=np.polynomial.legendre.leggauss(16)
    x=np.mean(bounds,axis=1)[:,None]+np.diff(bounds,axis=1)/2*nodes[None,:]
    rho,mom,total,defect=conservative_values(x,t,1.)
    rho,mom,total=[np.sum(value*weights[None,:],axis=1)/2 for value in [rho,mom,total]]
    u=mom/rho
    p=(GAMMA-1)*(total-rho*u*u/2)
    T=p/(R*rho)
    return p,T,u,rho,total,defect


def audit(case):
    started=time.monotonic()
    recorder=Recorder(case)
    fixture=json.loads(recorder.read(case/'fixture_manifest.json'))
    if (case/'case_manifest.json').exists():
        meta=json.loads(recorder.read(case/'case_manifest.json'))
        assert meta['environment']['pressure_Pa']==P0 and meta['environment']['temperature_K']==T0
        assert meta['environment']['gamma']==GAMMA and meta['environment']['R_J_kgK']==R
    m=reader.mesh(case,recorder)
    n=fixture['n'];kind=fixture['kind']
    assert m['ncell']==n and fixture['viscosity_Pas']==0
    _,body=reader.list_data(reader.cleaned(recorder.read(case/'constant/polyMesh/points')))
    points=np.fromstring(body.replace('(',' ').replace(')',' '),sep=' ').reshape(-1,3)
    planes=np.unique(points[:,0])
    assert len(planes)==n+1 and np.max(abs(np.diff(planes)-1/n))<1e-12
    indices=np.searchsorted(planes,m['C'][:,0])-1
    bounds=np.column_stack([planes[indices],planes[indices+1]])
    assert np.max(abs(bounds.mean(axis=1)-m['C'][:,0]))<1e-12
    V=m['V']*2*math.pi/math.sin(math.radians(5))
    assert abs(sum(V)-math.pi*.025**2)<1e-13
    for patch in ['inlet','outlet']:
        assert m['patches'][patch]['nFaces']==1
    times=sorted([(reader.numeric_time(path),path) for path in case.iterdir() if reader.numeric_time(path) is not None])
    initial=cell_means(bounds,0,kind)
    A0=float(np.sum(((initial[0]-P0)**2/(2*GAMMA*P0)+RHO0*initial[2]**2/2)*V))
    mass_scale=float(np.sum(abs(initial[3]-RHO0)*V))
    cv=R/(GAMMA-1)
    rows=[]
    for value,path in times:
        p,_=reader.field(path/'p',n,m['patches'],'p',recorder)
        T,_=reader.field(path/'T',n,m['patches'],'T',recorder)
        U,_=reader.field(path/'U',n,m['patches'],'U',recorder)
        if (path/'rho').exists():rho,_=reader.field(path/'rho',n,m['patches'],'rho',recorder)
        else:
            assert value==0
            rho=p/(R*T)
        if (path/'phi').exists():reader.field(path/'phi',m['ninternal'],m['patches'],'phi',recorder)
        if not all(np.all(np.isfinite(a)) for a in [p,T,U,rho]) or not all(np.all(a>0) for a in [p,T,rho]):
            raise ValueError('Nonfinite/nonpositive primitive state')
        pr,Tr,ur,rhor,er,defect=cell_means(bounds,value,kind)
        K=np.sum(U*U,axis=1)/2
        G=float(np.sum((cv*rho*(T-T0)-R*T0*(rho-RHO0)+rho*K)*V))
        row={'time_s':value,'mass_kg':float(np.sum(rho*V)),'G_J':G,
             'quadratic_acoustic_J':float(np.sum(((p-P0)**2/(2*GAMMA*P0)+RHO0*K)*V)),
             'p_error_max_Pa':float(max(abs(p-pr))),'T_error_max_K':float(max(abs(T-Tr))),
             'rho_error_max_kg_m3':float(max(abs(rho-rhor))),'Ux_error_max_m_s':float(max(abs(U[:,0]-ur))),
             'transverse_U_max_m_s':float(np.max(abs(U[:,1:]))),'characteristic_map_defect_m':defect,
             'EOS_max_relative':float(np.max(abs(p/(R*rho*T)-1)))}
        if kind=='uniform':
            row.update(p_relative=row['p_error_max_Pa']/P0,T_relative=row['T_error_max_K']/T0,
                       rho_relative=row['rho_error_max_kg_m3']/RHO0,
                       U_relative=float(max(np.linalg.norm(U-np.array([.05,0,0]),axis=1))/.05))
        else:
            row.update(p_relative=float(math.sqrt(np.sum((p-pr)**2*V)/np.sum((pr-P0)**2*V))),
                       U_relative=float(math.sqrt(np.sum((U[:,0]-ur)**2*V)/np.sum(ur**2*V))))
        rows.append(row)
    recorder.close()
    values={key:np.array([row[key] for row in rows]) for key in rows[0]}
    mass=values['mass_kg'];G=values['G_J']
    bdfM=float(mass[-1]-mass[0]+.5*((mass[-1]-mass[-2])-(mass[1]-mass[0])))
    bdfG=float(G[-1]-G[0]+.5*((G[-1]-G[-2])-(G[1]-G[0])))
    maxerrors={key:float(max(values[key])) for key in ['p_relative','U_relative']+(['T_relative','rho_relative'] if kind=='uniform' else [])}
    gates={key:'PASS' if error<=(1e-8 if kind=='uniform' else .01) else 'FAIL' for key,error in maxerrors.items()}
    if kind!='uniform':
        gates['BDF_mass_storage_aggregate']='PASS' if abs(bdfM)/mass_scale<=.005 else 'FAIL'
        gates['BDF_G_storage_aggregate']='PASS' if abs(bdfG)/A0<=.01 else 'FAIL'
    expected_count=round(fixture['endTime_s']/fixture['dt_s'])+1
    coverage=len(times)==expected_count and abs(times[-1][0]-fixture['endTime_s'])<1e-14
    gates['input_hash_match']='FAIL' if recorder.issues else 'PASS'
    with (OUT/(case.name+'_independent_history.csv')).open('w',newline='') as f:
        writer=csv.DictWriter(f,list(rows[0]));writer.writeheader();writer.writerows(rows)
    producer_path=REPO/'Valveless/C6_Verification/postprocess/native_tube'/(case.name+'_summary.json')
    result={'schema':'C6-independent-native-tube-v1','utc':datetime.now(timezone.utc).isoformat(),'case':str(case.relative_to(REPO)),
            'kind':kind,'n':n,'saved_times':len(times),'final_time_s':times[-1][0],
            'expected_saved_times':expected_count,'expected_final_time_s':fixture['endTime_s'],'dt_s':fixture['dt_s'],
            'four_statuses':{'execution':'COMPLETED' if coverage else 'FAILED','numerical':'PASS' if all(x=='PASS' for x in gates.values()) else 'FAIL',
                             'model_applicability':'APPLICABLE','experimental_validation':'NOT_APPLICABLE'},
            'gates':gates,'maximum_relative_errors':maxerrors,'A0_J':A0,'initial_mass_perturbation_L1_kg':mass_scale,
            'delta_mass_kg':float(mass[-1]-mass[0]),'BDF_mass_storage_aggregate_kg':bdfM,
            'delta_G_J':float(G[-1]-G[0]),'BDF_G_storage_aggregate_J':bdfG,
            'BDF_mass_relative_perturbation':abs(bdfM)/mass_scale if mass_scale else None,'BDF_G_relative_A0':abs(bdfG)/A0,
            'max_characteristic_map_defect_m':float(max(values['characteristic_map_defect_m'])),
            'min_characteristic_jacobian_bound':1-C0*(1+1/P0)**((GAMMA-1)/(2*GAMMA))*(GAMMA+1)/(2*GAMMA)*2*math.pi/(P0-1)*times[-1][0],
            'input_provenance':{'fixture_manifest_sha256':sha(case/'fixture_manifest.json'),'consumed_files':recorder.count,'consumed_bytes':recorder.bytes,
                                'fixture_input_hash_mismatches':recorder.issues,'hash_evidence':str((OUT/(case.name+'_consumed_files.csv')).relative_to(REPO)),
                                'producer_summary_sha256':sha(producer_path) if producer_path.exists() else None},
            'contract_sha256':sha(HERE/'NATIVE_TUBE_CONTRACT.json'),'code_sha256':sha(Path(__file__)),'independent_parser_sha256':sha(HERE/'raw_field_replay.py'),
            'scope':'Fixed periodic analytic fixture, inviscid ideal gas, before characteristic crossing; no GCL/ALE, actual-engine or experimental-validation claim',
            'conservation_limit':'BDF aggregate of corrected saved cell states is not a full nonlinear-stage/face-interpolated EEqn residual',
            'resource':{'wall_seconds':time.monotonic()-started,'process_max_rss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    (OUT/(case.name+'_native_replay.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('cases',nargs='+');args=ap.parse_args()
    assert sha(HERE/'NATIVE_TUBE_CONTRACT.json')==(HERE/'NATIVE_TUBE_CONTRACT.sha256').read_text().split()[0]
    reader.parser_selfcheck();OUT.mkdir(parents=True,exist_ok=True)
    for name in args.cases:
        case=Path(name)
        if not case.is_absolute():case=REPO/'Valveless/C6_Verification/cases'/name
        result=audit(case)
        print(json.dumps({'case':case.name,'four_statuses':result['four_statuses'],'max_errors':result['maximum_relative_errors'],'gates':result['gates']}),flush=True)


if __name__=='__main__':
    main()
