#!/usr/bin/env bash
# Rebuild independent artifacts only. Exit 0 means replay completed, not all gates PASS.
set -euo pipefail
C5_VERIFY_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
C5_VERIFY_CORE="$(dirname -- "$C5_VERIFY_DIR")"
C5_VERIFY_REPO="$(dirname -- "$(dirname -- "$C5_VERIFY_CORE")")"
C5_VERIFY_SCRATCH=/workspace/work/c5/f
export OPENBLAS_NUM_THREADS=1
mkdir -p "$C5_VERIFY_SCRATCH"
cd "$C5_VERIFY_REPO"
python "$C5_VERIFY_DIR/independent_replay.py" --repo "$C5_VERIFY_REPO" --out "$C5_VERIFY_DIR/baseline_replay.json"
python "$C5_VERIFY_DIR/independent_components.py"
python "$C5_VERIFY_DIR/independent_system.py"
python "$C5_VERIFY_DIR/audit_momentum_transfer.py"
python "$C5_VERIFY_DIR/independent_cfd.py" --cases-root "$C5_VERIFY_CORE/04_diffuser/cfd/cases" --out "$C5_VERIFY_DIR/cfd_replay.json"
python "$C5_VERIFY_DIR/audit_cfd_contract.py"
python "$C5_VERIFY_DIR/verify_nasa_gci_example.py"
blender -b -t 1 --python "$C5_VERIFY_DIR/extract_blend_independent.py" -- --blend "$C5_VERIFY_CORE/../C3_Simulation/01_geometry/corrected_variant/C3_local_fuel_clearance.blend" --out "$C5_VERIFY_SCRATCH/baseline_blend_dump.json" > "$C5_VERIFY_SCRATCH/baseline_extract_final.log" 2>&1
python "$C5_VERIFY_DIR/audit_geometry.py" --blend-dump "$C5_VERIFY_SCRATCH/baseline_blend_dump.json" --glb "$C5_VERIFY_CORE/06_geometry/baseline/C3_local_fuel_clearance.glb" --out "$C5_VERIFY_DIR/baseline_geometry_audit.json"
for C5_VERIFY_VARIANT in minimal_change performance_candidate; do
    if [[ "$C5_VERIFY_VARIANT" == minimal_change ]]; then C5_VERIFY_SHORT=minimal; else C5_VERIFY_SHORT=performance; fi
    for C5_VERIFY_ROLE in physical_full360 presentation_cutaway fluid_full_annulus; do
        C5_VERIFY_STEM="${C5_VERIFY_VARIANT}_${C5_VERIFY_ROLE}"
        C5_VERIFY_BLEND="$C5_VERIFY_CORE/06_geometry/candidate/$C5_VERIFY_VARIANT/$C5_VERIFY_STEM.blend"
        blender -b -t 1 --python "$C5_VERIFY_DIR/extract_blend_independent.py" -- --blend "$C5_VERIFY_BLEND" --out "$C5_VERIFY_SCRATCH/${C5_VERIFY_STEM}_final_dump.json" > "$C5_VERIFY_SCRATCH/${C5_VERIFY_STEM}_final_extract.log" 2>&1
        python "$C5_VERIFY_DIR/audit_geometry.py" --blend-dump "$C5_VERIFY_SCRATCH/${C5_VERIFY_STEM}_final_dump.json" --glb "${C5_VERIFY_BLEND%.blend}.glb" --out "$C5_VERIFY_DIR/${C5_VERIFY_STEM}_export_audit.json"
    done
    blender -b -t 1 --python "$C5_VERIFY_DIR/check_rotor_clearance.py" -- --all-stators --blend "$C5_VERIFY_CORE/06_geometry/candidate/$C5_VERIFY_VARIANT/${C5_VERIFY_VARIANT}_physical_full360.blend" --out "$C5_VERIFY_DIR/${C5_VERIFY_SHORT}_rotor_clearance_screen.json" > "$C5_VERIFY_SCRATCH/${C5_VERIFY_VARIANT}_rotor_clearance_final.log" 2>&1
    blender -b -t 1 --python "$C5_VERIFY_DIR/check_geometry_contract.py" -- --blend "$C5_VERIFY_CORE/06_geometry/candidate/$C5_VERIFY_VARIANT/${C5_VERIFY_VARIANT}_physical_full360.blend" --parameters "$C5_VERIFY_CORE/shared/parameters.json" --out "$C5_VERIFY_DIR/${C5_VERIFY_SHORT}_geometry_contract.json" > "$C5_VERIFY_SCRATCH/${C5_VERIFY_VARIANT}_geometry_contract_final.log" 2>&1
done
python "$C5_VERIFY_DIR/summarize_geometry.py"
python "$C5_VERIFY_DIR/audit_revision_invariance.py"
python "$C5_VERIFY_DIR/build_verification_report.py"
