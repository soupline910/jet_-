#!/usr/bin/env python3
"""Independently compare actual saved CFD initial/boundary/mesh files to freeze."""
from pathlib import Path
import hashlib,json,math,re
import numpy as np
from independent_cfd import mesh,field,strip,brace,compare,NUM,listbody

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
def value(text,key):return float(re.search(r'\b'+key+r'\s+('+NUM+r')\s*;',text).group(1))
def boundary(path,name):
    text=strip(path.read_text());b=brace(text,text.index('boundaryField'));match=re.search(r'\b'+name+r'\s*\{',b);return brace(b,match.start())
def main():
    params=json.loads((ROOT/'shared/parameters.json').read_text());cold=params['cold_cfd'];cases=[]
    for case in sorted((ROOT/'03_gas_exchange/cfd/cases').iterdir()):
        if not (case/'results.json').exists():continue
        m=mesh(case);meta=json.loads((case/'case_manifest.json').read_text());pa=cold['ambient_static_p_Pa'];ta=cold['ambient_static_T_K'];R=cold['R_J_kgK'];gamma=cold['gamma'];checks={};stations=[]
        _,neighbor_body=listbody(strip((case/'constant/polyMesh/neighbour').read_text()));neighbor=np.fromstring(neighbor_body,sep=' ',dtype=int)
        for station_index,(x,radius) in enumerate(cold['stations_m']):
            repeated_upstream=station_index+1<len(cold['stations_m']) and cold['stations_m'][station_index+1][0]==x
            repeated_downstream=station_index>0 and cold['stations_m'][station_index-1][0]==x
            if repeated_upstream or repeated_downstream:
                selected=[]
                for face_index,face in enumerate(m['faces']):
                    vertices=m['points'][face]
                    if max(abs(vertices[:,0]-x))>=1e-8:continue
                    adjacent=[m['owner'][face_index]]+([neighbor[face_index]] if face_index<len(neighbor) else [])
                    if any((m['C'][cell,0]<x-1e-10 if repeated_upstream else m['C'][cell,0]>x+1e-10) for cell in adjacent):selected.extend(face)
                actual=float(np.max(np.linalg.norm(m['points'][selected,1:],axis=1)))
            else:
                ids=abs(m['points'][:,0]-x)<1e-8;actual=float(np.max(np.linalg.norm(m['points'][ids,1:],axis=1)))
            stations.append(dict(x_m=x,radius_m=actual,expected_radius_m=radius,passed=abs(actual-radius)<=max(.0001,.001*radius)))
        reference_volume=sum(math.pi*(b[0]-a[0])*(a[1]*a[1]+a[1]*b[1]+b[1]*b[1])/3 for a,b in zip(cold['stations_m'][:-1],cold['stations_m'][1:]))
        factor=2*math.pi/math.sin(math.radians(cold['wedge_angle_deg']));actual_volume=float(sum(m['V'])*factor);checks['axisymmetric_straightened_volume']=compare(reference_volume,actual_volume)
        for name in ['inlet','outlet']:
            p=boundary(case/'0/p',name);T=boundary(case/'0/T',name);U=boundary(case/'0/U',name)
            checks[name+'_p_type']=dict(pass_all=bool(re.search(r'\btype\s+fixedValue\s*;',p)))
            checks[name+'_p_value']=compare(float(re.search(r'\bvalue\s+uniform\s+('+NUM+r')',p).group(1)),pa)
            checks[name+'_T_type']=dict(pass_all=bool(re.search(r'\btype\s+inletOutlet\s*;',T)))
            checks[name+'_T_inflow']=compare(float(re.search(r'\binletValue\s+uniform\s+('+NUM+r')',T).group(1)),ta)
            checks[name+'_U_type']=dict(pass_all=bool(re.search(r'\btype\s+pressureInletOutletVelocity\s*;',U)))
        checks['wall_U_slip']=dict(pass_all=bool(re.search(r'\btype\s+slip\s*;',boundary(case/'0/U','wall'))))
        checks['wall_T_adiabatic']=dict(pass_all=bool(re.search(r'\btype\s+zeroGradient\s*;',boundary(case/'0/T','wall'))))
        thermo=strip((case/'constant/thermophysicalProperties').read_text());checks['Cp']=compare(value(thermo,'Cp'),gamma*R/(gamma-1));checks['mu']=compare(value(thermo,'mu'),cold['mu_Pa_s']);checks['Pr']=compare(value(thermo,'Pr'),cold['Pr'])
        effective_R=8314.4700665/value(thermo,'molWeight');checks['R_OpenFOAM_v1912_calibrated_RR']=compare(effective_R,R)
        control=strip((case/'system/controlDict').read_text());checks['end_time']=compare(value(control,'endTime'),cold['end_time_s']);checks['dt_manifest_vs_control']=compare(value(control,'deltaT'),meta['dt_s'])
        p,_,_=field(case/'0/p',m['ncell'],m['patches']);T,_,_=field(case/'0/T',m['ncell'],m['patches']);U,_,_=field(case/'0/U',m['ncell'],m['patches'],3)
        pulse=meta['pulse'];expected=pa+pulse['amplitude_Pa']*np.exp(-.5*((m['C'][:,0]-meta['case_physical']['chamber_center_m'])/pulse['sigma_m'])**2)
        checks['fullpath_initial_Gaussian_pressure']=compare(p-pa,expected-pa);checks['serialized_initial_Gaussian_pressure']=compare(p-pa,np.array([float(format(x,'.14g')) for x in expected])-pa);checks['14sigfig_initial_quantization_bound']=dict(pass_all=bool(max(abs(p-expected))<=5e-9+1e-10),max_absolute_Pa=float(max(abs(p-expected))),expected_half_quantum_Pa=5e-9);checks['initial_isentropic_T']=compare(T,ta*(p/pa)**((gamma-1)/gamma));checks['initial_zero_U']=compare(U,np.zeros_like(U))
        cases.append(dict(case=case.name,checks=checks,actual_station_measurements=stations,pass_all=all(v['pass_all'] for v in checks.values()) and all(v['passed'] for v in stations),
                          source_hash=meta['shared_source']['sha256'],actual_cold_domain_volume_m3=actual_volume,reference_straightened_volume_m3=reference_volume))
    r=dict(cases=cases,all_pass=all(c['pass_all'] for c in cases),scope='Actual cold fixed-open straightened sleeve/wedge initial, boundary and scalar property contract only. Excludes real U curvature, actual six rectangular ports, reed motion and physical cap/service features of full CAD.')
    (HERE/'cfd_contract_replay.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n');print(json.dumps(r))

if __name__=='__main__':main()
