from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

import pytest
from tests.support.fixture_flow_support import (
    FIXTURES_DIR,
    FixtureFlowScenario,
    build_fixture_orchestrator,
    build_settings,
)

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators.errors import OrchestratorError
from ai_cv_assistant.storage.errors import SessionStoreError
from ai_cv_assistant.storage.session_store import SessionStore


class FailOnMatchAnalysisUpdateSessionStore(SessionStore):
    def __init__(self, *, settings: AppSettings) -> None:
        super().__init__(settings=settings)
        self.fail_updates = False
        self.failed_once = False

    def update_session(
        self,
        session_id: str,
        patch: Mapping[str, object],
        *,
        expected_active_run_id: str | None = None,
    ):
        if (
            self.fail_updates
            and not self.failed_once
            and patch == {"match_analysis_path": "match_analysis.json"}
        ):
            self.failed_once = True
            raise SessionStoreError("fixture match analysis write failed")
        return super().update_session(
            session_id,
            patch,
            expected_active_run_id=expected_active_run_id,
        )


class FailOnClaimValidationUpdateSessionStore(SessionStore):
    def __init__(self, *, settings: AppSettings) -> None:
        super().__init__(settings=settings)
        self.fail_updates = False
        self.failed_once = False

    def update_session(
        self,
        session_id: str,
        patch: Mapping[str, object],
        *,
        expected_active_run_id: str | None = None,
    ):
        if (
            self.fail_updates
            and not self.failed_once
            and patch == {"claim_validation_path": "claim_validation.json"}
        ):
            self.failed_once = True
            raise SessionStoreError("fixture claim validation write failed")
        return super().update_session(
            session_id,
            patch,
            expected_active_run_id=expected_active_run_id,
        )


@pytest.mark.parametrize(
    ("cv_fixture", "job_fixture", "expected_headline", "expected_missing"),
    [
        (
            "orchestrator_junior_cv.txt",
            "orchestrator_junior_job_description.txt",
            "Junior Data Analyst",
            [],
        ),
        (
            "orchestrator_technical_cv.txt",
            "orchestrator_technical_job_description.txt",
            "Analytics Engineer",
            [],
        ),
        (
            "orchestrator_weak_cv.txt",
            "orchestrator_strong_job_description.txt",
            "Operations Coordinator",
            ["SQL", "EXPERIMENT"],
        ),
    ],
)
def test_full_analysis_end_to_end_with_realistic_fixture_pairs(
    tmp_path: Path,
    cv_fixture: str,
    job_fixture: str,
    expected_headline: str,
    expected_missing: list[str],
) -> None:
    orchestrator = build_fixture_orchestrator(tmp_path)

    result = orchestrator.run_full_analysis(
        cv_file_path=FIXTURES_DIR / cv_fixture,
        job_description_file_path=FIXTURES_DIR / job_fixture,
        requested_tones=("formal", "concise"),
    )

    assert result.session.status == "completed"
    assert result.candidate_profile is not None
    assert result.candidate_profile.headline == expected_headline
    assert result.ats_audit is not None
    assert result.cover_letter is not None
    assert len(result.cover_letter.letters) == 2
    assert result.interview_prep is not None
    assert result.match_analysis is not None
    for skill in expected_missing:
        assert skill in result.match_analysis.missing_skills


def test_fixture_flows_generate_distinct_candidate_profiles(tmp_path: Path) -> None:
    orchestrator = build_fixture_orchestrator(tmp_path)

    junior_result = orchestrator.run_interview_only(
        cv_file_path=FIXTURES_DIR / "orchestrator_junior_cv.txt",
        job_description_file_path=FIXTURES_DIR / "orchestrator_junior_job_description.txt",
    )
    technical_result = orchestrator.run_interview_only(
        cv_file_path=FIXTURES_DIR / "orchestrator_technical_cv.txt",
        job_description_file_path=FIXTURES_DIR / "orchestrator_technical_job_description.txt",
    )

    assert junior_result.candidate_profile is not None
    assert technical_result.candidate_profile is not None
    assert junior_result.candidate_profile.full_name != technical_result.candidate_profile.full_name
    assert "SQL" in junior_result.candidate_profile.skills
    assert "dbt" in technical_result.candidate_profile.skills
    assert junior_result.interview_prep is not None
    assert technical_result.interview_prep is not None


def test_fixture_full_flow_outputs_are_json_serializable(tmp_path: Path) -> None:
    orchestrator = build_fixture_orchestrator(tmp_path)

    result = orchestrator.run_full_analysis(
        cv_file_path=FIXTURES_DIR / "orchestrator_junior_cv.txt",
        job_description_file_path=FIXTURES_DIR / "orchestrator_junior_job_description.txt",
        requested_tones=("formal", "tech_focused"),
    )

    payload = {
        "session": result.session.model_dump(mode="json"),
        "candidate_profile": (
            result.candidate_profile.model_dump(mode="json")
            if result.candidate_profile is not None
            else None
        ),
        "match_analysis": (
            result.match_analysis.model_dump(mode="json")
            if result.match_analysis is not None
            else None
        ),
        "warnings": list(result.warnings),
    }
    serialized = json.loads(json.dumps(payload))
    assert serialized["session"]["status"] == "completed"


def test_fixture_full_flow_completes_with_warnings_on_unsupported_cover_letter_claim(
    tmp_path: Path,
) -> None:
    orchestrator = build_fixture_orchestrator(
        tmp_path,
        scenario=FixtureFlowScenario(unsupported_cover_letter_claim=True),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path=FIXTURES_DIR / "orchestrator_junior_cv.txt",
        job_description_file_path=FIXTURES_DIR / "orchestrator_junior_job_description.txt",
        requested_tones=("formal", "concise"),
    )

    assert result.session.status == "completed_with_warnings"
    assert result.cover_letter is not None
    assert result.claim_validation is not None
    assert result.claim_validation.unsupported_claims
    assert any("Claim validation warnings:" in warning for warning in result.warnings)


def test_fixture_full_flow_fails_when_claim_validation_omits_review_for_generated_artifact(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    orchestrator = build_fixture_orchestrator(
        tmp_path,
        session_store=session_store,
        scenario=FixtureFlowScenario(omit_cv_rewrite_review=True),
    )

    with pytest.raises(OrchestratorError, match="omitted review sections"):
        orchestrator.run_full_analysis(
            cv_file_path=FIXTURES_DIR / "orchestrator_junior_cv.txt",
            job_description_file_path=FIXTURES_DIR / "orchestrator_junior_job_description.txt",
            session_id=session.session_id,
        )

    failed_session = session_store.get_session(session.session_id)
    assert failed_session.status == "failed"
    assert failed_session.claim_validation_path is None


def test_fixture_full_flow_preserves_grounding_review_when_cv_rewrite_is_blocked(
    tmp_path: Path,
) -> None:
    orchestrator = build_fixture_orchestrator(
        tmp_path,
        scenario=FixtureFlowScenario(block_cv_rewrite=True),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path=FIXTURES_DIR / "orchestrator_junior_cv.txt",
        job_description_file_path=FIXTURES_DIR / "orchestrator_junior_job_description.txt",
        requested_tones=("formal", "concise"),
    )

    assert result.session.status == "completed_with_warnings"
    assert result.cv_rewrite is not None
    assert result.session.cv_rewrite_path == "cv_rewrite.json"
    assert result.session.cv_rewrite_grounding_review_path == "cv_rewrite_grounding_review.json"
    assert any("CV rewrite grounding review:" in warning for warning in result.warnings)


def test_fixture_full_flow_preserves_grounding_review_when_cover_letter_is_blocked(
    tmp_path: Path,
) -> None:
    orchestrator = build_fixture_orchestrator(
        tmp_path,
        scenario=FixtureFlowScenario(block_cover_letter=True),
    )

    result = orchestrator.run_full_analysis(
        cv_file_path=FIXTURES_DIR / "orchestrator_junior_cv.txt",
        job_description_file_path=FIXTURES_DIR / "orchestrator_junior_job_description.txt",
        requested_tones=("formal", "concise"),
    )

    assert result.session.status == "completed_with_warnings"
    assert result.cover_letter is not None
    assert result.session.cover_letter_path == "cover_letter.json"
    assert result.session.cover_letter_grounding_review_path == "cover_letter_grounding_review.json"
    assert any("Cover letter grounding review:" in warning for warning in result.warnings)


def test_fixture_interview_only_completes_with_warnings_on_unsupported_interview_prep_claim(
    tmp_path: Path,
) -> None:
    orchestrator = build_fixture_orchestrator(
        tmp_path,
        scenario=FixtureFlowScenario(unsupported_interview_prep_claim=True),
    )

    result = orchestrator.run_interview_only(
        cv_file_path=FIXTURES_DIR / "orchestrator_weak_cv.txt",
        job_description_file_path=FIXTURES_DIR / "orchestrator_strong_job_description.txt",
    )

    assert result.session.status == "completed_with_warnings"
    assert result.interview_prep is not None
    assert result.claim_validation is not None
    assert result.claim_validation.unsupported_claims
    assert any("Claim validation warnings:" in warning for warning in result.warnings)


def test_fixture_full_flow_fails_when_claim_validation_omits_cover_letter_review(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    orchestrator = build_fixture_orchestrator(
        tmp_path,
        session_store=session_store,
        scenario=FixtureFlowScenario(omit_cover_letter_review=True),
    )

    with pytest.raises(OrchestratorError, match="omitted review sections"):
        orchestrator.run_full_analysis(
            cv_file_path=FIXTURES_DIR / "orchestrator_junior_cv.txt",
            job_description_file_path=FIXTURES_DIR / "orchestrator_junior_job_description.txt",
            session_id=session.session_id,
        )

    failed_session = session_store.get_session(session.session_id)
    assert failed_session.status == "failed"
    assert failed_session.claim_validation_path is None


def test_fixture_full_flow_rerun_restores_previous_downstream_outputs_on_match_write_failure(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    session_store = FailOnMatchAnalysisUpdateSessionStore(settings=settings)
    session = session_store.create_session()
    session_store.update_session(
        session.session_id,
        {
            "status": "completed",
            "uploaded_cv_path": "old-cv.pdf",
            "parsed_document_path": "old_parsed_document.json",
            "job_description_path": "old-job-description.pdf",
            "parsed_job_description_path": "old_parsed_job_description.json",
            "candidate_profile_path": "old_candidate_profile.json",
            "ats_audit_path": "old_ats_audit.json",
            "match_analysis_path": "old_match_analysis.json",
            "cv_rewrite_path": "old_cv_rewrite.json",
            "cover_letter_path": "old_cover_letter.json",
            "claim_validation_path": "old_claim_validation.json",
            "interview_prep_path": "old_interview_prep.json",
        },
    )
    session_store.fail_updates = True
    orchestrator = build_fixture_orchestrator(tmp_path, session_store=session_store)

    with pytest.raises(OrchestratorError, match="fixture match analysis write failed"):
        orchestrator.run_full_analysis(
            cv_file_path=FIXTURES_DIR / "orchestrator_junior_cv.txt",
            job_description_file_path=FIXTURES_DIR / "orchestrator_junior_job_description.txt",
            session_id=session.session_id,
        )

    failed_session = session_store.get_session(session.session_id)
    assert failed_session.status == "failed"
    assert failed_session.uploaded_cv_path is not None
    assert failed_session.uploaded_cv_path != "old-cv.pdf"
    assert failed_session.parsed_document_path == "parsed_document.json"
    assert failed_session.job_description_path is not None
    assert failed_session.job_description_path != "old-job-description.pdf"
    assert failed_session.parsed_job_description_path == "parsed_job_description.json"
    assert failed_session.candidate_profile_path == "candidate_profile.json"
    assert failed_session.ats_audit_path == "ats_audit.json"
    assert failed_session.match_analysis_path == "old_match_analysis.json"
    assert failed_session.cv_rewrite_path == "old_cv_rewrite.json"
    assert failed_session.cover_letter_path == "old_cover_letter.json"
    assert failed_session.claim_validation_path == "old_claim_validation.json"
    assert failed_session.interview_prep_path == "old_interview_prep.json"


def test_fixture_full_flow_rerun_restores_previous_stage_eight_outputs_on_claim_validation_write_failure(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    session_store = FailOnClaimValidationUpdateSessionStore(settings=settings)
    session = session_store.create_session()
    session_store.update_session(
        session.session_id,
        {
            "status": "completed",
            "uploaded_cv_path": "old-cv.pdf",
            "parsed_document_path": "old_parsed_document.json",
            "job_description_path": "old-job-description.pdf",
            "parsed_job_description_path": "old_parsed_job_description.json",
            "candidate_profile_path": "old_candidate_profile.json",
            "ats_audit_path": "old_ats_audit.json",
            "match_analysis_path": "old_match_analysis.json",
            "cv_rewrite_path": "old_cv_rewrite.json",
            "cover_letter_path": "old_cover_letter.json",
            "claim_validation_path": "old_claim_validation.json",
            "interview_prep_path": "old_interview_prep.json",
        },
    )
    session_store.fail_updates = True
    orchestrator = build_fixture_orchestrator(tmp_path, session_store=session_store)

    with pytest.raises(OrchestratorError, match="fixture claim validation write failed"):
        orchestrator.run_full_analysis(
            cv_file_path=FIXTURES_DIR / "orchestrator_junior_cv.txt",
            job_description_file_path=FIXTURES_DIR / "orchestrator_junior_job_description.txt",
            session_id=session.session_id,
        )

    failed_session = session_store.get_session(session.session_id)
    assert failed_session.status == "failed"
    assert failed_session.uploaded_cv_path is not None
    assert failed_session.uploaded_cv_path != "old-cv.pdf"
    assert failed_session.parsed_document_path == "parsed_document.json"
    assert failed_session.job_description_path is not None
    assert failed_session.job_description_path != "old-job-description.pdf"
    assert failed_session.parsed_job_description_path == "parsed_job_description.json"
    assert failed_session.candidate_profile_path == "candidate_profile.json"
    assert failed_session.ats_audit_path == "ats_audit.json"
    assert failed_session.match_analysis_path == "match_analysis.json"
    assert failed_session.cv_rewrite_path == "cv_rewrite.json"
    assert failed_session.cover_letter_path == "cover_letter.json"
    assert failed_session.claim_validation_path == "old_claim_validation.json"
    assert failed_session.interview_prep_path == "old_interview_prep.json"
