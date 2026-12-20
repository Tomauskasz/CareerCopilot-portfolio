from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from tests.support.service_fakes import (
    build_candidate_profile,
    build_interview_prep_result,
    build_job_description,
    build_match_result,
    build_parsed_cv,
    build_settings,
)

from ai_cv_assistant.orchestrators.story_bank_actions import generate_story_bank_for_snapshot
from ai_cv_assistant.schemas.story_bank import StoryBankResult
from ai_cv_assistant.schemas.workspace import (
    ReviewWorkspaceSnapshot,
    RunManifest,
    RunSummary,
    SessionSummary,
)
from ai_cv_assistant.services.story_bank_service import StoryBankService
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.run_store import RunStore


class RecordingStoryBankGenerator:
    def __init__(self, result: StoryBankResult) -> None:
        self.result = result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[StoryBankResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> StoryBankResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
            }
        )
        return self.result


def build_story_bank_result() -> StoryBankResult:
    return StoryBankResult.model_validate(
        {
            "overview": "Stories focus on analytics execution and leadership reporting.",
            "cards": [
                {
                    "title": "Dashboard delivery for leadership",
                    "theme": "Analytics execution",
                    "summary": "Built recurring KPI reporting for leadership visibility.",
                    "star": {
                        "situation": "Leadership needed recurring KPI visibility.",
                        "task": "Reduce manual reporting overhead.",
                        "action": "Built weekly KPI dashboards for leadership.",
                    },
                    "skills_supported": ["SQL"],
                    "requirements_supported": ["Build dashboards in Python and SQL"],
                    "best_use_cases": ["behavioral_interview", "cv_summary"],
                    "source_evidence": [
                        {
                            "excerpt": "Built weekly KPI dashboards for leadership.",
                            "source_type": "experience",
                            "source_label": "Data Analyst at Example Corp",
                        }
                    ],
                    "confidence_note": "Strongly grounded in the parsed CV.",
                }
            ],
        }
    )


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
        match_analysis=build_match_result(),
        interview_prep=build_interview_prep_result(),
    )


def test_generate_story_bank_for_snapshot_persists_story_bank_and_manifest(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    run_store = RunStore(settings=settings)
    prompt_path = tmp_path / "story_bank.md"
    prompt_path.write_text("Story bank instructions.", encoding="utf-8")
    service = StoryBankService(
        story_bank_generator=RecordingStoryBankGenerator(build_story_bank_result()),
        settings=settings,
        prompt_path=prompt_path,
    )
    snapshot = build_snapshot("run-123")

    package = generate_story_bank_for_snapshot(
        snapshot,
        service=cast(Any, service),
        settings=settings,
        artifact_store=artifact_store,
        run_store=run_store,
    )
    loaded_result = artifact_store.load_json_artifact(
        snapshot.session.session_id,
        "story_bank",
        model=StoryBankResult,
        run_id=snapshot.run.run_id,
    )
    manifest = artifact_store.load_run_manifest(snapshot.session.session_id, snapshot.run.run_id)
    stored_run = run_store.get_run(snapshot.session.session_id, snapshot.run.run_id)

    assert package.story_bank == loaded_result
    assert loaded_result.cards[0].title == "Dashboard delivery for leadership"
    assert any(pointer.artifact_key == "story_bank" for pointer in manifest.artifact_paths)
    assert stored_run.status == "completed"
    assert stored_run.warning_count == 0
