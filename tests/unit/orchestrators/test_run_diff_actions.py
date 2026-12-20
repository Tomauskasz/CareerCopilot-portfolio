from tests.support.service_fakes import build_ats_audit_result, build_match_result
from tests.unit.services.test_run_diff_service import build_snapshot

from ai_cv_assistant.orchestrators.run_diff_actions import diff_review_workspace_snapshots
from ai_cv_assistant.schemas.run_diff import AnalysisDiffResult


def test_diff_review_workspace_snapshots_returns_structured_diff() -> None:
    diff = diff_review_workspace_snapshots(
        build_snapshot(
            run_id="run-1", ats_audit=build_ats_audit_result(), match_analysis=build_match_result()
        ),
        build_snapshot(
            run_id="run-2", ats_audit=build_ats_audit_result(), match_analysis=build_match_result()
        ),
    )

    assert isinstance(diff, AnalysisDiffResult)
    assert diff.base_run_id == "run-1"
    assert diff.compare_run_id == "run-2"
