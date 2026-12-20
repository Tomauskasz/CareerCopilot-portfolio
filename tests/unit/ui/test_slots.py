from __future__ import annotations

from collections.abc import Iterable

from tests.support.ui_result_support import build_analysis_result

from ai_cv_assistant.ui.render import (
    ReviewWorkspaceExtensionContext,
    ReviewWorkspaceExtensionSlot,
    iter_review_workspace_slots,
    register_review_workspace_slot,
)


def test_register_review_workspace_slot_appends_new_slot() -> None:
    def render_panel(context: ReviewWorkspaceExtensionContext) -> None:
        del context

    slot = ReviewWorkspaceExtensionSlot(name="extra-panel", renderer=render_panel, order=20)

    registered = register_review_workspace_slot((), slot)

    assert registered == (slot,)


def test_register_review_workspace_slot_replaces_same_named_slot() -> None:
    first_calls: list[str] = []
    second_calls: list[str] = []

    def first_renderer(context: ReviewWorkspaceExtensionContext) -> None:
        first_calls.append(context.flow_label)

    def second_renderer(context: ReviewWorkspaceExtensionContext) -> None:
        second_calls.append(context.flow_label)

    original = ReviewWorkspaceExtensionSlot(name="extra-panel", renderer=first_renderer, order=10)
    replacement = ReviewWorkspaceExtensionSlot(
        name="extra-panel",
        renderer=second_renderer,
        order=5,
    )

    registered = register_review_workspace_slot((original,), replacement)
    context = ReviewWorkspaceExtensionContext(
        result=build_analysis_result(),
        flow_label="Full Review",
    )

    assert registered == (replacement,)
    registered[0].renderer(context)
    assert first_calls == []
    assert second_calls == ["Full Review"]


def test_iter_review_workspace_slots_orders_by_order_then_name() -> None:
    slots = (
        ReviewWorkspaceExtensionSlot(name="zebra", renderer=_noop_renderer, order=20),
        ReviewWorkspaceExtensionSlot(name="alpha", renderer=_noop_renderer, order=10),
        ReviewWorkspaceExtensionSlot(name="beta", renderer=_noop_renderer, order=10),
    )

    ordered = list(iter_review_workspace_slots(slots))

    assert [slot.name for slot in ordered] == ["alpha", "beta", "zebra"]


def test_iter_review_workspace_slots_accepts_any_iterable() -> None:
    slots = [ReviewWorkspaceExtensionSlot(name="panel", renderer=_noop_renderer)]

    ordered = list(iter_review_workspace_slots(_yield_slots(slots)))

    assert ordered == slots


def _yield_slots(
    slots: Iterable[ReviewWorkspaceExtensionSlot],
) -> Iterable[ReviewWorkspaceExtensionSlot]:
    yield from slots


def _noop_renderer(context: ReviewWorkspaceExtensionContext) -> None:
    del context
