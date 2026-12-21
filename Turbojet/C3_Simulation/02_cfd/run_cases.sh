#!/usr/bin/env bash
set -euo pipefail
cfd_base="$(cd "$(dirname "$0")" && pwd)"
source "$cfd_base/tools/foam_env.sh"
python "$cfd_base/generate_cases.py" > "$cfd_base/log.generate_cases"
for cfd_shape in C1_downstream_D102 hypothetical_D33; do
 for cfd_grid in 20x6 30x9 40x12; do
  cfd_case="$cfd_base/cases/$cfd_shape/$cfd_grid"
  echo "Running: $cfd_shape/$cfd_grid"
  blockMesh -case "$cfd_case" > "$cfd_case/log.blockMesh" 2>&1
  checkMesh -case "$cfd_case" > "$cfd_case/log.checkMesh" 2>&1
  rhoSimpleFoam -case "$cfd_case" > "$cfd_case/log.rhoSimpleFoam" 2>&1
  tail -4 "$cfd_case/log.rhoSimpleFoam"
 done
done
