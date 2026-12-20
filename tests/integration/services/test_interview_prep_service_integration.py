from pathlib import Path

import pytest
from tests.support.service_fakes import (
    FailingSessionStore,
    build_candidate_profile,
    build_interview_prep_result,
    build_job_description,
    build_match_result,
    build_parsed_cv,
)

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.interview import InterviewPrepResult
from ai_cv_assistant.services.errors import InterviewPrepServiceError
from ai_cv_assistant.services.interview_prep_service import InterviewPrepService
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.session_store import SessionStore


class RecordingInterviewPrepGenerator:
    def __init__(self, result: InterviewPrepResult) -> None:
        self.result = result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[InterviewPrepResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> InterviewPrepResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
            }
        )
        return self.result


def build_settings(tmp_path: Path) -> AppSettings:
    return AppSettings.model_validate({"DATA_DIR": str(tmp_path / "data")})


def test_generate_interview_prep_persists_artifact_and_session_path(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    generator = RecordingInterviewPrepGenerator(build_interview_prep_result())
    service = InterviewPrepService(
        interview_prep_generator=generator,
        artifact_store=artifact_store,
        session_store=session_store,
    )

    result = service.generate_interview_prep(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id=session.session_id,
        job_description=build_job_description(),
    )
    reloaded_session = session_store.get_session(session.session_id)
    loaded_result = artifact_store.load_json_artifact(
        session.session_id,
        "interview_prep",
        model=InterviewPrepResult,
    )

    assert result.questions[3].category == "skill_gap"
    assert reloaded_session.interview_prep_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "interview_prep.json"
    )
    assert loaded_result.star_hints[0].topic == "Dashboard delivery"
    assert "Parsed CV JSON" in str(generator.calls[0]["input_text"])
    assert "MatchAnalysisResult JSON" in str(generator.calls[0]["input_text"])
    assert "markdown_text" not in str(generator.calls[0]["input_text"])
    assert "parsing_notes" not in str(generator.calls[0]["input_text"])


def test_generate_interview_prep_cleans_up_artifact_on_session_update_failure(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    real_session_store = SessionStore(settings=settings)
    session = real_session_store.create_session()
    service = InterviewPrepService(
        interview_prep_generator=RecordingInterviewPrepGenerator(build_interview_prep_result()),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(session.session_id),
    )

    with pytest.raises(InterviewPrepServiceError):
        service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id=session.session_id,
        )

    artifact_path = tmp_path / "data" / "artifacts" / session.session_id / "interview_prep.json"
    assert not artifact_path.exists()
    assert real_session_store.get_session(session.session_id).interview_prep_path is None


def test_generate_interview_prep_preserves_existing_artifact_on_rerun_update_failure(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    real_session_store = SessionStore(settings=settings)
    session = real_session_store.create_session()
    initial_service = InterviewPrepService(
        interview_prep_generator=RecordingInterviewPrepGenerator(build_interview_prep_result()),
        artifact_store=artifact_store,
        session_store=real_session_store,
    )
    initial_service.generate_interview_prep(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id=session.session_id,
    )

    rerun_result = build_interview_prep_result().model_copy(
        update={"prep_summary": "Updated prep summary with sharper role-specific practice focus."}
    )
    failing_service = InterviewPrepService(
        interview_prep_generator=RecordingInterviewPrepGenerator(rerun_result),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(
            session.session_id,
            {
                "interview_prep_path": str(
                    tmp_path / "data" / "artifacts" / session.session_id / "interview_prep.json"
                )
            },
        ),
    )

    with pytest.raises(InterviewPrepServiceError):
        failing_service.generate_interview_prep(
            build_candidate_profile(),
            build_parsed_cv(),
            build_match_result(),
            session_id=session.session_id,
        )

    artifact_path = tmp_path / "data" / "artifacts" / session.session_id / "interview_prep.json"
    assert artifact_path.exists()
    loaded_result = artifact_store.load_json_artifact(
        session.session_id,
        "interview_prep",
        model=InterviewPrepResult,
    )
    assert (
        loaded_result.prep_summary
        == "Updated prep summary with sharper role-specific practice focus."
    )
    assert real_session_store.get_session(session.session_id).interview_prep_path == str(
        artifact_path
    )


def test_generate_interview_prep_persists_artifact_for_any_content(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    invalid_questions = [
        question.model_copy(
            update={"question": "How would you explain your kubernetes migration approach?"}
        )
        if question.category == "technical"
        else question
        for question in build_interview_prep_result().questions
    ]
    invalid_result = build_interview_prep_result().model_copy(
        update={"questions": invalid_questions}
    )
    service = InterviewPrepService(
        interview_prep_generator=RecordingInterviewPrepGenerator(invalid_result),
        artifact_store=artifact_store,
        session_store=session_store,
    )

    result = service.generate_interview_prep(
        build_candidate_profile(),
        build_parsed_cv(),
        build_match_result(),
        session_id=session.session_id,
    )

    artifact_path = tmp_path / "data" / "artifacts" / session.session_id / "interview_prep.json"
    loaded_result = artifact_store.load_json_artifact(
        session.session_id,
        "interview_prep",
        model=InterviewPrepResult,
    )
    assert artifact_path.exists()
    assert session_store.get_session(session.session_id).interview_prep_path is not None
    assert (
        result.questions[2].question
        == "Describe a time you automated a recurring analytics workflow?"
    )
    assert result.star_hints[0].situation is not None
    assert loaded_result.star_hints[0].action is not None
