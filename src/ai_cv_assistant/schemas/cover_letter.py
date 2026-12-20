"""Cover letter generation and claim validation contracts."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated, Literal, cast

from pydantic import Field, model_validator

from ai_cv_assistant.schemas.base import ContractModel

CoverLetterTone = Literal["formal", "concise", "tech_focused"]
CoverLetterListItem = Annotated[str, Field(min_length=1)]

COVER_LETTER_TONES: tuple[CoverLetterTone, ...] = cast(
    tuple[CoverLetterTone, ...], ("formal", "concise", "tech_focused")
)


class CoverLetterVariant(ContractModel):
    """A single cover letter variant for a requested tone."""

    tone: CoverLetterTone
    content: str = Field(min_length=1)


class ClaimValidationFinding(ContractModel):
    """A concrete observed claim or concern anchored to generated text."""

    location: str = Field(min_length=1)
    observed_text: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    safer_rewrite: str | None = Field(default=None, min_length=1)


class ClaimValidationArtifactReview(ContractModel):
    """Validation findings for one generated artifact."""

    summary: str = Field(min_length=1)
    supported_findings: list[ClaimValidationFinding] = Field(default_factory=list)
    unsupported_findings: list[ClaimValidationFinding] = Field(default_factory=list)
    advisory_notes: list[CoverLetterListItem] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_unique_findings(self) -> ClaimValidationArtifactReview:
        supported_keys = {(item.location, item.observed_text) for item in self.supported_findings}
        if len(supported_keys) != len(self.supported_findings):
            raise ValueError("supported_findings must not contain duplicate location/text pairs.")
        unsupported_keys = {
            (item.location, item.observed_text) for item in self.unsupported_findings
        }
        if len(unsupported_keys) != len(self.unsupported_findings):
            raise ValueError("unsupported_findings must not contain duplicate location/text pairs.")
        if supported_keys & unsupported_keys:
            raise ValueError(
                "supported_findings and unsupported_findings must not overlap on location/text."
            )
        return self


class ClaimValidationResult(ContractModel):
    """Validation output for generated text against candidate facts."""

    cover_letter_review: ClaimValidationArtifactReview | None = None
    cv_rewrite_review: ClaimValidationArtifactReview | None = None
    interview_prep_review: ClaimValidationArtifactReview | None = None
    validation_summary: str = Field(min_length=1)

    @property
    def supported_findings(self) -> list[ClaimValidationFinding]:
        return [
            finding for _, review in self.iter_reviews() for finding in review.supported_findings
        ]

    @property
    def unsupported_findings(self) -> list[ClaimValidationFinding]:
        return [
            finding for _, review in self.iter_reviews() for finding in review.unsupported_findings
        ]

    @property
    def supported_claims(self) -> list[str]:
        return [
            self._format_finding(label, finding)
            for label, review in self.iter_reviews()
            for finding in review.supported_findings
        ]

    @property
    def unsupported_claims(self) -> list[str]:
        return [
            self._format_finding(label, finding)
            for label, review in self.iter_reviews()
            for finding in review.unsupported_findings
        ]

    @property
    def safer_rewrite(self) -> str | None:
        safer_rewrites = [
            finding.safer_rewrite
            for finding in self.unsupported_findings
            if finding.safer_rewrite is not None
        ]
        if not safer_rewrites:
            return None
        unique_rewrites = list(dict.fromkeys(safer_rewrites))
        return "\n".join(unique_rewrites)

    def iter_reviews(self) -> Iterator[tuple[str, ClaimValidationArtifactReview]]:
        if self.cover_letter_review is not None:
            yield "Cover letter", self.cover_letter_review
        if self.cv_rewrite_review is not None:
            yield "CV rewrite", self.cv_rewrite_review
        if self.interview_prep_review is not None:
            yield "Interview prep", self.interview_prep_review

    @classmethod
    def _format_finding(cls, label: str, finding: ClaimValidationFinding) -> str:
        return f"{label} ({finding.location}): {finding.observed_text}"

    @model_validator(mode="after")
    def validate_claim_classification_present(self) -> ClaimValidationResult:
        if (
            self.cover_letter_review is None
            and self.cv_rewrite_review is None
            and self.interview_prep_review is None
        ):
            raise ValueError("Claim validation results must include at least one artifact review.")
        return self


class CoverLetterResult(ContractModel):
    """Collection of cover letter variants."""

    letters: list[CoverLetterVariant] = Field(min_length=1, max_length=3)

    @model_validator(mode="after")
    def validate_unique_variant_tones(self) -> CoverLetterResult:
        tones = [letter.tone for letter in self.letters]
        if len(set(tones)) != len(tones):
            raise ValueError("Cover letter variants must use distinct tones.")
        return self


__all__ = [
    "ClaimValidationArtifactReview",
    "ClaimValidationFinding",
    "ClaimValidationResult",
    "CoverLetterResult",
    "CoverLetterTone",
    "CoverLetterVariant",
    "COVER_LETTER_TONES",
]
