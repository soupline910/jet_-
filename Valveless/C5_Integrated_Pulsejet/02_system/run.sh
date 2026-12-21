#!/usr/bin/env bash
set -euo pipefail
task_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
python "$task_dir/acoustic_network.py" --parameters "$task_dir/../shared/parameters.json" --out "$task_dir/results"
python "$task_dir/postprocess_diagnostics.py" --parameters "$task_dir/../shared/parameters.json" --results "$task_dir/results"
python "$task_dir/make_report.py" --results "$task_dir/results"
