#!/usr/bin/env python3
"""Apply frozen source-equation addendum to independently parsed raw histories."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def integrate(y,t):
    return float(np.sum((y[:-1]+y[1:])*(t[1:]-t[:-1])/2))

def main():
    contract=HERE/'SOURCE_ENERGY_ADDENDUM.json'
    frozen=(HERE/'SOURCE_ENERGY_ADDENDUM.sha256').read_text().split()[0]
    assert sha(contract)==frozen
    source=REPO/json.loads(contract.read_text())['source']
    for engine in ['Valveless','Valved']:
        out=REPO/engine/'C6_Verification/independent_checks'
        if not (out/'raw_replay.json').exists():
            continue
        replay=json.loads((out/'raw_replay.json').read_text())
        rows=[]
        for case in replay['cases']:
            level=case['source_case'].split('/')[-1]
            path=out/(level+'_history.csv')
            data=np.genfromtxt(path,delimiter=',',names=True)
            t=data['time_s'];A0=float(data['A_J'][0])
            enum=float(data['E_J'][-1]-data['E_J'][0])+integrate(data['FH_W']+data['Fq_W'],t)
            gnum=float(data['G_J'][-1]-data['G_J'][0])+integrate(data['FG_W']+data['Fq_W'],t)
            gross=integrate(data['FH_gross_W'],t)
            visc=integrate(data['Fvisc_W'],t)
            rows.append({'case_id':case['case_id'],'candidate':case['candidate'],
                         'history_path':str(path.relative_to(REPO)),'history_sha256':sha(path),
                         'source_matched_energy_residual_J':enum,'source_matched_gauge_residual_J':gnum,
                         'historical_integrated_normal_viscous_out_J':visc,
                         'gross_enthalpy_denominator_J':gross,'initial_acoustic_denominator_J':A0,
                         'conventional_relative':abs(enum)/gross,'acoustic_scale_relative':abs(gnum)/A0,
                         'historical_gauge_residual_J':case['calculated']['gauge_energy_balance_error_J'],
                         'source_plus_visc_minus_historical_J':gnum+visc-case['calculated']['gauge_energy_balance_error_J'],
                         'conventional_gate':'PASS' if abs(enum)/gross<=.01 else 'FAIL',
                         'acoustic_scale_gate':'PASS' if abs(gnum)/A0<=.01 else 'FAIL',
                         'four_statuses':{'execution':'COMPLETED','numerical':'PASS' if abs(gnum)/A0<=.01 else 'FAIL',
                                          'model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE'}})
        result={'schema':'C6-independent-source-matched-endpoint-energy-v1','utc':datetime.now(timezone.utc).isoformat(),
                'code_sha256':sha(Path(__file__)),'addendum_sha256':frozen,'source_path':str(source.relative_to(REPO)),'source_sha256':sha(source),
                'independent_raw_replay_path':str((out/'raw_replay.json').relative_to(REPO)),
                'independent_raw_replay_sha256':sha(out/'raw_replay.json'),'cases':rows,
                'limits':['Reconstructed boundary primitive endpoint fluxes are not actual implicit/interpolated substep face fluxes.',
                          'The no-viscous-work ledger matches terms present in saved OpenFOAM v1912 h equation; historical normal-viscous ledger is retained separately.',
                          'No model adequacy or experimental validation follows from energy arithmetic.']}
        (out/'source_matched_energy.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        print(json.dumps({'engine':engine,'source_matched_acoustic_relative':[row['acoustic_scale_relative'] for row in rows]}))

if __name__=='__main__':
    main()
