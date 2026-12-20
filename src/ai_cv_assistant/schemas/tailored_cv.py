"""Tailored full-CV draft contracts."""

from typing import Literal

from pydantic import Field, model_validator

from ai_cv_assistant.schemas.base import ContractModel
from ai_cv_assistant.schemas.cover_letter import ClaimValidationArtifactReview
from ai_cv_assistant.schemas.grounding import GroundingReviewResult

TailoredCVBlockKind = Literal["paragraph", "bullets"]
TailoredCVSectionKind = Literal[
    "summary",
    "experience",
    "projects",
    "education",
    "skills",
    "certifications",
    "languages",
    "additional",
]


class TailoredCVBlock(ContractModel):
    """One ordered content block inside a tailored CV section."""

    kind: TailoredCVBlockKind
    heading: str | None = Field(default=None, min_length=1)
    content: str | None = Field(default=None, min_length=1)
    bullets: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_block_shape(self) -> "TailoredCVBlock":
        if self.kind == "paragraph":
            if self.content is None:
                raise ValueError("paragraph blocks must include content.")
            if self.bullets:
                raise ValueError("paragraph blocks must not include bullets.")
            return self

        if not self.bullets:
            raise ValueError("bullets blocks must include at least one bullet.")
        if self.content is not None:
            raise ValueError("bullets blocks must not include paragraph content.")
        return self


class TailoredCVSection(ContractModel):
    """An ordered section inside a tailored CV draft."""

    kind: TailoredCVSectionKind
    title: str = Field(min_length=1)
    blocks: list[TailoredCVBlock] = Field(min_length=1)


class TailoredCVDraftResult(ContractModel):
    """A grounded tailored CV draft generated on demand."""

    overview: str = Field(min_length=1)
    headline: str = Field(min_length=1)
    sections: list[TailoredCVSection] = Field(min_length=1)
    usage_notes: list[str] = Field(default_factory=list)
    source_language: str | None = Field(default=None, min_length=1)


class TailoredCVDraftPackage(ContractModel):
    """Persisted tailored CV draft together with local review artifacts."""

    draft: TailoredCVDraftResult
    grounding_review: GroundingReviewResult
    claim_review: ClaimValidationArtifactReview
    draft_path: str | None = Field(default=None, min_length=1)
    grounding_review_path: str | None = Field(default=None, min_length=1)
    claim_review_path: str | None = Field(default=None, min_length=1)


__all__ = [
    "TailoredCVBlock",
    "TailoredCVBlockKind",
    "TailoredCVDraftPackage",
    "TailoredCVDraftResult",
    "TailoredCVSection",
    "TailoredCVSectionKind",
]
