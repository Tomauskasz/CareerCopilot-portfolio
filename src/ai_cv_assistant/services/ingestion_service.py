"""Document ingestion service for CV and job-description parsing."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

from ai_cv_assistant.adapters.docling_adapter import DoclingAdapter
from ai_cv_assistant.adapters.errors import DoclingAdapterError, UnsupportedDocumentTypeError
from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.services.errors import (
    EmptyJobDescriptionTextError,
    IngestionServiceError,
    UnsupportedIngestionInputError,
)
from ai_cv_assistant.services.persistence_protocols import (
    ArtifactPersistenceProtocol,
    SessionPersistenceProtocol,
)
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.errors import ArtifactStoreError, SessionStoreError
from ai_cv_assistant.storage.session_store import SessionStore

logger = logging.getLogger(__name__)


class DocumentParserProtocol(Protocol):
    def parse_document(self, file_path: str | Path) -> ParsedDocument: ...


class IngestionService:
    """Convert uploaded documents into normalized parsed artifacts."""

    SUPPORTED_EXTENSIONS = frozenset(DoclingAdapter.SUPPORTED_EXTENSIONS)

    def __init__(
        self,
        document_parser: DocumentParserProtocol | None = None,
        artifact_store: ArtifactPersistenceProtocol | None = None,
        session_store: SessionPersistenceProtocol | None = None,
        settings: AppSettings | None = None,
    ) -> None:
        self._settings = settings or AppSettings()
        self._document_parser = document_parser or DoclingAdapter()
        self._artifact_store = artifact_store or ArtifactStore(settings=self._settings)
        self._session_store = session_store or SessionStore(settings=self._settings)

    def ingest_cv(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        """Parse and persist a CV document for the given session."""

        logger.info("Session %s: ingesting CV document", session_id)
        return self._ingest_document(
            file_path=file_path,
            session_id=session_id,
            run_id=run_id,
            upload_name_prefix="cv",
            artifact_name="parsed_document",
            session_patch_keys={
                "upload_path": "uploaded_cv_path",
                "artifact_path": "parsed_document_path",
            },
        )

    def ingest_job_description(
        self,
        file_path: str | Path,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        """Parse and persist an uploaded job description for the given session."""

        logger.info("Session %s: ingesting uploaded job description", session_id)
        return self._ingest_document(
            file_path=file_path,
            session_id=session_id,
            run_id=run_id,
            upload_name_prefix="job-description",
            artifact_name="parsed_job_description",
            session_patch_keys={
                "upload_path": "job_description_path",
                "artifact_path": "parsed_job_description_path",
            },
            extra_session_patch={"job_description_text": None},
        )

    def ingest_job_description_text(
        self,
        job_description_text: str,
        session_id: str,
        *,
        run_id: str | None = None,
    ) -> ParsedDocument:
        """Normalize pasted job-description text and persist it as a parsed artifact."""

        logger.info("Session %s: ingesting pasted job description text", session_id)
        normalized_text = job_description_text.strip()
        if not normalized_text:
            raise EmptyJobDescriptionTextError("Pasted job description text must not be empty.")

        self._validate_session_exists(session_id, run_id=run_id)
        artifact_path: Path | None = None

        parsed_document = ParsedDocument(
            raw_text=normalized_text,
            markdown_text=normalized_text,
            document_metadata=DocumentMetadata(
                source_name="job_description_text",
                mime_type="text/plain",
                file_extension=".txt",
            ),
            parsing_notes=["Provided as pasted text; Docling parsing skipped."],
        )

        try:
            logger.info("Session %s: saving parsed pasted job description", session_id)
            artifact_path = self._artifact_store.save_json_artifact(
                session_id,
                "parsed_job_description",
                parsed_document,
                run_id=run_id,
            )
            self._session_store.update_session(
                session_id,
                {
                    "job_description_text": normalized_text,
                    "job_description_path": None,
                    "parsed_job_description_path": str(artifact_path),
                },
                expected_active_run_id=run_id,
            )
            logger.info("Session %s: pasted job description ingestion complete", session_id)
        except (ArtifactStoreError, SessionStoreError) as exc:
            self._cleanup_file(artifact_path if "artifact_path" in locals() else None)
            raise IngestionServiceError(
                "Failed to persist pasted job description artifacts."
            ) from exc

        return parsed_document

    def _ingest_document(
        self,
        *,
        file_path: str | Path,
        session_id: str,
        run_id: str | None,
        upload_name_prefix: str,
        artifact_name: str,
        session_patch_keys: Mapping[str, str],
        extra_session_patch: Mapping[str, object] | None = None,
    ) -> ParsedDocument:
        source_path = Path(file_path)
        persisted_upload_path: Path | None = None
        artifact_path: Path | None = None
        try:
            logger.info("Session %s: staging document %s", session_id, source_path.name)
            self._validate_supported_file_type(source_path)
            self._validate_session_exists(session_id, run_id=run_id)

            upload_name = self._build_upload_name(upload_name_prefix, source_path)
            logger.info("Session %s: saving upload %s", session_id, source_path.name)
            persisted_upload_path = self._artifact_store.save_upload(
                session_id,
                source_path,
                target_name=upload_name,
                run_id=run_id,
            )
            initial_session_patch: dict[str, object] = {
                session_patch_keys["upload_path"]: str(persisted_upload_path),
            }
            if extra_session_patch is not None:
                initial_session_patch.update(dict(extra_session_patch))
            self._session_store.update_session(
                session_id,
                initial_session_patch,
                expected_active_run_id=run_id,
            )

            logger.info("Session %s: parsing %s", session_id, source_path.name)
            parsed_document = self._document_parser.parse_document(persisted_upload_path)

            logger.info("Session %s: saving parsed artifact %s", session_id, artifact_name)
            artifact_path = self._artifact_store.save_json_artifact(
                session_id,
                artifact_name,
                parsed_document,
                run_id=run_id,
            )

            artifact_session_patch: dict[str, object] = {
                session_patch_keys["artifact_path"]: str(artifact_path),
            }
            self._session_store.update_session(
                session_id,
                artifact_session_patch,
                expected_active_run_id=run_id,
            )
            logger.info("Session %s: %s ready", session_id, artifact_name)
            return parsed_document
        except UnsupportedDocumentTypeError as exc:
            raise UnsupportedIngestionInputError(str(exc)) from exc
        except (DoclingAdapterError, ArtifactStoreError, SessionStoreError) as exc:
            if artifact_path is not None:
                self._cleanup_file(artifact_path)
            if persisted_upload_path is not None and not self._is_upload_recorded(
                session_id, persisted_upload_path
            ):
                self._cleanup_file(persisted_upload_path)
            raise IngestionServiceError(f"Failed to ingest '{source_path.name}': {exc}") from exc

    @classmethod
    def _validate_supported_file_type(cls, file_path: Path) -> None:
        if file_path.suffix.lower() not in cls.SUPPORTED_EXTENSIONS:
            raise UnsupportedDocumentTypeError(
                f"Unsupported document type '{file_path.suffix}'. Supported types: .pdf, .docx."
            )

    @staticmethod
    def _build_upload_name(prefix: str, file_path: Path) -> str:
        return f"{prefix}-{file_path.name}"

    def _validate_session_exists(self, session_id: str, *, run_id: str | None) -> None:
        try:
            self._session_store.get_session(
                session_id,
                expected_active_run_id=run_id,
            )
        except SessionStoreError as exc:
            raise IngestionServiceError(
                f"Session '{session_id}' is not available for ingestion."
            ) from exc

    def _is_upload_recorded(self, session_id: str, upload_path: Path) -> bool:
        try:
            session = self._session_store.get_session(session_id)
        except SessionStoreError:
            return False
        session_dump = getattr(session, "model_dump", None)
        if not callable(session_dump):
            return False
        data = session_dump(mode="python")
        if not isinstance(data, dict):
            return False
        return str(upload_path) in data.values()

    @staticmethod
    def _cleanup_file(path: Path | None) -> None:
        if path is None:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Failed to clean up partial ingestion artifact: %s", path)


__all__ = ["IngestionService"]
