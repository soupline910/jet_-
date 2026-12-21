#!/usr/bin/env python3
"""Read-only selected-case producer forensic diagnostic; separate V&V is required."""
import csv
import hashlib
import json
import math
from pathlib import Path
import re

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
SRC = REPO/'Turbojet/C5_Integrated_Core/04_diffuser/cfd/cases/baseline/100x10'
NUM = r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][-+]?\d+)?'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def values(text, key, kind='scalar'):
    match = re.search(r'\b'+key+r'\s+nonuniform\s+List<'+kind+r'>\s+(\d+)\s*\((.*?)\)\s*;', text, re.S)
    if match:
        nums = [float(x) for x in re.findall(NUM,match[2])]
        result = [nums[i:i+3] for i in range(0,len(nums),3)] if kind=='vector' else nums
        assert len(result)==int(match[1]), key
        return result
    match = re.search(r'\b'+key+r'\s+uniform\s+([^;]+);', text)
    if match:
        nums = [float(x) for x in re.findall(NUM,match[1])]
        return [nums if kind=='vector' else nums[0]]
    return None


def patch_blocks(text):
    result={}
    match=re.search(r'\bboundaryField\s*\{',text)
    if not match:return result
    pos=match.end()
    while pos<len(text):
        match=re.match(r'\s*(\w+)\s*\{',text[pos:])
        if not match:break
        name=match[1];start=pos+match.end();end=start;depth=1
        while depth:
            if text[end]=='{':depth+=1
            if text[end]=='}':depth-=1
            end+=1
        result[name]=text[start:end-1];pos=end
    return result


def foam_list(path):
    text=path.read_text();match=re.search(r'\n\s*(\d+)\s*\n\s*\((.*)\)',text,re.S)
    if not match:raise ValueError('Not an ASCII list: '+str(path))
    return int(match[1]),match[2]


def cell_vertex_locations():
    n,text=foam_list(SRC/'constant/polyMesh/points')
    flat=[float(x) for x in re.findall(NUM,text)];points=[flat[i:i+3] for i in range(0,len(flat),3)];assert len(points)==n
    n,text=foam_list(SRC/'constant/polyMesh/faces')
    faces=[[int(x) for x in re.findall(r'\d+',s)] for s in re.findall(r'\d+\s*\(([^)]*)\)',text)];assert len(faces)==n
    n,text=foam_list(SRC/'constant/polyMesh/owner');owners=[int(x) for x in re.findall(r'\d+',text)];assert len(owners)==n
    n,text=foam_list(SRC/'constant/polyMesh/neighbour');neighbors=[int(x) for x in re.findall(r'\d+',text)];assert len(neighbors)==n
    nc=max(owners+neighbors)+1;verts=[set() for _ in range(nc)]
    for i,face in enumerate(faces):
        verts[owners[i]].update(face)
        if i<len(neighbors):verts[neighbors[i]].update(face)
    locations=[]
    for ids in verts:
        pv=[points[i] for i in ids];avg=[sum(p[k] for p in pv)/len(pv) for k in range(3)]
        locations.append({'vertex_average_xyz_m':avg,'vertex_average_radius_m':math.hypot(avg[1],avg[2]),
                          'bbox_min_xyz_m':[min(p[k] for p in pv) for k in range(3)],'bbox_max_xyz_m':[max(p[k] for p in pv) for k in range(3)]})
    return locations


def extrema(vs):
    return {'min':min(vs),'min_cell_index_0based':vs.index(min(vs)), 'max':max(vs),'max_cell_index_0based':vs.index(max(vs))}


def main():
    checks=json.loads((HERE/'postprocess/raw_source_hash_checks.json').read_text())
    assert checks['all_match'], 'Archive provenance must be established first'
    locs=cell_vertex_locations();rows=[];hashes={}
    for d in sorted([p for p in SRC.iterdir() if p.is_dir() and re.fullmatch(NUM,p.name)],key=lambda p:float(p.name)):
        data={};patches={}
        for name in ['p','T','U','rho','phi']:
            path=d/name
            if not path.is_file():continue
            text=path.read_text();kind='vector' if name=='U' else 'scalar'
            data[name]=values(text,'internalField',kind);patches[name]={k:values(v,'value',kind) for k,v in patch_blocks(text).items()}
            hashes[str(path.relative_to(REPO))]=sha(path)
        speed=[math.sqrt(sum(x*x for x in u)) for u in data['U']]
        tt=[t+v*v/(2*1005.) for t,v in zip(data['T'],speed)]
        row={'time_s':float(d.name),'time_directory':d.name,'cell_count':len(data['T']), 'p_Pa':extrema(data['p']), 'T_K':extrema(data['T']),
             'speed_m_s':extrema(speed), 'Tt_diagnostic_K':extrema(tt), 'saved_internal_positive_p_T':min(data['p'])>0 and min(data['T'])>0,
             'T_min_cell_location':locs[data['T'].index(min(data['T']))], 'T_max_cell_location':locs[data['T'].index(max(data['T']))]}
        if 'rho' in data:
            observed=[p/(r*t) for p,r,t in zip(data['p'],data['rho'],data['T'])]
            row.update({'rho_kg_m3':extrema(data['rho']),'observed_R_J_kg_K_range':[min(observed),max(observed)],
                        'max_EOS_relative_vs_declared_R287':max(abs(p-r*287*t)/p for p,r,t in zip(data['p'],data['rho'],data['T']))})
        else:
            expected_p=[241949.*(t/402.511)**(1005./287.) for t in data['T']]
            row.update({'initial_Tt_max_abs_error_K':max(abs(t-402.511) for t in tt),
                        'initial_isentropic_p_max_abs_error_Pa':max(abs(p-q) for p,q in zip(data['p'],expected_p))})
        boundary={}
        for patch in ['inlet','outlet','innerWall','outerWall']:
            ps=patches['p'].get(patch);ts=patches['T'].get(patch);uv=patches['U'].get(patch)
            b={}
            if ps:b['p_Pa_range']=[min(ps),max(ps)]
            if ts:b['T_K_range']=[min(ts),max(ts)]
            if uv:
                speeds=[math.sqrt(sum(x*x for x in u)) for u in uv];b['speed_m_s_range']=[min(speeds),max(speeds)]
            flux=patches.get('phi',{}).get(patch)
            if flux:
                b.update({'phi_mass_kg_s_sum':sum(flux),'gross_mass_flux_kg_s':sum(abs(x) for x in flux),
                          'reverse_face_count':sum((x>0 if patch=='inlet' else x<0) for x in flux) if patch in ['inlet','outlet'] else None})
            boundary[patch]=b
        row['boundary']=boundary;rows.append(row)
    times=[];completed=[];fate=None;omega_first=None;co=[];last_pimple=None;last_solve=None
    log=SRC/'log.rhoPimpleFoam'
    for line_no,line in enumerate(log.open(),1):
        match=re.match(r'Time = ('+NUM+r')',line)
        if match:times.append(float(match[1]))
        if line.startswith('PIMPLE: iteration'):last_pimple=line.strip()
        if 'Solving for ' in line:last_solve=line.strip()
        if line.startswith('ExecutionTime ='):completed.append({'time_s':times[-1],'line':line_no,'record':line.strip()})
        if 'bounding omega' in line and omega_first is None:omega_first={'time_s':times[-1],'line':line_no,'record':line.strip()}
        match=re.search(r'Courant Number mean: ('+NUM+r') max: ('+NUM+r')',line)
        if match:co.append(float(match[2]))
        match=re.search(r'Negative initial temperature T0: ('+NUM+r')',line)
        if match:fate={'temperature_argument_K':float(match[1]),'attempted_time_s':times[-1],'line':line_no,'last_pimple':last_pimple,'last_linear_solve':last_solve}
    out={'source_case':str(SRC),'archive_provenance_manifest_sha256':sha(HERE/'postprocess/raw_source_hash_checks.json'),'source_hashes':hashes,
         'log_sha256':sha(log),'saved_snapshots':rows,'fatal_detection':fate,'attempted_steps':len(times),'completed_steps':len(completed),
         'last_completed':completed[-1],'first_logged_negative_omega_bound':omega_first,'max_logged_convective_Courant':max(co),
         'first_nonphysical_temperature_field':None,'first_nonphysical_cell':None,
         'source_interpretation':{'thermoI_H':'Negative initial temperature means old T passed to THE was negative; this check is not proof that the initial time-zero field was negative.',
                                  'hConst':'limit(T) returns T; constant-Cp inverse can first return a negative T before a later invocation detects negative old T.',
                                  'EEqn':'sensible enthalpy h equation includes explicit kinetic-energy transport and -dpdt; thermo.correct occurs before pressure correctors.',
                                  'localization_limit':'All saved T fields remain positive. Last saved field precedes abort; original log lacks offending cell/patch and step-by-step T minima.'},
         'execution':'COMPLETED','numerical':'FAIL','model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE',
         'scope':'Read-only producer forensic diagnostic, not a new CFD solve and not an independent checker. No energy conservation PASS from extrema or linear residuals.'}
    (HERE/'postprocess/negative_T_forensics.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    with (HERE/'postprocess/negative_T_saved_extrema.csv').open('w',newline='') as f:
        fields=['time_s','T_min_K','T_max_K','U_max_m_s','p_min_Pa','p_max_Pa','T_min_cell','T_max_cell']
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in rows:w.writerow(dict(time_s=r['time_s'],T_min_K=r['T_K']['min'],T_max_K=r['T_K']['max'],U_max_m_s=r['speed_m_s']['max'],p_min_Pa=r['p_Pa']['min'],p_max_Pa=r['p_Pa']['max'],T_min_cell=r['T_K']['min_cell_index_0based'],T_max_cell=r['T_K']['max_cell_index_0based']))
    print(json.dumps({k:out[k] for k in ['fatal_detection','completed_steps','attempted_steps','max_logged_convective_Courant','first_nonphysical_cell']},indent=2))


if __name__=='__main__':
    main()
