"""Local protocol stubs for additive authoring features.

These seams stay outside the orchestrator package so feature services can import
them without triggering orchestrator package initialization.
"""

from typing import Protocol


class EvidenceResolver(Protocol):
    """Resolve best-available source excerpts for generated or suggested text."""

    def resolve(self, text: str, *, limit: int = 3) -> list[str]:
        """Return relevant source excerpts for the supplied text."""
        ...


__all__ = ["EvidenceResolver"]
