"""Extension-slot contracts for review workspace rendering."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Protocol

from ai_cv_assistant.orchestrators import AnalysisRunResult


@dataclass(frozen=True)
class ReviewWorkspaceExtensionContext:
    """Stable context passed to review workspace extension renderers."""

    result: AnalysisRunResult
    flow_label: str


class ReviewWorkspaceExtensionRenderer(Protocol):
    """Callable contract for rendering an extra review workspace panel."""

    def __call__(self, context: ReviewWorkspaceExtensionContext) -> None:
        """Render an extension panel for the current workspace context."""


@dataclass(frozen=True)
class ReviewWorkspaceExtensionSlot:
    """Registered extension panel metadata for the review workspace."""

    name: str
    renderer: ReviewWorkspaceExtensionRenderer
    order: int = 0


def register_review_workspace_slot(
    slots: Iterable[ReviewWorkspaceExtensionSlot],
    slot: ReviewWorkspaceExtensionSlot,
) -> tuple[ReviewWorkspaceExtensionSlot, ...]:
    """Return a new slot collection with one named slot registered."""

    registered = tuple(existing for existing in slots if existing.name != slot.name)
    return (*registered, slot)


def iter_review_workspace_slots(
    slots: Iterable[ReviewWorkspaceExtensionSlot],
) -> Iterator[ReviewWorkspaceExtensionSlot]:
    """Yield slots in stable render order."""

    yield from sorted(slots, key=lambda slot: (slot.order, slot.name))
