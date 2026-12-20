from datetime import UTC, datetime

from tests.support.service_fakes import (
    build_ats_audit_result,
    build_claim_validation_result,
    build_cover_letter_result,
    build_cv_rewrite_result,
    build_interview_prep_result,
    build_match_result,
    build_review,
)

from ai_cv_assistant.orchestrators.run_diff_actions import diff_review_workspace_snapshots
from ai_cv_assistant.schemas.rewrite import CVRewriteResult
from ai_cv_assistant.schemas.workspace import (
    ReviewWorkspaceSnapshot,
    RunManifest,
    RunSummary,
    SessionSummary,
)


def build_snapshot(
    run_id: str,
    *,
    ats_score: int,
    missing_skills: list[str],
    cv_rewrite: CVRewriteResult | None,
) -> ReviewWorkspaceSnapshot:
    started_at = datetime(2026, 4, 11, 15, 0, tzinfo=UTC)
    ats_audit = build_ats_audit_result().model_copy(update={"overall_ats_score": ats_score})
    match_analysis = build_match_result().model_copy(update={"missing_skills": missing_skills})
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
            latest_result_metrics={"ats_score": ats_score, "fit_score": 74},
        ),
        manifest=RunManifest(
            session_id="session-123",
            run_id=run_id,
            flow_key="full",
            status="completed",
            started_at=started_at,
            completed_at=started_at,
            warning_count=0,
            latest_result_metrics={"ats_score": ats_score, "fit_score": 74},
        ),
        ats_audit=ats_audit,
        match_analysis=match_analysis,
        cv_rewrite=cv_rewrite,
        cover_letter=build_cover_letter_result(),
        claim_validation=build_claim_validation_result(),
        cv_rewrite_grounding_review=build_review(),
        cover_letter_grounding_review=build_review(),
        interview_prep=build_interview_prep_result(),
    )


def test_diff_review_workspace_snapshots_reports_material_changes() -> None:
    base_snapshot = build_snapshot(
        "run-1",
        ats_score=78,
        missing_skills=["ETL"],
        cv_rewrite=build_cv_rewrite_result(),
    )
    compare_snapshot = build_snapshot(
        "run-2",
        ats_score=84,
        missing_skills=["ETL", "Experiment design"],
        cv_rewrite=None,
    )

    diff = diff_review_workspace_snapshots(base_snapshot, compare_snapshot)

    ats_delta = next(delta for delta in diff.metric_deltas if delta.label == "ats score")
    cv_rewrite_delta = next(
        delta for delta in diff.artifact_deltas if delta.artifact_key == "cv_rewrite"
    )

    assert diff.base_run_id == "run-1"
    assert diff.compare_run_id == "run-2"
    assert ats_delta.direction == "improved"
    assert ats_delta.delta == 6
    assert cv_rewrite_delta.change_level == "material"
    assert diff.material_change is True
