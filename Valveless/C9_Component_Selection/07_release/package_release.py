#!/usr/bin/env python3
"""Package reviewed C9 evidence without modifying prior engineering versions."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, re, subprocess, zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'07_release'
REPO = ROOT.parents[1]

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()

def read(p): return json.loads((ROOT/p).read_text())
def write(p,v): (ROOT/p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')

now=datetime.now(timezone.utc).isoformat()
ind=read('06_independent/verification.json')
assert ind['numerical_and_raw_ledger_audits_pass']
assert ind['original_B20_constant_model_gate']=='FAIL'
assert ind['original_B20_interpolation_model_gate']=='FAIL'
assert ind['original_arbitrary_0p15_to1p5_envelope_gate']=='FAIL'
assert not ind['hot_or_complete_physical_assembly_release']
coupled=read('04_system_simulation/results_r0/verification.json')
assert not coupled['all_required_pass'] and not coupled['checks']['S03_catalog_holdout']
assert all(v for k,v in coupled['checks'].items() if k!='S03_catalog_holdout')
assert read('04_system_simulation/hose_supplement_r0/summary.json')['all_checks_pass']
assert read('03_supply_limits/results/targeted_r0/checks.json')['status']=='PASS'
pdf=read('07_release/pdf_verification.json')
assert pdf['text_checks_pass'] and pdf['generated_bullet_glyph_in_subset']
assert pdf['external_PDF_links']==5
assert sha(ROOT/'REPORT_KO.md')==pdf['source_sha256']
assert sha(OUT/'C9_Component_Selection_KO.pdf')==pdf['pdf_sha256']
sel=read('05_selection/selection_decision.json')
assert 'PENDING' not in sel['independent_review_status']

baseline=[]
for rel,expected in read('00_basis/baseline.json')['source_files'].items():
    actual=sha(REPO/rel)
    baseline.append({'path':rel,'expected_sha256':expected,'actual_sha256':actual,'unchanged':actual==expected})
assert all(x['unchanged'] for x in baseline)
assert subprocess.run(['git','diff','--quiet'],cwd=REPO).returncode==0
assert subprocess.run(['git','diff','--cached','--quiet'],cwd=REPO).returncode==0

jobs=[json.loads(p.read_text()) for p in sorted((OUT/'jobs').glob('*/receipt.json'))]
runtime={'jobs':len(jobs),'recorded_wall_s_sum':sum(x['elapsed_wall_s'] for x in jobs),
         'wall_sum_includes_conservative_upper_bound_for_transport_gap':True,
         'resource_monitoring_gaps':[x['job'] for x in jobs if x.get('resource_monitoring_gap')],
         'failed_jobs_preserved':[x['job'] for x in jobs if x['status']!='RUN_COMPLETED'],
         'largest_observed_child_peak_RSS_KiB':max(x.get('child_peak_RSS_KiB') or 0 for x in jobs),
         'unknown_peak_job_not_bounded_by_that_observed_maximum':True,
         'hardware_ignition_or_engine_tests':False,
         'receipts':[{'path':str(p.relative_to(ROOT)),'sha256':sha(p)} for p in sorted((OUT/'jobs').glob('*/receipt.json'))]}
write('07_release/RUNTIME_SUMMARY.json',runtime)
status={'release':'C9-2026-10-30-r1','created_utc':now,
        'selection':'CONDITIONAL_COLD_CHARACTERIZATION_CANDIDATES',
        'fuel':'Composition-verified propane-family vapor supply; actual lot composition missing',
        'regulator_candidate':'GOK M50-V 01 542 16',
        'replaceable_restrictor_candidates':[
            {'sku':'B-28-SS','bore_mm':0.7112},
            {'sku':'B-39-SS','bore_mm':0.9906},
            {'sku':'B-55-SS','bore_mm':1.397}],
        'single_actual_engine_operating_pressure_Pa':None,
        'actual_engine_optimum_identified':False,
        'hot_injector_and_complete_assembly_released':False,
        'complete_budget_KRW':None,
        'budget_target_KRW':500000,
        'engine_mass_used_as_objective':False,
        'all_physics_or_hardware_gates_pass':False,
        'gates':[
            {'id':'selected_air_curve_model','execution_status':'RUN_COMPLETED','numerical_verdict':'PASS','scope':'Selected3 own manufacturer generic air curves, held-out errors<=5%; not actual propane calibration','experimental_status':'NO_SAME_ENGINE_TEST'},
            {'id':'B20_air_curve_models','execution_status':'RUN_COMPLETED','numerical_verdict':'FAIL','scope':'Constant and interpolation gates retained','experimental_status':'NO_SAME_ENGINE_TEST'},
            {'id':'original_0p15_to1p5_g_s_envelope','execution_status':'RUN_COMPLETED','numerical_verdict':'FAIL','scope':'Arbitrary diagnostic envelope, not actual engine demand','experimental_status':'NOT_APPLICABLE'},
            {'id':'sampled_partial_union_minimum_set','execution_status':'RUN_COMPLETED','numerical_verdict':'PASS','scope':'3SKU minimum for72explicit scenarios per admitted SKU; not continuous-uncertainty or fixed-setting guarantee','experimental_status':'NO_SAME_ENGINE_TEST'},
            {'id':'tank_line_nozzle_numerical_and_independent','execution_status':'RUN_COMPLETED','numerical_verdict':'PASS','scope':'Specified cold/lumped/quasi-static equations, raw ledgers and alternative algorithms; shared HEOS','experimental_status':'NO_SAME_ENGINE_TEST'},
            {'id':'targeted_B55_600s_headroom','execution_status':'RUN_COMPLETED','numerical_verdict':'PASS','scope':'1.2g/s,12L,f.5,20C,UA5,Cwall4800,droop0,inletloss0,tip20C; not actual closed thermal delivery','experimental_status':'NO_SAME_ENGINE_TEST'},
            {'id':'targeted_B47_600s_headroom','execution_status':'RUN_COMPLETED','numerical_verdict':'FAIL','scope':'Same assumptions; pressure threshold crossed393.09465s','experimental_status':'NO_SAME_ENGINE_TEST'},
            {'id':'actual_hot_injector_assembly_supply_and_budget','execution_status':'MISSING_INPUT','numerical_verdict':'INSUFFICIENT','scope':'FuelCd,demand,pressuretrace,pddefinition,droop,heat,ratings,interfaces,landedtotal unclosed','experimental_status':'NOT_RUN'},
            {'id':'reactive_engine_CFD_and_physical_tests','execution_status':'NOT_RUN','numerical_verdict':'NOT_APPLICABLE','scope':'ThisC9 campaign is component/supply screening','experimental_status':'NOT_RUN'}],
        'review_note':'Final reviewer covers explicitly recorded content hashes; packaging integrity is a separate check, not engine validation.',
        'baseline_unchanged':baseline,
        'original_model_failures_preserved':True,
        'prior_C7_C8_and_ThreeJS_changed':False,
        'external_purchase_message_push_or_autonomous_service':False,
        'pdf':{'path':'07_release/C9_Component_Selection_KO.pdf','sha256':pdf['pdf_sha256'],'pages':pdf['pages']}}
write('07_release/RELEASE_STATUS.json',status)

report_paths=['README_KO.md','REPORT_KO.md','07_release/REPRODUCE_KO.md']
report_paths += [str(p.relative_to(ROOT)) for p in ROOT.glob('0[1-6]_*/REPORT_KO.md')]
links=[]
planned_outputs={str((OUT/name).resolve()) for name in ['ARTIFACT_MANIFEST.json','DOWNLOAD_SHA256.txt','C9_Component_Selection_Full.zip','C9_Component_Selection_Summary.zip']}
for name in report_paths:
    p=ROOT/name
    for target in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)',p.read_text()):
        target=target.strip().split('#')[0]
        if not target or re.match(r'^[a-zA-Z]+://',target):continue
        resolved=(p.parent/target).resolve()
        links.append({'source':name,'target':target,'resolved':str(resolved),'exists_before_packaging':resolved.exists(),'generated_by_this_script':str(resolved) in planned_outputs})
assert all(x['exists_before_packaging'] or x['generated_by_this_script'] for x in links),[x for x in links if not x['exists_before_packaging'] and not x['generated_by_this_script']]
write('07_release/prepackage_integrity.json',{'created_utc':now,'baseline':baseline,'tracked_diff_empty':True,'links':links,'pdf_matches_report':True,'expected_failures_preserved':True,'existing_links_and_declared_output_targets_pass':True})

generated={'ARTIFACT_MANIFEST.json','LIGHT_MANIFEST.json','DOWNLOAD_SHA256.txt','package_receipt.json','final_integrity.json'}
def include(p):
    rel=p.relative_to(ROOT)
    return p.is_file() and '__pycache__' not in rel.parts and p.suffix not in {'.pyc','.zip'} and p.name!='.serial.lock' and not (rel.parent==Path('07_release') and p.name in generated)
files=sorted(p for p in ROOT.rglob('*') if include(p))
entries=[{'path':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':sha(p)} for p in files]
write('07_release/ARTIFACT_MANIFEST.json',{'version':status['release'],'created_utc':now,'scope':'Full C9 source/evidence; excludes archives,self-referential receipts,cache,lock; does not duplicate C7/C8 or environment','files':entries})
full=OUT/'C9_Component_Selection_Full.zip'
with zipfile.ZipFile(full,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in files+[OUT/'ARTIFACT_MANIFEST.json']:z.write(p,Path('C9_Component_Selection')/p.relative_to(ROOT))

light_paths=['README_KO.md','REPORT_KO.md','05_selection/REPORT_KO.md','05_selection/kit_bom.csv','05_selection/kit_bom.json','05_selection/selection_decision.json','05_selection/architecture_KO.png','05_selection/architecture_KO.svg','06_independent/REPORT_KO.md','06_independent/verification.json','07_release/C9_Component_Selection_KO.pdf','07_release/RELEASE_STATUS.json','07_release/REPRODUCE_KO.md','07_release/fresh_review/README_KO.md']
light_entries=[{'path':x,'bytes':(ROOT/x).stat().st_size,'sha256':sha(ROOT/x)} for x in light_paths]
write('07_release/LIGHT_MANIFEST.json',{'scope':'Readable summary only; does not contain full raw data or permit standalone numerical reproduction. Use Full archive for source/evidence.','files':light_entries})
light=OUT/'C9_Component_Selection_Summary.zip'
with zipfile.ZipFile(light,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for x in light_paths+['07_release/LIGHT_MANIFEST.json']:z.write(ROOT/x,Path('C9_Component_Selection')/x)

archives=[]
for p in [full,light]:
    with zipfile.ZipFile(p) as z:
        assert z.testzip() is None
        count=len(z.infolist())
    archives.append({'path':p.name,'bytes':p.stat().st_size,'sha256':sha(p),'zip_entries':count,'CRC_check_pass':True})
write('07_release/package_receipt.json',{'created_utc':datetime.now(timezone.utc).isoformat(),'archives':archives,'full_manifest_sha256':sha(OUT/'ARTIFACT_MANIFEST.json'),'all_packaged_source_hashes_match':all(sha(ROOT/e['path'])==e['sha256'] for e in entries),'raw_C9_uncompressed_bytes':sum(e['bytes'] for e in entries)})
(OUT/'DOWNLOAD_SHA256.txt').write_text('\n'.join(x['sha256']+'  '+x['path'] for x in archives)+'\n'+pdf['pdf_sha256']+'  C9_Component_Selection_KO.pdf\n')
reviewed=read('07_release/fresh_review/reviewed_files_manifest.json')['files']
reviewed_matches=all(sha(ROOT/e['path'])==e['sha256'] for e in reviewed)
all_links_exist=all(Path(x['resolved']).exists() for x in links)
assert reviewed_matches and all_links_exist
write('07_release/final_integrity.json',{'checked_utc':datetime.now(timezone.utc).isoformat(),'packaged_source_files':len(entries),'packaged_source_hashes_match':all(sha(ROOT/e['path'])==e['sha256'] for e in entries),'fresh_reviewed_file_count':len(reviewed),'fresh_reviewed_hashes_match':reviewed_matches,'all_report_links_exist_after_packaging':all_links_exist,'baseline5_unchanged':all(x['unchanged'] for x in baseline),'archives':archives,'original_FAILs_preserved':True,'complete_engine_or_budget_approval':False,'pass':True})
print(json.dumps({'archives':archives,'source_files':len(entries),'runtime':runtime['recorded_wall_s_sum'],'pass':True},ensure_ascii=False))
