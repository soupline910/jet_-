#!/usr/bin/env python3
"""Independent raw-p chamber averages and finite-window refinement diagnostics."""
from pathlib import Path
import csv,hashlib,json,math,re
import numpy as np
from independent_cfd import mesh,field,NUM,compare

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
def main():
    params=json.loads((ROOT/'shared/parameters.json').read_text());ch=params['geometry']['variants']['minimum_change']['chamber'];L=ch['x1_m']-ch['x0_m'];records={};traces={}
    frequency=params['system']['boundary']['radiation_reference_frequency_Hz']
    for case in sorted((ROOT/'03_gas_exchange/cfd/cases').iterdir()):
        if not (case/'results.json').exists():continue
        m=mesh(case);cfg=json.loads((case/'case_manifest.json').read_text());centre=cfg['case_physical']['chamber_center_m'];ids=abs(m['C'][:,0]-centre)<=L/2;V=m['V'][ids];rows=[]
        for time in sorted([p for p in case.iterdir() if p.is_dir() and re.fullmatch(NUM,p.name)],key=lambda x:float(x.name)):
            p,_,_=field(time/'p',m['ncell'],m['patches']);mean=float((p[ids]-cfg['environment']['pressure_Pa'])@V/sum(V));rows.append([float(time.name),mean])
        raw=np.array(rows);t=raw[:,0];p=raw[:,1];saved=np.genfromtxt(case/'history.csv',delimiter=',',names=True);proof=compare(saved['pch_mean_gauge_Pa'],p)
        duration=t[-1]-t[0];rms=math.sqrt(float(np.trapezoid(p*p,t)/duration));fourier=complex(np.trapezoid(p*np.exp(-2j*math.pi*frequency*t),t)*2/duration)
        records[case.name]=dict(raw_pch_mean_comparison=proof,finite_window_RMS_Pa=rms,projection_frequency_Hz=frequency,projection_amplitude_Pa=abs(fourier),projection_phase_deg=math.degrees(np.angle(fourier)),duration_s=duration,samples=len(t))
        traces[case.name]=(t,p)
        with (HERE/(case.name+'_cfd_raw_pressure_average.csv')).open('w',newline='') as f:w=csv.writer(f);w.writerow(['time_s','independent_chamber_volumeavg_pressure_prime_Pa']);w.writerows(rows)
    comparisons=[]
    for a,b,label in [('medium','fine','space_medium_to_fine'),('medium','medium_half_dt','time_medium_to_half_dt')]:
        if a not in records or b not in records:continue
        x,y=records[a],records[b];amplitude=abs(x['finite_window_RMS_Pa']/y['finite_window_RMS_Pa']-1);phase=abs((x['projection_phase_deg']-y['projection_phase_deg']+180)%360-180);t,p=traces[b];p0=np.interp(t,*traces[a]);l2=math.sqrt(float(np.trapezoid((p-p0)**2,t)/np.trapezoid(p*p,t)))
        comparisons.append(dict(study=label,amplitude_relative_change=amplitude,phase_change_deg=phase,whole_waveform_relative_L2=l2,pass_all=amplitude<=.05 and phase<=5))
    result=dict(records=records,comparisons=comparisons,all_pressure_averages_pass=all(r['raw_pch_mean_comparison']['pass_all'] for r in records.values()),
                scope='Fixed20ms-window RMS and100Hz complex projection only; 20ms spans about1–2 low-frequency cycles, so no precise modal-frequency/decay/GCI validation claimed.',GCI='INSUFFICIENT')
    (HERE/'cfd_refinement_replay.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result))

if __name__=='__main__':main()
