"""Story bank contracts for reusable grounded examples."""

from typing import Literal

from pydantic import Field

from ai_cv_assistant.schemas.base import ContractModel

StoryUseCase = Literal[
    "behavioral_interview",
    "recruiter_screen",
    "cover_letter",
    "cv_summary",
]


class StoryEvidenceReference(ContractModel):
    """A source anchor that supports a story card."""

    excerpt: str = Field(min_length=1)
    source_type: str = Field(min_length=1)
    source_label: str | None = Field(default=None, min_length=1)


class StoryStar(ContractModel):
    """A concise STAR framing for a reusable story."""

    situation: str | None = Field(default=None, min_length=1)
    task: str | None = Field(default=None, min_length=1)
    action: str | None = Field(default=None, min_length=1)
    result: str | None = Field(default=None, min_length=1)


class StoryCard(ContractModel):
    """A grounded reusable story card."""

    title: str = Field(min_length=1)
    theme: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    star: StoryStar
    skills_supported: list[str] = Field(default_factory=list)
    requirements_supported: list[str] = Field(default_factory=list)
    best_use_cases: list[StoryUseCase] = Field(min_length=1)
    source_evidence: list[StoryEvidenceReference] = Field(min_length=1)
    confidence_note: str | None = Field(default=None, min_length=1)


class StoryBankResult(ContractModel):
    """Collection of grounded story cards for downstream reuse."""

    overview: str = Field(min_length=1)
    cards: list[StoryCard] = Field(min_length=1)


class StoryBankGenerationPackage(ContractModel):
    """Story-bank output together with non-fatal validation warnings."""

    story_bank: StoryBankResult
    warnings: list[str] = Field(default_factory=list)


__all__ = [
    "StoryBankGenerationPackage",
    "StoryBankResult",
    "StoryCard",
    "StoryEvidenceReference",
    "StoryStar",
    "StoryUseCase",
]
