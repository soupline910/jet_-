#!/usr/bin/env bash
_cfd_tools="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export WM_PROJECT_DIR="$_cfd_tools/openfoam/usr/share/openfoam"
export FOAM_ETC="$WM_PROJECT_DIR/etc"
export LD_LIBRARY_PATH="$_cfd_tools/openfoam/usr/lib:$_cfd_tools/openfoam/usr/lib/openmpi-system${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PATH="$_cfd_tools/openfoam/usr/bin:$PATH"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
unset _cfd_tools
