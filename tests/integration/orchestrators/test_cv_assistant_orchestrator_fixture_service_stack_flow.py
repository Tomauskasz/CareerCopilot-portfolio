from __future__ import annotations

from pathlib import Path

from tests.support.service_stack_support import (
    FIXTURES_DIR,
    build_junior_fixture_service_orchestrator,
    build_settings,
)

from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.session_store import SessionStore


def test_full_analysis_runs_through_fixture_backed_service_stack_with_fixture_texts(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    staged_cv_path = tmp_path / "resume.pdf"
    staged_job_path = tmp_path / "job-description.pdf"
    staged_cv_path.write_text(
        (FIXTURES_DIR / "orchestrator_junior_cv.txt").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    staged_job_path.write_text(
        (FIXTURES_DIR / "orchestrator_junior_job_description.txt").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (
        orchestrator,
        profile_generator,
        audit_generator,
        match_generator,
        rewrite_generator,
        cover_letter_generator,
        claim_validator,
        interview_prep_generator,
    ) = build_junior_fixture_service_orchestrator(tmp_path)

    result = orchestrator.run_full_analysis(
        cv_file_path=staged_cv_path,
        job_description_file_path=staged_job_path,
        requested_tones=("formal", "concise"),
    )

    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    reloaded_session = session_store.get_session(result.session.session_id)
    artifact_names = {
        path.name for path in artifact_store.list_artifacts(result.session.session_id)
    }

    assert result.session.status == "completed"
    assert result.candidate_profile is not None
    assert result.candidate_profile.full_name == "Maya Chen"
    assert result.ats_audit is not None
    assert result.match_analysis is not None
    assert result.match_analysis.overall_match_score >= 80
    assert result.match_analysis.missing_skills == []
    assert result.cv_rewrite is not None
    assert result.cover_letter is not None
    assert [letter.tone for letter in result.cover_letter.letters] == ["formal", "concise"]
    assert result.claim_validation is not None
    assert result.interview_prep is not None
    assert reloaded_session.parsed_document_path is not None
    assert reloaded_session.parsed_job_description_path is not None
    assert reloaded_session.candidate_profile_path is not None
    assert reloaded_session.ats_audit_path is not None
    assert reloaded_session.match_analysis_path is not None
    assert reloaded_session.cv_rewrite_path is not None
    assert reloaded_session.cover_letter_path is not None
    assert reloaded_session.claim_validation_path is not None
    assert reloaded_session.interview_prep_path is not None
    assert {
        "parsed_document.json",
        "parsed_job_description.json",
        "candidate_profile.json",
        "ats_audit.json",
        "match_requirements.json",
        "match_semantic_snapshot.json",
        "match_analysis.json",
        "cv_rewrite.json",
        "cover_letter.json",
        "claim_validation.json",
        "interview_prep.json",
    }.issubset(artifact_names)
    assert profile_generator.calls[0]["instructions"]
    assert audit_generator.calls[0]["instructions"]
    assert match_generator.calls[0]["instructions"]
    assert rewrite_generator.calls[0]["instructions"]
    assert cover_letter_generator.calls[0]["instructions"]
    assert claim_validator.calls[0]["instructions"]
    assert interview_prep_generator.calls[0]["instructions"]


def test_full_analysis_supports_single_cover_letter_tone_with_fixture_backed_service_stack(
    tmp_path: Path,
) -> None:
    staged_cv_path = tmp_path / "resume.pdf"
    staged_job_path = tmp_path / "job-description.pdf"
    staged_cv_path.write_text(
        (FIXTURES_DIR / "orchestrator_junior_cv.txt").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    staged_job_path.write_text(
        (FIXTURES_DIR / "orchestrator_junior_job_description.txt").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    orchestrator, *_ = build_junior_fixture_service_orchestrator(tmp_path)

    result = orchestrator.run_full_analysis(
        cv_file_path=staged_cv_path,
        job_description_file_path=staged_job_path,
        requested_tones=("formal",),
    )

    assert result.session.status == "completed"
    assert result.cover_letter is not None
    assert [letter.tone for letter in result.cover_letter.letters] == ["formal"]


def test_ats_only_runs_through_fixture_backed_service_stack_without_role_context(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    staged_cv_path = tmp_path / "resume.pdf"
    staged_cv_path.write_text(
        (FIXTURES_DIR / "orchestrator_junior_cv.txt").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    orchestrator, *_ = build_junior_fixture_service_orchestrator(tmp_path)

    result = orchestrator.run_ats_only(cv_file_path=staged_cv_path)

    session_store = SessionStore(settings=settings)
    reloaded_session = session_store.get_session(result.session.session_id)

    assert result.session.status == "completed"
    assert result.ats_audit is not None
    assert result.match_analysis is None
    assert result.cv_rewrite is None
    assert result.cover_letter is None
    assert result.claim_validation is None
    assert result.interview_prep is None
    assert reloaded_session.job_description_path is None
    assert reloaded_session.parsed_job_description_path is None
    assert reloaded_session.ats_audit_path is not None
    assert reloaded_session.match_analysis_path is None
    assert reloaded_session.cv_rewrite_path is None
    assert reloaded_session.cover_letter_path is None
    assert reloaded_session.claim_validation_path is None
    assert reloaded_session.interview_prep_path is None


def test_interview_only_runs_through_fixture_backed_service_stack_with_targeted_gap_review(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    staged_cv_path = tmp_path / "resume.pdf"
    staged_job_path = tmp_path / "job-description.pdf"
    staged_cv_path.write_text(
        (FIXTURES_DIR / "orchestrator_junior_cv.txt").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    staged_job_path.write_text(
        (FIXTURES_DIR / "orchestrator_junior_job_description.txt").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    orchestrator, *_ = build_junior_fixture_service_orchestrator(tmp_path)

    result = orchestrator.run_interview_only(
        cv_file_path=staged_cv_path,
        job_description_file_path=staged_job_path,
    )

    session_store = SessionStore(settings=settings)
    reloaded_session = session_store.get_session(result.session.session_id)

    assert result.session.status == "completed"
    assert result.ats_audit is None
    assert result.match_analysis is not None
    assert result.cover_letter is None
    assert result.claim_validation is not None
    assert result.interview_prep is not None
    assert reloaded_session.ats_audit_path is None
    assert reloaded_session.match_analysis_path is not None
    assert reloaded_session.cv_rewrite_path is None
    assert reloaded_session.cover_letter_path is None
    assert reloaded_session.claim_validation_path is not None
    assert reloaded_session.interview_prep_path is not None
