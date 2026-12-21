#!/usr/bin/env python3
"""Direct h-equation storage, retaining earlier nominal-EOS ledgers unchanged."""
from datetime import datetime,timezone
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import numpy as np
import raw_field_replay as reader

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

class Recorder:
    def __init__(self,out):
        self.seen=set()
        self.file=out.open('w',newline='')
        self.writer=csv.writer(self.file)
        self.writer.writerow(['path','bytes','sha256'])
    def read(self,path):
        data=path.read_bytes()
        if path not in self.seen:
            self.seen.add(path)
            self.writer.writerow([str(path.relative_to(REPO)),len(data),hashlib.sha256(data).hexdigest()])
        return data
    def close(self):self.file.close()

def storage(case,time,m,V,cp,record):
    n=m['ncell'];patches=m['patches'];path=case/time
    p,_=reader.field(path/'p',n,patches,'p',record)
    T,_=reader.field(path/'T',n,patches,'T',record)
    U,_=reader.field(path/'U',n,patches,'U',record)
    if (path/'rho').exists():
        rho,_=reader.field(path/'rho',n,patches,'rho',record)
        convention='saved rho'
    else:
        rho=p/(287.05*T)
        convention='assumed p/(nominal R*T), rho not saved at initial time'
    if not all(np.all(np.isfinite(a)) for a in [p,T,U,rho]) or not all(np.all(a>0) for a in [p,T,rho]):
        raise ValueError('Nonfinite/nonpositive primitive state')
    K=np.sum(U*U,axis=1)/2
    gh=float(np.sum((cp*rho*(T-293.15)-(p-101325.)+rho*K)*V))
    eos=float(np.sum((p-rho*287.05*T)*V))
    return {'time':time,'G_h_J':gh,'EOS_defect_integral_J':eos,
            'EOS_R_median_J_kgK':float(np.median(p/(rho*T))),'initial_rho_convention':convention}

def pulse(engine):
    out=REPO/engine/'C6_Verification/independent_checks'
    replay=json.loads((out/'raw_replay.json').read_text())
    record=Recorder(out/'source_h_storage_consumed_files.csv')
    rows=[]
    for row in replay['cases']:
        case=REPO/row['source_case'];level=case.name
        meta=json.loads(record.read(case/'case_manifest.json'))
        cp=float(re.search(r'\bCp\s+([^;]+)',record.read(case/'constant/thermophysicalProperties').decode())[1])
        nominal_cp=meta['environment']['gamma']*287.05/(meta['environment']['gamma']-1)
        m=reader.mesh(case,record);V=m['V']*row['identity'].get('full_circle_factor',2*math.pi/math.sin(math.radians(5)))
        history_path=out/(level+'_history.csv')
        h=np.genfromtxt(record.read(history_path).decode().splitlines(),delimiter=',',names=True)
        times=sorted([(reader.numeric_time(path),path) for path in case.iterdir() if reader.numeric_time(path) is not None])
        minimum_boundary_T=math.inf
        for _,path in times:
            text=reader.cleaned(record.read(path/'T'))
            part=text.split('boundaryField',1)[1]
            body,_=reader.grouped(part,part.index('{'),'{','}')
            for name,content in reader.named_dicts(body):
                if name in ['inlet','outlet']:
                    values=reader.values_after(content,'value',m['patches'][name]['nFaces'],1)
                    minimum_boundary_T=min(minimum_boundary_T,float(min(values)))
        assert minimum_boundary_T>0
        first=storage(case,times[0][1].name,m,V,cp,record)
        last=storage(case,times[-1][1].name,m,V,cp,record)
        fG=reader.integration(h['FG_W'],h['time_s'])
        fQ=reader.integration(h['Fq_W'],h['time_s'])*cp/nominal_cp
        numerator=last['G_h_J']-first['G_h_J']+fG+fQ
        A0=row['calculated']['initial_linear_acoustic_energy_J']
        # |T-T0| <= T+T0 because all inspected boundary T > 0;
        # cp*T <= cp*T+K, K>=0. This avoids a guessed temperature bound.
        cp_flux_bound=abs(cp-nominal_cp)*(row['calculated']['gross_total_enthalpy_throughput_J']/nominal_cp+293.15*row['calculated']['gross_mass_throughput_kg'])
        relative=abs(numerator)/A0;error_bound=cp_flux_bound/A0
        gate='PASS' if relative+error_bound<=.01 else 'FAIL' if relative-error_bound>.01 else 'INSUFFICIENT'
        rows.append({'case_id':row['case_id'],'candidate':row['candidate'],'Cp_literal_J_kgK':cp,'Cp_nominal_J_kgK':nominal_cp,
                     'initial':first,'final':last,'G_h_endpoint_residual_J':numerator,'A0_J':A0,'relative_acoustic_scale':relative,
                     'flux_coefficient_roundoff_bound_J':cp_flux_bound,'relative_roundoff_bound':error_bound,
                     'minimum_open_boundary_T_K':minimum_boundary_T,'historical_R_form_residual_J':row['calculated']['gauge_energy_balance_error_J'],
                     'numerical_gate':gate,'four_statuses':{'execution':'COMPLETED','numerical':gate,'model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE'}})
    record.close()
    result={'schema':'C6-independent-direct-h-storage-v1','utc':datetime.now(timezone.utc).isoformat(),'engine':engine,'cases':rows,
            'addendum_sha256':sha(HERE/'SOURCE_H_STORAGE_ADDENDUM.json'),'code_sha256':sha(Path(__file__)),
            'provenance_csv':str((out/'source_h_storage_consumed_files.csv').relative_to(REPO)),
            'limits':['Direct h storage uses literal Cp and saved p,rho,T,U; initial rho is explicitly nominal-R-derived.',
                      'Boundary heat flux rescaled to literal Cp; nominal Cp in saved FG has a rigorous positive-T enthalpy/gross-throughput bound.',
                      'Endpoint reconstruction is not a full nonlinear-stage discrete equation residual. Historical ledger unchanged.']}
    (out/'source_h_storage.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'engine':engine,'direct_h_relative':[x['relative_acoustic_scale'] for x in rows],'gates':[x['numerical_gate'] for x in rows]}))

def native():
    out=REPO/'Valveless/C6_Verification/independent_checks'
    for replay_path in out.glob('tube_*_native_replay.json'):
        row=json.loads(replay_path.read_text());case=REPO/row['case']
        if row['kind']!='simplewave':continue
        record=Recorder(out/(case.name+'_source_h_consumed_files.csv'))
        cp=float(re.search(r'\bCp\s+([^;]+)',record.read(case/'constant/thermophysicalProperties').decode())[1])
        m=reader.mesh(case,record);V=m['V']*2*math.pi/math.sin(math.radians(5))
        times=sorted([(reader.numeric_time(path),path) for path in case.iterdir() if reader.numeric_time(path) is not None])
        selected=[times[i][1].name for i in [0,1,-2,-1]]
        states=[storage(case,t,m,V,cp,record) for t in selected]
        a,b,c,d=[s['G_h_J'] for s in states]
        residual=d-a+.5*((d-c)-(b-a))
        relative=abs(residual)/row['A0_J']
        record.close()
        result={'case':row['case'],'source':'rhoPimpleFoam h equation, direct rho*Cp*T-p storage','Cp_literal_J_kgK':cp,
                'states':states,'G_h_BDF_storage_residual_J':residual,'A0_J':row['A0_J'],'G_h_BDF_relative_A0':relative,
                'historical_R_form_BDF_relative_A0':row['BDF_G_relative_A0'],
                'four_statuses':{'execution':'COMPLETED','numerical':'PASS' if relative<=.01 else 'FAIL','model_applicability':'APPLICABLE','experimental_validation':'NOT_APPLICABLE'},
                'addendum_sha256':sha(HERE/'SOURCE_H_STORAGE_ADDENDUM.json'),'code_sha256':sha(Path(__file__)),
                'input_replay_sha256':sha(replay_path),'limits':'Nominal-R-derived initial rho; periodic cancellation; saved corrected-state BDF storage aggregate, not all nonlinear stage/face fluxes'}
        (out/(case.name+'_source_h_storage.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        print(json.dumps({'case':case.name,'direct_h_G_relative_A0':relative,'gate':result['four_statuses']['numerical']}))

def main():
    assert sha(HERE/'SOURCE_H_STORAGE_ADDENDUM.json')==(HERE/'SOURCE_H_STORAGE_ADDENDUM.sha256').read_text().split()[0]
    for engine in ['Valveless','Valved']:pulse(engine)
    native()

if __name__=='__main__':main()
