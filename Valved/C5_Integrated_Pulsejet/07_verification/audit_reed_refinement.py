#!/usr/bin/env python3
"""Compare independently replayed raw reed time histories at identical forcing."""
from pathlib import Path
import json,math
import numpy as np

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
def main():
    cfg=json.loads((ROOT/'04_valve_structure/inputs/valve_model.json').read_text());records=[];comparisons=[]
    for family in ['benchmark_baseline','network_oneway_baseline']:
        group=[]
        for label in [40,20,10]:
            path=ROOT/'04_valve_structure/results'/(family+'_dt'+str(label)+'us.csv');a=np.genfromtxt(path,delimiter=',',names=True);start=(len(a)-1)//2 if family=='benchmark_baseline' else 0;w=a[start:];t=w['time_s'];q=w['tip_lift_m'];duration=t[-1]-t[0]
            frequency=cfg['benchmark']['frequency_Hz'] if family=='benchmark_baseline' else 100.;projection=complex(np.trapezoid(q*np.exp(-2j*math.pi*frequency*t),t)*2/duration)
            row=dict(family=family,requested_dt_us=label,rms_tip_m=math.sqrt(float(np.trapezoid(q*q,t)/duration)),
                retained_mass_in_kg=float(a['mass_in_cum_kg'][-1]-a['mass_in_cum_kg'][start]),retained_mass_reverse_kg=float(a['mass_reverse_cum_kg'][-1]-a['mass_reverse_cum_kg'][start]),
                total_contact_energy_J=float(a['contact_loss_cum_J'][-1]),projection_frequency_Hz=frequency,projection_phase_deg=math.degrees(np.angle(projection)))
            group.append(row);records.append(row)
        reference=group[-1]
        for row in group[:-1]:
            diff={k:abs(row[k]-reference[k])/max(abs(reference[k]),floor) for k,floor in [('rms_tip_m',1e-9),('retained_mass_in_kg',1e-12),('retained_mass_reverse_kg',1e-12),('total_contact_energy_J',1e-10)]}
            phase=abs((row['projection_phase_deg']-reference['projection_phase_deg']+180)%360-180)
            comparisons.append(dict(family=family,dt_us=row['requested_dt_us'],relative_changes=diff,projection_phase_change_deg=phase,
                producer_2percent_metric_pass=max(diff.values())<=.02,F_5percent_amplitude_5deg_phase_pass=diff['rms_tip_m']<=.05 and phase<=5))
    result=dict(records=records,comparisons=comparisons,all_pass=all(x['producer_2percent_metric_pass'] and x['F_5percent_amplitude_5deg_phase_pass'] for x in comparisons),
        scope='Same prescribed pressure histories. Raw cumulative flows/work already independently quadrature-replayed. Network100Hz finite-window projection is a numerical comparison, not measured flame phase or a periodic engine mode.')
    (HERE/'reed_refinement_replay.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result))

if __name__=='__main__':main()
