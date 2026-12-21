#!/usr/bin/env bash
# Launch only inside the root heavy queue resource supervisor.
set -euo pipefail
case_dir="${1:?Pass one prepared C6_T_NEGT_* case directory}"
case_dir="${case_dir#"$PWD/"}"
case "$case_dir" in
  Turbojet/C6_Verification/cases/C6_T_NEGT_EXACT|Turbojet/C6_Verification/cases/C6_T_NEGT_DT_HALF|Turbojet/C6_Verification/cases/C6_T_NEGT_OUTER4) ;;
  *) echo 'Refusing an unregistered case path' >&2; exit 2 ;;
esac
export C5_OPENFOAM_ROOT="${C5_OPENFOAM_ROOT:-/workspace/work/turbojet_c3/02_cfd/tools/openfoam}"
source Turbojet/C5_Integrated_Core/04_diffuser/foam_env.sh
ulimit -c 0
exec rhoPimpleFoam -case "$case_dir"
