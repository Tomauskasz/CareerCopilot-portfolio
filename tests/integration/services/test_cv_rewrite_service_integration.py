from pathlib import Path

import pytest
from tests.support.service_fakes import (
    FailingSessionStore,
    build_ats_audit_result,
    build_candidate_profile,
    build_cv_rewrite_result,
    build_job_description,
    build_match_result,
    build_parsed_cv,
    build_review,
)

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.schemas.rewrite import CVRewriteResult
from ai_cv_assistant.services.cv_rewrite_service import CVRewriteService
from ai_cv_assistant.services.errors import CVRewriteServiceError
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.session_store import SessionStore


class RecordingRewriteGenerator:
    def __init__(self, results: list[CVRewriteResult]) -> None:
        self._results = results
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CVRewriteResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CVRewriteResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
            }
        )
        return self._results.pop(0)


class StaticGroundingReviewService:
    def __init__(self, reviews: list[GroundingReviewResult]) -> None:
        self._reviews = reviews

    def review_cv_rewrite(
        self,
        *,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        ats_audit: ATSAuditResult,
        match_result: MatchAnalysisResult,
        cv_rewrite_result: CVRewriteResult,
        job_description: ParsedDocument | None = None,
    ) -> GroundingReviewResult:
        return self._reviews.pop(0)


def build_settings(
    tmp_path: Path,
    *,
    retries: int = 1,
) -> AppSettings:
    return AppSettings.model_validate(
        {
            "DATA_DIR": str(tmp_path / "data"),
            "OPENAI_API_KEY": "test-key",
            "RETRIES": retries,
        }
    )


def test_rewrite_cv_persists_artifact_and_review_paths(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    generator = RecordingRewriteGenerator([build_cv_rewrite_result()])
    service = CVRewriteService(
        rewrite_generator=generator,
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=StaticGroundingReviewService([build_review()]),
        settings=settings,
    )

    result, review = service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id=session.session_id,
        job_description=build_job_description(),
    )
    reloaded_session = session_store.get_session(session.session_id)
    loaded_result = artifact_store.load_json_artifact(
        session.session_id,
        "cv_rewrite",
        model=CVRewriteResult,
    )
    loaded_review = artifact_store.load_json_artifact(
        session.session_id,
        "cv_rewrite_grounding_review",
        model=GroundingReviewResult,
    )

    assert result.sections[0].items[0].title == "Rewrite summary"
    assert reloaded_session.cv_rewrite_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "cv_rewrite.json"
    )
    assert reloaded_session.cv_rewrite_grounding_review_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "cv_rewrite_grounding_review.json"
    )
    assert any(
        item.kind == "rewrite" for section in loaded_result.sections for item in section.items
    )
    assert review.verdict == "pass"
    assert loaded_review.verdict == "pass"
    assert "Parsed CV JSON" in str(generator.calls[0]["input_text"])


def test_rewrite_cv_persists_warning_verdict_by_default(tmp_path: Path) -> None:
    settings = build_settings(tmp_path, retries=0)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    service = CVRewriteService(
        rewrite_generator=RecordingRewriteGenerator([build_cv_rewrite_result()]),
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=StaticGroundingReviewService([build_review("warn")]),
        settings=settings,
    )

    result, review = service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id=session.session_id,
    )

    reloaded_session = session_store.get_session(session.session_id)
    assert review.verdict == "warn"
    assert any(item.kind == "rewrite" for section in result.sections for item in section.items)
    assert reloaded_session.cv_rewrite_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "cv_rewrite.json"
    )
    assert reloaded_session.cv_rewrite_grounding_review_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "cv_rewrite_grounding_review.json"
    )
    assert (tmp_path / "data" / "artifacts" / session.session_id / "cv_rewrite.json").exists()
    assert (
        tmp_path / "data" / "artifacts" / session.session_id / "cv_rewrite_grounding_review.json"
    ).exists()


def test_rewrite_cv_persists_fail_verdict_after_retries(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path, retries=0)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    service = CVRewriteService(
        rewrite_generator=RecordingRewriteGenerator([build_cv_rewrite_result()]),
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=StaticGroundingReviewService([build_review("fail")]),
        settings=settings,
    )

    result, review = service.rewrite_cv(
        build_candidate_profile(),
        build_parsed_cv(),
        build_ats_audit_result(),
        build_match_result(),
        session_id=session.session_id,
    )

    reloaded_session = session_store.get_session(session.session_id)
    assert review.verdict == "fail"
    assert any(item.kind == "rewrite" for section in result.sections for item in section.items)
    assert reloaded_session.cv_rewrite_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "cv_rewrite.json"
    )
    assert (tmp_path / "data" / "artifacts" / session.session_id / "cv_rewrite.json").exists()


def test_rewrite_cv_cleans_up_artifacts_on_session_update_failure(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    real_session_store = SessionStore(settings=settings)
    session = real_session_store.create_session()
    service = CVRewriteService(
        rewrite_generator=RecordingRewriteGenerator([build_cv_rewrite_result()]),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(session.session_id),
        grounding_review_service=StaticGroundingReviewService([build_review()]),
        settings=settings,
    )

    with pytest.raises(CVRewriteServiceError):
        service.rewrite_cv(
            build_candidate_profile(),
            build_parsed_cv(),
            build_ats_audit_result(),
            build_match_result(),
            session_id=session.session_id,
        )

    assert not (tmp_path / "data" / "artifacts" / session.session_id / "cv_rewrite.json").exists()
