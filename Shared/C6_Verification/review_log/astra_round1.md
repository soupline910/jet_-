# Astra-high preliminary review, round 1

Final acceptance is pending the final frozen packet. All 28 snapshot hashes matched. Three actionable findings follow; none asserts that absent experiments or hardware inputs are themselves defects.

## ASTRA-R1-001 — MEDIUM: Unexecuted verification is given incompatible resource/tool/missing-input causes

Locations: Valveless/C6_Verification/geometry/mesh_readiness.json:11 /actual_3D_CFD_mesh/execution; Valved/C6_Verification/geometry/mesh_readiness.json /actual_3D_CFD_mesh/execution; Turbojet/C6_Verification/geometry/mesh_readiness.json /complete_gas_metal_partition; Valveless/C6_Verification/REPORT_KO.md:16; Turbojet/C6_Verification/REPORT_KO.md:19

Evidence: The frozen geometry files label actual target meshes and full gas-metal partitions NOT_RUN_RESOURCE, but their reasons list unfinished topology/partition/BC preparation and absence of a performed mesh, with no measured denial, cost range, or exhausted budget. Pulse reports label the same target mesh TOOL_BLOCKED. Turbojet GCI and GCL rows label absent successful upstream calculations/unperformed fixed-vs-moving verification MISSING_INPUT. The common report correctly says supplied CAD exists; the resource snapshot reports only 454.546 of 7200 solver seconds used. This finding does not require spending the unused solver budget or claim that full 3D is affordable.

Impact: Readers cannot distinguish a demonstrated resource limit, unavailable adopted tool, unfinished analyst work, and absent hardware input, or identify the correct resume prerequisite. Clauses 35-36 require scoped terminal reasons; blanket terminal labels can conceal unperformed verification.

Fix: Give each such node a consistent execution state and explicit typed blocker/dependency. Where a real tool is unprepared, identify the tool and attempted route. Where an analysis is simply unperformed, state that fact and the campaign-scope decision without implying measured resource exhaustion; if NOT_RUN_RESOURCE is retained, document the actual constrained resource/allocation and evidence. Distinguish missing generated verification artifacts from missing user/hardware inputs. Synchronize engine tables, geometry readiness, and final DAG. No new heavy job is required to correct the report.

## ASTRA-R1-002 — MEDIUM: Restart first-segment waveform result claims twice its actual physical window

Locations: Valveless/C6_Verification/postprocess/native_tube/tube_simplewave_n100_restart_summary.json /claim_scope; Valveless/C6_Verification/reproduce/native_tube_postprocess.py:104; Valveless/C6_Verification/REPORT_KO.md:26

Evidence: The referenced completed summary contains saved_times=101, final_time_s=0.0002, expected_final_time_s=0.0002 and numerical=PASS, but claim_scope says "0.4ms fixed-mesh mathematical verification". write_reports.py promotes that summary to the TUBE_SIMPLEWAVE_N100_RESTART_SUMMARY PASS node. This is the 0-0.2ms first segment, whereas the distinct 100+100 versus continuous restart comparison fails at 0.4ms.

Impact: The PASS node overstates evaluated time coverage and is easy to confuse with the correctly reported FAIL of restart equivalence. This does not invalidate the separately reported continuous-run 0.4ms waveform results.

Fix: Preserve the original summary as historical evidence, issue a correction or regenerated version with actual start/end time and a SEGMENT1_WAVEFORM identity, and generate claim_scope from the analyzed time window. Explicitly say that this row assesses first-segment waveform/storage only and does not assess restart equivalence. Retain the separate restart FAIL unchanged.

## ASTRA-R1-003 — LOW: Pulse geometry audit scope copies Turbojet BVH counts

Locations: Valveless/C6_Verification/geometry/mesh_readiness.json:32 /self_intersection_audit/scope; Valved/C6_Verification/geometry/mesh_readiness.json /self_intersection_audit/scope

Evidence: Both engine-specific self_intersection_audit entries say "All154/145 Turbo fluid BVH pairs classified" while linking their own local intersection_classification.json. Those counts belong to the Turbojet fluid candidates, not to these pulsejet audits.

Impact: The engine-level evidence manifest has an inaccurate scope description and obscures what was actually checked for each pulse candidate.

Fix: Generate each scope from that engine's candidate/pair coverage and limitations. Link the Turbojet complete-pair audit separately only if it is intended as shared contextual evidence.

The principal engine-performance limitations and historical failures are reported honestly. The source-h addendum is explicitly versioned and preserves the prior result. This review does not certify hardware, experimental validity, or error-free analysis.
