"""Typed models for human-facing export documents."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from pydantic import Field, model_validator

from ai_cv_assistant.schemas.base import ContractModel


class ExportFormat(StrEnum):
    """Supported human-facing export formats."""

    TXT = "txt"
    MARKDOWN = "markdown"
    DOCX = "docx"
    PDF = "pdf"
    JSON = "json"


class ExportBlock(ContractModel):
    """One ordered content block inside an export section."""

    heading: str | None = Field(default=None, min_length=1)
    body: str | None = Field(default=None, min_length=1)
    bullets: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_content_present(self) -> ExportBlock:
        if self.body is None and not self.bullets:
            raise ValueError("Export blocks must include body text or bullets.")
        return self


class ExportSection(ContractModel):
    """A titled group of ordered export blocks."""

    title: str | None = Field(default=None, min_length=1)
    blocks: list[ExportBlock] = Field(min_length=1)


class ExportDocument(ContractModel):
    """Normalized human-facing document used by all export writers."""

    title: str = Field(min_length=1)
    subtitle: str | None = Field(default=None, min_length=1)
    metadata: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    sections: list[ExportSection] = Field(min_length=1)


@dataclass(frozen=True, slots=True)
class ExportDownload:
    """One ready-to-render export download."""

    format: ExportFormat
    label: str
    file_name: str
    mime_type: str
    data: bytes


__all__ = [
    "ExportBlock",
    "ExportDocument",
    "ExportDownload",
    "ExportFormat",
    "ExportSection",
]
