#!/usr/bin/env python3
"""Expose, rather than close by assertion, the one-way reed/network flow gap."""
import hashlib,json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
params=ROOT/'shared/parameters.json';p=json.loads(params.read_text())
if p['engine_kind']!='valved':raise SystemExit('Valved-only diagnostic')
base=ROOT/'02_system/results'
meshpath=base/'minimum_change__fixed_open__mesh.json'
statepath=base/'minimum_change__fixed_open.npz'
reedpath=ROOT/'04_valve_structure/results/network_oneway_baseline_dt10us.csv'
m=json.loads(meshpath.read_text());s=np.load(statepath)
matches=[i for i,f in enumerate(m['faces']) if f['target']>=0 and
         m['cells'][f['target']]['segment_id']=='seat_six_port_area_equivalent' and
         m['cells'][f['source']]['segment_id']!='seat_six_port_area_equivalent']
assert len(matches)==1
j=matches[0];t=s['time_s'];a=-m['rho_kg_m3']*s['volume_flow_m3_s'][:,j]
c=np.genfromtxt(reedpath,delimiter=',',names=True)
assert np.max(np.abs(t-c['time_s']))<1e-12
b=c['mdot_into_chamber_kg_s']
integral=lambda q:float(np.trapezoid(q,t))
grossa=integral(np.abs(a));grossb=integral(np.abs(b))
result=dict(parameters_sha256=hashlib.sha256(params.read_bytes()).hexdigest(),
    status='INSUFFICIENT_TWO_WAY_COUPLING_NOT_PERFORMED',
    pressure_source='same A fixed-open seat upstream/downstream pressure histories supplied one-way to C',
    network_face_index=j,network_face=m['faces'][j],duration_s=float(t[-1]),
    sign='positiveinto_chamberboth',network_density_basis='rho0linearacoustic',
    network_gross_seat_acoustic_mass_kg=grossa,reed_gross_transferred_mass_kg=grossb,
    reed_to_network_gross_mass_ratio=grossb/grossa,
    relative_L2_flow_mismatch=float(np.linalg.norm(b-a)/np.linalg.norm(a)),
    network_net_linear_acoustic_mass_kg=integral(a),reed_net_mass_trapezoid_kg=integral(b),
    closure_claim=False,
    meaning='These are different conditional models. Their signed-flow outputs do not form a closed coupled engine solution. Local pressure forcing plus a separate valve calculation is insufficient.',
    missing=['gaspressureandflowfeedbackfrommovingreed','sweptvolumeandpressureworkcoupling','calibratedCd,leakage,damping,preload','reactionheat-releasefeedback'],
    raw_sha256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in [meshpath,statepath,reedpath]})
(ROOT/'08_integration/valve_coupling_gap.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
