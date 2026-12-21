# Sources and reproducibility

This is a local, read-only saved-mesh audit. No external publication or Git operation was performed.

## Primary project evidence

1. `Turbojet/03_turbojet_concept.blend`, read using installed Blender 4.3.2. SHA-256 `20171bf2b3982580f6c5fe375a4c48379092454b7496aa902ffa1aa78c0937fc`, unchanged before/after. The authoritative geometry evidence is `realmesh_audit.json`, `sections.json`, and the `Read blend:` entry in `blender_audit.log`.
2. [generate_concepts.py](original_source/generate_concepts.py), exact local source copy. SHA-256 `fe0cc9c762a2fa815a8d6fca2de2c7c2056befeb8aaf947f7b76b6172e5dd64b`. Relevant original line anchors: 1–4 conceptual scope and units; 22–29 scene scope; 87–115 tube topology/cutaway; 130–132 cylinder; 236–246 illustrative rotor and solid backplate; 294–320 hollow fuel network; 330–379 C1 turbojet assembly; 366–367 outer exhaust and center cone.
3. [verify_turbojet_flow.py](original_source/verify_turbojet_flow.py), exact source copy. SHA-256 `432cbcba5af6ff1bff5cf4f67dd57a7dbe06badcc48ef49b18608b15be6b550a`. Explicit scope: static mesh line-segment clearance only, not CFD/pressure/atomization/combustion/performance. Direct re-execution produced `turbojet_flow_audit_recheck.json` and `blender_flow_recheck.log` (17 checks, all pass).
4. [concept_paths.py](original_source/concept_paths.py), original path resolver used by the generator and existing verifier.

## Software and license provenance

- Actual binary: `/usr/bin/blender`; `blender --version` reports 4.3.2.
- Actual installed packages: `blender 4.3.2+dfsg-2 amd64`; `blender-data 4.3.2+dfsg-2 all`.
- [Installed package copyright](original_source/blender_debian_copyright.txt), copied from `/usr/share/doc/blender/copyright`. Default source block lists GPL-2+ and component-specific licenses; do not infer every bundled component has one uniform license.
- Blender license explanation: <https://www.blender.org/about/license/>.
- Upstream source tag: <https://projects.blender.org/blender/blender/src/tag/v4.3.2>.
- Debian source package: <https://sources.debian.org/src/blender/4.3.2%2Bdfsg-2/>.
- BMesh API reference: <https://docs.blender.org/api/4.3/bmesh.types.html>.
- BVHTree API reference: <https://docs.blender.org/api/4.3/mathutils.bvhtree.html>.

The URLs above are provenance/retrieval pointers; no claim is made that their web pages were freshly retrieved in this audit. The installed binary, package metadata and local copyright were directly inspected. Audit/plot/probe source is supplied in this directory; the full Blender source tree is available via the source pointers rather than copied into this small evidence bundle.

## Reproduce on another machine

Set `REPO_DIR` to the project checkout and `AUDIT_DIR` to a writable copy of this evidence directory. Keep the original `.blend` read-only if desired. The audit accepts both paths as CLI arguments and never saves the blend file.

```bash
REPO_DIR=/path/to/rocket-planer
AUDIT_DIR=/path/to/01_geometry
sha256sum "$REPO_DIR/Turbojet/03_turbojet_concept.blend"
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
blender --background --threads 2 --factory-startup --python-exit-code 1 \
  --python "$AUDIT_DIR/audit.py" -- \
  --blend "$REPO_DIR/Turbojet/03_turbojet_concept.blend" \
  --out "$AUDIT_DIR" > "$AUDIT_DIR/blender_audit.log" 2>&1
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
blender --background --threads 2 --factory-startup --python-exit-code 1 \
  --python "$AUDIT_DIR/rim_probe.py" -- \
  --blend "$REPO_DIR/Turbojet/03_turbojet_concept.blend" \
  --out "$AUDIT_DIR/rim_weld_probe.json" > "$AUDIT_DIR/rim_probe.log" 2>&1
TURBOJET_FLOW_AUDIT="$AUDIT_DIR/turbojet_flow_audit_recheck.json" \
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
blender --background --threads 2 --factory-startup --python-exit-code 1 \
  --python "$REPO_DIR/Shared/Blender/verify_turbojet_flow.py" \
  > "$AUDIT_DIR/blender_flow_recheck.log" 2>&1
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
python "$AUDIT_DIR/plot_boundaries.py" --audit-dir "$AUDIT_DIR"
sha256sum "$REPO_DIR/Turbojet/03_turbojet_concept.blend"
```

Plot dependency: Python with Matplotlib and NumPy. Blender audit dependencies are bundled `bpy`, `bmesh`, `mathutils`; no network, paid API, external mesher or engine simulator is required. Commands are sequential so concurrent processes do not exceed the requested 2 CPU-thread budget for this audit.

`rim_weld_probe.json` retains tolerance sensitivity (1e-6, 1e-5, 1e-4, 1e-3 mm). The authoritative final audit uses 1e-4 mm for analysis-only vertex welding. Raw topology is always retained separately; source geometry is never repaired in-place.

## Requested local corrected variant

The original file remains unchanged. [create_corrected_variant.py](create_corrected_variant.py) makes one exact Boolean difference on `Radial_diffuser_return_path_outer` using a 32-sided cutter from (214,0,173) to (214,0,185), radius 3.2 mm. It changes no other object geometry/normals, verified by before/after/reopened fingerprints. The only added scene scope property is `C3 local fuel clearance repair ONLY; not whole-engine verification`.

- Derived artifact: [C3_local_fuel_clearance.blend](corrected_variant/C3_local_fuel_clearance.blend).
- Snapshot SHA-256: `bdf6aa250309b77f3f68e3e2fbf6dc84f057f31976bced4c83e860defb4cb900`. Blender reruns may change binary-file metadata, so also use the supplied geometry fingerprints and regression results.
- [variant_change_audit.json](corrected_variant/variant_change_audit.json): original hash preserved, only target geometry/normal fingerprint changed, object count/names unchanged, saved variant reopened and checked.
- [test_fuel_lumen_clearance.py](test_fuel_lumen_clearance.py): independent saved-file regression, original fails the two clearance conditions, variant passes all 8 conditions. Source was written and expected failure observed before the repair script was implemented.
- [verify_existing_flow_variant.py](verify_existing_flow_variant.py): redirects only the `concept_paths.engine_path` input resolver in memory, then runs the unchanged original 17-check source via `runpy`. No project source is edited.
- [fuel_lumen_obstruction_probe.json](fuel_lumen_obstruction_probe.json): original off-seam three-point and short-segment evidence, y=0 coplanar and y<0 cutaway controls.
- [fuel_lumen_before_after.png](fuel_lumen_before_after.png), [SVG](fuel_lumen_before_after.svg), [plot source](plot_fuel_before_after.py): actual saved triangle-plane intersections at x214, before/after. The shaded shroud material is interpolated between actual section boundaries; this is not a CFD result.

With `REPO_DIR` and `AUDIT_DIR` set above, run sequentially:

```bash
# Expected failure (exit 1): original local fuel clearance is not satisfied.
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
blender -b -t 2 --factory-startup --python-exit-code 1 \
  --python "$AUDIT_DIR/test_fuel_lumen_clearance.py" -- \
  --blend "$REPO_DIR/Turbojet/03_turbojet_concept.blend" \
  --out "$AUDIT_DIR/corrected_variant/regression_original_expected_fail.json"

OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
blender -b -t 2 --factory-startup --python-exit-code 1 \
  --python "$AUDIT_DIR/create_corrected_variant.py" -- \
  --blend "$REPO_DIR/Turbojet/03_turbojet_concept.blend" \
  --out "$AUDIT_DIR/corrected_variant"

OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
blender -b -t 2 --factory-startup --python-exit-code 1 \
  --python "$AUDIT_DIR/test_fuel_lumen_clearance.py" -- \
  --blend "$AUDIT_DIR/corrected_variant/C3_local_fuel_clearance.blend" \
  --out "$AUDIT_DIR/corrected_variant/regression_corrected_pass.json"

OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
blender -b -t 2 --factory-startup --python-exit-code 1 \
  --python "$AUDIT_DIR/verify_existing_flow_variant.py" -- \
  --blend "$AUDIT_DIR/corrected_variant/C3_local_fuel_clearance.blend" \
  --verifier "$REPO_DIR/Shared/Blender/verify_turbojet_flow.py" \
  --out "$AUDIT_DIR/corrected_variant/existing17_corrected.json"

OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
blender -b -t 2 --factory-startup --python-exit-code 1 \
  --python "$AUDIT_DIR/audit.py" -- \
  --blend "$AUDIT_DIR/corrected_variant/C3_local_fuel_clearance.blend" \
  --out "$AUDIT_DIR/corrected_variant/mesh_audit"

OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
python "$AUDIT_DIR/plot_fuel_before_after.py" --audit-dir "$AUDIT_DIR"
```

This derived file resolves only the demonstrated local fuel-lumen intrusion. It retains the intentional half cutaway, unresolved assembly/body intersections, original illustrative rotor normals, and all original missing engineering inputs. It is not a full-engine, 360-degree, CFD-ready, operational or fabrication-validated design.

Final bundle consistency check (24 checks at this snapshot):

```bash
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 \
python "$AUDIT_DIR/verify_bundle.py" \
  --blend "$REPO_DIR/Turbojet/03_turbojet_concept.blend" \
  --audit-dir "$AUDIT_DIR"
```

The expected original regression failure is a documented defect reproduction, not an omitted test failure. The corrected local regression and both original/corrected 17-line checks pass, with the limited scopes stated in their JSON outputs.
