"""Independent SI reference values for checking numerical outputs, not a solver."""
from pathlib import Path
import json
import math

HERE=Path(__file__).resolve().parent

def nozzle_reference(Pt=133245.65774953272,Tt=991.9936932195413,Pa=101325.,cp=1150.,R=287.,radius=.051):
    gamma=cp/(cp-R)
    critical=Pt*(2/(gamma+1))**(gamma/(gamma-1))
    Pe=max(Pa,critical)
    T=Tt*(Pe/Pt)**((gamma-1)/gamma)
    velocity=(2*cp*(Tt-T))**.5
    density=Pe/(R*T)
    area=math.pi*radius**2
    return {'scope':'ideal one-dimensional adiabatic isentropic nozzle reference; no wall loss, inlet flow-angle or multidimensional effects',
      'Pt_Pa':Pt,'Tt_K':Tt,'Pa_Pa':Pa,'cp_J_kgK':cp,'R_J_kgK':R,'gamma':gamma,
      'choked':Pa<=critical,'Pe_Pa':Pe,'Te_K':T,'Ve_m_s':velocity,
      'Mach_exit':velocity/math.sqrt(gamma*R*T),'exit_full_circle_area_m2':area,
      'hot_gas_mass_flow_kg_s':area*density*velocity,'not_engine_thrust_or_matched_operating_point':True}

def main():
    rho=2700.;nu=.33;radius=.07;rpm=60000.;omega=2*math.pi*rpm/60
    sigma=(3+nu)/8*rho*omega**2*radius**2
    m=30.;crr=.02;g=9.81;drag_k=.5*1.225*.30;F=47.22975
    driving=F-crr*m*g;vt=math.sqrt(driving/drag_k);tau=m/math.sqrt(driving*drag_k)
    result={'C1_tail_ideal_reference':nozzle_reference(),
      'hypothetical_D33_ideal_reference':nozzle_reference(radius=.0165),
      'disk_reference':{'scope':'plane stress isotropic free-rim continuous solid disk, not C1 entire impeller',
        'rho_kg_m3':rho,'nu':nu,'radius_m':radius,'rpm_sensitivity_not_allowable':rpm,
        'center_equibiaxial_stress_MPa':sigma/1e6,'operating_rpm_qualified':False},
      'cart_reference':{'scope':'fixed mass, constant NET thrust, no wind or wheel inertia, no fuel burn',
        'force_N':F,'rolling_N':crr*m*g,'quadratic_drag_coefficient':drag_k,
        'terminal_speed_m_s':vt,'time_constant_s':tau,
        'solution':'v=vt*tanh(t/tau); x=m/k*log(cosh(t/tau))',
        'time_to_99_percent_terminal_s':tau*math.atanh(.99),
        'exact_terminal_reached_at_finite_time':False,
        'engine_delivering_this_force_proven':False},
      'requirement_status':'UNPROVEN'}
    assert math.isclose(result['C1_tail_ideal_reference']['hot_gas_mass_flow_kg_s'],1.208915177136524,rel_tol=1e-12)
    assert math.isclose(vt,15.,abs_tol=1e-10)
    (HERE/'independent_references.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
