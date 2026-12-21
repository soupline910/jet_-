#!/usr/bin/env python3
"""Diagnose original S3 feed without creating a recovery device or new operating point."""
import hashlib
import importlib.util
import json
from pathlib import Path

HERE=Path(__file__).resolve().parents[1]
REPO=HERE.parents[1]
C5=REPO/'Turbojet/C5_Integrated_Core'


def main():
    source=HERE/'raw/matching/results.json'
    saved=json.loads(source.read_text());shared=saved['shared_inputs']
    modpath=C5/'05_combustor/combustor_model.py'
    spec=importlib.util.spec_from_file_location('original_D',modpath);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    rows=[]
    for name in ['minimal_change','performance_candidate']:
        nref=shared['variants'][name]['compressor']['N_ref_rpm']
        case=next(c for c in saved['cases'] if c['summary']['variant']==name and c['summary']['N_rpm']==nref and c['summary']['TIT_K']==1100 and c['summary']['mode']=='hot_conditional')
        raw=case['raw_point'];co=raw['up']['diffuser']['outlet'];dr=raw['burner']['component_result'];pl=dr['network']['plenum']
        cfg=shared['variants'][name]['combustor'];cp,_,R=mod._properties(cfg)
        p,t=co['p_Pa'],co['T_K'];liner=dr['network']['equivalent_liner_static_pressure_Pa'];target=dr['core_air_mdot_kg_s']
        cda=sum(r['CdA_m2'] for r in mod.port_table(cfg));capacity=cda*mod.orifice_flux(p,t,0,cp,R)
        low,high=0.,p
        if capacity>=target:
            for _ in range(110):
                mid=(low+high)/2
                if cda*mod.orifice_flux(p,t,mid,cp,R)>target:low=mid
                else:high=mid
            resolved_liner=(low+high)/2
        else:resolved_liner=None
        port_rows=[]
        for row in mod.port_table(cfg):
            port_rows.append({'zone':row['zone'],'CdA_m2':row['CdA_m2'],'count':row['count'],
                              'forward_only_static_proxy_flow_at_nominal_liner_kg_s':row['CdA_m2']*mod.orifice_flux(p,t,liner,cp,R)})
        rows.append({'case_id':case['summary']['case_id'],'variant':name,'N_rpm':nref,'TIT_K':1100,
                     'S3_Ps_Pa':p,'S3_Ts_K':t,'S3_Vx_m_s':co['Cr3_m_s'],'S3_Vtheta_m_s':co['Ctheta3_m_s'],
                     'S3_Pt_Pa':raw['up']['pt3'],'S3_Tt_K':raw['up']['tt3'],
                     'D_reservoir_Ps_Pa':pl['p_Pa'],'D_reservoir_Ts_K':pl['T_K'],'D_Vtheta_assumed_m_s':0.,
                     'implicit_static_recovery_Pa':pl['p_Pa']-p,'remaining_total_minus_static_recovery_fraction':(pl['p_Pa']-p)/(raw['up']['pt3']-p),
                     'residual_swirl_kinetic_power_W':raw['up']['mdot']*.5*co['Ctheta3_m_s']**2,
                     'nominal_liner_static_Pa':liner,'S3_static_minus_nominal_liner_Pa':p-liner,
                     'static_feed_ideal_choked_capacity_kg_s':capacity,'requested_core_air_kg_s':target,
                     'same_flow_solved_static_proxy_liner_Pa':resolved_liner,'nominal_S5_static_Pa':dr['S5_static']['p_Pa'],
                     'solved_static_proxy_liner_minus_nominal_S5_Pa':None if resolved_liner is None else resolved_liner-dr['S5_static']['p_Pa'],
                     'port_rows':port_rows,'actual_signed_hole_flow_kg_s':None,'actual_hole_incidence_or_Cd':None,
                     'actual_angular_momentum_flux_N_m':None,'actual_wall_torque_N_m':None,
                     'angular_momentum_limit':'A scalar effective swirl without radial/circumferential profile does not define integral rho*Un*r*Vtheta*dA.',
                     'backflow_limit':'Original orifice law is forward-only and returns zero for downstream>=upstream pressure. Zero is a law limit, not resolved zero/reverse flow evidence.',
                     'actual_static_recovery_Pa':None,'actual_transition_total_pressure_loss_Pa':None,
                     'execution':'COMPLETED','numerical':'INSUFFICIENT','model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE'})
    out={'source_result_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'original_orifice_model_sha256':hashlib.sha256(modpath.read_bytes()).hexdigest(),
         'frozen_contract_sha256':hashlib.sha256((HERE/'qoi_contracts.json').read_bytes()).hexdigest(),
         'rows':rows,'scope':__doc__,'physical_or_model_inputs_changed':False,
         'limit':'Actual C p/T sent to original transverse reservoir law is a sensitivity. No momentum solution, recovery curve, physical bound, or replacement matched point is created.'}
    (HERE/'postprocess/S3_to_S4_feed_diagnostics.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(json.dumps([{k:r[k] for k in ['variant','implicit_static_recovery_Pa','S3_static_minus_nominal_liner_Pa','solved_static_proxy_liner_minus_nominal_S5_Pa']} for r in rows],indent=2))


if __name__=='__main__':
    main()
