"""Convenience helpers for run-diff generation from workspace snapshots."""

from ai_cv_assistant.schemas.run_diff import AnalysisDiffResult
from ai_cv_assistant.schemas.workspace import ReviewWorkspaceSnapshot
from ai_cv_assistant.services.run_diff_service import RunDiffService


def diff_review_workspace_snapshots(
    base_snapshot: ReviewWorkspaceSnapshot,
    compare_snapshot: ReviewWorkspaceSnapshot,
    *,
    service: RunDiffService | None = None,
) -> AnalysisDiffResult:
    """Generate a structured diff between two loaded workspace snapshots."""

    return (service or RunDiffService()).diff_runs(base_snapshot, compare_snapshot)


__all__ = ["diff_review_workspace_snapshots"]
