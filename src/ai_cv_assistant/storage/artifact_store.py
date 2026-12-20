"""Filesystem-backed artifact persistence."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, TypeVar
from uuid import uuid4

from pydantic import BaseModel, ValidationError

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.workspace import RunArtifactPointer, RunManifest
from ai_cv_assistant.storage.errors import ArtifactNotFoundError, ArtifactStoreError

ModelT = TypeVar("ModelT", bound=BaseModel)


class ArtifactStore:
    """Persist uploads and JSON artifacts under the configured data directory."""

    def __init__(
        self,
        settings: AppSettings | None = None,
        uploads_root: str | Path | None = None,
        artifacts_root: str | Path | None = None,
    ) -> None:
        self._settings = settings or AppSettings()
        self._uploads_root = (
            Path(uploads_root) if uploads_root is not None else self._settings.data_dir / "uploads"
        )
        self._artifacts_root = (
            Path(artifacts_root)
            if artifacts_root is not None
            else self._settings.data_dir / "artifacts"
        )
        self._uploads_root.mkdir(parents=True, exist_ok=True)
        self._artifacts_root.mkdir(parents=True, exist_ok=True)

    def save_upload(
        self,
        session_id: str,
        source_file: str | Path,
        target_name: str | None = None,
        *,
        run_id: str | None = None,
    ) -> Path:
        """Copy an uploaded source file into the session upload directory."""

        source_path = Path(source_file)
        if not source_path.exists() or not source_path.is_file():
            raise ArtifactStoreError(f"Upload source does not exist: {source_path}")

        destination_name = self._validate_name(target_name or source_path.name)
        destination = self._session_upload_dir(session_id, run_id=run_id) / destination_name
        temp_path = destination.with_name(f".{destination.name}.{uuid4().hex}.tmp")
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_path, temp_path)
            temp_path.replace(destination)
        except OSError as exc:
            temp_path.unlink(missing_ok=True)
            raise ArtifactStoreError(f"Failed to save upload '{destination_name}'.") from exc
        return destination

    def save_json_artifact(
        self,
        session_id: str,
        name: str,
        data: BaseModel,
        *,
        run_id: str | None = None,
    ) -> Path:
        """Persist a JSON artifact for the given session."""

        if not isinstance(data, BaseModel):
            raise ArtifactStoreError("JSON artifacts must be saved from validated Pydantic models.")

        artifact_path = self._artifact_path(session_id, name, run_id=run_id)
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = artifact_path.with_name(f".{artifact_path.name}.{uuid4().hex}.tmp")
        try:
            payload = data.model_dump(mode="json")
            temp_path.write_text(
                json.dumps(payload, indent=2, ensure_ascii=True),
                encoding="utf-8",
            )
            temp_path.replace(artifact_path)
        except OSError as exc:
            temp_path.unlink(missing_ok=True)
            raise ArtifactStoreError(f"Failed to save artifact '{artifact_path.name}'.") from exc
        return artifact_path

    def load_json_artifact(
        self,
        session_id: str,
        name: str,
        model: type[ModelT] | None = None,
        *,
        run_id: str | None = None,
    ) -> ModelT | Any:
        """Load a previously saved JSON artifact, optionally validating it as a model."""

        artifact_path = self._artifact_path(session_id, name, run_id=run_id)
        return self._load_json_file(artifact_path, model=model)

    def save_run_manifest(self, manifest: RunManifest) -> Path:
        """Persist the typed run manifest in the run artifact directory."""

        return self.save_json_artifact(
            manifest.session_id,
            "run_manifest",
            manifest,
            run_id=manifest.run_id,
        )

    def load_run_manifest(self, session_id: str, run_id: str) -> RunManifest:
        """Load a previously persisted run manifest."""

        return self.load_json_artifact(
            session_id,
            "run_manifest",
            model=RunManifest,
            run_id=run_id,
        )

    def load_json_artifact_at_path(
        self,
        session_id: str,
        run_id: str,
        path: str | Path,
        *,
        model: type[ModelT] | None = None,
    ) -> ModelT | Any:
        """Load a JSON artifact from a validated run-owned artifact path."""

        artifact_path = self._resolve_run_artifact_path(session_id, run_id, path)
        return self._load_json_file(artifact_path, model=model)

    def load_artifact_pointer(
        self,
        session_id: str,
        run_id: str,
        pointer: RunArtifactPointer,
        *,
        model: type[ModelT] | None = None,
    ) -> ModelT | Any:
        """Load a JSON artifact referenced by a validated run manifest pointer."""

        return self.load_json_artifact_at_path(
            session_id,
            run_id,
            pointer.path,
            model=model,
        )

    def list_artifacts(self, session_id: str, *, run_id: str | None = None) -> list[Path]:
        """List saved JSON artifact files for the given session."""

        artifact_dir = self._session_artifact_dir(session_id, run_id=run_id)
        if not artifact_dir.exists():
            return []
        try:
            return sorted(path for path in artifact_dir.rglob("*.json") if path.is_file())
        except OSError as exc:
            raise ArtifactStoreError(
                f"Failed to list artifacts for session '{artifact_dir.name}'."
            ) from exc

    def _session_upload_dir(self, session_id: str, *, run_id: str | None = None) -> Path:
        upload_dir = self._uploads_root / self._validate_session_id(session_id)
        if run_id is not None:
            return upload_dir / self._validate_run_id(run_id)
        return upload_dir

    def _session_artifact_dir(self, session_id: str, *, run_id: str | None = None) -> Path:
        artifact_dir = self._artifacts_root / self._validate_session_id(session_id)
        if run_id is not None:
            return artifact_dir / self._validate_run_id(run_id)
        return artifact_dir

    def _artifact_path(self, session_id: str, name: str, *, run_id: str | None = None) -> Path:
        normalized_name = self._validate_name(name)
        artifact_name = (
            normalized_name if normalized_name.endswith(".json") else f"{normalized_name}.json"
        )
        return self._session_artifact_dir(session_id, run_id=run_id) / artifact_name

    def _resolve_run_artifact_path(self, session_id: str, run_id: str, path: str | Path) -> Path:
        candidate = Path(path)
        if candidate.suffix.lower() != ".json":
            raise ArtifactStoreError("Run artifact paths must reference JSON files.")
        allowed_root = self._session_artifact_dir(session_id, run_id=run_id).resolve()
        resolved = candidate.resolve()
        if not resolved.is_relative_to(allowed_root):
            raise ArtifactStoreError("Artifact path does not belong to the requested run.")
        return resolved

    def _load_json_file(
        self,
        artifact_path: Path,
        *,
        model: type[ModelT] | None = None,
    ) -> ModelT | Any:
        if not artifact_path.exists():
            raise ArtifactNotFoundError(f"Artifact '{artifact_path.name}' was not found.")

        try:
            payload = json.loads(artifact_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ArtifactStoreError(
                f"Artifact '{artifact_path.name}' could not be decoded."
            ) from exc
        if model is not None:
            try:
                return model.model_validate(payload)
            except ValidationError as exc:
                raise ArtifactStoreError(
                    f"Artifact '{artifact_path.name}' failed validation for {model.__name__}."
                ) from exc
        return payload

    @staticmethod
    def _validate_name(name: str) -> str:
        candidate = name.strip()
        if not candidate or candidate in {".", ".."}:
            raise ArtifactStoreError("Artifact names must be non-empty.")
        if "/" in candidate or "\\" in candidate or Path(candidate).name != candidate:
            raise ArtifactStoreError("Artifact names must not contain path separators.")
        return candidate

    @classmethod
    def _validate_session_id(cls, session_id: str) -> str:
        candidate = session_id.strip()
        if not candidate or candidate in {".", ".."}:
            raise ArtifactStoreError("Session IDs must be non-empty.")
        if "/" in candidate or "\\" in candidate or Path(candidate).name != candidate:
            raise ArtifactStoreError("Session IDs must not contain path separators.")
        return candidate

    @classmethod
    def _validate_run_id(cls, run_id: str) -> str:
        return cls._validate_session_id(run_id)


__all__ = ["ArtifactStore", "ModelT"]
