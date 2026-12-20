from dataclasses import dataclass
from pathlib import Path
from typing import cast

import pytest
from docling.datamodel.base_models import ConversionStatus

from ai_cv_assistant.adapters.docling_adapter import ConversionResultProtocol, DoclingAdapter
from ai_cv_assistant.adapters.errors import DocumentParsingError, UnsupportedDocumentTypeError


class FakeDoclingDocument:
    def __init__(self, text: str, markdown: str) -> None:
        self._text = text
        self._markdown = markdown

    def export_to_text(self) -> str:
        return self._text

    def export_to_markdown(self) -> str:
        return self._markdown


class FakeConverter:
    def __init__(self, result: ConversionResultProtocol | Exception | None) -> None:
        self._result = result
        self.calls: list[tuple[Path, bool]] = []

    def convert(self, source: Path, raises_on_error: bool = True) -> ConversionResultProtocol:
        self.calls.append((source, raises_on_error))
        if isinstance(self._result, Exception):
            raise self._result
        return cast(ConversionResultProtocol, self._result)


@dataclass
class FakeConversionResult:
    status: ConversionStatus
    document: FakeDoclingDocument
    pages: list[object] | None
    errors: list[object] | None


def test_parse_document_returns_parsed_document(tmp_path: Path) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_text("dummy", encoding="utf-8")
    converter = FakeConverter(
        FakeConversionResult(
            status=ConversionStatus.SUCCESS,
            document=FakeDoclingDocument("Candidate profile", "# Candidate profile"),
            pages=[object(), object()],
            errors=[],
        )
    )
    adapter = DoclingAdapter(converter=converter)

    parsed = adapter.parse_document(file_path)

    assert parsed.raw_text == "Candidate profile"
    assert parsed.markdown_text == "# Candidate profile"
    assert parsed.document_metadata.source_name == "resume.pdf"
    assert parsed.document_metadata.page_count == 2


def test_parse_document_accepts_docx_and_partial_success(tmp_path: Path) -> None:
    file_path = tmp_path / "resume.docx"
    file_path.write_text("dummy", encoding="utf-8")
    converter = FakeConverter(
        FakeConversionResult(
            status=ConversionStatus.PARTIAL_SUCCESS,
            document=FakeDoclingDocument("Candidate profile", "# Candidate profile"),
            pages=[object()],
            errors=["Table extraction warning"],
        )
    )
    adapter = DoclingAdapter(converter=converter)

    parsed = adapter.parse_document(file_path)

    assert parsed.document_metadata.file_extension == ".docx"
    assert parsed.parsing_notes == ["Table extraction warning"]


def test_parse_document_rejects_unsupported_extensions(tmp_path: Path) -> None:
    file_path = tmp_path / "resume.txt"
    file_path.write_text("dummy", encoding="utf-8")
    adapter = DoclingAdapter(converter=FakeConverter(None))

    with pytest.raises(UnsupportedDocumentTypeError):
        adapter.parse_document(file_path)


def test_parse_document_rejects_failure_status(tmp_path: Path) -> None:
    file_path = tmp_path / "resume.docx"
    file_path.write_text("dummy", encoding="utf-8")
    converter = FakeConverter(
        FakeConversionResult(
            status=ConversionStatus.FAILURE,
            document=FakeDoclingDocument("Candidate profile", "# Candidate profile"),
            pages=[],
            errors=[],
        )
    )
    adapter = DoclingAdapter(converter=converter)

    with pytest.raises(DocumentParsingError):
        adapter.parse_document(file_path)


def test_parse_document_rejects_missing_files(tmp_path: Path) -> None:
    adapter = DoclingAdapter(converter=FakeConverter(None))

    with pytest.raises(DocumentParsingError):
        adapter.parse_document(tmp_path / "missing.pdf")


def test_parse_document_wraps_converter_exceptions(tmp_path: Path) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_text("dummy", encoding="utf-8")
    adapter = DoclingAdapter(converter=FakeConverter(RuntimeError("boom")))

    with pytest.raises(DocumentParsingError, match="boom"):
        adapter.parse_document(file_path)


def test_parse_document_rejects_empty_text(tmp_path: Path) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_text("dummy", encoding="utf-8")
    converter = FakeConverter(
        FakeConversionResult(
            status=ConversionStatus.SUCCESS,
            document=FakeDoclingDocument("   ", ""),
            pages=[],
            errors=[],
        )
    )
    adapter = DoclingAdapter(converter=converter)

    with pytest.raises(DocumentParsingError):
        adapter.parse_document(file_path)


def test_parse_document_handles_missing_errors_and_pages(tmp_path: Path) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_text("dummy", encoding="utf-8")
    converter = FakeConverter(
        FakeConversionResult(
            status=ConversionStatus.SUCCESS,
            document=FakeDoclingDocument("Candidate profile", "# Candidate profile"),
            pages=None,
            errors=None,
        )
    )
    adapter = DoclingAdapter(converter=converter)

    parsed = adapter.parse_document(file_path)

    assert parsed.document_metadata.page_count is None
    assert parsed.parsing_notes == []


def test_parse_document_rejects_missing_document_fields(tmp_path: Path) -> None:
    file_path = tmp_path / "resume.pdf"
    file_path.write_text("dummy", encoding="utf-8")
    converter = FakeConverter(cast(ConversionResultProtocol, object()))
    adapter = DoclingAdapter(converter=converter)

    with pytest.raises(DocumentParsingError):
        adapter.parse_document(file_path)
