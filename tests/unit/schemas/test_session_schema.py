from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from ai_cv_assistant.schemas.session import SessionState


def test_session_state_validates_paths_and_timestamps() -> None:
    session = SessionState(
        session_id="session-123",
        status="in_progress",
        active_run_id="run-123",
        created_at=datetime(2026, 3, 19, 10, 0, tzinfo=UTC),
        updated_at=datetime(2026, 3, 19, 10, 5, tzinfo=UTC),
        uploaded_cv_path="data/uploads/session-123/resume.pdf",
        job_description_text="Senior data analyst role focused on experimentation.",
        parsed_document_path="data/artifacts/session-123/parsed_document.json",
        parsed_job_description_path="data/artifacts/session-123/job_description.json",
        interview_prep_path="data/artifacts/session-123/interview_prep.json",
    )

    assert session.status == "in_progress"
    assert session.active_run_id == "run-123"
    assert session.uploaded_cv_path is not None
    assert session.job_description_text is not None
    assert session.parsed_job_description_path is not None
    assert session.interview_prep_path is not None


def test_session_state_rejects_invalid_status() -> None:
    with pytest.raises(ValidationError):
        SessionState.model_validate(
            {
                "session_id": "session-123",
                "status": "queued",
                "created_at": "2026-03-19T10:00:00Z",
                "updated_at": "2026-03-19T10:05:00Z",
            }
        )


def test_session_state_json_schema_contains_required_fields() -> None:
    schema = SessionState.model_json_schema()

    assert "session_id" in schema["required"]
    assert "created_at" in schema["required"]
    assert "active_run_id" in schema["properties"]
    assert "job_description_text" in schema["properties"]
    assert "parsed_job_description_path" in schema["properties"]
    assert "interview_prep_path" in schema["properties"]
