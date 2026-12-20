from pathlib import Path

from tests.support.service_fakes import (
    FakeDocumentParser,
    build_settings,
)

from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.services.ingestion_service import IngestionService
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.session_store import SessionStore


def test_ingest_cv_persists_upload_artifact_and_session_paths(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    parser = FakeDocumentParser()
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=session_store,
    )
    session = session_store.create_session()
    source = tmp_path / "resume.pdf"
    source.write_text("dummy", encoding="utf-8")

    parsed = service.ingest_cv(source, session_id=session.session_id)
    reloaded_session = session_store.get_session(session.session_id)

    assert parser.calls == [tmp_path / "data" / "uploads" / session.session_id / "cv-resume.pdf"]
    assert parsed.document_metadata.source_name == "cv-resume.pdf"
    assert reloaded_session.uploaded_cv_path == str(
        tmp_path / "data" / "uploads" / session.session_id / "cv-resume.pdf"
    )
    assert reloaded_session.parsed_document_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "parsed_document.json"
    )
    assert reloaded_session.uploaded_cv_path is not None
    assert reloaded_session.parsed_document_path is not None
    assert Path(reloaded_session.uploaded_cv_path).exists()
    assert Path(reloaded_session.parsed_document_path).exists()


def test_ingest_documents_with_same_filename_do_not_collide(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    parser = FakeDocumentParser()
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=session_store,
    )
    session = session_store.create_session()
    cv_source = tmp_path / "cv" / "document.pdf"
    jd_source = tmp_path / "jd" / "document.pdf"
    cv_source.parent.mkdir(parents=True, exist_ok=True)
    jd_source.parent.mkdir(parents=True, exist_ok=True)
    cv_source.write_text("cv", encoding="utf-8")
    jd_source.write_text("job", encoding="utf-8")

    service.ingest_cv(cv_source, session_id=session.session_id)
    service.ingest_job_description(jd_source, session_id=session.session_id)
    reloaded_session = session_store.get_session(session.session_id)

    assert reloaded_session.uploaded_cv_path is not None
    assert reloaded_session.job_description_path is not None
    assert Path(reloaded_session.uploaded_cv_path).name == "cv-document.pdf"
    assert Path(reloaded_session.job_description_path).name == "job-description-document.pdf"
    assert reloaded_session.uploaded_cv_path != reloaded_session.job_description_path


def test_ingest_uploaded_job_description_updates_session_and_clears_text(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    parser = FakeDocumentParser()
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=session_store,
    )
    session = session_store.create_session()
    source = tmp_path / "job-description.pdf"
    source.write_text("dummy", encoding="utf-8")

    parsed = service.ingest_job_description(source, session_id=session.session_id)
    reloaded_session = session_store.get_session(session.session_id)

    assert parsed.document_metadata.source_name == "job-description-job-description.pdf"
    assert reloaded_session.job_description_path == str(
        tmp_path / "data" / "uploads" / session.session_id / "job-description-job-description.pdf"
    )
    assert reloaded_session.parsed_job_description_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "parsed_job_description.json"
    )
    assert reloaded_session.job_description_text is None


def test_ingest_pasted_job_description_updates_session_without_upload(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    parser = FakeDocumentParser()
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=session_store,
    )
    session = session_store.create_session()

    parsed = service.ingest_job_description_text(
        "Senior data analyst role focused on experimentation.",
        session_id=session.session_id,
    )
    reloaded_session = session_store.get_session(session.session_id)

    assert parser.calls == []
    assert parsed.document_metadata.source_name == "job_description_text"
    assert (
        reloaded_session.job_description_text
        == "Senior data analyst role focused on experimentation."
    )
    assert reloaded_session.job_description_path is None
    assert reloaded_session.parsed_job_description_path == str(
        tmp_path / "data" / "artifacts" / session.session_id / "parsed_job_description.json"
    )


def test_uploaded_job_description_replaces_pasted_text_state(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    parser = FakeDocumentParser()
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=session_store,
    )
    session = session_store.create_session()
    source = tmp_path / "job-description.pdf"
    source.write_text("dummy", encoding="utf-8")

    service.ingest_job_description_text(
        "Senior data analyst role focused on experimentation.",
        session_id=session.session_id,
    )
    service.ingest_job_description(source, session_id=session.session_id)
    reloaded_session = session_store.get_session(session.session_id)

    assert reloaded_session.job_description_text is None
    assert reloaded_session.job_description_path is not None


def test_pasted_job_description_replaces_uploaded_job_description_path(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    parser = FakeDocumentParser()
    service = IngestionService(
        document_parser=parser,
        artifact_store=artifact_store,
        session_store=session_store,
    )
    session = session_store.create_session()
    source = tmp_path / "job-description.pdf"
    source.write_text("dummy", encoding="utf-8")

    service.ingest_job_description(source, session_id=session.session_id)
    service.ingest_job_description_text(
        "Senior data analyst role focused on experimentation.",
        session_id=session.session_id,
    )
    reloaded_session = session_store.get_session(session.session_id)

    assert (
        reloaded_session.job_description_text
        == "Senior data analyst role focused on experimentation."
    )
    assert reloaded_session.job_description_path is None


def test_ingest_uploaded_job_description_with_real_docling_parser(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    artifact_store = ArtifactStore(settings=settings)
    session_store = SessionStore(settings=settings)
    service = IngestionService(settings=settings)
    session = session_store.create_session()
    source = Path(__file__).resolve().parents[2] / "fixtures" / "sample_job_description.docx"

    parsed = service.ingest_job_description(source, session_id=session.session_id)
    reloaded_session = session_store.get_session(session.session_id)
    loaded_artifact = artifact_store.load_json_artifact(
        session.session_id,
        "parsed_job_description",
        model=ParsedDocument,
    )

    assert "Senior Analytics Engineer" in parsed.raw_text
    assert parsed.document_metadata.file_extension == ".docx"
    assert (
        parsed.document_metadata.mime_type
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert parsed.document_metadata.file_size_bytes is not None
    assert parsed.document_metadata.file_size_bytes > 0
    assert reloaded_session.job_description_path is not None
    assert reloaded_session.parsed_job_description_path is not None
    assert loaded_artifact.raw_text == parsed.raw_text
