#!/usr/bin/env python3
"""Freeze owned evidence status and hashes after bounded C6 geometry work."""
import json
from pathlib import Path
from independent_glb import sha

ROOT=Path(__file__).resolve().parents[3]
JOBNAMES=['C6_GEOMETRY_FRESH','C6_LEGACY_DOUBLE_UNIT_READBACK','C6_TURBO_FLUID_ALL_BVH','C6_PULSE_REGION_SAMPLING',
          'C6_STRUCT_THERMAL_COUPONS','C6_STRUCT_THERMAL_LOADER_FIX','C6_STRUCT_THERMAL_SYNTAX_FIX']


def main():
    for engine in ['Turbojet','Valveless','Valved']:
        base=ROOT/engine/'C6_Verification/geometry';inv=json.loads((base/'model_inventory.json').read_text());ready=json.loads((base/'mesh_readiness.json').read_text())
        jobs=[]
        for name in JOBNAMES:
            p=ROOT/'Shared/C6_Verification/resource_pilot/jobs'/(name+'.json')
            if not p.exists():continue
            d=json.loads(p.read_text());jobs.append({'run_id':name,'manifest':str(p.relative_to(ROOT)),'sha256':sha(p),
                'execution':d['execution'],'command':d['command'],'deadline_s':d['deadline_s'],'wall_s':d['wall_s'],
                'sampled_process_group_peak_RSS_bytes':d['process_group_peak_rss_sampled_bytes'],'output_growth_bytes':d['output_growth_bytes'],
                'note':'Process RSS is scoped diagnostic; root admission/live limit is total cgroup usage. Shared job wall count once, not per engine.'})
        def node(name,dependencies,execution,numerical,applicability,evidence,command,gate,reason=None):
            return {'run_id':engine+'_C6_GEOMETRY_'+name,'dependencies':dependencies,
                'input_hashes':{'parameters':inv['parameters_sha256'],'model_inventory':sha(base/'model_inventory.json')},
                'command':command,'expected_outputs':evidence,'resource_deadline':'Root supervised heavy queue; see execution_job_manifests; lightweight parsers serial',
                'numerical_gate':gate,'model_validity_gate':'No source-role inference from visibility; no proxy/original promotion; no manifold-only physical PASS',
                'execution':execution,'numerical':numerical,'model_applicability':applicability,'experimental_validation':'NOT_AVAILABLE',
                'evidence_paths':evidence,'terminal_reason':reason or 'Completed stated bounded scope; see coverage and limitations'}
        nodes=[node('IDENTITY',[],'COMPLETED','PASS','APPLICABLE',['model_inventory.json','source_ledger.json','evidence_integrity.json'],
                    'python Turbojet/C6_Verification/geometry/prepare_geometry_audit.py','Frozen baseline source SHA and actual candidate membership'),
            node('FRESH_WORLD_TRIANGLES',['IDENTITY'],'COMPLETED','PASS','APPLICABLE',['fresh_blend/','evidence_integrity.json'],
                    'Root-admitted run_fresh_blender.py; initial27 + correctedlegacy3 + fullpairTurbo2','Original BLEND byte preservation and explicit units/roles'),
            node('GLB_REPRESENTATION',['FRESH_WORLD_TRIANGLES'],'COMPLETED','PASS','APPLICABLE',['independent_glb/','geometry_summary.json','qoi_contracts.json'],
                    'python Turbojet/C6_Verification/geometry/analyze_geometry.py','Candidate complete triangle bijection; coordinate/bbox1e-7m; area/volume relative1e-5',
                    'All360 candidate objects pass; retained-original C3 inner-liner triangle identity remains NOT_ASSESSED, not counted as candidate PASS'),
            node('HEALTH_AND_SECTIONS',['FRESH_WORLD_TRIANGLES'],'COMPLETED','INSUFFICIENT' if engine=='Turbojet' else 'PASS','CONDITIONAL',
                    ['intersection_classification.json','actual_section_checks.json','feature_gap_checks.json'],
                    'classify_bvh_candidates.py + section_checks.py + feature_gap_checks.py','Scoped readback counts and classified contacts; no global engineering-solid PASS'),
            node('FLUID_DOMAIN_AUDIT',['HEALTH_AND_SECTIONS'],'COMPLETED','INSUFFICIENT','CONDITIONAL',
                    ['boundary_model_correspondence.json','region_sampling_summary.json','mesh_readiness.json']+(['stop_overlap_exact.json'] if engine=='Valved' else []),
                    'Root-admitted Blender BVH normal-offset sampling of all Pulse parts; source-aligned stop intersection audit',
                    'Complete supplied-domain audit coverage reported separately from unfinished exact global partition and target meshing'),
            node('ACTUAL_VOLUME_MESH',['FLUID_DOMAIN_AUDIT'],'TOOL_BLOCKED','NOT_ASSESSED','UNDETERMINED',['mesh_readiness.json'],
                    'NOT EXECUTED actual-CAD mesh/checkMesh/deck startup','Actual domain quality and source-face partition before target solver',
                    'Production-tool/geometry-to-mesh pipeline and prerequisite verification are unready. Supplied CAD is present; no actual target-mesh resource admission denial or exhausted resource cap is claimed.'),
            node('MATERIAL_LOAD_SUPPORT_AUDIT',['IDENTITY'],'COMPLETED','NOT_ASSESSED','CONDITIONAL',['structure/material_support_load_ledger.json'],
                    'Read actual geometry/model/material/support/contact/load source ledgers','Separate literature reference/scenario from actual material/load qualification'),
            node('ACTUAL_ENGINE_FE',['MATERIAL_LOAD_SUPPORT_AUDIT'],'MISSING_INPUT','NOT_ASSESSED','UNDETERMINED',['structure/material_support_load_ledger.json'],
                    'NOT EXECUTED actual hardware FE','Actual material/support/contact/metal-temperature/stress-free/pressure inputs required',
                    'Specific hardware materials, load/temperature histories, weld/contact/support and stress-free inputs are absent; synthetic coupons do not fill these gaps.')]
        if engine=='Turbojet':nodes.append(node('SYNTHETIC_THERMAL_VERIFY',['MATERIAL_LOAD_SUPPORT_AUDIT'],'COMPLETED','PASS','APPLICABLE',
            ['structure/REPORT_KO.md','structure/coupon_attempts/syntax_nset_wrap/independent_coupon_results.json','structure/input_syntax_correction.json'],
            'Root-admitted6 CalculiX2.20 C3D8 coupons; check_thermal_coupons.py --attempt syntax_nset_wrap',
            'Frozen analytic T/flux/free-u/stress gates include .dat print rounding; no GCI or actual-engine claim'))
        mesh_node=next(n for n in nodes if n['run_id'].endswith('_ACTUAL_VOLUME_MESH'))
        mesh_node['prerequisite_verification_missing']=ready['actual_3D_CFD_mesh']['prerequisite_verification_missing']
        mesh_node['resource_admission_denied']=False
        manifest={'schema':'C6_geometry_bounded_completion_v1','engine':engine,'baseline_commit':inv['baseline_commit'],
            'execution':'COMPLETED','numerical':'INSUFFICIENT','model_applicability':'CONDITIONAL','experimental_validation':'NOT_AVAILABLE',
            'scope':'Completed assigned bounded geometry/model/material audit and exact stated cheap/native verification. Unfinished actual mesh/partition/FE branches are not completed physics.',
            'owned_paths':[engine+'/C6_Verification/geometry/'],'source_preservation':'All original C1-C5/P5, ThreeJS and archive files left unchanged; no stage/commit/push',
            'nodes':nodes,'execution_job_manifests':jobs,'status_definitions':'Shared/C6_Verification/input/EXECUTION_PROMPT_KO.txt clause36',
            'historical_gates':'Read source C5/P5 gate JSON without edits; not replaced by new representation or arithmetic gates',
            'review_status':'Separate V&V and requested Astra-high final review owned by root; this author does not self-assert independent-agent review',
            'artifact_hash_file':'ARTIFACTS.sha256'}
        (base/'geometry_completion_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
        files=sorted(p for p in base.rglob('*') if p.is_file() and p.name!='ARTIFACTS.sha256' and '__pycache__' not in p.parts)
        (base/'ARTIFACTS.sha256').write_text(''.join(sha(p)+'  '+str(p.relative_to(ROOT))+'\n' for p in files))
        print(engine,'nodes',len(nodes),'artifacts',len(files))


if __name__=='__main__':main()
