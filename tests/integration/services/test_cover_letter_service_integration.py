from pathlib import Path

import pytest
from tests.support.service_fakes import (
    FailingSessionStore,
    build_candidate_profile,
    build_cover_letter_result,
    build_job_description,
    build_match_result,
    build_parsed_cv,
    build_review,
)

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.cover_letter import CoverLetterResult
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.services.cover_letter_service import CoverLetterService
from ai_cv_assistant.services.errors import CoverLetterServiceError
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.session_store import SessionStore


class RecordingCoverLetterGenerator:
    def __init__(self, results: list[CoverLetterResult]) -> None:
        self._results = results
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[CoverLetterResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> CoverLetterResult:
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

    def review_cover_letters(
        self,
        *,
        candidate_profile: CandidateProfile,
        parsed_document: ParsedDocument,
        match_result: MatchAnalysisResult,
        cover_letter_result: CoverLetterResult,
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


def test_generate_cover_letters_persists_artifact_and_review_paths(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    generator = RecordingCoverLetterGenerator([build_cover_letter_result()])
    service = CoverLetterService(
        cover_letter_generator=generator,
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=StaticGroundingReviewService([build_review()]),
        settings=settings,
    )

    result, review = service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id=session.session_id,
        job_description=build_job_description(),
        requested_tones=("formal", "concise"),
    )
    reloaded_session = session_store.get_session(session.session_id)
    loaded_result = artifact_store.load_json_artifact(
        session.session_id,
        "cover_letter",
        model=CoverLetterResult,
    )
    loaded_review = artifact_store.load_json_artifact(
        session.session_id,
        "cover_letter_grounding_review",
        model=GroundingReviewResult,
    )

    assert result.letters[0].tone == "formal"
    assert reloaded_session.cover_letter_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "cover_letter.json"
    )
    assert reloaded_session.cover_letter_grounding_review_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "cover_letter_grounding_review.json"
    )
    assert loaded_result.letters[1].tone == "concise"
    assert review.verdict == "pass"
    assert loaded_review.verdict == "pass"
    assert "Requested tones JSON" in str(generator.calls[0]["input_text"])
    assert "markdown_text" not in str(generator.calls[0]["input_text"])
    assert "parsing_notes" not in str(generator.calls[0]["input_text"])


def test_generate_cover_letters_persists_warning_verdict_by_default(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path, retries=0)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    service = CoverLetterService(
        cover_letter_generator=RecordingCoverLetterGenerator([build_cover_letter_result()]),
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=StaticGroundingReviewService([build_review("warn")]),
        settings=settings,
    )

    result, review = service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id=session.session_id,
        requested_tones=("formal", "concise"),
    )

    reloaded_session = session_store.get_session(session.session_id)
    assert result.letters[0].tone == "formal"
    assert review.verdict == "warn"
    assert reloaded_session.cover_letter_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "cover_letter.json"
    )
    assert reloaded_session.cover_letter_grounding_review_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "cover_letter_grounding_review.json"
    )
    assert (tmp_path / "data" / "artifacts" / session.session_id / "cover_letter.json").exists()


def test_generate_cover_letters_persists_fail_verdict_after_retries(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path, retries=0)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    service = CoverLetterService(
        cover_letter_generator=RecordingCoverLetterGenerator([build_cover_letter_result()]),
        artifact_store=artifact_store,
        session_store=session_store,
        grounding_review_service=StaticGroundingReviewService([build_review("fail")]),
        settings=settings,
    )

    result, review = service.generate_cover_letters(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id=session.session_id,
        requested_tones=("formal", "concise"),
    )

    reloaded_session = session_store.get_session(session.session_id)
    assert result.letters[0].tone == "formal"
    assert review.verdict == "fail"
    assert reloaded_session.cover_letter_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "cover_letter.json"
    )
    assert (tmp_path / "data" / "artifacts" / session.session_id / "cover_letter.json").exists()


def test_generate_cover_letters_cleans_up_artifacts_on_session_update_failure(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    real_session_store = SessionStore(settings=settings)
    session = real_session_store.create_session()
    service = CoverLetterService(
        cover_letter_generator=RecordingCoverLetterGenerator([build_cover_letter_result()]),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(session.session_id),
        grounding_review_service=StaticGroundingReviewService([build_review()]),
        settings=settings,
    )

    with pytest.raises(CoverLetterServiceError):
        service.generate_cover_letters(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id=session.session_id,
            requested_tones=("formal", "concise"),
        )

    assert not (tmp_path / "data" / "artifacts" / session.session_id / "cover_letter.json").exists()
