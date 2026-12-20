import pytest
from pydantic import ValidationError

from ai_cv_assistant.schemas.run_diff import AnalysisDiffResult, ArtifactDiffSummary


def test_analysis_diff_requires_summary() -> None:
    with pytest.raises(ValidationError):
        AnalysisDiffResult.model_validate(
            {
                "base_run_id": "run-1",
                "compare_run_id": "run-2",
                "material_change": False,
            }
        )


def test_artifact_diff_requires_artifact_key() -> None:
    with pytest.raises(ValidationError):
        ArtifactDiffSummary.model_validate({"summary": "No change."})
