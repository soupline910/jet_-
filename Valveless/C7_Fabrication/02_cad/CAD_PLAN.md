# C7 CAD implementation plan

Goal: create regenerable, exact nominal CAD and verified neutral/visual exports
from the root-owned frozen C7 master. Implement entirely within `02_cad`.

Architecture: a parameter adapter produces part specifications and drawing
features; an OpenCascade builder creates local exact solids; an exporter writes
separate/named assembly STEP and tessellated SI payloads. A separate Blender
script saves full360, cutaway and gas-domain scenes and exports GLB. Independent
readbacks validate the saved artifacts.

Tech stack: Python, CadQuery 2.7, OCP 7.8, Blender 4.3.2, standard JSON.
Contract: [CAD_CONTRACT.md](CAD_CONTRACT.md). Root master is authoritative.

## Frozen master decisions

- [x] Confirm part IDs and bend process/part split.
- [x] Confirm cone thickness convention and end preparation.
- [x] Confirm service feature/cap geometry and whether other ports are present.
- [x] Confirm any root gap, bevel and material/process information to model.
- [x] Receive frozen master path, schema and SHA256.

## Implementation and validation

- [x] First define failing geometry-contract tests for preservation of main
  diameters, axial stations, U orientation, cone wall convention and service cap.
- [x] Build parameter adapter with no physical fallback values.
- [x] Implement exact local cylinders, cones and hollow torus, plus explicit
  service-feature cuts and separate cap from the frozen master only.
- [x] Verify each physical solid analytically, then export local/assembled STEP
  and named compound assembly without fusing the parts.
- [x] Generate `part_catalog.json` and `drawing_features.json` for root drawings.
- [x] Freshly read all STEP outputs; assert exact bounds, volumes and counts.
- [x] Generate tessellated SI payloads with exact-versus-faceted comparison.
- [x] On the root resource queue, create full360 physical Blender, separately
  labeled cutaway, distinct fluid/wall/cap roles and GLB from the same payload.
- [x] Freshly reopen Blender and GLB; check mesh geometry, transforms and units.
- [x] Report artifact paths, validation evidence and material limitations to
  root. Preserve failures. Do not claim fabrication or performance approval.

## Resource queue

Initial estimate, to be replaced with observed times: exact solids and STEP
roundtrips 1–3 minutes; Blender save/GLB export 1–2 minutes. Serial runs avoid
competition with root drawing/PDF/render tasks. Rendering is a separate queued
step. No heavy generation starts before root provides the frozen master and
queue authorization.

Current run ledger: [PROGRESS.md](PROGRESS.md). P001–P008 confirmed; one-piece
mandrel return and true normal1.5 mm body wall. Production root gap, stock kerf
and weld shrinkage remain null; nominal finished assembly is touching geometry.

Completed evidence: [cad_validation_summary.json](cad_validation_summary.json),
[REPORT_KO.md](REPORT_KO.md), and [PROGRESS.md](PROGRESS.md). Root observed exact
generation39.808s, final preview6.01s. All scheduled heavy work ran on root queue.
