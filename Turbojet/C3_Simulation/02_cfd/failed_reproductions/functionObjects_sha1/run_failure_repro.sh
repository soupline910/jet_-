#!/usr/bin/env bash
set -u
cfd_case="$(cd "$(dirname "$0")" && pwd)"
source "$cfd_case/../../tools/foam_env.sh"
blockMesh -case "$cfd_case" > "$cfd_case/log.blockMesh" 2>&1 || exit 2
rhoSimpleFoam -case "$cfd_case" > "$cfd_case/log.failure_reproduced" 2>&1
cfd_code=$?
printf 'Actual solver exit code: %s (expected 1 for documented sha1 startup failure)\n' "$cfd_code"
exit "$cfd_code"
