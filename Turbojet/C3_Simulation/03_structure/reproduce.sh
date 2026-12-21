#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
ROTOR_PYTHON="${ROTOR_PYTHON:-python3}"
export OMP_NUM_THREADS=2 OMP_THREAD_LIMIT=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
"$ROTOR_PYTHON" scripts/install_solver.py
"$ROTOR_PYTHON" scripts/rotor_fea.py --stage all > runs/all_stage.log 2>&1
"$ROTOR_PYTHON" scripts/verify_and_plot.py > verification.log 2>&1
cat verification.log
