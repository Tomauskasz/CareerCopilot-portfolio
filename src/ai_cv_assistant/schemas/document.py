"""Document ingestion and parsing contracts."""

from pydantic import Field

from ai_cv_assistant.schemas.base import ContractModel


class DocumentMetadata(ContractModel):
    """Metadata captured while parsing an input document."""

    source_name: str | None = None
    source_path: str | None = None
    mime_type: str | None = None
    file_extension: str | None = None
    file_size_bytes: int | None = Field(default=None, ge=0)
    page_count: int | None = Field(default=None, ge=1)


class ParsedDocument(ContractModel):
    """Normalized text extracted from a source document."""

    raw_text: str = Field(min_length=1)
    markdown_text: str | None = None
    document_metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)
    parsing_notes: list[str] = Field(default_factory=list)


__all__ = ["DocumentMetadata", "ParsedDocument"]
