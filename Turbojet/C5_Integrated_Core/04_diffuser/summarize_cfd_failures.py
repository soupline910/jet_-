#!/usr/bin/env python3
"""Summarize failed raw solves without treating snapshots as converged results."""
import csv,hashlib,json,pathlib,re
from analyze_cfd import NUM
BASE=pathlib.Path(__file__).resolve().parent

def main():
 rows=[]
 for case in sorted((BASE/'cfd/cases').glob('*/*')):
  if not (case/'case_metadata.json').exists():continue
  meta=json.loads((case/'case_metadata.json').read_text());text=(case/'log.rhoPimpleFoam').read_text();check=(case/'log.checkMesh').read_text();times=re.findall(r'\nTime = ('+NUM+r')',text);temps=re.findall(r'Negative initial temperature T0: ('+NUM+r')',text);co=re.findall(r'Courant Number mean: '+NUM+r' max: ('+NUM+r')',text);saved=sorted((x.name for x in case.iterdir() if x.is_dir() and re.fullmatch(NUM,x.name) and float(x.name)>0),key=float)
  vals={'variant':meta['variant'],'cells':meta['cells'],'npath':meta['npath'],'nr':meta['nr'],'mesh_OK':'Mesh OK.' in check,'max_nonorthogonality_deg':float(re.search(r'Mesh non-orthogonality Max: ('+NUM+')',check)[1]),'max_skewness':float(re.search(r'Max skewness = ('+NUM+')',check)[1]),'dt_s':meta['time_step_s'],'target_time_s':meta['end_time_s'],'failure_time_s':float(times[-1]) if times else None,'last_saved_time_s':float(saved[-1]) if saved else None,'negative_temperature_at_abort_K':float(temps[-1]) if temps else None,'max_logged_convective_Courant':max(map(float,co)) if co else None,'solver_exit':json.loads((case/'exit_codes.json').read_text())['solver'],'status':'FAIL_NO_CONVERGED_SOLUTION','GCI':'NOT_APPLICABLE_FAILED_SOLVES','parameter_sha256':meta['parameter_source_sha256']};rows.append(vals)
 out=BASE/'cfd';out.mkdir(exist_ok=True)
 with(out/'failure_summary.csv').open('w',newline='')as f:w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
 (out/'numerical_validation.json').write_text(json.dumps({'scope':'Actual case executions and failures; not flow performance','accepted_CFD_cases':0,'attempted_final_cases':len(rows),'common_conditions':'shared system.cold_CFD_common_comparison; mass response; true transient, no rotor/source/no reacting gas','gates':'cfd_gates_predeclared.json unchanged; no relaxation of acceptance after failures','GCI':'No Richardson extrapolation, observed order or GCI because no converged same-model solutions exist','energy_scope':'Raw p/T/rho/U/phi/k/omega/nut saved. Diagnostic total-enthalpy convection plus volume storage are provided; no claim to complete diffusive/turbulent energy closure.','cases':rows},indent=2)+'\n');print(json.dumps({'cases':len(rows),'all_failed':all(r['solver_exit']!=0 for r in rows)}))

if __name__=='__main__':main()
