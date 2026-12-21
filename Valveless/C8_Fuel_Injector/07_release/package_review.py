#!/usr/bin/env python3
"""Hash and package the immutable C8 records; keep originals and failed attempts."""
from pathlib import Path
import datetime,hashlib,json,zipfile,subprocess
ROOT=Path(__file__).resolve().parents[1];REPO=ROOT.parents[1];OUT=ROOT/'07_release'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads((ROOT/p).read_text())
assert read('03_thermochemistry/results/campaign_r1/run_receipt.json')['numerical_and_sensitivity_gate_pass']
assert read('04_feed_dynamics/results_r1/run_manifest.json')['required_numerical_gates_pass']
iv=read('06_independent/verification.json');assert iv['all_four_audit_receipts_pass']
for e in iv['evidence']:assert sha(ROOT/'06_independent'/e['path'])==e['sha256']
base=read('00_basis/baseline.json')
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()==base['head']
for p,h in base['source_files'].items():assert sha(REPO/p)==h
assert subprocess.check_output(['git','diff','--name-only'],cwd=REPO,text=True).strip()==''
assert read('07_release/pdf_verification.json')['source_sha256']==sha(ROOT/'REPORT_KO.md')
assert read('07_release/pdf_verification.json')['pdf_sha256']==sha(OUT/'C8_Fuel_Injector_Selection_KO.pdf')
fresh=read('07_release/fresh_review/review.json')
assert fresh['blocking_findings']==0 and fresh['checks_all_pass']
skip={'ARTIFACT_MANIFEST.json','LIGHT_MANIFEST.json','DOWNLOAD_SHA256.txt','package_receipt.json','final_integrity.json'}
files=[p for p in sorted(ROOT.rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ['.zip','.pyc'] and p.name not in skip and p.name!='.serial.lock']
entries=[{'path':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':sha(p)} for p in files]
raw=lambda e:'/raw_quasi/' in e['path'] or '/raw_plenum/' in e['path'] or e['path'].endswith('actuator_square_wave_history.csv.gz')
variants=[('C8_Fuel_Injector_Review_Package.zip','ARTIFACT_MANIFEST.json',entries),('C8_Fuel_Injector_Light_Review.zip','LIGHT_MANIFEST.json',[e for e in entries if not raw(e)])]
receipts=[]
for zname,mname,es in variants:
 manifest={'schema':'C8_file_manifest_v1','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'revision':'C8-VL-FUEL-R1','files':es,'total_payload_bytes':sum(e['bytes'] for e in es),'omissions':'Other archive/receipt self references, Python caches, external C1-C7 references; light archive also omits raw time-history gzip.'}
 mpath=OUT/mname;mpath.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
 target=OUT/zname;prefix='rocket-planer/Valveless/C8_Fuel_Injector/'
 with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for e in es:
   p=ROOT/e['path'];assert sha(p)==e['sha256'],'Concurrent change '+e['path']
   z.write(p,prefix+e['path'])
  z.write(mpath,prefix+'07_release/'+mname)
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  for e in es:
   assert hashlib.sha256(z.read(prefix+e['path'])).hexdigest()==e['sha256']
   assert sha(ROOT/e['path'])==e['sha256'],'Changed during archive '+e['path']
 receipts.append({'name':zname,'bytes':target.stat().st_size,'sha256':sha(target),'payload_files':len(es),'manifest':mname,'manifest_sha256':sha(mpath),'all_archived_bytes_and_current_files_match':True})
result={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'archives':receipts,'C7_baseline_four_hashes_unchanged':True,'tracked_diff_empty':True,'head':base['head']}
(OUT/'package_receipt.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
hashlines=[f"{r['sha256']}  {r['name']}" for r in receipts]+[f"{sha(OUT/'C8_Fuel_Injector_Selection_KO.pdf')}  C8_Fuel_Injector_Selection_KO.pdf"]
(OUT/'DOWNLOAD_SHA256.txt').write_text('\n'.join(hashlines)+'\n');print(json.dumps(result,ensure_ascii=False))
