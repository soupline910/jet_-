#!/usr/bin/env python3
"""A-owned secondary diagnostics from retained raw histories; no engine claims."""
import argparse,copy,hashlib,json,math
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
import acoustic_network as core

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--parameters',required=True);ap.add_argument('--results',required=True);args=ap.parse_args()
    parameters=Path(args.parameters).resolve();out=Path(args.results).resolve()
    root=json.loads(parameters.read_text());r=json.loads((out/'results.json').read_text());rows=[];pockets=[]
    for case in r['cases']:
        name=case['candidate']+'__'+case['boundary']
        raw=np.load(out/case['state_npz']);mesh=json.loads((out/f'{name}__mesh.json').read_text())
        p=raw['pressure_prime_Pa'];q=raw['volume_flow_m3_s'];C=raw['C_m3_Pa'];t=raw['time_s']
        areas=[]
        for e in mesh['faces']:
            c=mesh['cells'][e['source']]
            # At chamber/inlet junction its source face is the chamber left face.
            side='radius_left_m' if e['label']=='inlet_chamber_junction' else 'radius_right_m'
            ar=math.pi*c[side]**2
            if e['target']>=0:
                ar=min(ar,math.pi*mesh['cells'][e['target']]['radius_left_m']**2)
            areas.append(ar)
        umax=float(np.max(np.abs(q)/np.asarray(areas)[None,:]))
        pmode=np.load(out/f'{name}__fundamental_mode.npz')['pressure_Pa']
        projection=(p@(C*pmode))/float(np.dot(C*pmode,pmode))
        # A diagnostic fit to the actual advanced history, not a new acceptance gate.
        # The undamped C-weighted modal projection suppresses other initial modes.
        mask=t>=.02;tt=t[mask];yy=projection[mask]
        f0=case['damped_fundamental_Hz'];d0=case['modal_decay_s_inv']
        def residual(x):
            freq,decay,aa,bb=x
            return np.exp(-decay*tt)*(aa*np.cos(2*math.pi*freq*tt)+bb*np.sin(2*math.pi*freq*tt))-yy
        fit=least_squares(residual,[f0,d0,float(projection[0]),0.],bounds=([.8*f0,0,-5,-5],[1.2*f0,100,5,5]),xtol=1e-12,ftol=1e-12,gtol=1e-12)
        rows.append({'case':name,'C_chamber_m3_Pa':sum(C[i] for i,c in enumerate(mesh['cells']) if c['branch']=='chamber'),
             'pressure_max_Pa':float(p.max()),'pressure_min_Pa':float(p.min()),
             'maximum_acoustic_speed_conservative_m_s':umax,'maximum_acoustic_Mach_conservative':umax/mesh['sound_speed_m_s'],
             'actual_transient_modal_fit_frequency_Hz':float(fit.x[0]),'matrix_damped_frequency_Hz':f0,
             'fit_frequency_relative_difference':float(fit.x[0]/f0-1),'actual_transient_modal_fit_decay_s_inv':float(fit.x[1]),
             'fit_rms_amplitude_relative':float(np.sqrt(np.mean(fit.fun**2))/max(np.sqrt(np.mean(yy**2)),1e-30)),
             'fit_window_start_s':.02,'fit_window_end_s':float(t[-1]),
             'fit_status':'DIAGNOSTIC_NO_NEW_ACCEPTANCE_GATE_NOT_EXPERIMENTAL_FREQUENCY'})
        if root['engine_kind']=='valved' and case['boundary']=='closed':
            geo=root['candidates']['minimum_change']
            pocket=next(s for s in geo['network']['inlet'] if s['id']=='cassette_downstream_plenum')
            pocketlength=pocket['length_m'];pocketV=math.pi*pocket['diameter_start_m']**2/4*pocketlength
            historical=json.loads((out.parent/'historicalR1_closed_chamberfront/results/results.json').read_text())
            old=next(x for x in historical['cases'] if x['candidate']==case['candidate'] and x['boundary']=='closed')
            pockets.append({'candidate':case['candidate'],'historical_R1_rigid_closure_x_m':.11,
                'retained_pocket_closure_x_m':root['valve']['cad_layout_m']['seat_downstream_x'],
                'additional_pocket_length_m':pocketlength,'additional_pocket_volume_m3':pocketV,
                'main_no_pocket_frequency_Hz':old['fundamental_Hz'],'retained_pocket_frequency_Hz':case['fundamental_Hz'],
                'frequency_relative_shift':case['fundamental_Hz']/old['fundamental_Hz']-1,
                'status':'HISTORICAL_R1_TO_CURRENT_PHYSICAL_SEAT_BOTH_ACTUAL_TRANSIENTS_RETAINED_NOT_MOVING_REED',
                'input_intervention':'current main retains frozen downstream plenum as closed inlet deadleg; historical R1 omitted it',
                'historical_code_sha256':historical['solver_sha256'],'current_code_sha256':r['solver_sha256']})
    packet={'parameters_sha256':core.sha256(parameters),'main_solver_sha256':r['solver_sha256'],
            'diagnostic_code_sha256':core.sha256(__file__),'raw_history_diagnostics':rows,'closed_seat_pocket_sensitivity':pockets,
            'scope':'Additional reproducible diagnostics; final nominal histories/results unmodified; no physical validation'}
    core.write_json(out/'additional_diagnostics.json',packet);core.write_csv(out/'actual_transient_diagnostics.csv',rows)
    if pockets:core.write_csv(out/'closed_seat_pocket_sensitivity.csv',pockets)
    print(json.dumps({'cases':len(rows),'pocket_cases':len(pockets),'max_Mach':max(x['maximum_acoustic_Mach_conservative'] for x in rows)}))

if __name__=='__main__':main()
