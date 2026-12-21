"""Read preserved source text directly and audit catalogue transcription.

Does not call/import the source builder or the primary simulation. This audits
the saved text/tool evidence, not independently downloaded original HTML bytes.
"""
from __future__ import annotations
import argparse
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

from independent_math import digest, nozzle_mach, pressure_ratio_flux, signed_nozzle

BASE=Path(__file__).resolve().parents[1]
HERE=Path(__file__).resolve().parent


def section(text, heading):
    return text.split('## '+heading+'\n',1)[1].split('\n## ',1)[0]


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=HERE/'raw/catalog_source_audit.json')
    args=ap.parse_args()
    root=BASE/'01_injector_catalog'
    ledger=json.loads((root/'SOURCE_LEDGER.json').read_text())
    tables=json.loads((root/'air_curves.json').read_text())['catalog_records']
    hashes=[];checks=[];fits=[]
    for src in ledger['sources']:
        for filekey,hashkey in [('page_text','page_text_sha256'),
                                ('raw_tool_response','raw_tool_response_sha256')]:
            if filekey in src and src[filekey]:
                p=root/src[filekey]
                hashes.append({'source_id':src['source_id'],'file':str(p.relative_to(BASE)),
                               'expected':src[hashkey],'actual':digest(p),
                               'pass':digest(p)==src[hashkey]})
    # Air modelling uses an independently specified, dry ideal-air reference.
    # Exact comparison to primary R/gamma is a later separate audit, so this
    # reference fit is not a primary-vs-independent numerical error claim.
    Tstd=(70-32)*5/9+273.15; pstd=14.7*6894.757293168
    R=287.05; gamma=1.4
    for rec in tables:
        source=(root/rec['source_file']).read_text()
        raw_scfh=dict((float(p),float(q)) for p,q in re.findall(
            r'([\d.]+) psig:\s*([\d.]+)',
            section(source,'Air Flow at Pressure - Standard Cu. Ft. Per Hour (SCFH)')))
        raw_slpm=dict((float(p),float(q)) for p,q in re.findall(
            r'([\d.]+) psig \([\d.]+ kPag\):\s*([\d.]+)',
            section(source,'Air Flow at Pressure - Standard Liters Per Minute (SLPM)')))
        for row in rec['flow_points']:
            p=row['pressure_psig']
            checks.append({'sku':rec['sku'],'psig':p,
                'raw_scfh':raw_scfh.get(p),'stored_scfh':row['air_scfh'],
                'raw_slpm':raw_slpm.get(p),'stored_slpm':row['air_slpm'],
                'pass':raw_scfh.get(p)==row['air_scfh'] and raw_slpm.get(p)==row['air_slpm']})
        assert len(raw_scfh)==len(raw_slpm)==14
        selected=next(r for r in rec['flow_points'] if r['pressure_psig']==50)
        def m_air(scfh):return scfh*0.028316846592/3600*pstd/(R*Tstd)
        cda=m_air(selected['air_scfh'])/nozzle_mach(1,pstd+50*6894.757293168,Tstd,pstd,R,gamma)
        residuals=[]
        for row in rec['flow_points']:
            if row['pressure_psig']==50:continue
            actual=m_air(row['air_scfh'])
            pred=nozzle_mach(cda,pstd+row['pressure_psig']*6894.757293168,Tstd,pstd,R,gamma)
            residuals.append({'psig':row['pressure_psig'],'observed_kg_s':actual,
                              'predicted_kg_s':pred,'relative_error':(pred-actual)/actual})
        fits.append({'sku':rec['sku'],'independent_reference_R':R,
                     'independent_reference_gamma':gamma,'fit_psig':50,
                     'CdA_m2':cda,'Cd':cda/(math.pi*rec['bore_m']**2/4),
                     'holdouts':residuals,
                     'max_abs_holdout_relative_error':max(abs(r['relative_error']) for r in residuals),
                     'single_CdA_gate_pass':max(abs(r['relative_error']) for r in residuals)<=.10})
        # Independent direct straight-line evaluation at predeclared pressure
        # nodes. This checks the data/model, not another library interpolator.
        fitidx=[0,2,4,6,8,10,12,13]; holdidx=[1,3,5,7,9,11]
        knots=[]
        for idx in fitidx:
            row=rec['flow_points'][idx];p=pstd+row['pressure_psig']*6894.757293168
            knots.append((p,m_air(row['air_scfh'])/nozzle_mach(1,p,Tstd,pstd,R,gamma)))
        linear_holdout=[]
        for idx in holdidx:
            row=rec['flow_points'][idx];p=pstd+row['pressure_psig']*6894.757293168
            i=next(j for j in range(len(knots)-1) if knots[j][0]<=p<=knots[j+1][0])
            x0,y0=knots[i];x1,y1=knots[i+1]
            cda_i=((x1-p)*y0+(p-x0)*y1)/(x1-x0)
            pred=nozzle_mach(cda_i,p,Tstd,pstd,R,gamma)
            obs=m_air(row['air_scfh'])
            linear_holdout.append({'psig':row['pressure_psig'],'predicted_kg_s':pred,
                                   'observed_kg_s':obs,'relative_error':(pred-obs)/obs})
        err=max(abs(r['relative_error']) for r in linear_holdout)
        fits[-1].update({'linear_CdA_fit_indices':fitidx,'linear_CdA_holdout_indices':holdidx,
                        'linear_CdA_holdout':linear_holdout,'linear_CdA_max_error':err,
                        'linear_CdA_independent_5pct_gate_pass':err<=.05,
                        'linear_CdA_primary_10pct_gate_pass':err<=.10})
    limits=[]
    for g in [1.13,1.4,1.67]:
        rc=(2/(g+1))**(g/(g-1))
        for r in [.01,rc*(1-1e-9),rc,rc*(1+1e-9),.9,.999999]:
            q=nozzle_mach(1e-6,400000,300,400000*r,200,g)
            ref=pressure_ratio_flux(1e-6,400000,300,400000*r,200,g)
            limits.append({'gamma':g,'pressure_ratio':r,'mass_Mach':q,
                           'mass_pressure_ratio':ref,'relative_difference':abs(q-ref)/max(q,ref)})
    left={'T_K':300,'R_J_kgK':188.6,'gamma':1.13}
    right={'T_K':600,'R_J_kgK':287.05,'gamma':1.4}
    directions=[{'p_left':pl,'p_right':pr,
                 'signed_kg_s':signed_nozzle(1e-6,pl,pr,left,right)}
                for pl,pr in [(2e5,1e5),(1e5,1e5),(1e5,2e5)]]
    result={'schema':'c9-independent-catalog-source-audit-v1',
            'created_utc':datetime.now(timezone.utc).isoformat(),
            'source_scope':'saved manufacturer text and tool response; no new original HTML retrieval',
            'inputs':{str((root/'SOURCE_LEDGER.json').relative_to(BASE)):digest(root/'SOURCE_LEDGER.json'),
                      str((root/'air_curves.json').relative_to(BASE)):digest(root/'air_curves.json'),
                      'independent_math.py':digest(HERE/'independent_math.py'),
                      'audit_catalog_sources.py':digest(Path(__file__))},
            'hash_checks':hashes,'raw_air_table_checks':checks,
            'independent_reference_singlefit':fits,'nozzle_limit_checks':limits,
            'signed_donor_examples':directions,
            'source_transcription_pass':all(x['pass'] for x in checks+hashes),
            'mach_formula_pass':max(x['relative_difference'] for x in limits)<=1e-7,
            'interpretation':'Single-Cd failures are reported as failures for that formulation. The later empirical per-SKU interpolant is a different model and needs its own frozen holdout criterion. No engine demand, propane coefficient, hot rating or actual 600 s supply is inferred.'}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'out':str(args.out),'transcription_pass':result['source_transcription_pass'],
                      'mach_formula_pass':result['mach_formula_pass'],
                      'single_fit':[{k:x[k] for k in ['sku','Cd','max_abs_holdout_relative_error','single_CdA_gate_pass','linear_CdA_max_error','linear_CdA_independent_5pct_gate_pass']} for x in fits]}))


if __name__=='__main__':main()
