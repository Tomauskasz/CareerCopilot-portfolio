from datetime import UTC, datetime
from pathlib import Path

from tests.support.service_fakes import (
    build_candidate_profile,
    build_match_result,
    build_parsed_cv,
)

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators.story_bank_actions import generate_story_bank_for_snapshot
from ai_cv_assistant.schemas.story_bank import StoryBankGenerationPackage, StoryBankResult
from ai_cv_assistant.schemas.workspace import (
    ReviewWorkspaceSnapshot,
    RunManifest,
    RunSummary,
    SessionSummary,
)
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.run_store import RunStore


class FakeStoryBankService:
    def generate_story_bank(self, *args: object, **kwargs: object) -> StoryBankGenerationPackage:
        return StoryBankGenerationPackage.model_validate(
            {
                "story_bank": StoryBankResult.model_validate(
                    {
                        "overview": "Strongest stories center on analytics delivery.",
                        "cards": [
                            {
                                "title": "Dashboard delivery",
                                "theme": "Analytics execution",
                                "summary": "Built KPI dashboards for leadership.",
                                "star": {"action": "Built weekly KPI dashboards for leadership."},
                                "best_use_cases": ["behavioral_interview"],
                                "source_evidence": [
                                    {
                                        "excerpt": "Built weekly KPI dashboards for leadership.",
                                        "source_type": "experience",
                                        "source_label": "Data Analyst at Example Corp",
                                    }
                                ],
                            }
                        ],
                    }
                ),
                "warnings": [
                    "Story evidence excerpt is not grounded in the supplied source context: 'Built weekly KPI dashboards for leadership.'"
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
        match_analysis=build_match_result(),
    )


def test_generate_story_bank_for_snapshot_persists_and_registers_artifact(tmp_path: Path) -> None:
    snapshot = _build_snapshot()
    settings = AppSettings.model_validate({"DATA_DIR": str(tmp_path / "data")})
    artifact_store = ArtifactStore(settings=settings)
    run_store = RunStore(settings=settings)
    manifest_path = artifact_store.save_run_manifest(snapshot.manifest)
    run_store.upsert_run(snapshot.manifest, manifest_path=str(manifest_path))

    package = generate_story_bank_for_snapshot(
        snapshot,
        service=FakeStoryBankService(),
        settings=settings,
        artifact_store=artifact_store,
        run_store=run_store,
    )

    assert package.story_bank.cards[0].title == "Dashboard delivery"
    assert package.warnings
    manifest = artifact_store.load_run_manifest("session-123", "run-123")
    assert any(pointer.artifact_key == "story_bank" for pointer in manifest.artifact_paths)
    assert manifest.status == "completed_with_warnings"
