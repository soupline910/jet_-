"""Independent raw-ledger and alternate-solution comparison for C9 tanks."""
from __future__ import annotations
import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.integrate import simpson
from independent_math import digest
from independent_tank import DirectVessel

HERE=Path(__file__).resolve().parent
BASE=HERE.parent


def crossing(t,values,threshold):
    k=np.flatnonzero(values<=threshold)
    if not len(k):return None
    i=int(k[0])
    if i==0:return float(t[0])
    return float(t[i-1]+(threshold-values[i-1])*(t[i]-t[i-1])/(values[i]-values[i-1]))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--primary',type=Path,required=True)
    ap.add_argument('--alternate',type=Path,required=True)
    ap.add_argument('--out',type=Path,default=HERE/'raw/tank_campaign_audit.json')
    args=ap.parse_args()
    p=args.primary
    case_rows=list(csv.DictReader((p/'case_index.csv').open()))
    data=np.load(p/'raw_dt1.npz')
    t=data['time_s'];ids=[str(x) for x in data['case_id']]
    source_byid={r['case_id']:r for r in case_rows}
    rawchecks=[]
    for j,cid in enumerate(ids):
        rec=source_byid[cid];q=float(rec['q_kg_s'])
        ix=np.flatnonzero(np.isfinite(data['T_K'][:,j]))
        if not len(ix):
            rawchecks.append({'case_id':cid,'pass':False,'error':'no initial state'});continue
        continuous=np.array_equal(ix,np.arange(ix[-1]+1))
        tt=t[ix];mass=data['m_kg'][ix,j];energy=data['U_J'][ix,j]
        mass_error=float(np.max(np.abs(mass-mass[0]+q*tt)))
        if len(ix)>1:
            heat=float(simpson(data['Qdot_W'][ix,j],x=tt))
            enthalpy=float(simpson(data['hout_J_kg'][ix,j]*q,x=tt))
        else:heat=enthalpy=0.
        du=float(energy[-1]-energy[0]);scale=max(abs(du),abs(heat),abs(enthalpy),1.)
        er=(du-heat+enthalpy)/scale
        # Shift is applied to raw endpoints and quadrature independently; this
        # detects a mass/energy reference cancellation without using |U0|.
        shift=1e6
        shifted_du=float((energy[-1]+shift*mass[-1])-(energy[0]+shift*mass[0]))
        shifted_H=enthalpy+shift*q*float(tt[-1])
        shift_difference=(shifted_du-heat+shifted_H)-(du-heat+enthalpy)
        rawchecks.append({'case_id':cid,'finite_samples':len(ix),'last_t_s':float(tt[-1]),
                          'continuous_prefix':bool(continuous),'mass_error_kg':mass_error,
                          'delta_U_J':du,'heat_Simpson_J':heat,'outH_Simpson_J':enthalpy,
                          'dynamic_scale_J':scale,'energy_relative_residual':er,
                          'reference_shift_closure_difference_J':shift_difference,
                          'pass':bool(continuous and mass_error<=1e-9 and abs(er)<=.001 and abs(shift_difference)<=1e-5)})
    alt=json.loads(args.alternate.read_text());comparisons=[]
    for a in alt['cases']:
        c=a['case']
        def match(r):
            pairs=[('V_m3','volume_m3'),('Cwall_J_K','wall_heat_capacity_J_K'),
                   ('liquid_volume_fraction','fill_liquid_volume_fraction'),
                   ('Tamb_K','initial_T_K'),('q_kg_s','withdrawal_kg_s'),('UA_W_K','UA_W_K')]
            return all(abs(float(r[k])-float(c[v]))<=1e-10*max(1,abs(float(c[v]))) for k,v in pairs)
        hits=[r for r in case_rows if match(r)]
        if len(hits)!=1:
            comparisons.append({'audit_case':c['id'],'pass':False,'join_matches':len(hits)});continue
        rec=hits[0];j=ids.index(rec['case_id'])
        ix=np.flatnonzero(np.isfinite(data['T_K'][:,j]));tt=t[ix]
        ar=list(csv.DictReader((BASE/a['trace_file']).open()))
        at=np.array([float(r['time_s']) for r in ar])
        mask=tt<=at[-1]+1e-8;ix=ix[mask];tt=tt[mask]
        ai=np.rint(tt/a['dt_s']).astype(int)
        if not np.allclose(at[ai],tt,atol=1e-8,rtol=0):raise ValueError('alternate time join mismatch')
        AT=np.array([float(ar[k]['T_K']) for k in ai]);AP=np.array([float(ar[k]['pressure_Pa']) for k in ai])
        AML=np.array([float(ar[k]['liquid_kg']) for k in ai])
        Tdiff=float(np.max(np.abs(AT-data['T_K'][ix,j])))
        Pdiff=float(np.max(np.abs(AP-data['p_Pa'][ix,j])/AP))
        MLdiff=float(np.max(np.abs(AML-data['ml_kg'][ix,j]))/data['m_kg'][0,j])
        direct=DirectVessel(float(c['volume_m3']),float(c['wall_heat_capacity_J_K']),float(c['UA_W_K']),float(c['initial_T_K']))
        reconstructed=[direct.state(float(data['T_K'][k,j]),float(data['m_kg'][k,j])) for k in ix]
        U=np.array([r['U_J'] for r in reconstructed]);hout=np.array([r['hout_J_kg'] for r in reconstructed])
        qheat=np.array([r['qheat_W'] for r in reconstructed])
        H=float(simpson(hout*float(c['withdrawal_kg_s']),x=tt)) if len(tt)>1 else 0.
        Q=float(simpson(qheat,x=tt)) if len(tt)>1 else 0.
        dU=float(U[-1]-U[0]);scale=max(abs(dU),abs(H),abs(Q),1.)
        eos_er=(dU-Q+H)/scale
        p_eos=np.array([r['pressure_Pa'] for r in reconstructed])
        eos_p_err=float(np.max(np.abs(p_eos-data['p_Pa'][ix,j])/p_eos))
        events=[]
        for threshold in [301325,351325,451325,551325,651325]:
            primary_time=crossing(tt,data['p_Pa'][ix,j],threshold)
            alt_time=crossing(at,np.array([float(r['pressure_Pa']) for r in ar]),threshold)
            # An event beyond the common stored domain is not independently
            # compared to a primary event which was never stored.
            comparable=primary_time is not None and alt_time is not None
            events.append({'threshold_Pa_abs':threshold,'primary_s':primary_time,'alternate_s':alt_time,
                           'compared':comparable,'difference_s':abs(primary_time-alt_time) if comparable else None})
        event_pass=all(r['difference_s']<=2 for r in events if r['compared'])
        comparisons.append({'audit_case':c['id'],'primary_case_id':rec['case_id'],
                            'common_samples':len(tt),'common_last_time_s':float(tt[-1]),
                            'temperature_difference_K':Tdiff,'pressure_relative_difference':Pdiff,
                            'liquid_mass_difference_over_initial':MLdiff,
                            'EOS_reconstructed_energy_relative_closure':eos_er,
                            'EOS_reconstructed_pressure_relative_difference':eos_p_err,
                            'EOS_reconstructed_U_minus_stored_max_J':float(np.max(np.abs(U-data['U_J'][ix,j]))),
                            'pressure_crossings':events,
                            'primary_phases_seen':np.unique(data['phase'][ix,j]).tolist(),
                            'alternate_phases_seen':sorted({ar[k]['phase'] for k in ai}),
                            'pass':bool(Tdiff<=.2 and Pdiff<=.01 and MLdiff<=.002 and abs(eos_er)<=.001 and event_pass)})
    result={'schema':'c9-independent-tank-campaign-audit-v1',
            'created_utc':datetime.now(timezone.utc).isoformat(),
            'method':'All raw mass/energy ledgers independently Simpson-integrated; selected states direct HEOS reconstructed; separate implicit U,m solutions compared only over common saved finite prefix',
            'scope':'Same HEOS property model; algorithm and ledger independence, not independent EOS validation or actual cylinder certification',
            'inputs':{str((p/'case_index.csv').relative_to(BASE)):digest(p/'case_index.csv'),
                      str((p/'raw_dt1.npz').relative_to(BASE)):digest(p/'raw_dt1.npz'),
                      str(args.alternate.relative_to(BASE)):digest(args.alternate),
                      'audit_tank_outputs.py':digest(Path(__file__)),
                      'independent_tank.py':digest(HERE/'independent_tank.py')},
            'raw_cases':rawchecks,'alternate_cases':comparisons,
            'raw_mass_max_error_kg':max(r.get('mass_error_kg',float('inf')) for r in rawchecks),
            'raw_energy_max_absolute_relative_residual':max(abs(r.get('energy_relative_residual',float('inf'))) for r in rawchecks),
            'pass':all(r['pass'] for r in rawchecks+comparisons)}
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'out':str(args.out),'pass':result['pass'],'raw_cases':len(rawchecks),
                      'mass_max_kg':result['raw_mass_max_error_kg'],
                      'energy_max_relative':result['raw_energy_max_absolute_relative_residual'],
                      'alternate_cases':comparisons}))


if __name__=='__main__':main()
