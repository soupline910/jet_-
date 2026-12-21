#!/usr/bin/env python3
"""Package C11 and the minimum saved numeric dependencies; verify every byte."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[1]
RELEASE=ROOT/'07_release'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

def main():
    status=json.loads((RELEASE/'RELEASE_STATUS.json').read_text())
    assert status['request_all_items_finalized'] is False
    assert status['fabrication_release'] is False
    assert status['actual_required_fuel_kg_s'] is None
    assert status['independent_review_status']=='PASS_LIMITED_NUMERICAL_SCOPE'
    review=json.loads((ROOT/'06_independent/review.json').read_text())
    assert review['numerical_verdict_adopted_reduced_models']=='PASS'
    assert review['fabrication_release'] is False
    assert all(f['state']=='CLOSED_VERIFIED_R1' for f in review['findings'])
    for doc in review['claims_review']['docs']:
        assert sha(ROOT/doc['path'])==doc['sha256'],doc['path']
    assert review['claims_review']['pending_changes'] in (None,'NONE',[])
    baseline=json.loads((ROOT/'00_basis/baseline.json').read_text())
    for item in baseline['files']:assert sha(REPO/item['path'])==item['sha256'],item['path']
    assert not subprocess.check_output(['git','diff','HEAD','--name-only'],cwd=REPO,text=True).strip()
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip()==baseline['HEAD']
    linkchecks=[]
    for path in ROOT.rglob('*.md'):
        if any(p in {'history','raw','extracted','evidence'} for p in path.relative_to(ROOT).parts):continue
        for target in re.findall(r'\]\(([^)]+)\)',path.read_text()):
            if target.startswith(('https:','http:','#','mailto:')):continue
            target=target.split('#')[0]
            if not target:continue
            q=(path.parent/target).resolve()
            assert q.exists(),f'{path}: {target}'
            linkchecks.append({'source':str(path.relative_to(ROOT)),'target':target,'exists':True})
    exclude={'ARTIFACT_MANIFEST.json','package_receipt.json','DOWNLOAD_SHA256.txt','final_integrity.json'}
    files=[p for p in ROOT.rglob('*') if p.is_file() and p.name not in exclude and p.suffix not in {'.zip','.pyc'} and '__pycache__' not in p.parts]
    dependencies=[REPO/x['path'] for x in baseline['files']]
    dependencies += [REPO/'Valveless/C10_Operating_Envelope'/p for p in [
        '01_engine_airflow/results/campaign_r0/geometry_segments.csv',
        '03_thermal_interface/inputs.json',
        '03_thermal_interface/results_campaign_r2/results.json']]
    files=sorted(set(files+dependencies))
    manifest={'release':status['release'],'created_utc':datetime.now(timezone.utc).isoformat(),
        'scope':'C11 local reports, raw numeric outputs, retained failures, source connector extracts, code and selected C7/C9/C10 numeric dependencies. Historical reports may link to original repository files not included.',
        'actual_engine_or_fabrication_release':False,'files':[{'path':str(p.relative_to(REPO)),'bytes':p.stat().st_size,'sha256':sha(p)} for p in files]}
    mp=RELEASE/'ARTIFACT_MANIFEST.json';save(mp,manifest)
    archive=RELEASE/'C11_Design_Closure_Review.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in files:z.write(p,str(p.relative_to(REPO)))
        z.write(mp,str(mp.relative_to(REPO)))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for item in manifest['files']:assert hashlib.sha256(z.read(item['path'])).hexdigest()==item['sha256'],item['path']
        assert z.read(str(mp.relative_to(REPO)))==mp.read_bytes()
    receipt={'created_utc':datetime.now(timezone.utc).isoformat(),'archive':archive.name,
        'bytes':archive.stat().st_size,'sha256':sha(archive),'file_count':len(files),
        'archive_CRC_and_all_hashes_match':True,'baseline_unchanged':True,
        'tracked_files_unchanged':True,'relative_markdown_links_checked':len(linkchecks),
        'report_sha256':sha(ROOT/'REPORT_KO.md'),'independent_review_sha256':sha(ROOT/'06_independent/review.json'),
        'actual_required_flow_backpressure_and_joint_temperature_obtained':False,
        'all_design_elements_finalized':False,'fabrication_released':False}
    save(RELEASE/'package_receipt.json',receipt)
    (RELEASE/'DOWNLOAD_SHA256.txt').write_text(sha(archive)+'  '+archive.name+'\n')
    print(json.dumps(receipt,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
