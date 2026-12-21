#!/usr/bin/env bash
# Reuse the verified v1912 runtime installed during C3, do not mutate it.
_c5_foam_root="${C5_OPENFOAM_ROOT:-/workspace/work/turbojet_c3/02_cfd/tools/openfoam}"
export WM_PROJECT_DIR="$_c5_foam_root/usr/share/openfoam"
export FOAM_ETC="$WM_PROJECT_DIR/etc"
export LD_LIBRARY_PATH="$_c5_foam_root/usr/lib:$_c5_foam_root/usr/lib/openmpi-system${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PATH="$_c5_foam_root/usr/bin:$PATH"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
unset _c5_foam_root
