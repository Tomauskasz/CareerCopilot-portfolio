from datetime import UTC, datetime
from pathlib import Path

import pytest

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.session import SessionStatus
from ai_cv_assistant.schemas.workspace import RunArtifactPointer, RunManifest
from ai_cv_assistant.storage.errors import RunNotFoundError
from ai_cv_assistant.storage.run_store import RunStore


def build_settings(tmp_path: Path) -> AppSettings:
    return AppSettings.model_validate({"DATA_DIR": str(tmp_path / "data")})


def build_manifest(
    *,
    session_id: str = "session-123",
    run_id: str,
    started_at: datetime,
    status: SessionStatus = "completed",
    warning_count: int = 0,
) -> RunManifest:
    return RunManifest(
        session_id=session_id,
        run_id=run_id,
        flow_key="full",
        status=status,
        started_at=started_at,
        completed_at=started_at,
        warning_count=warning_count,
        artifact_paths=[
            RunArtifactPointer(
                artifact_key="candidate_profile",
                path=f"data/artifacts/{session_id}/{run_id}/candidate_profile.json",
            )
        ],
        latest_result_metrics={"ats_score": 82},
        error_message="boom" if status == "failed" else None,
    )


def test_upsert_and_get_run_roundtrip(tmp_path: Path) -> None:
    store = RunStore(settings=build_settings(tmp_path))
    manifest = build_manifest(
        run_id="run-123",
        started_at=datetime(2026, 4, 11, 9, 0, tzinfo=UTC),
        warning_count=2,
    )

    store.upsert_run(manifest, manifest_path="data/artifacts/session-123/run-123/run_manifest.json")

    run = store.get_run("session-123", "run-123")

    assert run.run_id == "run-123"
    assert run.warning_count == 2
    assert run.latest_result_metrics["ats_score"] == 82


def test_list_session_runs_orders_newest_first(tmp_path: Path) -> None:
    store = RunStore(settings=build_settings(tmp_path))
    older = build_manifest(
        run_id="run-older",
        started_at=datetime(2026, 4, 11, 9, 0, tzinfo=UTC),
    )
    newer = build_manifest(
        run_id="run-newer",
        started_at=datetime(2026, 4, 11, 10, 0, tzinfo=UTC),
        status="completed_with_warnings",
        warning_count=1,
    )

    store.upsert_run(older, manifest_path="data/artifacts/session-123/run-older/run_manifest.json")
    store.upsert_run(newer, manifest_path="data/artifacts/session-123/run-newer/run_manifest.json")

    runs = store.list_session_runs("session-123")

    assert [run.run_id for run in runs] == ["run-newer", "run-older"]
    assert runs[0].status == "completed_with_warnings"


def test_get_run_raises_for_missing_run(tmp_path: Path) -> None:
    store = RunStore(settings=build_settings(tmp_path))

    with pytest.raises(RunNotFoundError):
        store.get_run("session-123", "missing")
