#!/usr/bin/env python3
"""Independent actual-seat pressure and signed-flow handoff audit, no model imports."""
from pathlib import Path
import hashlib,json,math
import numpy as np

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    params=json.loads((ROOT/'shared/parameters.json').read_text());a=params['system']['ambient'];rho=a['p0_Pa']/a['R_J_kgK']/a['T0_K'];folder=ROOT/'02_system/results';prefix=folder/'minimum_change__fixed_open'
    mesh=json.loads(prefix.with_name(prefix.name+'__mesh.json').read_text());raw=np.load(prefix.with_suffix('.npz'));q=raw['volume_flow_m3_s'];t=raw['time_s'];s=params['valve']['cad_layout_m']
    seatcells=[i for i,c in enumerate(mesh['cells']) if c.get('segment_id')=='seat_six_port_area_equivalent'];assert len(seatcells)==1
    seat=seatcells[0];upstream_face=next(f for f in mesh['faces'] if f['source']==seat and f['target']>=0 and mesh['cells'][f['target']]['segment_id']=='cassette_upstream_plenum')
    face=next(f for f in mesh['faces'] if f['target']==seat and mesh['cells'][f['source']]['segment_id']=='cassette_downstream_plenum')
    mdotA=-rho*q[:,face['id']];reed_path=ROOT/'04_valve_structure/results/network_oneway_baseline_dt10us.csv';reed=np.genfromtxt(reed_path,delimiter=',',names=True);mdotC=np.interp(t,reed['time_s'],reed['mdot_into_chamber_kg_s'])
    grossA=float(np.trapezoid(abs(mdotA),t));grossC=float(np.trapezoid(abs(mdotC),t));mismatch=math.sqrt(float(np.trapezoid((mdotA-mdotC)**2,t)/np.trapezoid(mdotA**2,t)))
    manifest=json.loads((ROOT/'04_valve_structure/results/input_manifest.json').read_text());trace=Path(manifest['network_path']);current=prefix.with_suffix('.csv')
    metadata=json.loads(Path(manifest['network_interfaces_path']).read_text());now=json.loads(prefix.with_name(prefix.name+'__interfaces.json').read_text());planes=[]
    for name,x in [('valve_upstream',s['seat_center_x']-s['seat_thickness']/2),('valve_downstream',s['seat_downstream_x'])]:
        p=metadata['planes'][name];planes.append(dict(name=name,coordinate_xyz_m=p['xyz_m'],expected_x_m=x,coordinate_pass=abs(p['xyz_m'][0]-x)<=1e-9,consumed_plane_equals_final_A=p==now['planes'][name]))
    result=dict(shared_sha256=sha(ROOT/'shared/parameters.json'),A_raw_state_sha256=sha(prefix.with_suffix('.npz')),C_raw_trace_sha256=sha(reed_path),
        consumed_pressure_trace_sha256=sha(trace),current_A_pressure_trace_sha256=sha(current),pressure_trace_byte_equal=sha(trace)==sha(current),planes=planes,
        raw_face_index=face['id'],raw_face=face,upstream_raw_face_index=upstream_face['id'],upstream_gross_seat_acoustic_mass_kg=float(np.trapezoid(abs(rho*q[:,upstream_face['id']]),t)),seat_flow_note='Downstream and upstream finite-volume faces differ by the explicit port-bank cell compressive storage',network_gross_seat_acoustic_mass_kg=grossA,reed_gross_transferred_mass_kg=grossC,
        reed_to_network_gross_mass_ratio=grossC/grossA,relative_L2_flow_mismatch=mismatch,
        network_net_linear_acoustic_mass_kg=float(np.trapezoid(mdotA,t)),reed_net_mass_trapezoid_kg=float(np.trapezoid(mdotC,t)),
        C_independent_cumulative_net_mass_kg=float(reed['mass_net_cum_kg'][-1]),
        status='INSUFFICIENT_TWO_WAY_COUPLING',scope='Identical seat-plane pressure is passed one-way. Fixed-open acoustic rho0Q and moving-reed reservoir mass flux differ and do not close coupled flow/work/swept volume or reaction.')
    (HERE/'oneway_coupling_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result))

if __name__=='__main__':main()
