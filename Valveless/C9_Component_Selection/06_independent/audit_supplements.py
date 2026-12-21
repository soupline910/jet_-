"""Independent checks of phase postprocessing, source join, and named hose."""
from __future__ import annotations
import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import CoolProp.CoolProp as CP
import numpy as np
from independent_math import digest, scalar_line_solve
from audit_coupled_outputs import derive_calibrations, read_trace

HERE=Path(__file__).resolve().parent
BASE=HERE.parent


def csvrows(path):return list(csv.DictReader(path.open()))


def json_scalar(value):
    """Normalize NumPy scalar diagnostics without changing any calculation."""
    if isinstance(value,np.generic):return value.item()
    raise TypeError('unsupported JSON value '+type(value).__name__)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=HERE/'raw/supplement_audit.json')
    args=ap.parse_args()
    root=BASE/'04_system_simulation';campaign=root/'results_r0';post=root/'postprocess_r0';hose=root/'hose_supplement_r0'
    props=json.loads((campaign/'properties.json').read_text())
    phase_rows=csvrows(post/'nozzle_internal_phase_diagnostic.csv')
    phases=[];samples=0
    # Four extremal/mean imposed-backpressure phases per file;9 uniformly
    # spaced temperatures on each internal expansion path. This deliberately
    # differs from primary17 pressure-ratio stations at all1600 phases.
    for r in phase_rows:
        path=campaign/'raw_phase'/r['raw_file'];data=read_trace(path);gas=props[r['gas']];g=gas['gamma']
        checks=[]
        for k in [0,400,800,1200]:
            p0=float(data['p20_stag_Pa_abs'][k]);T0=float(data['T20_stag_K'][k]);pb=float(data['pb_Pa_abs'][k])
            rc=(2/(g+1))**(g/(g-1));ratio=max(rc,pb/p0)
            Te=T0*ratio**((g-1)/g)
            for j in range(9):
                T=T0+(Te-T0)*j/8;p=p0*(T/T0)**(g/(g-1))
                dew=float(CP.PropsSI('P','T',T,'Q',1,gas['fluid']))
                checks.append(p/dew);samples+=1
        phases.append({'raw_file':r['raw_file'],'raw_hash_matches':digest(path)==r['raw_sha256'],
                       'independent_sampled_path_max_p_over_dew':max(checks),
                       'primary_conservative_all_phases_max_p_over_dew':float(r['maximum_p_over_conservative_dew']),
                       'primary_pass_label':r['vapor_side_diagnostic_pass'],
                       'pass':digest(path)==r['raw_sha256'] and max(checks)<1 and r['vapor_side_diagnostic_pass']=='True'})
    # Reconstruct every pressure-grid bounding join directly from the source
    # table. Neither primary join functions nor nozzle functions are imported.
    cap_source=BASE/'03_supply_limits/derived/capacity_600s_nominal_label_not_exceeded.csv'
    caps=csvrows(cap_source);lookup={}
    def group(r):return (r['vessel_id'],float(r['liquid_volume_fraction']),float(r['ambient_C']),float(r['UA_W_K_assumed']))
    for r in caps:lookup.setdefault(group(r),{})[float(r['outlet_bar_g_assumed'])]=r
    joined=csvrows(post/'nozzle_supply_600s_join.csv');joins=[]
    for r in joined:
        group_rows=lookup[group(r)];lo=float(r['source_pressure_grid_low_bar_g']);hi=float(r['source_pressure_grid_high_bar_g'])
        P=float(r['nozzle_min_setting_bar_g_assumed']);demand=float(r['demand_g_s'])
        low=float(group_rows[hi]['capacity_lower_g_s']);high=float(group_rows[lo]['capacity_upper_g_s'])
        expected=('CONDITIONAL_PASS_BOUND' if demand<=low else
                  'CONDITIONAL_FAIL_BOUND' if demand>high else 'UNRESOLVED_SOURCE_PRESSURE_GRID')
        pressure=101325+P*1e5+150000
        joins.append({'sku':r['sku'],'source_group':list(group(r)),'demand_g_s':demand,
                      'expected_lower_g_s':low,'expected_upper_g_s':high,
                      'expected_classification':expected,
                      'pass':lo-1e-10<=P<=hi+1e-10 and
                       abs(low-float(r['source_capacity_lower_bound_g_s']))<1e-12 and
                       abs(high-float(r['source_capacity_upper_bound_g_s']))<1e-12 and
                       expected==r['joint_status'] and
                       abs(pressure-float(r['cylinder_min_for_nozzle_Pa_abs']))<1e-6})
    hinput=json.loads((hose/'inputs_frozen_copy.json').read_text())
    rows=csvrows(hose/'named_hose_minimum_pressure.csv');hose_checks=[]
    for r in rows:
        interior=r['classification']=='INTERIOR_ROOT'
        passed=True
        if interior:
            new=float(r['minimum_setpoint_Pa_g']);old=float(r['baseline_setpoint_Pa_g'])
            delta=new-old;relative=delta/old
            passed=(abs(delta-float(r['named_hose_minus_generic_setting_Pa']))<1e-6 and
                    abs(relative-float(r['relative_setting_change']))<1e-10 and
                    float(r['normalized_flow_root_residual'])<=1e-6 and
                    float(r['line_residual_max'])<=1e-8 and
                    float(r['nozzle_residual_max'])<=1e-10 and float(r['Mach_max'])<=.3)
        hose_checks.append({'sku':r['sku'],'demand_g_s':float(r['demand_g_s']),
                            'a':float(r['a']),'droop':float(r['droop']),'K':float(r['K']),
                            'classification':r['classification'],'pass':passed})
    # Separate2-unknown solves at exact named-hose settings. Two choked scalar
    # cases and one64-phase unchoked/choked mean test; compare to target flow.
    wanted=[('B-28-SS',.25,0.,0.,5.),('B-55-SS',1.2,0.,.1,15.),('B-47-SS',.5,.3,0.,15.)]
    calibrations=derive_calibrations(BASE/'01_injector_catalog/air_curves.json');alt=[]
    gas=props['propane']
    for sku,q,a,droop,K in wanted:
        hit=next(r for r in rows if (r['sku'],float(r['demand_g_s']),float(r['a']),float(r['droop']),float(r['K']))==(sku,q,a,droop,K))
        pg=float(hit['minimum_setpoint_Pa_g']);p1=101325+(1-droop)*pg
        knots=calibrations[sku]
        def area(p):return float(np.interp(p,knots[:,0],knots[:,1]))
        n=64 if a else 1;flows=[];equations=[]
        for theta in np.arange(n)*2*math.pi/n:
            pb=101325*(1+a*math.sin(theta))
            solved=scalar_line_solve(p1,pb,gas['T'],gas['R'],gas['gamma'],gas['mu'],
                         hinput['hose']['id_m'],hinput['hose']['length_m'],K,hinput['hose']['roughness_m_assumed'],area)
            flows.append(solved['mass_kg_s']*1000);equations.extend(solved['scaled_equations'])
        error=abs(float(np.mean(flows))-q)/q
        alt.append({'sku':sku,'target_g_s':q,'a':a,'droop':droop,'K':K,
                    'phase_points':n,'alternate_mean_g_s':float(np.mean(flows)),
                    'target_relative_difference':error,'max_scaled_root_equation':max(abs(x) for x in equations),
                    'pass':error<=.001 and max(abs(x) for x in equations)<=1e-8})
    result={'schema':'c9-independent-supplement-audit-v1','created_utc':datetime.now(timezone.utc).isoformat(),
            'inputs':{'postprocess_manifest':digest(post/'postprocess_manifest.json'),
                      'capacity_source':digest(cap_source),'hose_manifest':digest(hose/'run_manifest.json'),
                      'audit_code':digest(Path(__file__)),'own_math_code':digest(HERE/'independent_math.py')},
            'phase_scope':'190 file hashes and primary pass labels checked. Independent HEOS EOS-path checks sample4 phases x9 temperature stations per file; not all1600 primary phase points or a different EOS.',
            'phase_files':len(phases),'independent_phase_path_states':samples,
            'independent_max_path_pressure_over_dew':max(x['independent_sampled_path_max_p_over_dew'] for x in phases),
            'phase_checks':phases,'join_checks':joins,'hose_checks':hose_checks,'hose_alternate_cases':alt,
            'scope':'Scenario-bound exact arithmetic/algorithm checks only.72 sampled uncertainty combinations are not proof over a continuous uncertainty set. Generic lossK/roughness, gasCd,regulator droop and actual assembly are not certified.',
            'pass':all(x['pass'] for x in phases+joins+hose_checks+alt)}
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,indent=2,default=json_scalar)+'\n')
    print(json.dumps({'out':str(args.out),'pass':result['pass'],'phase_files':len(phases),
                      'independent_path_states':samples,'join_rows':len(joins),'hose_rows':len(rows),
                      'phase_max_ratio':result['independent_max_path_pressure_over_dew'],'hose_alternate':alt},default=json_scalar))


if __name__=='__main__':main()
