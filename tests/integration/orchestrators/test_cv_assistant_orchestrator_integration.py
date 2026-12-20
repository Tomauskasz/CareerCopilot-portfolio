from __future__ import annotations

from pathlib import Path

import pytest
from tests.support.service_fakes import (
    BuggyClaimValidationService,
    FailingIngestionServiceAfterSessionUpdate,
    FailingJobDescriptionIngestionServiceAfterSessionUpdate,
    StorageAwareATSAuditService,
    StorageAwareClaimValidationService,
    StorageAwareCoverLetterService,
    StorageAwareCVRewriteService,
    StorageAwareIngestionService,
    StorageAwareInterviewPrepService,
    StorageAwareMalformedCoverLetterClaimValidationService,
    StorageAwareMatchAnalysisService,
    StorageAwareProfileExtractionService,
    build_orchestrator,
    build_settings,
)
from tests.support.service_fakes import (
    build_risky_cover_letter_result as build_risky_cover_letter,
)

from ai_cv_assistant.orchestrators import CVAssistantOrchestrator
from ai_cv_assistant.orchestrators.errors import OrchestratorError
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
)
from ai_cv_assistant.storage.session_store import SessionStore


def test_run_full_analysis_marks_session_completed_with_real_session_store(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    orchestrator = build_orchestrator(session_store)

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=session.session_id,
    )
    reloaded = session_store.get_session(session.session_id)

    assert result.session.status == "completed"
    assert reloaded.status == "completed"
    assert reloaded.last_error is None
    assert reloaded.interview_prep_path == "interview_prep.json"


def test_run_full_analysis_marks_session_failed_on_profile_error_with_real_session_store(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    session_store.update_session(
        session.session_id,
        {
            "candidate_profile_path": "old_candidate_profile.json",
            "ats_audit_path": "old_ats_audit.json",
            "match_analysis_path": "old_match_analysis.json",
            "cv_rewrite_path": "old_cv_rewrite.json",
            "cover_letter_path": "old_cover_letter.json",
            "claim_validation_path": "old_claim_validation.json",
            "interview_prep_path": "old_interview_prep.json",
        },
    )
    orchestrator = build_orchestrator(session_store, profile_fails=True)

    with pytest.raises(OrchestratorError, match="Full analysis failed"):
        orchestrator.run_full_analysis(
            cv_file_path="resume.pdf",
            job_description_text="Target analytics role with ETL needs.",
            session_id=session.session_id,
        )

    reloaded = session_store.get_session(session.session_id)
    assert reloaded.status == "failed"
    assert reloaded.last_error == "Profile extraction broke."
    assert reloaded.parsed_document_path == "parsed_document.json"
    assert reloaded.candidate_profile_path is None
    assert reloaded.ats_audit_path is None
    assert reloaded.match_analysis_path is None
    assert reloaded.cv_rewrite_path is None
    assert reloaded.cover_letter_path is None
    assert reloaded.claim_validation_path is None
    assert reloaded.interview_prep_path is None


def test_run_full_analysis_claim_validation_failure_marks_session_failed(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    session_store.update_session(
        session.session_id,
        {"claim_validation_path": "old_claim_validation.json"},
    )
    orchestrator = build_orchestrator(session_store, claim_fails=True)

    with pytest.raises(OrchestratorError, match="Claim validation unavailable"):
        orchestrator.run_full_analysis(
            cv_file_path="resume.pdf",
            job_description_text="Target analytics role with ETL needs.",
            session_id=session.session_id,
        )
    reloaded = session_store.get_session(session.session_id)

    assert reloaded.status == "failed"
    assert "Claim validation unavailable." in str(reloaded.last_error)
    assert reloaded.claim_validation_path is None


def test_run_full_analysis_fails_when_mandatory_cover_letter_claims_remain_after_retries(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path, retries=1)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    rewrite_service = StorageAwareCVRewriteService(session_store)
    cover_letter_service = StorageAwareCoverLetterService(
        session_store,
        result=build_risky_cover_letter(),
    )
    claim_validation_service = StorageAwareClaimValidationService(
        session_store,
        results=[
            ClaimValidationResult(
                validation_summary="The cover letter overstates cross-team collaboration.",
                cover_letter_review=ClaimValidationArtifactReview(
                    summary="The cover letter overstates cross-team collaboration.",
                    unsupported_findings=[
                        ClaimValidationFinding(
                            location="formal letter",
                            observed_text=(
                                "I am eager to support cross-team experimentation and "
                                "collaboration."
                            ),
                            reason=(
                                "This sentence implies unsupported collaboration scope and "
                                "experimentation readiness."
                            ),
                            safer_rewrite="Keep collaboration interest future-oriented.",
                        )
                    ],
                ),
            ),
            ClaimValidationResult(
                validation_summary="The cover letter still overstates cross-team collaboration.",
                cover_letter_review=ClaimValidationArtifactReview(
                    summary="The cover letter still overstates cross-team collaboration.",
                    unsupported_findings=[
                        ClaimValidationFinding(
                            location="formal letter",
                            observed_text=(
                                "I am eager to support cross-team experimentation and "
                                "collaboration."
                            ),
                            reason=(
                                "This sentence still implies unsupported collaboration scope "
                                "and experimentation readiness."
                            ),
                            safer_rewrite="Remove the unsupported collaboration claim.",
                        )
                    ],
                ),
            ),
        ],
    )
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=StorageAwareIngestionService(session_store),
        profile_extraction_service=StorageAwareProfileExtractionService(session_store),
        ats_audit_service=StorageAwareATSAuditService(session_store),
        match_analysis_service=StorageAwareMatchAnalysisService(session_store),
        cv_rewrite_service=rewrite_service,
        cover_letter_service=cover_letter_service,
        claim_validation_service=claim_validation_service,
        interview_prep_service=StorageAwareInterviewPrepService(session_store),
        session_store=session_store,
        settings=settings,
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=session.session_id,
        requested_tones=("formal", "concise"),
    )
    reloaded = session_store.get_session(session.session_id)

    assert result.session.status == "completed_with_warnings"
    assert reloaded.status == "completed_with_warnings"
    assert rewrite_service.revision_feedbacks == [None]
    assert len(cover_letter_service.revision_feedbacks) == 2
    assert cover_letter_service.revision_feedbacks[1] is not None
    assert claim_validation_service.calls == 2
    assert reloaded.claim_validation_path == "claim_validation.json"
    assert any("Claim validation warnings:" in warning for warning in result.warnings)


def test_run_full_analysis_fails_when_mandatory_cover_letter_review_is_malformed(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path, retries=1)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    cover_letter_service = StorageAwareCoverLetterService(
        session_store,
        result=build_risky_cover_letter(),
    )
    claim_validation_service = StorageAwareMalformedCoverLetterClaimValidationService(session_store)
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=StorageAwareIngestionService(session_store),
        profile_extraction_service=StorageAwareProfileExtractionService(session_store),
        ats_audit_service=StorageAwareATSAuditService(session_store),
        match_analysis_service=StorageAwareMatchAnalysisService(session_store),
        cv_rewrite_service=StorageAwareCVRewriteService(session_store),
        cover_letter_service=cover_letter_service,
        claim_validation_service=claim_validation_service,
        interview_prep_service=StorageAwareInterviewPrepService(session_store),
        session_store=session_store,
        settings=settings,
    )

    result = orchestrator.run_full_analysis(
        cv_file_path="resume.pdf",
        job_description_text="Target analytics role with ETL needs.",
        session_id=session.session_id,
        requested_tones=("formal",),
    )
    reloaded = session_store.get_session(session.session_id)

    assert claim_validation_service.calls == 3
    assert len(cover_letter_service.revision_feedbacks) == 2
    assert cover_letter_service.revision_feedbacks[1] is not None
    assert result.session.status == "completed_with_warnings"
    assert reloaded.status == "completed_with_warnings"
    assert reloaded.claim_validation_path == "claim_validation.json"
    assert any(
        "Claim validation could not reliably review cover letter." in warning
        for warning in result.warnings
    )


def test_run_interview_only_marks_session_completed_with_real_session_store(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    session_store.update_session(
        session.session_id,
        {
            "ats_audit_path": "old_ats_audit.json",
            "cv_rewrite_path": "old_cv_rewrite.json",
            "cover_letter_path": "old_cover_letter.json",
            "claim_validation_path": "old_claim_validation.json",
        },
    )
    orchestrator = build_orchestrator(session_store)

    result = orchestrator.run_interview_only(
        cv_file_path="resume.pdf",
        job_description_file_path="job-description.pdf",
        session_id=session.session_id,
    )
    reloaded = session_store.get_session(session.session_id)

    assert result.interview_prep is not None
    assert result.claim_validation is not None
    assert result.ats_audit is None
    assert reloaded.status == "completed"
    assert reloaded.interview_prep_path == "interview_prep.json"
    assert reloaded.ats_audit_path is None
    assert reloaded.cv_rewrite_path is None
    assert reloaded.cover_letter_path is None
    assert reloaded.claim_validation_path == "claim_validation.json"


def test_run_cover_letter_only_clears_stale_non_cover_letter_paths_on_reused_session(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    session_store.update_session(
        session.session_id,
        {
            "ats_audit_path": "old_ats_audit.json",
            "cv_rewrite_path": "old_cv_rewrite.json",
            "interview_prep_path": "old_interview_prep.json",
            "claim_validation_path": "old_claim_validation.json",
        },
    )
    orchestrator = build_orchestrator(session_store)

    result = orchestrator.run_cover_letter_only(
        cv_file_path="resume.pdf",
        job_description_file_path="job-description.pdf",
        session_id=session.session_id,
        requested_tones=("formal",),
    )
    reloaded = session_store.get_session(session.session_id)

    assert result.cover_letter is not None
    assert result.claim_validation is not None
    assert result.match_analysis is not None
    assert result.ats_audit is None
    assert result.interview_prep is None
    assert reloaded.status == "completed"
    assert reloaded.cover_letter_path == "cover_letter.json"
    assert reloaded.claim_validation_path == "claim_validation.json"
    assert reloaded.match_analysis_path == "match_analysis.json"
    assert reloaded.ats_audit_path is None
    assert reloaded.cv_rewrite_path is None
    assert reloaded.interview_prep_path is None


def test_run_ats_only_clears_stale_downstream_paths_on_reused_session(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    session_store.update_session(
        session.session_id,
        {
            "job_description_text": "old job description",
            "parsed_job_description_path": "old_job_description.json",
            "match_analysis_path": "old_match_analysis.json",
            "cv_rewrite_path": "old_cv_rewrite.json",
            "cover_letter_path": "old_cover_letter.json",
            "claim_validation_path": "old_claim_validation.json",
            "interview_prep_path": "old_interview_prep.json",
        },
    )
    orchestrator = build_orchestrator(session_store)

    result = orchestrator.run_ats_only(
        cv_file_path="resume.pdf",
        session_id=session.session_id,
    )
    reloaded = session_store.get_session(session.session_id)

    assert result.ats_audit is not None
    assert reloaded.status == "completed"
    assert reloaded.ats_audit_path == "ats_audit.json"
    assert reloaded.job_description_text is None
    assert reloaded.parsed_job_description_path is None
    assert reloaded.match_analysis_path is None
    assert reloaded.cv_rewrite_path is None
    assert reloaded.cover_letter_path is None
    assert reloaded.claim_validation_path is None
    assert reloaded.interview_prep_path is None


def test_run_full_analysis_restores_previous_inputs_when_ingestion_fails_after_update(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    session_store.update_session(
        session.session_id,
        {
            "status": "completed",
            "uploaded_cv_path": "old-cv.pdf",
            "parsed_document_path": "old-parsed-document.json",
            "job_description_text": "old job description",
            "parsed_job_description_path": "old-job-description.json",
            "candidate_profile_path": "old-candidate-profile.json",
        },
    )
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=FailingIngestionServiceAfterSessionUpdate(session_store),
        profile_extraction_service=StorageAwareProfileExtractionService(session_store),
        ats_audit_service=StorageAwareATSAuditService(session_store),
        match_analysis_service=StorageAwareMatchAnalysisService(session_store),
        cv_rewrite_service=StorageAwareCVRewriteService(session_store),
        cover_letter_service=StorageAwareCoverLetterService(session_store),
        claim_validation_service=StorageAwareClaimValidationService(session_store),
        interview_prep_service=StorageAwareInterviewPrepService(session_store),
        session_store=session_store,
    )

    with pytest.raises(OrchestratorError, match="Full analysis failed"):
        orchestrator.run_full_analysis(
            cv_file_path="resume.pdf",
            job_description_text="new job description",
            session_id=session.session_id,
        )

    reloaded = session_store.get_session(session.session_id)
    assert reloaded.status == "failed"
    assert reloaded.uploaded_cv_path == "old-cv.pdf"
    assert reloaded.parsed_document_path == "old-parsed-document.json"
    assert reloaded.job_description_text == "old job description"
    assert reloaded.parsed_job_description_path == "old-job-description.json"
    assert reloaded.candidate_profile_path == "old-candidate-profile.json"


def test_run_full_analysis_restores_previous_job_description_when_jd_ingestion_fails(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    session_store.update_session(
        session.session_id,
        {
            "status": "completed",
            "job_description_path": "old-job-description.pdf",
            "parsed_job_description_path": "old-job-description.json",
            "candidate_profile_path": "old-candidate-profile.json",
        },
    )
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=FailingJobDescriptionIngestionServiceAfterSessionUpdate(session_store),
        profile_extraction_service=StorageAwareProfileExtractionService(session_store),
        ats_audit_service=StorageAwareATSAuditService(session_store),
        match_analysis_service=StorageAwareMatchAnalysisService(session_store),
        cv_rewrite_service=StorageAwareCVRewriteService(session_store),
        cover_letter_service=StorageAwareCoverLetterService(session_store),
        claim_validation_service=StorageAwareClaimValidationService(session_store),
        interview_prep_service=StorageAwareInterviewPrepService(session_store),
        session_store=session_store,
    )

    with pytest.raises(OrchestratorError, match="Full analysis failed"):
        orchestrator.run_full_analysis(
            cv_file_path="resume.pdf",
            job_description_file_path="job-description.pdf",
            session_id=session.session_id,
        )

    reloaded = session_store.get_session(session.session_id)
    assert reloaded.status == "failed"
    assert reloaded.uploaded_cv_path == "cv-resume.pdf"
    assert reloaded.parsed_document_path == "parsed_document.json"
    assert reloaded.job_description_path == "old-job-description.pdf"
    assert reloaded.parsed_job_description_path == "old-job-description.json"
    assert reloaded.candidate_profile_path == "old-candidate-profile.json"


def test_run_full_analysis_unexpected_claim_validation_bug_fails_with_real_session_store(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    orchestrator = CVAssistantOrchestrator(
        ingestion_service=StorageAwareIngestionService(session_store),
        profile_extraction_service=StorageAwareProfileExtractionService(session_store),
        ats_audit_service=StorageAwareATSAuditService(session_store),
        match_analysis_service=StorageAwareMatchAnalysisService(session_store),
        cv_rewrite_service=StorageAwareCVRewriteService(session_store),
        cover_letter_service=StorageAwareCoverLetterService(session_store),
        claim_validation_service=BuggyClaimValidationService(),
        interview_prep_service=StorageAwareInterviewPrepService(session_store),
        session_store=session_store,
    )

    with pytest.raises(OrchestratorError, match="Full analysis failed"):
        orchestrator.run_full_analysis(
            cv_file_path="resume.pdf",
            job_description_text="Target analytics role with ETL needs.",
            session_id=session.session_id,
        )

    reloaded = session_store.get_session(session.session_id)
    assert reloaded.status == "failed"
    assert reloaded.last_error == "Unexpected claim validation bug."


def test_mark_session_failed_ignores_superseded_run_with_real_session_store(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    orchestrator = build_orchestrator(session_store)

    previous_session, _, stale_run_id = orchestrator._start_session(  # pyright: ignore[reportPrivateUsage]
        session.session_id
    )
    _, _, current_run_id = orchestrator._start_session(  # pyright: ignore[reportPrivateUsage]
        session.session_id
    )
    session_store.update_session(
        session.session_id,
        {"candidate_profile_path": "new-candidate-profile.json"},
        expected_active_run_id=current_run_id,
    )

    orchestrator._mark_session_failed(  # pyright: ignore[reportPrivateUsage]
        session.session_id,
        RuntimeError("stale run failed"),
        set(),
        flow_key="full",
        started_at=previous_session.updated_at,
        run_id=stale_run_id,
        previous_session=previous_session,
    )

    reloaded = session_store.get_session(session.session_id)
    assert reloaded.status == "in_progress"
    assert reloaded.active_run_id == current_run_id
    assert reloaded.candidate_profile_path == "new-candidate-profile.json"
    assert reloaded.last_error is None
