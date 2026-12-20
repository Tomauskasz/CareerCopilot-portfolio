"""Rendering helpers for tailored CV draft artifacts."""

from __future__ import annotations

from collections.abc import Sequence

import streamlit as st

from ai_cv_assistant.schemas.cover_letter import ClaimValidationFinding
from ai_cv_assistant.schemas.tailored_cv import (
    TailoredCVBlock,
    TailoredCVDraftPackage,
    TailoredCVDraftResult,
)
from ai_cv_assistant.ui.render.cards import (
    highlight_unsupported_text,
    render_claim_validation_artifact_review,
)


def build_tailored_cv_warning_messages(package: TailoredCVDraftPackage) -> list[str]:
    """Collect visible warning messages for a tailored CV package."""

    warnings: list[str] = []
    if package.grounding_review.verdict != "pass":
        warnings.append(package.grounding_review.summary)
    if package.claim_review.unsupported_findings:
        warnings.append(package.claim_review.summary)
    warnings.extend(package.claim_review.advisory_notes)
    return warnings


def render_tailored_cv_section(package: TailoredCVDraftPackage) -> None:
    """Render a tailored CV draft together with local review warnings."""

    st.markdown(
        highlight_unsupported_text(
            package.draft.overview, package.claim_review.unsupported_findings
        ),
        unsafe_allow_html=True,
    )
    for warning in build_tailored_cv_warning_messages(package):
        st.warning(warning)

    st.markdown(
        "**Headline**: "
        + highlight_unsupported_text(
            package.draft.headline,
            package.claim_review.unsupported_findings,
        ),
        unsafe_allow_html=True,
    )
    for section in package.draft.sections:
        st.subheader(section.title)
        _render_tailored_cv_section_body(
            section.blocks,
            unsupported_findings=package.claim_review.unsupported_findings,
        )

    if package.draft.usage_notes:
        st.markdown("**Usage notes**")
        for note in package.draft.usage_notes:
            st.markdown(
                f"- {highlight_unsupported_text(note, package.claim_review.unsupported_findings)}",
                unsafe_allow_html=True,
            )

    render_claim_validation_artifact_review("Tailored CV claim review", package.claim_review)


def render_tailored_cv_draft_text(
    result: TailoredCVDraftResult,
    *,
    unsupported_findings: Sequence[ClaimValidationFinding] = (),
) -> list[str]:
    """Return rendered draft lines for Markdown or test assertions."""

    lines = [
        highlight_unsupported_text(result.overview, unsupported_findings),
        "",
        "**Headline**: " + highlight_unsupported_text(result.headline, unsupported_findings),
    ]
    for section in result.sections:
        lines.extend(["", f"## {section.title}"])
        for block in section.blocks:
            if block.heading:
                lines.append(f"### {block.heading}")
            if block.content:
                lines.append(highlight_unsupported_text(block.content, unsupported_findings))
            for bullet in block.bullets:
                lines.append(f"- {highlight_unsupported_text(bullet, unsupported_findings)}")
    if result.usage_notes:
        lines.extend(["", "**Usage notes**"])
        lines.extend(
            f"- {highlight_unsupported_text(note, unsupported_findings)}"
            for note in result.usage_notes
        )
    return lines


def _render_tailored_cv_section_body(
    blocks: Sequence[TailoredCVBlock],
    *,
    unsupported_findings: Sequence[ClaimValidationFinding],
) -> None:
    for block in blocks:
        if getattr(block, "heading", None):
            st.markdown(f"**{block.heading}**")
        content = getattr(block, "content", None)
        if content:
            st.markdown(
                highlight_unsupported_text(content, unsupported_findings),
                unsafe_allow_html=True,
            )
        for bullet in getattr(block, "bullets", []):
            st.markdown(
                f"- {highlight_unsupported_text(bullet, unsupported_findings)}",
                unsafe_allow_html=True,
            )


__all__ = [
    "build_tailored_cv_warning_messages",
    "render_tailored_cv_draft_text",
    "render_tailored_cv_section",
]
