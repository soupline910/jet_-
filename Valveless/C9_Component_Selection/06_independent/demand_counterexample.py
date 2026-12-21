"""Construct two possible unmeasured demands with different conditional choices.

Objective is declared explicitly: reproduce target steady flow at the lowest
regulator setting in 0.5--4 bar(g), after a fixed assumed line. This is a proof
of non-identifiability, not a claim that pressure minimization is C7's objective.
"""
from __future__ import annotations
import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import CoolProp.CoolProp as CP
from scipy.optimize import brentq
from independent_math import digest, nozzle_mach, scalar_line_solve

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
DEMANDS=[.1,.25,1.2]


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=HERE/'raw/demand_counterexample.json')
    args=ap.parse_args()
    p_atm=101325.;T=293.15
    R=CP.PropsSI('GAS_CONSTANT','Propane')/CP.PropsSI('MOLAR_MASS','Propane')
    cp=CP.PropsSI('CP0MASS','T',T,'P',p_atm,'Propane');gamma=cp/(cp-R)
    mu=CP.PropsSI('VISCOSITY','T',T,'P',p_atm,'Propane')
    source=BASE/'01_injector_catalog/air_curves.json'
    tables=json.loads(source.read_text())['catalog_records']
    candidates=[]
    for rec in tables:
        stdT=rec['standard_T_K'];stdP=rec['standard_p_Pa']
        raw_knots=[]
        for row in rec['flow_points']:
            p=stdP+row['pressure_psig']*6894.757293168
            m=row['air_scfh']*.028316846592/3600*stdP/(287.05*stdT)
            raw_knots.append((p,m/nozzle_mach(1,p,stdT,stdP,287.05,1.4)))
        def cda(p):
            if not raw_knots[0][0]<=p<=raw_knots[-1][0]:
                raise ValueError('outside observed pressure range')
            k=next(i for i in range(len(raw_knots)-1) if raw_knots[i][0]<=p<=raw_knots[i+1][0])
            a,b=raw_knots[k],raw_knots[k+1]
            return (a[1]*(b[0]-p)+b[1]*(p-a[0]))/(b[0]-a[0])
        def solve(Pg):
            return scalar_line_solve(p_atm+Pg,p_atm,T,R,gamma,mu,.006,1,5,1.5e-6,cda)
        low,high=solve(50000),solve(400000)
        rows=[]
        for demand in DEMANDS:
            target=demand*.001
            if target<low['mass_kg_s']:
                rows.append({'demand_g_s':demand,'status':'BELOW_MINIMUM_FLOW',
                             'minimum_setting_flow_g_s':low['mass_kg_s']*1000})
            elif target>high['mass_kg_s']:
                rows.append({'demand_g_s':demand,'status':'ABOVE_MAXIMUM_FLOW',
                             'maximum_setting_flow_g_s':high['mass_kg_s']*1000})
            else:
                pg=brentq(lambda p:solve(p)['mass_kg_s']-target,50000,400000,xtol=1e-5)
                state=solve(pg)
                rows.append({'demand_g_s':demand,'status':'INTERIOR_TARGET',
                             'setpoint_bar_g':pg/1e5,'state':state})
        candidates.append({'sku':rec['sku'],'bore_mm':rec['bore_mm'],
                           'low_setting':low,'high_setting':high,'demands':rows})
    choices=[]
    for demand in DEMANDS:
        feasible=[]
        for candidate in candidates:
            row=next(r for r in candidate['demands'] if r['demand_g_s']==demand)
            if row['status']=='INTERIOR_TARGET':
                feasible.append({'sku':candidate['sku'],'bore_mm':candidate['bore_mm'],
                                 'setpoint_bar_g':row['setpoint_bar_g']})
        feasible.sort(key=lambda r:r['setpoint_bar_g'])
        choices.append({'demand_g_s':demand,'ordered_feasible_choices':feasible,
                        'minimum_pressure_choice':feasible[0] if feasible else None})
    result={'schema':'c9-independent-identifiability-counterexample-v1',
            'created_utc':datetime.now(timezone.utc).isoformat(),
            'objective':'Match prescribed steady mass flow at minimum regulator setpoint in 0.5--4 bar(g); no probability or performance score',
            'assumptions':{'pure_propane':True,'T_K':T,'p_back_abs_Pa':p_atm,
                           'line_ID_m':.006,'line_length_m':1,'line_K':5,'roughness_m':1.5e-6,
                           'droop_fraction':0,'Cd_transfer_multiplier':1,
                           'R_J_kgK':R,'gamma':gamma,'mu_Pa_s':mu,
                           'coefficients':'each SKU own observed air table transformed to CdA; all14 knots linear; not measured propane calibration'},
            'inputs':{'air_curves.json':digest(source),'demand_counterexample.py':digest(Path(__file__)),
                      'independent_math.py':digest(HERE/'independent_math.py')},
            'candidates':candidates,'choices':choices,
            'counterexample_proved':len({x['minimum_pressure_choice']['sku'] for x in choices if x['minimum_pressure_choice']})>=2,
            'additional_case_reason':'Original0.1 and1.2g/s cases remain archived. Added0.25g/s to demonstrate demand-dependent choice using both SKU models that meet the independent5% air interpolation gate, because original0.1 example requires excluded B20.',
            'interpretation':'All demands are compatible with the current missing C7 demand measurement. Different choices under an identical declared objective prove that the present evidence does not identify a unique actual engine optimum. Original0.1g/s B20 fails independent5% interpolation gate;0.25 and1.2g/s examples use accepted air interpolants. No example validates fuel-specific Cd, hot hardware or actual C7 demand.'}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'out':str(args.out),'counterexample_proved':result['counterexample_proved'],'choices':choices}))


if __name__=='__main__':main()
