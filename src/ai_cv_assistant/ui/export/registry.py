"""Registry and writer dispatch for human-facing exports."""

from __future__ import annotations

import json

from ai_cv_assistant.ui.export.docx_writer import write_docx_document
from ai_cv_assistant.ui.export.models import ExportDocument, ExportDownload, ExportFormat
from ai_cv_assistant.ui.export.pdf_writer import write_pdf_document
from ai_cv_assistant.ui.export.serializers import default_export_file_stem, get_export_definition

_MIME_TYPES = {
    ExportFormat.TXT: "text/plain",
    ExportFormat.MARKDOWN: "text/markdown",
    ExportFormat.DOCX: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ExportFormat.PDF: "application/pdf",
    ExportFormat.JSON: "application/json",
}

_FILE_EXTENSIONS = {
    ExportFormat.TXT: ".txt",
    ExportFormat.MARKDOWN: ".md",
    ExportFormat.DOCX: ".docx",
    ExportFormat.PDF: ".pdf",
    ExportFormat.JSON: ".json",
}

_FORMAT_LABELS = {
    ExportFormat.TXT: "TXT",
    ExportFormat.MARKDOWN: "Markdown",
    ExportFormat.DOCX: "DOCX",
    ExportFormat.PDF: "PDF",
    ExportFormat.JSON: "JSON",
}


def build_export_document(kind: str, payload: object) -> ExportDocument:
    """Serialize one payload into the normalized export document model."""

    return get_export_definition(kind).serializer(payload)


def supported_export_formats(kind: str) -> tuple[ExportFormat, ...]:
    """Return the default human-facing formats for one artifact kind."""

    return get_export_definition(kind).default_formats


def export_file_stem(kind: str, *, file_stem: str | None = None) -> str:
    """Return the file stem for one artifact export."""

    return file_stem or default_export_file_stem(kind)


def render_export_content(document: ExportDocument, format: ExportFormat) -> bytes:
    """Render one normalized export document into concrete bytes."""

    if format == ExportFormat.TXT:
        return _render_text_document(document).encode("utf-8")
    if format == ExportFormat.MARKDOWN:
        return _render_markdown_document(document).encode("utf-8")
    if format == ExportFormat.DOCX:
        return write_docx_document(document)
    if format == ExportFormat.PDF:
        return write_pdf_document(document)
    if format == ExportFormat.JSON:
        return json.dumps(document.model_dump(mode="json"), indent=2, ensure_ascii=True).encode(
            "utf-8"
        )
    raise ValueError(f"Unsupported export format: {format}")


def build_export_downloads(
    kind: str,
    payload: object,
    *,
    file_stem: str | None = None,
    formats: tuple[ExportFormat, ...] | None = None,
) -> tuple[ExportDownload, ...]:
    """Build ready-to-render downloads for one artifact payload."""

    resolved_formats = formats or supported_export_formats(kind)
    resolved_file_stem = export_file_stem(kind, file_stem=file_stem)
    document = build_export_document(kind, payload)
    return tuple(
        ExportDownload(
            format=format,
            label=_FORMAT_LABELS[format],
            file_name=f"{resolved_file_stem}{_FILE_EXTENSIONS[format]}",
            mime_type=_MIME_TYPES[format],
            data=render_export_content(document, format),
        )
        for format in resolved_formats
    )


def _render_markdown_document(document: ExportDocument) -> str:
    lines = [f"# {document.title}"]
    if document.subtitle is not None:
        lines.extend(["", document.subtitle])
    if document.metadata:
        lines.extend(["", *[f"- {line}" for line in document.metadata]])
    if document.warnings:
        lines.extend(["", "## Warnings", *[f"- {warning}" for warning in document.warnings]])
    for section in document.sections:
        if section.title is not None:
            lines.extend(["", f"## {section.title}"])
        for block in section.blocks:
            if block.heading is not None:
                lines.extend(["", f"### {block.heading}"])
            if block.body is not None:
                lines.extend(["", block.body])
            if block.bullets:
                lines.extend(["", *[f"- {bullet}" for bullet in block.bullets]])
    return "\n".join(lines).strip()


def _render_text_document(document: ExportDocument) -> str:
    lines = [document.title, "=" * len(document.title)]
    if document.subtitle is not None:
        lines.extend(["", document.subtitle])
    if document.metadata:
        lines.extend(["", *document.metadata])
    if document.warnings:
        lines.extend(
            ["", "Warnings", "--------", *[f"- {warning}" for warning in document.warnings]]
        )
    for section in document.sections:
        if section.title is not None:
            lines.extend(["", section.title, "-" * len(section.title)])
        for block in section.blocks:
            if block.heading is not None:
                lines.extend(["", f"{block.heading}:"])
            if block.body is not None:
                lines.extend(["", block.body])
            if block.bullets:
                lines.extend(["", *[f"- {bullet}" for bullet in block.bullets]])
    return "\n".join(lines).strip()


__all__ = [
    "build_export_document",
    "build_export_downloads",
    "export_file_stem",
    "render_export_content",
    "supported_export_formats",
]
