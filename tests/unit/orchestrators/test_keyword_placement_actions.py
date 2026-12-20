from datetime import UTC, datetime
from pathlib import Path

from tests.support.service_fakes import (
    build_ats_audit_result,
    build_candidate_profile,
    build_match_result,
    build_parsed_cv,
)

from ai_cv_assistant.config import AppSettings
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


class FakeKeywordPlacementService:
    def plan_keyword_placement(self, **kwargs: object) -> KeywordPlacementPlanResult:
        return KeywordPlacementPlanResult.model_validate(
            {
                "overview": "Use evidence-first keyword placement.",
                "items": [
                    {
                        "keyword": "ETL",
                        "importance": "high",
                        "coverage_status": "missing_supportable",
                        "why_it_matters": "Role-relevant keyword.",
                        "recommended_sections": [{"section": "Experience"}],
                        "suggested_direction": "Anchor ETL wording to existing workflow evidence.",
                    }
                ],
            }
        )


def _build_snapshot() -> ReviewWorkspaceSnapshot:
    now = datetime.now(UTC)
    return ReviewWorkspaceSnapshot(
        session=SessionSummary(
            session_id="session-123",
            status="completed",
            created_at=now,
            updated_at=now,
            active_run_id="run-123",
        ),
        run=RunSummary(
            session_id="session-123",
            run_id="run-123",
            flow_key="full",
            status="completed",
            started_at=now,
            completed_at=now,
        ),
        manifest=RunManifest(
            session_id="session-123",
            run_id="run-123",
            flow_key="full",
            status="completed",
            started_at=now,
            completed_at=now,
        ),
        parsed_document=build_parsed_cv(),
        candidate_profile=build_candidate_profile(),
        ats_audit=build_ats_audit_result(),
        match_analysis=build_match_result(),
    )


def test_generate_keyword_placement_for_snapshot_persists_and_registers_artifact(
    tmp_path: Path,
) -> None:
    snapshot = _build_snapshot()
    settings = AppSettings.model_validate({"DATA_DIR": str(tmp_path / "data")})
    artifact_store = ArtifactStore(settings=settings)
    run_store = RunStore(settings=settings)
    manifest_path = artifact_store.save_run_manifest(snapshot.manifest)
    run_store.upsert_run(snapshot.manifest, manifest_path=str(manifest_path))

    result = generate_keyword_placement_for_snapshot(
        snapshot,
        service=FakeKeywordPlacementService(),
        settings=settings,
        artifact_store=artifact_store,
        run_store=run_store,
    )

    assert result.items[0].keyword == "ETL"
    manifest = artifact_store.load_run_manifest("session-123", "run-123")
    assert any(
        pointer.artifact_key == "keyword_placement_plan" for pointer in manifest.artifact_paths
    )
