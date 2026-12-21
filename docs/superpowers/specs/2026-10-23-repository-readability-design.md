# Repository readability design

Goal: make Turbojet, Valveless and Valved the primary GitHub navigation, and separate the maintained Three.js application.

Chosen structure: retain the three engine directories and their published C5/P5 evidence unchanged. Put the maintained viewer, sources, assets, build and QA in root `ThreeJS/`. Main READMEs share a model → drawings → report → calculations/verification sequence. The root page uses three engine preview cards and a separate small viewer section. Original concept descriptions remain in collapsed historical sections. Supplementary CAD and reproduction instructions move behind a supporting-document index.

Alternatives: a documentation-only index would leave the maintained viewer under Turbojet; moving every historical C5 viewer would alter audited packages and their reproduction paths. Neither fits the combined readability and preservation goal as well. This choice is an implementation decision under the user's request, not a separate approval claim.

Compatibility: the old Turbojet/ThreeJS path contains only a move notice and Python validation forwarding shim. No maintained JavaScript, HTML or GLB remains there. C5-local viewers stay as historical, hash-checked reproduction snapshots, and are labelled as such in the central viewer README. Do not rename the engine folders: case-sensitive paths are already published.

Verification: validate local links/images in the entry pages, confirm the historical validation import still works, rebuild from the new location and exercise all 25 model states with existing browser QA, check unchanged C5 manifests and publication coverage, update the root file hashes, then commit/push and read back GitHub main. No new physical engine calculation or performance claim is required.
