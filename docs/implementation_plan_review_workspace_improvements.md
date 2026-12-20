# CareerCopilot - Review Workspace Improvements Plan

Last validated: 2026-04-11
Validation: Not validated locally; planning document only. This document defines an execution plan and parallel-work boundaries for future implementation.

## Purpose

This plan covers the existing-feature improvement workstream for CareerCopilot.

Included scope:
1. session history and full run-level browsing;
2. per-artifact reruns from stored context;
3. evidence-first Trust Check drilldowns;
4. improved export and apply UX, including DOCX and PDF in v1;
5. replacement of brittle priority-action heuristics with deterministic generic ranking.

Explicitly excluded from this plan:
1. job-description input friction and related setup-field UX changes;
2. new generated artifacts such as full tailored CV draft, keyword placement planner, story bank, and rerun diffing logic itself.

This workstream is the review-workspace and product-surface foundation. It turns the current backend-heavy app into a persistent, inspectable workspace.

## Locked Decisions

The following product decisions are fixed for this plan:
1. run browsing starts at full run-level granularity, not session-level only;
2. DOCX and PDF exports are part of v1 of the improved export surface;
3. this workstream owns the substrate that new-feature work will consume, but it does not implement those new features itself.

## Parallel Execution Contract

This document is written so one agent can work on the review workspace while another agent works on new authoring features under a separate plan.

### Agent ownership for this plan

This plan owns the following file groups and should be the only workstream that edits them during parallel implementation:

| Area | Files or directories this plan owns |
| --- | --- |
| Session and run persistence | `src/ai_cv_assistant/storage/session_store.py`, new run-index storage helpers, any run-metadata SQLite migrations |
| Session contracts | `src/ai_cv_assistant/schemas/session.py`, new review-workspace/run-summary schemas |
| Artifact hydration | `src/ai_cv_assistant/storage/artifact_store.py`, new typed artifact-loading helpers |
| Core workspace orchestration | `src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py`, new workspace-loading and rerun orchestration modules |
| Main app wiring | `src/ai_cv_assistant/ui/streamlit_app.py`, new history/workspace UI modules |
| Existing result rendering | `src/ai_cv_assistant/ui/render/sections.py` only for existing sections, history, Trust Check, export surfaces, and extension-slot wiring |
| Existing export surface | `src/ai_cv_assistant/ui/io/artifacts.py`, new serializer/export helpers |
| Existing-workspace tests | storage, orchestrator, and UI tests for history, browsing, reruns, Trust Check, exports, and priority ranking |

### Files this plan must not own

This plan must not introduce or modify the new-feature artifacts, prompts, or renderers owned by the separate new-features plan, except for the extension points defined in this document.

### Shared seam this plan must publish

This plan must provide the following stable seam so the separate new-features agent can work in parallel without editing review-workspace files:
1. `RunSummary` and `RunManifest` contracts for full run-level browsing;
2. a typed `ReviewWorkspaceSnapshot` or equivalent loader result that reconstructs persisted artifacts for one run;
3. an `EvidenceResolver` interface that can return best-available source excerpts for generated text;
4. an export-serializer registry or equivalent thin integration seam;
5. a UI extension slot in the rewrite/results surface so new feature panels can be mounted without that second agent editing `ui/render/sections.py`.

The new-features plan may consume those seams but must not redefine them.

## Product Goals

After this plan is implemented, the app should feel like a durable review workspace rather than a one-run generator.

Target user-visible outcomes:
1. users can browse all runs for a session from the start;
2. users can reopen any completed or warning-bearing run without rerunning the pipeline;
3. users can rerun only the artifact they care about while preserving last-known-good outputs;
4. Trust Check findings show what was flagged, why, and what source evidence supports or weakens the line;
5. exports are separated into debug artifacts and reusable application materials;
6. overview priority actions generalize cleanly to real users instead of relying on fixture-specific strings.

## Non-Goals

This plan should not:
1. redesign the setup/input form for pasted job descriptions;
2. add new generated artifacts such as tailored CV drafts or story-bank cards;
3. add job-tracking, auto-apply, or external platform integrations;
4. move business logic into `ui/`.

## Architecture Constraints

Implementation must preserve the existing repo shape:
1. UI collects input, triggers typed orchestrator actions, and renders typed outputs;
2. orchestration owns rerun semantics, run ownership, and result aggregation;
3. storage remains authoritative for persisted runs and artifacts;
4. typed contracts remain the unit of persistence and rendering;
5. warning-bearing artifacts remain visible rather than silently hidden.

## Workstream 1 - Full Run-Level Browsing Substrate

### Goal

Introduce a run-aware persistence and loading layer that supports browsing every run within a session from the start.

### Why this comes first

Per-artifact reruns, reopening past results, and rerun diffing all depend on a stable notion of a run beyond the latest `SessionState` pointers.

### Current constraints

1. `SessionState` stores only the latest artifact paths and no run inventory in `src/ai_cv_assistant/schemas/session.py`.
2. `SessionStore` supports create, get, and update, but not session listing or run listing in `src/ai_cv_assistant/storage/session_store.py`.
3. artifact persistence is already run-scoped on disk in `src/ai_cv_assistant/storage/artifact_store.py`, but the app has no typed run browser over it.

### Target state

The system should support:
1. listing sessions;
2. listing runs within a session;
3. loading a run manifest and reconstructing a typed snapshot for that run;
4. showing run status, timestamps, flow type, warnings, and artifact availability;
5. preserving the latest-session pointers for normal app behavior while also keeping a durable per-run ledger.

### Implementation plan

1. Add a run metadata model.
2. Persist one `RunManifest` per run under the run artifact directory.
3. Add indexed run metadata in SQLite for efficient browsing.
4. Add a `list_sessions()` API on `SessionStore`.
5. Add a `list_session_runs(session_id)` API on the new run-store layer.
6. Add a `ReviewWorkspaceSnapshotLoader` that reconstructs typed artifacts from a chosen run.
7. Add a derived display summary contract for the UI.
8. Keep `SessionState` as the latest-run pointer record rather than turning it into a full run ledger.

### Recommended contracts

Recommended new schema set:
1. `RunSummary`
2. `RunManifest`
3. `RunArtifactPointer`
4. `ReviewWorkspaceSnapshot`
5. `SessionSummary`

Recommended `RunManifest` fields:
1. `session_id`
2. `run_id`
3. `flow_key`
4. `status`
5. `started_at`
6. `completed_at`
7. `warning_count`
8. `artifact_paths`
9. `latest_result_metrics` such as ATS score and fit score when present
10. `error_message` if failed

### Storage design

Use a dual-record approach:
1. JSON `RunManifest` in the run artifact directory for portability and local inspectability.
2. SQLite run index for fast listing and filtering in the UI.

This keeps the run ledger queryable while preserving debuggable file-backed source of truth.

### File ownership in this workstream

Likely touched files:
1. `src/ai_cv_assistant/schemas/session.py`
2. new `src/ai_cv_assistant/schemas/workspace.py`
3. `src/ai_cv_assistant/storage/session_store.py`
4. new `src/ai_cv_assistant/storage/run_store.py`
5. `src/ai_cv_assistant/storage/artifact_store.py`
6. new `src/ai_cv_assistant/orchestrators/workspace_loader.py`
7. `src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py`

### Tests

1. session-list ordering and status filtering;
2. run-list ordering and run-manifest reconstruction;
3. snapshot hydration across full, ATS-only, interview-only, and cover-letter-only runs;
4. partial and failed runs remain browsable without crashing the loader;
5. path ownership and run ownership remain fail-closed.

### Definition of done

1. the UI can request all sessions and all runs within one session;
2. the app can reopen a chosen run without rerunning generation;
3. browsing is driven by typed contracts, not path scraping in the UI.

## Workstream 2 - Session History And Run Browser UI

### Goal

Expose persisted sessions and runs as a first-class review history surface.

### Target state

Users can:
1. see recent sessions;
2. expand a session into its individual runs;
3. reopen a run into the result area;
4. see run warnings, flow, timing, and status at a glance;
5. continue working from a reopened run.

### Implementation plan

1. Add a recent-review history panel in the sidebar or a compact workspace rail.
2. Show session rows with candidate label, updated time, and latest status.
3. Expand a session into run rows.
4. Add reopen actions for each run.
5. Hydrate the selected run into a `ReviewWorkspaceSnapshot` and current result state.
6. Preserve scroll behavior and avoid re-triggering generation when reopening.
7. Add empty, loading, and partial-run states.

### UI content rules

Each run row should show:
1. flow label;
2. completed or failed status;
3. warning indicator;
4. updated timestamp;
5. key metrics if available;
6. actions available from that run.

### File ownership

Likely touched files:
1. `src/ai_cv_assistant/ui/streamlit_app.py`
2. new `src/ai_cv_assistant/ui/history.py`
3. `src/ai_cv_assistant/ui/state.py`
4. `src/ai_cv_assistant/ui/components.py`
5. existing style modules if new stable selectors are needed

### Tests

1. history rendering with multiple sessions and runs;
2. reopen behavior does not start a new run;
3. failed and partial runs render honest status;
4. selecting a different run updates the result area cleanly.

### Definition of done

1. run browsing is visible from the app surface;
2. reopening an older run is a normal workflow, not a debug path.

## Workstream 3 - Per-Artifact Reruns From Stored Context

### Goal

Allow users to regenerate only the artifact they want while preserving session continuity and last-known-good outputs.

### First rerun actions

Implement in this order:
1. cover letters;
2. CV rewrite;
3. interview prep.

### Target state

Each rerun action should:
1. start a new run under the same session;
2. load required persisted prerequisites;
3. generate only the targeted artifact and required review artifacts;
4. preserve prior good outputs if the rerun fails;
5. update the run browser with the new run record.

### Implementation plan

1. Add public orchestrator entrypoints for artifact-specific reruns.
2. Add prerequisite loaders for each rerun type.
3. Reuse existing run-ownership and failure-preservation semantics.
4. Refresh claim validation after authored-artifact reruns so Trust Check stays coherent.
5. Add section-level rerun buttons and rerun progress messaging.
6. Add tone-selection override for cover-letter reruns.

### Rerun safety rules

1. never delete prior good artifact pointers until new artifacts are validated and committed;
2. failed reruns create failed run records but must not destroy the current best run;
3. reruns must fail early when prerequisites are missing or corrupted;
4. claim validation must reflect the current run's visible authored artifacts.

### File ownership

Likely touched files:
1. `src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py`
2. new rerun-helper modules under `src/ai_cv_assistant/orchestrators/`
3. `src/ai_cv_assistant/ui/render/sections.py`
4. `src/ai_cv_assistant/ui/streamlit_app.py`
5. run-history UI modules and tests

### Tests

1. rerun success and failure for cover letters;
2. rerun success and failure for rewrite;
3. rerun success and failure for interview prep;
4. prior good artifacts remain intact after failed reruns;
5. claim validation is refreshed or intentionally absent according to current artifact set.

### Definition of done

1. users can rerun one artifact without reuploading inputs;
2. reruns show up as new runs in the browser;
3. failures do not wipe usable outputs.

## Workstream 4 - Evidence-First Trust Check

### Goal

Turn Trust Check into a source-aware drilldown instead of a plain warning list.

### Product requirement

For every important Trust Check finding, the user should be able to answer:
1. what exactly was flagged;
2. why it was flagged;
3. what source evidence supports or weakens it;
4. what safer wording is available.

### Target state

Trust Check should render:
1. per-artifact findings;
2. unsupported and supported findings with evidence context;
3. source excerpts or best-effort source windows;
4. jump-to-source affordances;
5. consistent linking between inline highlighting and Trust Check findings.

### Implementation plan

1. Introduce an `EvidenceResolver` interface.
2. Resolve evidence from stored provenance first.
3. Fall back to normalized parsed-text window search when provenance is absent.
4. Add a `ResolvedEvidence` or equivalent view model for UI use.
5. Update Trust Check rendering to show evidence cards.
6. Add filters for unsupported-only, supported-only, and all findings.
7. Add jump links between inline section highlights and Trust Check cards.

### Deterministic first strategy

Phase 1 should remain deterministic.
It should not depend on another LLM pass just to render evidence.

### File ownership

Likely touched files:
1. new `src/ai_cv_assistant/ui/evidence.py`
2. `src/ai_cv_assistant/ui/render/sections.py`
3. `src/ai_cv_assistant/ui/render/cards.py`
4. `src/ai_cv_assistant/ui/io/artifacts.py`
5. potentially new shared view-model modules under `ui/render/`

### Tests

1. evidence resolution from profile provenance;
2. parsed-text fallback windows;
3. multilingual text normalization and verbatim evidence preservation;
4. Trust Check filter state and jump-link behavior.

### Definition of done

1. Trust Check is auditable by a non-technical user;
2. findings no longer appear detached from source context.

## Workstream 5 - Export And Apply UX

### Goal

Separate engineering/debug artifacts from job-seeker-ready exports and provide reusable download formats from v1.

### Locked export requirement

v1 must support:
1. Markdown;
2. TXT where appropriate;
3. DOCX;
4. PDF.

### Recommended implementation choices

1. use deterministic serializer classes for human-readable content generation;
2. use `python-docx` for DOCX generation;
3. use `reportlab` for PDF generation to avoid browser/runtime-heavy HTML-to-PDF dependencies;
4. keep JSON exports intact for debugging.

### Product surface target

The app should distinguish between:
1. debug artifacts;
2. application-ready outputs;
3. source previews.

### v1 export set

1. review brief in Markdown, DOCX, and PDF;
2. cover letters in TXT, Markdown, DOCX, and PDF;
3. rewrite plan in Markdown, DOCX, and PDF;
4. Trust Check report in Markdown, DOCX, and PDF;
5. interview prep pack in Markdown, DOCX, and PDF;
6. one bundled export packet containing human-readable documents plus JSON.

### Implementation plan

1. Create serializer classes for each exportable artifact.
2. Create writer classes for Markdown, DOCX, and PDF.
3. Add a central export-bundle builder.
4. Update UI to separate "Use This" downloads from raw JSON exports.
5. Add warning-state labels to human-facing exports when unsupported findings remain.
6. Keep JSON export paths unchanged to preserve debugging and testing value.

### File ownership

Likely touched files:
1. `src/ai_cv_assistant/ui/io/artifacts.py`
2. new `src/ai_cv_assistant/ui/export/serializers.py`
3. new `src/ai_cv_assistant/ui/export/docx_writer.py`
4. new `src/ai_cv_assistant/ui/export/pdf_writer.py`
5. new `src/ai_cv_assistant/ui/export/bundles.py`
6. `src/ai_cv_assistant/ui/render/sections.py`

### Dependencies

Add runtime dependencies only if the repo does not already include equivalents:
1. `python-docx`
2. `reportlab`

### Tests

1. serializer unit tests;
2. DOCX and PDF smoke tests that verify files are created and non-empty;
3. export packet tests;
4. UI tests that the correct downloads appear by flow and artifact availability.

### Definition of done

1. users can download human-usable outputs without relying on raw JSON;
2. DOCX and PDF are available in the first release of the new export system.

## Workstream 6 - Generic Priority Action Engine

### Goal

Replace fixture-specific string overrides with deterministic ranking based on structured findings.

### Current issue

The current action derivation in `src/ai_cv_assistant/ui/render/sections.py` contains highly specific overrides that are not safe as general product logic.

### Target state

Priority actions should be derived from:
1. unsupported Trust Check findings;
2. ATS rewrite targets;
3. rewrite-item priority labels;
4. missing skills;
5. interview weak areas.

The engine should:
1. rank by source severity and relevance;
2. dedupe near-identical labels;
3. preserve source attribution for explainability;
4. avoid user- or fixture-specific special casing.

### Implementation plan

1. Introduce a typed internal `PriorityAction` view model with `source_type`, `source_id`, `priority_score`, and `label`.
2. Convert current result sections into candidate producers.
3. Replace override builders with weighted scoring.
4. Normalize labels generically.
5. Add UI hover or caption text explaining why each action is surfaced.

### Tests

1. ranking and dedupe tests across varied fixture content;
2. regression tests proving no action depends on repo-specific strings;
3. UI tests for action ordering and overflow behavior.

### Definition of done

1. no special-cased action logic remains for repo-specific wording;
2. overview actions generalize to arbitrary candidate outputs.

## Integration Seams Published For The New-Features Workstream

This plan must publish and document these seams so the separate new-features agent can work in parallel:
1. `ReviewWorkspaceSnapshot` loader contract;
2. `RunSummary` and `RunManifest` contracts;
3. `EvidenceResolver` protocol;
4. export registry or bundle registration seam;
5. UI extension slot contract for mounting new feature panels without editing existing-section renderers.

The expected shape is:
1. this plan wires the extension slot;
2. the new-features plan contributes additional feature sections through agent-owned files only.

## Delivery Phases

### Phase A - Substrate

1. run metadata contracts and storage;
2. session and run listing APIs;
3. workspace snapshot loader;
4. extension-slot contract.

### Phase B - Workspace UX

1. session history and run browser;
2. reopen persisted runs;
3. generic priority-action engine.

### Phase C - Artifact Actions

1. per-artifact reruns;
2. rerun progress behavior;
3. safety and failure-preservation tests.

### Phase D - Trust And Exports

1. evidence resolver;
2. Trust Check drilldowns;
3. Markdown, DOCX, and PDF export stack.

## Execution Checklist

This section turns the workstreams above into an implementation-ready checklist.

### How to use this checklist

1. only one workstream should own a file at a time;
2. complete each phase in order unless a dependency note explicitly says work can proceed in parallel;
3. do not start UI wiring before the typed substrate for that phase exists;
4. do not skip the listed verification steps because later phases depend on their guarantees.

### Phase A Checklist - Substrate

#### Entry criteria

1. no parallel agent is editing `storage/session_store.py`, `storage/artifact_store.py`, `schemas/session.py`, or `orchestrators/cv_assistant_orchestrator.py` outside this workstream;
2. the new-features agent is aware that this phase will publish `RunManifest`, `RunSummary`, `ReviewWorkspaceSnapshot`, and the extension slot contract.

#### Files to create or update

1. `src/ai_cv_assistant/schemas/session.py`
2. new `src/ai_cv_assistant/schemas/workspace.py`
3. `src/ai_cv_assistant/storage/session_store.py`
4. new `src/ai_cv_assistant/storage/run_store.py`
5. `src/ai_cv_assistant/storage/artifact_store.py`
6. new `src/ai_cv_assistant/orchestrators/workspace_loader.py`
7. `src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py`
8. tests under `tests/unit/schemas/`, `tests/integration/storage/`, and `tests/unit/orchestrators/`

#### Implementation tasks

1. define `RunArtifactPointer`, `RunManifest`, `RunSummary`, `SessionSummary`, and `ReviewWorkspaceSnapshot` contracts;
2. add session-list querying to `SessionStore`;
3. add a run-index persistence layer that can record and list runs;
4. persist a typed `RunManifest` for every run at the end of orchestration, including failed runs where possible;
5. add a typed loader that reconstructs a run snapshot from manifest-backed artifact pointers;
6. ensure the orchestrator writes run metadata without breaking existing latest-session semantics;
7. document the extension seam that downstream feature panels will use.

#### Verification

1. add schema tests for all new workspace contracts;
2. add storage integration tests for session and run listing;
3. add snapshot-loader tests for full and partial runs;
4. run focused checks:
   `uv run pytest tests/integration/storage/test_session_store.py tests/integration/storage/test_artifact_store.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py -q`
5. run type and lint checks on touched modules.

#### Handoff outputs

When this phase is done, publish:
1. exact import path for the workspace contracts;
2. exact import path for the snapshot loader;
3. exact artifact-registration seam the new-features agent should use;
4. exact UI extension-slot protocol or callback shape.

### Phase B Checklist - Workspace UX

#### Dependency

Requires Phase A to be complete.

#### Files to create or update

1. `src/ai_cv_assistant/ui/streamlit_app.py`
2. new `src/ai_cv_assistant/ui/history.py`
3. `src/ai_cv_assistant/ui/state.py`
4. `src/ai_cv_assistant/ui/components.py`
5. `src/ai_cv_assistant/ui/render/sections.py`
6. UI tests under `tests/unit/ui/` and `tests/integration/ui/`

#### Implementation tasks

1. add recent-session listing to the UI;
2. add run expansion within each session row;
3. add reopen actions that hydrate a selected run snapshot into the active result surface;
4. add run metrics and warning chips to run rows;
5. keep existing submission flow intact while making reopened runs clearly non-live state;
6. replace brittle priority-action logic in `ui/render/sections.py` with the new generic ranking engine;
7. add user-facing explanation for why each surfaced action appears.

#### Verification

1. add UI tests for session and run browser rendering;
2. add tests proving reopen actions do not trigger new generation;
3. add ranking-engine unit tests and UI tests;
4. run focused checks:
   `uv run pytest tests/unit/ui/test_sections.py tests/unit/ui/test_streamlit_app.py tests/integration/ui/test_streamlit_app.py -q`
5. run type and lint checks on touched UI modules.

#### Handoff outputs

When this phase is done, publish:
1. the exact extension-slot mount point available to downstream feature sections;
2. the active run-selection state shape available in the UI layer.

### Phase C Checklist - Artifact Actions

#### Dependency

Requires Phases A and B to be complete.

#### Files to create or update

1. `src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py`
2. new rerun-specific orchestrator helper modules
3. `src/ai_cv_assistant/ui/render/sections.py`
4. `src/ai_cv_assistant/ui/streamlit_app.py`
5. orchestrator and UI tests

#### Implementation tasks

1. add rerun entrypoints for cover letters, CV rewrite, and interview prep;
2. implement prerequisite loaders for each rerun path using `ReviewWorkspaceSnapshot`;
3. ensure reruns write new run records and manifests;
4. ensure failed reruns do not replace latest good outputs;
5. rerun claim validation after authored-artifact reruns when required;
6. add section-level rerun controls and progress states;
7. add cover-letter tone override UI for reruns.

#### Verification

1. add orchestrator tests for rerun success and failure per artifact;
2. add regression tests for last-known-good preservation;
3. add UI tests for rerun controls and progress states;
4. run focused checks:
   `uv run pytest tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/integration/ui/test_streamlit_app.py -q`
5. run type and lint checks on touched modules.

#### Handoff outputs

When this phase is done, publish:
1. the exact rerun action names and UI triggers;
2. the exact run-manifest fields that indicate rerun lineage.

### Phase D Checklist - Trust And Exports

#### Dependency

Phase D can start once the workspace snapshot loader exists.
Export infrastructure can be built in parallel with Trust Check drilldowns, but final UI wiring should happen together.

#### Files to create or update

1. new `src/ai_cv_assistant/ui/evidence.py`
2. new `src/ai_cv_assistant/ui/export/serializers.py`
3. new `src/ai_cv_assistant/ui/export/docx_writer.py`
4. new `src/ai_cv_assistant/ui/export/pdf_writer.py`
5. new `src/ai_cv_assistant/ui/export/bundles.py`
6. `src/ai_cv_assistant/ui/render/sections.py`
7. `src/ai_cv_assistant/ui/io/artifacts.py`
8. export and UI tests

#### Implementation tasks

1. implement `EvidenceResolver` and `ResolvedEvidence` view models;
2. update Trust Check rendering to show source-aware evidence cards and filters;
3. implement human-readable serializers for current artifacts;
4. implement DOCX writing with `python-docx` and PDF writing with `reportlab`;
5. add bundled export assembly;
6. split the UI into raw-debug exports versus user-facing downloads;
7. document the export registration seam that the new-features plan will use.

#### Verification

1. add unit tests for evidence resolution and serializer output;
2. add DOCX/PDF smoke tests;
3. add UI tests for Trust Check drilldowns and download controls;
4. run focused checks:
   `uv run pytest tests/unit/ui/test_sections.py tests/unit/ui/test_components.py tests/integration/ui/test_streamlit_app.py -q`
5. run type and lint checks on touched modules.

#### Handoff outputs

When this phase is done, publish:
1. the serializer registration interface;
2. the supported output formats and file-naming conventions;
3. the expected shape of evidence references that downstream features may attach.

### Parallel-Safety Guardrails For This Plan

1. do not let downstream feature work add new top-level `SessionState` fields while this plan is publishing run-manifest-driven loading;
2. do not let downstream feature work patch `ui/render/sections.py` directly once the extension slot exists;
3. require new-feature exports to register into the shared export seam rather than adding direct buttons in workspace-owned files;
4. require all new feature artifacts to be discoverable through run manifests, not hidden behind special-case loaders.

## Test Matrix

Minimum test additions for this plan:
1. unit tests for run manifests, run listing, action ranking, evidence resolution, and export serialization;
2. integration tests for rerun safety and persisted run reopening;
3. UI tests for run browser, Trust Check drilldowns, rerun buttons, and download controls.

If PDF and DOCX generation are added, include smoke tests that verify the files open structurally and are not zero-length.

## Risks And Mitigations

| Risk | Why it matters | Mitigation |
| --- | --- | --- |
| Run metadata drifts from file-backed artifacts | browsing and diffing become unreliable | persist `RunManifest` from one typed builder and validate on load |
| Reruns wipe usable outputs | trust is damaged immediately | preserve last-known-good pointers until validated replacement commit |
| Trust Check evidence is incomplete | users lose confidence in warnings | deterministic best-effort resolver plus explicit "evidence not resolved" state |
| DOCX/PDF exports become brittle | support burden rises | keep serializer core independent from writer backends and add smoke tests |
| Parallel work collides with new features | merge friction | enforce ownership matrix and extension-slot contract |

## Definition Of Done For This Entire Plan

This plan is complete when:
1. users can browse sessions and individual runs from the UI;
2. any browsable run can be reopened without rerunning generation;
3. cover letters, rewrite, and interview prep support artifact-specific reruns;
4. Trust Check is evidence-first and source-aware;
5. application-ready exports exist in Markdown, DOCX, and PDF;
6. priority actions are generic and deterministic;
7. the workspace seam for the separate new-features plan is published and documented.
