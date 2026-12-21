#!/usr/bin/env python3
"""Independent streamed NPZ column replay of one-way handoff/local storage."""
import csv
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import resource
import zipfile
import numpy as np

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
ROOT=REPO/'Valved/C5_Integrated_Pulsejet'
OUT=REPO/'Valved/C6_Verification/independent_checks'

def sha(path):
    with path.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()

def read_npy(archive,name,columns=None):
    with archive.open(name+'.npy')as f:
        version=np.lib.format.read_magic(f)
        header=np.lib.format.read_array_header_1_0(f) if version==(1,0) else np.lib.format.read_array_header_2_0(f)
        shape,fortran,dtype=header
        assert not fortran and dtype.kind=='f' and dtype.itemsize==8
        if len(shape)==1:
            assert shape[0]<1000000
            return np.frombuffer(f.read(),dtype=dtype).copy()
        assert len(shape)==2 and columns is not None
        output=np.empty((shape[0],len(columns)))
        for start in range(0,shape[0],256):
            count=min(256,shape[0]-start)
            values=np.frombuffer(f.read(count*shape[1]*dtype.itemsize),dtype=dtype).reshape(count,shape[1])
            output[start:start+count]=values[:,columns]
        return output

def integral(y,t):
    return float(np.sum((y[1:]+y[:-1])*(t[1:]-t[:-1])/2))

def main():
    assert sha(HERE/'VALVED_STORAGE_CONTRACT.json')==(HERE/'VALVED_STORAGE_CONTRACT.sha256').read_text().split()[0]
    p=ROOT/'shared/parameters.json';cfg=json.loads(p.read_text());env=cfg['system']['ambient']
    rho0=env['p0_Pa']/(env['R_J_kgK']*env['T0_K'])
    meshp=ROOT/'02_system/results/minimum_change__fixed_open__mesh.json'
    rawp=ROOT/'02_system/results/minimum_change__fixed_open.npz'
    reedp=ROOT/'04_valve_structure/results/network_oneway_baseline_dt10us.csv'
    m=json.loads(meshp.read_text());cells=m['cells']
    seat=next(i for i,c in enumerate(cells)if c['segment_id']=='seat_six_port_area_equivalent')
    down=next(f for f in m['faces']if f['target']==seat and cells[f['source']]['segment_id']=='cassette_downstream_plenum')
    up=next(f for f in m['faces']if f['source']==seat and f['target']>=0 and cells[f['target']]['segment_id']=='cassette_upstream_plenum')
    with zipfile.ZipFile(rawp)as z:
        t=read_npy(z,'time_s');C=read_npy(z,'C_m3_Pa')[seat]
        pressure=read_npy(z,'pressure_prime_Pa',[seat,down['source']])
        flow=read_npy(z,'volume_flow_m3_s',[down['id'],up['id']])
    assert np.all(np.diff(t)>0) and all(np.all(np.isfinite(x))for x in [t,pressure,flow])
    rt=[];rm=[]
    with reedp.open()as f:
        for row in csv.DictReader(f):rt.append(float(row['time_s']));rm.append(float(row['mdot_into_chamber_kg_s']))
    reed=np.interp(t,rt,rm)
    mdot=-rho0*flow[:,0]
    gross_network=integral(abs(mdot),t);gross_reed=integral(abs(reed),t)
    dt=np.diff(t);qmid=(flow[1:]+flow[:-1])/2;pmid=(pressure[1:]+pressure[:-1])/2
    dq=(flow[1:]-flow[:-1])/dt[:,None]
    decay=cfg['system']['loss']['momentum_decay_rate_s_inv']
    pdown=pmid[:,1]-down['source_half_inertance']*(dq[:,0]+decay*qmid[:,0])
    pup=pmid[:,0]-up['source_half_inertance']*(dq[:,1]+decay*qmid[:,1])
    outward=pup*qmid[:,1]-pdown*qmid[:,0]
    loss=decay*(down['target_half_inertance']*qmid[:,0]**2+up['source_half_inertance']*qmid[:,1]**2)
    E=.5*C*pressure[:,0]**2+.5*down['target_half_inertance']*flow[:,0]**2+.5*up['source_half_inertance']*flow[:,1]**2
    mass_change=float(rho0*C*(pressure[-1,0]-pressure[0,0]))
    outward_mass=integral(rho0*(flow[:,1]-flow[:,0]),t)
    work=float(dt@outward);dissipation=float(dt@loss);energy_change=float(E[-1]-E[0])
    original=json.loads((REPO/'Shared/ReviewData/Valved/manifest.json').read_text())['files']
    provenance=[]
    for path in [p,meshp,rawp,reedp]:
        rel=str(path.relative_to(REPO));h=sha(path);expected=original.get(rel)
        provenance.append({'path':rel,'sha256':h,'bytes':path.stat().st_size,
                           'original_raw_manifest_match':h==expected['sha256'] and path.stat().st_size==expected['bytes'] if expected else None})
    result={'schema':'C6-independent-Valved-oneway-storage-v1','utc':datetime.now(timezone.utc).isoformat(),
            'four_statuses':{'execution':'COMPLETED','numerical':'INSUFFICIENT','model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE'},
            'threshold':None,'historical_coupling_FAIL_preserved':True,
            'n_saved':len(t),'window_s':[float(t[0]),float(t[-1])],
            'network_gross_kg':gross_network,'reed_gross_kg':gross_reed,'reed_to_network_gross_ratio':gross_reed/gross_network,
            'relative_L2_flow_mismatch':float(np.sqrt(integral((mdot-reed)**2,t)/integral(mdot**2,t))),
            'cell_mass_storage_change_kg':mass_change,'cell_integrated_outward_mass_kg':outward_mass,'cell_mass_residual_kg':mass_change+outward_mass,
            'cell_initial_acoustic_energy_J':float(E[0]),'cell_acoustic_energy_change_J':energy_change,'cell_outward_pressure_work_J':work,
            'cell_acoustic_loss_J':dissipation,'cell_energy_residual_J':energy_change+work+dissipation,
            'gross_interface_work_J':float(dt@(abs(pup*qmid[:,1])+abs(pdown*qmid[:,0]))),
            'provenance':provenance,'code_sha256':sha(Path(__file__)),'contract_sha256':sha(HERE/'VALVED_STORAGE_CONTRACT.json'),
            'parser':'ZIP NPY header + 256-row chunks, required columns only; no full-array np.load',
            'process_max_rss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'limits':['Seat cell is linear acoustic compliance plus assigned half-inertance storage, not thermodynamic total-energy valve or resolved FSI.',
                      'Different upstream/downstream port fluxes are balanced by explicit storage; identical shared-interface exchanges still use equal/opposite signs.',
                      'No acceptance threshold declared for the storage illustration; tiny arithmetic residuals do not justify engineering PASS or experimental validation.']}
    (OUT/'oneway_storage_replay.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:result[k]for k in ['reed_to_network_gross_ratio','relative_L2_flow_mismatch','cell_mass_residual_kg','cell_energy_residual_J','process_max_rss_KiB']}))

if __name__=='__main__':main()
