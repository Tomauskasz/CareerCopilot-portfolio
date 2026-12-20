from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from tests.support.service_fakes import (
    build_candidate_profile,
    build_claim_validation_artifact_review,
    build_job_description,
    build_match_result,
    build_parsed_cv,
    build_review,
    build_settings,
)

from ai_cv_assistant.orchestrators.tailored_cv_actions import generate_tailored_cv_for_snapshot
from ai_cv_assistant.schemas.cover_letter import ClaimValidationArtifactReview
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.tailored_cv import (
    TailoredCVDraftResult,
)
from ai_cv_assistant.schemas.workspace import (
    ReviewWorkspaceSnapshot,
    RunManifest,
    RunSummary,
    SessionSummary,
)
from ai_cv_assistant.services.tailored_cv_draft_service import TailoredCVDraftService
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.run_store import RunStore
from ai_cv_assistant.storage.session_store import SessionStore


class RecordingDraftGenerator:
    def __init__(self, result: TailoredCVDraftResult) -> None:
        self.result = result
        self.calls: list[dict[str, object]] = []

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[TailoredCVDraftResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> TailoredCVDraftResult:
        self.calls.append(
            {
                "input_text": input_text,
                "text_format": text_format,
                "instructions": instructions,
            }
        )
        return self.result


class RecordingGroundingReviewGenerator:
    def __init__(self, result: GroundingReviewResult) -> None:
        self.result = result

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[GroundingReviewResult],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> GroundingReviewResult:
        return self.result


class RecordingClaimReviewGenerator:
    def __init__(self, result: ClaimValidationArtifactReview) -> None:
        self.result = result

    def generate_structured(
        self,
        *,
        input_text: str,
        text_format: type[ClaimValidationArtifactReview],
        instructions: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> ClaimValidationArtifactReview:
        return self.result


def build_tailored_cv_result() -> TailoredCVDraftResult:
    return TailoredCVDraftResult.model_validate(
        {
            "overview": "Tailored to analytics roles.",
            "headline": "Data Analyst | Python | SQL",
            "sections": [
                {
                    "kind": "summary",
                    "title": "Summary",
                    "blocks": [
                        {
                            "kind": "paragraph",
                            "content": "Data analyst with Python and SQL experience delivering KPI dashboards.",
                        }
                    ],
                },
                {
                    "kind": "experience",
                    "title": "Experience",
                    "blocks": [
                        {
                            "kind": "bullets",
                            "bullets": ["Built weekly KPI dashboards for leadership."],
                        }
                    ],
                },
            ],
            "usage_notes": ["Use as a starting point for role-specific adjustments."],
            "source_language": "en",
        }
    )


def build_snapshot(session_id: str, run_id: str) -> ReviewWorkspaceSnapshot:
    started_at = datetime(2026, 4, 11, 15, 0, tzinfo=UTC)
    return ReviewWorkspaceSnapshot(
        session=SessionSummary(
            session_id=session_id,
            status="completed",
            created_at=started_at,
            updated_at=started_at,
            active_run_id=run_id,
        ),
        run=RunSummary(
            session_id=session_id,
            run_id=run_id,
            flow_key="full",
            status="completed",
            started_at=started_at,
            completed_at=started_at,
            warning_count=0,
            latest_result_metrics={"ats_score": 78, "fit_score": 74},
        ),
        manifest=RunManifest(
            session_id=session_id,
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
    )


def test_generate_tailored_cv_for_snapshot_persists_draft_reviews_and_manifest(
    tmp_path: Path,
) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    run_store = RunStore(settings=settings)
    session_store = SessionStore(settings=settings)
    session = session_store.create_session()
    run_id = "run-123"
    session_store.update_session(session.session_id, {"active_run_id": run_id})
    snapshot = build_snapshot(session.session_id, run_id)
    prompt_path = tmp_path / "tailored_cv.md"
    grounding_prompt_path = tmp_path / "tailored_cv_grounding_review.md"
    claim_prompt_path = tmp_path / "tailored_cv_claim_review.md"
    prompt_path.write_text("Tailored CV instructions.", encoding="utf-8")
    grounding_prompt_path.write_text("Grounding review instructions.", encoding="utf-8")
    claim_prompt_path.write_text("Claim review instructions.", encoding="utf-8")
    service = TailoredCVDraftService(
        draft_generator=RecordingDraftGenerator(build_tailored_cv_result()),
        grounding_review_generator=RecordingGroundingReviewGenerator(build_review()),
        claim_review_generator=RecordingClaimReviewGenerator(
            build_claim_validation_artifact_review(
                summary="No unsupported claims.",
                observed_text="Data analyst with Python and SQL experience delivering KPI dashboards.",
            )
        ),
        artifact_store=artifact_store,
        session_store=session_store,
        settings=settings,
        prompt_path=prompt_path,
        grounding_review_prompt_path=grounding_prompt_path,
        claim_review_prompt_path=claim_prompt_path,
    )

    package = generate_tailored_cv_for_snapshot(
        snapshot,
        service=cast(Any, service),
        settings=settings,
        artifact_store=artifact_store,
        run_store=run_store,
    )
    loaded_draft = artifact_store.load_json_artifact(
        snapshot.session.session_id,
        "tailored_cv_draft",
        model=TailoredCVDraftResult,
        run_id=run_id,
    )
    loaded_grounding_review = artifact_store.load_json_artifact(
        snapshot.session.session_id,
        "tailored_cv_grounding_review",
        model=GroundingReviewResult,
        run_id=run_id,
    )
    loaded_claim_review = artifact_store.load_json_artifact(
        snapshot.session.session_id,
        "tailored_cv_claim_review",
        model=ClaimValidationArtifactReview,
        run_id=run_id,
    )
    manifest = artifact_store.load_run_manifest(snapshot.session.session_id, run_id)
    stored_run = run_store.get_run(snapshot.session.session_id, run_id)

    assert package.draft_path is not None
    assert package.grounding_review_path is not None
    assert package.claim_review_path is not None
    assert loaded_draft.headline == "Data Analyst | Python | SQL"
    assert loaded_grounding_review.verdict == "pass"
    assert loaded_claim_review.summary == "No unsupported claims."
    assert {pointer.artifact_key for pointer in manifest.artifact_paths} == {
        "tailored_cv_draft",
        "tailored_cv_grounding_review",
        "tailored_cv_claim_review",
    }
    assert stored_run.status == "completed"
    assert stored_run.warning_count == 0
