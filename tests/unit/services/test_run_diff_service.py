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

from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationFinding,
    ClaimValidationResult,
    CoverLetterResult,
)
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.interview import InterviewPrepResult
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.schemas.rewrite import CVRewriteResult
from ai_cv_assistant.schemas.workspace import (
    ReviewWorkspaceSnapshot,
    RunManifest,
    RunSummary,
    SessionSummary,
    WorkspaceMetricValue,
)
from ai_cv_assistant.services.run_diff_service import RunDiffService


def build_snapshot(
    *,
    run_id: str,
    ats_score: int = 78,
    fit_score: int = 74,
    unsupported_claim_count: int = 0,
    warning_count: int = 0,
    ats_audit: ATSAuditResult | None = None,
    match_analysis: MatchAnalysisResult | None = None,
    cv_rewrite: CVRewriteResult | None = None,
    cover_letter: CoverLetterResult | None = None,
    claim_validation: ClaimValidationResult | None = None,
    interview_prep: InterviewPrepResult | None = None,
    cv_rewrite_grounding_review: GroundingReviewResult | None = None,
    cover_letter_grounding_review: GroundingReviewResult | None = None,
) -> ReviewWorkspaceSnapshot:
    started_at = datetime(2026, 4, 11, 10, 0, tzinfo=UTC)
    metrics: dict[str, WorkspaceMetricValue] = {
        "ats_score": ats_score,
        "fit_score": fit_score,
        "unsupported_claim_count": unsupported_claim_count,
    }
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
            warning_count=warning_count,
            latest_result_metrics=metrics,
        ),
        manifest=RunManifest(
            session_id="session-123",
            run_id=run_id,
            flow_key="full",
            status="completed",
            started_at=started_at,
            completed_at=started_at,
            warning_count=warning_count,
            latest_result_metrics=metrics,
        ),
        ats_audit=ats_audit,
        match_analysis=match_analysis,
        cv_rewrite=cv_rewrite,
        cover_letter=cover_letter,
        claim_validation=claim_validation,
        interview_prep=interview_prep,
        cv_rewrite_grounding_review=cv_rewrite_grounding_review,
        cover_letter_grounding_review=cover_letter_grounding_review,
    )


def test_diff_runs_reports_metric_and_list_changes() -> None:
    service = RunDiffService()
    base_snapshot = build_snapshot(
        run_id="run-1",
        ats_score=78,
        fit_score=74,
        ats_audit=build_ats_audit_result(),
        match_analysis=build_match_result(),
    )
    compare_ats = build_ats_audit_result().model_copy(update={"overall_ats_score": 84})
    compare_match = build_match_result().model_copy(
        update={"missing_skills": ["ETL", "Experiment design"]}
    )
    compare_snapshot = build_snapshot(
        run_id="run-2",
        ats_score=84,
        fit_score=74,
        ats_audit=compare_ats,
        match_analysis=compare_match,
    )

    diff = service.diff_runs(base_snapshot, compare_snapshot)

    ats_delta = next(delta for delta in diff.metric_deltas if delta.label == "ats score")
    assert ats_delta.direction == "improved"
    assert ats_delta.delta == 6
    missing_skills = next(
        delta for delta in diff.list_deltas if delta.label == "Match missing skills"
    )
    assert missing_skills.added == ["ETL"]
    assert diff.material_change is True


def test_diff_runs_reports_missing_and_added_artifacts() -> None:
    service = RunDiffService()
    base_snapshot = build_snapshot(run_id="run-1", cv_rewrite=build_cv_rewrite_result())
    compare_snapshot = build_snapshot(run_id="run-2", cover_letter=build_cover_letter_result())

    diff = service.diff_runs(base_snapshot, compare_snapshot)

    cv_rewrite_delta = next(
        delta for delta in diff.artifact_deltas if delta.artifact_key == "cv_rewrite"
    )
    cover_letter_delta = next(
        delta for delta in diff.artifact_deltas if delta.artifact_key == "cover_letter"
    )
    assert cv_rewrite_delta.change_level == "material"
    assert "missing from the comparison run" in cv_rewrite_delta.summary
    assert cover_letter_delta.change_level == "material"
    assert "added in the comparison run" in cover_letter_delta.summary


def test_diff_runs_reports_unchanged_output_explicitly() -> None:
    service = RunDiffService()
    claim_validation = build_claim_validation_result()
    snapshot = build_snapshot(
        run_id="run-1",
        ats_audit=build_ats_audit_result(),
        match_analysis=build_match_result(),
        cv_rewrite=build_cv_rewrite_result(),
        cover_letter=build_cover_letter_result(),
        claim_validation=claim_validation,
        interview_prep=build_interview_prep_result(),
        cv_rewrite_grounding_review=build_review(),
        cover_letter_grounding_review=build_review(),
    )
    compare_snapshot = snapshot.model_copy(
        update={
            "run": snapshot.run.model_copy(update={"run_id": "run-2"}),
            "manifest": snapshot.manifest.model_copy(update={"run_id": "run-2"}),
        }
    )

    diff = service.diff_runs(snapshot, compare_snapshot)

    assert diff.material_change is False
    assert "No material output change detected" in diff.summary
    assert all(delta.direction == "unchanged" for delta in diff.metric_deltas)
    assert all(delta.change_level == "none" for delta in diff.artifact_deltas)


def test_diff_runs_reports_trust_check_deltas() -> None:
    service = RunDiffService()
    base_claim_validation = build_claim_validation_result()
    assert base_claim_validation.cv_rewrite_review is not None
    compare_claim_validation = base_claim_validation.model_copy(
        update={
            "cv_rewrite_review": base_claim_validation.cv_rewrite_review.model_copy(
                update={
                    "unsupported_findings": [
                        ClaimValidationFinding(
                            location="sections[1].items[0].rewrite",
                            observed_text="Led ETL platform ownership",
                            reason="The claim is stronger than the parsed CV evidence.",
                        )
                    ]
                }
            )
        }
    )
    base_snapshot = build_snapshot(
        run_id="run-1",
        claim_validation=base_claim_validation,
        cv_rewrite_grounding_review=build_review(),
    )
    compare_snapshot = build_snapshot(
        run_id="run-2",
        claim_validation=compare_claim_validation,
        cv_rewrite_grounding_review=build_review(
            verdict="warn",
            summary="The rewrite still contains one unsupported claim.",
            offending_text="Led ETL platform ownership",
            category="unsupported_claim",
        ),
    )

    diff = service.diff_runs(base_snapshot, compare_snapshot)

    grounding_delta = next(
        delta for delta in diff.trust_check_deltas if delta.label == "CV rewrite grounding"
    )
    claim_delta = next(
        delta for delta in diff.trust_check_deltas if delta.label == "CV rewrite unsupported claims"
    )
    assert grounding_delta.added == [
        "sections[0].items[0].rewrite.rewritten_text: Led ETL platform ownership (unsupported_claim)"
    ]
    assert claim_delta.added == ["sections[1].items[0].rewrite: Led ETL platform ownership"]
    assert diff.material_change is True
