"""Keyword placement planning contracts."""

from typing import Literal

from pydantic import Field, model_validator

from ai_cv_assistant.schemas.base import ContractModel

KeywordCoverageStatus = Literal[
    "covered",
    "weak",
    "missing_supportable",
    "unsupported_to_add",
]
KeywordImportance = Literal["high", "medium", "low"]


class KeywordPlacementTarget(ContractModel):
    """A recommended CV section for addressing a keyword."""

    section: str = Field(min_length=1)
    reason: str | None = Field(default=None, min_length=1)


class KeywordPlacementItem(ContractModel):
    """Placement guidance for one role-relevant keyword."""

    keyword: str = Field(min_length=1)
    importance: KeywordImportance = "medium"
    coverage_status: KeywordCoverageStatus
    why_it_matters: str = Field(min_length=1)
    recommended_sections: list[KeywordPlacementTarget] = Field(min_length=1)
    grounded_evidence: list[str] = Field(default_factory=list)
    suggested_direction: str = Field(min_length=1)
    caution_note: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def validate_advisory_shape(self) -> "KeywordPlacementItem":
        if self.coverage_status == "unsupported_to_add" and self.caution_note is None:
            raise ValueError("unsupported_to_add items must include a caution note.")

        section_names = [target.section.casefold() for target in self.recommended_sections]
        if len(set(section_names)) != len(section_names):
            raise ValueError("recommended_sections must not contain duplicate section names.")
        return self


class KeywordPlacementPlanResult(ContractModel):
    """Section-aware keyword placement guidance derived from review outputs."""

    overview: str = Field(min_length=1)
    items: list[KeywordPlacementItem] = Field(min_length=1)


__all__ = [
    "KeywordCoverageStatus",
    "KeywordImportance",
    "KeywordPlacementItem",
    "KeywordPlacementPlanResult",
    "KeywordPlacementTarget",
]
