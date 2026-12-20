# CareerCopilot

CareerCopilot compares a CV with a job description and suggests ways to improve the application. It can draft cover letters and interview questions and checks suggested claims against the source material.

This portfolio snapshot includes fictional test documents. Run it locally with your own API key.

Last validated: 2026-04-10
Validation: Validated locally for repository baseline on 2026-03-21 (`uv sync --dev`, `uv run pre-commit install`, `uv run pre-commit run --all-files`, `uv run ruff check . --fix`, `uv run ruff format .`, `uv run pyright`, `uv run pytest`, `RUN_LIVE_EVALS=1 uv run pytest -m live_eval tests/evals/test_live_deepeval_execution.py -q`, `uv run python -m streamlit run src/ai_cv_assistant/ui/streamlit_app.py --server.headless true --server.port 8505 --browser.gatherUsageStats false`). Streamlit workflow/state and stacked-briefing presentation were additionally validated on 2026-03-22 with `uv run pytest tests/unit/ui/test_components.py tests/unit/ui/test_streamlit_app.py tests/integration/ui/test_streamlit_app.py -q`, `uv run ruff check src/ai_cv_assistant/ui/components.py src/ai_cv_assistant/ui/streamlit_app.py tests/integration/ui/test_streamlit_app.py tests/unit/ui/test_streamlit_app.py`, and `uv run pyright src/ai_cv_assistant/ui/components.py src/ai_cv_assistant/ui/streamlit_app.py`. Unified app-level retries plus claim-validation retry orchestration were additionally validated on 2026-03-23 with `uv run pytest -q`, `uv run ruff check .`, and `uv run pyright`. Streamlit responsive adaptation plus warm-tone simplification were additionally validated on 2026-03-23 with `uv run ruff check src/ai_cv_assistant/ui/components.py src/ai_cv_assistant/ui/streamlit_app.py tests/integration/ui/test_streamlit_app.py`, `uv run pyright src/ai_cv_assistant/ui/components.py src/ai_cv_assistant/ui/streamlit_app.py`, and `uv run pytest tests/unit/ui/test_components.py tests/unit/ui/test_streamlit_app.py tests/integration/ui/test_streamlit_app.py -q`. Streamlit design-system normalization plus Trust Check framing were additionally validated on 2026-03-23 with `uv run ruff check src/ai_cv_assistant/ui/components.py src/ai_cv_assistant/ui/streamlit_app.py tests/integration/ui/test_streamlit_app.py tests/unit/ui/test_streamlit_app.py tests/unit/ui/test_components.py`, `uv run pyright src/ai_cv_assistant/ui/components.py src/ai_cv_assistant/ui/streamlit_app.py`, and `uv run pytest tests/unit/ui/test_components.py tests/unit/ui/test_streamlit_app.py tests/integration/ui/test_streamlit_app.py -q`. The live eval suite stays opt-in and is not part of the default `uv run pytest` quality gate.

Phase-0 grounding enforcement, rerun-preservation, and retry-semantics changes were additionally validated on 2026-04-03 with `uv run ruff check src/ai_cv_assistant/config.py src/ai_cv_assistant/services/errors.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py tests/unit/test_config_smoke.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/services/test_cv_rewrite_service_integration.py tests/integration/services/test_cover_letter_service_integration.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/support/fixture_flow_support.py`, `uv run pyright src/ai_cv_assistant/config.py src/ai_cv_assistant/services/errors.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py tests/unit/test_config_smoke.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/services/test_cv_rewrite_service_integration.py tests/integration/services/test_cover_letter_service_integration.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/support/fixture_flow_support.py`, and `uv run pytest tests/unit/test_config_smoke.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/services/test_cv_rewrite_service_integration.py tests/integration/services/test_cover_letter_service_integration.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py -q`.
Weak-fit-branch rollback, advisory-only CV rewrite allowance, and mandatory cover-letter full-review policy were additionally validated on 2026-04-07 with `uv run pytest tests/unit/test_config_smoke.py tests/unit/schemas/test_rewrite_schema.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/services/test_grounding_review_service.py tests/unit/ui/test_streamlit_app.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py -q`, `uv run pytest tests/integration/services/test_cv_rewrite_service_integration.py tests/integration/services/test_cover_letter_service_integration.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_service_stack_flow.py -q`, `uv run ruff check src/ai_cv_assistant/config.py src/ai_cv_assistant/schemas/rewrite.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py src/ai_cv_assistant/ui/streamlit_app.py tests/unit/test_config_smoke.py tests/unit/schemas/test_rewrite_schema.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/services/test_grounding_review_service.py tests/unit/ui/test_streamlit_app.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py`, and `uv run pyright src/ai_cv_assistant/config.py src/ai_cv_assistant/schemas/rewrite.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py src/ai_cv_assistant/ui/streamlit_app.py tests/unit/test_config_smoke.py tests/unit/schemas/test_rewrite_schema.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/services/test_grounding_review_service.py tests/unit/ui/test_streamlit_app.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py tests/integration/services/test_cv_rewrite_service_integration.py tests/integration/services/test_cover_letter_service_integration.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_service_stack_flow.py`.

CareerCopilot is an AI CV Assistant focused on improving a CV for a target role.

Docstring-style gating plus advisory dead-code tooling were additionally validated on 2026-04-12 with `uv sync --dev`, `uv run ruff check .`, and `uv run pydoclint --config=pyproject.toml src`.

## Status

The current source-of-truth planning docs are:

- `docs/architecture_CV-assistant.md`
- `docs/implementation_plan_CV-assistant.md`
- `AGENTS.md`

The MVP stack is in place under `src/ai_cv_assistant/`:

- typed schemas for parsed documents, candidate profiles, ATS audit, matching, rewrite, cover letter, interview prep, and session state;
- adapters for OpenAI Responses API, Docling parsing, and embeddings;
- SQLite session storage plus JSON artifact persistence;
- ingestion, profile extraction, ATS audit, match analysis, CV rewrite, cover letter, claim validation, and interview prep services;
- a real orchestrator and runnable Streamlit UI;
- fixture-backed flow tests, a fixture-backed service-stack flow, and opt-in live execution for the adapter contract plus the ATS-only backend lane.

Storage conventions are documented in `docs/storage_notes_CV-assistant.md`.

## Local setup

```bash
uv sync --dev
uv run prek install -f
```

Provide an OpenAI key through `.env` or the shell environment:

```bash
OPENAI_API_KEY=...
RETRIES=1
GROUNDING_REVIEW_MODEL=
PROMPT_TELEMETRY_ENABLED=false
PROMPT_TOKEN_ESTIMATE_CHARS_PER_TOKEN=4.0
```

Grounding review now acts as a retry critic and warning source instead of a hard publication gate for CV rewrites and cover letters: retries still attempt to self-correct unsupported or overstated text, but if concerns remain after the retry budget the latest artifact is still shown with warnings and Trust Check context. Claim-validation findings surface as warnings after the app-level retry budget is exhausted, and unsupported text is highlighted inline in the owning section so users can decide whether to reuse it. `RETRIES` controls correction attempts after the first draft, while `OPENAI_MAX_RETRIES` still controls API transport retries. Leave `GROUNDING_REVIEW_MODEL` empty to reuse `OPENAI_MODEL` for the grounding critic. CV rewrite output may now be fully advisory when no grounded before/after example is justified.

Prompt telemetry is now opt-in. Set `PROMPT_TELEMETRY_ENABLED=true` and run with `LOG_LEVEL=DEBUG` to emit rough character and token-estimate diagnostics for the highest-cost backend prompt builders. `PROMPT_TOKEN_ESTIMATE_CHARS_PER_TOKEN` controls the coarse token-estimation heuristic and defaults to `4.0`.

## Run the UI

```bash
uv run streamlit run src/ai_cv_assistant/ui/streamlit_app.py
```

## Demo walkthrough

1. Upload a CV in PDF or DOCX form.
2. In the main workspace, choose one of four review types:
   - `Full Review`: ATS audit, role fit, rewrite guidance, cover letters, trust check, and interview prep.
   - `ATS Audit`: profile extraction plus ATS review, with or without a job description.
   - `Interview Prep`: role fit and interview prep without cover letters.
   - `Cover Letters`: role fit, grounded cover letters, and trust check without ATS or interview prep.
3. Paste the target role or upload the job description document.
4. For `Full Review` or `Cover Letters`, keep 1-3 cover letter tones selected.
5. Click `Run Review` in the main workspace.
6. Review the `Executive Summary` first, then move through the guided review sections that apply to that flow, including profile, ATS audit, role fit, `Rewrite Plan`, cover letter variants, `Trust Check`, interview prep, and `Artifacts`.
7. Use the review-packet download or per-section artifact downloads when you want reusable outputs.

## Testing

Default quality gate:

```bash
uv run prek run --all-files
uv run ruff check . --fix
uv run ruff format .
uv run pyright
uv run pytest
```

The local `prek` run now also includes a Radon complexity check on `src/` with `B/B/A` thresholds.

It also includes Ruff `D` rules for docstring style on present docstrings and a `pydoclint` signature-vs-docstring consistency pass tuned for the repo's mostly short-form Google-style docstrings. `skylos` runs as a blocking dead-code quality gate through prek.

Opt-in live execution:

```bash
RUN_LIVE_EVALS=1 uv run pytest -m live_eval tests/evals/test_openai_adapter_contract.py -q
RUN_LIVE_EVALS=1 uv run pytest -m live_eval tests/evals/test_live_deepeval_execution.py
```

The opt-in live tests require `OPENAI_API_KEY` and `RUN_LIVE_EVALS=1`. `tests/evals/test_openai_adapter_contract.py` is a focused live adapter contract check. `tests/evals/test_live_deepeval_execution.py` includes the real ATS-only backend lane plus DeepEval checks for ATS audit usefulness, match-analysis relevance, cover-letter grounding, and interview-prep relevance across the property-based scenarios in `tests/fixtures/eval_scenarios.json`, and writes JSON reports under the active `DATA_DIR/eval_results/` directory. The pytest live-eval run points `DATA_DIR` at a temporary test data directory, so reports stay isolated from the default local `data/` tree.

Expanded live DeepEval coverage across all property-based scenarios plus interview-prep relevance was additionally validated on 2026-04-03 with `uv run ruff check tests/support/fixture_flow_support.py tests/support/live_eval_support.py tests/evals/test_live_deepeval_execution.py tests/evals/test_eval_dataset.py`, `uv run pyright tests/support/fixture_flow_support.py tests/support/live_eval_support.py tests/evals/test_live_deepeval_execution.py tests/evals/test_eval_dataset.py`, `uv run pytest tests/evals/test_eval_dataset.py -q`, and `uv run pytest tests/evals/test_live_deepeval_execution.py -q`.

## Artifacts and results

By default, generated files live under `data/`:

- `data/uploads/` staged uploaded source files per session
- `data/artifacts/` validated JSON artifacts per session
- `data/eval_results/` opt-in live eval reports

If you override `DATA_DIR`, those locations move with it.

## Fixture and eval assets

- Fixture-backed orchestrator scenarios live under `tests/fixtures/`
- Property-based eval scenarios live in `tests/fixtures/eval_scenarios.json`
- Shared eval and fixture-backed service-stack helpers live under `tests/support/`

CI runs the same default quality path through `uv run prek run --all-files`.

## Project layout

- `.streamlit/config.toml` Streamlit theme and widget palette
- `src/ai_cv_assistant/` application code
- `tests/` unit, integration, and eval tests
- `docs/` architecture and implementation guidance
- `knowledge store` structured expertise records managed with `ml`
