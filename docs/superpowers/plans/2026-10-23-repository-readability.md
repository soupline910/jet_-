# Repository Readability Implementation Plan

> Execute the authorized repository cleanup inline; preserve scientific evidence and publish to the existing GitHub repository.

**Goal:** Center navigation on three engines and separate the maintained viewer into `ThreeJS/`.

**Architecture:** Consistent root/engine READMEs, canonical viewer directory with two compatibility files at the old path, and a small navigation/preservation audit.

**Tech Stack:** Markdown, Python, Three.js0.186.1, esbuild0.28.2, Git.

**Spec:** `docs/superpowers/specs/2026-10-23-repository-readability-design.md`

## Global Constraints

- Keep all C5/P5 files and scientific verdicts byte-identical.
- Keep engine directory spelling/case and model coordinates unchanged.
- Old Python validation imports must continue to work.
- Publish to the existing authorized GitHub main without force pushing.

## Review Focus

- New and existing reader links must reach actual files after the move.
- Root ThreeJS build and QA must resolve the repository at the shallower depth.
- Old C5 validation must use the canonical parser through a forwarding shim.
- Historic viewer snapshots and historic commit evidence must stay labelled and immutable.
- Three engine entries must expose the latest Blender/drawings/report consistently.

## Tasks

- [x] Move maintained viewer and update build/QA paths; add compatibility shim and notice.
- [x] Rewrite root and engine entry pages, central viewer README and supporting index.
- [x] Check local links, parser compatibility, existing browser QA and C5 preservation.
- [x] Refresh publication hashes, commit/push and read back GitHub main.

Ruling: use existing browser and C5 verification rather than new tests for Markdown edits. File moves require the existing runtime and path checks. The user's authorization to reorganize and publish persists; no additional design permission is needed.

Execution: existing browser QA passed 25 native states/40 checks/4 downloads at the new canonical location. Navigation and C5 preservation are recorded in `Shared/Repository/`. Historical scientific packages were not rewritten.

Published payload commit: `c86d340d0b27f72982a25c8afe11889dd2405342`. GitHub main matched that commit; six remote README/build-manifest blobs matched local Git objects. Final review P2 reproduction paths were corrected and checked. Receipt: `Shared/Repository/github_readback.json`.
