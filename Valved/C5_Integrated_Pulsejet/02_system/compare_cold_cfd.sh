#!/usr/bin/env bash
set -euo pipefail
task_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
python "$task_dir/compare_cold_cfd.py" --parameters "$task_dir/../shared/parameters.json" "$@"
