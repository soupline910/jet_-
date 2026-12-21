#!/usr/bin/env python3
"""C6 independent saved-field checker. No producer/checker imports.

Only one saved time is held in memory. The mesh uses face-centroid triangle
fans and cell-local origins, independently of the original origin-tetra reader.
Original files are read-only; advisory DONTNEED releases clean read cache.
"""
from __future__ import annotations
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import time
import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
COMMENTS = re.compile(r'/\*.*?\*/|//[^\n]*', re.S)
HEAD = re.compile(r'\bFoamFile\s*\{[^{}]*\}', re.S)
FIELDS = {'p': (1, [1,-1,-2,0,0,0,0]), 'T': (1,[0,0,0,1,0,0,0]),
          'U': (3,[0,1,-1,0,0,0,0]), 'rho': (1,[1,-3,0,0,0,0,0]),
          'phi': (1,[1,0,-1,0,0,0,0])}


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Evidence:
    def __init__(self, engine, out):
        self.out = out
        self.manifest_paths = [REPO/'Shared/ReviewData'/engine/'manifest.json',
                               REPO/engine/'C5_Integrated_Pulsejet/07_verification/verification_manifest.json']
        self.expected = {}
        self.manifest_hashes = {}
        for path in self.manifest_paths:
            data = path.read_bytes()
            self.manifest_hashes[str(path.relative_to(REPO))] = digest(data)
            meta = json.loads(data)
            if 'files' in meta:
                self.expected.update(meta['files'])
            else:
                self.expected.update(meta.get('consumed_inputs_and_producer_outputs', {}))
        self.file = (out/'consumed_files.csv').open('w', newline='')
        self.writer = csv.DictWriter(self.file, ['path','bytes','sha256','manifest_expected_sha256','manifest_match'])
        self.writer.writeheader()
        self.seen = set()
        self.counts = {'files':0,'bytes':0,'matched':0,'mismatched':0,'unlisted':0}
        self.issues = []

    def read(self, path):
        path = Path(path)
        with path.open('rb') as f:
            data = f.read()
            if hasattr(os, 'posix_fadvise'):
                os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
        rel = str(path.relative_to(REPO))
        if rel not in self.seen:
            self.seen.add(rel)
            sha = digest(data)
            expected = self.expected.get(rel)
            match = None if expected is None else sha == expected['sha256'] and len(data) == expected['bytes']
            self.writer.writerow(dict(path=rel, bytes=len(data), sha256=sha,
                                     manifest_expected_sha256=expected['sha256'] if expected else '',
                                     manifest_match='UNLISTED' if match is None else 'PASS' if match else 'FAIL'))
            self.counts['files'] += 1
            self.counts['bytes'] += len(data)
            self.counts['unlisted' if match is None else 'matched' if match else 'mismatched'] += 1
            if match is False:
                self.issues.append(rel)
        return data

    def close(self):
        self.file.close()


def cleaned(data):
    text = data.decode('utf-8')
    if not re.search(r'\bformat\s+ascii\s*;', text):
        raise ValueError('Only declared ASCII OpenFOAM supported')
    return HEAD.sub('', COMMENTS.sub('', text))


def grouped(text, start, opening='(', closing=')'):
    if text[start] != opening:
        raise ValueError('Expected opening group')
    level = 1
    i = start+1
    while level and i < len(text):
        level += (text[i] == opening) - (text[i] == closing)
        i += 1
    if level:
        raise ValueError('Unclosed group')
    return text[start+1:i-1], i


def list_data(text):
    match = re.search(r'(?m)^\s*(\d+)\s*\(', text)
    if not match:
        raise ValueError('No top-level OpenFOAM list')
    body, end = grouped(text, match.end()-1)
    return int(match[1]), body


def values_after(text, key, count, width):
    match = re.search(r'\b'+re.escape(key)+r'\s+(uniform|nonuniform)\b', text)
    if not match:
        return None
    tail = text[match.end():].lstrip()
    if match[1] == 'uniform':
        scalar = tail.split(';',1)[0].strip(' \n\r\t()')
        val = np.fromstring(scalar, sep=' ')
        if val.size != width:
            raise ValueError(f'{key}: invalid uniform field')
        return np.broadcast_to(val, (count,width)).copy() if width > 1 else np.full(count,val[0])
    if count == 0 and re.fullmatch(r'0\s*\(\s*\)\s*;.*',tail,re.S):
        return np.empty((0,width)) if width>1 else np.empty(0)
    if not tail.startswith('List<'):
        raise ValueError('Unsupported nonuniform list syntax')
    n, body = list_data(tail[tail.index('>')+1:])
    data = np.fromstring(body.translate(str.maketrans({'(':' ',')':' '})), sep=' ')
    if n != count or data.size != n*width:
        raise ValueError(f'{key}: size {n}/{data.size}, expected {count}/{count*width}')
    return data.reshape(n,width) if width > 1 else data


def named_dicts(text):
    i = 0
    while i < len(text):
        match = re.search(r'([A-Za-z_]\w*)\s*\{', text[i:])
        if not match:
            break
        name = match[1]
        pos = i+match.end()-1
        body, i = grouped(text, pos, '{','}')
        yield name, body


def field(path, ninternal, patches, name, evidence):
    text = cleaned(evidence.read(path))
    width, expected_dims = FIELDS[name]
    dim = re.search(r'\bdimensions\s*\[([^]]+)\]', text)
    if dim is None or list(map(float,dim[1].split())) != expected_dims:
        raise ValueError(f'Unexpected dimensions for {path}')
    inside = values_after(text,'internalField',ninternal,width)
    if inside is None:
        raise ValueError('Missing internalField')
    part = text.split('boundaryField',1)[1]
    body, _ = grouped(part,part.index('{'),'{','}')
    boundary = {key:values_after(value,'value',patches[key]['nFaces'],width)
                for key,value in named_dicts(body) if key in patches}
    return inside, boundary


def polyhedra(points, faces, owner, neighbour):
    nc = int(np.max(owner))+1
    face_refs = np.array([points[idx].mean(axis=0) for idx in faces])
    origins = np.zeros((nc,3))
    facecounts = np.zeros(nc)
    np.add.at(origins,owner,face_refs)
    np.add.at(facecounts,owner,1)
    np.add.at(origins,neighbour,face_refs[:len(neighbour)])
    np.add.at(facecounts,neighbour,1)
    origins /= facecounts[:,None]
    volume = np.zeros(nc)
    moment = np.zeros((nc,3))
    sf = np.zeros((len(faces),3))
    cf = np.zeros_like(sf)
    for fid, idx in enumerate(faces):
        vertices = points[idx]
        a = face_refs[fid]
        b, c = vertices,np.roll(vertices,-1,axis=0)
        triangle_area = np.cross(b-a,c-a)/2
        weights = np.linalg.norm(triangle_area,axis=1)
        sf[fid] = triangle_area.sum(axis=0)
        cf[fid] = np.sum((a+b+c)*weights[:,None]/3,axis=0)/weights.sum()
        for cell, sign in [(int(owner[fid]),1)]+([(int(neighbour[fid]),-1)] if fid<len(neighbour) else []):
            q = origins[cell]
            tv = sign*np.einsum('ij,ij->i',np.broadcast_to(a-q,b.shape),np.cross(b-q,c-q))/6
            volume[cell] += tv.sum()
            moment[cell] += np.sum(tv[:,None]*(q+a+b+c)/4,axis=0)
    if not np.all(volume>0):
        raise ValueError('Non-positive independent cell volume')
    return volume, moment/volume[:,None], sf, cf


def mesh(case, evidence):
    folder = case/'constant/polyMesh'
    n, body = list_data(cleaned(evidence.read(folder/'points')))
    points = np.fromstring(body.translate(str.maketrans({'(':' ',')':' '})),sep=' ').reshape(n,3)
    n, body = list_data(cleaned(evidence.read(folder/'faces')))
    faces = []
    for line in body.splitlines():
        if line.strip():
            count, ids = line.strip().split('(',1)
            idx = np.fromstring(ids.rstrip().rstrip(')'),sep=' ',dtype=int)
            if len(idx)!=int(count):
                raise ValueError('Face vertex count mismatch')
            faces.append(idx)
    if len(faces)!=n:
        raise ValueError('Face list mismatch')
    n, body = list_data(cleaned(evidence.read(folder/'owner')))
    owner = np.fromstring(body,sep=' ',dtype=int)
    if owner.size!=n:
        raise ValueError('Owner size mismatch')
    n, body = list_data(cleaned(evidence.read(folder/'neighbour')))
    neighbour = np.fromstring(body,sep=' ',dtype=int)
    if neighbour.size!=n:
        raise ValueError('Neighbour size mismatch')
    patches = {}
    for name, body in named_dicts(cleaned(evidence.read(folder/'boundary'))):
        patches[name] = {k:int(re.search(r'\b'+k+r'\s+(\d+)',body)[1]) for k in ['nFaces','startFace']}
    volume, centres, sf, cf = polyhedra(points,faces,owner,neighbour)
    return dict(V=volume,C=centres,Sf=sf,Cf=cf,owner=owner,ncell=len(volume),ninternal=len(neighbour),patches=patches)


def parser_selfcheck():
    pts = np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,0],[0,0,1],[1,0,1],[1,1,1],[0,1,1]],float)
    faces = [np.array(x) for x in [[0,3,2,1],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]]]
    v,c,sf,cf = polyhedra(pts,faces,np.zeros(6,dtype=int),np.array([],dtype=int))
    assert abs(v[0]-1)<1e-14 and np.max(abs(c[0]-.5))<1e-14 and np.max(abs(sf.sum(axis=0)))<1e-14
    text = 'internalField nonuniform List<vector> 2 ((1 2 3)(4 5 6));'
    assert np.array_equal(values_after(text,'internalField',2,3),np.array([[1,2,3],[4,5,6]]))
    assert np.array_equal(values_after('value uniform 7;','value',2,1),np.array([7,7]))
    return {'status':'PASS','unit_cube_volume_m3':float(v[0]),'unit_cube_centroid_m':c[0].tolist(),
            'closed_surface_area_vector_m2':sf.sum(axis=0).tolist(),'field_fixture':'uniform scalar and nonuniform vector count/order'}


def comparison(a,b):
    a,b = np.asarray(a),np.asarray(b)
    err = abs(a-b)
    bound = np.maximum(1e-9,1e-8*np.maximum(abs(a),abs(b)))
    return {'status':'PASS' if np.all(err<=bound) else 'FAIL','max_abs_difference':float(np.max(err)),
            'exceedances':int(np.sum(err>bound))}


def integration(y,t):
    return float(np.sum((y[1:]+y[:-1])*np.diff(t)/2))


def numeric_time(path):
    try:
        value=float(path.name)
        return value if path.is_dir() and math.isfinite(value) else None
    except ValueError:
        return None


def process_case(engine, level, evidence, out, case_override=None, direct_h=False):
    root = REPO/engine/'C5_Integrated_Pulsejet'
    case = Path(case_override) if case_override is not None else root/'03_gas_exchange/cfd/cases'/level
    meta = json.loads(evidence.read(case/'case_manifest.json'))
    shared_data = evidence.read(root/'shared/parameters.json')
    shared = json.loads(shared_data)
    meshdata = mesh(case,evidence)
    env = meta['environment']
    pa,ta,R,g = [env[x] for x in ['pressure_Pa','temperature_K','R_J_kgK','gamma']]
    cp,cv = g*R/(g-1),R/(g-1)
    cp_literal=float(re.search(r'\bCp\s+([^;]+)',evidence.read(case/'constant/thermophysicalProperties').decode())[1]) if direct_h else cp
    rho0 = pa/(R*ta)
    factor = 2*math.pi/math.sin(math.radians(meta['wedge_degrees']))
    volumes = meshdata['V']*factor
    stations = meta['case_physical']['stations_m']
    maxr = max(x[1] for x in stations)
    ends = [x[0] for x in stations if abs(x[1]-maxr)<1e-12]
    chamber = (meshdata['C'][:,0]>=min(ends))&(meshdata['C'][:,0]<=max(ends))
    times = sorted([(numeric_time(path),path) for path in case.iterdir() if numeric_time(path) is not None])
    if len(times)!=401 or times[0][0]!=0 or times[-1][0]!=.02:
        raise ValueError('Saved coverage differs from frozen contract')
    snapshots=[]
    ideal_audit={}
    prim_max=0.
    for value, path in times:
        data = {name:field(path/name,meshdata['ncell'],meshdata['patches'],name,evidence) for name in ['p','T','U']}
        p,pb = data['p']; T,Tb=data['T']; U,Ub=data['U']
        if (path/'rho').exists():
            rho,_=field(path/'rho',meshdata['ncell'],meshdata['patches'],'rho',evidence)
        else:
            assert value==0 and np.max(abs(U))==0
            rho=p/(R*T)
        if (path/'phi').exists():
            _, flux=field(path/'phi',meshdata['ninternal'],meshdata['patches'],'phi',evidence)
        else:
            assert value==0 and np.max(abs(U))==0
            flux={name:np.zeros(patch['nFaces']) for name,patch in meshdata['patches'].items()}
        K=np.einsum('ij,ij->i',U,U)/2
        Gdensity=cv*rho*(T-ta)-R*ta*(rho-rho0)+rho*K
        Adensity=(p-pa)**2/(2*g*pa)+rho0*K
        row={'time_s':value,'M_kg':float(np.sum(rho*volumes)),
             'E_J':float(np.sum(rho*(cv*T+K)*volumes)),
             'G_J':float(np.sum(Gdensity*volumes)),'A_J':float(np.sum(Adensity*volumes)),
             'G_minus_A_J':float(np.sum((Gdensity-Adensity)*volumes)),
             'pch_gauge_Pa':float(np.sum((p[chamber]-pa)*volumes[chamber])/sum(volumes[chamber])),
             'mass_out_kg_s':0.,'mass_gross_kg_s':0.,'FH_W':0.,'FH_gross_W':0.,'FG_W':0.,'Fq_W':0.,'Fvisc_W':0.,'primitive_phi_L1_kg_s':0.,
             'entropy_departure_max_cv_units':float(np.max(abs(np.log(T/ta)-(g-1)*np.log(rho/rho0)))),
             'EOS_max_relative':float(np.max(abs(p/(rho*R*T)-1)))}
        if direct_h:
            row.update(G_h_J=float(np.sum((cp_literal*rho*(T-ta)-(p-pa)+rho*K)*volumes)),FG_h_W=0.,Fq_h_W=0.)
        prim_max=max(prim_max,row['EOS_max_relative'])
        for name in ['inlet','outlet']:
            patch=meshdata['patches'][name]
            ids=np.arange(patch['startFace'],patch['startFace']+patch['nFaces'])
            owner=meshdata['owner'][ids]
            sf=meshdata['Sf'][ids]
            area=np.linalg.norm(sf,axis=1)
            normal=sf/area[:,None]
            delta=meshdata['Cf'][ids]-meshdata['C'][owner]
            dn=np.einsum('ij,ij->i',delta,normal)
            uu,tt=Ub[name],Tb[name]
            kinetic=np.einsum('ij,ij->i',uu,uu)/2
            mf=flux[name]*factor
            primitive=pb[name]/(R*tt)*np.einsum('ij,ij->i',uu,sf)*factor
            fh=mf*(cp*tt+kinetic)
            row['mass_out_kg_s']+=float(np.sum(mf))
            row['mass_gross_kg_s']+=float(np.sum(abs(mf)))
            row['FH_W']+=float(np.sum(fh));row['FH_gross_W']+=float(np.sum(abs(fh)))
            row['FG_W']+=float(np.sum(mf*(cp*(tt-ta)+kinetic)))
            row['Fq_W']+=float(np.sum(-env['mu_Pas']*cp/env['Pr']*(tt-T[owner])/dn*area*factor))
            dUx=(uu[:,0]-U[owner,0])/delta[:,0]
            row['Fvisc_W']+=float(np.sum(-normal[:,0]*(4*env['mu_Pas']/3)*dUx*uu[:,0]*area*factor))
            row['primitive_phi_L1_kg_s']+=float(np.sum(abs(mf-primitive)))
            if direct_h:
                row['FG_h_W']+=float(np.sum(mf*(cp_literal*(tt-ta)+kinetic)))
                row['Fq_h_W']+=float(np.sum(-env['mu_Pas']*cp_literal/env['Pr']*(tt-T[owner])/dn*area*factor))
            row[name+'_signed_out_kg_s']=float(np.sum(mf))
            row[name+'_gross_out_kg_s']=float(np.sum(np.maximum(mf,0)))
            row[name+'_gross_in_kg_s']=float(np.sum(np.maximum(-mf,0)))
        snapshots.append(row)
        if value==0:
            ctr=meta['case_physical']['chamber_center_m'];pulse=meta['pulse']
            ideal=pa+pulse['amplitude_Pa']*np.exp(-.5*((meshdata['C'][:,0]-ctr)/pulse['sigma_m'])**2)
            idealT=ta*(ideal/pa)**((g-1)/g)
            serial=np.array([float(format(v,'.14g')) for v in ideal])
            serialT=np.array([float(format(v,'.14g')) for v in idealT])
            centrepath=case/'initial_centres_reconstructed_from_mesh.csv'
            if not centrepath.exists() and case_override is not None:
                source_case=root/'03_gas_exchange/cfd/cases/coarse'
                for name in ['points','faces','owner','neighbour','boundary']:
                    assert digest(evidence.read(case/'constant/polyMesh'/name))==digest(evidence.read(source_case/'constant/polyMesh'/name))
                centrepath=source_case/'initial_centres_reconstructed_from_mesh.csv'
            producercentres=np.genfromtxt(evidence.read(centrepath).decode().splitlines()[1:],delimiter=',')
            executed=pa+pulse['amplitude_Pa']*np.exp(-.5*((producercentres[:,0]-ctr)/pulse['sigma_m'])**2)
            executedT=ta*(executed/pa)**((g-1)/g)
            ideal_audit={'strict_ideal_perturbation':comparison(p-pa,ideal-pa),
                         'ideal_absolute_pressure_max_error_Pa':float(np.max(abs(p-ideal))),
                         'independent_centres_serialized_p_exact':bool(np.array_equal(p,serial)),
                         'independent_centres_serialized_T_exact':bool(np.array_equal(T,serialT)),
                         'executed_centres_serialized_p_exact':bool(np.array_equal(p,np.array([float(format(v,'.14g')) for v in executed]))),
                         'executed_centres_serialized_T_exact':bool(np.array_equal(T,np.array([float(format(v,'.14g')) for v in executedT]))),
                         'independent_minus_executed_centres_max_m':float(np.max(abs(meshdata['C']-producercentres))),
                         'initial_rho':'derived p/(RT), not saved','initial_phi':'derived zero from saved U=0, not saved'}
    history={key:np.array([row[key] for row in snapshots]) for key in snapshots[0]}
    t=history['time_s'];grossM=integration(history['mass_gross_kg_s'],t)
    massnum=history['M_kg'][-1]-history['M_kg'][0]+integration(history['mass_out_kg_s'],t)
    eflux=history['FH_W']+history['Fq_W']+history['Fvisc_W']
    gflux=history['FG_W']+history['Fq_W']+history['Fvisc_W']
    enum=history['E_J'][-1]-history['E_J'][0]+integration(eflux,t)
    gnum=history['G_J'][-1]-history['G_J'][0]+integration(gflux,t)
    denE=integration(history['FH_gross_W'],t);denA=history['A_J'][0]
    j=len(t)//2
    windowM=history['M_kg'][-1]-history['M_kg'][j]+integration(history['mass_out_kg_s'][j:],t[j:])
    windowGross=integration(history['mass_gross_kg_s'][j:],t[j:])
    calculated={'nCells':meshdata['ncell'],'nSaved':len(t),'final_s':float(t[-1]),
                'mass_balance_error_kg':float(massnum),'gross_mass_throughput_kg':grossM,
                'mass_error_relative_gross_throughput':abs(massnum)/grossM,
                'energy_balance_error_J':float(enum),'gross_total_enthalpy_throughput_J':denE,
                'energy_error_relative_gross_total_enthalpy':abs(enum)/denE,
                'gauge_energy_balance_error_J':float(gnum),'initial_linear_acoustic_energy_J':float(denA),
                'gauge_energy_error_relative_initial_linear_acoustic_energy':abs(gnum)/denA,
                'primitive_phi_L1_relative_gross_throughput':integration(history['primitive_phi_L1_kg_s'],t)/grossM,
                'final_half_mass_error_relative_gross':abs(windowM)/windowGross,
                'G_minus_A_max_abs_J':float(np.max(abs(history['G_minus_A_J']))),
                'entropy_departure_max_cv_units':float(max(history['entropy_departure_max_cv_units'])),
                'saved_50_vs_100us_gauge_flux_difference_over_A0':abs(integration(gflux,t)-integration(gflux[::2],t[::2]))/denA,
                'EOS_R_max_relative_error':prim_max}
    if direct_h:
        source_num=history['G_h_J'][-1]-history['G_h_J'][0]+integration(history['FG_h_W']+history['Fq_h_W'],t)
        calculated.update(direct_h_gauge_balance_error_J=float(source_num),direct_h_relative_initial_acoustic=abs(source_num)/denA,Cp_literal_J_kgK=cp_literal)
    saved=json.loads(evidence.read(case/'results.json')) if (case/'results.json').exists() else {}
    arithmetic={key:comparison(value,saved[key]) for key,value in calculated.items() if key in saved}
    histcompare={}
    if (case/'history.csv').exists():
      oldhistory=np.genfromtxt(evidence.read(case/'history.csv').decode().splitlines(),delimiter=',',names=True)
      histcompare={'chamber_pressure':comparison(history['pch_gauge_Pa'],oldhistory['pch_mean_gauge_Pa']),
                 'mass':comparison(history['M_kg'],oldhistory['mass_kg']),
                 'energy':comparison(history['E_J'],oldhistory['energy_J']),
                 'G':comparison(history['G_J'],oldhistory['gauge_energy_ambient_referenced_J']),
                 'A':comparison(history['A_J'],oldhistory['linear_acoustic_energy_J'])}
    with (out/(level+'_history.csv')).open('w',newline='') as f:
        writer=csv.DictWriter(f,list(snapshots[0]));writer.writeheader();writer.writerows(snapshots)
    statuses={'execution':'COMPLETED','numerical':'PASS' if calculated.get('direct_h_relative_initial_acoustic',calculated['gauge_energy_error_relative_initial_linear_acoustic_energy'])<=.01 else 'FAIL',
              'model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE'}
    return {'engine':engine,'case_id':'C6_IND_'+engine+'_'+level,'candidate':shared['cold_cfd']['selected_candidate'],
            'source_case':str(case.relative_to(REPO)),'four_statuses':statuses,
            'identity':{'shared_sha256':digest(shared_data),'shared_saved_match':digest(shared_data)==meta['shared_source']['sha256'],
                        'cold_config_exact_match':shared['cold_cfd']==meta['shared_source']['frozen_cold_cfd'],
                        'wedge_factor_saved_difference':factor-meta['full_circle_factor']},
            'calculated':calculated,'saved_scalar_arithmetic':arithmetic,'saved_history_arithmetic':histcompare,
            'initialization':ideal_audit,
            'gates':{'mass': 'PASS' if abs(massnum)/grossM<=.005 else 'FAIL',
                     'final_half_mass':'PASS' if abs(windowM)/windowGross<=.01 else 'FAIL',
                     'conventional_energy':'PASS' if abs(enum)/denE<=.01 else 'FAIL',
                     'acoustic_scale_energy':'PASS' if abs(gnum)/denA<=.01 else 'FAIL',
                     'initial_ideal_strict':ideal_audit['strict_ideal_perturbation']['status'],
                     'saved_serialization_exact':'PASS' if ideal_audit['executed_centres_serialized_p_exact'] and ideal_audit['executed_centres_serialized_T_exact'] else 'FAIL',
                     'GCI':'INSUFFICIENT'},
            'limits':['Saved 50us endpoint trapezoids do not verify backward-scheme substep conservation.',
                      'Ambient-subtracted G is not positive quadratic A; entropy/mean/nonlinear contributions remain.',
                      'Mouth viscous work is only declared historical axial-normal approximation.',
                      'Fixed-open straight wedge is a cold surrogate, not actual curved gas path, hot operation or two-way FSI.',
                      'No experimental comparison or sustained thrust/lifetime inference.'],
            'reed_contact_FSI_applicability':'NOT_APPLICABLE' if engine=='Valveless' else 'CONDITIONAL'}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--engine',required=True,choices=['Valveless','Valved'])
    ap.add_argument('--levels',nargs='+',default=['coarse','medium','fine','medium_half_dt'])
    args=ap.parse_args()
    started=time.monotonic()
    contract=(HERE/'CHECK_CONTRACTS.json').read_bytes()
    frozen=(HERE/'CHECK_CONTRACTS.sha256').read_text().split()[0]
    if digest(contract)!=frozen:
        raise ValueError('Frozen check contract changed')
    selfcheck=parser_selfcheck()
    out=REPO/args.engine/'C6_Verification/independent_checks'
    out.mkdir(parents=True,exist_ok=True)
    evidence=Evidence(args.engine,out)
    results=[]
    try:
        for level in args.levels:
            result=process_case(args.engine,level,evidence,out)
            results.append(result)
            (out/(level+'_replay.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
            print(json.dumps({'engine':args.engine,'level':level,'gates':result['gates'],
                              'acoustic_error':result['calculated']['gauge_energy_error_relative_initial_linear_acoustic_energy']}),flush=True)
    finally:
        evidence.close()
    report={'schema':'C6-independent-saved-field-replay-v1','utc':datetime.now(timezone.utc).isoformat(),
            'contract_sha256':frozen,'code_sha256':digest(Path(__file__).read_bytes()),'parser_selfcheck':selfcheck,
            'engine':args.engine,'cases':results,'provenance':{'manifest_hashes':evidence.manifest_hashes,
            'decoded_consumed_counts':evidence.counts,'mismatches':evidence.issues,
            'evidence_csv':str((out/'consumed_files.csv').relative_to(REPO)),
            'archive_parts_verified_in_this_checker':False},
            'resource':{'wall_seconds':time.monotonic()-started,'process_max_rss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                        'scope':'single checker process, not total campaign memory','read_cache':'per-file POSIX_FADV_DONTNEED advisory, no content writes'},
            'four_statuses':{'execution':'COMPLETED','numerical':'FAIL' if any(x['gates']['acoustic_scale_energy']=='FAIL' for x in results) else 'PASS',
                             'model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE'}}
    (out/'raw_replay.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'output':str(out/'raw_replay.json'),'provenance':evidence.counts,'wall_seconds':report['resource']['wall_seconds']}),flush=True)


if __name__=='__main__':
    main()
