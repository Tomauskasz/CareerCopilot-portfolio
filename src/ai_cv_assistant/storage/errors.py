"""Typed error hierarchy for storage-layer failures."""


class StorageError(Exception):
    """Base exception for storage-layer failures."""


class SessionStoreError(StorageError):
    """Raised when session persistence operations fail."""


class SessionNotFoundError(SessionStoreError):
    """Raised when a requested session does not exist."""


class SessionOwnershipError(SessionStoreError):
    """Raised when a session mutation is attempted by a superseded run."""


class RunStoreError(StorageError):
    """Raised when run metadata persistence operations fail."""


class RunNotFoundError(RunStoreError):
    """Raised when a requested run record does not exist."""


class ArtifactStoreError(StorageError):
    """Raised when artifact persistence operations fail."""


class ArtifactNotFoundError(ArtifactStoreError):
    """Raised when a requested artifact does not exist."""


__all__ = [
    "ArtifactNotFoundError",
    "ArtifactStoreError",
    "RunNotFoundError",
    "RunStoreError",
    "SessionNotFoundError",
    "SessionOwnershipError",
    "SessionStoreError",
    "StorageError",
]
