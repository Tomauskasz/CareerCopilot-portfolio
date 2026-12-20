"""Core rendering primitives for the CareerCopilot UI."""

from __future__ import annotations

import html
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TypeAlias

import streamlit as st

from ai_cv_assistant.ui.styles.base import (
    ACTION_BAND_INNER_KEY,
    ACTION_BAND_KEY,
    ACTION_BAND_NARROW_KEY,
    ARTIFACT_EXPORTS_PANEL_KEY,
    ARTIFACT_SOURCES_PANEL_KEY,
    ARTIFACTS_REGION_KEY,
    COVER_LETTER_RERUN_ACTION_KEY,
    COVER_LETTER_WRAPPER_KEY,
    OVERVIEW_MAIN_KEY,
    OVERVIEW_RAIL_KEY,
    OVERVIEW_SHELL_KEY,
    RESULT_EDITORIAL_REGION_KEYS,
    SETUP_EDITORIAL_REGION_KEYS,
    SETUP_LEAD_KEY,
    SETUP_MAIN_KEY,
    SETUP_MAIN_NARROW_KEY,
    SETUP_RAIL_KEY,
    SETUP_SHELL_KEY,
    WARNING_REGION_KEY,
    streamlit_key_selector,
)

MetricValue: TypeAlias = str | int | float

RICH_COPY_PARAGRAPH_CLASS = "cc-rich-copy__paragraph"
RICH_COPY_PARAGRAPH_LEAD_CLASS = "cc-rich-copy__paragraph--lead"


@dataclass(frozen=True, slots=True)
class BriefSectionConfig:
    """Configuration for a brief section header."""

    label: str
    eyebrow: str
    summary: str | None
    verdict: str | None
    verdict_tone: str
    renderer: Callable[[], None]


BRIEF_SECTION_TITLE_CLASS = "cc-brief-section__title"
RICH_COPY_LEAD_BOUNDARY_RE = re.compile(r"[.!?](?:[\"'\)\]]+)?\s+")


# =============================================================================
# STYLE INJECTION
# =============================================================================


def inject_styles() -> None:
    """Apply the shared adaptive theme to the Streamlit app."""
    from ai_cv_assistant.ui.styles import inject_styles as _inject_styles

    _inject_styles()


# =============================================================================
# CORE RENDERING FUNCTIONS
# =============================================================================
def render_workspace_header(
    title: str,
    subtitle: str,
) -> None:
    """Render the compact workspace header."""

    st.markdown(
        (
            '<div class="cc-header-offset" aria-hidden="true"></div>'
            '<section class="cc-shell cc-animate-in">'
            '<div class="cc-shell__content">'
            '<div class="cc-shell__eyebrow">Guided Application Coach</div>'
            f'<h1 class="cc-shell__title">{html.escape(title)}</h1>'
            f'<p class="cc-shell__subtitle">{html.escape(subtitle)}</p>'
            '<div class="cc-chip-row">'
            '<span class="cc-chip">One CV, one role</span>'
            '<span class="cc-chip">Grounded guidance</span>'
            "</div>"
            "</div>"
            "</section>"
            '<div class="cc-shell-spacer" aria-hidden="true"></div>'
        ),
        unsafe_allow_html=True,
    )


def render_section_intro(
    title: str,
    *,
    eyebrow: str | None = None,
    subtitle: str | None = None,
) -> None:
    """Render a top-level section heading with consistent hierarchy."""

    eyebrow_html = (
        f'<div class="cc-section-intro__eyebrow">{html.escape(eyebrow)}</div>' if eyebrow else ""
    )
    subtitle_html = (
        f'<p class="cc-section-intro__subtitle">{html.escape(subtitle)}</p>' if subtitle else ""
    )
    st.markdown(
        (
            f'<div class="cc-section-intro">'
            f"{eyebrow_html}"
            f'<h2 class="cc-section-intro__title">{html.escape(title)}</h2>'
            f"{subtitle_html}"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def render_subsection_heading(
    title: str,
    *,
    eyebrow: str | None = None,
    align: str = "start",
) -> None:
    """Render a compact subsection heading with consistent spacing."""

    alignment_class = " cc-subsection-heading--center" if align == "center" else ""
    eyebrow_html = (
        f'<div class="cc-subsection-heading__eyebrow">{html.escape(eyebrow)}</div>'
        if eyebrow
        else ""
    )
    st.markdown(
        (
            f'<section class="cc-subsection-heading{alignment_class}">'
            f"{eyebrow_html}"
            f'<h3 class="cc-subsection-heading__title">{html.escape(title)}</h3>'
            "</section>"
        ),
        unsafe_allow_html=True,
    )


def _normalized_unique_items(items: Sequence[str]) -> list[str]:
    normalized_items: list[str] = []
    for item in items:
        cleaned = item.strip()
        if cleaned and cleaned not in normalized_items:
            normalized_items.append(cleaned)
    return normalized_items


def render_text_label(text: str) -> None:
    """Render a small uppercase label without introducing heading weight."""

    st.markdown(
        f'<div class="cc-finding-card__label">{html.escape(text)}</div>',
        unsafe_allow_html=True,
    )


def render_tag_list(items: Sequence[str], *, tone: str = "muted") -> None:
    """Render compact inline tags."""

    normalized_items = _normalized_unique_items(items)

    if not normalized_items:
        st.caption("No items generated for this section.")
        return

    safe_tone = tone if tone in {"good", "warn", "muted"} else "muted"
    tags_html = "".join(
        f'<span class="cc-tag cc-tag--{safe_tone}">{html.escape(item)}</span>'
        for item in normalized_items
    )
    st.markdown(f'<div class="cc-tag-row">{tags_html}</div>', unsafe_allow_html=True)


def render_bullet_list(items: Sequence[str], *, muted: bool = False) -> None:
    """Render a short editorial bullet list for sentence-like content."""

    normalized_items = [item.strip() for item in items if item.strip()]
    if not normalized_items:
        st.caption("No items generated for this section.")
        return

    muted_class = " cc-list--muted" if muted else ""
    st.markdown(
        f"<ul class='cc-list{muted_class}'>"
        + "".join(f"<li>{html.escape(item)}</li>" for item in normalized_items)
        + "</ul>",
        unsafe_allow_html=True,
    )


def _render_guidance_block(
    title: str,
    body_html: str,
    *,
    tone: str,
    eyebrow: str | None = None,
    align: str = "start",
    quiet: bool = False,
    class_name: str | None = None,
) -> None:
    safe_tone = tone if tone in {"warn", "advice", "support"} else "advice"
    align_class = " cc-guidance--center" if align == "center" else ""
    quiet_class = " cc-guidance--quiet" if quiet else ""
    custom_class = f" {class_name.strip()}" if class_name and class_name.strip() else ""
    eyebrow_html = (
        f'<div class="cc-guidance__eyebrow">{html.escape(eyebrow)}</div>' if eyebrow else ""
    )
    st.markdown(
        (
            f'<section class="cc-guidance cc-guidance--{safe_tone}{align_class}{quiet_class}{custom_class}">'
            '<div class="cc-guidance__header">'
            f"{eyebrow_html}"
            f'<h3 class="cc-guidance__title">{html.escape(title)}</h3>'
            "</div>"
            f"{body_html}"
            "</section>"
        ),
        unsafe_allow_html=True,
    )


def render_guidance_list(
    title: str,
    items: Sequence[str],
    *,
    tone: str = "advice",
    eyebrow: str | None = None,
    quiet: bool = False,
    class_name: str | None = None,
) -> None:
    """Render a high-signal guidance list with stronger section framing."""

    normalized_items = _normalized_unique_items(items)
    if not normalized_items:
        st.caption("No items generated for this section.")
        return

    body_html = (
        "<ul class='cc-guidance__list'>"
        + "".join(f"<li>{html.escape(item)}</li>" for item in normalized_items)
        + "</ul>"
    )
    _render_guidance_block(
        title,
        body_html,
        tone=tone,
        eyebrow=eyebrow,
        quiet=quiet,
        class_name=class_name,
    )


def render_guidance_details(
    title: str,
    items: Sequence[str],
    *,
    tone: str = "support",
    eyebrow: str | None = None,
    quiet: bool = False,
) -> None:
    """Render a high-signal detail stack without bullet markers."""

    normalized_items = _normalized_unique_items(items)
    if not normalized_items:
        st.caption("No items generated for this section.")
        return

    body_html = (
        "<div class='cc-guidance__details'>"
        + "".join(
            f"<p class='cc-guidance__detail'>{html.escape(item)}</p>" for item in normalized_items
        )
        + "</div>"
    )
    _render_guidance_block(title, body_html, tone=tone, eyebrow=eyebrow, quiet=quiet)


def render_guidance_tags(
    title: str,
    items: Sequence[str],
    *,
    tone: str = "warn",
    eyebrow: str | None = None,
    align: str = "start",
    empty_message: str | None = None,
) -> None:
    """Render a high-signal guidance section that keeps short items as pills."""

    normalized_items = _normalized_unique_items(items)
    if not normalized_items:
        st.caption(empty_message or "No items generated for this section.")
        return

    tag_tone_map = {"warn": "marginal", "advice": "muted", "support": "good"}
    tag_tone = tag_tone_map.get(tone, "muted")
    align_class = " cc-guidance__tags--center" if align == "center" else ""
    body_html = (
        f"<div class='cc-guidance__tags{align_class}'>"
        + "".join(
            f'<span class="cc-tag cc-tag--{tag_tone}">{html.escape(item)}</span>'
            for item in normalized_items
        )
        + "</div>"
    )
    _render_guidance_block(title, body_html, tone=tone, eyebrow=eyebrow, align=align)


def render_contact_card(title: str, items: Sequence[str]) -> None:
    """Render a distinct compact contact card for profile details."""

    normalized_items = _normalized_unique_items(items)
    if not normalized_items:
        st.caption("No items generated for this section.")
        return

    body_html = "".join(
        f'<p class="cc-contact-card__item">{html.escape(item)}</p>' for item in normalized_items
    )
    st.markdown(
        (
            '<section class="cc-contact-card">'
            '<div class="cc-contact-card__eyebrow">Profile reach</div>'
            f'<h3 class="cc-contact-card__title">{html.escape(title)}</h3>'
            f'<div class="cc-contact-card__body">{body_html}</div>'
            "</section>"
        ),
        unsafe_allow_html=True,
    )


def render_inline_note(message: str, *, tone: str = "accent") -> None:
    """Render a lightweight emphasis note with a semantic tone."""

    tone_map = {
        "accent": "",
        "warn": "marginal",
        "danger": "critical",
        "exceptional": "exceptional",
        "excellent": "excellent",
        "strong": "strong",
        "good": "good",
        "fair": "fair",
        "marginal": "marginal",
        "poor": "poor",
        "critical": "critical",
        "all-clear": "all-clear",
        "minor": "minor",
        "light-review": "light-review",
        "review": "review",
        "concerns": "concerns",
        "significant": "significant",
        "block": "block",
    }
    safe_tone = tone_map.get(tone, "")
    tone_suffix = "" if not safe_tone else f" cc-inline-note--{safe_tone}"
    st.markdown(
        f'<div class="cc-inline-note{tone_suffix}">{html.escape(message)}</div>',
        unsafe_allow_html=True,
    )


def render_rich_copy(content: str, *, muted: bool = False) -> None:
    """Render paragraph-based body copy with consistent spacing and line length."""

    paragraphs = [segment.strip() for segment in content.split("\n\n") if segment.strip()]
    if not paragraphs:
        return

    tone_class = " cc-rich-copy--muted" if muted else ""
    rendered_paragraphs: list[str] = []
    for index, paragraph in enumerate(paragraphs):
        accent_lead = index == 0 and not muted
        paragraph_class = RICH_COPY_PARAGRAPH_CLASS
        if accent_lead:
            paragraph_class = f"{paragraph_class} {RICH_COPY_PARAGRAPH_LEAD_CLASS}"
        rendered_paragraphs.append(
            f'<p class="{paragraph_class}">'
            f"{_render_rich_copy_paragraph(paragraph, accent_lead=accent_lead)}</p>"
        )

    st.markdown(
        "<div class='cc-rich-copy" + tone_class + "'>" + "".join(rendered_paragraphs) + "</div>",
        unsafe_allow_html=True,
    )


def _render_rich_copy_paragraph(paragraph: str, *, accent_lead: bool) -> str:
    if not accent_lead:
        return html.escape(paragraph)

    lead, remainder = _split_rich_copy_lead(paragraph)
    if not lead:
        return html.escape(paragraph)

    return f'<span class="cc-rich-copy__lead">{html.escape(lead)}</span>{html.escape(remainder)}'


def _split_rich_copy_lead(paragraph: str) -> tuple[str, str]:
    boundary = RICH_COPY_LEAD_BOUNDARY_RE.search(paragraph)
    if boundary is None:
        return paragraph, ""

    split_index = boundary.end()
    return paragraph[:split_index], paragraph[split_index:]


def render_detail_list(items: Sequence[str]) -> None:
    """Render compact detail rows with a cleaner vertical rhythm."""

    if not items:
        return

    st.markdown(
        "<div class='cc-detail-list'>"
        + "".join(
            f"<p class='cc-detail-list__item'>{html.escape(item)}</p>" for item in items if item
        )
        + "</div>",
        unsafe_allow_html=True,
    )


def render_metric_row(items: Sequence[tuple[str, MetricValue]]) -> None:
    """Render a consistent metric strip for summary counts and scores."""

    if not items:
        return

    metrics_html = "".join(
        (
            '<div class="cc-metric cc-animate-in">'
            f'<span class="cc-metric__label">{html.escape(label)}</span>'
            f'<p class="cc-metric__value">{html.escape(str(value))}</p>'
            "</div>"
        )
        for label, value in items
    )
    st.markdown(
        f'<section class="cc-metric-grid cc-animate-in">{metrics_html}</section>',
        unsafe_allow_html=True,
    )


def render_brief_section_header(section: BriefSectionConfig, *, index: int) -> None:
    """Render the heading block for a detailed briefing section."""

    safe_tone = (
        section.verdict_tone
        if section.verdict_tone in {"accent", "good", "warn", "danger"}
        else "accent"
    )
    delay_class = f" cc-animate-in--delay-{min(index, 6)}"
    verdict_html = (
        '<span class="cc-brief-section__verdict '
        f'cc-brief-section__verdict--{safe_tone}">{html.escape(section.verdict)}</span>'
        if section.verdict
        else ""
    )
    summary_html = (
        f'<p class="cc-brief-section__summary">{html.escape(section.summary)}</p>'
        if section.summary
        else ""
    )
    st.markdown(
        (
            f'<section class="cc-brief-section cc-animate-in{delay_class}">'
            '<div class="cc-brief-section__eyebrow">'
            f'<span class="cc-brief-section__step">Step {index:02d}</span>'
            "</div>"
            '<div class="cc-brief-section__header">'
            f'<h2 class="{BRIEF_SECTION_TITLE_CLASS}">{html.escape(section.label)}</h2>'
            f"{verdict_html}"
            "</div>"
            f"{summary_html}"
            "</section>"
        ),
        unsafe_allow_html=True,
    )


def render_brief_divider() -> None:
    """Render a subtle divider between briefing sections."""

    st.markdown(
        '<div class="cc-brief-divider cc-animate-in" aria-hidden="true"></div>',
        unsafe_allow_html=True,
    )


__all__ = [
    "BriefSectionConfig",
    "MetricValue",
    "SETUP_SHELL_KEY",
    "SETUP_LEAD_KEY",
    "SETUP_MAIN_KEY",
    "SETUP_MAIN_NARROW_KEY",
    "SETUP_RAIL_KEY",
    "ACTION_BAND_KEY",
    "ACTION_BAND_NARROW_KEY",
    "ACTION_BAND_INNER_KEY",
    "ARTIFACT_EXPORTS_PANEL_KEY",
    "COVER_LETTER_RERUN_ACTION_KEY",
    "COVER_LETTER_WRAPPER_KEY",
    "OVERVIEW_SHELL_KEY",
    "OVERVIEW_MAIN_KEY",
    "OVERVIEW_RAIL_KEY",
    "WARNING_REGION_KEY",
    "ARTIFACTS_REGION_KEY",
    "ARTIFACT_SOURCES_PANEL_KEY",
    "SETUP_EDITORIAL_REGION_KEYS",
    "RESULT_EDITORIAL_REGION_KEYS",
    "BRIEF_SECTION_TITLE_CLASS",
    "inject_styles",
    "streamlit_key_selector",
    "render_workspace_header",
    "render_section_intro",
    "render_subsection_heading",
    "render_text_label",
    "render_tag_list",
    "render_bullet_list",
    "render_guidance_list",
    "render_guidance_details",
    "render_guidance_tags",
    "render_contact_card",
    "render_inline_note",
    "render_rich_copy",
    "render_detail_list",
    "render_metric_row",
    "render_brief_section_header",
    "render_brief_divider",
]
