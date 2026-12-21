"""Independent exact-threshold targeted supply audit; one physical trajectory."""
from __future__ import annotations
import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from scipy.integrate import simpson
from independent_math import digest
from audit_tank_outputs import crossing

HERE=Path(__file__).resolve().parent
BASE=HERE.parent


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--alternate',type=Path,required=True)
    ap.add_argument('--out',type=Path,default=HERE/'raw/targeted_supply_audit.json')
    args=ap.parse_args()
    root=BASE/'03_supply_limits';p=root/'results/targeted_r0'
    inp=json.loads((p/'inputs_frozen.json').read_text())
    # Cache each NPZ array once. This avoids the repeated decompression cost
    # seen in the earlier all864-condition audit without changing arithmetic.
    with np.load(p/'raw_dt0p5.npz') as archive:data={k:archive[k] for k in archive.files}
    t=data['time_s'];ids=[str(x) for x in data['case_id']]
    rows=list(csv.DictReader((p/'case_index.csv').open()));outcomes=list(csv.DictReader((p/'outcomes_dt0p5.csv').open()))
    duplicate=all(np.array_equal(data[k][:,0],data[k][:,1],equal_nan=True)
                  for k in ['T_K','p_Pa','m_kg','ml_kg','mv_kg','U_J','Qin_J','Hout_J','hout_J_kg','Qdot_W'])
    ledgers=[]
    for j,cid in enumerate(ids):
        rec=next(r for r in rows if r['case_id']==cid);q=float(rec['q_kg_s'])
        m=data['m_kg'][:,j];U=data['U_J'][:,j]
        Q=float(simpson(data['Qdot_W'][:,j],x=t));H=float(simpson(data['hout_J_kg'][:,j]*q,x=t))
        dU=float(U[-1]-U[0]);scale=max(abs(dU),abs(Q),abs(H),1.)
        er=(dU-Q+H)/scale;me=float(np.max(np.abs(m-m[0]+q*t)))
        ledgers.append({'group_id':cid,'samples':len(t),'mass_max_error_kg':me,
                        'energy_dynamic_relative_residual':er,'pass':me<=1e-9 and abs(er)<=.001})
    alt=json.loads(args.alternate.read_text())['cases'][0]
    ref=list(csv.DictReader((BASE/alt['trace_file']).open()))
    at=np.array([float(r['time_s']) for r in ref]);ai=np.rint(t/alt['dt_s']).astype(int)
    if not np.allclose(at[ai],t,atol=1e-8,rtol=0):raise ValueError('alternate time join')
    AT=np.array([float(ref[k]['T_K']) for k in ai]);AP=np.array([float(ref[k]['pressure_Pa']) for k in ai])
    AML=np.array([float(ref[k]['liquid_kg']) for k in ai]);m0=float(rows[0]['m0_kg'])
    Tdiff=float(np.max(np.abs(AT-data['T_K'][:,0])))
    Pdiff=float(np.max(np.abs(AP-data['p_Pa'][:,0])/AP))
    MLdiff=float(np.max(np.abs(AML-data['ml_kg'][:,0]))/m0)
    targets=[]
    for r in outcomes:
        j=ids.index(r['group_id']);threshold=float(r['required_cylinder_bar_abs'])*1e5
        recovered=crossing(t,data['p_Pa'][:,j],threshold)
        separate=crossing(at,np.array([float(x['pressure_Pa']) for x in ref]),threshold)
        saved=float(r['first_pressure_crossing_s']) if r['first_pressure_crossing_s'] else None
        expected_pass=recovered is None
        pressure=101325+float(r['outlet_setpoint_bar_g_assumed'])*1e5+150000
        cross_match=(saved is None and recovered is None) or (saved is not None and recovered is not None and abs(saved-recovered)<=1e-6)
        alt_cross_match=(separate is None and recovered is None) or (separate is not None and recovered is not None and abs(separate-recovered)<=2)
        margin=float(data['p_Pa'][-1,j]-threshold)/1e5
        targets.append({'group_id':r['group_id'],'sku':r['sku'],'required_cylinder_Pa_abs':threshold,
                         'raw_recomputed_crossing_s':recovered,'alternate_crossing_s':separate,
                         'conditional_600s_source_pass':expected_pass,'P600_margin_bar':margin,
                         'pass':bool(cross_match and alt_cross_match and (r['conditional_600s_source_pass']=='True')==expected_pass and
                               abs(pressure-threshold)<=1e-6 and abs(margin-float(r['P600_margin_bar']))<=1e-9)})
    source_checks=[]
    for group in inp['root_groups']:
        source=BASE/group['root_source_csv_path_from_C9']
        source_rows=list(csv.DictReader(source.open()))
        for rootrow in group['roots']:
            line=rootrow['root_row_line_1based']
            snapshot=source_rows[line-2]
            source_checks.append({'group_id':group['group_id'],'sku':rootrow['sku'],
                                   'source_sha_matches':digest(source)==group['root_source_csv_sha256'],
                                   'snapshot_matches_exact_csv_row':snapshot==rootrow['source_row_snapshot'],
                                   'pass':digest(source)==group['root_source_csv_sha256'] and snapshot==rootrow['source_row_snapshot']})
    result={'schema':'c9-independent-exact-threshold-supply-audit-v1','created_utc':datetime.now(timezone.utc).isoformat(),
            'inputs':{'targeted_manifest':digest(p/'run_manifest.json'),'raw_dt0p5':digest(p/'raw_dt0p5.npz'),
                      'alternate_receipt':digest(args.alternate),'audit_code':digest(Path(__file__))},
            'physical_trajectory_count':1,'stored_duplicate_group_columns':len(ids),
            'duplicate_physical_state_arrays_identical':duplicate,'pressure_threshold_count':len(targets),
            'raw_ledgers':ledgers,'exact_root_source_checks':source_checks,
            'alternate_T_max_difference_K':Tdiff,'alternate_pressure_max_relative_difference':Pdiff,
            'alternate_liquid_mass_max_difference_over_initial':MLdiff,'threshold_checks':targets,
            'scope':'Equal prescribed1.2g/s at12L/fill.5/20C/UA5/Cwall4800 is one assumed thermal trajectory. After a threshold crossing,continued demand is an infeasible-delivery diagnostic. Line20C is assumed independently of cooling tank; no coupled line thermal model,actual regulator curve,actual cylinderUA or actualC7 demand is validated.',
            'pass':bool(duplicate and all(x['pass'] for x in ledgers+targets+source_checks) and Tdiff<=.2 and Pdiff<=.01 and MLdiff<=.002)}
    args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'out':str(args.out),'pass':result['pass'],'physical_trajectories':1,
                      'T_max_difference_K':Tdiff,'pressure_relative_difference':Pdiff,'thresholds':targets}))


if __name__=='__main__':main()
