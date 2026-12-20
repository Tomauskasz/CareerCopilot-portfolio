"""Grounding review contracts for generated artifacts."""

from typing import Literal

from pydantic import Field, model_validator

from ai_cv_assistant.schemas.base import ContractModel

GroundingVerdict = Literal["pass", "revise", "warn", "fail"]
GroundingSeverity = Literal["low", "medium", "high"]
GroundingIssueCategory = Literal[
    "interest_only",
    "jd_only_workflow",
    "tool_depth_inflation",
    "scope_inflation",
    "seniority_inflation",
    "date_not_role_grounded",
    "unsupported_complexity",
    "unsupported_numeric_claim",
    "unsupported_claim",
]


class GroundingIssue(ContractModel):
    """A single grounding problem detected in generated content."""

    field: str = Field(min_length=1)
    offending_text: str = Field(min_length=1)
    category: GroundingIssueCategory
    severity: GroundingSeverity
    reason: str = Field(min_length=1)
    revision_guidance: str | None = Field(default=None, min_length=1)
    evidence_reference: str | None = Field(default=None, min_length=1)


class GroundingReviewResult(ContractModel):
    """Structured review result for a generated artifact."""

    verdict: GroundingVerdict
    summary: str = Field(min_length=1)
    issues: list[GroundingIssue] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_issue_requirements(self) -> "GroundingReviewResult":
        if self.verdict == "pass" and self.issues:
            raise ValueError("Grounding pass results must not include issues.")
        if self.verdict != "pass" and not self.issues:
            raise ValueError("Non-pass grounding results must include at least one issue.")
        return self


__all__ = [
    "GroundingIssue",
    "GroundingIssueCategory",
    "GroundingReviewResult",
    "GroundingSeverity",
    "GroundingVerdict",
]
