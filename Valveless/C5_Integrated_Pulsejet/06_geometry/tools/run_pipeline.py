"""Repeatable local pipeline; every save and reopen runs in a fresh Blender process."""
import argparse,json,subprocess,concurrent.futures
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--stage',choices=['import','audit'],required=True);a=p.parse_args();root=Path(a.root);tools=root/'tools';jobs=[]
if a.stage=='import':
 for payload in sorted((root/'candidate').rglob('*.mesh.json')):
  blend=payload.with_name(payload.name.replace('.mesh.json','.blend'));jobs.append((payload.name,['blender','-b','-t','2','--python-exit-code','1','--python',str(tools/'import_scene.py'),'--','--payload',str(payload),'--blend',str(blend)]))
else:
 for blend in sorted((root/'candidate').rglob('*.blend')):
  jobs.append((blend.name,['blender','-b','-t','2','--python-exit-code','1','--python',str(tools/'audit_export.py'),'--','--blend',str(blend),'--out',str(blend.parent),'--normalized',str(root/'normalized_geometry.json')]))
def run(job):
 name,cmd=job;r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True);log=root/'qa'/(a.stage+'_'+name+'.log');log.write_text(r.stdout);return {'file':name,'returncode':r.returncode,'log':str(log.relative_to(root)),'last_output':r.stdout[-1600:]}
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 results=list(pool.map(run,jobs))
for r in results:print(json.dumps(r),flush=True)
(root/'qa'/(a.stage+'_processes.json')).write_text(json.dumps({'fresh_blender_processes':True,'stage':a.stage,'results':results,'all_pass':all(r['returncode']==0 for r in results)},indent=2)+'\n')
assert all(r['returncode']==0 for r in results)
