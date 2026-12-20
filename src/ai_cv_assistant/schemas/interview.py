"""Interview preparation contracts."""

from typing import Annotated, Literal

from pydantic import Field

from ai_cv_assistant.schemas.base import ContractModel

InterviewQuestionCategory = Literal[
    "behavioral",
    "technical",
    "experience",
    "skill_gap",
    "general",
]
InterviewListItem = Annotated[str, Field(min_length=1)]


class StarHint(ContractModel):
    """Guidance for structuring a STAR-style answer."""

    topic: str = Field(min_length=1)
    situation: str | None = Field(default=None, min_length=1)
    task: str | None = Field(default=None, min_length=1)
    action: str | None = Field(default=None, min_length=1)
    result: str | None = Field(default=None, min_length=1)


class InterviewQuestion(ContractModel):
    """A likely interview question for the candidate."""

    question: str = Field(min_length=1)
    category: InterviewQuestionCategory = "general"
    rationale: str | None = Field(default=None, min_length=1)


class InterviewPrepResult(ContractModel):
    """Interview preparation output grounded in CV and role analysis."""

    questions: list[InterviewQuestion] = Field(min_length=1)
    weak_areas: list[InterviewListItem] = Field(min_length=1)
    star_hints: list[StarHint] = Field(min_length=3, max_length=3)
    prep_summary: str = Field(min_length=1)


__all__ = [
    "InterviewPrepResult",
    "InterviewQuestion",
    "InterviewQuestionCategory",
    "StarHint",
]
