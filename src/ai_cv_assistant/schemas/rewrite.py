"""CV rewrite result contracts."""

import re
from typing import Literal

from pydantic import Field, model_validator

from ai_cv_assistant.schemas.base import ContractModel

RewritePlanItemKind = Literal["rewrite", "advisory", "conditional"]


class RewriteExample(ContractModel):
    """A concrete before-and-after rewrite example."""

    section: str = Field(min_length=1)
    current_text: str = Field(min_length=1)
    rewritten_text: str = Field(min_length=1)
    rationale: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def validate_non_noop_rewrite(self) -> "RewriteExample":
        current_normalized = re.sub(r"\W+", "", self.current_text).lower()
        rewritten_normalized = re.sub(r"\W+", "", self.rewritten_text).lower()
        if current_normalized == rewritten_normalized:
            raise ValueError("Rewrite examples must meaningfully change the original text.")
        return self


class RewritePlanItem(ContractModel):
    """A dynamic rewrite-plan entry."""

    kind: RewritePlanItemKind
    title: str | None = Field(default=None, min_length=1)
    rewrite: RewriteExample | None = None
    guidance: str | None = Field(default=None, min_length=1)
    priority: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def validate_item_shape(self) -> "RewritePlanItem":
        if self.kind == "rewrite":
            if self.rewrite is None:
                raise ValueError("rewrite items must include a rewrite example.")
            if self.guidance is not None:
                self.guidance = None
            return self

        if self.guidance is None:
            raise ValueError("advisory and conditional items must include guidance text.")
        if self.rewrite is not None:
            raise ValueError("advisory and conditional items must not include rewrite examples.")
        return self


class RewritePlanSection(ContractModel):
    """A dynamic section inside the rewrite plan."""

    title: str = Field(min_length=1)
    purpose: str | None = Field(default=None, min_length=1)
    items: list[RewritePlanItem] = Field(min_length=1)


class CVRewriteResult(ContractModel):
    """Dynamic CV rewrite plan grounded in prior analysis."""

    overview: str = Field(min_length=1)
    sections: list[RewritePlanSection] = Field(min_length=1)


__all__ = [
    "CVRewriteResult",
    "RewriteExample",
    "RewritePlanItem",
    "RewritePlanItemKind",
    "RewritePlanSection",
]
