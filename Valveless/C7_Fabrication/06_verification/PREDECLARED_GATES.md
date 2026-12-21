# C7 independent verification contract

Declared 2026-10-30 before any C7 master, drawing, BOM, pattern or export was present.
The only C7 input inspected at declaration was `00_basis/BASELINE.json`.
This checker owns neither the design nor the manufacturing process. It may accept a
nominal body definition while the functional/hot-engine release remains blocked.
No test below guarantees physical quality, thrust, safe operation or life.

The immutable reference is HEAD `4074f119b0a5ab248ac49bd7eab3a0234c9f9a41`.
C1–C6 and ThreeJS are read-only. Numerical inputs default to nominal design choices;
`null` means unknown. A real part dimension is measured only when a measurement
method, instrument, date, specimen and uncertainty are linked.

## Numerical limits fixed before observing outputs

These limits test digital consistency; fabrication tolerances require an explicit
process/material decision. They are not certified process capability or allowances.

| ID | Quantity | Acceptance limit | Reason |
|---|---|---|---|
| NUM-01 | Master/STEP dimensional or joint closure | 0.0001 mm absolute | 0.1 µm is generous against exact analytic doubles/OCC tolerance yet 10,000 times below a 1 mm wall. It catches unit and placement mistakes. |
| NUM-02 | BLEND/GLB matched world coordinate or bbox | 0.001 mm absolute | 1 µm accommodates float32 storage near 1.4 m and is 0.1% of a proposed 1 mm wall. Do not fit scale/rotation/translation to obtain agreement. |
| NUM-03 | Exact STEP vs analytic area/volume | 1e-6 relative, with 1e-4 mm² / 1e-5 mm³ absolute floor | Roundoff allowance for analytic BRep integration; the reference includes explicitly modelled holes, trims and closures. |
| NUM-04 | Tessellated vs STEP area/volume | 0.002 relative | 0.2% allows the declared circumferential/bend discretization. Report actual error; never substitute for wall or contact checks. |
| NUM-05 | Tessellation chord deviation | 0.025 mm maximum | 25 µm bounds digital faceting below 2.5% of a proposed 1 mm wall. Derive the bound from actual segment counts/radii; volume agreement alone is insufficient. |
| NUM-06 | Printed dimension vs nominal | half the last displayed digit, plus 0.0001 mm | Explicit display rounding. A 0.1 mm label allows 0.05 mm. Chain closure uses the sum of each label's half-digit limit; retain full precision separately. |
| NUM-07 | DXF/SVG pattern edge/arc vs analytic | 0.1 mm absolute for paths/lengths, 0.01° for arc angle | Cut-path consistency at 1:1; seam/trim/kerf allowances must be separate, explicit values. No allowance may silently alter nominal gas dimensions. |
| NUM-08 | PDF cut-template scale | 0.1% and 0.1 mm over a 100 mm check bar | Vector-page unit/print-scale verification. Assembly/detail views may have another labelled scale. A print dialogue is not a calibrated printer. |
| NUM-09 | Solid intersection/gap classification | 0.0001 mm linear; 1e-5 mm³ common-volume diagnostic floor | Intended butt interfaces must coincide within NUM-01. Any finite intentional overlap needs a named weld/fit model. Values below kernel resolution remain ambiguous, not proof of no overlap. |
| NUM-10 | Independent arithmetic | relative 1e-10; length floor 1e-7 mm | Algebraic self-check precision only, not physical precision. |

No limit is relaxed after seeing a failure. A justified design or contract revision
is separately dated, preserves the original failure and triggers all affected checks.

## Required evidence and gates

| Gate | Acceptance criteria | Failure severity |
|---|---|---|
| BASIS | Every baseline SHA matches. One versioned C7 parameter source identifies preserved dimensions and every changed dimension/material/thickness. Mission/fuel responses carry their provenance and unresolved values stay null. | BLOCKER for source change; MAJOR for missing provenance |
| DIMENSION | Overall envelope and origin/datum; X stations; both mouth centres and normals; chamber/inlet/tail inner diameters and outer diameters; all transition lengths; U centreline radius/angle; sheet normal thickness; branch openings/protrusions; lengths/tolerances are dimensioned. No contradictory duplicate dimension. | MAJOR |
| VIEWS | Assembly orthographic views, an isometric view and labelled sections show every gas-path segment and body part. Detail views expose both tapers, return bend, every port, cap/plug, mount and weld seam. Hatching does not conceal holes. Part numbers and section/view references resolve. | MAJOR |
| PARTS | Master/STEP/BLEND/GLB physical-solid membership matches the part ledger by stable part ID and quantity. Fluid and presentation objects are explicitly excluded from physical counts. One intentional solid per manufactured unit unless a documented compound is necessary. | MAJOR |
| EXPORT | Fresh process opens each native/export file; STEP units and GLB metres are proved from readback. Apply node/instance transforms and the recorded glTF axis conversion once. Compare full part geometry, not just thumbnails or object count. Use the same frozen source SHA. | MAJOR |
| FLAT | Cylinder at declared neutral radius has width 2πRn and axial height L. Cone has slant s=sqrt(h²+(R-r)²), sector radii sR/(R-r), sr/(R-r), and angle 2π(R-r)/s; arc lengths recover both circumferences. A straight frustum formula is not a torus development. Segmented bends require segment count, mitre planes, end profiles, seam/trim/kerf allowances and weld order. | MAJOR |
| THICKNESS | Distinguish radial from sheet-normal thickness. For a straight cone r(x), normal thickness = radial difference / sqrt(1+(dr/dx)²). A nominal 1 mm sheet cannot be represented as 1 mm radial difference on a slope. Junction trim/offset and resulting gas-path deviations are quantified. | MAJOR |
| SOLIDS | Each physical BRep is valid, closed and has positive volume; gas is continuous. Check every solid pair and expected interface; contact, common volume, gaps and intended welds are classified. No extra metal end cap at either open mouth. Computational fluid caps are not manufactured plates. A finite mesh sample cannot prove complete partition. | MAJOR; BLOCKER if a closed mouth is misrepresented as an operating engine |
| CENTRELINE | Every quoted path length identifies its exact endpoints and whether it is a straight X distance, bend centreline arc, inner-wall length or acoustic equivalent. U length is πRc at 180°. C5 and C7 comparisons label nominal design vs computed mesh vs real measurement. | MAJOR |
| BOM | Every physical master part and all required purchased systems appear once with quantity/unit, revision/drawing, material/specification, thickness, source/availability status and release status. Separate cold blanking parts from an operational injector. List weld consumables/process, joints, mounts/isolators, fuel supply/valves/regulation, ignition, starter, power/control, instruments and fittings as defined or unresolved. No invented supplier certification or price. | MAJOR |
| CALC | Recompute lengths, volumes, areas, nominal mass from declared density, bend parameters and flat patterns with separate formulas. Thermal/stress/expansion calculations state assumptions and applicability; no room-temperature material property becomes a hot allowable. | MAJOR |
| DOCUMENT | Links resolve and refer to current files/hashes. PDF dimensions/callouts agree with the frozen source and BOM; inspect PDF vector coordinates and rendered legibility. All sheets have ID/revision/unit/scale/status; 1:1 cutting pages include a scale bar and print instruction. | MAJOR |
| HOT-FUEL | Actual fuel identity, delivery state, supply pressure/flow, nozzle model/flow-pressure curve/spray data or validated gas injector; regulator/valve/line ratings, shutoff and leakage criteria. | HOT_MISSING_INPUT |
| HOT-LOAD | Pressure/thermal cycles, actual material/product form/certification, temperature-dependent allowables, oxidation/creep/fatigue limits, welded-joint definition and qualified weld/inspection evidence; restraints and thermal growth. | HOT_MISSING_INPUT |
| HOT-FUNCTION | Defined mission acceptance, measured/validated reactive loss and heat-release coupling, self-sustained hot-cycle evidence, thrust/consumption/temperature/pressure/noise measurements, acceptance uncertainties and repeatability. | HOT_MISSING_INPUT |

The HOT gates remain separate from nominal body geometry and documentary completeness.
An honest `MISSING_INPUT` passes disclosure, not function. Doable cold/body CAD should
continue while these inputs are pending. The release vocabulary is
`NOMINAL_BODY_DEFINITION_VERIFIED`, `FABRICATION_PROCESS_UNRELEASED`, and
`FUNCTIONAL_HOT_ENGINE_UNRELEASED` unless separately supported.

## Findings format and independence

Findings use `C7-IV-NNN`, severity (`BLOCKER`, `MAJOR`, `MINOR`, `OBSERVATION`),
the gate, exact evidence path/field/page, implication, required fix and recheck
status. Producer responses are recorded; the independent verifier reruns the
affected parser/calculation before closing a finding. `NOT_ASSESSED` and
`MISSING_INPUT` are not PASS. Source absence is distinct from a check not performed.

The verifier may use the same installed CAD kernel or Blender binary to read a
file but does not import the producer's builder or validation functions.
Independent formulas, parsing and comparison code live in this directory. A
shared-kernel readback is identified as such, not independent-kernel proof.
Heavy Blender/meshing/FEA jobs require the root resource queue; lightweight
parsing and analytic computations do not. No staging, commit or push is authorized.
