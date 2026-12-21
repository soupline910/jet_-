#!/usr/bin/env python3
"""Independent .inp/.frd/.dat thermal coupon audit. No producer imports."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import numpy as np

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
BASE=REPO/'Turbojet/C6_Verification/geometry/structure/coupon_attempts/syntax_nset_wrap'
OUT=REPO/'Turbojet/C6_Verification/independent_checks'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def deck(path):
    entries=[];active=None
    for line in path.read_text().splitlines():
        line=line.strip()
        if not line or line.startswith('**'):continue
        if line.startswith('*'):
            active={'key':line.split(',')[0][1:].upper(),'header':line.upper(),'rows':[]};entries.append(active)
        elif active is not None:active['rows'].append([x.strip()for x in line.split(',')if x.strip()])
    def section(key):return next(e for e in entries if e['key']==key)
    nodes={int(row[0]):np.array(list(map(float,row[1:])))for row in section('NODE')['rows']}
    elements={int(row[0]):list(map(int,row[1:]))for row in section('ELEMENT')['rows']}
    return entries,nodes,elements,section

def dat_sections(path):
    result={};current=None
    for line in path.read_text().splitlines():
        s=line.strip()
        if s.startswith('temperatures '):current='temperature';result[current]=[]
        elif s.startswith('heat flux '):current='heat_flux';result[current]=[]
        elif s.startswith('displacements '):current='displacement';result[current]=[]
        elif s.startswith('stresses '):current='stress';result[current]=[]
        elif current and re.match(r'^\d+\s',s):result[current].append([float(x.replace('D','E'))for x in s.split()])
    return {key:np.array(value)for key,value in result.items()}

def frd_mesh(path):
    nodes={};elements={};mode=None;last=None
    for line in path.read_text().splitlines():
        tokens=line.split()
        if not tokens:continue
        if tokens[0]=='2C':mode='nodes';continue
        if tokens[0]=='3C':mode='elements';continue
        if tokens[0]=='-3':mode=None;continue
        if mode=='nodes' and tokens[0]=='-1':nodes[int(tokens[1])]=np.array(list(map(float,tokens[2:])))
        elif mode=='elements' and tokens[0]=='-1':last=int(tokens[1]);elements[last]=[]
        elif mode=='elements' and tokens[0]=='-2':elements[last].extend(map(int,tokens[1:]))
    return nodes,elements

def jacobian_min(nodes,elements):
    signs=np.array([[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]])
    minimum=np.inf
    for conn in elements.values():
        xyz=np.array([nodes[i]for i in conn])
        for xi in np.array(np.meshgrid(*[[-1/np.sqrt(3),1/np.sqrt(3)]]*3)).reshape(3,-1).T:
            grad=np.empty((8,3))
            for axis in range(3):
                others=[a for a in range(3)if a!=axis]
                grad[:,axis]=signs[:,axis]*np.prod(1+signs[:,others]*xi[others],axis=1)/8
            minimum=min(minimum,float(np.linalg.det(xyz.T@grad)))
    return minimum

def audit(folder):
    kind='conduction' if 'conduction' in folder.name else 'expansion'
    entries,nodes,elements,section=deck(folder/'model.inp')
    native_nodes,native_elements=frd_mesh(folder/'model.frd')
    raw=dat_sections(folder/'model.dat')
    meta=json.loads((folder/'mesh_contract.json').read_text());execution=json.loads((folder/'execution.json').read_text())
    mesh_checks={'input_node_ids_match_contract':set(nodes)=={row[0]for row in meta['nodes']},
                 'input_node_coordinates_match_contract':all(np.array_equal(nodes[row[0]],row[1:])for row in meta['nodes']),
                 'input_connectivity_match_contract':elements=={row[0]:row[1:]for row in meta['elements']},
                 'native_frd_node_ids_match_input':set(native_nodes)==set(nodes),
                 'native_frd_connectivity_match_input':native_elements==elements,
                 'native_frd_coordinate_max_difference_m':max(float(max(abs(nodes[i]-native_nodes[i])))for i in nodes),
                 'minimum_recomputed_gauss_Jacobian_m3':jacobian_min(native_nodes,native_elements),
                 'deck_hash_matches_mesh_contract':sha(folder/'model.inp')==meta['deck_sha256'],
                 'deck_hash_matches_execution':sha(folder/'model.inp')==execution['deck_sha256']}
    x=np.array([nodes[i][0]for i in sorted(nodes)])
    if kind=='conduction':
        k=float(section('CONDUCTIVITY')['rows'][0][0]);Tleft=300.;Tright=400.;length=max(x)-min(x)
        values=raw['temperature'];expected=np.array([Tleft+(Tright-Tleft)*(nodes[int(row[0])][0]-min(x))/length for row in values])
        error=float(max(abs(values[:,1]-expected)))
        flux_exact=np.array([-k*(Tright-Tleft)/length,0,0]);flux_error=float(np.max(abs(raw['heat_flux'][:,2:]-flux_exact)))
        qoi={'temperature_max_error_K':error,'temperature_nonzero_scale_K':100.,'temperature_relative':error/100.,
             'heat_flux_exact_W_m2':flux_exact.tolist(),'heat_flux_vector_max_component_error_W_m2':flux_error,'heat_flux_relative':flux_error/30000.,
             'n_nodal_temperature_outputs':len(values),'n_expected_nodes':len(nodes),'n_integration_flux_outputs':len(raw['heat_flux']),
             'temperature_gate':'PASS' if error/100<=1e-6 else 'FAIL','heat_flux_gate':'PASS' if flux_error/30000<=1e-6 else 'FAIL'}
        coverage=len(values)==len(nodes) and len(raw['heat_flux'])==8*len(elements)
    else:
        alpha=float(section('EXPANSION')['rows'][0][0]);E=float(section('ELASTIC')['rows'][0][0])
        initial=float(section('INITIAL CONDITIONS')['rows'][0][1]);final=float(section('TEMPERATURE')['rows'][0][1]);delta=final-initial
        values=raw['displacement'];expected=np.array([alpha*delta*nodes[int(row[0])]for row in values])
        error=float(np.max(abs(values[:,1:]-expected)));scale=alpha*delta*(max(x)-min(x))
        stress=float(np.max(abs(raw['stress'][:,2:])))
        qoi={'deltaT_K':delta,'alpha_K_inv':alpha,'E_Pa':E,'tip_axial_expansion_exact_m':scale,
             'displacement_vector_max_component_error_m':error,'displacement_relative':error/scale,
             'stress_max_component_abs_Pa':stress,'stress_nonzero_scale_Pa':E*alpha*delta,'stress_relative':stress/(E*alpha*delta),
             'n_nodal_displacement_outputs':len(values),'n_expected_nodes':len(nodes),'n_integration_stress_outputs':len(raw['stress']),
             'displacement_gate':'PASS' if error/scale<=1e-6 else 'FAIL','stress_gate':'PASS' if stress/(E*alpha*delta)<=1e-6 else 'FAIL'}
        coverage=len(values)==len(nodes) and len(raw['stress'])==8*len(elements)
    passed=coverage and all(value=='PASS'for key,value in qoi.items()if key.endswith('_gate')) and all(value for value in mesh_checks.values()if isinstance(value,bool)) and mesh_checks['minimum_recomputed_gauss_Jacobian_m3']>0
    return {'case_id':folder.name,'kind':kind,'n_axial':meta['n_axial'],
            'four_statuses':{'execution':'COMPLETED' if execution['exit_code']==0 and coverage else 'FAILED','numerical':'PASS' if passed else 'FAIL','model_applicability':'APPLICABLE','experimental_validation':'NOT_APPLICABLE'},
            'qoi':qoi,'mesh_checks':mesh_checks,
            'provenance':{name:{'path':str((folder/name).relative_to(REPO)),'bytes':(folder/name).stat().st_size,'sha256':sha(folder/name)}for name in ['model.inp','model.dat','model.frd','mesh_contract.json','execution.json','native.log']},
            'limits':'Synthetic constant-property mathematical fixture; no engine hot load, weld, contact, rotor stability, material allowable or lifetime validation. Exact linear field is roundoff/print-precision dominated; no GCI claim.'}

def main():
    assert sha(HERE/'THERMAL_COUPON_CONTRACT.json')==(HERE/'THERMAL_COUPON_CONTRACT.sha256').read_text().split()[0]
    cases=[audit(folder)for folder in sorted(BASE.glob('C6_*_n*')) if folder.is_dir()]
    result={'schema':'C6-independent-thermal-coupons-v1','utc':datetime.now(timezone.utc).isoformat(),
            'contract_sha256':sha(HERE/'THERMAL_COUPON_CONTRACT.json'),'code_sha256':sha(Path(__file__)),'cases':cases,
            'four_statuses':{'execution':'COMPLETED','numerical':'PASS' if all(row['four_statuses']['numerical']=='PASS' for row in cases) else 'FAIL','model_applicability':'APPLICABLE','experimental_validation':'NOT_APPLICABLE'},
            'setup_attempts':'Prior loader-path and overlength NSET-line setup failures remain in producer coupon_attempts; these are separate from mathematical physics verification.'}
    (OUT/'thermal_coupon_replay.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'four_statuses':result['four_statuses'],'cases':[{k:row[k]for k in ['case_id','qoi','four_statuses']}for row in cases]}))

if __name__=='__main__':main()
