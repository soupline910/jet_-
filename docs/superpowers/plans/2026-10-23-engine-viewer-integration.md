# Engine Viewer Integration Implementation Plan

> **For agentic workers:** Execute the authorized task inline; preserve the scientific review packages.

**Goal:** Add both pulsejet designs to the existing Turbojet Three.js viewer and commit the review packages to GitHub.

**Architecture:** Build a checked model catalog from existing GLB/Blender manifests. Embed models into a single offline Three.js application, retain the old C3 application as a separate generated page, and publish large immutable raw results as hash-checked split archives.

**Tech Stack:** Three.js0.186.1,esbuild0.28.2,Node,Python3.12,Playwright/Chromium,Git.

**Spec:** `docs/superpowers/specs/2026-10-23-engine-viewer-integration-design.md`

## Global Constraints

- No change to C5 model/calculation bytes or scientific gate results.
- Display coordinates in metres and dimensions in millimetres.
- Preserve C3 fuel/air-path viewer access.
- Commit/push only the intended repository; no force push or credential disclosure.

## Review Focus

- Switching engines must dispose old scene resources and restore each engine's selected candidate/state.
- Compare view must show all three engines without clipping on desktop and mobile.
- C3 fallback roles and prescribed reed lift must be explicit.
- Downloads must match saved GLB bytes and offline HTML must load without external requests.
- Restored raw files must match original hashes and unmodified C5 manifests.

## Tasks

- [x] Preserve/rebuild legacy C3 page; generate catalog and unified offline assets.
- [x] Implement engine controls, comparison placement, fit-to-view, selection and downloads.
- [x] Add split raw-data packaging and safe restore/verification commands; preserve local originals.
- [x] Verify actual browser states/downloads/mobile and inspect screenshots.
- [x] Stage intended files, inspect sizes and diff, commit/push and read back remote commit/files.

Verified payload commit: `8f25ed8854bb1af2694625ed3cc6042152e60355`. Remote main matched local HEAD, and four files fetched through the GitHub connector matched their Git blob hashes. Read-back record: `Shared/ReviewData/github_readback.json`.
