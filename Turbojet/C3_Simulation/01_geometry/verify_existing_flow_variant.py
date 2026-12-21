"""Run the unchanged original 17-check verifier with a scoped input-path adapter.

Only concept_paths.engine_path is redirected in memory. Original source is not edited.
"""
import argparse,hashlib,json,os,runpy,sys,types
from pathlib import Path
parser=argparse.ArgumentParser()
parser.add_argument('--blend',required=True)
parser.add_argument('--verifier',required=True)
parser.add_argument('--out',required=True)
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
blend=Path(args.blend).resolve()
verifier=Path(args.verifier).resolve()
out=Path(args.out).resolve();out.parent.mkdir(parents=True,exist_ok=True)
adapter=types.ModuleType('concept_paths')
def engine_path(stem,suffix):
 if (stem,suffix)!=('03_turbojet_concept','.blend'):
  raise ValueError('Only the turbojet blend path may be redirected')
 return str(blend)
adapter.engine_path=engine_path
sys.modules['concept_paths']=adapter
os.environ['TURBOJET_FLOW_AUDIT']=str(out)
print('VERIFIER_PATH_ADAPTER',json.dumps({'verifier':str(verifier),
 'verifier_sha256':hashlib.sha256(verifier.read_bytes()).hexdigest(),
 'input_blend':str(blend),'scope':'input path only; original verifier source unchanged'}))
runpy.run_path(str(verifier),run_name='__main__')
