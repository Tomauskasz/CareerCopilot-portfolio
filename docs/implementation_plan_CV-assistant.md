# AI CV Assistant — Implementation Plan

Last validated: 2026-04-06
Validation: Validated locally for repository baseline on 2026-03-21 (bootstrap, schema contracts, adapter unit tests, storage integration tests, ingestion service tests, profile extraction service tests, ATS audit service tests, match analysis service tests, CV rewrite service tests, cover letter service tests, claim validation service tests, interview prep service tests, orchestrator tests, Streamlit UI tests, fixture-backed orchestrator flow tests, fixture-backed service-stack flow tests, eval dataset checks, and opt-in live execution via `uv sync --dev`, `uv run pre-commit install`, `uv run pre-commit run --all-files`, `uv run ruff check . --fix`, `uv run ruff format .`, `uv run pyright`, `uv run pytest`, `RUN_LIVE_EVALS=1 uv run pytest -m live_eval tests/evals/test_openai_adapter_contract.py -q`, `RUN_LIVE_EVALS=1 uv run pytest -m live_eval tests/evals/test_live_deepeval_execution.py -q`, and `uv run python -m streamlit run src/ai_cv_assistant/ui/streamlit_app.py --server.headless true --server.port 8505 --browser.gatherUsageStats false`). Streamlit workflow/state and stacked-briefing presentation were additionally validated on 2026-03-22 with `uv run pytest tests/unit/ui/test_components.py tests/unit/ui/test_streamlit_app.py tests/integration/ui/test_streamlit_app.py -q`, `uv run ruff check src/ai_cv_assistant/ui/components.py src/ai_cv_assistant/ui/streamlit_app.py tests/integration/ui/test_streamlit_app.py tests/unit/ui/test_streamlit_app.py`, and `uv run pyright src/ai_cv_assistant/ui/components.py src/ai_cv_assistant/ui/streamlit_app.py`. CV rewrite job-description-only claim filtering was additionally validated on 2026-03-22 with `uv run pytest tests/unit/services/test_cv_rewrite_service.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_service_stack_flow.py -q`, `uv run ruff check src/ai_cv_assistant/services/cv_rewrite_service.py tests/unit/services/test_cv_rewrite_service.py`, and `uv run pyright src/ai_cv_assistant/services/cv_rewrite_service.py tests/unit/services/test_cv_rewrite_service.py`. CV rewrite AI-assisted wording softening was additionally validated on 2026-03-22 with `uv run pytest tests/unit/services/test_cv_rewrite_service.py tests/integration/services/test_cv_rewrite_service_integration.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_service_stack_flow.py -q`, `uv run ruff check src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/prompts/cv_rewrite.md tests/unit/services/test_cv_rewrite_service.py`, and `uv run pyright src/ai_cv_assistant/services/cv_rewrite_service.py tests/unit/services/test_cv_rewrite_service.py`.
Interest-only claim filtering and role-date grounding were additionally validated on 2026-03-22 with `uv run pytest tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/services/test_claim_validation_service.py tests/integration/services/test_claim_validation_service_integration.py tests/integration/services/test_cv_rewrite_service_integration.py tests/integration/services/test_cover_letter_service_integration.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_service_stack_flow.py -q`, `uv run ruff check src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/prompts/cv_rewrite.md src/ai_cv_assistant/prompts/cover_letter.md src/ai_cv_assistant/prompts/claim_validation.md tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/services/test_claim_validation_service.py`, and `uv run pyright src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/services/test_claim_validation_service.py`.
Dynamic-output uncapping (interview-question volume, rewrite-priority volume, and match-evidence volume) plus generation-context raw-source evidence expansion were additionally validated on 2026-04-06 with `uv run ruff check src/ai_cv_assistant/schemas/interview.py src/ai_cv_assistant/schemas/rewrite.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/services/match_analysis_service.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/ui/render/sections.py src/ai_cv_assistant/ui/streamlit_app.py tests/unit/schemas/test_interview_schema.py tests/unit/schemas/test_rewrite_schema.py tests/unit/services/test_interview_prep_service.py tests/unit/services/test_match_analysis_service.py tests/unit/services/test_prompt_payloads.py tests/unit/ui/test_sections.py`, `uv run pyright src/ai_cv_assistant/schemas/interview.py src/ai_cv_assistant/schemas/rewrite.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/services/match_analysis_service.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/ui/render/sections.py src/ai_cv_assistant/ui/streamlit_app.py tests/unit/schemas/test_interview_schema.py tests/unit/schemas/test_rewrite_schema.py tests/unit/services/test_interview_prep_service.py tests/unit/services/test_match_analysis_service.py tests/unit/services/test_prompt_payloads.py tests/unit/ui/test_sections.py`, and `uv run pytest tests/unit/schemas/test_interview_schema.py tests/unit/schemas/test_rewrite_schema.py tests/unit/services/test_interview_prep_service.py tests/unit/services/test_match_analysis_service.py tests/unit/services/test_prompt_payloads.py tests/unit/ui/test_sections.py tests/unit/ui/test_streamlit_app.py -q`.
Prompt-first grounding review orchestration and warning-based unsupported-claim surfacing were additionally validated on 2026-03-23 with `uv run pytest -q`, `uv run ruff check .`, and `uv run pyright`.
Unified app-level retries plus claim-validation regeneration for only the implicated authoring services were additionally validated on 2026-03-23 with `uv run pytest -q`, `uv run ruff check .`, and `uv run pyright`.
Evidence-class prompt framing plus structured corrective retry briefs with unchanged-output detection were additionally validated on 2026-03-23 with `uv run pytest -q`, `uv run ruff check .`, `uv run pyright`, and `ml validate`.
Observed-text-anchored, artifact-specific claim validation outputs were additionally validated on 2026-03-23 with `uv run pytest -q`, `uv run ruff check .`, and `uv run pyright`.
Streamlit design-system normalization plus Trust Check framing were additionally validated on 2026-03-23 with `uv run ruff check src/ai_cv_assistant/ui/components.py src/ai_cv_assistant/ui/streamlit_app.py tests/integration/ui/test_streamlit_app.py tests/unit/ui/test_streamlit_app.py tests/unit/ui/test_components.py`, `uv run pyright src/ai_cv_assistant/ui/components.py src/ai_cv_assistant/ui/streamlit_app.py`, and `uv run pytest tests/unit/ui/test_components.py tests/unit/ui/test_streamlit_app.py tests/integration/ui/test_streamlit_app.py -q`.
Fail-fast grounding and claim-validation behavior was additionally validated on 2026-03-22 with `uv run pytest tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_interview_prep_service.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/integration/ui/test_streamlit_app.py -q`, `uv run ruff check src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py src/ai_cv_assistant/ui/components.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_interview_prep_service.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/integration/ui/test_streamlit_app.py`, and `uv run pyright src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py src/ai_cv_assistant/ui/components.py`.
Cover letter grounding retries were additionally validated on 2026-03-22 with `uv run pytest tests/unit/services/test_cover_letter_service.py -q`, `uv run pytest tests/integration/services/test_cover_letter_service_integration.py -q`, `uv run pytest tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_service_stack_flow.py -q`, `uv run ruff check src/ai_cv_assistant/services/cover_letter_service.py tests/unit/services/test_cover_letter_service.py`, and `uv run pyright src/ai_cv_assistant/services/cover_letter_service.py tests/unit/services/test_cover_letter_service.py`.
Claim-validation parsed-CV grounding and rewrite-suggestion guardrails were additionally validated on 2026-03-22 with `uv run pytest tests/unit/services/test_claim_validation_service.py tests/integration/services/test_claim_validation_service_integration.py tests/unit/services/test_cv_rewrite_service.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_service_stack_flow.py -q`, `uv run ruff check src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py tests/unit/services/test_claim_validation_service.py tests/integration/services/test_claim_validation_service_integration.py tests/unit/services/test_cv_rewrite_service.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/support/fixture_flow_support.py`, and `uv run pyright src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py tests/unit/services/test_claim_validation_service.py tests/integration/services/test_claim_validation_service_integration.py tests/unit/services/test_cv_rewrite_service.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/integration/orchestrators/test_cv_assistant_orchestrator_integration.py tests/support/fixture_flow_support.py`.
Interview-prep claim validation plus interview-prep-only retry routing were additionally validated on 2026-03-29 with `uv run pytest tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/unit/services/test_claim_validation_service.py tests/unit/services/test_interview_prep_service.py -q`, `uv run ruff check src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/prompts/claim_validation.md src/ai_cv_assistant/ui/progress.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/unit/services/test_claim_validation_service.py`, and `uv run pyright src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/ui/progress.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/unit/services/test_claim_validation_service.py`.
Backend audit remediation docs and status notes were additionally refreshed on 2026-04-03 to reflect implemented fail-closed grounding, rerun-safe persistence, fixture-backed versus live-backend validation boundaries, profile-grounding hardening, and grounding-review payload trimming. The most recent focused local validation for that refresh used `uv run pytest tests/unit/services/test_grounding_review_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py -q`, `uv run ruff check src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`, and `uv run pyright src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`.
Session-store transient-lock retries plus claim-validation prompt-payload trimming were additionally validated on 2026-04-03 with `uv run pytest tests/integration/storage/test_session_store.py tests/unit/services/test_claim_validation_service.py tests/integration/services/test_claim_validation_service_integration.py -q`, `uv run ruff check src/ai_cv_assistant/storage/session_store.py src/ai_cv_assistant/services/claim_validation_service.py tests/integration/storage/test_session_store.py tests/unit/services/test_claim_validation_service.py tests/integration/services/test_claim_validation_service_integration.py`, and `uv run pyright src/ai_cv_assistant/storage/session_store.py src/ai_cv_assistant/services/claim_validation_service.py tests/integration/storage/test_session_store.py tests/unit/services/test_claim_validation_service.py tests/integration/services/test_claim_validation_service_integration.py`.
Default orchestrator composition-root wiring was additionally validated on 2026-04-03 with `uv run pytest tests/unit/orchestrators/test_cv_assistant_orchestrator.py tests/unit/ui/test_streamlit_app.py -q`, `uv run ruff check src/ai_cv_assistant/orchestrators/__init__.py src/ai_cv_assistant/orchestrators/factory.py src/ai_cv_assistant/ui/streamlit_app.py tests/support/live_eval_support.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py`, and `uv run pyright src/ai_cv_assistant/orchestrators/__init__.py src/ai_cv_assistant/orchestrators/factory.py src/ai_cv_assistant/ui/streamlit_app.py tests/support/live_eval_support.py tests/unit/orchestrators/test_cv_assistant_orchestrator.py`.
CV rewrite prompt-payload trimming was additionally validated on 2026-04-03 with `uv run pytest tests/unit/services/test_cv_rewrite_service.py -q`, `uv run ruff check src/ai_cv_assistant/services/cv_rewrite_service.py tests/unit/services/test_cv_rewrite_service.py`, and `uv run pyright src/ai_cv_assistant/services/cv_rewrite_service.py tests/unit/services/test_cv_rewrite_service.py`.
Cover-letter prompt-payload trimming plus nested profile-grounding scalar pruning were additionally validated on 2026-04-03 with `uv run pytest tests/unit/services/test_cover_letter_service.py tests/integration/services/test_cover_letter_service_integration.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py -q`, `uv run ruff check src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_cover_letter_service.py tests/integration/services/test_cover_letter_service_integration.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`, and `uv run pyright src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_cover_letter_service.py tests/integration/services/test_cover_letter_service_integration.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`.
Summary-context-only `CandidateProfile` prompt payloads plus interview-prep payload trimming were additionally validated on 2026-04-03 with `uv run pytest tests/unit/services/test_prompt_payloads.py tests/unit/services/test_interview_prep_service.py tests/integration/services/test_interview_prep_service_integration.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_claim_validation_service.py tests/unit/services/test_ats_audit_service.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py -q`, `uv run ruff check src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_interview_prep_service.py tests/integration/services/test_interview_prep_service_integration.py`, and `uv run pyright src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_interview_prep_service.py tests/integration/services/test_interview_prep_service_integration.py`.
ATS prompt-payload trimming plus prompt-level parsed-CV-authority framing were additionally validated on 2026-04-03 with `uv run pytest tests/unit/services/test_ats_audit_service.py tests/integration/services/test_ats_audit_service_integration.py tests/unit/services/test_interview_prep_service.py tests/integration/services/test_interview_prep_service_integration.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py -q`, `uv run ruff check src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/prompts/ats_audit.md src/ai_cv_assistant/prompts/cv_rewrite.md src/ai_cv_assistant/prompts/cover_letter.md src/ai_cv_assistant/prompts/interview_prep.md tests/unit/services/test_ats_audit_service.py tests/integration/services/test_ats_audit_service_integration.py tests/unit/services/test_interview_prep_service.py tests/integration/services/test_interview_prep_service_integration.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py`, and `uv run pyright src/ai_cv_assistant/services/ats_audit_service.py tests/unit/services/test_ats_audit_service.py tests/integration/services/test_ats_audit_service_integration.py`.
Opt-in prompt-size telemetry plus stricter project/institution identity grounding were additionally validated on 2026-04-03 with `uv run pytest tests/unit/test_config_smoke.py tests/unit/services/test_prompt_telemetry.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_match_analysis_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py -q`, `uv run ruff check src/ai_cv_assistant/config.py src/ai_cv_assistant/services/prompt_telemetry.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/services/match_analysis_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/test_config_smoke.py tests/unit/services/test_prompt_telemetry.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_match_analysis_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py README.md`, and `uv run pyright src/ai_cv_assistant/config.py src/ai_cv_assistant/services/prompt_telemetry.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/services/match_analysis_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/test_config_smoke.py tests/unit/services/test_prompt_telemetry.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_match_analysis_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`.
Shared parsed-document prompt serializers plus additive nested `source_excerpt` provenance were additionally validated on 2026-04-03 with `uv run pytest tests/unit/services/test_prompt_payloads.py tests/unit/services/test_ats_audit_service.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/services/test_interview_prep_service.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_claim_validation_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py -q`, `uv run ruff check src/ai_cv_assistant/schemas/candidate.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`, and `uv run pyright src/ai_cv_assistant/schemas/candidate.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/interview_prep_service.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`.
Shared analysis-context prompt helpers for ATS audit, CV rewrite, cover letter, and interview prep plus additive education, skill, and certification provenance metadata were additionally validated on 2026-04-03 with `uv run ruff check src/ai_cv_assistant/schemas/candidate.py src/ai_cv_assistant/services/persistence_protocols.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/profile_extraction_service.py src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/interview_prep_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`, `uv run pyright src/ai_cv_assistant/schemas/candidate.py src/ai_cv_assistant/services/persistence_protocols.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/profile_extraction_service.py src/ai_cv_assistant/services/ats_audit_service.py src/ai_cv_assistant/services/cv_rewrite_service.py src/ai_cv_assistant/services/cover_letter_service.py src/ai_cv_assistant/services/interview_prep_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py`, and `uv run pytest tests/unit/services/test_prompt_payloads.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/unit/services/test_ats_audit_service.py tests/unit/services/test_cv_rewrite_service.py tests/unit/services/test_cover_letter_service.py tests/unit/services/test_interview_prep_service.py -q`.
Shared review-context prompt helpers for grounding review and claim validation plus additive top-level headline/summary provenance metadata were additionally validated on 2026-04-03 with `uv run ruff check src/ai_cv_assistant/schemas/candidate.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/profile_extraction_service.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_claim_validation_service.py`, `uv run pyright src/ai_cv_assistant/schemas/candidate.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/profile_extraction_service.py src/ai_cv_assistant/services/grounding_review_service.py src/ai_cv_assistant/services/claim_validation_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_claim_validation_service.py`, and `uv run pytest tests/unit/services/test_prompt_payloads.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/unit/services/test_grounding_review_service.py tests/unit/services/test_claim_validation_service.py -q`.
Shared match-analysis prompt helpers plus additive top-level full-name and language provenance metadata were additionally validated on 2026-04-03 with `uv run ruff check src/ai_cv_assistant/schemas/candidate.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/profile_extraction_service.py src/ai_cv_assistant/services/match_analysis_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/unit/services/test_match_analysis_service.py`, `uv run pyright src/ai_cv_assistant/schemas/candidate.py src/ai_cv_assistant/services/prompt_payloads.py src/ai_cv_assistant/services/profile_extraction_service.py src/ai_cv_assistant/services/match_analysis_service.py tests/unit/services/test_prompt_payloads.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/unit/services/test_match_analysis_service.py`, and `uv run pytest tests/unit/services/test_prompt_payloads.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/unit/services/test_match_analysis_service.py -q`.
Prompt-visible nested field provenance maps plus top-level location provenance were additionally validated on 2026-04-03 with `uv run ruff check src/ai_cv_assistant/schemas/candidate.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/unit/services/test_prompt_payloads.py`, `uv run pyright src/ai_cv_assistant/schemas/candidate.py src/ai_cv_assistant/services/profile_extraction_service.py tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/unit/services/test_prompt_payloads.py`, and `uv run pytest tests/unit/services/test_profile_extraction_service.py tests/integration/services/test_profile_extraction_service_integration.py tests/unit/services/test_prompt_payloads.py -q`.
Cover-letter fixture-symmetry negatives plus extra storage target-name, Windows-separator, and update-path parity coverage were additionally validated on 2026-04-03 with `uv run ruff check tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py tests/integration/storage/test_artifact_store.py tests/integration/storage/test_session_store.py`, `uv run pyright tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py tests/integration/storage/test_artifact_store.py tests/integration/storage/test_session_store.py`, and `uv run pytest tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py tests/integration/storage/test_artifact_store.py tests/integration/storage/test_session_store.py -q`.

This plan is intended to implement the system described in `docs/architecture_CV-assistant.md`. It is optimized for work with **OpenCode + GPT-5.4**, fast iteration, and low code debt.

---

## 1. Implementation Strategy

### Main approach
Build in this order:
1. codebase foundation and tooling,
2. schemas and domain models,
3. adapters,
4. storage,
5. services,
6. orchestrator,
7. UI,
8. tests and evals,
9. polish and presentation materials.

### Why this order
- it gives a stable engineering base before feature work starts;
- it prevents UI-first development from forcing bad architecture;
- it makes OpenCode more reliable because the repository conventions are explicit;
- it reduces refactoring later by defining typed contracts early.

### MVP target
A working system that can:
- accept a CV;
- accept a job description;
- generate a `CandidateProfile`;
- perform an LLM-only ATS audit;
- compute match score and missing skills;
- suggest CV rewrites;
- generate 1-3 cover letter variants;
- validate generated claims against candidate facts;
- generate interview prep;
- display all results in Streamlit.

---

## 2. Recommended Initial Codebase Setup

### Package and environment management
Use **uv** from the start.

Recommended initial commands:
```bash
uv init
uv add streamlit openai pydantic pydantic-settings python-dotenv docling sentence-transformers numpy pandas tenacity httpx
uv add --dev pytest deepeval ruff pyright pre-commit
uv lock
uv sync --dev
```

### Local quality gate
Use the same commands locally and in CI:
```bash
uv run pre-commit run --all-files
uv run ruff check . --fix
uv run ruff format .
uv run pyright
uv run pytest
```

### Why this setup is recommended
- one lockfile and one environment workflow;
- one formatter/linter stack;
- explicit type checking;
- reproducible installs;
- consistent automation in CI and OpenCode sessions.

---

## 3. Repository Structure

```text
ai-cv-assistant/
├─ .github/
│  └─ workflows/
│     └─ ci.yml
├─ AGENTS.md
├─ docs/
│  ├─ architecture_CV-assistant.md
│  ├─ implementation_plan_CV-assistant.md
│  └─ storage_notes_CV-assistant.md
├─ src/
│  └─ ai_cv_assistant/
│     ├─ __init__.py
│     ├─ config.py
│     ├─ schemas/
│     ├─ adapters/
│     ├─ services/
│     ├─ orchestrators/
│     ├─ storage/
│     ├─ prompts/
│     └─ ui/
├─ tests/
│  ├─ unit/
│  ├─ integration/
│  ├─ evals/
│  ├─ fixtures/
│  └─ support/
├─ data/
│  ├─ uploads/
│  ├─ artifacts/
│  └─ eval_results/
├─ pyproject.toml
├─ uv.lock
├─ .pre-commit-config.yaml
├─ .env.example
└─ README.md
```

### Key rules
- put all importable application code under `src/`;
- keep vendor-specific code in `adapters/` only;
- keep prompts in files under `prompts/`;
- keep orchestration separate from service logic;
- never put business logic into Streamlit pages.

---

## 4. Core Dependencies

### Runtime dependencies
- `streamlit`
- `openai`
- `pydantic`
- `pydantic-settings`
- `python-dotenv`
- `docling`
- `sentence-transformers`
- `numpy`
- `pandas`
- `tenacity`
- `httpx`

### Development dependencies
- `pytest`
- `deepeval`
- `ruff`
- `pyright`
- `pre-commit`

### Optional dependencies
- `orjson`
- `rich`
- `rapidfuzz`

### Suggested `.env.example`
```env
OPENAI_API_KEY=
OPENAI_MODEL=
OPENAI_TIMEOUT_SECONDS=30
OPENAI_MAX_RETRIES=2
DATA_DIR=./data
LOG_LEVEL=INFO
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

---

## 5. Phase 0 — Engineering Foundation

### Goal
Prepare a clean, low-debt repository before implementing product features.

### Tasks
- create `pyproject.toml` with project metadata and tool config;
- initialize `uv.lock`;
- add `.env.example`;
- add `.pre-commit-config.yaml`;
- add `.github/workflows/ci.yml`;
- add `AGENTS.md` as the living human-readable agent expertise file;
- add initial OpenCode skills;
- add base `README.md`;
- add docs into `docs/`.

### Suggested tool config
Configure in `pyproject.toml` where practical:
- Ruff rules and line length;
- pytest options;
- package metadata;
- optional Pyright config reference.

### Definition of done
- `uv sync --dev` works in a fresh clone;
- `uv run pytest` runs successfully;
- `uv run ruff check .` runs successfully;
- `uv run pyright` runs successfully;
- GitHub Actions workflow is present;
- pre-commit can be installed and executed.

### OpenCode prompt
Use `Plan` first:
> Read `docs/architecture_CV-assistant.md` and propose the minimum clean project bootstrap for a new Python codebase using uv, Ruff, Pyright, pytest, pre-commit, GitHub Actions, and OpenCode skills. Do not implement yet.

Then `Build`:
> Create the repo bootstrap exactly as planned. Add `pyproject.toml`, `uv.lock`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `.env.example`, `AGENTS.md`, `skills/`, and the `src/` package skeleton. Do not implement feature logic yet.

---

## 6. Phase 1 — Domain Models and Contracts

### Goal
Define all Pydantic models before building services.

### Files
- `src/ai_cv_assistant/schemas/document.py`
- `src/ai_cv_assistant/schemas/candidate.py`
- `src/ai_cv_assistant/schemas/ats.py`
- `src/ai_cv_assistant/schemas/matching.py`
- `src/ai_cv_assistant/schemas/rewrite.py`
- `src/ai_cv_assistant/schemas/cover_letter.py`
- `src/ai_cv_assistant/schemas/interview.py`
- `src/ai_cv_assistant/schemas/session.py`
- `src/ai_cv_assistant/config.py`

### Models
#### Document
- `ParsedDocument`

#### Candidate
- `EducationItem`
- `ExperienceItem`
- `ProjectItem`
- `CandidateProfile`

#### ATS
- `ATSIssue`
- `RewriteTarget`
- `ATSAuditResult`

#### Matching
- `RequirementItem`
- `RequirementMatch`
- `MatchAnalysisResult`

#### Rewrite
- `RewriteExample`
- `CVRewriteResult`

#### Cover letter
- `CoverLetterVariant`
- `ClaimValidationResult`
- `CoverLetterResult`

#### Interview
- `StarHint`
- `InterviewQuestion`
- `InterviewPrepResult`

#### Session and config
- `SessionState`
- `AppSettings`

### Rules
- every public service output must be represented by a schema;
- no raw dicts as public contracts;
- use `pydantic-settings` for environment-backed config.

### Definition of done
- all schemas validate correctly;
- JSON schema generation works;
- each schema has at least one test;
- config loads from environment variables.

### OpenCode prompt
> Create all Pydantic schemas and settings classes required by `docs/architecture_CV-assistant.md`. Add minimal pytest tests for model validation and config loading. Do not implement services yet.

---

## 7. Phase 2 — Adapters Layer

### Goal
Create thin clients for external tools and providers.

### Files
- `src/ai_cv_assistant/adapters/openai_adapter.py`
- `src/ai_cv_assistant/adapters/docling_adapter.py`
- `src/ai_cv_assistant/adapters/embedding_adapter.py`

### Tasks

#### `openai_adapter.py`
Implement:
- `generate_structured(...)`
- `generate_text(...)`

Requirements:
- centralized model configuration;
- retry mechanism;
- timeout handling;
- typed error hierarchy;
- injected client support for unit tests;
- schema-based structured output support.

#### `docling_adapter.py`
Implement:
- `parse_document(file_path) -> ParsedDocument`

Requirements:
- PDF and DOCX support;
- return raw text, markdown, and metadata;
- allow injected converter stubs in tests;
- clear error handling for unsupported or malformed files.

#### `embedding_adapter.py`
Implement:
- `embed_texts(texts: list[str])`
- `cosine_similarity(a, b)`

Requirements:
- embedding model loads in one place;
- allow injected model doubles in tests;
- simple API for match analysis service.

### Definition of done
- adapters are independently testable;
- unit tests use mocks where appropriate;
- no UI code inside adapters.

### OpenCode prompt
> Implement the external adapters with typed interfaces, retries, and minimal logging. Keep all vendor SDK calls inside adapters only. Add focused unit tests.

---

## 8. Phase 3 — Storage Layer

### Goal
Store sessions and JSON artifacts for repeatable runs and debugging.

### Files
- `src/ai_cv_assistant/storage/session_store.py`
- `src/ai_cv_assistant/storage/artifact_store.py`

### Functions
#### Session store
- `create_session()`
- `get_session(session_id)`
- `update_session(session_id, patch)`

#### Artifact store
- `save_upload(session_id, file)`
- `save_json_artifact(session_id, name, data)`
- `load_json_artifact(session_id, name)`
- `list_artifacts(session_id)`

### Definition of done
- sessions can be created and updated;
- artifacts can be saved and loaded;
- tests work with temporary directories or temporary DB files.

---

## 9. Phase 4 — Document Ingestion Service

### Goal
Create a working CV parsing stage.

### Files
- `src/ai_cv_assistant/services/ingestion_service.py`

### Main function
- `ingest_cv(file_path, session_id) -> ParsedDocument`
- `ingest_job_description(file_path, session_id) -> ParsedDocument`
- `ingest_job_description_text(job_description_text, session_id) -> ParsedDocument`

### Internal flow
1. validate file type;
2. persist the uploaded file for the session;
3. call `docling_adapter` on the persisted upload;
4. normalize result into `ParsedDocument`;
5. persist the parsed artifact;
6. update `SessionState` with the created upload and artifact paths.

### Tests
- PDF parsing case;
- DOCX parsing case;
- unsupported file error case.
- pasted job-description text case;
- session-path update case;
- duplicate upload-filename collision case.
- parser or session-update failure path.

### OpenCode prompt
> Implement `ingestion_service.py` using the existing schemas and `docling_adapter`. Add unit tests and keep the service free of UI dependencies.

---

## 10. Phase 5 — Profile Extraction Service

### Goal
Generate a structured `CandidateProfile` from parsed CV text.

### Files
- `src/ai_cv_assistant/services/profile_extraction_service.py`
- `src/ai_cv_assistant/prompts/profile_extraction.md`

### Function
- `extract_profile(parsed_document, session_id) -> CandidateProfile`

### Prompt requirements
- do not guess when information is missing;
- return only schema-compliant fields;
- do not invent skills, jobs, or achievements.

### Internal flow
1. validate that the session exists;
2. load the profile-extraction prompt asset from `src/ai_cv_assistant/prompts/`;
3. call the OpenAI adapter for structured output;
4. persist the generated `CandidateProfile` artifact;
5. update `SessionState.candidate_profile_path`.

### Tests
- fixture-based fake CV;
- schema validation test;
- handling of incomplete fields.
- prompt loading test;
- artifact persistence and session update test.

---

## 11. Phase 6 — ATS Audit Service

### Goal
Implement the **LLM-only ATS audit**.

### Files
- `src/ai_cv_assistant/services/ats_audit_service.py`
- `src/ai_cv_assistant/prompts/ats_audit.md`

### Function
- `run_ats_audit(candidate_profile, parsed_document, session_id, job_description=None) -> ATSAuditResult`

### Prompt logic
Provide the model with a scoring rubric covering:
- section clarity;
- keyword coverage;
- parseability;
- experience specificity;
- format risk.

### Rules
- frame the output as an estimate, not a guarantee;
- every issue must include `severity` and `explanation`;
- every recommendation must target a CV section.

### Internal flow
1. validate that the session exists;
2. load the ATS-audit prompt asset from `src/ai_cv_assistant/prompts/`;
3. call the OpenAI adapter for structured output;
4. persist the generated `ATSAuditResult` artifact;
5. update `SessionState.ats_audit_path`.

### Tests
- schema correctness;
- presence of all required score fields;
- `issues[]` explanations are present.
- prompt loading test;
- artifact persistence and session update test.

### DeepEval idea
Use G-Eval for:
- “Are the ATS recommendations specific, useful, and grounded in the CV and job description?”

---

## 12. Phase 7 — Match Analysis Service

### Goal
Compare the shared parsed CV and candidate profile to the target job description.

### Files
- `src/ai_cv_assistant/services/match_analysis_service.py`
- `src/ai_cv_assistant/prompts/match_explainer.md`

### Functions
- `extract_requirements(job_description) -> list[RequirementItem]`
- `compute_semantic_matches(candidate_profile, parsed_document, requirements)`
- `build_match_result(...) -> MatchAnalysisResult`
- `run_match_analysis(candidate_profile, parsed_document, job_description, session_id) -> MatchAnalysisResult`

### Internal flow
1. extract requirements from the job description;
2. build semantic evidence from the shared parsed CV and structured candidate profile;
3. embed requirements and candidate evidence;
4. compute similarity;
5. persist intermediate requirement and semantic-match artifacts;
6. explain the result with the LLM;
7. persist the generated `MatchAnalysisResult` artifact;
8. update `SessionState.match_analysis_path`;
9. return missing skills, matched requirements, and fit summary.

### Tests
- synthetic job description;
- edge case with very short job description;
- valid `overall_match_score` range.
- artifact persistence and session update test;
- rerun cleanup preservation test.

### Note
MVP supports one target job description at a time.

---

## 13. Phase 8 — CV Rewrite Service

### Goal
Generate practical CV rewrites based on ATS audit and match analysis.

### Files
- `src/ai_cv_assistant/services/cv_rewrite_service.py`
- `src/ai_cv_assistant/prompts/cv_rewrite.md`

### Function
- `rewrite_cv(candidate_profile, parsed_document, ats_audit, match_result, session_id, job_description=None) -> CVRewriteResult`

### Requirements
- return `before / after` pairs;
- do not change facts;
- do not restate job-description-only workflows or preferred qualifications as candidate evidence unless the parsed CV supports them, including AI-assisted-development, AI-related, and AI-integration wording;
- do not turn interest-only source statements such as interest in game development into experience claims;
- when mentioning role gaps in skills suggestions, use evidence-checked wording that points back to coursework, projects, or parsed-CV support;
- avoid direct imperatives like `Add`, `Highlight`, or `Emphasize` for unsupported gap terms unless the same sentence includes that explicit evidence-check clause;
- avoid inflated proficiency wording like `expertise`, `expert`, `proficient`, or `proven track record` unless the CV directly supports that depth;
- when a supported skill is described with unsupported inflated proficiency wording, conservatively downgrade it to safer phrasing such as `experience with` or `familiarity with` before persistence;
- when grounding is uncertain, prefer an LLM review-and-revise loop over deterministic code-side wording substitutions;
- unsupported findings should surface as visible warnings after the final review attempt while preserving completed artifacts;
- if grounding review generation itself is malformed or schema-invalid, fail hard with the underlying reason rather than using fallback parsing or synthetic repair;
- keep login or registration system references conservative rather than inferring extra scope or complexity beyond the parsed CV;
- do not infer role dates or durations from unrelated dates elsewhere in the CV;
- prioritize all impactful changes needed for the specific CV;
- outputs should be concrete, not generic advice.

### Internal flow
1. validate that the session exists;
2. load the CV-rewrite prompt asset from `src/ai_cv_assistant/prompts/`;
3. build the rewrite context from the shared parsed CV, candidate profile, ATS audit, match analysis, and optional parsed job description;
4. call the OpenAI adapter for structured output;
5. persist the generated `CVRewriteResult` artifact;
6. update `SessionState.cv_rewrite_path`.

### Tests
- at least one concrete rewrite is returned;
- JSON validation passes;
- manual review checks that rewrites are not overly generic.
- prompt loading test;
- artifact persistence and session update test;
- rerun cleanup preservation test.
- invalid-but-shape-correct rewrite payload rejection test.
- job-description-only workflow and preferred-qualification claim rejection test.

---

## 14. Phase 9 — Cover Letter Service and Claim Validation

### Goal
Generate cover letter variants and validate factual grounding.

### Files
- `src/ai_cv_assistant/services/cover_letter_service.py`
- `src/ai_cv_assistant/services/claim_validation_service.py`
- `src/ai_cv_assistant/prompts/cover_letter.md`
- `src/ai_cv_assistant/prompts/claim_validation.md`

### Functions
- `generate_cover_letters(candidate_profile, parsed_document, match_result, session_id, job_description=None, requested_tones=None) -> CoverLetterResult`
- `validate_claims(candidate_profile, parsed_document, session_id, cover_letter_result=None, cv_rewrite_result=None) -> ClaimValidationResult`

### Strategy
1. validate that the session exists;
2. load the cover-letter prompt asset and generate `key_fit_points` plus 2–3 variants across requested tones from the shared parsed CV, candidate profile, match analysis result, and optional job description;
3. run conservative grounding validation on each draft, retry once when the letters introduce unsupported workflow, AI/LLM, seniority, proficiency, or experience-scope claims, conservatively soften inflated proficiency wording when the underlying skill is already grounded, broaden unsupported AI workflow wording to safer grounded AI phrasing when only general AI evidence exists, and fail with the final validation reason if the retry still drifts;
4. persist `CoverLetterResult` and update `SessionState.cover_letter_path`;
5. load the claim-validation prompt asset;
6. validate generated cover letter variants, key fit points, and optional rewrite suggestions against `CandidateProfile` plus the shared parsed CV so structured-profile omissions do not create false unsupported-claim failures, while treating interest-only statements as interest and explicit evidence-check clauses as guidance rather than current-experience claims;
7. persist `ClaimValidationResult` and update `SessionState.claim_validation_path`.

### Tests
- 2-3 variants are returned across distinct supported tones;
- validation returns a structured report;
- manual review checks that the letter does not invent roles or skills.
- prompt loading tests;
- artifact persistence and session update tests;
- rerun cleanup preservation tests.
- combined cover-letter plus rewrite-validation context test.
- rewrite-input filtering test so `current_text` is not treated as generated output during claim validation.
- grounded retry and final-failure tests for unsupported claim language.
- parsed-CV-supported facts should not be rejected just because the structured candidate profile omitted them.
- skills suggestions that mention role gaps must stay conditional instead of presenting unsupported requirements as existing candidate strengths.
- grounded cover-letter proficiency wording should be softened rather than rejected when the underlying supported skill is merely overstated.
- grounded cover-letter AI workflow wording should be softened to broader AI phrasing rather than rejected when the candidate has general AI evidence but not the specific workflow claim.

### DeepEval ideas
- “Is the cover letter professional and role-specific?”
- “Are the claims grounded in the CV?”

---

## 15. Phase 10 — Interview Prep Service

### Goal
Generate interview preparation materials.

### Files
- `src/ai_cv_assistant/services/interview_prep_service.py`
- `src/ai_cv_assistant/prompts/interview_prep.md`

### Function
- `generate_interview_prep(candidate_profile, parsed_document, match_result, session_id, job_description=None) -> InterviewPrepResult`

### Requirements
- dynamic question count based on the candidate's fit gaps and prep needs;
- exactly 3 STAR hints;
- explicit `weak_areas` list;
- short preparation summary.

### Internal flow
1. validate that the session exists;
2. load the interview-prep prompt asset from `src/ai_cv_assistant/prompts/`;
3. build the interview context from the shared parsed CV, candidate profile, match analysis, and optional parsed job description;
4. call the OpenAI adapter for structured output;
5. reject outputs that introduce unsupported factual or numeric content, use STAR hints not grounded in candidate evidence, omit explicit weak areas, or omit gap-aligned `weak_areas` / `skill_gap` questions when the match result contains gaps;
6. persist the generated `InterviewPrepResult` artifact;
7. update `SessionState.interview_prep_path`.

### Tests
- question count;
- at least one question about a skill gap;
- valid JSON output.
- prompt loading test;
- artifact persistence and session update test;
- rerun cleanup preservation test.

---

## 16. Phase 11 — Orchestrator

### Goal
Connect all services into one execution flow.

### File
- `src/ai_cv_assistant/orchestrators/cv_assistant_orchestrator.py`
- `src/ai_cv_assistant/orchestrators/errors.py`

### Functions
- `run_full_analysis(cv_file_path, job_description_text=None, job_description_file_path=None, session_id=None, requested_tones=None)`
- `run_ats_only(cv_file_path, job_description_text=None, job_description_file_path=None, session_id=None)`
- `run_interview_only(cv_file_path, job_description_text=None, job_description_file_path=None, session_id=None)`

### Requirements
- every stage saves artifacts;
- partial flows are supported;
- failures return clear status information;
- orchestrator contains coordination logic only.

### Internal flow
1. validate mutually exclusive orchestration inputs such as job-description text versus file;
2. create or reuse the target session and mark it `in_progress`;
3. call the required services in order for the chosen flow, passing one shared `session_id` through the stack;
4. return one typed aggregate result containing the session plus the generated typed artifacts needed by the UI;
5. mark the session `completed` on success or `failed` with `last_error` on fatal failures;
6. clear stale stage-output paths for stages that were not completed in the current run, especially on partial reruns;
7. restore prior input references when ingestion fails before new inputs are fully established;
8. fail the run immediately when claim validation cannot execute, but when it flags unsupported claims retry only the implicated generated artifacts up to the shared app-level `RETRIES` budget per service, including interview prep when the trust check flags unsupported STAR hints or interview claims, before surfacing any remaining unsupported findings as warnings while preserving already completed upstream artifacts for debugging.
9. treat exact role durations already present in the same source role text as grounded, and keep ATS-only advisory notes such as heading cleanup, attribute removal, or adding dates if available out of blocking grounding defects unless the generated rewrite itself is unsupported.
10. keep generation, review, and validation prompts abstract by reasoning over evidence classes and content intent, make claim validation artifact-specific with observed-text-anchored findings, and make retries corrective by passing structured feedback that distinguishes assertive claims from advisory guidance while detecting materially unchanged retry outputs.

### Tests
- full happy path;
- profile extraction failure;
- claim validation execution failure, unsupported-claim retry, and final warning paths.
- ATS-only and interview-only partial-flow tests.
- reused-session stale-path cleanup tests for partial reruns;
- restored-input tests for CV or job-description ingestion failures during reruns.

---

## 17. Phase 12 — Streamlit UI

### Goal
Build a demo-ready interface.

### Files
- `.streamlit/config.toml`
- `src/ai_cv_assistant/ui/streamlit_app.py`
- `src/ai_cv_assistant/ui/components.py`

### Main parts
#### Sidebar
- environment/status context only;
- light methodology and workflow notes.

#### Main area
- review-type selection;
- CV upload;
- job description input;
- relevant cover-letter tone selection for the full review;
- primary run action;
- executive summary plus a stacked guided review flow of result sections and exports.

#### Styling
- configure the Streamlit theme palette, borders, and widget contrast in `.streamlit/config.toml`;
- keep custom CSS additive and limited to branded wrappers plus layout polish.

### Recommended result sections
- `Profile`
- `ATS Audit`
- `Role Fit`
- `Rewrite Plan`
- `Cover Letters`
- `Trust Check`
- `Interview Prep`
- `Artifacts`

### Definition of done
- user can upload CV;
- user can enter job description;
- user can run analysis;
- results are displayed clearly and structurally.
- UI remains thin and calls the orchestrator rather than duplicating business logic.

### Validation notes
- add unit tests for UI helper functions and orchestration dispatch helpers;
- add a Streamlit `AppTest` smoke test for initial rendering and result-tab rendering;
- perform a headless local startup smoke check for the Streamlit app.

### OpenCode prompt
> Build a Streamlit UI for the CV assistant using the existing orchestrator and schemas. Keep all business logic outside the UI layer.

---

## 18. Phase 13 — Tests and Evals

### 18.1. Unit tests
Test:
- Pydantic schemas;
- adapters;
- each service independently.

### 18.2. Integration tests
Test fixture-backed orchestrator flows with 2–3 fixtures:
- junior candidate + junior role;
- technical candidate + technical role;
- weak CV + strong job description.

Current implementation:
- fixture-backed full-flow coverage lives in `tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_flows.py` and uses deterministic stage doubles wired through the real orchestrator boundary;
- a fixture-backed service-stack flow now lives in `tests/integration/orchestrators/test_cv_assistant_orchestrator_fixture_service_stack_flow.py` and runs the real services with a fixture parser plus injected test doubles;
- reusable fixture texts live under `tests/fixtures/`.

### 18.3. Automated evals
Use **DeepEval** for:
1. ATS audit usefulness
2. match explanation relevance
3. cover letter grounding

### 18.4. Manual evaluation
Evaluate:
1. output structure;
2. practical usefulness of suggestions;
3. obvious hallucination cases.

### Eval dataset
Prepare at least 5 scenarios with expected properties, not just exact expected text.

Current implementation:
- property-based eval scenarios live in `tests/fixtures/eval_scenarios.json`;
- `tests/evals/test_eval_dataset.py` checks dataset shape, fixture references, and scenario-level expected properties by executing the fixture-backed flows.
- opt-in live execution now lives in `tests/evals/`: `tests/evals/test_openai_adapter_contract.py` is a focused live adapter contract check, and `tests/evals/test_live_deepeval_execution.py` includes the real ATS-only backend lane plus DeepEval metrics over realistic fixture-backed flows;
- shared eval and fixture-backed service-stack helpers live under `tests/support/`, and live eval reports write under the active `DATA_DIR/eval_results/` location used for that test run.

---

## 19. Prompt Management

### Goal
Treat prompts as versioned assets.

### Files
- `src/ai_cv_assistant/prompts/profile_extraction.md`
- `src/ai_cv_assistant/prompts/ats_audit.md`
- `src/ai_cv_assistant/prompts/match_explainer.md`
- `src/ai_cv_assistant/prompts/cv_rewrite.md`
- `src/ai_cv_assistant/prompts/cover_letter.md`
- `src/ai_cv_assistant/prompts/claim_validation.md`
- `src/ai_cv_assistant/prompts/interview_prep.md`

### Rules
- one prompt file per service;
- prompts must define role, input, output schema, and constraints;
- prompt revisions should be trackable in version history or changelog.

---

## 20. Risk Checklist

Before marking a phase complete, confirm:
- schemas validate real outputs from services and LLM calls;
- prompts do not encourage invented facts;
- UI does not contain business logic;
- artifacts are saved and reloadable;
- at least one integration test covers the full flow;
- local and CI quality gates both pass.

---

## 21. MVP Completion Criteria

The MVP is complete when:
- the system accepts PDF or DOCX CV input;
- it returns a valid `CandidateProfile`;
- it returns a valid `ATSAuditResult`;
- it returns a valid `MatchAnalysisResult`;
- it generates at least 2 cover letter variants;
- it returns a valid `ClaimValidationResult`;
- it generates an interview prep set;
- it has a working Streamlit UI;
- it includes at least 3 automated evals and 3 manual evaluation criteria;
- the repo has working uv, Ruff, Pyright, pytest, pre-commit, and GitHub Actions setup.
