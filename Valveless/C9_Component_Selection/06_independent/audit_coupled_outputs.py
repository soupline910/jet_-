"""Audit saved coupled traces without importing any primary calculation code.

Uses exit-Mach density*velocity, independently reconstructed pressure stations,
and a simultaneous two-variable least-squares solve for selected scalar states.
"""
from __future__ import annotations
import argparse
import csv
import gzip
import itertools
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from independent_math import digest, nozzle_mach, scalar_line_solve

HERE=Path(__file__).resolve().parent
BASE=HERE.parent


def derive_calibrations(path):
    out={}
    for rec in json.loads(path.read_text())['catalog_records']:
        pairs=[]
        for row in rec['flow_points']:
            p=rec['standard_p_Pa']+row['pressure_psig']*6894.757293168
            m=row['air_scfh']*.028316846592/3600*rec['standard_p_Pa']/(287.05*rec['standard_T_K'])
            area=m/nozzle_mach(1,p,rec['engineering_assumed_upstream_T_K'],rec['catalog_p_down_Pa'],287.05,1.4)
            pairs.append((p,area))
        out[rec['sku']]=np.array(pairs)
    return out


def read_trace(path):
    with gzip.open(path,'rt') as f:
        return np.genfromtxt(f,delimiter=',',names=True)


def vector_mach_flux(area,p0,T0,pd,R,g):
    rc=(2/(g+1))**(g/(g-1))
    r=np.maximum(pd/p0,rc)
    M=np.sqrt(np.maximum(0,2/(g-1)*(r**(-(g-1)/g)-1)))
    Te=T0/(1+.5*(g-1)*M*M)
    rho=p0*r/(R*Te);v=M*np.sqrt(g*R*Te)
    return area*rho*v


def recover_cover(intervals,lo,hi):
    """Sweep ordered interval endpoints and return covered/gap segments."""
    cursor=lo;gaps=[]
    for left,right in sorted(intervals):
        if right<lo or left>hi:continue
        if left>cursor:gaps.append([cursor,min(left,hi)])
        cursor=max(cursor,right)
    if cursor<hi:gaps.append([cursor,hi])
    return not gaps,gaps


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--primary',type=Path,required=True)
    ap.add_argument('--out',type=Path,default=HERE/'raw/coupled_campaign_audit.json')
    args=ap.parse_args();p=args.primary
    inp=json.loads((p/'inputs_frozen_copy.json').read_text())
    prop=json.loads((p/'properties.json').read_text())
    calibration_source=BASE/'01_injector_catalog/air_curves.json'
    calibration=derive_calibrations(calibration_source)
    model_rows=json.loads((p/'catalog_models.json').read_text())
    calchecks=[]
    for row in model_rows:
        independent=calibration[row['sku']]
        saved=np.array(row['all14_CdA_knots_m2'])
        error=float(np.max(np.abs(saved-independent[:,1])/independent[:,1]))
        calchecks.append({'sku':row['sku'],'CdA_max_relative_difference':error,
                          'constant_gate':row['constant_10pct_gate'],
                          'interpolation_gate':row['interpolation_5pct_gate'],
                          'pass':error<=1e-7})
    line=inp['line_base'];D=line['ID_m'];A=math.pi*D*D/4
    traces=[];trace_inputs={};trace_cache={}
    for path in sorted((p/'raw_phase').glob('*.csv.gz')):
        d=read_trace(path)
        if path.name.startswith('pilot_'):
            sku=re.search(r'(B-\d+-SS)',path.name).group(1);gasid='propane'
            p1=d['p1_static_Pa_abs'];setpoint=100000.;amp=.3
        else:
            m=re.fullmatch(r'(B-\d+-SS)_(.+)_g(\d+)_a([\d.]+)\.csv\.gz',path.name)
            if not m:raise ValueError('unknown trace identity '+path.name)
            sku,gasid,setpoint,amp=m.groups();setpoint=float(setpoint);amp=float(amp)
            p1=np.full(len(d),inp['p_atm_Pa_abs']+setpoint)
        gas=prop[gasid];R,g,T,mu=gas['R'],gas['gamma'],gas['T'],gas['mu']
        q=d['mdot_kg_s'];p2=d['p2_static_Pa_abs'];p0=d['p20_stag_Pa_abs'];T0=d['T20_stag_K'];pb=d['pb_Pa_abs']
        knots=calibration[sku];area=np.interp(p0,knots[:,0],knots[:,1])
        q2=vector_mach_flux(area,p0,T0,pb,R,g)
        qerr=float(np.max(np.abs(q2-q)/np.maximum(np.abs(q),1e-15)))
        M=q*np.sqrt(R*T)/(A*p2*np.sqrt(g));fac=1+.5*(g-1)*M*M
        p0hat=p2*fac**(g/(g-1));T0hat=T*fac
        stationerr=float(max(np.max(np.abs(p0hat-p0)/p0),np.max(np.abs(T0hat-T0)/T0),np.max(np.abs(M-d['Mach_line']))))
        Re=4*q/(math.pi*D*mu)
        aa=(-2.457*np.log((7/Re)**.9+.27*line['roughness_m']/D))**16
        bb=(37530/Re)**16
        f=8*((8/Re)**12+(aa+bb)**(-1.5))**(1/12)
        B=(q/A)**2*R*T
        residual=(p1*p1-p2*p2-B*(f*line['L_m']/D+line['K']+2*np.log(p1/p2)))/(p1*p1)
        lineerr=float(np.max(np.abs(residual)))
        rc=(2/(g+1))**(g/(g-1));choke=(pb/p0<=rc).astype(float)
        choke_mismatch=int(np.count_nonzero(choke!=d['choked']))
        M1=q*np.sqrt(R*T)/(A*p1*np.sqrt(g));p10=p1*(1+.5*(g-1)*M1*M1)**(g/(g-1))
        total_loss=float(np.min(p10-p0))
        own_domain=bool(np.min(p0)>=knots[0,0] and np.max(p0)<=knots[-1,0])
        refinement=[]
        if len(d)==1600:
            full_mean=float(q.mean());fullac=float(np.std(q));fullmin=float(p0.min())
            for n in [400,800]:
                step=1600//n;qq=q[::step];pp=p0[::step]
                refinement.append({'n':n,'mean_relative':abs(float(qq.mean())-full_mean)/full_mean,
                                   'AC_relative':abs(float(np.std(qq))-fullac)/max(fullac,full_mean*1e-6),
                                   'p0min_relative':abs(float(pp.min())-fullmin)/fullmin,
                                   'choked_fraction_difference':abs(float(choke[::step].mean())-float(choke.mean()))})
        finecheck=all(max(r['mean_relative'],r['AC_relative'],r['p0min_relative'])<=.005 and r['choked_fraction_difference']<=.005 for r in refinement if r['n']==800)
        traces.append({'file':str(path.relative_to(BASE)),'samples':len(d),'sku':sku,'gas':gasid,
                       'q_Mach_relative_error':qerr,'station_relative_error':stationerr,
                       'line_scaled_residual':lineerr,'choke_mismatches':choke_mismatch,
                       'total_pressure_loss_min_Pa':total_loss,'inside_calibration_domain':own_domain,
                       'mean_flow_g_s':float(q.mean())*1000,'phase_refinement':refinement,
                       'catalogue_is_excluded':next(r['interpolation_5pct_gate']!='PASS' for r in model_rows if r['sku']==sku),
                       'pass':qerr<=1e-7 and stationerr<=1e-7 and lineerr<=1e-8 and choke_mismatch==0 and total_loss>=-1e-5 and finecheck})
        trace_inputs[str(path.relative_to(BASE))]=digest(path)
        trace_cache[path.name]=(d,gasid,sku)
    # Preselected scalar states use a genuinely different unknown vector and
    # least-squares method, rather than primary bisection+Picard iteration.
    selected=[('B-28-SS_propane_g100000_a0.0.csv.gz',0),
              ('B-39-SS_propane_g50000_a0.3.csv.gz',400),
              ('B-55-SS_propane80_nbutane20_g400000_a0.6.csv.gz',1200)]
    scalars=[]
    for name,k in selected:
        if name not in trace_cache:continue
        d,gasid,sku=trace_cache[name];gas=prop[gasid];knots=calibration[sku]
        pg=float(re.search(r'_g(\d+)_a',name).group(1));p1=inp['p_atm_Pa_abs']+pg
        def area(p0):return float(np.interp(p0,knots[:,0],knots[:,1]))
        alt=scalar_line_solve(p1,float(d['pb_Pa_abs'][k]),gas['T'],gas['R'],gas['gamma'],gas['mu'],D,line['L_m'],line['K'],line['roughness_m'],area)
        errs={'mass_relative':abs(alt['mass_kg_s']-d['mdot_kg_s'][k])/d['mdot_kg_s'][k],
              'p2_relative':abs(alt['tip_static_Pa']-d['p2_static_Pa_abs'][k])/d['p2_static_Pa_abs'][k],
              'p20_relative':abs(alt['tip_stagnation_Pa']-d['p20_stag_Pa_abs'][k])/d['p20_stag_Pa_abs'][k]}
        scalars.append({'file':name,'phase_index':k,'alternate':alt,'errors':errs,
                        'pass':bool(alt['valid'] and max(errs.values())<=.001 and max(abs(x) for x in alt['scaled_equations'])<=1e-8)})
    kit=None
    if (p/'robust_intervals_GOK.csv').exists():
        intervals=list(csv.DictReader((p/'robust_intervals_GOK.csv').open()))
        subsets=list(csv.DictReader((p/'kit_subset_enumeration.csv').open()))
        valid={r['sku']:(float(r['robust_min_g_s']),float(r['robust_max_g_s'])) for r in intervals if r['robust_min_g_s'] and r['robust_max_g_s'] and float(r['robust_min_g_s'])<=float(r['robust_max_g_s'])}
        low,high=inp['kit_envelope']['demand_min_g_s'],inp['kit_envelope']['demand_max_g_s']
        independently=[]
        for n in range(1,len(valid)+1):
            for subset in itertools.combinations(valid,n):
                yes,gaps=recover_cover([valid[s] for s in subset],low,high)
                independently.append({'skus':'+'.join(subset),'count':n,'continuous_cover':yes,'gaps':gaps})
        saved={r['skus']:r['continuous_cover']=='True' for r in subsets}
        enumeration_match=len(saved)==len(independently) and all(saved.get(r['skus'])==r['continuous_cover'] for r in independently)
        winners=[r for r in independently if r['continuous_cover']]
        best=min((r['count'] for r in winners),default=None)
        full,gaps=recover_cover(list(valid.values()),low,high)
        attainable_low=min(v[0] for v in valid.values())
        attainable_high=max(v[1] for v in valid.values())
        partial=[]
        for n in range(1,len(valid)+1):
            for subset in itertools.combinations(valid,n):
                yes,missing=recover_cover([valid[s] for s in subset],attainable_low,attainable_high)
                partial.append({'skus':'+'.join(subset),'count':n,'continuous_cover':yes,'gaps':missing})
        partial_min=min((r['count'] for r in partial if r['continuous_cover']),default=None)
        kit={'declared_envelope_g_s':[low,high],'valid_intervals':valid,
             'independently_enumerated_admissible_subsets':len(independently),
             'enumeration_matches_primary':enumeration_match,
             'minimum_count':best,'minimum_covers':[r for r in winners if r['count']==best],
             'all_admitted_SKUs_cover_envelope':full,'all_admitted_SKU_gaps':gaps,
             'coverage_verdict':'PASS_CONDITIONAL_ENVELOPE' if full else 'FAIL_DECLARED_ENVELOPE',
             'separate_attainable_union_envelope_g_s':[attainable_low,attainable_high],
             'separate_attainable_union_minimum_SKU_count':partial_min,
             'separate_attainable_union_minimum_subsets':[r for r in partial if r['continuous_cover'] and r['count']==partial_min],
             'separate_attainable_union_subset_checks':partial,
             'interpretation':'No envelope shift or excluded B20 reclassification is permitted. Numerical agreement can PASS while this declared coverage task FAILS.'}
    result={'schema':'c9-independent-coupled-campaign-audit-v1',
            'created_utc':datetime.now(timezone.utc).isoformat(),
            'independence':'No primary functions imported/called/copied; same declared R/gamma/mu and shared source/EOS data. Exit-Mach algebra and simultaneous2-variable least-squares algorithm are separate.',
            'inputs':{'primary_inputs':digest(p/'inputs_frozen_copy.json'),'properties':digest(p/'properties.json'),
                      'catalogue_raw':digest(calibration_source),'audit_code':digest(Path(__file__)),
                      'math_code':digest(HERE/'independent_math.py'),'trace_hashes':trace_inputs},
            'calibration_checks':calchecks,'raw_trace_checks':traces,
            'alternate_scalar_checks':scalars,'kit_coverage_audit':kit,
            'traces_count':len(traces),'states_count':sum(r['samples'] for r in traces),
            'max_nozzle_relative_error':max(r['q_Mach_relative_error'] for r in traces),
            'max_line_normalized_residual':max(r['line_scaled_residual'] for r in traces),
            'numerical_audit_pass':all(r['pass'] for r in calchecks+traces+scalars) and (kit is None or kit['enumeration_matches_primary'])}
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'out':str(args.out),'numerical_audit_pass':result['numerical_audit_pass'],
                      'traces':result['traces_count'],'states':result['states_count'],
                      'max_nozzle_error':result['max_nozzle_relative_error'],
                      'max_line_residual':result['max_line_normalized_residual'],
                      'scalar_checks':scalars,'kit':kit}))


if __name__=='__main__':main()
