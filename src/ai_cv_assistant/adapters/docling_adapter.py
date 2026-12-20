"""Docling adapter for CV and job-description parsing."""

import logging
import mimetypes
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from docling.datamodel.base_models import ConversionStatus
from docling.document_converter import DocumentConverter

from ai_cv_assistant.adapters.errors import DocumentParsingError, UnsupportedDocumentTypeError
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument

logger = logging.getLogger(__name__)


class DoclingDocumentProtocol(Protocol):
    """Expose the Docling document exports used by this adapter."""

    def export_to_text(self) -> str:
        """Export the parsed document as normalized plain text."""
        ...

    def export_to_markdown(self) -> str:
        """Export the parsed document as markdown when available."""
        ...


class ConversionResultProtocol(Protocol):
    """Expose the subset of Docling conversion result fields used here."""

    @property
    def status(self) -> ConversionStatus:
        """Return the Docling conversion status."""
        ...

    @property
    def document(self) -> DoclingDocumentProtocol:
        """Return the parsed document export wrapper."""
        ...

    @property
    def errors(self) -> Sequence[object] | None:
        """Return any conversion errors reported by Docling."""
        ...

    @property
    def pages(self) -> Sequence[object] | None:
        """Return any parsed page metadata exposed by Docling."""
        ...


class DocumentConverterProtocol(Protocol):
    """Expose the converter call used to parse supported documents."""

    def convert(self, source: Path, raises_on_error: bool = True) -> ConversionResultProtocol:
        """Convert the given source path into a structured Docling result."""
        del source, raises_on_error
        raise NotImplementedError


class DoclingAdapter:
    """Thin wrapper around Docling document conversion."""

    SUPPORTED_EXTENSIONS = {".pdf", ".docx"}

    def __init__(self, converter: DocumentConverterProtocol | None = None) -> None:
        """Initialize the adapter with an injected or default Docling converter."""

        self._converter = converter or DocumentConverter()

    def parse_document(self, file_path: str | Path) -> ParsedDocument:
        """Parse a supported CV or job description document into normalized text."""

        path = Path(file_path)
        logger.debug("Parsing document with Docling: %s", path)
        self._validate_source_path(path)
        result = self._convert_path(path)
        status, errors, pages, raw_text, markdown_text = self._extract_conversion_output(
            result, path
        )

        if status not in {ConversionStatus.SUCCESS, ConversionStatus.PARTIAL_SUCCESS}:
            raise DocumentParsingError(
                f"Docling returned status '{status.value}' for '{path.name}'."
            )
        if status is ConversionStatus.PARTIAL_SUCCESS:
            logger.warning("Docling reported partial success for %s", path.name)

        if not raw_text:
            raise DocumentParsingError(f"Parsed document '{path.name}' did not contain text.")

        mime_type, _ = mimetypes.guess_type(path.name)
        parsing_notes = [str(error) for error in errors]

        metadata = DocumentMetadata(
            source_name=path.name,
            source_path=str(path),
            mime_type=mime_type,
            file_extension=path.suffix.lower(),
            file_size_bytes=path.stat().st_size,
            page_count=len(pages) or None,
        )
        return ParsedDocument(
            raw_text=raw_text,
            markdown_text=markdown_text,
            document_metadata=metadata,
            parsing_notes=parsing_notes,
        )

    def _validate_source_path(self, path: Path) -> None:
        """Validate the input path before handing it to Docling."""

        if path.suffix.lower() not in self.SUPPORTED_EXTENSIONS:
            raise UnsupportedDocumentTypeError(
                f"Unsupported document type '{path.suffix}'. Supported types: .pdf, .docx."
            )
        if not path.exists():
            raise DocumentParsingError(f"Document does not exist: {path}")

    def _convert_path(self, path: Path) -> ConversionResultProtocol:
        """Convert the source path through Docling with adapter-level error wrapping."""

        try:
            return self._converter.convert(path, raises_on_error=True)
        except Exception as exc:  # pragma: no cover - defensive wrapper around vendor SDK
            raise DocumentParsingError(f"Docling failed to parse '{path.name}': {exc}") from exc

    def _extract_conversion_output(
        self,
        result: ConversionResultProtocol,
        path: Path,
    ) -> tuple[ConversionStatus, list[object], list[object], str, str | None]:
        """Extract normalized conversion fields from a Docling result."""

        try:
            status = result.status
            document = result.document
            errors = list(result.errors or [])
            pages = list(result.pages or [])
            raw_text = document.export_to_text().strip()
            markdown_text = document.export_to_markdown().strip() or None
        except Exception as exc:
            raise DocumentParsingError(
                f"Docling returned malformed conversion data for '{path.name}'."
            ) from exc
        return status, errors, pages, raw_text, markdown_text


__all__ = ["DoclingAdapter"]
