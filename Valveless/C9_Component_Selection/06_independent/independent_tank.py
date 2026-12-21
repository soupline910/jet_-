"""Direct-HEOS implicit internal-energy audit, separate from primary T,m RK4.

No primary files/functions are imported. At each step m is prescribed exactly,
and a bracketing scalar solve closes trapezoidal U balance. There is no PCHIP,
temperature derivative, explicit temperature ODE, or primary state seed.
"""
from __future__ import annotations
import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import CoolProp.CoolProp as CP
from CoolProp import AbstractState
from scipy.optimize import brentq

from independent_math import digest

HERE=Path(__file__).resolve().parent
BASE=HERE.parent


class DirectVessel:
    def __init__(self,volume,Cwall,UA,Ta,Tref=293.15,Tmin=230,Tmax=300):
        self.V,self.Cw,self.UA,self.Ta,self.Tref=volume,Cwall,UA,Ta,Tref
        self.Tmin,self.Tmax=Tmin,Tmax
        self.liquid=AbstractState('HEOS','Propane')
        self.vapor=AbstractState('HEOS','Propane')
        self.gas=AbstractState('HEOS','Propane')

    def state(self,T,m):
        self.liquid.update(CP.QT_INPUTS,0,T)
        self.vapor.update(CP.QT_INPUTS,1,T)
        rl,rv=self.liquid.rhomass(),self.vapor.rhomass()
        if m/self.V >= rv:
            mv=(self.V-m/rl)/(1/rv-1/rl)
            ml=m-mv
            if min(ml,mv)<-1e-9:
                raise ValueError('invalid two-phase or overfilled vessel')
            U=ml*self.liquid.umass()+mv*self.vapor.umass()+self.Cw*(T-self.Tref)
            return {'T_K':T,'mass_kg':m,'U_J':U,'pressure_Pa':self.vapor.p(),
                    'liquid_kg':ml,'vapor_kg':mv,'hout_J_kg':self.vapor.hmass(),
                    'qheat_W':self.UA*(self.Ta-T),'phase':'two_phase',
                    'volume_residual_m3':ml/rl+mv/rv-self.V}
        self.gas.update(CP.DmassT_INPUTS,m/self.V,T)
        return {'T_K':T,'mass_kg':m,'U_J':m*self.gas.umass()+self.Cw*(T-self.Tref),
                'pressure_Pa':self.gas.p(),'liquid_kg':0.0,'vapor_kg':m,
                'hout_J_kg':self.gas.hmass(),'qheat_W':self.UA*(self.Ta-T),
                'phase':'gas','volume_residual_m3':0.0}

    def initial_mass(self,T,fill):
        self.liquid.update(CP.QT_INPUTS,0,T)
        self.vapor.update(CP.QT_INPUTS,1,T)
        return self.V*(fill*self.liquid.rhomass()+(1-fill)*self.vapor.rhomass())


def simulate(case,dt=.25):
    V=float(case['volume_m3']); Cw=float(case['wall_heat_capacity_J_K'])
    UA=float(case['UA_W_K']); Ta=float(case['initial_T_K'])
    flow=float(case['withdrawal_kg_s']); fill=float(case['fill_liquid_volume_fraction'])
    model=DirectVessel(V,Cw,UA,Ta)
    mass=model.initial_mass(Ta,fill)
    old=model.state(Ta,mass);old['time_s']=0.0
    rows=[old.copy()];heat=outH=0.;old['heat_cumulative_J']=heat;old['outH_cumulative_J']=outH
    rows[0]=old.copy();event='duration_complete';last_eq=0.
    for n in range(int(round(600/dt))):
        time=(n+1)*dt
        next_mass=mass-flow*dt
        if next_mass <= 1e-6:
            event='minimum_inventory';break
        def residual(T):
            nxt=model.state(T,next_mass)
            return (nxt['U_J']-old['U_J']-.5*dt*(old['qheat_W']+nxt['qheat_W']-
                                  flow*(old['hout_J_kg']+nxt['hout_J_kg'])))
        low,high=model.Tmin,model.Tmax
        fl,fh=residual(low),residual(high)
        if fl*fh>0:
            event='temperature_domain';break
        nextT=brentq(residual,low,high,xtol=2e-10,rtol=1e-13)
        nxt=model.state(nextT,next_mass)
        heat+=.5*dt*(old['qheat_W']+nxt['qheat_W'])
        outH+=.5*dt*flow*(old['hout_J_kg']+nxt['hout_J_kg'])
        last_eq=max(last_eq,abs(residual(nextT)))
        nxt.update({'time_s':time,'heat_cumulative_J':heat,'outH_cumulative_J':outH})
        rows.append(nxt.copy());old=nxt;mass=next_mass
    end=rows[-1];start=rows[0]
    scale=max(abs(end['U_J']-start['U_J']),abs(heat),abs(outH),1.)
    closure=(end['U_J']-start['U_J']-heat+outH)/scale
    return {'case':case,'method':'direct HEOS T-equilibrium + implicit trapezoidal U,m balance',
            'dt_s':dt,'event':event,'end_time_s':end['time_s'],
            'start':start,'end':end,'mass_balance_kg':end['mass_kg']-start['mass_kg']+flow*end['time_s'],
            'energy_dynamic_scale_J':scale,'energy_relative_closure':closure,
            'max_step_equation_residual_J':last_eq,'rows':rows}


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--case-file',type=Path,default=HERE/'tank_audit_cases.json')
    ap.add_argument('--dt',type=float,default=.25)
    ap.add_argument('--out',type=Path,default=HERE/'raw/tank_alternate.json')
    args=ap.parse_args();cases=json.loads(args.case_file.read_text())['cases']
    outputs=[]
    args.out.parent.mkdir(parents=True,exist_ok=True)
    for case in cases:
        result=simulate(case,args.dt)
        trace_path=args.out.parent/('tank_'+case['id']+'_dt'+str(args.dt).replace('.','p')+'.csv')
        with trace_path.open('w') as f:
            writer=csv.DictWriter(f,fieldnames=list(result['rows'][0]))
            writer.writeheader();writer.writerows(result.pop('rows'))
        result.update({'trace_file':str(trace_path.relative_to(BASE)),
                       'trace_sha256':digest(trace_path)})
        outputs.append(result)
    result={'schema':'c9-independent-direct-heos-tank-v1',
            'created_utc':datetime.now(timezone.utc).isoformat(),
            'inputs':{str(args.case_file.relative_to(BASE)):digest(args.case_file),
                      'independent_tank.py':digest(Path(__file__)),
                      'independent_math.py':digest(HERE/'independent_math.py')},
            'properties_version':CP.get_global_param_string('version'),
            'independence':'No primary imports, derivatives, PCHIP or explicit T ODE; same HEOS EOS remains shared',
            'cases':outputs,
            'pass':all(abs(r['energy_relative_closure'])<=.001 and abs(r['mass_balance_kg'])<=1e-9 for r in outputs)}
    args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'out':str(args.out),'pass':result['pass'],'cases':[{'id':x['case']['id'],'event':x['event'],'end_time_s':x['end_time_s'],'T_K':x['end']['T_K'],'pressure_Pa':x['end']['pressure_Pa']} for x in outputs]}))


if __name__=='__main__':main()
