# CareerCopilot - New Authoring Features Plan

Last validated: 2026-04-12
Validation: Validated locally for the new authoring feature stack with focused schema, service, UI, integration, and orchestrator checks.

## Purpose

This plan covers the new-feature workstream for CareerCopilot.

Included scope:
1. full tailored CV draft generation;
2. keyword placement planner;
3. story bank with LLM-enriched cards from day one;
4. rerun diffing.

Explicitly excluded from this plan:
1. multi-role comparison for one CV;
2. session history, run-browser substrate, Trust Check redesign, generic priority actions, and export infrastructure owned by the review-workspace plan.

This workstream expands the product from review and guidance into reusable, grounded authoring assets.

## Locked Decisions

The following product decisions are fixed for this plan:
1. tailored CV draft generation is opt-in from the rewrite section, not automatic in every full review;
2. story-bank cards are LLM-enriched from day one rather than deterministic-only;
3. this workstream should consume the run-level browsing, evidence, and export seams from the separate review-workspace plan rather than re-implement them;
4. human-facing outputs in this workstream must support Markdown, DOCX, and PDF via the export stack published by the review-workspace plan.

## Parallel Execution Contract

This plan is designed to run in parallel with `docs/implementation_plan_review_workspace_improvements.md`.

### Agent ownership for this plan

This workstream owns the following file groups and should be the only workstream editing them during parallel implementation:

| Area | Files or directories this plan owns |
| --- | --- |
| New feature schemas | new modules under `src/ai_cv_assistant/schemas/` for tailored CV draft, keyword placement, story bank, and run diffs |
| New prompts | new prompt assets under `src/ai_cv_assistant/prompts/` for these artifacts |
| New services | new modules under `src/ai_cv_assistant/services/` for tailored CV draft, keyword planner, story bank, and diff generation |
| New feature orchestration | new modules under `src/ai_cv_assistant/orchestrators/` that coordinate only these new features |
| New feature rendering | new modules under `src/ai_cv_assistant/ui/render/` for these feature sections |
| New feature export serializers | serializer extensions for new artifacts, but only through the export seam published by the other plan |
| New feature tests | unit and integration tests for new schemas, services, prompts, and feature-specific UI |

### Files this plan must not own

This plan must not directly modify the review-workspace-owned files except through the extension seam already published there.

That means this plan should avoid editing:
1. `src/ai_cv_assistant/ui/streamlit_app.py`
2. `src/ai_cv_assistant/ui/render/sections.py`
3. `src/ai_cv_assistant/storage/session_store.py`
4. `src/ai_cv_assistant/storage/artifact_store.py`
5. the existing review-history and Trust Check infrastructure

### Seams this plan consumes

This plan expects the separate review-workspace plan to provide:
1. `ReviewWorkspaceSnapshot` loader for persisted runs;
2. `RunSummary` and `RunManifest` contracts;
3. `EvidenceResolver` protocol;
4. export registration seam;
5. UI extension slot near the rewrite/results surface.

### Parallel work rule

If those seams are not implemented yet, this plan may:
1. define protocol stubs or fakes in its own tests;
2. build additive modules against those interfaces;
3. defer final app wiring to the published slot rather than editing review-workspace files.

## Product Goals

After this plan is implemented, the app should support four new high-value workflows:
1. generate a grounded full tailored CV draft on demand;
2. show where missing or weak keywords should go and when they should not be added;
3. build a reusable story bank that helps with interviews, summaries, and cover letters;
4. compare reruns and show what materially changed.

## Non-Goals

This plan should not:
1. add multi-job ranking or comparison;
2. broaden into generic template-builder behavior;
3. weaken current grounding or Trust Check standards;
4. add job-board, tracker, or auto-apply features.

## Architecture Constraints

All new features must respect the current repo boundaries:
1. prompts remain file-backed;
2. new artifacts are typed and persisted;
3. generated candidate-facing content is still subject to grounding review and claim validation when appropriate;
4. parsed CV text remains the top authority;
5. opt-in features must not slow the default path unless the user explicitly triggers them.

## Feature 1 - Full Tailored CV Draft Generation

### Goal

Generate a cohesive tailored CV draft that users can inspect, export, and refine after reviewing the rewrite plan.

### Locked product behavior

1. this feature is opt-in from the rewrite section;
2. it is not part of the default `Full Review` output;
3. it produces its own persisted artifact and review trail;
4. it must support Markdown, DOCX, and PDF export through the shared export seam.

### Why additive instead of replacing the rewrite plan

The existing `CVRewriteResult` is already a stable advice artifact. The tailored draft should be a separate authored deliverable so:
1. the rewrite plan remains inspectable as analysis;
2. the draft remains inspectable as generated application material;
3. downstream validation, reruns, and exports stay explicit.

### Target state

When a user chooses "Generate tailored CV draft" from the rewrite section, the system should:
1. load the current run context;
2. generate a full CV draft aligned to the target role;
3. run grounding review and claim validation over draft text;
4. persist the draft and its reviews;
5. render the draft as a document preview;
6. allow export as Markdown, DOCX, and PDF.

### Proposed contracts

Recommended new schema set:
1. `TailoredCVDraftResult`
2. `TailoredCVSection`
3. `TailoredCVBlock`
4. `TailoredCVDraftReviewSummary` if a dedicated view model is useful

Recommended `TailoredCVDraftResult` fields:
1. `overview`
2. `headline`
3. `sections`
4. `usage_notes`
5. `source_language`

Recommended section/block modeling:
1. preserve document ordering explicitly;
2. distinguish summary-like prose blocks from bullet-list blocks;
3. keep section titles typed rather than fully free-form where possible.

### Service design

Create a dedicated `TailoredCVDraftService`.

Inputs:
1. `CandidateProfile`
2. `ParsedDocument`
3. `ATSAuditResult`
4. `MatchAnalysisResult`
5. `CVRewriteResult`
6. optional parsed job description
7. session and run identifiers

Flow:
1. build prompt payload from existing shared context plus rewrite-plan guidance;
2. generate structured draft;
3. run grounding review tailored to full-document CV output;
4. run claim validation over candidate-facing text;
5. persist draft and review artifacts;
6. surface warnings rather than silently hiding them.

### Persistence

To preserve clean parallel execution, this plan should not extend `SessionState` directly.

Instead it should:
1. persist feature artifacts under the current run directory;
2. register those artifact paths inside the run-level artifact registry published by the review-workspace plan;
3. let the workspace snapshot loader discover feature artifacts from `RunManifest` rather than from new `SessionState` fields;
4. keep latest-run access dependent on the chosen run snapshot, not on additional top-level session pointers.

If a future follow-up decides that some feature needs latest-session shortcut fields, that should be a separate integration pass owned by the review-workspace substrate, not by this plan.

### Rendering

The feature should render in a dedicated module, for example:
1. `ui/render/tailored_cv_section.py`
2. mounted through the shared rewrite-section extension slot

The renderer should:
1. preview the full draft cleanly;
2. show inline warnings where relevant;
3. separate draft preview from the underlying rewrite plan;
4. expose regeneration and export actions.

### Exports

v1 exports should include:
1. Markdown;
2. DOCX;
3. PDF.

These should be produced through the shared export seam rather than private ad hoc writers in this plan.

### Tests

1. schema tests for section/block invariants;
2. service tests for generation success and malformed output failure;
3. grounding-review and claim-validation tests for warning-bearing drafts;
4. integration tests for persistence and reruns;
5. UI tests for opt-in generation and preview rendering.

### Definition of done

1. a user can opt in from the rewrite section and obtain a persisted full draft;
2. the draft remains auditable through review artifacts;
3. exports are available in Markdown, DOCX, and PDF.

## Feature 2 - Keyword Placement Planner

### Goal

Convert missing-keyword and weak-coverage outputs into section-aware placement guidance that stays evidence-faithful.

### Product target

The planner should answer:
1. which keyword matters;
2. whether the current CV already covers it strongly, weakly, or not at all;
3. which section is the right place to address it;
4. what grounded phrasing direction is appropriate;
5. when the keyword should not be inserted because support is weak.

### Proposed contracts

Recommended new schema set:
1. `KeywordPlacementPlanResult`
2. `KeywordPlacementItem`
3. `KeywordPlacementTarget`
4. `KeywordCoverageStatus`

Recommended item fields:
1. `keyword`
2. `importance`
3. `coverage_status`
4. `why_it_matters`
5. `recommended_sections`
6. `grounded_evidence`
7. `suggested_direction`
8. `caution_note`

### Service design

Create a dedicated `KeywordPlacementPlannerService`.

Inputs:
1. parsed CV;
2. candidate profile;
3. ATS audit;
4. match analysis;
5. optional parsed job description;
6. evidence resolver if available.

Generation strategy:
1. use ATS `missing_keywords` and rewrite targets as the base candidate list;
2. use match-analysis gaps as supplemental context;
3. classify each keyword into covered, weak, missing but supportable, or unsupported to add;
4. return placement guidance and caution notes.

### Safety rules

1. the planner must never imply the user should add a fact they do not have;
2. unsupported keywords should still appear, but only with a warning such as "do not add unless true" or "address through adjacent evidence instead";
3. placement guidance should remain advisory unless grounded sample phrasing is explicitly introduced in a later phase.

### Rendering

Use a dedicated renderer under `ui/render/` and mount it through the shared extension slot.

The UI should support:
1. sorting by impact;
2. grouping by CV section;
3. filtering by coverage status;
4. showing source evidence excerpts when available.

### Exports

v1 exports should include:
1. Markdown;
2. DOCX;
3. PDF.

### Tests

1. schema tests for keyword placement invariants;
2. service tests for coverage-status classification;
3. tests that unsupported keywords remain advisory and do not become assertive generated content;
4. UI tests for sorting, grouping, and warning display.

### Definition of done

1. users can convert ATS and fit gaps into concrete placement guidance;
2. the planner makes unsupported additions visibly unsafe rather than silently encouraging them.

## Feature 3 - Story Bank With LLM-Enriched Cards

### Goal

Build a reusable bank of grounded stories that can be reused across interviews, summaries, and cover letters.

### Locked product behavior

This feature is LLM-enriched from day one.

That means the system should not stop at deterministic extraction. It should generate concise reusable story framing while still grounding each card to source evidence.

### Product target

Each story card should help answer:
1. what example can I use;
2. what skill or requirement it supports;
3. what the short narrative is;
4. what the STAR structure looks like;
5. when this story is best used.

### Proposed contracts

Recommended new schema set:
1. `StoryBankResult`
2. `StoryCard`
3. `StoryUseCase`
4. `StoryEvidenceReference`

Recommended card fields:
1. `title`
2. `theme`
3. `summary`
4. `star`
5. `skills_supported`
6. `requirements_supported`
7. `best_use_cases`
8. `source_evidence`
9. `confidence_note`

### Service design

Create a dedicated `StoryBankService`.

Inputs:
1. candidate profile experience;
2. candidate profile projects;
3. interview STAR hints;
4. match-analysis key fit points and matched requirements;
5. parsed CV;
6. optional job description.

Generation strategy:
1. assemble candidate evidence clusters from experience, projects, and STAR hints;
2. ask the model to create concise reusable story cards grounded to those clusters;
3. attach explicit source references or excerpts;
4. run grounding review or claim validation over generated story summaries if they become candidate-facing exports.

### Safety rules

1. story summaries must not invent outcomes or metrics;
2. every card must have at least one evidence anchor;
3. if evidence is weak, the card should degrade to a narrower, less assertive framing.

### Rendering

Create a dedicated renderer that supports:
1. cards grouped by use case such as behavioral interview, recruiter screen, cover letter, or summary;
2. filters by skill or requirement;
3. evidence peek or expand actions;
4. copy/export actions.

### Exports

v1 exports should include:
1. Markdown;
2. DOCX;
3. PDF.

### Tests

1. schema tests for story-card invariants;
2. service tests for evidence anchoring;
3. grounding/claim-validation tests for enriched story summaries;
4. UI tests for filtering and card rendering.

### Definition of done

1. users can generate a reusable bank of grounded stories;
2. cards are materially better than raw STAR hints but remain evidence-first.

## Feature 4 - Rerun Diffing

### Goal

Compare runs and explain what materially changed between them.

### Dependency contract

This feature depends on the run-level browsing substrate published by the review-workspace plan:
1. `RunSummary`
2. `RunManifest`
3. `ReviewWorkspaceSnapshot`

This plan consumes those contracts but does not implement the underlying run browser.

### Product target

Users should be able to see:
1. score changes;
2. ATS changes;
3. fit changes;
4. missing-skill additions or removals;
5. Trust Check improvements or regressions;
6. authored artifact changes such as cover-letter or rewrite differences;
7. when a rerun produced no material change.

### Proposed contracts

Recommended new schema set:
1. `AnalysisDiffResult`
2. `MetricDelta`
3. `ListDelta`
4. `ArtifactDiffSummary`
5. `FindingDelta`

Recommended top-level fields:
1. `base_run_id`
2. `compare_run_id`
3. `metric_deltas`
4. `artifact_deltas`
5. `trust_check_deltas`
6. `summary`
7. `material_change`

### Service design

Create a dedicated `RunDiffService`.

Inputs:
1. two `ReviewWorkspaceSnapshot` values;
2. optional evidence resolver for richer explanations;
3. optional run metadata for timestamps and flow labels.

Comparison strategy:
1. compare structured numeric fields deterministically;
2. compare list-valued fields as additions/removals;
3. compare authored artifacts at field or section level rather than raw full-document text where possible;
4. summarize whether change is cosmetic, moderate, or material.

### Rendering

Use a dedicated diff renderer under `ui/render/` and mount it through the run-browser or feature slot without editing the history-owning files directly.

The renderer should support:
1. compact executive diff;
2. expandable artifact-by-artifact details;
3. explicit unchanged-output messaging;
4. warning/regression highlighting.

### Tests

1. deterministic diff tests across partial and full flows;
2. tests for missing artifacts on one side of the comparison;
3. tests for unchanged-output detection;
4. UI tests for rendering and regression highlighting.

### Definition of done

1. users can compare two runs meaningfully;
2. reruns feel explainable rather than repetitive.

## Feature Delivery Order

Implement in this order:
1. keyword placement planner;
2. story bank;
3. tailored CV draft;
4. rerun diffing.

### Why this order

1. keyword placement planner is the smallest, safest additive feature;
2. story bank expands reusable evidence while staying smaller than full-document drafting;
3. tailored CV draft is the highest-value but highest-risk authoring feature;
4. rerun diffing depends most heavily on the parallel run-browser substrate.

## Shared Export Strategy

This plan must not build a second export stack.

Instead it should register serializers for:
1. `TailoredCVDraftResult`
2. `KeywordPlacementPlanResult`
3. `StoryBankResult`
4. `AnalysisDiffResult`

All DOCX and PDF generation should flow through the export seam owned by the review-workspace plan.

## Execution Checklist

This section turns the feature plans above into an implementation-ready checklist for a second agent.

### How to use this checklist

1. stay inside the ownership boundaries defined at the top of this document;
2. consume the shared seams from the review-workspace plan rather than re-implementing them;
3. do not directly patch workspace-owned files to force UI wiring;
4. add feature modules in a way that they can be mounted once the extension slot is available.

### Phase A Checklist - Feature Contracts And Shared Adapters

#### Entry criteria

1. the agent has the published import paths for `RunManifest`, `RunSummary`, `ReviewWorkspaceSnapshot`, `EvidenceResolver`, and the export registration seam;
2. no parallel agent is editing the new feature schema, prompt, or service modules owned by this plan.

#### Files to create

1. new `src/ai_cv_assistant/schemas/tailored_cv.py`
2. new `src/ai_cv_assistant/schemas/keyword_planner.py`
3. new `src/ai_cv_assistant/schemas/story_bank.py`
4. new `src/ai_cv_assistant/schemas/run_diff.py`
5. prompt files under `src/ai_cv_assistant/prompts/` for tailored CV and story bank if needed
6. new feature serializer registration modules if the export seam requires separate adapters
7. schema tests under `tests/unit/schemas/`

#### Implementation tasks

1. define all new artifact contracts and invariants;
2. define any internal feature protocol stubs needed to consume workspace seams without direct coupling;
3. define serializer adapters for the shared export registry;
4. create prompt placeholders or draft prompt assets for model-backed features;
5. add schema-level tests before service implementation begins.

#### Verification

1. run schema tests for all new contracts;
2. run lint and type checks on new schema and protocol modules.

#### Handoff outputs

When this phase is done, publish:
1. exact import paths for all new feature contracts;
2. exact serializer registration calls needed by later phases.

### Phase B Checklist - Keyword Placement Planner

#### Dependency

Requires Phase A.
Can proceed before the tailored CV and story bank features.

#### Files to create or update

1. new `src/ai_cv_assistant/services/keyword_placement_planner_service.py`
2. new `src/ai_cv_assistant/ui/render/keyword_placement_section.py`
3. new serializer adapters for keyword placement exports
4. tests under `tests/unit/services/`, `tests/integration/services/`, and `tests/unit/ui/`

#### Implementation tasks

1. implement the planner service using ATS and match-analysis inputs;
2. classify keyword coverage status and recommended sections;
3. attach evidence references when available through the resolver seam;
4. keep unsupported keywords advisory-only;
5. render the planner in a dedicated feature panel module;
6. register Markdown, DOCX, and PDF serializers through the shared export seam.

#### Verification

1. add service tests for coverage classification and advisory safety behavior;
2. add rendering tests for sorting, grouping, and warning display;
3. run focused checks:
   `uv run pytest tests/unit/services/test_keyword_placement_planner_service.py tests/unit/ui/test_keyword_placement_section.py -q`
4. run lint and type checks on touched modules.

#### Handoff outputs

When this phase is done, publish:
1. the feature-panel entrypoint for the shared UI slot;
2. the export registration for keyword placement artifacts.

### Phase C Checklist - Story Bank

#### Dependency

Requires Phase A.
May proceed in parallel with Phase B if the team has enough bandwidth because it owns separate files.

#### Files to create or update

1. new `src/ai_cv_assistant/services/story_bank_service.py`
2. new `src/ai_cv_assistant/ui/render/story_bank_section.py`
3. new or updated prompt asset under `src/ai_cv_assistant/prompts/`
4. new serializer adapters for story bank exports
5. tests under `tests/unit/services/`, `tests/integration/services/`, and `tests/unit/ui/`

#### Implementation tasks

1. build evidence clusters from experience, projects, STAR hints, and match-analysis context;
2. implement LLM-enriched story-card generation from day one;
3. attach source evidence references to each card;
4. validate enriched summaries with grounding review or claim validation as appropriate;
5. render story cards with filters and evidence actions;
6. register Markdown, DOCX, and PDF serializers.

#### Verification

1. add service tests for evidence anchoring and invalid-output handling;
2. add validation tests for enriched story summaries;
3. add UI tests for filters and evidence expansion;
4. run focused checks:
   `uv run pytest tests/unit/services/test_story_bank_service.py tests/unit/ui/test_story_bank_section.py -q`
5. run lint and type checks on touched modules.

#### Handoff outputs

When this phase is done, publish:
1. the story-bank panel entrypoint;
2. the export registration for story-bank artifacts.

### Phase D Checklist - Tailored CV Draft

#### Dependency

Requires Phase A.
It should start only after the team is comfortable with the export seam and validation pattern used in Phases B and C.

#### Files to create or update

1. new `src/ai_cv_assistant/services/tailored_cv_draft_service.py`
2. new `src/ai_cv_assistant/orchestrators/tailored_cv_actions.py`
3. new `src/ai_cv_assistant/ui/render/tailored_cv_section.py`
4. new prompt assets under `src/ai_cv_assistant/prompts/`
5. serializer adapters for tailored CV exports
6. tests under `tests/unit/services/`, `tests/integration/services/`, `tests/unit/ui/`, and orchestrator tests

#### Implementation tasks

1. implement the opt-in generation action that starts from the rewrite section context;
2. build structured draft output with section and block ordering;
3. run grounding review and claim validation on the draft;
4. persist feature artifacts under the current run registry rather than new top-level session fields;
5. render the draft preview and regeneration/export controls in a dedicated module;
6. register Markdown, DOCX, and PDF serializers.

#### Verification

1. add service tests for successful and malformed draft generation;
2. add validation tests for unsupported-claim and grounding-warning cases;
3. add integration tests for persistence into the run registry;
4. add UI tests for opt-in invocation and preview rendering;
5. run focused checks:
   `uv run pytest tests/unit/services/test_tailored_cv_draft_service.py tests/unit/ui/test_tailored_cv_section.py -q`
6. run lint and type checks on touched modules.

#### Handoff outputs

When this phase is done, publish:
1. the tailored-CV panel entrypoint;
2. the export registration for tailored-CV artifacts;
3. any run-registry artifact keys the diff feature will need.

### Phase E Checklist - Rerun Diffing

#### Dependency

Requires the run-level browsing substrate from the parallel review-workspace plan.
Should start only once `RunManifest` and `ReviewWorkspaceSnapshot` are stable.

#### Files to create or update

1. new `src/ai_cv_assistant/services/run_diff_service.py`
2. new `src/ai_cv_assistant/ui/render/run_diff_section.py`
3. serializer adapters for diff exports
4. tests under `tests/unit/services/`, `tests/unit/ui/`, and integration tests if needed

#### Implementation tasks

1. implement deterministic structured diffs across snapshot pairs;
2. handle missing artifacts and partial flows safely;
3. add unchanged-output detection;
4. render compact and expanded diff views;
5. register Markdown, DOCX, and PDF serializers for diff results.

#### Verification

1. add service tests for metric, list, and artifact diffs;
2. add unchanged-output and missing-artifact tests;
3. add UI tests for regression highlighting and expanded detail views;
4. run focused checks:
   `uv run pytest tests/unit/services/test_run_diff_service.py tests/unit/ui/test_run_diff_section.py -q`
5. run lint and type checks on touched modules.

#### Handoff outputs

When this phase is done, publish:
1. the diff panel entrypoint;
2. the export registration for diff artifacts.

### Parallel-Safety Guardrails For This Plan

1. do not edit `ui/streamlit_app.py` or `ui/render/sections.py` directly once the extension-slot contract exists;
2. do not add feature-specific persistence shortcuts to `SessionState`;
3. do not introduce a second export writer stack;
4. do not make feature loaders depend on ad hoc path guessing when the run manifest already exists;
5. do not bypass grounding review or claim validation for candidate-facing generated text.

## Test Matrix

Minimum test additions for this plan:
1. schema tests for all new artifact contracts;
2. prompt/service tests for generation and failure handling;
3. grounding and claim-validation tests for all candidate-facing outputs;
4. integration tests for persistence and reruns where relevant;
5. UI tests for opt-in invocation, rendering, filtering, and downloads.

## Risks And Mitigations

| Risk | Why it matters | Mitigation |
| --- | --- | --- |
| Full CV draft invents details | this is the highest-risk authoring feature | separate schema, explicit reviews, and opt-in invocation only |
| Keyword planner encourages stuffing | can hurt trust and output quality | preserve advisory-only stance and explicit unsafe-to-add warnings |
| LLM-enriched story cards drift from source | easy to overstate impact | require evidence anchors and run validation over enriched summaries |
| Diff output becomes noisy | users will ignore it | compare structured fields first and summarize only material changes |
| Parallel implementation collides with workspace plan | merge risk | consume only published seams and avoid editing workspace-owned files |

## Definition Of Done For This Entire Plan

This plan is complete when:
1. users can opt in to generate a full tailored CV draft from the rewrite section;
2. keyword placement guidance is available as a grounded planning artifact;
3. story bank cards are LLM-enriched, evidence-anchored, and exportable;
4. runs can be diffed using the shared run-browser substrate;
5. all new human-facing outputs support Markdown, DOCX, and PDF through the shared export seam;
6. implementation stays within the ownership boundaries defined here so it can proceed in parallel with the review-workspace plan.
