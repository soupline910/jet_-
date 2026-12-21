"""Independent cart analytic checks, raw CSV balances, optional SciPy replay."""
from pathlib import Path
import csv
import hashlib
import json
import math


def logcosh(z):return abs(z)+math.log1p(math.exp(-2*abs(z)))-math.log(2)


def audit(root,reader=lambda p:Path(p).read_text()):
    base=root/'04_dynamics';team=json.loads(reader(base/'results.json'))
    result={'scope':'Demand model only, no available-engine thrust or real control verification','original_requirements':'UNPROVEN'}
    m=30.;g=9.81;crr=.02;B=.5*1.225*.30;A=crr*m*g
    def rows(name):return [{k:float(v) for k,v in r.items()} for r in csv.DictReader(reader(base/'results'/f'{name}.csv').splitlines())]
    constants={}
    for name,F in (('fixed_47',47.22975),('force_cap_calm',62.22975)):
        data=rows(name);v_inf=math.sqrt((F-A)/B);tau=m/math.sqrt((F-A)*B)
        ev=ex=ew=er=0.
        for row in data:
            t=row['time_s'];v=v_inf*math.tanh(t/tau);x=m/B*logcosh(t/tau)
            ev=max(ev,abs(row['speed_m_s']-v));ex=max(ex,abs(row['distance_m']-x))
            ew=max(ew,abs(row['thrust_work_J']-F*x))
            energy=.5*m*row['speed_m_s']**2-(row['thrust_work_J']-row['rolling_work_J']-row['drag_work_J']-row['grade_work_J'])
            er=max(er,abs(energy))
        fd=0.
        h=data[1]['time_s']-data[0]['time_s']
        for i in range(2,len(data)-2):
            dv=(-data[i+2]['speed_m_s']+8*data[i+1]['speed_m_s']-8*data[i-1]['speed_m_s']+data[i-2]['speed_m_s'])/(12*h)
            fd=max(fd,abs(m*dv-(F-A-B*data[i]['speed_m_s']**2)))
        t15=tau*math.atanh(15/v_inf) if v_inf>15 else None
        x15=m/(2*B)*math.log(1/(1-(15/v_inf)**2)) if v_inf>15 else None
        constants[name]={'assumed_force_N':F,'terminal_speed_m_s':v_inf,'tau_s':tau,'analytic_exact_t15_s':t15,'analytic_exact_x15_m':x15,
            'max_raw_csv_speed_error_m_s':ev,'max_raw_csv_distance_error_m':ex,'max_raw_csv_thrust_work_error_J':ew,
            'max_raw_csv_energy_balance_error_J':er,'five_point_F_equals_ma_residual_max_N':fd,
            'exact_equilibrium_arrival_is_infinite':F==47.22975}
    result['constant_force']=constants
    q=.0024672;v=15.;tend=600.;data=rows('independent_600s_hold')
    errors={k:0. for k in ('mass_kg','force_N','distance_m','work_J','mass_energy_J','kinetic_energy_J','momentum_Ns','balance_J')}
    for row in data:
        t=row['time_s'];mt=m-q*t;Ft=crr*mt*g+B*v*v
        W=v*((A+B*v*v)*t-.5*crr*g*q*t*t)
        Et=-.5*q*v*v*t;KE=.5*mt*v*v
        vals={'mass_kg':row['total_mass_kg']-mt,'force_N':row['installed_force_input_N']-Ft,
          'distance_m':row['distance_m']-v*t,'work_J':row['thrust_work_J']-W,
          'mass_energy_J':row['mass_energy_term_J']-Et,'kinetic_energy_J':row['kinetic_energy_J']-KE,
          'momentum_Ns':row['mass_momentum_term_Ns']+q*v*t,
          'balance_J':row['kinetic_energy_J']-.5*m*v*v-(row['thrust_work_J']-row['rolling_work_J']-row['drag_work_J']+row['mass_energy_term_J'])}
        for k,z in vals.items():errors[k]=max(errors[k],abs(z))
    result['independent_hold']={'mdot_assumed_kg_s':q,'fuel_600s_kg':q*tend,'end_mass_kg':m-q*tend,'end_required_force_N':crr*(m-q*tend)*g+B*v*v,
      'total_work_J':v*((A+B*v*v)*tend-.5*crr*g*q*tend*tend),'mass_kinetic_energy_term_J':-.5*q*v*v*tend,
      'distance_m':v*tend,'max_raw_csv_analytic_errors':errors,
      'scope_limit':'Starts at target speed with30kg at hold start; acceleration/start fuel is unknown and not propagated. Ideal algebraic force cancels assumed load; no engine/RPM/fuel loop.'}
    install=json.loads(reader(base/'provenance/engine_install.json'))
    wheel=base/'wheels'/install['filename']
    digest=hashlib.sha256(wheel.read_bytes()).hexdigest()
    result['scipy_provenance']={'wheel':str(wheel),'sha256_recomputed':digest,'matches_saved_pypi_record':digest==install['sha256_pypi'],'version':install['version']}
    result['team_numeric_checks']={'rows':len(list(csv.DictReader(reader(base/'verification.csv').splitlines()))),'status_limit':'Numerical check labels do not establish original hardware requirements'}
    result['convergence_rows']=list(csv.DictReader(reader(base/'convergence.csv').splitlines()))
    return result


def scipy_replay():
    import scipy
    from scipy.integrate import solve_ivp
    A=.02*30*9.81;B=.5*1.225*.30;F=62.22975;m=30.
    def rhs(t,y):
        v,x=y
        return [(F-A-B*v*v)/m,v]
    def event(t,y):return y[0]-15
    event.terminal=True;event.direction=1
    sol=solve_ivp(rhs,(0,120),(0,0),events=event,rtol=1e-11,atol=1e-13,max_step=.2)
    vinf=math.sqrt((F-A)/B);tau=m/math.sqrt((F-A)*B)
    exact_t=tau*math.atanh(15/vinf);exact_x=m/(2*B)*math.log(1/(1-(15/vinf)**2))
    return {'engine':'SciPy '+scipy.__version__,'script_imports_team_model':False,'normal_success':sol.success,'time_s':sol.t[-1],'distance_m':float(sol.y[1,-1]),'time_error_to_independent_exact_s':sol.t[-1]-exact_t,'distance_error_to_independent_exact_m':float(sol.y[1,-1])-exact_x,'nfev':sol.nfev}


if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    result=audit(root)
    result['independent_scipy_replay']=scipy_replay()
    (root/'05_validation/independent_dynamics.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
