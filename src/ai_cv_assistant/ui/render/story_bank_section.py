"""Rendering helpers for grounded story-bank results."""

from __future__ import annotations

import html
from collections import OrderedDict
from collections.abc import Iterable, Sequence

import streamlit as st

from ai_cv_assistant.schemas.story_bank import StoryBankResult, StoryCard, StoryEvidenceReference
from ai_cv_assistant.ui.render.primitives import render_section_intro


def filter_story_cards(
    cards: Sequence[StoryCard],
    *,
    use_case: str | None = None,
    theme: str | None = None,
) -> list[StoryCard]:
    """Return story cards filtered by optional use case and theme."""

    filtered = list(cards)
    if use_case is not None:
        filtered = [card for card in filtered if use_case in card.best_use_cases]
    if theme is not None:
        filtered = [card for card in filtered if card.theme == theme]
    return filtered


def group_story_cards_by_theme(cards: Sequence[StoryCard]) -> OrderedDict[str, list[StoryCard]]:
    """Group story cards by theme while preserving original order."""

    grouped: OrderedDict[str, list[StoryCard]] = OrderedDict()
    for card in cards:
        grouped.setdefault(card.theme, []).append(card)
    return grouped


def format_story_evidence(evidence_refs: Sequence[StoryEvidenceReference]) -> list[str]:
    """Format evidence anchors for display."""

    formatted: list[str] = []
    seen: set[str] = set()
    for evidence_ref in evidence_refs:
        label = evidence_ref.source_label or evidence_ref.source_type.replace("_", " ")
        item = f"{label}: {evidence_ref.excerpt}"
        if item in seen:
            continue
        seen.add(item)
        formatted.append(item)
    return formatted


def story_card_keywords(card: StoryCard) -> list[str]:
    """Return display keywords drawn from supported skills and requirements."""

    keywords = [*card.skills_supported, *card.requirements_supported]
    deduped: list[str] = []
    seen: set[str] = set()
    for keyword in keywords:
        normalized = keyword.casefold()
        if normalized in seen:
            continue
        seen.add(normalized)
        deduped.append(keyword)
    return deduped


def render_story_bank_section(
    result: StoryBankResult,
    *,
    selected_use_case: str | None = None,
) -> None:
    """Render a story-bank section with grouped grounded cards."""

    cards = filter_story_cards(result.cards, use_case=selected_use_case)
    render_section_intro(
        "Story Bank",
        eyebrow="Reusable evidence",
        subtitle="Grounded stories by theme.",
    )
    st.markdown(result.overview)
    if not cards:
        st.caption("No grounded story cards match the current filter.")
        return

    for theme, themed_cards in group_story_cards_by_theme(cards).items():
        with st.expander(f"{theme} ({len(themed_cards)})", expanded=False):
            for _card_index, card in enumerate(themed_cards):
                with st.expander(card.title, expanded=False):
                    _render_story_card(card)


def _render_story_card(card: StoryCard) -> None:
    st.markdown(card.summary)
    if card.confidence_note:
        st.caption(card.confidence_note)

    with st.expander("Details", expanded=False):
        _render_star_block(card)

        keywords = story_card_keywords(card)
        if keywords:
            st.caption("Keywords: " + " | ".join(keywords))

        st.caption(
            "Use when: "
            + " | ".join(use_case.replace("_", " ") for use_case in card.best_use_cases)
        )

        st.markdown("**Proof**")
        st.markdown(
            _evidence_list_markup(format_story_evidence(card.source_evidence)),
            unsafe_allow_html=True,
        )


def _render_star_block(card: StoryCard) -> None:
    entries = [
        ("Situation", card.star.situation),
        ("Task", card.star.task),
        ("Action", card.star.action),
        ("Result", card.star.result),
    ]
    populated_entries = [(label, value) for label, value in entries if value]
    if not populated_entries:
        return
    st.markdown("**STAR**")
    for label, value in populated_entries:
        st.markdown(f"**{label}:** {value}")


def _evidence_list_markup(items: Iterable[str]) -> str:
    list_items = "".join(f"<li>{html.escape(item)}</li>" for item in items)
    return f"<ul class='cc-list'>{list_items}</ul>"


__all__ = [
    "filter_story_cards",
    "format_story_evidence",
    "group_story_cards_by_theme",
    "render_story_bank_section",
    "story_card_keywords",
]
