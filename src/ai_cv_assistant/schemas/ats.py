"""ATS audit result contracts."""

from typing import Literal

from pydantic import Field

from ai_cv_assistant.schemas.base import ContractModel, ScoreValue

SeverityLevel = Literal["low", "medium", "high"]


class ATSIssue(ContractModel):
    """A single ATS-related issue detected in the CV."""

    title: str = Field(min_length=1)
    severity: SeverityLevel
    explanation: str = Field(min_length=1)


class RewriteTarget(ContractModel):
    """A section-specific rewrite recommendation from the ATS audit."""

    section: str = Field(min_length=1)
    current_problem: str = Field(min_length=1)
    suggested_fix: str = Field(min_length=1)


class ATSAuditResult(ContractModel):
    """Rubric-based estimate of ATS-friendliness for a CV."""

    section_clarity_score: ScoreValue
    keyword_coverage_score: ScoreValue
    parseability_score: ScoreValue
    experience_specificity_score: ScoreValue
    format_risk_score: ScoreValue
    overall_ats_score: ScoreValue
    strengths: list[str] = Field(default_factory=list)
    issues: list[ATSIssue] = Field(default_factory=list)
    missing_keywords: list[str] = Field(default_factory=list)
    rewrite_targets: list[RewriteTarget] = Field(default_factory=list)
    summary: str = Field(min_length=1)


__all__ = ["ATSAuditResult", "ATSIssue", "RewriteTarget", "SeverityLevel"]
