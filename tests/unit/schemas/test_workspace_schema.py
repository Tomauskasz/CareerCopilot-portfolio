from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from ai_cv_assistant.schemas.workspace import (
    ReviewWorkspaceSnapshot,
    RunArtifactPointer,
    RunManifest,
    RunSummary,
    SessionSummary,
)


def test_run_manifest_validates_artifact_registry_and_metrics() -> None:
    manifest = RunManifest(
        session_id="session-123",
        run_id="run-456",
        flow_key="full",
        status="completed_with_warnings",
        started_at=datetime(2026, 4, 10, 9, 0, tzinfo=UTC),
        completed_at=datetime(2026, 4, 10, 9, 4, tzinfo=UTC),
        warning_count=2,
        artifact_paths=[
            RunArtifactPointer(
                artifact_key="ats_audit",
                path="data/artifacts/session-123/run-456/ats_audit.json",
            ),
            RunArtifactPointer(
                artifact_key="match_analysis",
                path="data/artifacts/session-123/run-456/match_analysis.json",
            ),
        ],
        latest_result_metrics={"ats_score": 82, "fit_score": 74},
    )

    assert manifest.flow_key == "full"
    assert manifest.warning_count == 2
    assert manifest.artifact_paths[0].artifact_key == "ats_audit"
    assert manifest.latest_result_metrics["fit_score"] == 74


def test_run_manifest_rejects_negative_warning_count() -> None:
    with pytest.raises(ValidationError):
        RunManifest.model_validate(
            {
                "session_id": "session-123",
                "run_id": "run-456",
                "flow_key": "full",
                "status": "completed",
                "started_at": "2026-04-10T09:00:00Z",
                "warning_count": -1,
            }
        )


def test_run_summary_rejects_invalid_flow_key() -> None:
    with pytest.raises(ValidationError):
        RunSummary.model_validate(
            {
                "session_id": "session-123",
                "run_id": "run-456",
                "flow_key": "rewrite_only",
                "status": "completed",
                "started_at": "2026-04-10T09:00:00Z",
            }
        )


def test_review_workspace_snapshot_accepts_partial_run_artifacts() -> None:
    snapshot = ReviewWorkspaceSnapshot(
        session=SessionSummary(
            session_id="session-123",
            status="completed",
            created_at=datetime(2026, 4, 10, 8, 55, tzinfo=UTC),
            updated_at=datetime(2026, 4, 10, 9, 5, tzinfo=UTC),
            active_run_id="run-456",
        ),
        run=RunSummary(
            session_id="session-123",
            run_id="run-456",
            flow_key="ats_only",
            status="completed",
            started_at=datetime(2026, 4, 10, 9, 0, tzinfo=UTC),
            completed_at=datetime(2026, 4, 10, 9, 2, tzinfo=UTC),
            latest_result_metrics={"ats_score": 88},
        ),
        manifest=RunManifest(
            session_id="session-123",
            run_id="run-456",
            flow_key="ats_only",
            status="completed",
            started_at=datetime(2026, 4, 10, 9, 0, tzinfo=UTC),
            completed_at=datetime(2026, 4, 10, 9, 2, tzinfo=UTC),
            artifact_paths=[
                RunArtifactPointer(
                    artifact_key="ats_audit",
                    path="data/artifacts/session-123/run-456/ats_audit.json",
                )
            ],
            latest_result_metrics={"ats_score": 88},
        ),
    )

    assert snapshot.run.flow_key == "ats_only"
    assert snapshot.ats_audit is None
    assert snapshot.manifest.artifact_paths[0].path.endswith("ats_audit.json")


def test_review_workspace_snapshot_json_schema_contains_manifest_and_artifacts() -> None:
    schema = ReviewWorkspaceSnapshot.model_json_schema()

    assert "session" in schema["required"]
    assert "run" in schema["required"]
    assert "manifest" in schema["required"]
    assert "parsed_document" in schema["properties"]
    assert "candidate_profile" in schema["properties"]
    assert "keyword_placement_plan" in schema["properties"]
    assert "story_bank" in schema["properties"]
    assert "tailored_cv_draft" in schema["properties"]
    assert "cover_letter" in schema["properties"]
    assert "interview_prep" in schema["properties"]
