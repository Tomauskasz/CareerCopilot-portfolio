"""Standalone Streamlit renderer for keyword placement planning."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterable

import streamlit as st

from ai_cv_assistant.schemas.keyword_planner import (
    KeywordCoverageStatus,
    KeywordPlacementItem,
    KeywordPlacementPlanResult,
)
from ai_cv_assistant.ui.render.cards import render_match_card
from ai_cv_assistant.ui.render.primitives import render_section_intro

_STATUS_LABELS = OrderedDict(
    [
        ("unsupported_to_add", "Do Not Add Yet"),
        ("missing_supportable", "Supportable Gaps"),
        ("weak", "Weak Coverage"),
        ("covered", "Covered Keywords"),
    ]
)
_STATUS_ORDER = {status: index for index, status in enumerate(_STATUS_LABELS)}
_IMPORTANCE_ORDER = {"high": 0, "medium": 1, "low": 2}
_STATUS_TONES = {
    "unsupported_to_add": "danger",
    "missing_supportable": "warn",
    "weak": "accent",
    "covered": "good",
}


def sort_keyword_placement_items(
    items: Iterable[KeywordPlacementItem],
) -> list[KeywordPlacementItem]:
    """Sort planner items by action priority, then by keyword."""

    return sorted(
        items,
        key=lambda item: (
            _STATUS_ORDER[item.coverage_status],
            _IMPORTANCE_ORDER[item.importance],
            item.keyword.casefold(),
        ),
    )


def filter_keyword_placement_items(
    items: Iterable[KeywordPlacementItem],
    *,
    include_covered: bool = True,
) -> list[KeywordPlacementItem]:
    """Return the items that should be shown for the current display mode."""

    filtered = list(items)
    if not include_covered:
        filtered = [item for item in filtered if item.coverage_status != "covered"]
    return sort_keyword_placement_items(filtered)


def group_keyword_placement_items(
    items: Iterable[KeywordPlacementItem],
) -> OrderedDict[KeywordCoverageStatus, list[KeywordPlacementItem]]:
    """Group planner items by coverage status in display order."""

    groups: OrderedDict[KeywordCoverageStatus, list[KeywordPlacementItem]] = OrderedDict(
        (status, []) for status in _STATUS_LABELS
    )
    for item in sort_keyword_placement_items(items):
        groups[item.coverage_status].append(item)
    return groups


def visible_keyword_placement_groups(
    items: Iterable[KeywordPlacementItem],
) -> list[tuple[KeywordCoverageStatus, str, list[KeywordPlacementItem]]]:
    """Return non-empty planner groups with display labels."""

    groups = group_keyword_placement_items(items)
    return [
        (status, _STATUS_LABELS[status], grouped_items)
        for status, grouped_items in groups.items()
        if grouped_items
    ]


def build_keyword_placement_warning(plan: KeywordPlacementPlanResult) -> str | None:
    """Return the advisory warning banner text for unsafe keyword additions."""

    unsupported_count = sum(
        1 for item in plan.items if item.coverage_status == "unsupported_to_add"
    )
    supportable_count = sum(
        1 for item in plan.items if item.coverage_status == "missing_supportable"
    )
    if unsupported_count:
        pronoun = "it" if unsupported_count == 1 else "them"
        return (
            f"{unsupported_count} keyword{'s' if unsupported_count != 1 else ''} should stay out unless "
            f"the CV can prove {pronoun} with real evidence."
        )
    if supportable_count:
        return (
            f"{supportable_count} keyword{'s' if supportable_count != 1 else ''} look supportable, but "
            "they still need evidence-first wording."
        )
    return None


def _keyword_card_tone(item: KeywordPlacementItem) -> str:
    return _STATUS_TONES.get(item.coverage_status, "accent")


def _keyword_card_body(item: KeywordPlacementItem) -> str:
    parts = [item.why_it_matters, item.suggested_direction]
    if item.caution_note:
        parts.append(f"Caution: {item.caution_note}")
    return "\n\n".join(part for part in parts if part)


def _keyword_card_meta(item: KeywordPlacementItem) -> str | None:
    recommended_sections = ", ".join(target.section for target in item.recommended_sections)
    if not recommended_sections:
        return None
    return f"Recommended sections: {recommended_sections}"


def render_keyword_placement_section(
    plan: KeywordPlacementPlanResult | None,
    *,
    include_covered: bool = True,
) -> None:
    """Render keyword placement guidance as a standalone Streamlit section."""

    if plan is None:
        st.info("No keyword placement plan is available.")
        return

    render_section_intro("Keyword Planner", subtitle=plan.overview)
    warning_text = build_keyword_placement_warning(plan)
    if warning_text:
        st.warning(warning_text)

    visible_items = filter_keyword_placement_items(plan.items, include_covered=include_covered)
    if not visible_items:
        st.caption("No keyword placement items match the current filter.")
        return

    for _status, label, items in visible_keyword_placement_groups(visible_items):
        with st.expander(f"{label} ({len(items)})", expanded=False):
            for item in items:
                render_match_card(
                    item.keyword,
                    _keyword_card_body(item),
                    badge=f"{item.importance.title()} priority",
                    tone=_keyword_card_tone(item),
                    meta=_keyword_card_meta(item),
                    evidence=item.grounded_evidence,
                )


__all__ = [
    "build_keyword_placement_warning",
    "filter_keyword_placement_items",
    "group_keyword_placement_items",
    "render_keyword_placement_section",
    "sort_keyword_placement_items",
    "visible_keyword_placement_groups",
]
