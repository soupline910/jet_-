#!/usr/bin/env bash
set -euo pipefail
audit_base="$(cd "$(dirname "$0")" && pwd)"
c3_base="$(dirname "$audit_base")"
export OMP_NUM_THREADS=2 OMP_THREAD_LIMIT=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
blender -b -t 2 --factory-startup --python "$audit_base/independent_geometry.py" > "$audit_base/independent_geometry.log" 2>&1
if [ -f "$c3_base/01_geometry/corrected_variant/C3_local_fuel_clearance.blend" ]; then
 blender -b -t 2 --factory-startup --python "$audit_base/independent_variant.py" > "$audit_base/independent_variant.log" 2>&1
fi
python "$audit_base/check_portability.py" > "$audit_base/portability_check.log" 2>&1
python "$audit_base/verify_debian_signature.py" > "$audit_base/verify_debian_signature.log" 2>&1
"$c3_base/04_dynamics/.venv/bin/python" "$audit_base/independent_dynamics.py" > "$audit_base/independent_dynamics.log" 2>&1
python "$audit_base/replay_solvers.py" > "$audit_base/replay_solvers.log" 2>&1
python "$audit_base/reproduce_validation.py"
