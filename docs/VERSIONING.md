---
type: "Reference"
title: "Versioning"
description: "Release version source, increment rules and automation for this repository."
status: stable
tags:
  - documentation
  - versioning
sources:
  - id: readme-preview
    resource: ../README.md
    title: README deliverable preview
  - id: version-file
    resource: ../VERSION
    title: Machine-readable repository version
generated:
  by: codex/gpt-6.1-sol
  at: 2026-10-24T20:56:42.122Z
stale_after: 2027-01-18T00:00:00Z
---
# Versioning

Version `0.1.6` (2026-11-26): Match workflow model names against the rendering
server's own `/object_info` catalogue before a job is sent, so Windows-authored
names reach a Linux ComfyUI, and report a genuinely absent model once per run
instead of once per queued job.

Version `0.1.5` (2026-10-24): Add a dated historical spaceship output preview with retained asset provenance; no new render or current-quality claim.

Version `0.1.4` records OKF lifecycle, tags, provenance, code sources and review
deadlines in every documentation concept and adopts house profile 1.1.0, which
warns when provenance, runbook sources or review deadlines are missing. No
document is marked verified. This documentation-only change has no user-facing
changelog entry.

A repository coordination version is stored in the root `VERSION` file.

Every completed change should update the project version once, including changes made directly on the default branch. Use patch/subversion increases for ordinary changes, minor increases for larger compatible changes, and reserve major increases for intentional breaking or owner-approved releases. Use conventional unpadded numeric versions where the existing project format permits it.

Canonical version source: [`VERSION`](../VERSION). Keep this file as the agent-facing explanation of that source; do not create a competing version field when release automation already owns the version.

Projects without a website still maintain version information in the repository so future tooling can discover it. For this project the initial repository coordination version is `0.1.0`; bump the root `VERSION` file with the same change when the project changes.

