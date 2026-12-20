from pathlib import Path

import pytest
from tests.support.service_fakes import (
    FailingSessionStore,
    build_ats_audit_result,
    build_candidate_profile,
    build_job_description,
    build_parsed_cv,
)

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.services.ats_audit_service import ATSAuditService
from ai_cv_assistant.services.errors import ATSAuditServiceError
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.session_store import SessionStore


class RecordingAuditGenerator:
    def __init__(self, audit_result: ATSAuditResult) -> None:
        self.audit_result = audit_result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ATSAuditResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ATSAuditResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
            }
        )
        return self.audit_result


def build_settings(tmp_path: Path) -> AppSettings:
    return AppSettings.model_validate({"DATA_DIR": str(tmp_path / "data")})


def test_run_ats_audit_persists_artifact_and_session_path(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    generator = RecordingAuditGenerator(build_ats_audit_result())
    service = ATSAuditService(
        audit_generator=generator,
        artifact_store=artifact_store,
        session_store=session_store,
    )

    result = service.run_ats_audit(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id=session.session_id,
        job_description=build_job_description(),
    )
    reloaded_session = session_store.get_session(session.session_id)
    loaded_audit = artifact_store.load_json_artifact(
        session.session_id,
        "ats_audit",
        model=ATSAuditResult,
    )

    assert result.overall_ats_score == 78
    assert reloaded_session.ats_audit_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "ats_audit.json"
    )
    assert loaded_audit.overall_ats_score == 78
    input_text = str(generator.calls[0]["input_text"])
    assert "Parsed CV JSON" in input_text
    assert "Optional parsed job description JSON" in input_text
    assert "CandidateProfile JSON (summary context only; parsed CV is authoritative):" in input_text
    assert "detected CV language: `en`" in str(generator.calls[0]["instructions"])
    assert "markdown_text" not in input_text
    assert "parsing_notes" not in input_text


def test_run_ats_audit_cleans_up_artifact_on_session_update_failure(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    real_session_store = SessionStore(settings=settings)
    session = real_session_store.create_session()
    service = ATSAuditService(
        audit_generator=RecordingAuditGenerator(build_ats_audit_result()),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(session.session_id),
    )

    with pytest.raises(ATSAuditServiceError):
        service.run_ats_audit(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id=session.session_id,
        )

    artifact_path = tmp_path / "data" / "artifacts" / session.session_id / "ats_audit.json"
    assert not artifact_path.exists()
    assert real_session_store.get_session(session.session_id).ats_audit_path is None


def test_run_ats_audit_preserves_existing_artifact_on_rerun_update_failure(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    real_session_store = SessionStore(settings=settings)
    session = real_session_store.create_session()
    initial_service = ATSAuditService(
        audit_generator=RecordingAuditGenerator(build_ats_audit_result()),
        artifact_store=artifact_store,
        session_store=real_session_store,
    )
    initial_service.run_ats_audit(
        build_candidate_profile(),
        build_parsed_cv(),
        session_id=session.session_id,
    )

    rerun_result = build_ats_audit_result().model_copy(update={"overall_ats_score": 81})
    failing_service = ATSAuditService(
        audit_generator=RecordingAuditGenerator(rerun_result),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(
            session.session_id,
            {
                "ats_audit_path": str(
                    tmp_path / "data" / "artifacts" / session.session_id / "ats_audit.json"
                )
            },
        ),
    )

    with pytest.raises(ATSAuditServiceError):
        failing_service.run_ats_audit(
            build_candidate_profile(),
            build_parsed_cv(),
            session_id=session.session_id,
        )

    artifact_path = tmp_path / "data" / "artifacts" / session.session_id / "ats_audit.json"
    assert artifact_path.exists()
    loaded_audit = artifact_store.load_json_artifact(
        session.session_id, "ats_audit", model=ATSAuditResult
    )
    assert loaded_audit.overall_ats_score == 79
    assert real_session_store.get_session(session.session_id).ats_audit_path == str(artifact_path)
