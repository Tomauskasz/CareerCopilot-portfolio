from pathlib import Path

import pytest
from tests.support.service_fakes import (
    FailingSessionStore,
    build_candidate_profile,
    build_claim_validation_result,
    build_cover_letter_result,
    build_cv_rewrite_result,
    build_parsed_cv,
)

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationResult,
)
from ai_cv_assistant.services.claim_validation_service import ClaimValidationService
from ai_cv_assistant.services.errors import ClaimValidationServiceError
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.session_store import SessionStore


class RecordingClaimValidator:
    def __init__(self, result: ClaimValidationResult) -> None:
        self.result = result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ClaimValidationResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ClaimValidationResult:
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


def test_validate_claims_persists_artifact_and_session_path(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    generator = RecordingClaimValidator(build_claim_validation_result())
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=artifact_store,
        session_store=session_store,
    )

    result = service.validate_claims(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id=session.session_id,
        cover_letter_result=build_cover_letter_result(),
    )
    reloaded_session = session_store.get_session(session.session_id)
    loaded_result = artifact_store.load_json_artifact(
        session.session_id,
        "claim_validation",
        model=ClaimValidationResult,
    )

    assert result.validation_summary.startswith("Mostly grounded")
    assert reloaded_session.claim_validation_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "claim_validation.json"
    )
    assert loaded_result.unsupported_claims == []
    assert "Candidate evidence JSON" in str(generator.calls[0]["input_text"])
    assert "Target-role context JSON" in str(generator.calls[0]["input_text"])
    assert "Cover letter validation payload JSON" in str(generator.calls[0]["input_text"])
    assert "CV rewrite validation payload JSON" in str(generator.calls[0]["input_text"])
    assert "assertive_candidate_facing_content" in str(generator.calls[0]["input_text"])
    assert "markdown_text" not in str(generator.calls[0]["input_text"])
    assert "parsing_notes" not in str(generator.calls[0]["input_text"])


def test_validate_claims_accepts_rewrite_only_context(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    generator = RecordingClaimValidator(build_claim_validation_result())
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=artifact_store,
        session_store=session_store,
    )

    result = service.validate_claims(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id=session.session_id,
        cv_rewrite_result=build_cv_rewrite_result(),
    )

    assert result.validation_summary.startswith("Mostly grounded")
    assert "null" in str(generator.calls[0]["input_text"])
    assert "current_text" not in str(generator.calls[0]["input_text"])


def test_validate_claims_accepts_cover_letter_and_rewrite_context_together(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    generator = RecordingClaimValidator(build_claim_validation_result())
    service = ClaimValidationService(
        claim_validator=generator,
        artifact_store=artifact_store,
        session_store=session_store,
    )

    result = service.validate_claims(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id=session.session_id,
        cover_letter_result=build_cover_letter_result(),
        cv_rewrite_result=build_cv_rewrite_result(),
    )

    assert result.validation_summary.startswith("Mostly grounded")
    assert "current_text" not in str(generator.calls[0]["input_text"])


def test_validate_claims_cleans_up_artifact_on_session_update_failure(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    real_session_store = SessionStore(settings=settings)
    session = real_session_store.create_session()
    service = ClaimValidationService(
        claim_validator=RecordingClaimValidator(build_claim_validation_result()),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(session.session_id),
    )

    with pytest.raises(ClaimValidationServiceError):
        service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id=session.session_id,
            cover_letter_result=build_cover_letter_result(),
        )

    artifact_path = tmp_path / "data" / "artifacts" / session.session_id / "claim_validation.json"
    assert not artifact_path.exists()
    assert real_session_store.get_session(session.session_id).claim_validation_path is None


def test_validate_claims_preserves_existing_artifact_on_rerun_update_failure(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    real_session_store = SessionStore(settings=settings)
    session = real_session_store.create_session()
    initial_service = ClaimValidationService(
        claim_validator=RecordingClaimValidator(build_claim_validation_result()),
        artifact_store=artifact_store,
        session_store=real_session_store,
    )
    initial_service.validate_claims(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id=session.session_id,
        cover_letter_result=build_cover_letter_result(),
    )

    rerun_result = build_claim_validation_result().model_copy(
        update={"validation_summary": "Re-run summary with updated claim review."}
    )
    failing_service = ClaimValidationService(
        claim_validator=RecordingClaimValidator(rerun_result),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(
            session.session_id,
            {
                "claim_validation_path": str(
                    tmp_path / "data" / "artifacts" / session.session_id / "claim_validation.json"
                )
            },
        ),
    )

    with pytest.raises(ClaimValidationServiceError):
        failing_service.validate_claims(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id=session.session_id,
            cover_letter_result=build_cover_letter_result(),
        )

    artifact_path = tmp_path / "data" / "artifacts" / session.session_id / "claim_validation.json"
    assert artifact_path.exists()
    loaded_result = artifact_store.load_json_artifact(
        session.session_id,
        "claim_validation",
        model=ClaimValidationResult,
    )
    assert loaded_result.validation_summary == "Re-run summary with updated claim review."
    assert real_session_store.get_session(session.session_id).claim_validation_path == str(
        artifact_path
    )
