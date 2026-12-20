# AI CV Assistant Architecture

Last validated: 2026-04-12
Validation: Validated locally for the review-workspace Trust Check evidence drilldowns and the shared export seam with focused checks (`uv run pytest tests/unit/ui/test_evidence.py tests/unit/ui/test_export_registry.py tests/unit/ui/test_sections.py tests/unit/ui/test_components.py -q`, `uv run ruff check src/ai_cv_assistant/ui/export/__init__.py src/ai_cv_assistant/ui/export/registry.py src/ai_cv_assistant/ui/export/rendering.py src/ai_cv_assistant/ui/export/serializers.py src/ai_cv_assistant/ui/io/artifacts.py src/ai_cv_assistant/ui/render/sections.py tests/unit/ui/test_export_registry.py tests/unit/ui/test_sections.py tests/unit/ui/test_components.py --ignore S101`, and targeted `uv run pyright src/ai_cv_assistant/ui/export/__init__.py src/ai_cv_assistant/ui/export/registry.py src/ai_cv_assistant/ui/export/rendering.py src/ai_cv_assistant/ui/export/serializers.py src/ai_cv_assistant/ui/io/artifacts.py src/ai_cv_assistant/ui/render/sections.py tests/unit/ui/test_export_registry.py tests/unit/ui/test_sections.py tests/unit/ui/test_components.py`). Keep detailed validation logs in commit history, PR descriptions, CI, or `knowledge store`, not in this document.

## 1. Purpose

`CareerCopilot` is an AI CV Assistant focused on improving a candidate CV for a target role.

Primary workflow:
1. ingest a CV from PDF or DOCX;
2. ingest a pasted or uploaded job description;
3. parse both into normalized text;
4. extract a structured `CandidateProfile`;
5. run an LLM-only ATS audit;
6. compute CV-to-job fit and missing skills;
7. generate grounded CV rewrite suggestions;
8. generate 1-3 grounded cover letter variants;
9. validate candidate-facing claims against source evidence;
10. generate interview questions and STAR-style guidance.

Out of scope for MVP:
- job search APIs or job board aggregation;
- ranking multiple vacancies;
- auto-apply flows;
- LinkedIn or other external account integrations;
- guarantees about passing a real ATS vendor.

## 2. Architectural Shape

The system is intentionally layered:

```text
ui -> orchestrators -> services -> adapters/storage
```

Responsibilities by layer:
- `ui/`: collect user input, trigger flows, render typed outputs.
- `orchestrators/`: own flow sequencing, session lifecycle, retries, and aggregate results.
- `services/`: implement feature logic behind typed contracts.
- `adapters/`: isolate vendor SDK calls.
- `storage/`: persist typed session state and run-scoped artifacts.

Hard boundary rules:
- business logic does not belong in `ui/`;
- vendor SDK calls do not belong outside `adapters/`;
- prompts do not belong inline in Python modules;
- public service contracts use Pydantic models, not raw dicts.

## 3. Repository Layout

The repository uses a `src/` layout and explicit separation of concerns.

```text
src/ai_cv_assistant/
â”œâ”€ adapters/
â”œâ”€ orchestrators/
â”œâ”€ prompts/
â”œâ”€ schemas/
â”œâ”€ services/
â”œâ”€ storage/
â””â”€ ui/

tests/
â”œâ”€ unit/
â”œâ”€ integration/
â”œâ”€ evals/
â”œâ”€ fixtures/
â””â”€ support/
```

Supporting docs:
- `AGENTS.md`: durable repository rules and workflow expectations;
- `docs/storage_notes_CV-assistant.md`: storage-specific invariants and failure expectations;
- `knowledge store`: structured expertise and conventions.

## 4. Core Runtime Components

### 4.1. UI

Technology:
- Streamlit

Responsibilities:
- accept CV upload;
- accept pasted or uploaded job description;
- let the user choose among `Full Review`, `ATS Audit`, `Interview Prep`, and `Cover Letters`;
- collect requested cover-letter tones when the selected flow generates letters;
- render results as a stacked executive review with artifact exports;
- browse saved sessions and individual runs, then reopen persisted results without rerunning generation;
- rerun one authored artifact from a persisted run without reuploading inputs, including tone overrides for cover-letter reruns.
- mount optional workspace authoring panels such as keyword planner, story bank, tailored CV draft, and run diff from persisted `ReviewWorkspaceSnapshot` data rather than adding parallel result-state paths.

UI rules:
- UI stays English-only;
- generated candidate-facing content follows the parsed CV language;
- uploaded files are staged in temporary local paths and cleaned up after the run;
- the UI renders only sections backed by artifacts produced by the selected flow.
- human-facing downloads should flow through the shared `ui/export/` serializer and writer stack, while JSON debug exports remain separate; the export layer owns the registration seam and default file stems, and the main review artifacts surface should label warning-bearing human exports while still packaging those human-readable exports plus JSON artifacts into one ZIP packet.

### 4.2. Orchestrator

Primary component:
- `CVAssistantOrchestrator`

Responsibilities:
- create or resume session state;
- assign and propagate the active run ID;
- persist per-run manifest and run-index metadata for workspace history;
- execute services in the correct order;
- run independent stages in parallel where safe;
- retry only the implicated authoring artifacts after grounding or claim-validation failures;
- preserve the last known good completed outputs when reruns fail;
- reload persisted run snapshots for workspace reopening;
- run stored-context artifact reruns by loading persisted prerequisites, generating only the requested authored artifact, and refreshing claim validation against the visible authored artifact set;
- return typed aggregate results for the UI.

### 4.3. Services

Current core services:
- ingestion
- profile extraction
- ATS audit
- match analysis
- CV rewrite
- cover letters
- grounding review
- claim validation
- interview prep

Service rules:
- inputs and outputs stay typed;
- generation and review prompts are file-backed;
- parsed CV text remains the authoritative evidence source;
- `CandidateProfile` is summary context, not equal-weight evidence.

### 4.4. Adapters

Current adapters:
- Docling parsing adapter
- OpenAI Responses adapter
- embedding adapter

Adapter rules:
- isolate provider-specific request, retry, and parsing behavior;
- accept injected clients/models where practical for testability.

### 4.5. Storage

Storage responsibilities:
- persist `SessionState` in SQLite;
- persist one JSON `RunManifest` per run plus an indexed SQLite run ledger for browsing;
- persist uploads and JSON artifacts under run-scoped paths;
- reject unsafe path parts;
- fail closed on ownership drift or mirrored-column drift.

Run-scoped paths:
- `data/uploads/<session_id>/<run_id>/...`
- `data/artifacts/<session_id>/<run_id>/...`

## 5. Shared Contracts and Evidence Model

Key shared contracts:
- `ParsedDocument`
- `CandidateProfile`
- `ATSAuditResult`
- `RequirementItem`
- `MatchAnalysisResult`
- `CVRewriteResult`
- `CoverLetterVariant`
- `CoverLetterResult`
- `ClaimValidationResult`
- `InterviewQuestion`
- `InterviewPrepResult`
- `SessionState`
- `AppSettings`

Evidence model:
- parsed CV text is the authoritative grounding source;
- `CandidateProfile` is a summary artifact derived from the parsed CV;
- job description is optional context for ATS-only flows and required context for fit-, cover-letter-, and interview-oriented flows;
- source-derived or quoted evidence must remain verbatim and untranslated.

Prompt payload rules:
- review payloads stay lean;
- generation payloads may include richer raw-source evidence;
- services reuse shared payload builders in `services.prompt_payloads`.

## 6. Major Domain Behaviors

### 6.1. ATS Audit

- rubric-based and LLM-only;
- not a simulation of a specific ATS vendor;
- persists `ATSAuditResult` and updates `ats_audit_path`.

### 6.2. Match Analysis

- hybrid: embeddings for semantic similarity, LLM for explanation;
- prefers source-faithful evidence strings and Unicode-safe comparisons;
- persists `MatchAnalysisResult` and updates `match_analysis_path`.

### 6.3. CV Rewrite

- grounded in parsed CV, ATS audit, and match context;
- dynamic output: rewrite, advisory, and conditional items are all valid;
- near-match `current_text` should snap back to exact parsed-CV snippets when possible;
- persists both rewrite and grounding-review artifacts, even when warnings remain.

### 6.4. Cover Letters

- accepts 1-3 requested tones;
- returns exactly one grounded variant per requested tone;
- persists both cover-letter and grounding-review artifacts, even when warnings remain.

### 6.5. Grounding Review and Claim Validation

- grounding review acts as retry critique and warning source for candidate-facing authoring artifacts;
- malformed grounding-review output is a hard failure;
- claim validation is distinct from generation and evaluates observed candidate-facing text against available evidence;
- Trust Check drilldowns resolve source evidence deterministically from stored profile provenance first, then best-effort parsed-text windows, while preserving verbatim excerpts and inline links between highlighted generated text and Trust Check findings;
- unsupported findings remain visible as warnings rather than being silently hidden.

### 6.6. Interview Prep

- uses parsed CV plus match context;
- STAR hints remain fixed at three;
- question count is dynamic;
- weak areas and at least one gap-aligned skill-gap question are required when gaps exist;
- exhausted required interview-prep generation fails the run rather than silently omitting the artifact.

## 7. Review Flows

Supported UI review types:
- `Full Review`
- `ATS Audit`
- `Interview Prep`
- `Cover Letters`

Flow expectations:
- `Full Review`: ATS, match, optional rewrite, cover letters, Trust Check, and interview prep.
- `ATS Audit`: ATS-focused output with optional role context.
- `Interview Prep`: match plus interview prep without cover letters.
- `Cover Letters`: requires role context and 1-3 tones, runs profile extraction and match analysis, then generates only cover letters plus Trust Check.

Workspace extension expectations:
- optional authoring features such as keyword placement, story bank, tailored CV draft, and run diff should mount through the review-workspace extension slot;
- those panels should load persisted feature artifacts from `ReviewWorkspaceSnapshot` when present and trigger additive feature actions that persist artifacts back into the same run manifest;
- optional authoring panels should not require extra `SessionState` fields or a second UI results path.

## 8. Execution Flow

Typical full-analysis flow:

```mermaid
sequenceDiagram
    participant UI as Streamlit UI
    participant O as Orchestrator
    participant I as Ingestion
    participant P as Profile Extraction
    participant A as ATS Audit
    participant M as Match Analysis
    participant R as CV Rewrite
    participant C as Cover Letters
    participant V as Claim Validation
    participant Q as Interview Prep

    UI->>O: start full review
    O->>I: ingest CV and job description
    O->>P: extract profile
    par parallel analysis
        O->>A: run ATS audit
        O->>M: run match analysis
    end
    par parallel authoring
        O->>R: generate CV rewrite
        O->>C: generate cover letters
        O->>Q: generate interview prep
    end
    O->>V: validate claims for produced artifacts
    O-->>UI: typed aggregate result
```

Operational rules:
- preserve intermediate artifacts for debugging and reproducibility;
- preserve completed outputs when later rerun stages fail;
- retry only the implicated artifact after review or validation failures;
- fail only when a required artifact cannot be produced after retries.

## 9. Runtime Stack

- Python 3.11
- Streamlit for UI
- Docling for document parsing
- OpenAI Responses API for structured generation and review
- Sentence Transformers for embeddings
- Pydantic v2 and `pydantic-settings`
- SQLite plus JSON artifact persistence

## 10. Non-Functional Priorities

Reliability:
- typed contracts at public boundaries;
- clear failures instead of silent fallback when core validation contracts break.

Maintainability:
- prompts stay versioned and file-backed;
- provider code stays isolated;
- tests, docs, and contracts move together.

Testability:
- intermediate artifacts are persisted;
- fixture-backed flows cover negative and warning-bearing scenarios, not only happy paths.

## 11. Risks and Mitigations

Key risks:
- parsing quality depends on document quality;
- LLM outputs may introduce unsupported claims;
- semantic matching can over-credit generic language;
- architecture drift is easy if boundaries are ignored.

Mitigations:
- persist parser and authoring artifacts;
- validate structured outputs;
- run grounding review and claim validation;
- keep prompts and contracts versioned;
- enforce boundaries through typed contracts, explicit layering, versioned prompts, contributor guidance in `AGENTS.md`, and stored repository knowledge in `knowledge store`.
