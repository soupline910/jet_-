#!/usr/bin/env python3
"""Package local C10 evidence; preserve prior revisions and explicit FAILs."""
from pathlib import Path
import datetime
import hashlib
import json
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '07_release'
REPO = ROOT.parents[1]

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()

def write(name, value):
    (OUT/name).write_text(json.dumps(value, indent=2, ensure_ascii=False)+'\n')

status = json.loads((OUT/'RELEASE_STATUS.json').read_text())
assert not status['actual_engine_validated']
assert not status['hot_complete_assembly_released']
assert status['actual_required_fuel_kg_s'] is None
pdfcheck = json.loads((OUT/'pdf_verification.json').read_text())
assert pdfcheck['source_sha256'] == sha(ROOT/'REPORT_KO.md')
assert pdfcheck['pdf_sha256'] == sha(OUT/'C10_Operating_Envelope_KO.pdf')
assert pdfcheck['text_checks_pass']
old = json.loads((ROOT/'00_basis/baseline.json').read_text())
baseline = [{'path': p, 'expected': expected, 'actual': sha(REPO/p)}
            for p,expected in old['source_files'].items()]
assert all(x['expected'] == x['actual'] for x in baseline)
assert not subprocess.check_output(['git','diff','--name-only'], cwd=REPO, text=True).strip()
links = []
for p in [ROOT/'README_KO.md', ROOT/'REPORT_KO.md', OUT/'REPRODUCE_KO.md']:
    for raw in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)', p.read_text()):
        target = raw.split('#')[0]
        if not target or re.match(r'^\w+://', target):
            continue
        resolved = (p.parent/target).resolve()
        links.append({'source': str(p.relative_to(ROOT)), 'target': target, 'exists': resolved.exists()})
assert all(x['exists'] for x in links), [x for x in links if not x['exists']]
write('prepackage_integrity.json', {'baseline_unchanged': baseline,
    'tracked_diff_empty': True, 'PDF_matches_report': True, 'readme_report_repro_links': links})

generated = {'ARTIFACT_MANIFEST.json','SUMMARY_MANIFEST.json','package_receipt.json',
             'DOWNLOAD_SHA256.txt','final_integrity.json'}
def included(p):
    rel = p.relative_to(ROOT)
    return (p.is_file() and '__pycache__' not in rel.parts and p.suffix not in {'.zip','.pyc'}
            and p.name != '.serial.lock' and not (rel.parent == Path('07_release') and p.name in generated))
files = sorted(p for p in ROOT.rglob('*') if included(p))
dependencies = [REPO/p for p in [
    'Valveless/C7_Fabrication/01_parameters/master.json',
    'Valveless/C9_Component_Selection/01_injector_catalog/air_curves.json',
    'Valveless/C9_Component_Selection/04_system_simulation/results_r0/properties.json',
    'Valveless/C9_Component_Selection/04_system_simulation/results_r0/catalog_models.json',
    'Valveless/C9_Component_Selection/04_system_simulation/input_proposal.json']]
entries = [{'path': str(p.relative_to(REPO)), 'bytes': p.stat().st_size, 'sha256': sha(p)}
           for p in files + dependencies]
write('ARTIFACT_MANIFEST.json', {'release': status['release'],
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'C10 code, inputs, raw outputs, sources, reports and selected C7/C9 numerical dependencies; full historical C9 lineage audit requires original repository.',
    'exclusions': ['archive files','cache','lock','self-referential manifests/receipts'], 'files': entries})
archive = OUT/'C10_Operating_Envelope_Full.zip'
with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for p in files + dependencies + [OUT/'ARTIFACT_MANIFEST.json']:
        z.write(p, p.relative_to(REPO))

light = [ROOT/'README_KO.md',ROOT/'REPORT_KO.md',OUT/'REPRODUCE_KO.md',OUT/'NEXT_INPUTS_KO.md',
         OUT/'C10_Operating_Envelope_KO.pdf',OUT/'RELEASE_STATUS.json']
light += sorted(ROOT.glob('0[1-6]_*/REPORT_KO.md'))
light += sorted(ROOT.glob('0[1-6]_*/REVIEW_KO.md'))
write('SUMMARY_MANIFEST.json', {'scope': 'Readable summary, not a complete numerical reproduction package.',
    'files': [{'path':str(p.relative_to(REPO)),'bytes':p.stat().st_size,'sha256':sha(p)} for p in light]})
summary = OUT/'C10_Operating_Envelope_Summary.zip'
with zipfile.ZipFile(summary,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in light + [OUT/'SUMMARY_MANIFEST.json']:
        z.write(p,p.relative_to(REPO))

checks=[]
for path, manifest, ownmanifest in [(archive,entries,'ARTIFACT_MANIFEST.json'),
    (summary,json.loads((OUT/'SUMMARY_MANIFEST.json').read_text())['files'],'SUMMARY_MANIFEST.json')]:
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        mismatches = [x['path'] for x in manifest if hashlib.sha256(z.read(x['path'])).hexdigest() != x['sha256']]
        assert not mismatches
        embedded = str((OUT/ownmanifest).relative_to(REPO))
        assert z.read(embedded) == (OUT/ownmanifest).read_bytes()
    checks.append({'path':path.name,'bytes':path.stat().st_size,'sha256':sha(path),
                   'manifest_file_count':len(manifest),'CRC_and_all_file_hashes_match':True})
write('package_receipt.json', {'archives':checks,'baseline_unchanged':True,'physical_engine_validation':False})
(OUT/'DOWNLOAD_SHA256.txt').write_text('\n'.join(x['sha256']+'  '+x['path'] for x in checks)+'\n'+sha(OUT/'C10_Operating_Envelope_KO.pdf')+'  C10_Operating_Envelope_KO.pdf\n')
print(json.dumps({'archives':checks,'files':len(entries)},ensure_ascii=False))
