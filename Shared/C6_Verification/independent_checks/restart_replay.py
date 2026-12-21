#!/usr/bin/env python3
"""Independent continuous/restarted raw-field comparison under frozen gates."""
from datetime import datetime,timezone
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import raw_field_replay as reader
import source_h_storage as hreader

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
OUT=REPO/'Valveless/C6_Verification/independent_checks'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    assert sha(HERE/'RESTART_CONTRACT.json')==(HERE/'RESTART_CONTRACT.sha256').read_text().split()[0]
    continuous=REPO/'Valveless/C6_Verification/cases/tube_simplewave_n100'
    restarted=continuous.with_name('tube_simplewave_n100_restart')
    checkpoint=REPO/'Valveless/C6_Verification/checkpoints/tube_restart_0p0002'
    record=hreader.Recorder(OUT/'restart_consumed_files.csv')
    m=reader.mesh(continuous,record);mr=reader.mesh(restarted,record)
    V=m['V']*2*math.pi/math.sin(math.radians(5))
    mesh_equal={name:sha(continuous/'constant/polyMesh'/name)==sha(restarted/'constant/polyMesh'/name) for name in ['points','faces','owner','neighbour','boundary']}
    rho0=101325/(287.05*293.15);c0=math.sqrt(1.4*287.05*293.15)
    area=float(np.sum(np.linalg.norm(m['Sf'][m['patches']['inlet']['startFace']:m['patches']['inlet']['startFace']+m['patches']['inlet']['nFaces']],axis=1)))
    scales={'p':1.,'T':293.15*.4/(1.4*101325),'U':1/(rho0*c0),'rho':1/c0**2,'phi':area/c0}
    floors={'p':1e-9,'T':1e-9,'U':1e-12,'rho':1e-12,'phi':1e-15}
    comparisons={}
    for name in ['p','T','U','rho','phi']:
        n=m['ninternal'] if name=='phi' else m['ncell']
        a,ab=reader.field(continuous/'0.0004'/name,n,m['patches'],name,record)
        b,bb=reader.field(restarted/'0.0004'/name,n,mr['patches'],name,record)
        tolerance=max(1e-6*scales[name],floors[name]);error=float(np.max(abs(a-b)))
        item={'maximum_absolute_difference':error,'nonzero_scale':scales[name],'normalized_max_difference':error/scales[name],
              'allowed_absolute_difference':tolerance,'status':'PASS' if error<=tolerance else 'FAIL'}
        if name=='phi':
            boundaries={}
            for patch in ['inlet','outlet']:
                if ab.get(patch)is None or bb.get(patch)is None:
                    boundaries[patch]={'status':'INSUFFICIENT','reason':'No explicit cyclic phi values; not reconstructed from owners'}
                else:
                    diff=float(np.max(abs(ab[patch]-bb[patch])))
                    boundaries[patch]={'maximum_absolute_difference':diff,'allowed_absolute_difference':tolerance,'status':'PASS' if diff<=tolerance else 'FAIL'}
            item['boundary']=boundaries
        comparisons[name]=item
    initial=json.loads((OUT/'tube_simplewave_n100_native_replay.json').read_text())
    A0=initial['A0_J']
    ghc=hreader.storage(continuous,'0.0004',m,V,1004.675,record)
    ghr=hreader.storage(restarted,'0.0004',mr,V,1004.675,record)
    gdifference=abs(ghc['G_h_J']-ghr['G_h_J'])/A0
    checkpoint_meta=json.loads(record.read(checkpoint/'checkpoint_manifest.json'))
    checkpoint_hash_checks=[]
    for item in checkpoint_meta['state_files']:
        path=checkpoint/item['path']
        checkpoint_hash_checks.append({'path':item['path'],'status':'PASS' if path.is_file() and path.stat().st_size==item['bytes'] and sha(path)==item['sha256'] else 'FAIL'})
    latest=checkpoint/'0.0002'
    old_files={name:(latest/name).is_file() for name in ['p_0','rho_0','U_0','phi_0','T_0','h_0','e_0']}
    old_comparisons={}
    for name in ['p','rho','U','phi']:
        n=m['ninternal'] if name=='phi' else m['ncell']
        a,_=reader.field(latest/(name+'_0'),n,m['patches'],name,record)
        b,_=reader.field(checkpoint/'0.000198'/name,n,m['patches'],name,record)
        old_comparisons[name]={'max_difference_vs_previous_saved_snapshot':float(np.max(abs(a-b)))}
    jobs=[]
    for run in ['C6_TUBE_RESTART_SEGMENT1','C6_TUBE_RESTART_SEGMENT2']:
        path=REPO/'Shared/C6_Verification/resource_pilot/jobs'/(run+'.json')
        d=json.loads(record.read(path));log=REPO/d['log'];text=record.read(log).decode()
        jobs.append({'run_id':run,'execution':d['execution'],'completed_markers':text.count('ExecutionTime ='),'last_log_time':d['last_logged_time'],'record_sha256':sha(path),'log_sha256':sha(log)})
    failed=any(x['status']=='FAIL' for x in comparisons.values()) or any(x['status']=='FAIL' for x in comparisons['phi']['boundary'].values())
    energy_gate='PASS' if gdifference<=.01 else 'FAIL'
    record.close()
    result={'schema':'C6-independent-restart-replay-v1','utc':datetime.now(timezone.utc).isoformat(),
            'four_statuses':{'execution':'COMPLETED','numerical':'FAIL' if failed or energy_gate=='FAIL' else 'INSUFFICIENT','model_applicability':'APPLICABLE','experimental_validation':'NOT_APPLICABLE'},
            'field_comparisons':comparisons,'mesh_byte_comparisons':mesh_equal,'segment_log_evidence':jobs,
            'G_h_final_continuous_J':ghc['G_h_J'],'G_h_final_restarted_J':ghr['G_h_J'],'G_h_difference_over_A0':gdifference,'G_h_difference_gate':energy_gate,
            'checkpoint_hash_checks':checkpoint_hash_checks,'old_time_files_present':old_files,'old_time_comparison':old_comparisons,
            'checkpoint_manifest_sha256':sha(checkpoint/'checkpoint_manifest.json'),'phase2_manifest_sha256':sha(restarted/'restart_phase2_manifest.json'),
            'thermal_old_time_sufficiency':'INSUFFICIENT: h_0/T_0 absent; previous T snapshot exists but automatic reconstruction/use by native he time derivative is not demonstrated',
            'continuation_claim':'BLOCKED: declared field equivalence FAIL; no long-run, actual-engine or FSI restart claim',
            'cumulative_integrals':'Unique raw physical times retained; source h final-storage difference is checked separately. Full serialized nonlinear-stage integration state is not proven.',
            'contract_sha256':sha(HERE/'RESTART_CONTRACT.json'),'code_sha256':sha(Path(__file__))}
    (OUT/'restart_replay.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'four_statuses':result['four_statuses'],'fields':{k:v['maximum_absolute_difference']for k,v in comparisons.items()},'G_h_difference_over_A0':gdifference,'old_time_files_present':old_files}))

if __name__=='__main__':main()
