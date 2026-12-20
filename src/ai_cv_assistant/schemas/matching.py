"""Match analysis result contracts."""

from typing import Literal

from pydantic import Field

from ai_cv_assistant.schemas.base import ContractModel, ScoreValue

RequirementImportance = Literal["required", "preferred", "optional"]


class RequirementItem(ContractModel):
    """A single job requirement extracted from a job description."""

    requirement: str
    category: str | None = None
    importance: RequirementImportance = "required"


class RequirementMatch(ContractModel):
    """Assessment of how the candidate matches one requirement."""

    requirement: RequirementItem
    match_score: ScoreValue
    matched: bool
    evidence: list[str] = Field(default_factory=list)
    explanation: str | None = None


class MatchAnalysisResult(ContractModel):
    """Hybrid semantic and LLM-assisted fit analysis result."""

    overall_match_score: ScoreValue
    matched_requirements: list[RequirementMatch] = Field(default_factory=list)
    partial_matches: list[RequirementMatch] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    strongest_cv_evidence: list[str] = Field(default_factory=list)
    key_fit_points: list[str] = Field(default_factory=list)
    fit_summary: str = Field(min_length=1)


__all__ = [
    "MatchAnalysisResult",
    "RequirementImportance",
    "RequirementItem",
    "RequirementMatch",
]
