# Independent C7 precheck

Review date: 2026-10-30. Scope: requirements, reference geometry and verification
readiness before the new body master is frozen. This is an early review, not a
finding that unfinished outputs have failed.

Nominal body CAD, part drawings, digital cut patterns and an honest unresolved
systems BOM can proceed. The supplied evidence does not yet support the claim
of a complete working engine, fabrication-process release or guaranteed quality.
Those claims depend on different inputs and measurements.

The inherited C5 main gas path is completely specified as a nominal analytic
layout: 112 mm chamber ID, 39 mm intake ID, 59 mm tail ID, 90 mm U centreline
radius, and 2152.7433388230816 mm inlet-mouth to tail-mouth centreline length.
Independent integration gives 8,033,902.9195831 mm³ for its six main segments,
excluding the service-lumen Boolean union and cap. This value is not the saved
faceted gas mesh volume or a physical measurement. See
[independent_reference_results.json](independent_reference_results.json).

Six baseline SHA checks and twelve arithmetic self-checks passed in a fresh
`python independent_reference.py` execution. No C1–C6 or ThreeJS file was changed
by this verifier. This checksum receipt covers the six declared baseline files;
it is not a claim that a full repository preservation inventory has been checked.

| Finding | Scope/severity | Evidence | Required closure |
|---|---|---|---|
| C7-IV-001 | Functional hot release / BLOCKER | C5 `combustion_thermal.fuel.identity=null`, absent atomizer characteristics; C6 `VALVELESS_HOT_AUTONOMOUS` and `VALVELESS_THRUST_LIFE` are `MISSING_INPUT` | Obtain actual fuel/delivery and operating requirements, an operational supply/injection/ignition definition, validated hot-cycle and performance evidence; retain a visible unreleased status meanwhile. |
| C7-IV-002 | Fabrication-process release / MAJOR | C5 thermal material properties are constant-property diagnostic choices; C6 actual hardware FE/thermal stress/life is `MISSING_INPUT` | Freeze actual material/product form, tolerances, forming route, joints, weld process/inspection, restraints and applicable pressure/temperature cycles. Nominal CAD can precede these decisions but cannot certify them. |
| C7-IV-003 | Provenance / OBSERVATION | No measured specimen, instrument or uncertainty in the supplied sources | Label nominal, mesh-derived, literature and measured values separately. Do not replace missing measurements with fictitious values. |
| C7-IV-004 | Thickness convention / MAJOR design decision pending | A 1 mm radial cone gap gives 0.8866977509 mm intake and 0.8616879874 mm rear normal thickness | If 1 mm sheet is selected, use true normal thickness and a defined neutral surface/trim/joint convention; quantify all changes from the inherited gas path. Verify after the master is frozen. |

C7-IV-001 and C7-IV-002 block their stated release scopes; they do not block a
reviewable nominal body package. The root is collecting fuel and mission answers.
No substitute fuel, thrust target, allowable stress, nozzle or price was invented
by this verifier.

The numerical and document requirements were fixed in
[PREDECLARED_GATES.md](PREDECLARED_GATES.md) and
[predeclared_gates.json](predeclared_gates.json) before seeing the new C7 outputs.
Independent GLB and STEP readers include corruption-sensitive mathematical
self-checks. Fresh BLEND reading awaits the root resource queue. Full body,
solid-contact/partition, drawing/BOM, pattern and PDF audits remain
`NOT_ASSESSED` until their actual frozen outputs are available.
