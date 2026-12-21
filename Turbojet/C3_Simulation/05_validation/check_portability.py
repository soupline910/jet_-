"""Exercise source-repo lookup under relocated layouts without copying source."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
from audit_paths import find_repo

OUT=Path(__file__).resolve().parent
source=find_repo(OUT.parent)/'Turbojet/03_turbojet_concept.blend'
results=[]
with tempfile.TemporaryDirectory(prefix='path_check_',dir=OUT) as tmp:
    tmp=Path(tmp)
    repo=tmp/'work/example_repo';(repo/'Turbojet/C2_Engineering').mkdir(parents=True)
    (repo/'Turbojet/03_turbojet_concept.blend').symlink_to(source)
    for label,layout in (('C3_inside_repo',repo/'Turbojet/C3_Simulation'),('C3_scratch_from_repo_cwd',tmp/'work/scratch_C3')):
        target=layout/'05_validation';target.mkdir(parents=True)
        shutil.copyfile(OUT/'audit_paths.py',target/'audit_paths.py')
        env=os.environ.copy();env.pop('REPO',None);env.pop('TURBOJET_REPO',None)
        code='import sys;sys.path.insert(0,sys.argv[1]);from audit_paths import find_repo;from pathlib import Path;print(find_repo(Path(sys.argv[2])))'
        # A scratch outside the repo can select its source via the working
        # directory or explicit environment. Multiple adjacent checkouts from
        # an unrelated cwd are intentionally ambiguous and require REPO.
        working=repo if label=='C3_scratch_from_repo_cwd' else tmp
        p=subprocess.run([sys.executable,'-c',code,str(target),str(layout)],cwd=working,env=env,capture_output=True,text=True)
        ok=p.returncode==0 and p.stdout.strip()==str(repo)
        results.append({'case':label,'passed':ok,'returncode':p.returncode})
    env['REPO']=str(repo)
    p=subprocess.run([sys.executable,'-c',code,str(target),str(tmp/'unrelated')],cwd=tmp,env=env,capture_output=True,text=True)
    results.append({'case':'explicit_REPO_environment','passed':p.returncode==0 and p.stdout.strip()==str(repo),'returncode':p.returncode})
result={'tests':results,'all_passed':all(r['passed'] for r in results),'scope':'Executable path lookup only; old absolute paths in prior logs remain provenance'}
(OUT/'portability_check.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
if not result['all_passed']:raise SystemExit(1)
