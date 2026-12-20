"""Persistence protocols shared by generation services."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol


class ArtifactPersistenceProtocol(Protocol):
    """Persist JSON artifacts and uploaded source files."""

    def save_json_artifact(
        self,
        session_id: str,
        name: str,
        data: Any,
        *,
        run_id: str | None = None,
    ) -> Path:
        """Store a typed JSON artifact for a session and run."""
        ...

    def save_upload(
        self,
        session_id: str,
        source_file: str | Path,
        target_name: str | None = None,
        *,
        run_id: str | None = None,
    ) -> Path:
        """Persist an uploaded source file for a session and run."""
        ...


class SessionPersistenceProtocol(Protocol):
    """Read and update typed session state from services."""

    def get_session(
        self,
        session_id: str,
        *,
        expected_active_run_id: str | None = None,
    ) -> object:
        """Load the current session state for the given session ID."""
        ...

    def update_session(
        self,
        session_id: str,
        patch: Mapping[str, object],
        *,
        expected_active_run_id: str | None = None,
    ) -> object:
        """Apply a partial update to the stored session state."""
        ...
