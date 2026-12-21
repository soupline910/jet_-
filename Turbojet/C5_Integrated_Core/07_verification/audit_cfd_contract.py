#!/usr/bin/env python3
"""F independent boundary/profile/hash audit of CFD input contracts."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
from independent_replay import balanced,blocks,boundary,clean,outer_list,value_from,NUMBER

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def distance(point,curve):
    answer=math.inf
    for a,b in zip(curve,curve[1:]):
        ab=[b[i]-a[i] for i in range(2)];ap=[point[i]-a[i] for i in range(2)];dd=sum(v*v for v in ab)
        t=max(0.,min(1.,sum(x*y for x,y in zip(ap,ab))/dd)) if dd else 0.
        answer=min(answer,math.hypot(*(point[i]-a[i]-t*ab[i] for i in range(2))))
    return answer

def actual_contract(case,common,g,metadata,properties):
    mesh=case/'constant/polyMesh';patches=boundary(mesh/'boundary')
    _,body=outer_list(mesh/'points');v=[float(x) for x in re.findall(NUMBER,body)];pts=[v[i:i+3] for i in range(0,len(v),3)]
    _,body=outer_list(mesh/'faces');faces=[[int(x) for x in q.group(2).split()] for q in re.finditer(r'(\d+)\s*\(([^()]*)\)',body)]
    wall_distance={}
    for name,key in [('innerWall','inner_wall_xr_m'),('outerWall','outer_wall_xr_m')]:
        patch=patches[name];ids=set(i for f in faces[patch['start']:patch['start']+patch['count']] for i in f)
        wall_distance[name]=max(distance([pts[i][0],math.hypot(pts[i][1],pts[i][2])],g[key]) for i in ids)
    raw={};dimension_checks={}
    for name in ('p','T','U','k','omega'):
        tx=clean((case/'0'/name).read_text());body,_=balanced(tx,tx.index('{',tx.index('boundaryField')),'{','}');raw[name]=blocks(body)
        if name in ('k','omega'):
            dim=[int(v) for v in re.search(r'dimensions\s*\[([^]]+)\]',tx).group(1).split()]
            dimension_checks[f'actual_{name}_SI_dimensions']=dim==({'k':[0,2,-2,0,0,0,0],'omega':[0,0,-1,0,0,0,0]}[name])
    n=patches['inlet']['count']
    p0=value_from(raw['p']['inlet'],n,key='p0');t0=value_from(raw['T']['inlet'],n,key='T0');ut=value_from(raw['U']['inlet'],n,True,key='tangentialVelocity')
    # R1.3 centralizes the former solver-case profile/turbulence constants.
    # Acceptance uses actual dictionaries, not the presence of shared keys alone.
    pamp=common['inlet_total_pressure_amplitude_fraction'];samp=common['inlet_swirl_amplitude_fraction']
    pp=[common['Pt2_Pa']*(1-pamp*math.cos(2*math.pi*(j+.5)/n)) for j in range(n)]
    uu=[common['Ctheta2_m_s']*(1-samp*math.cos(2*math.pi*(j+.5)/n)) for j in range(n)]
    errors={'p0_profile_Pa':max(abs(a-b) for a,b in zip(p0,pp)),
            'T0_K':max(abs(x-common['Tt2_K']) for x in t0),
            'tangential_velocity_profile_m_s':max(max(abs(x[0]),abs(x[1]),abs(x[2]-y)) for x,y in zip(ut,uu)),
            'inlet_k_m2_s2':max(abs(v-common['inlet_turbulent_k_m2_s2']) for v in value_from(raw['k']['inlet'],n)),
            'inlet_omega_s_inv':max(abs(v-common['inlet_turbulent_omega_s_inv']) for v in value_from(raw['omega']['inlet'],n))}
    typ=lambda name,patch,want:bool(re.search(r'\btype\s+'+want+r'\s*;',raw[name][patch]))
    schemes=clean((case/'system/fvSchemes').read_text());turb=clean((case/'constant/turbulenceProperties').read_text());ctrl=clean((case/'system/controlDict').read_text())
    thermo=clean((case/'constant/thermophysicalProperties').read_text())
    pr=float(re.search(r'\bPr\s+('+NUMBER+r')\s*;',thermo).group(1));mu=float(re.search(r'\bmu\s+('+NUMBER+r')\s*;',thermo).group(1))
    checks={'actual_inner_wall_on_shared_profile':wall_distance['innerWall']<1e-10,'actual_outer_wall_on_shared_profile':wall_distance['outerWall']<1e-10,
            'actual_p0_profile_matches_shared':errors['p0_profile_Pa']<1e-7,'metadata_Pt_amplitude_matches_shared':metadata['inlet_Pt_amplitude_fraction']==pamp,
            'actual_T0_matches_shared':errors['T0_K']<1e-9,'actual_swirl_profile_matches_shared':errors['tangential_velocity_profile_m_s']<1e-9,
            'actual_inlet_k_matches_shared':typ('k','inlet','fixedValue') and errors['inlet_k_m2_s2']<1e-9,
            'actual_inlet_omega_matches_shared':typ('omega','inlet','fixedValue') and errors['inlet_omega_s_inv']<1e-9,
            'actual_Pr_matches_shared':pr==properties['cfd_air_viscosity']['Prandtl_number'],
            'actual_mu_matches_shared':mu==properties['cfd_air_viscosity']['mu_Pa_s'],
            'inlet_total_pressure_BC':typ('p','inlet','totalPressure'),'inlet_total_temperature_BC':typ('T','inlet','totalTemperature'),
            'inlet_massflow_not_forced':typ('U','inlet','pressureInletOutletVelocity'),
            'outlet_static_fixedValue':typ('p','outlet','fixedValue') and max(abs(v-common['outlet_static_pressure_Pa']) for v in value_from(raw['p']['outlet'],patches['outlet']['count']))<1e-8,
            'actual_noSlip_walls':all(typ('U',name,'noSlip') for name in ('innerWall','outerWall')),
            'actual_adiabatic_T_walls':all(typ('T',name,'zeroGradient') for name in ('innerWall','outerWall')),
            'actual_Euler_time_scheme':bool(re.search(r'ddtSchemes\s*\{\s*default\s+Euler\s*;',schemes)),
            'actual_SST':bool(re.search(r'RASModel\s+kOmegaSST\s*;',turb)),
            'actual_rhoPimpleFoam':bool(re.search(r'application\s+rhoPimpleFoam\s*;',ctrl))}
    checks.update(dimension_checks)
    paths=[mesh/k for k in ('points','faces','boundary')]+[case/'0'/k for k in ('p','T','U','k','omega')]+[case/'system'/k for k in ('controlDict','fvSchemes')]+[case/'constant'/k for k in ('turbulenceProperties','thermophysicalProperties')]
    log=case/'log.checkMesh';tx=log.read_text(errors='replace')
    return {'checks':checks,'actual_boundary_profile_max_errors':errors,'actual_wall_point_max_distance_m':wall_distance,
            'pressure_amplitude_fraction_shared_assumption':pamp,'pressure_amplitude_provenance':'R1.3 shared cold_CFD_common_comparison; independently checked against actual 0-p profile and metadata',
            'actual_transport':{'Pr':pr,'mu_Pa_s':mu},
            'input_sha256':{str(q.relative_to(case)):sha(q) for q in paths},'checkMesh_log_sha256':sha(log),'checkMesh_reports_Mesh_OK':'Mesh OK.' in tx}

ap=argparse.ArgumentParser();ap.add_argument("--root",type=Path,default=Path(__file__).resolve().parent.parent);ap.add_argument("--out",type=Path,default=Path(__file__).with_name("cfd_contract_audit.json"));a=ap.parse_args()
sp=a.root/"shared/parameters.json";p=json.loads(sp.read_text());common=p["system"]["cold_CFD_common_comparison"];rows=[]
for mp in sorted((a.root/"04_diffuser/cfd/cases").rglob("case_metadata.json")):
    m=json.loads(mp.read_text());g=p["variants"][m["variant"]]["diffuser"]
    # Metadata stations may add collinear points but must lie on the same frozen
    # selected piecewise-linear wall. This verifies declared reconstruction,
    # not extraction of every original C3 wall or resolved rotating geometry.
    di=max(distance(q[0],g["inner_wall_xr_m"]) for q in m["stations_xr_m"])
    do=max(distance(q[1],g["outer_wall_xr_m"]) for q in m["stations_xr_m"])
    checks={"shared_sha_match":m["parameter_source_sha256"]==sha(sp),"inlet_Pt_common":m["inlet_Pt_mean_Pa"]==common["Pt2_Pa"],"inlet_Tt_common":m["inlet_Tt_K"]==common["Tt2_K"],"inlet_swirl_common":m["inlet_swirl_mean_m_s"]==common["Ctheta2_m_s"],"outlet_p_common":m["outlet_static_Pa"]==common["outlet_static_pressure_Pa"],"flow_not_prescribed":m["massflow_prescribed"] is False,"frozen_inner_profile":di<1e-10,"frozen_outer_profile":do<1e-10}
    actual=actual_contract(mp.parent,common,g,m,p['system']['properties']);checks.update(actual['checks'])
    rows.append({"case":str(mp.parent),"metadata_sha256":sha(mp),"shared_sha256":m["parameter_source_sha256"],"cell_count":m["cells"],"max_inner_profile_distance_m":di,"max_outer_profile_distance_m":do,"actual_saved_input_contract":actual,"checks":checks,"status":"PASS" if all(checks.values()) else "FAIL","scope":m["scope"]})
profilechecks=['shared_sha_match','actual_p0_profile_matches_shared','metadata_Pt_amplitude_matches_shared','actual_inlet_k_matches_shared','actual_inlet_omega_matches_shared','actual_k_SI_dimensions','actual_omega_SI_dimensions','actual_Pr_matches_shared','actual_mu_matches_shared']
out={"shared_sha256":sha(sp),"cases":rows,"status":"PASS" if rows and all(r["status"]=="PASS" for r in rows) else "FAIL","single_source_profile_gate":"PASS" if rows and all(all(r['checks'][k] for k in profilechecks) for r in rows) else "FAIL","limits":["Actual wall vertices and 0-field dictionaries are checked as well as metadata; this covers only the stationary reconstructed subregion.","R1.3 centralizes the formerly case-specific Pt profile amplitude, inlet k/omega and transport Pr; physical values are conditional assumptions, not measured rotor wakes.","C3 baseline is a parameterized 360 reconstruction of display geometry; this is not all-solid CAD-to-CFD identity proof.","Fuel stems, rotor/backface cavity, combustion and turbine/NGV are not resolved by the 5-degree stationary wedge.","A common forced inlet total state/swirl and outlet static pressure is a component comparison; each massflow is a response, not a matched core operating point.","The nine failed transient calculations cannot support quantitative performance rankings or GCI."]}
a.out.write_text(json.dumps(out,indent=2)+"\n");print(json.dumps({"cases":len(rows),"status":out["status"],"failed":[r["case"] for r in rows if r["status"]!="PASS"]}))
