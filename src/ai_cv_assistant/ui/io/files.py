"""File handling functions for uploaded files."""

from __future__ import annotations

import logging
import re
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

logger = logging.getLogger(__name__)


class UploadedFileProtocol(Protocol):
    """Minimal protocol used for persisted uploaded files."""

    name: str

    def getbuffer(self) -> memoryview: ...


def persist_uploaded_file(uploaded_file: UploadedFileProtocol, *, prefix: str) -> Path:
    """Persist a Streamlit uploaded file to a temporary path for service ingestion."""

    suffix = Path(uploaded_file.name).suffix.lower() or ".tmp"
    safe_prefix = re.sub(r"[^a-z0-9]+", "-", prefix.lower()).strip("-") or "upload"
    with tempfile.NamedTemporaryFile(
        delete=False,
        prefix=f"career-copilot-{safe_prefix}-",
        suffix=suffix,
    ) as temp_file:
        temp_file.write(uploaded_file.getbuffer())
    return Path(temp_file.name)


def cleanup_temp_files(paths: Iterable[Path]) -> None:
    """Delete temporary upload files created for a UI run."""

    for path in paths:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Failed to clean up temporary UI file: %s", path)


__all__ = [
    "UploadedFileProtocol",
    "persist_uploaded_file",
    "cleanup_temp_files",
]
