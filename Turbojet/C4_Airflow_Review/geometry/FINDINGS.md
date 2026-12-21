# C4 geometry check of exact corrected C3

The marked solid compressor backplate does **not** close the stored compressor-to-combustor air route. No geometry correction is justified by this concern. Drilling the backplate would change the intended centrifugal-compressor architecture without fixing a demonstrated obstruction.

Source: `/workspace/rocket-planer/Turbojet/C3_Simulation/01_geometry/corrected_variant/C3_local_fuel_clearance.blend`, SHA-256 `bdf6aa250309b77f3f68e3e2fbf6dc84f057f31976bced4c83e860defb4cb900`. Blender 4.3.2. Source hash is unchanged. No source generator, repository, or blend edits were made. Inspections evaluate the actual stored triangles in world millimetres; object names and generator labels are not the test oracle.

## Measured arrangement

Axis X, radial centre `(y,z)=(0,90) mm`. Half-shells retain `y>=0`. Nominal radial ranges below describe the solid material, with small facet deviations documented in JSON.

| Object | Axial extent, mm | Solid radial range, mm |
|---|---:|---:|
| Centrifugal impeller backplate | 142–150 | 0–70 |
| Diffuser front shroud | 130–134 | 70–84 |
| Diffuser back shroud | 145–150 | 71–78 |
| Return outer wall | 134–220 | 84–87 |
| Return inner wall | 150–220 | 75–78 tapering to 38–41 |
| Combustor dome | 228–232 | 41–74, interrupted by real through-holes |
| Combustor outer liner | 232–390 | 70–74, interrupted by real through-holes |
| Combustor inner liner | 232–390 | 41–45, interrupted by real through-holes |

Air can leave the impeller circumferentially at `x=138`, cross radially from `r=68` to `r=81`, then travel aft outside the back shroud and backplate. It enters the expanding return plenum and then the dome holes at `r=58`. The chamber itself occupies approximately `r=45–70` between the liners. The opaque backplate would obstruct a straight axial route through `r=58`; that route is not how a centrifugal impeller discharges.

## Reproducible evidence

`inspect_air_path.py` opens the exact blend without saving; builds BVH trees from evaluated triangles of every physical mesh; casts finite segments; and checks waypoint material occupancy with three parity directions. All demonstrated routes stay in the retained positive-y half, away from the visual seam.

* One continuous route from the eye through a static interblade passage, radial outlet, return plenum, real dome hole beside the injector, and combustor chamber to `x=378` is material-free. Its conservative continuous surface-clearance lower bound is **1.2379 mm**.
* Four independent discharge-to-chamber routes through the four dome holes present in the retained half (hole centre azimuths −75°, −30°, 15°, 60°) are clear, with lower bounds **0.5808, 1.2424, 0.5776, 1.2439 mm**. Routes are offset 3° from the injector axis, outside the fuel tube, within the air hole.
* All sixteen retained liner holes are open: outer primary at `x=280`, inner primary at `x=285`, both dilution rows at `x=350`, each at the same four azimuths. Corresponding hole-axis-near radial routes have clearance bounds at least **2.0742, 2.0813, 3.5697, 3.0784 mm**, respectively.
* Return-plenum paths to the outer and inner secondary-air annuli have lower bounds **1.8978 and 1.5397 mm**. The outer path passes inside the fuel manifold ring before expanding to `r=81` aft of it.
* Negative controls hit the expected real walls: an axial line through the backplate, a line between dome holes, and radial lines through each liner between its rows. A constant-`r=81` path through `x=214` hits the fuel-manifold ring, demonstrating why that local obstacle needs a detour; it does not close the plenum.
* There is no intake-eye/blade overlap: clipping actual blade triangles to `75<=x<=100` gives maximum radius **30.899979 mm**. The eye's faceted inner-radius lower bound is **31.989034 mm**, leaving conservative radial separation **1.089056 mm**. All twelve eye/blade surface-overlap screens return zero candidates.

Clearance bounds use nearest-triangle samples at <=0.25 mm spacing and subtract half each spacing plus a 0.0001 mm numerical guard. Distance to a surface is 1-Lipschitz, so a positive bound covers each complete straight segment rather than only the sampled points. This is numerical geometric evidence, not an exact-arithmetic proof.

Run:

```sh
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 blender -b -t 2 --factory-startup --python geometry/inspect_air_path.py -- --out /tmp/c4-geometry-check
```

Outputs: `airflow_inspection.json` contains complete coordinates, surface hits, nearest-surface witnesses, radial sections, eye/blade checks, assertions and hashes. `meridional_y2_sections.json` contains actual section segments away from the seam. `blender_inspect.log` records the run. The script asserts each positive route and expected blocked control, eye/blade separation, and unchanged source hash.

## Limits relevant to interpretation

Open geometric routes establish connectivity only. They do not establish adequate air mass flow, pressure recovery, rotor motion clearance, stable combustion, injector atomization, temperature limits, thrust, or a working engine. The model leaves open secondary-air channels outside and inside the liners and aft of the chamber. Those allow geometric bypass; whether their pressure distribution and mixing are correct is unresolved by this conceptual mesh. The present evidence does not establish an unintended sealed wall or justify adding holes to the marked backplate or liner.
