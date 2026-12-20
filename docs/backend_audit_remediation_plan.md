# AI CV Assistant - Backend Audit Remediation Plan

Last validated: 2026-04-06
Validation: Updated after local remediation work. Active run ownership, stale-run rejection, and run-scoped upload/artifact persistence were validated locally on 2026-04-03 with `uv run ruff check src/ai_cv_assistant/storage/session_store.py src/ai_cv_assistant/storage/artifact_store.py src/ai_cv_assistant/storage/errors.py src/ai_cv_assistant/schemas/session.py src/ai_cv_assistant/services/ingestion_service.py src/ai_cv_assistant/services/profile_extraction_service.py src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/services/match_analysis_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py tests/unit/schemas/test_session_schema.py tests/integration/storage/test_session_store.py tests/integration/storage/test_artifact_store.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/support/fixture_flow_support.py tests/unit/services/test_ingestion_service.py tests/unit/services/test_profile_extraction_service.py tests/unit/services/test_ats_audit_service.py tests/unit/services/test_match_analysis_service.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/services/test_claim_validation_service.py tests/unit/services/test_interview_prep_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/integration/services/test_ats_audit_service_integration.py tests/integration/services/test_match_analysis_service_integration.py tests/integration/services/test_cv_rewrite_service_integration.py tests/integration/services/test_cover_letter_service_integration.py tests/integration/services/test_claim_validation_service_integration.py tests/integration/services/test_interview_prep_service_integration.py`, `uv run pyright src/ai_cv_assistant/storage/session_store.py src/ai_cv_assistant/storage/artifact_store.py src/ai_cv_assistant/storage/errors.py src/ai_cv_assistant/schemas/session.py src/ai_cv_assistant/services/ingestion_service.py src/ai_cv_assistant/services/profile_extraction_service.py src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/services/match_analysis_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py tests/unit/schemas/test_session_schema.py tests/integration/storage/test_session_store.py tests/integration/storage/test_artifact_store.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/support/fixture_flow_support.py tests/unit/services/test_ingestion_service.py tests/unit/services/test_profile_extraction_service.py tests/unit/services/test_ats_audit_service.py tests/unit/services/test_match_analysis_service.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/services/test_claim_validation_service.py tests/unit/services/test_interview_prep_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/integration/services/test_ats_audit_service_integration.py tests/integration/services/test_match_analysis_service_integration.py tests/integration/services/test_cv_rewrite_service_integration.py tests/integration/services/test_cover_letter_service_integration.py tests/integration/services/test_claim_validation_service_integration.py tests/integration/services/test_interview_prep_service_integration.py`, and `uv run pytest tests/unit/schemas/test_session_schema.py tests/integration/storage/test_session_store.py tests/integration/storage/test_artifact_store.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/unit/services/test_ingestion_service.py tests/unit/services/test_profile_extraction_service.py tests/unit/services/test_ats_audit_service.py tests/unit/services/test_match_analysis_service.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/services/test_claim_validation_service.py tests/unit/services/test_interview_prep_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/integration/services/test_ats_audit_service_integration.py tests/integration/services/test_match_analysis_service_integration.py tests/integration/services/test_cv_rewrite_service_integration.py tests/integration/services/test_cover_letter_service_integration.py tests/integration/services/test_claim_validation_service_integration.py tests/integration/services/test_interview_prep_service_integration.py -q`.
Validation update (2026-04-06): Documentation wording was aligned to the dynamic CV rewrite contract; this doc refresh did not run additional local test commands.

Further Phase-3 remediation was additionally validated on 2026-04-03 with `uv run pytest tests/unit/services/test_match_analysis_service.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py -q`.
Deterministic profile-grounding filters plus negative fixture-flow and storage-invariant coverage were additionally validated on 2026-04-03 with `uv run pytest tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py tests/integration/storage/test_artifact_store.py tests/integration/storage/test_session_store.py -q`, `uv run ruff check src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/support/fixture_flow_support.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py tests/integration/storage/test_artifact_store.py tests/integration/storage/test_session_store.py`, and `uv run pyright src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/support/fixture_flow_support.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py tests/integration/storage/test_artifact_store.py tests/integration/storage/test_session_store.py`.
Real Docling ingestion integration coverage plus interview-only negative fixture coverage were additionally validated on 2026-04-03 with `uv run pytest tests/integration/services/test_ingestion_service_integration.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py -q`, `uv run ruff check tests/integration/services/test_ingestion_service_integration.py tests/support/fixture_flow_support.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py tests/support/live_eval_support.py tests/evals/test_live_deepeval_execution.py`, and `uv run pyright tests/integration/services/test_ingestion_service_integration.py tests/support/fixture_flow_support.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py tests/support/live_eval_support.py tests/evals/test_live_deepeval_execution.py`. A true opt-in ATS-only live backend eval lane was added in `tests/evals/test_live_deepeval_execution.py` but not executed locally in this session because `OPENAI_API_KEY` and `RUN_LIVE_EVALS=1` were not set.
Cross-platform run-scoped path validation plus fixture rerun-failure restoration coverage were additionally validated on 2026-04-03 with `uv run pytest tests/integration/storage/test_artifact_store.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py tests/evals/test_openai_adapter_contract.py -q`, `uv run ruff check src/ai_cv_assistant/storage/artifact_store.py tests/integration/storage/test_artifact_store.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py tests/evals/test_openai_adapter_contract.py`, and `uv run pyright src/ai_cv_assistant/storage/artifact_store.py tests/integration/storage/test_artifact_store.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py tests/evals/test_openai_adapter_contract.py`. The new live adapter contract test was added but not executed locally in this session because `OPENAI_API_KEY` and `RUN_LIVE_EVALS=1` were not set.
SQLite column-vs-state_json parity enforcement plus late-stage rerun restoration coverage were additionally validated on 2026-04-03 with `uv run pytest tests/integration/storage/test_session_store.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py -q`, `uv run ruff check src/ai_cv_assistant/storage/session_store.py tests/integration/storage/test_session_store.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py`, and `uv run pyright src/ai_cv_assistant/storage/session_store.py tests/integration/storage/test_session_store.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py`.
OpenAI structured-schema compatibility plus short-path live-eval staging were additionally validated on 2026-04-03 with `uv run pytest tests/unit/adapters/test_openai_adapter.py tests/evals/test_openai_adapter_contract.py -q`, `uv run pytest tests/evals/test_live_deepeval_execution.py -q`, `uv run ruff check src/ai_cv_assistant/adapters/openai_adapter.py tests/unit/adapters/test_openai_adapter.py tests/support/service_stack_support.py tests/support/live_eval_support.py tests/evals/test_openai_adapter_contract.py tests/evals/test_live_deepeval_execution.py`, and `uv run pyright src/ai_cv_assistant/adapters/openai_adapter.py tests/unit/adapters/test_openai_adapter.py tests/support/service_stack_support.py tests/support/live_eval_support.py tests/evals/test_openai_adapter_contract.py tests/evals/test_live_deepeval_execution.py`.
Additional profile-summary grounding hardening plus grounding-review payload trimming were validated locally on 2026-04-03 with `uv run pytest tests/unit/services/test_grounding_review_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py -q`, `uv run ruff check src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`, and `uv run pyright src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`.
Transient SQLite lock-retry handling plus claim-validation payload trimming were validated locally on 2026-04-03 with `uv run pytest tests/integration/storage/test_session_store.py tests/unit/services/test_claim_validation_service.py tests/integration/services/test_claim_validation_service_integration.py -q`, `uv run ruff check src/ai_cv_assistant/storage/session_store.py src/ai_cv_assistant/services/claim_validation_service.py tests/integration/storage/test_session_store.py tests/unit/services/test_claim_validation_service.py tests/integration/services/test_claim_validation_service_integration.py`, and `uv run pyright src/ai_cv_assistant/storage/session_store.py src/ai_cv_assistant/services/claim_validation_service.py tests/integration/storage/test_session_store.py tests/unit/services/test_claim_validation_service.py tests/integration/services/test_claim_validation_service_integration.py`.
Explicit default orchestrator composition-root wiring was validated locally on 2026-04-03 with `uv run pytest tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/unit/ui/test_streamlit_app.py -q`, `uv run ruff check src/ai_cv_assistant/orchestrators/__init__.py src/ai_cv_assistant/orchestrators/factory.py src/ai_cv_assistant/ui/streamlit_app.py tests/support/live_eval_support.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py`, and `uv run pyright src/ai_cv_assistant/orchestrators/__init__.py src/ai_cv_assistant/orchestrators/factory.py src/ai_cv_assistant/ui/streamlit_app.py tests/support/live_eval_support.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py`.
CV rewrite prompt-payload trimming was additionally validated locally on 2026-04-03 with `uv run pytest tests/unit/services/test_cv_rewrite_service.py -q`, `uv run ruff check src/ai_cv_assistant/services/cv_rewrite_service.py tests/unit/services/test_cv_rewrite_service.py`, and `uv run pyright src/ai_cv_assistant/services/cv_rewrite_service.py tests/unit/services/test_cv_rewrite_service.py`.
Cover-letter prompt-payload trimming plus nested profile-grounding scalar pruning were additionally validated locally on 2026-04-03 with `uv run pytest tests/unit/services/test_cover_letter_service.py tests/integration/services/test_cover_letter_service_integration.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py -q`, `uv run ruff check src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_cover_letter_service.py tests/integration/services/test_cover_letter_service_integration.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`, and `uv run pyright src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_cover_letter_service.py tests/integration/services/test_cover_letter_service_integration.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`.
Summary-context-only `CandidateProfile` prompt payloads plus interview-prep payload trimming were additionally validated locally on 2026-04-03 with `uv run pytest tests/unit/services/test_prompt_payloads.py tests/unit/services/test_interview_prep_service.py tests/integration/services/test_interview_prep_service_integration.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_claim_validation_service.py tests/unit/services/test_ats_audit_service.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py -q`, `uv run ruff check src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_interview_prep_service.py tests/integration/services/test_interview_prep_service_integration.py`, and `uv run pyright src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_interview_prep_service.py tests/integration/services/test_interview_prep_service_integration.py`.
ATS prompt-payload trimming plus prompt-level parsed-CV-authority framing were additionally validated locally on 2026-04-03 with `uv run pytest tests/unit/services/test_ats_audit_service.py tests/integration/services/test_ats_audit_service_integration.py tests/unit/services/test_interview_prep_service.py tests/integration/services/test_interview_prep_service_integration.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py -q`, `uv run ruff check src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/prompts/ats_audit.md src/ai_cv_assistant/prompts/cv_rewrite.md src/ai_cv_assistant/prompts/cover_letter.md src/ai_cv_assistant/prompts/interview_prep.md tests/unit/services/test_ats_audit_service.py tests/integration/services/test_ats_audit_service_integration.py tests/unit/services/test_interview_prep_service.py tests/integration/services/test_interview_prep_service_integration.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py`, and `uv run pyright src/ai_cv_assistant/services/ats_audit_service.py tests/unit/services/test_ats_audit_service.py tests/integration/services/test_ats_audit_service_integration.py`.
Opt-in prompt-size telemetry plus stricter project/institution identity grounding were additionally validated locally on 2026-04-03 with `uv run pytest tests/unit/test_config_smoke.py tests/unit/services/test_prompt_telemetry.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_match_analysis_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py -q`, `uv run ruff check src/ai_cv_assistant/config.py src/ai_cv_assistant/services/prompt_telemetry.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/services/match_analysis_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/test_config_smoke.py tests/unit/services/test_prompt_telemetry.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_match_analysis_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py README.md`, and `uv run pyright src/ai_cv_assistant/config.py src/ai_cv_assistant/services/prompt_telemetry.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/services/match_analysis_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/test_config_smoke.py tests/unit/services/test_prompt_telemetry.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_match_analysis_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`.
Shared parsed-document prompt serializers plus additive nested `source_excerpt` provenance were additionally validated locally on 2026-04-03 with `uv run pytest tests/unit/services/test_prompt_payloads.py tests/unit/services/test_ats_audit_service.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/services/test_interview_prep_service.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_claim_validation_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py -q`, `uv run ruff check src/ai_cv_assistant/schemas/candidate.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`, and `uv run pyright src/ai_cv_assistant/schemas/candidate.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`.

## Purpose

This plan describes how to remediate the backend, orchestration, storage, prompt-contract, and test/eval issues identified in the 2026-04-03 backend system audit.

This plan is intentionally strict. It assumes the system should behave like a trustworthy, grounded AI assistant rather than a best-effort content generator.

This plan explicitly excludes frontend and visual design work.

## Executive Summary

The repository has a solid architectural baseline:

- schemas are typed and generally disciplined;
- prompts are stronger than average and encode real grounding intent;
- service boundaries are recognizable and mostly coherent;
- artifact persistence is reasonably careful.

However, several core product claims are not yet fully true in implementation.

The most serious problems are:

1. grounding review is effectively fail-open for CV rewrites and cover letters;
2. failed reruns can erase pointers to previously good outputs;
3. session persistence is not concurrency-safe;
4. shared mutable service state can leak review data across requests;
5. claim validation is materially weaker than its prompt and UI framing imply;
6. configuration wiring is inconsistent across services;
7. test and evaluation coverage overstates how much real backend behavior is exercised.

Until the critical and high-severity items in this plan are closed, the system should not be described as strongly grounded, highly reliable under reruns, or comprehensively validated end to end.

## Remediation Goals

The target state is:

1. generated artifacts only persist when they satisfy explicit safety policy;
2. failed runs never destroy previously usable outputs;
3. each run is isolated from other runs at the session, service, and storage layers;
4. trust-check outputs are complete, auditable, and honest about uncertainty;
5. extracted candidate facts cannot silently contaminate downstream matching and authoring;
6. configuration and dependencies are consistent across the entire stack;
7. automated validation accurately reflects what is and is not covered.

## Non-Negotiable Principles

All implementation work under this plan should follow these principles:

1. Fail closed on grounding and trust-check defects unless a documented policy explicitly allows a narrower exception.
2. Preserve the last known good output until a replacement has been fully generated, validated, and committed.
3. Treat every run as a distinct unit of work with explicit ownership over session mutations.
4. Do not claim a field, artifact, or workflow is validated unless the code and tests truly validate it.
5. Prefer explicit contracts, typed state, and deterministic checks over prompt-only assurances.
6. Keep the parsed CV as the highest authority for candidate evidence.
7. Keep documentation and validation claims honest, narrow, and current.

## Issue Inventory

The audit surfaced the following issues. Every item below is addressed later in this plan.

| ID | Severity | Issue | Primary Evidence |
| --- | --- | --- | --- |
| A1 | Critical | Grounding review is fail-open for CV rewrites and cover letters | `src/ai_cv_assistant/services/cv_rewrite_service.py`, `src/ai_cv_assistant/services/cover_letter_service.py` |
| A2 | Critical | Failed reruns can wipe previously good output pointers | `src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py` |
| A3 | High | Session updates are not concurrency-safe | `src/ai_cv_assistant/storage/session_store.py` |
| A4 | High | Shared mutable service state can leak grounding review data across sessions | `src/ai_cv_assistant/services/cv_rewrite_service.py`, `src/ai_cv_assistant/services/cover_letter_service.py` |
| A5 | High | Configuration and persistence wiring are inconsistent across services | `src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py`, multiple services |
| A6 | High | Claim validation lacks job-description, ATS, and match-analysis context | `src/ai_cv_assistant/services/claim_validation_service.py`, `src/ai_cv_assistant/prompts/claim_validation.md` |
| A7 | High | Claim validation can silently suppress missing reviews and dropped findings | `src/ai_cv_assistant/services/claim_validation_service.py`, `src/ai_cv_assistant/schemas/cover_letter.py` |
| A8 | High | Claim-validation sanitization coverage does not match what the prompt says is validated | `src/ai_cv_assistant/services/claim_validation_service.py`, `src/ai_cv_assistant/prompts/claim_validation.md` |
| A9 | High | Hallucinated candidate-profile facts can contaminate matching and generation | `src/ai_cv_assistant/services/profile_extraction_service.py`, `src/ai_cv_assistant/services/match_analysis_service.py` |
| A10 | Medium-High | Language policy falls back to English when detection is uncertain | `src/ai_cv_assistant/services/language_policy.py` |
| A11 | Medium-High | Interview prep generation is less resilient than the other authoring flows | `src/ai_cv_assistant/services/interview_prep_service.py` |
| A12 | Medium | Retry semantics are inconsistent; `RETRIES=0` can skip interview prep entirely | `src/ai_cv_assistant/config.py`, `src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py` |
| A13 | Medium | Retry failure handling is inconsistent across artifact types | `src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py` |
| A14 | High | SQLite resilience is weak under concurrent access | `src/ai_cv_assistant/storage/session_store.py` |
| A15 | Medium | Upload persistence is not atomic | `src/ai_cv_assistant/storage/artifact_store.py`, `src/ai_cv_assistant/services/ingestion_service.py` |
| A16 | Medium | Token and cost amplification are higher than necessary | multiple services |
| A17 | High | “Live eval” and “real service stack” coverage are largely fixture-backed or static | `tests/evals/test_live_deepeval_execution.py`, `tests/support/live_eval_support.py`, `tests/support/service_stack_support.py` |
| A18 | High | Fixture flow tests hardcode happy-path semantics and can mask regressions | `tests/support/fixture_flow_support.py`, fixture flow tests |
| A19 | Medium | Adapter and parser boundaries are over-mocked; integration contract safety net is thin | adapter unit tests, ingestion integration tests |
| A20 | Medium | Storage tests miss important invariants and path-edge cases | storage integration tests, `docs/storage_notes_CV-assistant.md` |
| A21 | Medium | Contributor docs drift and overstate validation coverage | `README.md`, `docs/architecture_CV-assistant.md`, `docs/implementation_plan_CV-assistant.md` |

## Workstream 1 - Safety Gates and Grounded Output Integrity

This workstream addresses A1, A6, A7, A8, A9, A10, A11, A12, and A13.

### 1.1 Grounding Review Must Become Enforceable

Status: Implemented on 2026-04-03. Grounding review now fails closed by default via explicit enforcement policy, candidate-facing rewrite and cover-letter artifacts persist only when allowed by that policy, and the review artifact remains inspectable when persistence is blocked.

#### Problem

CV rewrite and cover letter services currently persist artifacts even when the final grounding review verdict is `warn` or `fail`.

That means the system is capable of storing and presenting outputs that its own critic has judged materially unsafe.

#### Target State

- `fail` never persists the candidate-facing artifact.
- `warn` persists only if an explicit policy allows it.
- the persisted review artifact always records the final verdict and rationale;
- the orchestrator only surfaces grounding warnings for outputs that were intentionally allowed by policy.

#### Implementation Plan

1. Introduce an explicit grounding-enforcement policy in `AppSettings`.
2. Define allowed values narrowly, for example:
   - `pass_only`
   - `pass_or_warn`
3. Default production behavior to `pass_only`.
4. Update `CVRewriteService` and `CoverLetterService` so the final review verdict is checked before artifact persistence.
5. Preserve the review artifact and the error context when blocking persistence so failures remain debuggable.
6. Replace implicit “warnings after retries” behavior with an explicit policy decision made in one place.
7. Update orchestration warning collection so `warn` messages only appear for artifacts that actually passed the configured enforcement policy.

#### Required Tests

- service tests proving `fail` blocks artifact persistence;
- service tests proving `warn` blocks by default and persists only under explicit opt-in policy;
- orchestrator tests proving blocked artifacts do not become current session outputs;
- integration tests proving review artifacts remain inspectable even when candidate-facing artifacts are rejected.

#### Definition of Done

- no code path persists a rewrite or cover letter after a terminal `fail` verdict;
- warning-based persistence is impossible unless the config explicitly allows it;
- docs and README language no longer imply unconditional warning-mode persistence.

### 1.2 Claim Validation Must Receive the Context It Claims to Use

Status: Implemented on 2026-04-03. Claim validation now receives optional parsed job description, ATS audit, and match analysis context, and orchestrator call sites pass those inputs when available.

#### Problem

The claim-validation prompt reasons about job-description-only content, ATS context, and match gaps, but the service currently provides only candidate profile, parsed CV, and generated artifacts.

#### Target State

Claim validation receives exactly the contextual inputs needed to make the distinctions required by its own prompt.

#### Implementation Plan

1. Expand `ClaimValidationService.validate_claims(...)` to accept:
   - optional parsed job description;
   - optional ATS audit result;
   - optional match analysis result.
2. Update orchestrator call sites to pass those objects whenever available.
3. Refactor `_build_input_text(...)` so the prompt receives context grouped by role:
   - candidate evidence;
   - target-role context;
   - generated artifacts.
4. Keep the parsed CV and generated `observed_text` fields verbatim.
5. Ensure the prompt and service signatures stay aligned going forward.

#### Required Tests

- unit tests where JD-only workflows should be judged as unsupported when not present in the CV;
- interview-prep tests where explicit gap-based questions are allowed but false candidate premises are not;
- regression tests covering ATS- and match-derived guidance.

#### Definition of Done

- prompt assumptions and service inputs match;
- claim validation no longer relies on missing context to infer intent.

### 1.3 Claim Validation Must Be Complete, Not Selectively Cleaned

Status: Implemented on 2026-04-03. Claim validation now enforces artifact-review completeness, keeps searchable coverage aligned with the prompt, and fails when a supplied artifact review is missing or cannot be anchored to observed generated text.

#### Problem

The current sanitization path can silently remove findings or even omit whole artifact reviews without failing. Searchable text coverage also excludes some fields the prompt says are being validated.

#### Target State

- every provided artifact gets a corresponding review;
- every validated field is searchable for anchoring;
- dropped findings are treated as explicit failures or surfaced warnings, not quietly deleted.

#### Implementation Plan

1. Strengthen `ClaimValidationResult` invariants so every supplied artifact must yield exactly one artifact review.
2. Add service-level checks after model coercion to verify review completeness against provided inputs.
3. Expand searchable coverage for CV rewrite and interview prep to include every field the prompt claims to validate, including:
   - rewrite-plan `overview` text;
   - rewrite section labels/rationales;
   - rewrite item `guidance` plus `sections[].items[].rewrite.rewritten_text` where rewrite claims are present;
   - interview question rationales if they remain in scope.
4. If a field is intentionally out of scope, narrow the prompt and docs instead of pretending it was validated.
5. Replace silent filtering with one of two explicit behaviors:
   - fail the validation stage when anchoring breaks unexpectedly; or
   - preserve the finding and mark it as unaligned with a separate explicit flag.
6. Add metrics or structured logging for dropped findings so regressions are visible.

#### Required Tests

- tests where the model omits one artifact review and the service rejects the result;
- tests where unsupported findings reference advisory fields and remain anchored;
- tests covering multilingual normalization and excerpt matching.

#### Definition of Done

- no provided artifact can “pass” claim validation by omission;
- validated-field coverage is honest and enforced.

### 1.4 CandidateProfile Must Stop Being an Unverified Source of Truth

Status: Implemented on 2026-04-03. Match analysis now uses parsed-CV snippets as the authoritative semantic-evidence source, downstream prompt builders now serialize `CandidateProfile` as summary context only instead of equal-evidence prose, prompt assets now frame `CandidateProfile` as summary context only with parsed CV as the authoritative evidence source, and profile extraction now deterministically prunes unsupported top-level summary/contact fields plus unsupported nested scalar facts and structured skills, experience entries, projects, certifications, and education items before persistence while requiring source-backed project names and education institutions before those items survive. The schema is now broadly provenance-aware for prompt-material profile summary fields via additive nested `source_excerpt` metadata, nested `field_source_excerpts`/`technology_source_excerpts` maps, top-level `full_name_source_excerpt`/`headline_source_excerpt`/`summary_source_excerpt`/`location_source_excerpt`, and flat-list provenance maps for skills, certifications, and languages, while keeping downstream prompt payloads summary-only and provenance-free by default.

#### Problem

Profile extraction is a single LLM pass with schema coercion. Downstream matching then treats profile fields as evidence, so extraction hallucinations can propagate into scores and generation.

#### Target State

- `CandidateProfile` is either grounded before downstream use, or downstream consumers treat it as a lossy summary rather than primary evidence.

#### Implementation Plan

1. Short-term hardening:
   - treat parsed-document evidence as authoritative in match analysis;
   - stop allowing profile-only facts to dominate evidence sets when they cannot be traced to parsed CV text.
2. Medium-term hardening:
   - add profile extraction grounding checks, either deterministic or LLM-reviewed;
   - require extracted experience, skills, and project facts to be linked to source snippets or source sections.
3. Consider evolving `CandidateProfile` into a partially provenance-aware structure, for example by storing optional evidence excerpts or source references for high-risk fields.
4. Add selective deterministic checks for common failure modes:
   - invented tools;
   - invented companies;
   - inflated role seniority;
   - project claims unsupported by parsed text.

#### Required Tests

- tests where profile extraction invents a skill and downstream matching refuses to treat it as strong evidence;
- tests where parsed CV and profile disagree and parsed CV wins;
- regression tests on extracted experience and project evidence.

#### Definition of Done

- downstream matching and authoring cannot silently inherit unsupported profile facts as if they were ground truth.

### 1.5 Language Policy Must Not Silently Force English When Detection Is Weak

Status: Implemented on 2026-04-03. Uncertain language detection now preserves parsed-CV/source language instead of silently forcing English, and downstream generation instructions keep source-derived text verbatim.

#### Problem

The language-policy fallback forces English whenever detection is uncertain or the text is short.

#### Target State

- uncertain detection preserves source language rather than defaulting to English;
- prompts instruct models not to translate candidate-facing content when the dominant language is unknown.

#### Implementation Plan

1. Replace `DEFAULT_OUTPUT_LANGUAGE = "en"` behavior with a safer unknown-language path.
2. Change language instructions so uncertain cases read more like:
   - “preserve the language of the parsed CV text and do not translate source-derived content.”
3. Add handling for short, mixed-language, and noisy CV text.
4. Review all consumers of `build_cv_language_instruction(...)` so they can tolerate an unknown language gracefully.

#### Required Tests

- short CV text detection tests;
- mixed-language CV tests;
- regression tests proving generated outputs are not forced into English when language is uncertain.

#### Definition of Done

- no user-visible generation path silently switches to English merely because detection was inconclusive.

### 1.6 Interview Prep Must Reach the Same Reliability Standard as Other Authoring Stages

Status: Implemented on 2026-04-03. Interview prep now has internal corrective retries, deterministic validation, unchanged-output detection, and explicit terminal failure semantics aligned with the broader authoring pipeline.

#### Problem

Interview prep is less resilient than rewrite and cover letter generation. It lacks comparable internal retry logic and mechanical hardening.

#### Target State

Interview prep follows the same basic quality bar as the other authoring services: structured generation, deterministic validation, corrective retry where appropriate, and explicit failure semantics.

#### Implementation Plan

1. Add an internal interview-prep retry loop for schema and mechanical validation failures.
2. Reuse the same retry-feedback approach used in rewrite and cover letter services.
3. Define deterministic interview-prep checks more clearly, including:
   - required gap-aligned weak areas when gaps exist;
   - STAR hint consistency;
   - prohibition on unsupported candidate premises.
4. Keep orchestration-level trust-check retries, but do not rely on them as the first and only resilience layer.

#### Required Tests

- interview-prep unit tests covering malformed model output, retry, and terminal failure behavior;
- orchestrator tests proving consistent fallback behavior across authoring stages.

#### Definition of Done

- interview prep no longer behaves like a second-class generation path.

### 1.7 Retry Semantics Must Be Unified and Explicit

Status: Mostly implemented on 2026-04-03. `RETRIES` already means additional correction attempts after the first attempt, the misleading interview helper hook is gone, and full-analysis terminal policy is now explicit: CV rewrite and cover letter continue with warnings while preserving the last successful draft, while interview prep remains run-fatal. Cost/payload work still remains under A16.

#### Problem

Retry behavior is inconsistent across services and the orchestrator. `RETRIES=0` can currently skip interview prep entirely. Some artifacts fail hard, others degrade silently.

#### Target State

- one shared definition of attempts versus retries;
- one explicit per-artifact policy for terminal behavior;
- no misleading no-op methods or dead contract hooks.

#### Implementation Plan

1. Decide whether the setting represents retry count or max attempt count.
2. Rename if needed for clarity, for example:
   - `MAX_ATTEMPTS`; or
   - `RETRIES_AFTER_FIRST_ATTEMPT`.
3. Standardize helper logic across services and orchestrator.
4. Fix interview-prep loop semantics so a valid config never means zero total attempts unless explicitly intended.
5. Implement or remove `_ensure_claim_validation_passed()` so the codebase has no fake safety hook.
6. Define one terminal policy per artifact type:
   - preserve previous artifact and warn;
   - fail run;
   - or block artifact while preserving unrelated completed outputs.
7. Document these policies precisely.

#### Required Tests

- configuration tests for zero, one, and multiple retry settings;
- orchestrator tests proving consistent terminal behavior across rewrite, cover letter, and interview prep.

#### Definition of Done

- retry semantics are explainable in one paragraph and behave the same way everywhere they should.

## Workstream 2 - Session Integrity, Persistence, and Concurrency

This workstream addresses A2, A3, A4, A14, and A15.

### 2.1 Failed Reruns Must Never Destroy Last Known Good Results

Status: Implemented on 2026-04-03. Failed reruns now restore prior output pointers by default, preserve the last completed ATS/match/authoring outputs, and keep run-local failures from replacing previously committed artifacts.

#### Problem

Session finalization currently clears broad sets of output fields, and failure handling restores only inputs.

#### Target State

- a failed rerun leaves the last completed output pointers intact unless a replacement has been fully committed;
- each run can be reasoned about independently.

#### Implementation Plan

1. Introduce run-scoped output tracking in the orchestrator.
2. Stop mutating the session’s “current output” pointers until a new artifact is both persisted and accepted.
3. Separate these concepts in the session model:
   - last known good committed outputs;
   - outputs produced during the current in-progress run;
   - run-local warnings and errors.
4. Update failure handling so it restores prior outputs by default.
5. Add regression tests for partial reruns where upstream outputs already exist.

#### Required Tests

- rerun failure tests proving previous ATS, match, rewrite, cover letter, and interview artifacts survive;
- tests proving newly failed outputs do not replace old ones.

#### Definition of Done

- transient rerun failures no longer destroy usable prior results.

### 2.2 Session Mutations Must Be Concurrency-Safe

Status: Implemented on 2026-04-03 via `SessionState.active_run_id`, conditional session ownership checks in `SessionStore`, orchestrator-owned `run_id` propagation, and run-scoped upload/artifact persistence.

#### Problem

The session store uses read-modify-write updates without version checks or run ownership. Two overlapping runs can overwrite each other.

#### Target State

- session updates are guarded by optimistic locking or explicit run ownership;
- overlapping writes cannot silently clobber state.

#### Implementation Plan

1. Persist `active_run_id` in `SessionState` and claim a fresh `run_id` at orchestration start.
2. Require orchestrator and service session reads/writes to provide the expected active run owner.
3. Reject finalize or patch operations from stale runs.
4. Persist orchestrated uploads and artifacts under run-scoped directories so superseded runs cannot overwrite the active run's files.
5. Keep SQLite WAL mode and busy timeout as the baseline local-resilience posture.

#### Required Tests

- storage tests simulating stale version updates;
- orchestrator tests proving stale runs cannot null out newer outputs.

#### Definition of Done

- a slower or stale run cannot overwrite a newer session state without detection.

### 2.3 Shared Mutable Service State Must Be Removed

Status: Implemented on 2026-04-03. Grounding review state is returned directly through service responses and orchestration flow instead of being cached on reusable service instances.

#### Problem

Long-lived services store the last grounding review on instance state, which is unsafe once those services are reused.

#### Target State

- services are stateless across requests or explicitly scoped per run;
- review state is returned, not cached on the service object.

#### Implementation Plan

1. Remove `last_grounding_review` mutable storage from reusable service instances.
2. Return review information as part of the service response or a typed wrapper object.
3. Update orchestrator call sites to consume returned review objects directly.
4. Audit other services for hidden cross-request state.

#### Required Tests

- concurrency-oriented unit tests proving one service instance cannot leak another run’s review state.

#### Definition of Done

- no backend service relies on mutable request residue stored on a cached service instance.

### 2.4 SQLite Must Be Hardened for Real Concurrent Use

Status: Implemented on 2026-04-03. SessionStore now enables WAL mode, applies a busy timeout on every connection, uses explicit write transactions, and retries narrow transient SQLite lock-contention errors at public write entrypoints while still surfacing exhausted lock failures as typed storage errors.

#### Problem

The current SQLite usage has no busy timeout, no WAL mode, and no targeted handling for lock contention.

#### Target State

- transient lock contention becomes survivable;
- storage behavior is predictable under overlapping requests.

#### Implementation Plan

1. Enable WAL mode during database initialization.
2. Configure a busy timeout on all SQLite connections.
3. Wrap writes in explicit transactions where beneficial.
4. Add narrow retry logic for transient lock errors.
5. Document expected concurrency limits and deployment assumptions.

#### Required Tests

- integration tests simulating overlapping writes;
- tests proving `database is locked` is retried or surfaced as a typed storage failure.

#### Definition of Done

- ordinary overlapping writes no longer fail immediately due to default SQLite fragility.

### 2.5 Upload Persistence Must Become Atomic

Status: Implemented on 2026-04-03. Upload persistence now uses the same temp-file-plus-replace discipline as JSON artifacts, and overwrite-failure tests prove previously committed uploads survive failed rewrites.

#### Problem

JSON artifacts are written atomically, but uploaded files are copied directly.

#### Target State

- uploaded documents follow the same atomic-write discipline as JSON artifacts.

#### Implementation Plan

1. Copy uploads to a temporary file inside the destination directory.
2. Replace into final position only after the copy succeeds.
3. Ensure cleanup preserves previously committed uploads during reruns.

#### Required Tests

- ingestion tests covering interrupted copy cleanup and atomic replace semantics;
- tests proving existing recorded uploads are not deleted by failed overwrites.

#### Definition of Done

- no partially copied upload can end up at the final persisted path.

## Workstream 3 - Dependency Injection and Composition Integrity

This workstream addresses A5.

### 3.1 Build a Real Composition Root

Status: Implemented on 2026-04-03. Default app and live-backend runtime wiring now use an explicit composition helper that builds one shared `AppSettings`, `SessionStore`, `ArtifactStore`, and `GroundingReviewService` graph, while direct `CVAssistantOrchestrator(...)` construction remains available for tests and intentionally custom dependency stacks.

#### Problem

Some services receive shared settings from the orchestrator; others instantiate fresh defaults internally. That creates inconsistent models, timeouts, stores, and data directories.

#### Target State

- one run uses one shared settings object and one coherent dependency graph;
- services are constructed through a composition root rather than by opportunistic defaults.

#### Implementation Plan

1. Update all service constructors to accept `AppSettings` explicitly.
2. Ensure every default dependency created internally uses the same provided settings.
3. Move service construction into a centralized factory or orchestrator composition helper.
4. Avoid mixing `OpenAIAdapter()` with `OpenAIAdapter(settings=self._settings)` patterns.
5. Align `ArtifactStore`, `SessionStore`, and any future stores under the same settings instance.

#### Required Tests

- tests proving `DATA_DIR` override is respected consistently across all services;
- tests proving custom model and timeout settings propagate everywhere.

#### Definition of Done

- no service silently constructs a storage or adapter dependency with a different settings context than the current run.

## Workstream 4 - Cost, Payload Discipline, and Operational Efficiency

This workstream addresses A16.

### 4.1 Reduce Repeated LLM Payload Inflation

Status: Implemented on 2026-04-03. Retry loops already reuse built input text within services, grounding review now trims repeated parsed-document and review-context payloads instead of serializing full parser metadata and markdown content on every pass, claim validation now does the same for parsed CV/JD plus ATS and match-analysis context, CV rewrite and cover-letter generation now trim parsed CV/JD payloads to raw text plus minimal source metadata, both interview prep and ATS audit now follow the same parsed-document trimming pattern, the common trimmed parsed-document payload is now centralized in shared serializers under `services.prompt_payloads`, low-risk generation services now reuse a shared normalized analysis-context block for summary-only `CandidateProfile` plus parsed CV and optional parsed JD context, review flows now reuse shared trimmed ATS and match-analysis payload helpers plus a shared review-context block, match-analysis explanation input now reuses the shared analysis-context helpers, and prompt-size telemetry is now available as an opt-in rough-estimate debug tool for the highest-cost prompt builders.

#### Problem

Multiple stages repeatedly serialize full parsed CVs, candidate profiles, job descriptions, and prior results into successive LLM calls and retries.

#### Target State

- every stage receives the minimum context required for correctness;
- retries reuse normalized context rather than rebuilding massive prompt payloads from scratch where possible;
- token use becomes measurable and bounded.

#### Implementation Plan

1. Inventory the largest prompt payload builders across services.
2. Split context into:
   - invariant run context;
   - stage-specific evidence;
   - retry feedback.
3. Cache or precompute normalized context once per run when safe.
4. Trim parsed-document payloads to the specific sections needed by each stage.
5. Add prompt-size logging or token-estimate telemetry in debug mode.
6. Reassess any stage that sends full upstream artifacts when only a subset is needed.

#### Required Tests

- snapshot-style unit tests on prompt builders to enforce bounded payload growth;
- regression tests ensuring trimmed payloads still preserve grounding-critical evidence.

#### Definition of Done

- the backend no longer pays repeated full-context cost where narrow context would suffice.

## Workstream 5 - Test, Eval, and Fixture Credibility

This workstream addresses A17, A18, A19, and A20.

### 5.1 Reclassify Fixture-Based Coverage Honestly

Status: Implemented on 2026-04-03. Fixture-backed service-stack helpers, tests, and contributor docs now describe those lanes as fixture-backed scenario coverage rather than real backend execution.

#### Problem

Several tests currently read like realistic backend coverage while actually using static generators, always-pass grounding review, and fake document parsing.

#### Target State

- fixture tests are kept, but described accurately as fixture-stack or scenario-shape tests;
- stronger names reduce false confidence.

#### Implementation Plan

1. Rename helper abstractions and tests to reflect fixture-backed behavior.
2. Remove language such as “real service stack” where the key external boundaries are stubbed or static.
3. Keep fixture tests for fast shape validation, but stop treating them as proof of backend realism.

#### Required Tests

- no new tests required solely for renaming, but affected docs and test names must be updated together.

#### Definition of Done

- the test suite no longer over-communicates how realistic its fixture-backed layers are.

### 5.2 Add a True Opt-In Backend End-to-End Path

Status: Implemented on 2026-04-03. The live-eval suite now includes a true ATS-only backend lane that uses the real orchestrator plus real PDF/DOCX parsing and real OpenAI-backed ATS generation, and it passed locally once `OPENAI_API_KEY` and `RUN_LIVE_EVALS=1` were set.

#### Problem

There is no sufficiently realistic automated path that exercises real OpenAI-structured generation, real grounding review, and real parsing together.

#### Target State

- at least one opt-in backend E2E lane exists and is clearly marked as paid/flaky but realistic.

#### Implementation Plan

1. Add an opt-in E2E test lane that uses:
   - real `OpenAIAdapter`;
   - real `GroundingReviewService`;
   - real `DoclingAdapter` on tiny fixture documents;
   - real storage.
2. Keep it behind an explicit pytest marker and environment gate.
3. Cover both happy path and at least one failure path, such as malformed structured output or review rejection.
4. Persist the produced artifacts and reports under isolated test data directories.

#### Required Tests

- new opt-in E2E tests;
- report assertions for the generated artifact set and failure summaries.

#### Definition of Done

- the repository has at least one realistic automated path that proves the real backend works together.

### 5.3 Add Negative Fixture Scenarios and Contract Tests

Status: Implemented on 2026-04-03. Fixture-backed orchestrator flows now cover unsupported-claim warnings, missing artifact-review failures for both CV rewrite and cover-letter outputs, grounding-blocked optional artifacts for both CV rewrite and cover letter, interview-only unsupported-claim warnings, rerun-failure restoration after a mid-pipeline session-write failure, and late-stage rerun restoration after claim-validation persistence fails. A dedicated fixture storage-write-failure scenario remains optional symmetry rather than a meaningful remaining gap.

#### Problem

Current fixture flows are heavily happy-path and can mask regressions in unsupported-claim handling, storage behavior, and orchestration semantics.

#### Target State

- fixtures cover representative failure and edge cases rather than only polished ideal runs.

#### Implementation Plan

1. Add fixture scenarios for:
   - unsupported claims;
   - missing artifact reviews;
   - failed grounding review;
   - storage write failure;
   - stale output preservation on rerun failure.
2. Ensure fixture services mimic stricter contract behavior instead of silently passing everything.
3. Distinguish fixture convenience from contract fidelity.

#### Required Tests

- new orchestrator fixture-flow scenarios for negative paths.

#### Definition of Done

- fixture tests can catch contract regressions instead of only confirming the harness still works.

### 5.4 Strengthen Adapter, Parser, and Storage Integration Tests

Status: Implemented on 2026-04-03. Storage coverage now includes overwrite-failure preservation for uploads and JSON artifacts, legacy `active_run_id` schema migration, cross-platform run-id/path-separator rejection, explicit invalid upload `target_name` and artifact/session Windows-separator rejection, read-time and update-time SQLite column-vs-`state_json` parity enforcement, one real Docling DOCX parse boundary, and a passing opt-in OpenAI adapter contract test.

#### Problem

Adapters are mostly unit-tested with mocks. Storage tests miss some important invariants and path-edge cases.

#### Target State

- adapter contract tests and storage invariants guard the thin but critical boundaries that can break silently.

#### Implementation Plan

1. Add opt-in adapter contract tests for OpenAI structured-output behavior.
2. Add at least one ingestion integration test using the real parser boundary.
3. Expand storage tests to cover:
   - SQLite column and `state_json` parity;
   - invalid upload target names and path traversal attempts;
   - Windows path separators;
   - corruption scenarios where stored columns and JSON disagree.

#### Required Tests

- new adapter contract tests;
- expanded storage integration tests;
- ingestion integration tests with real parser usage.

#### Definition of Done

- the highest-risk backend boundaries are covered by more than mocks and happy-path fixtures.

## Workstream 6 - Documentation and Validation Honesty

This workstream addresses A21 and also supports A17 through A20.

### 6.1 Correct Source-of-Truth Documentation

Status: Implemented on 2026-04-03. Contributor-facing docs now reflect the current cover-letter contract, distinguish fixture-backed validation from opt-in live backend coverage, and keep remediation-plan status notes aligned with implemented backend behavior.

#### Problem

Contributor-facing docs overstate some coverage and drift from the current backend contract, including cover-letter variant expectations and live-eval realism.

#### Target State

- docs describe the current system truthfully and precisely;
- validation statements distinguish fixture-backed validation from real boundary validation.

#### Implementation Plan

1. Update `README.md`, `docs/architecture_CV-assistant.md`, and `docs/implementation_plan_CV-assistant.md` to reflect the current cover-letter contract of 1-3 requested tones with exactly one grounded variant per requested tone.
2. Replace overly broad validation statements with narrower language that states exactly what was exercised.
3. Distinguish:
   - unit-tested with mocks;
   - integration-tested with real local storage;
   - fixture-backed scenario tested;
   - opt-in live external boundary tested.
4. Update storage notes if any persistence behavior changes under this remediation plan.

#### Required Validation

- contributor-facing docs touched under this workstream must refresh `Last validated` and `Validation` metadata.

#### Definition of Done

- documentation no longer promises stronger safety or validation than the code and tests can support.

## Rollout Order

The work should be delivered in the following order.

### Phase 0 - Immediate Safety Corrections

Complete first:

1. A1 grounding enforcement;
2. A2 rerun-safe output preservation;
3. A4 mutable service state removal;
4. A12 retry semantics fix;
5. A21 doc honesty update where current wording is actively misleading.

Reason:

These are the highest-leverage corrections to stop unsafe persistence, accidental data loss, and misleading product claims.

### Phase 1 - Trust-Check Integrity

Complete next:

1. A6 claim-validation context expansion;
2. A7 review completeness enforcement;
3. A8 searchable coverage and dropped-finding policy;
4. A11 interview-prep reliability hardening;
5. A10 language-policy correction.

Reason:

This phase makes the “Trust Check” and grounded-generation story materially true.

### Phase 2 - State, Storage, and Composition Hardening

Complete next:

1. A3 concurrency-safe session mutations;
2. A14 SQLite resilience;
3. A15 atomic uploads;
4. A5 dependency and settings consistency.

Reason:

This phase turns the system from a mostly single-user happy-path app into something that behaves predictably under real usage.

### Phase 3 - Evidence Quality and Cost Discipline

Complete next:

1. A9 profile-grounding hardening;
2. A13 consistent terminal retry policy;
3. A16 payload and token-cost reduction.

Reason:

This phase improves both factual reliability and operating efficiency.

### Phase 4 - Test and Eval Credibility

Complete next:

1. A17 realistic E2E lane and honest naming;
2. A18 negative fixture scenarios;
3. A19 adapter/parser contract tests;
4. A20 stronger storage invariants.

Reason:

This phase upgrades the repository from “tests exist” to “tests prove the right things.”

## Cross-Cutting Acceptance Criteria

This plan is complete only when all of the following are true:

1. no candidate-facing artifact can persist after a terminal `fail` grounding verdict;
2. failed reruns preserve last known good outputs;
3. session writes reject stale concurrent updates;
4. no cached service object stores mutable per-run review state;
5. claim validation fails or explicitly reports incompleteness instead of silently cleaning it away;
6. parsed CV remains the strongest source of truth for candidate evidence;
7. uncertain language detection does not silently force English output;
8. retry behavior is uniform and documented;
9. at least one realistic opt-in backend E2E path exists;
10. docs state exactly what is validated and how.

## Recommended Delivery Slices

To keep risk controlled, the implementation should be broken into small vertical slices.

### Slice 1

- grounding enforcement policy;
- rewrite and cover-letter persistence gating;
- updated service and orchestrator tests.

### Slice 2

- rerun-safe session finalization;
- output-pointer preservation tests;
- documentation update for changed warning/failure behavior.

### Slice 3

- claim-validation contract strengthening;
- prompt/service alignment;
- negative trust-check tests.

### Slice 4

- session optimistic locking;
- SQLite hardening;
- atomic upload persistence.

### Slice 5

- composition root cleanup;
- consistent settings injection;
- adapter/store propagation tests.

### Slice 6

- profile-grounding hardening;
- match-analysis evidence tightening;
- multilingual-language fallback correction.

### Slice 7

- realistic opt-in E2E path;
- fixture reclassification;
- storage and adapter contract expansion.

## Risks During Remediation

The remediation work itself carries some predictable risks.

1. Tightening safety gates will initially increase run failures or blocked artifacts. This is expected and healthy.
2. Stronger trust-check enforcement may expose prompt weaknesses that were previously hidden by silent filtering.
3. Session-model changes may require careful migration or backward-compatible loading for persisted data.
4. Realistic live tests will be slower, costlier, and sometimes flaky. They must remain opt-in.
5. Profile-grounding hardening may reduce match scores or generation assertiveness until prompts are rebalanced.

These are acceptable tradeoffs. The system should prefer explicit failure over polished but untrustworthy behavior.

## Recommended Ownership by Area

If work is split across contributors, group it like this:

1. Safety and trust-check pipeline: rewrite, cover letter, claim validation, prompts.
2. Orchestration and persistence: session state, rerun behavior, concurrency, SQLite, uploads.
3. Composition and configuration: service construction, shared settings, dependency injection.
4. Evaluation and docs: fixtures, live evals, adapter tests, storage tests, contributor docs.

## Final Standard

The standard for finishing this plan is not “all tests are green.”

The standard is:

- the system’s safety claims match its real behavior;
- persistence behavior is loss-resistant and concurrency-aware;
- grounded-generation safeguards are enforceable rather than cosmetic;
- test coverage distinguishes simulation from reality;
- contributor docs stop overstating confidence.

That is the minimum bar for calling this backend trustworthy.
