#!/usr/bin/env python3
"""Compare a fresh rerun with archived raw cases; this is not CFD validation."""
import argparse,hashlib,json,pathlib,re
import numpy as np
from analyze_cfd import block,value,NUM
BASE=pathlib.Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--old-cases',required=True,type=pathlib.Path);p.add_argument('--new-cases',type=pathlib.Path,default=BASE/'cfd/cases');p.add_argument('--out',required=True,type=pathlib.Path);args=p.parse_args();rows=[]
 keys=['inlet_Pt_mean_Pa','inlet_Tt_K','inlet_swirl_mean_m_s','inlet_swirl_amplitude_fraction','inlet_Pt_amplitude_fraction','outlet_static_Pa','stations_xr_m','CP_J_kgK','R_J_kgK','mu_Pa_s','time_step_s','end_time_s','segment_counts']
 for q in sorted(args.new_cases.glob('*/*')):
  if not(q/'case_metadata.json').exists():continue
  old=args.old_cases/q.relative_to(args.new_cases);a=json.loads((old/'case_metadata.json').read_text());b=json.loads((q/'case_metadata.json').read_text());same=all(a[k]==b[k]for k in keys);nr=b['nr'];profiles=True
  for field,key in [('p','p0'),('k','value'),('omega','value')]:
   x=value(block(block((old/'0'/field).read_text(),'boundaryField'),'inlet'),key,nr);y=value(block(block((q/'0'/field).read_text(),'boundaryField'),'inlet'),key,nr);profiles=profiles and bool(np.array_equal(x,y))
  pr=lambda d:float(re.search(r'\bPr\s+('+NUM+r')\s*;',(d/'constant/thermophysicalProperties').read_text())[1])
  profiles=profiles and pr(old)==pr(q)
  ot=re.findall(r'\nTime = ([^\n]+)',(old/'log.rhoPimpleFoam').read_text())[-1];nt=re.findall(r'\nTime = ([^\n]+)',(q/'log.rhoPimpleFoam').read_text())[-1];times=sorted((x.name for x in q.iterdir()if x.is_dir()and re.fullmatch(NUM,x.name)and float(x.name)>0),key=float);tt=times[-1];identical=all(sha(old/tt/fn)==sha(q/tt/fn)for fn in['p','T','U','rho','phi','k','omega'])
  rows.append({'variant':b['variant'],'cells':b['cells'],'numeric_metadata_subset_identical':same,'actual_Pt_profile_k_omega_Pr_identical':profiles,'failure_time_identical':ot==nt,'latest_saved_raw_fields_byte_identical':identical,'old_shared_sha256':a['parameter_source_sha256'],'new_shared_sha256':b['parameter_source_sha256']})
 out={'scope':'Actual fresh rerun compared with retained raw failed transients. Equality is provenance/numerical reproducibility, not flow validation.','old_cases_path':str(args.old_cases),'new_cases_path':str(args.new_cases),'numeric_metadata_subset_keys':keys,'rows':rows};args.out.write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({'cases':len(rows),'all_metadata_inputs_identical':all(r['numeric_metadata_subset_identical']for r in rows),'all_actual_boundary_transport_identical':all(r['actual_Pt_profile_k_omega_Pr_identical']for r in rows),'all_latest_raw_field_bytes_identical':all(r['latest_saved_raw_fields_byte_identical']for r in rows)}))
if __name__=='__main__':main()
