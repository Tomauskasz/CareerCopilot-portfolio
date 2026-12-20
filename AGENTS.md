# AGENTS.md

This file is for coding agents only.
It defines the project context, architecture constraints, engineering standards, and documentation obligations needed to safely and efficiently develop in this repository.

Last validated: 2026-04-12
Validation: Validated locally for the shared export stack, mounted workspace export wiring, and adjacent review UI with focused checks (`.venv\Scripts\python.exe -m pytest tests/unit/ui/test_streamlit_app.py tests/unit/ui/test_export_registry.py tests/unit/ui/test_story_bank_section.py tests/unit/ui/test_tailored_cv_section.py tests/integration/ui/test_streamlit_app.py -q`, `.venv\Scripts\python.exe -m ruff check .`, and targeted `.venv\Scripts\pyright.exe` over the touched export, UI, and test files).

## Role

`AGENTS.md` is the human-readable repo guide for coding agents.
Use it with `docs/architecture_CV-assistant.md` and `docs/storage_notes_CV-assistant.md` when changing behavior or boundaries.

## Project purpose

`CareerCopilot` is building an AI CV Assistant focused on improving a candidate CV for a target role.

Primary flow:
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

## Current repo state

- The repository is bootstrapped with `src/`, `tests/`, `uv.lock`, prek, and CI in place.
- Core schemas, adapters, storage, services, orchestrator flows, and the Streamlit UI already exist; extend them rather than creating parallel stacks.
- Fixture-backed integration coverage and opt-in live eval coverage already exist under `tests/`.
- `docs/architecture_CV-assistant.md`, `docs/implementation_plan_CV-assistant.md`, and `AGENTS.md` are the source-of-truth docs.
- The app is runnable and the standard quality gate is expected to pass.

## Target repository structure

- `AGENTS.md`: authoritative human-readable agent guide
- `docs/`: architecture, implementation plan, and contributor-facing technical docs
- `.streamlit/config.toml`: Streamlit theme and widget-palette configuration
- `src/ai_cv_assistant/`: all importable application code
- `src/ai_cv_assistant/schemas/`: Pydantic contracts and settings-facing models
- `src/ai_cv_assistant/adapters/`: external provider integrations only
- `src/ai_cv_assistant/services/`: feature logic
- `src/ai_cv_assistant/orchestrators/`: coordination only
- `src/ai_cv_assistant/storage/`: SQLite/session/artifact persistence
- `src/ai_cv_assistant/prompts/`: versioned prompt assets
- `src/ai_cv_assistant/ui/`: Streamlit UI only
- `tests/unit/`, `tests/integration/`, `tests/evals/`, `tests/fixtures/`, `tests/support/`
- `data/uploads/`, `data/artifacts/`, `data/eval_results/`

## Hard contracts

### Tooling and architecture

- Python target is 3.11.
- Use `uv` as the package manager and command runner.
- Use `ruff` for linting and formatting.
- Use `pyright` for static typing.
- Use `pydoclint` for docstring signature validation and keep it incremental.
- Keep `skylos` as the dead-code gate.
- Use the `src/` layout; do not place importable app code at repo root.
- Use local prek hooks that run `uv` commands so hooks and CI share the same toolchain.

### Boundary rules

- Vendor SDK calls belong in `adapters/` only.
- Business logic belongs in `services/`.
- Cross-service sequencing belongs in `orchestrators/`.
- Streamlit code must only collect inputs, call orchestrators, and render typed outputs.
- Prompts must live in files under `src/ai_cv_assistant/prompts/`.
- Public service inputs and outputs must use Pydantic models.
- Use `pydantic-settings` for environment-backed application settings.

### Domain contracts

- Maintain a shared analysis context built from `ParsedDocument`, `CandidateProfile`, and optional job description.
- ATS audit is an LLM-only rubric-based estimate, not a simulation of a specific ATS vendor.
- Match analysis is hybrid: embeddings for semantic similarity and an LLM for explanation.
- Prompt payloads should stay source-led and should reuse `services.prompt_payloads` instead of rebuilding local variants.
- Trust Check and related helper notes must stay deterministic, evidence-first, and non-duplicative.
- CV rewrite and cover letter generation must not invent facts.
- Claim validation is the protection layer for unsupported statements and should remain distinct from generation.
- Storage must persist typed `SessionState` in SQLite, store uploads and artifacts under run-scoped paths, reject both `/` and `\` in validated path parts, and fail closed on ownership or mirrored-column drift.
- Ingestion services should update the matching `SessionState` path/text fields whenever they create uploads or parsed-document artifacts.
- Upload persistence should use the same temp-file-plus-replace pattern as JSON artifacts.
- Profile extraction services should prune unsupported top-level and nested facts before persisting the generated `CandidateProfile` artifact.
- ATS audit, match analysis, CV rewrite, and cover letter services should persist their artifacts and update the matching `SessionState` paths, including grounding-review paths where applicable.
- Interview prep must use parsed CV plus match context, keep STAR hints source-grounded and fixed at three items, allow dynamic question counts, require explicit weak areas when gaps exist, and fail if retries still cannot produce the required artifact.
- Orchestrators own session lifecycle transitions, rerun behavior, and aggregate outputs.
- Stored-context reruns should start a new run in the same session and load prerequisites from the selected persisted snapshot.
- Optional workspace authoring features should mount through the review-workspace extension slot and refresh from persisted snapshots after feature actions complete.
- Human-facing downloads should flow through the shared export stack; keep JSON artifact/debug exports separate.
- Streamlit should stage uploads in temp paths, use a minimal settings-focused sidebar, show the active models and retries, and present finished runs as a stacked executive review.

## Implementation order

Build in this order unless the user explicitly asks for a different slice:
1. foundation and tooling;
2. schemas and settings;
3. adapters;
4. storage;
5. services;
6. orchestrator;
7. Streamlit UI;
8. tests and evals;
9. polish and presentation.

Avoid UI-first development that bypasses typed contracts or service boundaries.

## Core models and outputs

Reuse these planned contracts before creating new ones:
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

## Agent operating rules

- Read the relevant docs before changing architecture, folder layout, or service boundaries.
- Make the smallest change that fully solves the request without creating drift.
- Update tests in the same change when behavior, contracts, prompts, or storage formats change.
- Do not place business logic in `ui/` or long-lived prompt text inline in Python modules.
- Do not invent facts that are not supported by the CV or job description.
- If artifact paths, session data, or result schemas change, update storage logic, tests, and docs together.
- Do not add a second tooling stack for an existing concern without explicit approval.
- Keep prompts versioned in files under `src/ai_cv_assistant/prompts/`.

## Testing policy

- Use `python -m pytest` for the full suite when appropriate.
- Update or add focused tests for any changed behavior.
- Keep live evals opt-in.

## Maintenance

- Keep this file focused on durable repo-specific rules.
- Update it when the architecture, workflows, or contracts actually change.
