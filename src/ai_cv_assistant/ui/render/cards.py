"""Card and component rendering functions for the CareerCopilot UI."""

from __future__ import annotations

import html
import re
from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING

import streamlit as st

from ai_cv_assistant.schemas.cover_letter import ClaimValidationFinding
from ai_cv_assistant.ui.evidence import ResolvedEvidence, finding_anchor_id

if TYPE_CHECKING:
    from ai_cv_assistant.schemas.cover_letter import ClaimValidationArtifactReview
    from ai_cv_assistant.schemas.rewrite import RewriteExample


def render_issue_card(title: str, body: str, *, meta: str, tone: str) -> None:
    """Render an issue/finding card."""
    render_match_card(title, body, badge=meta, tone=tone)


def render_match_card(
    title: str,
    body: str | None,
    *,
    badge: str | None,
    tone: str,
    meta: str | None = None,
    evidence: Sequence[str] | None = None,
    extra_html: str | None = None,
) -> None:
    """Render a match card with badge, metadata, and optional evidence."""
    tone_map = {
        "exceptional": "good",
        "excellent": "good",
        "strong": "good",
        "good": "good",
        "fair": "accent",
        "marginal": "warn",
        "poor": "danger",
        "critical": "danger",
    }
    safe_tone = tone_map.get(
        tone, tone if tone in {"accent", "good", "warn", "danger"} else "accent"
    )
    badge_class = f"cc-match-card__badge cc-match-card__badge--{safe_tone}"
    meta_html = f'<div class="cc-match-card__meta">{html.escape(meta)}</div>' if meta else ""
    body_html = (
        "".join(
            f"<p>{html.escape(paragraph)}</p>"
            for paragraph in body.split("\n\n")
            if paragraph.strip()
        )
        if body
        else ""
    )
    evidence_html = (
        "<ul class='cc-list'>"
        + "".join(f"<li>{html.escape(item)}</li>" for item in evidence)
        + "</ul>"
        if evidence
        else ""
    )
    badge_html = f'<span class="{badge_class}">{html.escape(badge)}</span>' if badge else ""
    st.markdown(
        (
            '<article class="cc-match-card">'
            '<div class="cc-match-card__header">'
            "<div>"
            f'<h4 class="cc-match-card__title">{html.escape(title)}</h4>'
            f"{meta_html}"
            "</div>"
            f"{badge_html}"
            "</div>"
            f"{body_html}"
            f"{evidence_html}"
            f"{extra_html or ''}"
            "</article>"
        ),
        unsafe_allow_html=True,
    )


def highlight_unsupported_text(
    text: str,
    unsupported_findings: Sequence[ClaimValidationFinding] = (),
    *,
    finding_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None = None,
) -> str:
    """Return escaped HTML with exact unsupported snippets highlighted."""

    if not text:
        return ""

    ranges = _unsupported_match_ranges(text, unsupported_findings)
    if not ranges:
        return html.escape(text)

    rendered: list[str] = []
    cursor = 0
    for start, end, finding in ranges:
        rendered.append(html.escape(text[cursor:start]))
        span_markup = f'<span class="cc-unsupported-inline">{html.escape(text[start:end])}</span>'
        anchor_id = (
            finding_anchor_resolver(finding) if finding_anchor_resolver is not None else None
        )
        if anchor_id:
            rendered.append(
                f'<a class="cc-unsupported-jump" href="#{html.escape(anchor_id)}">{span_markup}</a>'
            )
        else:
            rendered.append(span_markup)
        cursor = end
    rendered.append(html.escape(text[cursor:]))
    return "".join(rendered)


def render_letter_document(
    content: str,
    *,
    unsupported_findings: Sequence[ClaimValidationFinding] = (),
    finding_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None = None,
) -> None:
    """Render a cover letter document card."""
    paragraphs = _split_letter_paragraphs(content)
    content_html = "".join(
        f"<p>{highlight_unsupported_text(paragraph, unsupported_findings, finding_anchor_resolver=finding_anchor_resolver)}</p>"
        for paragraph in paragraphs
    )
    st.markdown(
        f'<div class="cc-letter-doc">'
        f'<div class="cc-letter-doc__content">{content_html}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )


def _split_letter_paragraphs(content: str) -> list[str]:
    """Split cover letter content into display paragraphs.

    Prefer explicit blank-line paragraph boundaries, but fall back to single-line blocks
    so salutation/closing structure is still visible when the model returns one newline
    between logical paragraphs.
    """

    normalized = content.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []

    blank_line_paragraphs = [
        segment.strip() for segment in normalized.split("\n\n") if segment.strip()
    ]
    if len(blank_line_paragraphs) > 1:
        return blank_line_paragraphs

    line_paragraphs = [line.strip() for line in normalized.split("\n") if line.strip()]
    if len(line_paragraphs) > 1:
        return line_paragraphs

    return [normalized]


def _unsupported_match_ranges(
    text: str,
    unsupported_findings: Sequence[ClaimValidationFinding],
) -> list[tuple[int, int, ClaimValidationFinding]]:
    snippet_matches = [
        (finding.observed_text.strip(), finding)
        for finding in unsupported_findings
        if finding.observed_text.strip() and finding.observed_text.strip() in text
    ]
    if not snippet_matches:
        return []

    ranges: list[tuple[int, int, ClaimValidationFinding]] = []
    for snippet, finding in sorted(snippet_matches, key=lambda item: len(item[0]), reverse=True):
        for match in re.finditer(re.escape(snippet), text):
            start, end = match.span()
            if any(
                start < existing_end and end > existing_start
                for existing_start, existing_end, _ in ranges
            ):
                continue
            ranges.append((start, end, finding))
    return sorted(ranges, key=lambda item: (item[0], item[1]))


def render_rewrite_example(
    rewrite: RewriteExample,
    *,
    container_key: str | None = None,
    unsupported_findings: Sequence[ClaimValidationFinding] = (),
    finding_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None = None,
) -> None:
    """Render a rewrite example with before/after comparison."""

    if container_key is not None:
        with st.container(key=container_key):
            _render_rewrite_example_body(
                rewrite,
                unsupported_findings=unsupported_findings,
                finding_anchor_resolver=finding_anchor_resolver,
            )
        return

    _render_rewrite_example_body(
        rewrite,
        unsupported_findings=unsupported_findings,
        finding_anchor_resolver=finding_anchor_resolver,
    )


def _render_rewrite_example_body(
    rewrite: RewriteExample,
    *,
    unsupported_findings: Sequence[ClaimValidationFinding] = (),
    finding_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None = None,
) -> None:
    """Render the rewrite before/after pair body."""

    before_col, after_col = st.columns(2, gap="large")
    with before_col:
        st.markdown(
            (
                '<div class="cc-copy-block cc-copy-block--before">'
                '<div class="cc-copy-block__label">Current</div>'
                f'<div class="cc-copy-block__body">{highlight_unsupported_text(rewrite.current_text, unsupported_findings, finding_anchor_resolver=finding_anchor_resolver)}</div>'
                "</div>"
            ),
            unsafe_allow_html=True,
        )
    with after_col:
        st.markdown(
            (
                '<div class="cc-copy-block cc-copy-block--after">'
                '<div class="cc-copy-block__label">Suggested Rewrite</div>'
                f'<div class="cc-copy-block__body">{highlight_unsupported_text(rewrite.rewritten_text, unsupported_findings, finding_anchor_resolver=finding_anchor_resolver)}</div>'
                "</div>"
            ),
            unsafe_allow_html=True,
        )
    if rewrite.rationale:
        from ai_cv_assistant.ui.render.primitives import render_rich_copy

        render_rich_copy(rewrite.rationale, muted=True)


def render_claim_validation_finding(
    finding: ClaimValidationFinding,
    *,
    tone: str,
    finding_type: str,
    index: int,
    is_supported: bool,
    artifact_key: str | None = None,
    source_evidence: Sequence[ResolvedEvidence] = (),
    show_unresolved_evidence: bool = False,
    generated_text_anchor_id: str | None = None,
    source_text_anchor_id: str | None = None,
) -> None:
    """Render a claim validation finding card."""
    safe_tone = tone if tone in {"good", "warn"} else "warn"
    label = _generate_finding_label(
        finding_type,
        index,
        finding.reason,
        finding.location,
        finding.safer_rewrite is not None,
        is_supported,
    )
    card_anchor_id = finding_anchor_id(artifact_key, finding) if artifact_key is not None else None
    article_id = f' id="{html.escape(card_anchor_id)}"' if card_anchor_id else ""
    markup = "".join(
        (
            '<div class="cc-finding-stack">',
            f'<article class="cc-finding-dossier cc-finding-dossier--{safe_tone}"{article_id}>',
            _finding_verdict_markup(
                label,
                finding,
                generated_text_anchor_id,
                source_text_anchor_id,
            ),
            _rewrite_guidance_markup(finding, is_supported=is_supported),
            _source_evidence_panel_markup(
                source_evidence,
                show_unresolved_evidence=show_unresolved_evidence,
            ),
            "</article>",
            "</div>",
        )
    )
    st.markdown(markup, unsafe_allow_html=True)


def render_claim_validation_artifact_review(
    label: str,
    review: ClaimValidationArtifactReview,
    *,
    artifact_key: str | None = None,
    supported_findings: Sequence[ClaimValidationFinding] | None = None,
    unsupported_findings: Sequence[ClaimValidationFinding] | None = None,
    evidence_lookup: Mapping[str, Sequence[ResolvedEvidence]] | None = None,
    generated_text_anchor_id: str | None = None,
    source_text_anchor_id: str | None = None,
    show_unresolved_evidence: bool = False,
) -> None:
    """Render a claim validation artifact review section."""
    from ai_cv_assistant.ui.render.primitives import (
        render_rich_copy,
        render_subsection_heading,
        render_text_label,
    )

    render_subsection_heading(label)
    render_rich_copy(review.summary)

    visible_supported = list(
        review.supported_findings if supported_findings is None else supported_findings
    )
    visible_unsupported = list(
        review.unsupported_findings if unsupported_findings is None else unsupported_findings
    )

    if visible_supported:
        render_text_label("Supported lines")
        for i, finding in enumerate(visible_supported, 1):
            evidence_key = (
                finding_anchor_id(artifact_key, finding) if artifact_key is not None else ""
            )
            render_claim_validation_finding(
                finding,
                tone="good",
                finding_type="Statement",
                index=i,
                is_supported=True,
                artifact_key=artifact_key,
                source_evidence=tuple((evidence_lookup or {}).get(evidence_key, ())),
                show_unresolved_evidence=show_unresolved_evidence,
                generated_text_anchor_id=generated_text_anchor_id,
                source_text_anchor_id=source_text_anchor_id,
            )

    if visible_unsupported:
        render_text_label("Needs proof")
        for i, finding in enumerate(visible_unsupported, 1):
            evidence_key = (
                finding_anchor_id(artifact_key, finding) if artifact_key is not None else ""
            )
            render_claim_validation_finding(
                finding,
                tone="warn",
                finding_type="Claim",
                index=i,
                is_supported=False,
                artifact_key=artifact_key,
                source_evidence=tuple((evidence_lookup or {}).get(evidence_key, ())),
                show_unresolved_evidence=show_unresolved_evidence,
                generated_text_anchor_id=generated_text_anchor_id,
                source_text_anchor_id=source_text_anchor_id,
            )


def _jump_links_markup(
    generated_text_anchor_id: str | None,
    source_text_anchor_id: str | None,
) -> str:
    links: list[str] = []
    if generated_text_anchor_id:
        links.append(
            f'<a href="#{html.escape(generated_text_anchor_id)}">Jump to generated text</a>'
        )
    if source_text_anchor_id:
        links.append(f'<a href="#{html.escape(source_text_anchor_id)}">Jump to source text</a>')
    if not links:
        return ""
    return '<p class="cc-finding-dossier__actions">' + " | ".join(links) + "</p>"


def _finding_verdict_markup(
    label: str,
    finding: ClaimValidationFinding,
    generated_text_anchor_id: str | None,
    source_text_anchor_id: str | None,
) -> str:
    """Render the verdict pane for a claim validation finding."""

    return (
        '<section class="cc-finding-dossier__pane cc-finding-dossier__pane--verdict">'
        f'<div class="cc-finding-dossier__label">{html.escape(label)}</div>'
        f'<p class="cc-finding-dossier__quote">{html.escape(finding.observed_text)}</p>'
        f'<p class="cc-finding-dossier__reason">{html.escape(finding.reason)}</p>'
        f"{_jump_links_markup(generated_text_anchor_id, source_text_anchor_id)}"
        "</section>"
    )


def _rewrite_guidance_markup(
    finding: ClaimValidationFinding,
    *,
    is_supported: bool,
) -> str:
    """Render the rewrite pane for a claim validation finding."""

    if finding.safer_rewrite is not None:
        guidance_label = "Safer option"
        guidance_body = finding.safer_rewrite
    elif is_supported:
        guidance_label = "Rewrite guidance"
        guidance_body = (
            "No rewrite needed. Keep the line, but tighten it if you want a shorter claim."
        )
    else:
        guidance_label = "Rewrite guidance"
        guidance_body = (
            "No safer rewrite was suggested. Rework the claim until it matches the evidence."
        )

    return (
        '<section class="cc-finding-dossier__pane cc-finding-dossier__pane--rewrite">'
        f'<div class="cc-finding-dossier__section-label">{html.escape(guidance_label)}</div>'
        f'<p class="cc-finding-dossier__rewrite">{html.escape(guidance_body)}</p>'
        "</section>"
    )


def _source_evidence_panel_markup(
    source_evidence: Sequence[ResolvedEvidence],
    *,
    show_unresolved_evidence: bool,
) -> str:
    """Render the evidence pane for a claim validation finding."""

    if not source_evidence and not show_unresolved_evidence:
        return ""
    cards: list[str] = []
    for evidence in source_evidence:
        label = evidence.source_label or evidence.source_type.replace("_", " ").title()
        reason = evidence.match_reason or "Best available source evidence."
        cards.append(
            '<article class="cc-finding-dossier__evidence-item">'
            f'<div class="cc-finding-dossier__evidence-label">{html.escape(label)}</div>'
            f'<p class="cc-finding-dossier__evidence-reason">{html.escape(reason)}</p>'
            f'<p class="cc-finding-dossier__evidence-quote">{html.escape(evidence.excerpt)}</p>'
            "</article>"
        )
    if not cards:
        cards.append(
            '<p class="cc-finding-dossier__evidence-empty">'
            "Could not resolve source evidence automatically. Check the source text panel below."
            "</p>"
        )
    return (
        '<section class="cc-finding-dossier__pane cc-finding-dossier__pane--evidence">'
        '<div class="cc-finding-dossier__section-label">Source evidence</div>'
        '<div class="cc-finding-dossier__evidence-list">' + "".join(cards) + "</div>" + "</section>"
    )


def _generate_finding_label(
    finding_type: str,
    index: int,
    reason: str,
    location: str,
    has_safer_rewrite: bool,
    is_supported: bool,
) -> str:
    """Generate human-readable label for a claim validation finding."""

    _ = finding_type, reason
    context = _extract_location_context(location)
    label = "Supported" if is_supported else "Needs proof"
    if context:
        label = f"{label} · {context}"
    if has_safer_rewrite:
        label += " · Safer option available"
    return f"{label} {index}"


def _extract_location_context(location: str) -> str:
    """Extract contextual hint from location string."""

    location_lower = location.lower()

    context_mapping = [
        (("opening", "greeting"), "Opening"),
        (("closing", "signoff", "signature"), "Closing"),
        (("body", "paragraph"), "Body"),
        (("salutation",), "Salutation"),
        (("summary", "objective"), "Summary"),
        (("experience", "work_history"), "Experience"),
        (("skills",), "Skills"),
        (("education",), "Education"),
        (("projects",), "Projects"),
        (("fit_point",), "Fit Point"),
        (("professional",), "Professional"),
        (("friendly", "casual"), "Casual"),
        (("confident",), "Confident"),
    ]

    for keywords, context in context_mapping:
        if any(keyword in location_lower for keyword in keywords):
            return context

    return ""


__all__ = [
    "highlight_unsupported_text",
    "render_issue_card",
    "render_match_card",
    "render_letter_document",
    "render_rewrite_example",
    "render_claim_validation_finding",
    "render_claim_validation_artifact_review",
]
