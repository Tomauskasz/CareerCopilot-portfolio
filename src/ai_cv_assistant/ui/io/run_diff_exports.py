"""Local export helpers for run-diff results."""

from __future__ import annotations

import json

from ai_cv_assistant.schemas.run_diff import AnalysisDiffResult


def build_run_diff_export_payload(diff: AnalysisDiffResult) -> str:
    """Serialize a run diff for download or local inspection."""

    return json.dumps(diff.model_dump(mode="json"), indent=2, ensure_ascii=True)


__all__ = ["build_run_diff_export_payload"]
