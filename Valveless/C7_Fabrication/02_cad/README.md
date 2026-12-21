# C7 parametric CAD

Current verification: [REPORT_KO.md](REPORT_KO.md),
[cad_validation_summary.json](cad_validation_summary.json).
Saved-model previews: [physical](renders/physical.png), [cutaway](renders/cutaway.png).

The root-owned frozen master is `../01_parameters/master.json`, revision
`C7-VL-MC-S15-R1`, SHA256
`8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146`.
All physical dimensions come from that file; no parameter overrides are hidden
in the generator. Revisions require a new master and explicit SHA argument.

From the repository root:

```bash
python Valveless/C7_Fabrication/02_cad/generate.py \
  --master Valveless/C7_Fabrication/01_parameters/master.json \
  --expected-sha 8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146 \
  --out Valveless/C7_Fabrication/02_cad
```

`--features-only` writes the analytic feature contract without CAD execution;
`--skip-mesh` creates exact solids and STEP with fresh readbacks only. Heavy
runs are serialized by the root task's resource queue.

The eight physical parts remain separate in the named assembly. Local STEP
files use the part datum; assembled STEP files already include the placement.
Use `part_catalog.json` to avoid applying the same transform twice. P001–P006
have 1.5 mm wall measured normal to the sheet. P007 has OD6/ID3, hence 1.5 mm
wall; P008 is a separate 1 mm physical cold-service cap.

STEP is in millimetres. Blender/GLB meshes are in SI metres, with scale factor
0.001 from STEP. Blender displays millimetres at `scale_length=1`. GLB is Y-up;
readback converts it to the assembly's Z-up system before comparison.

The inlet/tail mathematical mouth faces are separate from the physical metal.
The gas domain is provided as a closed volume, a cap-free open wall shell and
two named cap faces. A presentation cutaway is a separate role from full360
physical geometry. No dimensioned stand is generated from the incomplete
support concept in the master.

Verification outputs include analytic part/complete-gas volumes, exact saved
STEP validity/body count/bounds/volume/area, part overlap diagnostics, absolute
meshing settings and exact-versus-faceted comparisons. Failure records are kept
under `failed_attempts` and `logs`. Nominal mass uses master density 7800 kg/m³;
it excludes weld beads and procurement/process allowances.

These files document nominal geometry for fabrication review. The master does
not release the forming/welding process or a working hot engine. The preserved
capped cold-service stub is not an injector.

Saved Blender/GLB regeneration and readback, in order after exact generation:

```bash
blender --background --factory-startup --python Valveless/C7_Fabrication/02_cad/blender_exports.py -- --index Valveless/C7_Fabrication/02_cad/visual_export_manifest.json --mode build
blender --background --factory-startup --python Valveless/C7_Fabrication/02_cad/blender_exports.py -- --index Valveless/C7_Fabrication/02_cad/visual_export_manifest.json --mode reopen
python Valveless/C7_Fabrication/02_cad/verify_glb.py --index Valveless/C7_Fabrication/02_cad/visual_export_manifest.json
python Valveless/C7_Fabrication/02_cad/verify_chord_bounds.py --index Valveless/C7_Fabrication/02_cad/visual_export_manifest.json
```

Optional saved-model previews, without resaving either source `.blend`:

```bash
blender --background --factory-startup --python Valveless/C7_Fabrication/02_cad/render_preview.py -- --index Valveless/C7_Fabrication/02_cad/visual_export_manifest.json
```

Run the standard-library test suite with:

```bash
python -m unittest discover -s Valveless/C7_Fabrication/02_cad/tests -p 'test_*.py' -v
```

Tool versions are in `tool_versions.json`. `generation_manifest.json` binds the
executed generator source hashes; the extra analytic chord validator leaves
those sources and all mesh payloads unchanged. Its conservative bounds cover
every triangle's barycentric points relative to the analytic supporting surface,
and separately bound the curved service-socket edge chords. A full finite
trimmed-face Hausdorff proof is marked unassessed. The original sampled surface
deviations remain labeled as sampled in `exact_vs_faceted.json`.

The prior 1 mm candidate source bindings and tests remain in
`history/R0_1mm_contract`; the root preserves the full old package in
`../07_release/history/C7_R0_before_mass_priority_change.zip`. The current
1.5 mm candidate is selected for fabrication review; no performance or hot-life
optimum has been established.

GLB decoding starts from the preserved C5 standard-library reader copied into
`glb_reader.py`; `verify_glb.py` adds source-point and every oriented triangle
comparison after inverting the glTF axis transform.
