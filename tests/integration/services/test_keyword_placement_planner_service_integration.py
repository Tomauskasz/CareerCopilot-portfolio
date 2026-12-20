from datetime import UTC, datetime
from pathlib import Path

from tests.support.service_fakes import (
    build_ats_audit_result,
    build_candidate_profile,
    build_job_description,
    build_match_result,
    build_parsed_cv,
    build_settings,
)

from ai_cv_assistant.orchestrators.keyword_placement_actions import (
    generate_keyword_placement_for_snapshot,
)
from ai_cv_assistant.schemas.keyword_planner import KeywordPlacementPlanResult
from ai_cv_assistant.schemas.workspace import (
    ReviewWorkspaceSnapshot,
    RunManifest,
    RunSummary,
    SessionSummary,
)
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.run_store import RunStore


def build_snapshot(run_id: str) -> ReviewWorkspaceSnapshot:
    started_at = datetime(2026, 4, 11, 15, 0, tzinfo=UTC)
    return ReviewWorkspaceSnapshot(
        session=SessionSummary(
            session_id="session-123",
            status="completed",
            created_at=started_at,
            updated_at=started_at,
            active_run_id=run_id,
        ),
        run=RunSummary(
            session_id="session-123",
            run_id=run_id,
            flow_key="full",
            status="completed",
            started_at=started_at,
            completed_at=started_at,
            warning_count=0,
            latest_result_metrics={"ats_score": 78, "fit_score": 74},
        ),
        manifest=RunManifest(
            session_id="session-123",
            run_id=run_id,
            flow_key="full",
            status="completed",
            started_at=started_at,
            completed_at=started_at,
            warning_count=0,
            latest_result_metrics={"ats_score": 78, "fit_score": 74},
        ),
        parsed_document=build_parsed_cv(),
        job_description=build_job_description(),
        candidate_profile=build_candidate_profile(),
        ats_audit=build_ats_audit_result(),
        match_analysis=build_match_result(),
    )


def test_generate_keyword_placement_for_snapshot_persists_plan_and_manifest(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    run_store = RunStore(settings=settings)
    run_id = "run-123"
    snapshot = build_snapshot(run_id)

    result = generate_keyword_placement_for_snapshot(
        snapshot=snapshot,
        settings=settings,
        artifact_store=artifact_store,
        run_store=run_store,
    )

    loaded_result = artifact_store.load_json_artifact(
        snapshot.session.session_id,
        "keyword_placement_plan",
        model=KeywordPlacementPlanResult,
        run_id=run_id,
    )
    manifest = artifact_store.load_run_manifest(snapshot.session.session_id, run_id)
    stored_run = run_store.get_run(snapshot.session.session_id, run_id)

    assert result == loaded_result
    assert loaded_result.items
    assert any(
        pointer.artifact_key == "keyword_placement_plan" for pointer in manifest.artifact_paths
    )
    assert stored_run.status == "completed"
    assert stored_run.warning_count == 0
