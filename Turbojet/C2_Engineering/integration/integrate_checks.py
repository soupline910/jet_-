"""Independent dimensional and conservation checks; not an engine operating model."""
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--repo',type=Path,required=True)
    parser.add_argument('--case',type=Path,required=True)
    parser.add_argument('--out',type=Path,default=Path(__file__).resolve().parent)
    args=parser.parse_args()
    source=args.repo/'Shared/Blender/generate_concepts.py'
    tree=ast.parse(source.read_text())
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='turbojet')
    def call(name):
        n=next(n for n in ast.walk(fn) if isinstance(n,ast.Call) and n.args and
            isinstance(n.args[0],ast.Constant) and n.args[0].value==name)
        return n
    def val(n,i):return ast.literal_eval(n.args[i])
    exhaust=call('Exhaust_duct_illustrative')
    ri_start=val(exhaust,6);ro_start=val(exhaust,5)
    ro_end=ast.literal_eval(next(k.value for k in exhaust.keywords if k.arg=='end_radius'))
    ri_end=ro_end-(ro_start-ri_start)
    outer=call('Annular_combustor_outer_liner_cutaway')
    inner=call('Annular_combustor_inner_liner_cutaway')
    blades=call('Turbine_symbolic_non-aerodynamic')
    shaft=call('Common_shaft_LINKS_COMPRESSOR_TO_TURBINE')
    chamber_outer=val(outer,6);chamber_inner=val(inner,5)
    chamber_length=val(outer,2)-val(outer,1)
    root_radius=val(blades,3);tip_radius=val(blades,4)
    case=json.loads(args.case.read_text())
    inputs=case['inputs'];p=case['points'][0]
    inlet_flow=p['air_mass_flow_kg_s'];fuel=p['fuel_mass_flow_kg_s']
    nozzle_area=math.pi*(ri_end/1000)**2
    chamber_area=math.pi*(chamber_outer**2-chamber_inner**2)
    turbine_area=math.pi*(tip_radius**2-root_radius**2)
    diameter=p['nozzle_equivalent_round_diameter_mm']
    geometry={
      'scope':'Full-circle analytical interpretation of the C1 cutaway dimensions; not a sealed pressure-shell, flow or rotor validation',
      'generator_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
      'C1_nozzle_exit_ID_mm':2*ri_end,
      'C1_nozzle_exit_area_mm2':nozzle_area*1e6,
      'conditional_A_exit_ID_mm':diameter,
      'conditional_A_exit_area_mm2':p['nozzle_exit_area_m2']*1e6,
      'C1_over_conditional_A_nozzle_area_ratio':nozzle_area/p['nozzle_exit_area_m2'],
      'combustor_gas_annulus_radii_mm':[chamber_inner,chamber_outer],
      'combustor_nominal_full_annulus_volume_L':chamber_area*chamber_length/1e6,
      'turbine_rotor_annulus_radii_mm':[root_radius,tip_radius],
      'combustor_exit_full_annulus_area_mm2':chamber_area,
      'turbine_rotor_full_annulus_area_mm2':turbine_area,
      'combustor_outer_radius_over_rotor_tip_mm':chamber_outer-tip_radius,
      'shaft_symbolic_diameter_mm':2*val(shaft,5),
      'shaft_symbolic_axial_extent_mm':[val(shaft,1),val(shaft,2)],
      'unresolved_interfaces':[
        'No measured compressor/turbine maps or common-shaft speed',
        'No designed NGV, combustor-to-turbine transition, hot rotor shroud or pressure/bypass sealing',
        'No bearing supports, rotor dynamics, lubrication circuit or hot clearances',
        'No atomizer selection or verified fuel pressure/flow control',
        'No map-matched exhaust nozzle; do not replace ID102 with ID33 solely from this conditional case',
      ],
      'fabrication_released':False,
    }
    # Independent scalar checks use reported states, not the agent solver functions.
    ma=30.;g=9.81;rho=1.225;cd_a=.30;crr=.02;speed=15.
    road=crr*ma*g+.5*rho*cd_a*speed**2
    tref=inputs['enthalpy_reference_temperature_K']
    cp=inputs['air_cp_J_kgK'];cpg=inputs['gas_cp_J_kgK']
    h3=cp*(p['Tt3_K']-tref);h4=cpg*(p['Tt4_K']-tref)
    combustion=inlet_flow*h3+fuel*inputs['combustor_efficiency']*inputs['fuel_LHV_J_kg']-(inlet_flow+fuel)*h4
    compressor=inlet_flow*cp*(p['Tt3_K']-p['Tt2_K'])
    turbine=(inlet_flow+fuel)*cpg*(p['Tt4_K']-p['Tt5_K'])*inputs['mechanical_efficiency']
    shaft_res=turbine-compressor-inlet_flow*inputs['auxiliary_shaft_work_J_per_kg_air']
    nozzle_mass=p['exit_density_kg_m3']*p['nozzle_exit_area_m2']*p['exit_velocity_m_s']
    thrust=nozzle_mass*p['exit_velocity_m_s']-inlet_flow*speed+(p['exit_static_pressure_Pa']-inputs['ambient_static_pressure_Pa'])*p['nozzle_exit_area_m2']
    checks={
      'load_N':road,'load_match':math.isclose(road,p['target_net_thrust_N'],abs_tol=1e-9),
      'combustion_energy_residual_W':combustion,
      'shaft_energy_residual_W':shaft_res,
      'nozzle_mass_residual_kg_s':nozzle_mass-inlet_flow-fuel,
      'independent_net_thrust_N':thrust,
      'fuel_600s_kg':fuel*600,
      'maximum_600s_nonfuel_mass_remainder_kg':ma-fuel*600,
      'remaining_mass_excludes_start_acceleration_shutdown_reserve_and_all_unselected_hardware':True,
      'requirements_proven_by_0D':False,
      'full_maps_matched':bool(p['map_matched']),
    }
    assert checks['load_match']
    assert abs(combustion)<1e-5 and abs(shaft_res)<1e-5
    assert abs(checks['nozzle_mass_residual_kg_s'])<1e-10
    assert math.isclose(thrust,road,abs_tol=1e-8)
    assert math.isclose(2*ri_end,102.)
    assert 9.5<geometry['C1_over_conditional_A_nozzle_area_ratio']<9.7
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/'C1_geometry_interface_audit.json').write_text(json.dumps(geometry,ensure_ascii=False,indent=2))
    (args.out/'independent_consistency.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2))
    print(json.dumps({'independent_conservation':'PASS','geometry_audit':'PASS',
      'nozzle_area_ratio':geometry['C1_over_conditional_A_nozzle_area_ratio'],
      'net_thrust_N':thrust,'fuel_600s_kg':fuel*600,'fabrication_released':False}))

if __name__=='__main__':main()
