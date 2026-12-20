"""Run-diff contracts for comparing persisted analysis runs."""

from typing import Literal

from pydantic import Field

from ai_cv_assistant.schemas.base import ContractModel

DiffDirection = Literal["improved", "regressed", "unchanged"]
DiffMagnitude = Literal["none", "cosmetic", "moderate", "material"]


class MetricDelta(ContractModel):
    """A deterministic metric comparison between two runs."""

    label: str = Field(min_length=1)
    base_value: float | None = None
    compare_value: float | None = None
    delta: float | None = None
    direction: DiffDirection


class ListDelta(ContractModel):
    """An added and removed list comparison."""

    label: str = Field(min_length=1)
    added: list[str] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)


class FindingDelta(ContractModel):
    """A Trust Check-oriented delta for warning findings."""

    label: str = Field(min_length=1)
    added: list[str] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)


class ArtifactDiffSummary(ContractModel):
    """A structured summary of changes for one authored artifact."""

    artifact_key: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    added_sections: list[str] = Field(default_factory=list)
    removed_sections: list[str] = Field(default_factory=list)
    changed_sections: list[str] = Field(default_factory=list)
    change_level: DiffMagnitude = "none"


class AnalysisDiffResult(ContractModel):
    """Structured explanation of what changed between two runs."""

    base_run_id: str = Field(min_length=1)
    compare_run_id: str = Field(min_length=1)
    metric_deltas: list[MetricDelta] = Field(default_factory=list)
    list_deltas: list[ListDelta] = Field(default_factory=list)
    artifact_deltas: list[ArtifactDiffSummary] = Field(default_factory=list)
    trust_check_deltas: list[FindingDelta] = Field(default_factory=list)
    summary: str = Field(min_length=1)
    material_change: bool


__all__ = [
    "AnalysisDiffResult",
    "ArtifactDiffSummary",
    "DiffDirection",
    "DiffMagnitude",
    "FindingDelta",
    "ListDelta",
    "MetricDelta",
]
