"""Shared schema primitives for typed service contracts."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

ScoreValue = Annotated[int, Field(ge=0, le=100)]


class ContractModel(BaseModel):
    """Base model for public application contracts."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )


__all__ = ["ContractModel", "ScoreValue"]
