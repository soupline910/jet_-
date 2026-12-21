#!/usr/bin/env bash
set -euo pipefail
C5_SYSTEM_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
python "$C5_SYSTEM_DIR/integrated_solver.py"
python "$C5_SYSTEM_DIR/verify_equations.py"
python "$C5_SYSTEM_DIR/audit_interfaces.py"
python "$C5_SYSTEM_DIR/make_report.py"
