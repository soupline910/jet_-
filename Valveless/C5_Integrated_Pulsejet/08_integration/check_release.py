#!/usr/bin/env python3
"""Verify current release versions and navigation, retaining scientific failures."""
import hashlib,json,re
from pathlib import Path
from urllib.parse import unquote
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads((ROOT/p).read_text())
frozen=sha(ROOT/'shared/parameters.json');checks={};details={}
checks['shared_digest']=frozen==(ROOT/'shared/parameters.sha256').read_text().split()[0]
a=read('02_system/results/results.json');checks['acoustic_input']=a['input_sha256']==frozen
checks['acoustic_code']=a['solver_sha256']==sha(ROOT/'02_system/acoustic_network.py')
checks['all_acoustic_case_inputs']=all(c['input_sha256']==frozen for c in a['cases'])
d=read('05_combustion_thermal/results/run_manifest.json')
checks['thermal_input']=d['parameters_sha256']==frozen
checks['thermal_code']=d['producer_code_sha256']==sha(ROOT/'05_combustion_thermal/combustion_thermal_model.py')
g=read('06_geometry/FINAL_GEOMETRY_VERIFICATION.json');checks['geometry_input']=g['parameters_sha256']==frozen
models=read('06_geometry/manifest.json')['models']
checks['saved_model_hashes']=all(sha(ROOT/'06_geometry'/m[k])==m[k+'_sha256'] for m in models for k in ['blend','glb'])
v=read('08_integration/version.json');checks['version_input']=v['shared_sha256']==frozen
checks['current_python_code_hashes']=all((ROOT/q).exists() and sha(ROOT/q)==h for q,h in v['primary_python_code_sha256'].items())
f=read('07_verification/gate_results.json');checks['independent_input']=f.get('shared_sha256',f.get('parameters_sha256'))==frozen
checks['independent_review_final']=f.get('phase')=='FINAL'
checks['report_scientific_gates_current']=v['scientific_acceptance']==f['gates'] and read('08_integration/gate_results.json')['gates']==f['gates']
checks['report_data_sources_current']=all(sha(ROOT/name)==h for name,h in v['report_inputs_sha256'].items())
checks['PDF_artifact_QA']=read('08_integration/pdf_check/result.json')['status']=='PASS'
render=read('08_integration/report_render_manifest.json')
checks['report_MD_HTML_PDF_same_generation']=all(sha(ROOT/name)==h for name,h in render['source_and_output_sha256'].items()) and render['shared_sha256']==frozen
checks['browser_artifact_QA']=read('08_integration/viewer_check/result.json')['status']=='PASS'
checks['numerical_reproduction_execution']=read('08_integration/reproduction_check/reproduction_summary.json')['execution_status']=='PASS'
checks['preexisting_content']=read('00_audit/final_preservation_audit.json')['status']=='PASS'
checks['eight_CFD_scope_four_this_engine']=len(list((ROOT/'03_gas_exchange/cfd/cases').glob('*/exitcode')))==4
cfd=[]
for q in sorted((ROOT/'03_gas_exchange/cfd/cases').glob('*/case_manifest.json')):
    m=json.loads(q.read_text());h=m.get('parameters_sha256',m.get('parameter_sha256',m.get('shared_source',{}).get('sha256')))
    cfd.append(dict(path=str(q.relative_to(ROOT)),parameters_sha256=h))
checks['CFD_input_hashes']=len(cfd)==4 and all(x['parameters_sha256']==frozen for x in cfd)
details['CFD_manifests']=cfd
comparison=read('02_system/cold_cfd_comparison/comparison_results.json')
checks['matched_comparison_all_four']=comparison['complete_case_count']==4
checks['matched_comparison_current_inputs']=comparison['parameters_sha256']==frozen and comparison['A_results_sha256']==sha(ROOT/'02_system/results/results.json') and comparison['comparison_code_sha256']==sha(ROOT/'02_system/compare_cold_cfd.py')
checks['matched_comparison_current_CFD_files']=all(sha(ROOT/'03_gas_exchange/cfd/cases'/case/{'manifest':'case_manifest.json','results':'results.json','history':'history.csv'}[kind])==h for case,values in comparison['CFD_input_hashes'].items() for kind,h in values.items())
component={}
for name in ['05_combustion_thermal/artifact_manifest.json','07_verification/verification_manifest.json']:
    q=ROOT/name
    if not q.exists():checks['component:'+name]=False;continue
    m=json.loads(q.read_text());bad=[]
    entries=m.get('files',{})
    base=q.parent
    if name.startswith('07_verification/'):
        entries={**m['consumed_inputs_and_producer_outputs'],**m['verification_files']}
        base=ROOT.parents[1]
    for rel,h in entries.items():
        if isinstance(h,dict):h=h.get('sha256')
        fpath=base/rel
        if not fpath.is_file() or sha(fpath)!=h:bad.append(rel)
    checks['component:'+name]=not bad
    component[name]=dict(files=len(entries),mismatches=bad)
manifest=ROOT/'06_geometry/ARTIFACTS.sha256';bad=[]
for line in manifest.read_text().splitlines():
    h,rel=line.split('  ',1);q=manifest.parent/rel
    if not q.is_file() or sha(q)!=h:bad.append(rel)
checks['geometry_component_manifest']=not bad;component['06_geometry/ARTIFACTS.sha256']=dict(mismatches=bad)
broken=[]
docs=[ROOT/'README.md',ROOT/'README_KO.md',ROOT/'DESIGN_REVIEW_KO.md']+list((ROOT/'01_requirements').glob('*.md'))+list((ROOT/'08_integration').glob('*.md'))
for doc in docs:
    for target in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)',doc.read_text()):
        target=target.split('#',1)[0].strip('<>')
        if not target or target.startswith(('http:','https:','mailto:')):continue
        path=(doc.parent/unquote(target)).resolve()
        if not path.exists():broken.append(dict(document=str(doc.relative_to(ROOT)),target=target))
checks['authored_navigation_links_exist']=not broken
result=dict(status='PASS' if all(checks.values()) else 'FAIL',shared_sha256=frozen,checks=checks,
    details=details,component_manifest_checks=component,broken_links=broken,scientific_gates=f.get('gates'),
    scope='Version/hash/navigation/reproduction/artifact consistency; scientific FAIL/INSUFFICIENT remain separate and unchanged')
(ROOT/'08_integration/release_consistency.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(dict(status=result['status'],failed_checks=[k for k,v in checks.items() if not v],broken_links=broken),ensure_ascii=False))
raise SystemExit(result['status']!='PASS')
