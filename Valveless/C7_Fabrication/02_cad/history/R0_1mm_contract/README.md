# C7 parametric CAD

The root-owned frozen master is `../01_parameters/master.json`, revision
`C7-VL-MC-S1-R0`, SHA256
`5adbf2ca6ae907b9981a5b7ec6bb808f1223be3f0bb75e996c4f7e158dfb1447`.
All physical dimensions come from that file; no parameter overrides are hidden
in the generator. Revisions require a new master and explicit SHA argument.

From the repository root:

```bash
python Valveless/C7_Fabrication/02_cad/generate.py \
  --master Valveless/C7_Fabrication/01_parameters/master.json \
  --expected-sha 5adbf2ca6ae907b9981a5b7ec6bb808f1223be3f0bb75e996c4f7e158dfb1447 \
  --out Valveless/C7_Fabrication/02_cad
```

`--features-only` writes the analytic feature contract without CAD execution;
`--skip-mesh` creates exact solids and STEP with fresh readbacks only. Heavy
runs are serialized by the root task's resource queue.

The eight physical parts remain separate in the named assembly. Local STEP
files use the part datum; assembled STEP files already include the placement.
Use `part_catalog.json` to avoid applying the same transform twice. P001–P006
have 1 mm wall measured normal to the sheet. P007 has OD6/ID3, hence 1.5 mm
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
