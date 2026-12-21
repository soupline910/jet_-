#!/usr/bin/env bash
# Actual bounded diagnostic runs. Failed exit codes are retained and summarized.
set -u
_c5_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_c5_cases="${1:-$_c5_dir/cfd/cases}"
source "$_c5_dir/foam_env.sh"
python - "$_c5_cases" <<'PY'
import datetime,pathlib,sys
p=pathlib.Path(sys.argv[1])
if p.exists():
    positive=[]
    for q in p.glob('*/*/*'):
        if not q.is_dir(): continue
        try:
            if float(q.name)>0: positive.append(q)
        except ValueError: pass
    if positive:
        archive=p.with_name(p.name+'.previous_'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%f'))
        p.rename(archive)
        print('Preserved previous raw cases at '+str(archive),flush=True)
PY
python "$_c5_dir/generate_cfd_cases.py" --out "$_c5_cases"
for _c5_variant in performance_candidate baseline minimal_change; do
  for _c5_level in 100x10 150x15 225x22; do
    _c5_case="$_c5_cases/$_c5_variant/$_c5_level"
    blockMesh -case "$_c5_case" > "$_c5_case/log.blockMesh" 2>&1
    _c5_mesh_code=$?
    checkMesh -case "$_c5_case" > "$_c5_case/log.checkMesh" 2>&1
    _c5_check_code=$?
    python "$_c5_dir/prepare_transient.py" "$_c5_case" > "$_c5_case/log.prepare_transient" 2>&1
    _c5_prepare_code=$?
    if [[ $_c5_mesh_code -eq 0 && $_c5_check_code -eq 0 && $_c5_prepare_code -eq 0 ]]; then
      rhoPimpleFoam -case "$_c5_case" > "$_c5_case/log.rhoPimpleFoam" 2>&1
      _c5_solver_code=$?
    else
      _c5_solver_code=125
    fi
    python - "$_c5_case" "$_c5_mesh_code" "$_c5_check_code" "$_c5_prepare_code" "$_c5_solver_code" <<'PY'
import json,pathlib,sys
p=pathlib.Path(sys.argv[1]);r=dict(zip(['blockMesh','checkMesh','prepare','solver'],map(int,sys.argv[2:])));(p/'exit_codes.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({'case':str(p),**r}),flush=True)
PY
  done
done
python "$_c5_dir/analyze_cfd.py" --cases "$_c5_cases" --out "$_c5_dir/cfd"
