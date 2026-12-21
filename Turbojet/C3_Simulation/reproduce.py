"""Run the open-source simulator cases. Does not operate real hardware."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
import re
import urllib.request

HERE=Path(__file__).resolve().parent

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo',type=Path)
    ap.add_argument('--install',action='store_true')
    modes=ap.add_mutually_exclusive_group()
    modes.add_argument('--smoke',action='store_true')
    modes.add_argument('--all',action='store_true')
    args=ap.parse_args()
    candidates=([args.repo] if args.repo else [])+([Path(os.environ['TURBOJET_REPO'])] if 'TURBOJET_REPO' in os.environ else [])+list(HERE.parents)+[Path.cwd()]
    repo=next((p.resolve() for p in candidates if (p/'Turbojet/03_turbojet_concept.blend').exists()),None)
    if not repo:raise SystemExit('Provide --repo pointing to the rocket-planer repository')
    for package in ('numpy','matplotlib'):
        if not importlib.util.find_spec(package):raise SystemExit(f'Missing {package}; see 04_dynamics/requirements.txt')
    blender=shutil.which('blender')
    if not blender:raise SystemExit('Blender executable required; tested version4.3.2')
    logs=HERE/'00_integration/launcher_logs';logs.mkdir(exist_ok=True)
    env=os.environ.copy();env['TURBOJET_REPO']=str(repo)
    records=[]
    def command(name,cmd,cwd=HERE,expected=0):
        path=logs/(name+'.log');started=time.monotonic()
        with path.open('w') as out:r=subprocess.run([str(x) for x in cmd],cwd=cwd,env=env,stdout=out,stderr=subprocess.STDOUT)
        records.append({'name':name,'command':[str(x) for x in cmd],'returncode':r.returncode,'expected':expected,
          'elapsed_s':time.monotonic()-started,'log':str(path.relative_to(HERE))})
        if r.returncode!=expected:raise RuntimeError(f'{name} failed; inspect {path}')
        print(name+': expected status observed',flush=True)
    if args.install:
        for name,script in [('install_openfoam','02_cfd/tools/install_openfoam.py'),('install_calculix','03_structure/scripts/install_solver.py'),('install_scipy','04_dynamics/setup_engine.py')]:
            command(name,[sys.executable,HERE/script])
    original=repo/'Turbojet/03_turbojet_concept.blend'
    digest=hashlib.sha256(original.read_bytes()).hexdigest()
    fixed=HERE/'01_geometry/corrected_variant/C3_local_fuel_clearance.blend'
    for name,blend,expected in [('original_known_obstruction',original,1),('corrected_local_clearance',fixed,0)]:
        result_path=logs/(name+'.json')
        result_path.unlink(missing_ok=True)
        command(name,[blender,'--background','--threads','2','--python-exit-code','1','--python',
            HERE/'01_geometry/test_fuel_lumen_clearance.py','--','--blend',blend,'--out',result_path],expected=expected)
        report=json.loads(result_path.read_text())
        assert report['blend_sha256']==hashlib.sha256(blend.read_bytes()).hexdigest()
        assert report['scope'].startswith('Local C3 fuel clearance regression only')
        if expected:
            assert report['pass'] is False and all(p['fuel_lumen_clear'] is False for p in report['points'])
            assert {k for k,v in report['checks'].items() if v is False}=={
                'three_lumen_points_clear_of_fuel_and_shroud','off_seam_feed_segment_no_shroud_intersections'}
        else:
            assert report['pass'] is True and len(report['checks'])==8 and all(report['checks'].values())
    if args.all:
        for name,cmd,cwd in [
            ('CFD_6_cases',['bash','run_cases.sh'],HERE/'02_cfd'),
            ('CFD_postprocess',[sys.executable,'analyze_results.py'],HERE/'02_cfd'),
            ('CFD_figures',[sys.executable,'make_figures.py'],HERE/'02_cfd'),
            ('FEA_16_cases',[sys.executable,'scripts/rotor_fea.py','--stage','all'],HERE/'03_structure'),
            ('FEA_checks_figures',[sys.executable,'scripts/verify_and_plot.py'],HERE/'03_structure')]:command(name,cmd,cwd)
    else:
        command('fresh_CFD_FEA_smoke',[sys.executable,HERE/'00_integration/reproduce_smoke.py'])
    python=HERE/'04_dynamics/.venv/bin/python'
    if not python.exists():raise RuntimeError('SciPy venv missing; run with --install')
    command('SciPy_30_numerical_checks',[python,'run.py'],HERE/'04_dynamics')
    if args.all:
        # The large signed package index is a downloadable audit dependency,
        # not a silently assumed file omitted from the compact archive.
        source=HERE/'03_structure/sources'
        release=(source/'debian_bookworm_Release').read_text()
        sha=re.search(r'([a-f0-9]{64})\s+\d+\s+main/binary-amd64/Packages.xz\s*$',release,re.M).group(1)
        target=source/'debian_bookworm_Packages.xz'
        if not target.exists() or hashlib.sha256(target.read_bytes()).hexdigest()!=sha:
            url='https://deb.debian.org/debian/dists/bookworm/main/binary-amd64/by-hash/SHA256/'+sha
            temp=target.with_suffix('.partial')
            urllib.request.urlretrieve(url,temp)
            if hashlib.sha256(temp.read_bytes()).hexdigest()!=sha:
                temp.unlink();raise RuntimeError('Downloaded package index does not match signed Release')
            temp.replace(target)
            records.append({'name':'restore_signed_package_index','url':url,'sha256':sha,'status':'VERIFIED'})
        command('independent_output_audit',[sys.executable,'reproduce_validation.py'],HERE/'05_validation')
    assert hashlib.sha256(original.read_bytes()).hexdigest()==digest,'Original Blender changed unexpectedly'
    result={'scope':'Numerical simulator reproduction only; no hardware operation or performance certification',
      'status':'PASS_NUMERICAL_REPRODUCTION_ONLY','original_blend_sha256':digest,'original_blend_unmodified':True,'records':records}
    (HERE/'00_integration/launcher_reproduction.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(result['status']+'; original engine requirements remain UNPROVEN')

if __name__=='__main__':main()
