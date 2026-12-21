#!/usr/bin/env python3
"""Local diagnostic of C5 root stopping/conditioning, not an independent checker."""
import hashlib
import json
import math
from pathlib import Path
import sys
import numpy as np
import scipy
from scipy.optimize import root

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
C5 = REPO / 'Turbojet/C5_Integrated_Core'
sys.path.insert(0, str(C5 / '07_verification'))
from independent_system import point


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    cfg = json.loads((HERE / 'root_diagnostic_contract.json').read_text())
    src = HERE / 'raw/matching/results.json'
    saved = json.loads(src.read_text())
    historic = json.loads((C5 / '07_verification/system_replay.json').read_text())
    hist = {r['case_id']:r for r in historic['cases']}
    pars = saved['shared_inputs']
    rows = []
    for case in saved['cases']:
        summary = case['summary']; raw = case['raw_point']
        name, speed = summary['variant'], summary['N_rpm']
        m, p6 = raw['up']['mdot'], raw['down']['Pt6_core_Pa']
        tit = raw['burner']['Tt5_K']
        cold = raw['mode'] == 'cold_external_drive'
        coord = np.array([m / .1, p6 / 1e5])
        def residual(z):
            q = point(pars, name, speed, z[0] * .1, z[1] * 1e5, tit, cold)
            return np.array([q['residual_turbine_capacity_kg_s'] / .1,
                             q['residual_nozzle_capacity_kg_s'] / .1])
        f0 = residual(coord)
        sols = []
        for seed in cfg['local_seeds_relative']:
            try:
                sol = root(residual, coord * np.array(seed), method='hybr', options={'xtol':cfg['root_xtol']})
                good = bool(np.all(np.isfinite(sol.x)) and np.max(np.abs(sol.fun)) <= cfg['root_residual_max_for_diagnostic_convergence'])
                sols.append({'seed_multiplier':seed, 'success_flag':bool(sol.success), 'converged_residual':good,
                             'coordinate_scaled':sol.x.tolist(), 'residual_scaled':sol.fun.tolist(), 'message':str(sol.message)})
            except (ValueError, OverflowError, ZeroDivisionError) as exc:
                sols.append({'seed_multiplier':seed, 'converged_residual':False, 'error':str(exc)})
        converged = [np.array(s['coordinate_scaled']) for s in sols if s['converged_residual']]
        clusters = []
        for z in converged:
            if not any(float(np.max(np.abs(z-c))) <= cfg['scaled_root_cluster_radius'] for c in clusters):
                clusters.append(z)
        jacobians = []
        for eps in cfg['central_difference_steps_scaled']:
            columns = []
            for k in range(2):
                dz = np.zeros(2); dz[k] = eps
                columns.append((residual(coord+dz) - residual(coord-dz)) / (2*eps))
            jac = np.column_stack(columns)
            correction = np.linalg.solve(jac, -f0)
            jacobians.append({'step_scaled':eps,'matrix':jac.tolist(), 'condition_2_scaled':float(np.linalg.cond(jac)),
                              'determinant_scaled':float(np.linalg.det(jac)), 'newton_correction_scaled':correction.tolist()})
        best = min(converged, key=lambda z:float(np.max(np.abs(residual(z))))) if converged else None
        oldroot = hist[summary['case_id']]['local_independent_root']
        r = {'case_id':summary['case_id'],'variant':name,'mode':raw['mode'],'N_rpm':speed,'TIT_K':tit,
             'saved_coordinates':{'mdot_kg_s':m,'Pt6_core_Pa':p6}, 'saved_equation_residual_scaled':f0.tolist(),
             'historical_coordinate_gate':oldroot['coordinate_gate'], 'local_solutions':sols,
             'local_cluster_count':len(clusters), 'jacobian_probes':jacobians,
             'json_binary64_roundtrip_exact':json.loads(json.dumps([m,p6])) == [m,p6],
             'hypothetical_14g_absolute_differences':{'mdot_kg_s':float(format(m,'.14g'))-m,'Pt6_core_Pa':float(format(p6,'.14g'))-p6}}
        if best is not None:
            exact = {'mdot_kg_s':float(best[0]*.1),'Pt6_core_Pa':float(best[1]*1e5)}
            differences = {k:exact[k]-v for k,v in r['saved_coordinates'].items()}
            mismatch = {k:d for k,d in differences.items() if abs(d)>max(1e-9,1e-8*abs(r['saved_coordinates'][k]))}
            r.update({'best_local_coordinates':exact,'best_minus_saved':differences,'best_vs_saved_strict_gate':'FAIL' if mismatch else 'PASS',
                      'Newton_prediction_relative_disagreement':float(np.linalg.norm(np.array(jacobians[-1]['newton_correction_scaled'])-(best-coord)) / max(np.linalg.norm(best-coord),1e-20))})
        rows.append(r)
    out = {'scope':__doc__, 'contract_sha256':digest(HERE/'root_diagnostic_contract.json'), 'source_result_sha256':digest(src),
           'historical_F_equations_sha256':digest(C5/'07_verification/independent_system.py'),
           'historical_F_components_sha256':digest(C5/'07_verification/independent_components.py'),
           'library_versions':{'numpy':np.__version__,'scipy':scipy.__version__},'cases':rows,
           'summary':{'nominal_roots':len(rows),'historical_strict_fail_count':sum(r['historical_coordinate_gate']=='FAIL' for r in rows),
                      'local_seed_attempts':sum(len(r['local_solutions']) for r in rows),
                      'residual_qualified_local_seed_results':sum(s['converged_residual'] for r in rows for s in r['local_solutions']),
                      'scipy_success_flag_count':sum(s.get('success_flag',False) for r in rows for s in r['local_solutions']),
                      'excluded_or_residual_failed_local_seeds':sum(not s['converged_residual'] for r in rows for s in r['local_solutions']),
                      'each_nominal_root_has_at_least_one_residual_qualified_seed':all(any(s['converged_residual'] for s in r['local_solutions']) for r in rows),
                      'new_local_vs_saved_strict_fail_count':sum(r.get('best_vs_saved_strict_gate')=='FAIL' for r in rows),
                      'root_cluster_counts':sorted(set(r['local_cluster_count'] for r in rows)),
                      'condition_2_scaled_range':[min(j['condition_2_scaled'] for r in rows for j in r['jacobian_probes']),max(j['condition_2_scaled'] for r in rows for j in r['jacobian_probes'])],
                      'all_saved_float_coordinates_JSON_roundtrip_exact':all(r['json_binary64_roundtrip_exact'] for r in rows)},
           'execution':'COMPLETED','numerical':'INSUFFICIENT','model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE',
           'interpretation':'Local simple-root conditioning/stopping diagnostic. Historical FAIL retained; no global multiplicity proof, no engine validation.'}
    (HERE/'postprocess/root_diagnostics.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(json.dumps(out['summary'],indent=2))


if __name__ == '__main__':
    main()
