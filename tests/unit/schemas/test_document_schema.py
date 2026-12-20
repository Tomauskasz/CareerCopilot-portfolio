import pytest
from pydantic import ValidationError

from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument


def test_parsed_document_accepts_expected_fields() -> None:
    parsed = ParsedDocument(
        raw_text="Candidate summary text",
        markdown_text="# Candidate summary text",
        document_metadata=DocumentMetadata(
            source_name="resume.pdf",
            mime_type="application/pdf",
            page_count=2,
        ),
        parsing_notes=["Parsed with OCR disabled"],
    )

    assert parsed.raw_text == "Candidate summary text"
    assert parsed.document_metadata.page_count == 2
    assert parsed.parsing_notes == ["Parsed with OCR disabled"]


def test_parsed_document_forbids_extra_fields() -> None:
    with pytest.raises(ValidationError):
        ParsedDocument.model_validate(
            {
                "raw_text": "content",
                "unexpected": "value",
            }
        )


def test_parsed_document_json_schema_contains_contract_fields() -> None:
    schema = ParsedDocument.model_json_schema()

    assert "raw_text" in schema["properties"]
    assert "document_metadata" in schema["properties"]
    assert "raw_text" in schema["required"]


def test_parsed_document_trims_string_inputs_via_contract_model() -> None:
    parsed = ParsedDocument(raw_text="  Candidate summary text  ")

    assert parsed.raw_text == "Candidate summary text"
