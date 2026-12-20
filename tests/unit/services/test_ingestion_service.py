from collections.abc import Mapping
from pathlib import Path

import pytest
from tests.support.service_fakes import (
    FailingSessionStore,
    FakeArtifactStore,
    FakeSessionStore,
    MissingSessionStore,
)

from ai_cv_assistant.adapters.errors import DocumentParsingError
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.services.errors import (
    EmptyJobDescriptionTextError,
    IngestionServiceError,
    UnsupportedIngestionInputError,
)
from ai_cv_assistant.services.ingestion_service import IngestionService


class FakeDocumentParser:
    def __init__(self, parsed_document: ParsedDocument) -> None:
        self.parsed_document = parsed_document
        self.calls: list[Path] = []

    def parse_document(self, file_path: str | Path) -> ParsedDocument:
        self.calls.append(Path(file_path))
        return self.parsed_document


class FailingDocumentParser:
    def parse_document(self, file_path: str | Path) -> ParsedDocument:
        raise DocumentParsingError(f"Failed to parse {Path(file_path).name}")


def build_parsed_document(source_name: str) -> ParsedDocument:
    return ParsedDocument(
        raw_text="Candidate summary text",
        markdown_text="# Candidate summary text",
        document_metadata=DocumentMetadata(
            source_name=source_name,
            file_extension=Path(source_name).suffix.lower(),
        ),
        parsing_notes=[],
    )


def test_ingest_cv_parses_pdf_and_persists_artifact(tmp_path: Path) -> None:
    source = tmp_path / "resume.pdf"
    source.write_text("dummy", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "uploads")
    session_store = FakeSessionStore()
    parser = FakeDocumentParser(build_parsed_document("resume.pdf"))
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=session_store,
    )

    parsed = service.ingest_cv(source, session_id="session-123")

    assert parsed.document_metadata.source_name == "resume.pdf"
    assert artifact_store.upload_calls == [
        ("session-123", source, "cv-resume.pdf"),
    ]
    assert parser.calls == [tmp_path / "uploads" / "session-123" / "cv-resume.pdf"]
    assert artifact_store.calls == [("session-123", "parsed_document", parsed)]
    assert session_store.update_calls == [
        (
            "session-123",
            {
                "uploaded_cv_path": str(tmp_path / "uploads" / "session-123" / "cv-resume.pdf"),
            },
        ),
        (
            "session-123",
            {
                "parsed_document_path": str(
                    tmp_path / "uploads" / "session-123" / "parsed_document.json"
                ),
            },
        ),
    ]


def test_ingest_cv_parses_docx_and_persists_artifact(tmp_path: Path) -> None:
    source = tmp_path / "resume.docx"
    source.write_text("dummy", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "uploads")
    session_store = FakeSessionStore()
    parser = FakeDocumentParser(build_parsed_document("resume.docx"))
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=session_store,
    )

    parsed = service.ingest_cv(source, session_id="session-123")

    assert parsed.document_metadata.file_extension == ".docx"
    assert artifact_store.save_json_artifact_calls[0][1] == "parsed_document"


def test_ingest_cv_rejects_unsupported_file_types(tmp_path: Path) -> None:
    source = tmp_path / "resume.txt"
    source.write_text("dummy", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "uploads")
    session_store = FakeSessionStore()
    parser = FakeDocumentParser(build_parsed_document("resume.txt"))
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=session_store,
    )

    with pytest.raises(UnsupportedIngestionInputError):
        service.ingest_cv(source, session_id="session-123")

    assert artifact_store.save_upload_calls == []
    assert parser.calls == []
    assert session_store.update_calls == []


def test_ingest_job_description_uses_job_description_artifact_name(tmp_path: Path) -> None:
    source = tmp_path / "job-description.pdf"
    source.write_text("dummy", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "uploads")
    session_store = FakeSessionStore()
    parser = FakeDocumentParser(build_parsed_document("job-description.pdf"))
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=session_store,
    )

    parsed = service.ingest_job_description(source, session_id="session-123")

    assert parsed.document_metadata.source_name == "job-description.pdf"
    assert artifact_store.upload_calls == [
        ("session-123", source, "job-description-job-description.pdf"),
    ]
    assert artifact_store.calls == [("session-123", "parsed_job_description", parsed)]
    assert session_store.update_calls == [
        (
            "session-123",
            {
                "job_description_path": str(
                    tmp_path / "uploads" / "session-123" / "job-description-job-description.pdf"
                ),
                "job_description_text": None,
            },
        ),
        (
            "session-123",
            {
                "parsed_job_description_path": str(
                    tmp_path / "uploads" / "session-123" / "parsed_job_description.json"
                ),
            },
        ),
    ]


def test_ingest_job_description_text_persists_artifact_and_session_text(tmp_path: Path) -> None:
    artifact_store = FakeArtifactStore(tmp_path / "uploads")
    session_store = FakeSessionStore()
    parser = FakeDocumentParser(build_parsed_document("ignored.pdf"))
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=session_store,
    )

    parsed = service.ingest_job_description_text(
        "  Senior data analyst role focused on experimentation.  ",
        session_id="session-123",
    )

    assert parsed.raw_text == "Senior data analyst role focused on experimentation."
    assert artifact_store.upload_calls == []
    assert artifact_store.calls == [("session-123", "parsed_job_description", parsed)]
    assert session_store.update_calls == [
        (
            "session-123",
            {
                "job_description_text": "Senior data analyst role focused on experimentation.",
                "job_description_path": None,
                "parsed_job_description_path": str(
                    tmp_path / "uploads" / "session-123" / "parsed_job_description.json"
                ),
            },
        )
    ]


def test_ingest_job_description_text_rejects_empty_text(tmp_path: Path) -> None:
    artifact_store = FakeArtifactStore(tmp_path / "uploads")
    session_store = FakeSessionStore()
    parser = FakeDocumentParser(build_parsed_document("ignored.pdf"))
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=session_store,
    )

    with pytest.raises(EmptyJobDescriptionTextError):
        service.ingest_job_description_text("   ", session_id="session-123")

    assert artifact_store.save_json_artifact_calls == []
    assert session_store.update_calls == []


def test_ingest_job_description_text_wraps_session_failures(tmp_path: Path) -> None:
    artifact_store = FakeArtifactStore(tmp_path / "uploads")
    service = IngestionService(
        document_parser=FakeDocumentParser(build_parsed_document("ignored.pdf")),
        artifact_store=artifact_store,
        session_store=FailingSessionStore(),
    )

    with pytest.raises(IngestionServiceError):
        service.ingest_job_description_text(
            "Senior data analyst role focused on experimentation.",
            session_id="session-123",
        )


def test_ingest_document_wraps_parser_failures_after_recording_upload(tmp_path: Path) -> None:
    source = tmp_path / "resume.pdf"
    source.write_text("dummy", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "uploads")
    session_store = FakeSessionStore()
    service = IngestionService(
        document_parser=FailingDocumentParser(),
        artifact_store=artifact_store,
        session_store=session_store,
    )

    with pytest.raises(IngestionServiceError, match="Failed to parse cv-resume.pdf"):
        service.ingest_cv(source, session_id="session-123")

    assert artifact_store.save_upload_calls == [
        ("session-123", source, "cv-resume.pdf"),
    ]
    assert artifact_store.save_json_artifact_calls == []
    assert session_store.update_calls == [
        (
            "session-123",
            {
                "uploaded_cv_path": str(tmp_path / "uploads" / "session-123" / "cv-resume.pdf"),
            },
        )
    ]


def test_ingest_document_wraps_session_update_failures(tmp_path: Path) -> None:
    source = tmp_path / "resume.pdf"
    source.write_text("dummy", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "uploads")
    parser = FakeDocumentParser(build_parsed_document("resume.pdf"))
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=FailingSessionStore(),
    )

    with pytest.raises(IngestionServiceError):
        service.ingest_cv(source, session_id="session-123")

    assert artifact_store.upload_calls == [
        ("session-123", source, "cv-resume.pdf"),
    ]
    assert artifact_store.calls == []


def test_ingest_document_wraps_second_session_update_failures(tmp_path: Path) -> None:
    source = tmp_path / "resume.pdf"
    source.write_text("dummy", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "uploads")
    parser = FakeDocumentParser(build_parsed_document("resume.pdf"))
    from ai_cv_assistant.storage.errors import SessionStoreError

    class FailingOnSecondUpdateSessionStore(FakeSessionStore):
        def update_session(
            self,
            session_id: str,
            patch: Mapping[str, object],
            *,
            expected_active_run_id: str | None = None,
        ) -> None:
            if len(self.update_calls) >= 1:
                raise SessionStoreError(f"Failed to update session {session_id} on artifact patch")
            super().update_session(
                session_id,
                patch,
                expected_active_run_id=expected_active_run_id,
            )

    session_store = FailingOnSecondUpdateSessionStore()
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=session_store,
    )

    with pytest.raises(IngestionServiceError):
        service.ingest_cv(source, session_id="session-123")

    assert artifact_store.upload_calls == [
        ("session-123", source, "cv-resume.pdf"),
    ]
    assert artifact_store.calls[0][1] == "parsed_document"
    assert session_store.update_calls == [
        (
            "session-123",
            {
                "uploaded_cv_path": str(tmp_path / "uploads" / "session-123" / "cv-resume.pdf"),
            },
        )
    ]


def test_ingest_cv_rejects_missing_session_without_creating_files(tmp_path: Path) -> None:
    source = tmp_path / "resume.pdf"
    source.write_text("dummy", encoding="utf-8")
    artifact_store = FakeArtifactStore(tmp_path / "uploads")
    parser = FakeDocumentParser(build_parsed_document("resume.pdf"))
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=MissingSessionStore(),
    )

    with pytest.raises(IngestionServiceError):
        service.ingest_cv(source, session_id="missing-session")

    assert artifact_store.upload_calls == []
    assert artifact_store.calls == []
    assert parser.calls == []
