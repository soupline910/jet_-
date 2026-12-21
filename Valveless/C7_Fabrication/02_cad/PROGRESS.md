# CAD ledger — plan: 02_cad/CAD_PLAN.md

2026-10-30: Root froze master SHA256
`5adbf2ca6ae907b9981a5b7ec6bb808f1223be3f0bb75e996c4f7e158dfb1447`,
revision C7-VL-MC-S1-R0. Root authorizes implementation inside this shared
02_cad scope; heavy CAD/Blender execution stays on root's serial queue.

Ruling: use confirmed P001–P008 IDs without the draft V7 prefix — the frozen
master owns the BOM map — downstream IDs remain consistent.

Ruling: model the single continuous mandrel return specified by master, not the
draft half-shell alternative — this preserves the frozen construction choice;
availability and forming qualification remain unresolved as stated by master.

Ruling: do not generate a physical stand from the support concept — master has
no complete fixture dimensions or loads — a dimensioned fixture remains pending.

Task 1 started: public parameter/drawing-feature contract tests written before
the adapter implementation. Tests will be run in the next execution call.

Task 1 complete: 6/6 standard-library unittest contract tests pass. Pytest was
unavailable; tests were converted to unittest without adding dependencies. Red
and green logs remain under logs.

Task 2 R0: queued root geometry job had 5/6 pass, one strict absolute fluid-volume
failure. Original code/tests/job receipt retained under failed_attempts/geometry_R0.
Diagnostic proved OCCT's default non-adaptive volume overload returned
8034031.33928914 mm³; adaptive epsilon1e-12 returned8034030.722300603 mm³,
within8.8e-8 mm³ of independent analytic8034030.722300691. P001 showed the
same fixed-integration effect. Geometry and acceptance gates did not change.

Ruling: use explicit OCCT adaptive exact-surface volume integration at relative
epsilon1e-12 for catalog/readback volume properties — trimmed cylindrical
intersection needs it — cost is small extra integration time. The original
strict1e-5 mm³ test remains; R0 failure is retained, not regraded.

Task 2 R1: adaptive-volume regression test written and observed fail on missing
helper, then helper added. Awaiting queued R1 run and exporter integration.

Root job CAD_TESTS_ADAPTIVE_R1:18/18 pass in18.038s under old1mm master.
Root's historical run ID R1 refers to code correction, not the later master R1.
R0 source bindings/tests are preserved under history/R0_1mm_contract, root's
01_parameters/history and full07_release/history/C7_R0_before_mass_priority_change.zip.

2026-10-30: root froze master revision C7-VL-MC-S15-R1, SHA256
8ca402aa73bad6076f3a043d9ae8d182d15407c93b94ac2c8b6397743f480146.
Main P001–P006 normal thickness is1.5mm; gas path and P007/P008 positions unchanged.
User excludes engine mass from the selection objective. This is a provisional
fabrication-first candidate, not a demonstrated performance/hot-life optimum.
Current bindings and frozen expectation fixtures updated explicitly; no physical
construction algorithm changed. Independent expected mass5.3792347391469475kg
is reported for bookkeeping only, not selection.

Root CAD_TESTS_MASTER_R1:19/19 current-master tests passed. Root
CAD_GENERATE_MASTER_R1 completed in39.808s, peak RSS696168KiB; every physical
part and saved STEP readback passed. Analytic metal volume689645.479377929mm³;
nominal mass5.37923473914685kg; complete-fluid volume8034030.722300603mm³.

Root BLENDER_BUILD_R1 and BLENDER_REOPEN_R1:4 roles saved and freshly reopened;
physical8, presentation8, closed-fluid1, open-wall+mouth-faces3 meshes. Producer
GLB decoder matches every oriented source triangle within0.001mm after the
recorded Y-up inverse. Original .blend files were not changed by readback.

Task 3: added separate analytic chord validator without modifying the executed
generator, its source hashes or mesh payloads. Four pure seam/sag/torus/rejection
tests observed RED then GREEN. Independent reviewer checked the proof/code,
while execution remains the producer's check, not independent execution.

Root CHORD_BOUND_R1:all roles pass. Worst conservative supporting-surface chord
bound including0.001mm export-coordinate budget0.008987696656315mm <0.025mm.
Service-socket boundaries use448 actual segments per curve, one closed360°cycle,
worst analytic curve-chord bound0.000113417870mm before export budget.

Ruling: label analytic facet/supporting-surface and explicit socket-edge chord
bounds precisely; do not claim a full finite trimmed-face Hausdorff proof — the
independent proof review agrees on that distinction — finite trim-region
Hausdorff remains NOT_ASSESSED, with the cost of that unproven stronger metric
stated explicitly. No numerical acceptance gate was relaxed.

Task 4: optional CPU preview renderer written, syntaxchecked and awaiting root
queue. It opens saved models, renders24samples at1400×800 and never resaves them.

PREVIEW_RENDER_R1 failed before rendering: installed Blender build has no
OpenImageDenoise support. Original renderer/job failure retained under
failed_attempts/preview_denoise_R1. Root requested a single-cause correction:
disable denoising; report records false explicitly. Geometry, saved Blender
files, camera, samples and dimensions are unchanged.

PREVIEW_RENDER_NO_DENOISE_R1 succeeded, source .blend hashes unchanged. Visual
QA found clipped white highlights that obscure the bore/cut detail. Root
approved a render-only AgX view transform with exposure−1.0. The successful but
overexposed trial images/script/report remain in failed_attempts/preview_overexposed_R1.
No geometry, saved source model, camera,24sample count or denoising setting changed.

PREVIEW_READABILITY_R1 completed in6.01s. Both actual final PNGs opened and
visually inspected: main geometry, both mouth rims and cutaway interiors are
readable; source .blend SHA values are unchanged. AgX/exposure−1.0 and disabled
denoising are explicitly recorded. No sample-count increase was needed.

CAD scope complete:19 current-master integration tests +4 analytic-bound unit
tests pass; exact STEP, Blender fresh reopen, full GLB triangles, analytic chord
bounds and final visual QA pass. cad_validation_summary.json checks that every
executed generator source SHA still matches generation_manifest.json. REPORT_KO
and README contain the artifact map/reproduction commands. Scope remains nominal
digital geometry; no fabrication-process or hot-engine approval is claimed.

02_cad frozen after final CAD file manifest creation for root packaging.
