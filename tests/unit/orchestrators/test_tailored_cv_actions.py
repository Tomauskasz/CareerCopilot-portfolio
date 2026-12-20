from datetime import UTC, datetime

import pytest
from tests.support.service_fakes import (
    build_candidate_profile,
    build_job_description,
    build_match_result,
    build_parsed_cv,
)

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators.errors import OrchestratorInputError
from ai_cv_assistant.orchestrators.tailored_cv_actions import generate_tailored_cv_for_snapshot
from ai_cv_assistant.schemas.cover_letter import ClaimValidationArtifactReview
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.tailored_cv import TailoredCVDraftPackage, TailoredCVDraftResult
from ai_cv_assistant.schemas.workspace import (
    ReviewWorkspaceSnapshot,
    RunManifest,
    RunSummary,
    SessionSummary,
)
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.run_store import RunStore


class FakeTailoredCVDraftService:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def generate_tailored_cv_draft(
        self,
        candidate_profile: object,
        parsed_document: object,
        match_result: object,
        session_id: str,
        *,
        job_description: object | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> TailoredCVDraftPackage:
        self.calls.append(
            {
                "candidate_profile": candidate_profile,
                "parsed_document": parsed_document,
                "match_result": match_result,
                "session_id": session_id,
                "job_description": job_description,
                "revision_feedback": revision_feedback,
                "run_id": run_id,
            }
        )
        return TailoredCVDraftPackage(
            draft=TailoredCVDraftResult.model_validate(
                {
                    "overview": "Tailored draft.",
                    "headline": "Data Analyst",
                    "sections": [
                        {
                            "kind": "summary",
                            "title": "Summary",
                            "blocks": [{"kind": "paragraph", "content": "Grounded summary."}],
                        }
                    ],
                }
            ),
            grounding_review=GroundingReviewResult(verdict="pass", summary="Grounded."),
            claim_review=ClaimValidationArtifactReview(summary="No unsupported claims."),
            draft_path="data/artifacts/session-123/run-123/tailored_cv_draft.json",
            grounding_review_path=(
                "data/artifacts/session-123/run-123/tailored_cv_grounding_review.json"
            ),
            claim_review_path="data/artifacts/session-123/run-123/tailored_cv_claim_review.json",
        )


def build_snapshot(*, include_match: bool = True) -> ReviewWorkspaceSnapshot:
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
        candidate_profile=build_candidate_profile(),
        parsed_document=build_parsed_cv(),
        job_description=build_job_description(),
        match_analysis=build_match_result() if include_match else None,
    )


def test_generate_tailored_cv_for_snapshot_uses_loaded_run_context() -> None:
    snapshot = build_snapshot()
    service = FakeTailoredCVDraftService()

    package = generate_tailored_cv_for_snapshot(
        snapshot,
        service=service,
        revision_feedback="Make the summary tighter.",
    )

    assert package.draft.headline == "Data Analyst"
    assert service.calls[0]["session_id"] == "session-123"
    assert service.calls[0]["run_id"] == "run-123"
    assert service.calls[0]["revision_feedback"] == "Make the summary tighter."


def test_generate_tailored_cv_for_snapshot_registers_manifest_artifacts(tmp_path) -> None:
    snapshot = build_snapshot()
    service = FakeTailoredCVDraftService()
    settings = AppSettings.model_validate({"DATA_DIR": str(tmp_path / "data")})
    artifact_store = ArtifactStore(settings=settings)
    run_store = RunStore(settings=settings)
    manifest_path = artifact_store.save_run_manifest(snapshot.manifest)
    run_store.upsert_run(snapshot.manifest, manifest_path=str(manifest_path))

    generate_tailored_cv_for_snapshot(
        snapshot,
        service=service,
        settings=settings,
        artifact_store=artifact_store,
        run_store=run_store,
    )

    manifest = artifact_store.load_run_manifest("session-123", "run-123")

    assert {pointer.artifact_key for pointer in manifest.artifact_paths} >= {
        "tailored_cv_draft",
        "tailored_cv_grounding_review",
        "tailored_cv_claim_review",
    }


def test_generate_tailored_cv_for_snapshot_requires_match_analysis() -> None:
    with pytest.raises(OrchestratorInputError, match="requires match analysis"):
        generate_tailored_cv_for_snapshot(
            build_snapshot(include_match=False), service=FakeTailoredCVDraftService()
        )
