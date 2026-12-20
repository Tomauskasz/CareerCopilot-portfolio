"""Result section rendering functions for the CareerCopilot UI."""

from __future__ import annotations

import html
import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

import streamlit as st

if TYPE_CHECKING:
    from ai_cv_assistant.ui.export.models import ExportDownload

from ai_cv_assistant.orchestrators import AnalysisRunResult
from ai_cv_assistant.schemas.ats import ATSAuditResult, ATSIssue
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
    CoverLetterResult,
)
from ai_cv_assistant.schemas.grounding import GroundingReviewResult
from ai_cv_assistant.schemas.interview import InterviewPrepResult, InterviewQuestion, StarHint
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementMatch
from ai_cv_assistant.schemas.rewrite import CVRewriteResult, RewritePlanItem, RewritePlanSection
from ai_cv_assistant.ui.evidence import (
    SOURCE_TEXT_PANEL_ANCHOR_ID,
    DeterministicEvidenceResolver,
    EvidenceResolver,
    artifact_section_anchor_id,
    finding_anchor_id,
)
from ai_cv_assistant.ui.io.artifacts import render_json_artifact, render_source_preview
from ai_cv_assistant.ui.priority_actions import (
    derive_priority_actions as _derive_priority_actions_impl,
)
from ai_cv_assistant.ui.priority_actions import (
    normalize_action_label as _normalize_action_label_impl,
)
from ai_cv_assistant.ui.render.cards import (
    highlight_unsupported_text,
    render_claim_validation_artifact_review,
    render_issue_card,
    render_letter_document,
    render_match_card,
    render_rewrite_example,
)
from ai_cv_assistant.ui.render.data import (
    render_education,
    render_experience,
    render_projects,
    render_requirement_group,
)
from ai_cv_assistant.ui.render.primitives import (
    ARTIFACT_EXPORTS_PANEL_KEY,
    ARTIFACT_SOURCES_PANEL_KEY,
    ARTIFACTS_REGION_KEY,
    OVERVIEW_MAIN_KEY,
    OVERVIEW_SHELL_KEY,
    BriefSectionConfig,
    render_brief_divider,
    render_brief_section_header,
    render_contact_card,
    render_guidance_list,
    render_guidance_tags,
    render_inline_note,
    render_metric_row,
    render_rich_copy,
    render_subsection_heading,
    render_tag_list,
    render_text_label,
)
from ai_cv_assistant.ui.render.slots import (
    ReviewWorkspaceExtensionContext,
    ReviewWorkspaceExtensionSlot,
    iter_review_workspace_slots,
)
from ai_cv_assistant.ui.scoring import (
    ats_directional_note,
    ats_tone,
    ats_verdict,
    claim_tone,
    claim_verdict,
    cover_letter_directional_note,
    match_directional_note,
    match_tone,
    match_verdict,
    rewrite_directional_note,
    tone_label,
)


@dataclass(frozen=True)
class HumanExportGroup:
    """Prepared human-facing downloads for one artifact group."""

    label: str
    downloads: tuple[ExportDownload, ...]
    description: str
    warning_note: str | None = None


def _grounding_review_findings(
    review: GroundingReviewResult | None,
) -> list[ClaimValidationFinding]:
    if review is None or review.verdict == "pass":
        return []
    return [
        ClaimValidationFinding(
            location=issue.field,
            observed_text=issue.offending_text,
            reason=issue.reason,
            safer_rewrite=issue.revision_guidance,
        )
        for issue in review.issues
    ]


def _merge_unsupported_findings(
    *finding_groups: Sequence[ClaimValidationFinding],
) -> list[ClaimValidationFinding]:
    merged: list[ClaimValidationFinding] = []
    seen: set[tuple[str, str]] = set()
    for findings in finding_groups:
        for finding in findings:
            key = (finding.location.strip(), finding.observed_text.strip())
            if not key[0] or not key[1] or key in seen:
                continue
            seen.add(key)
            merged.append(finding)
    return merged


def _merge_review_summary(
    claim_review: ClaimValidationArtifactReview | None,
    grounding_review: GroundingReviewResult | None,
) -> str:
    if grounding_review is None or grounding_review.verdict == "pass":
        if claim_review is not None:
            return claim_review.summary
        return "No Trust Check findings were returned."

    grounding_summary = grounding_review.summary.strip().rstrip(".")
    if claim_review is None:
        return f"{grounding_summary}."

    claim_summary = claim_review.summary.strip().rstrip(".")
    if not claim_summary:
        return f"Grounding review: {grounding_summary}."
    if grounding_summary.casefold() == claim_summary.casefold():
        return f"{claim_summary}."
    return f"{claim_summary}. Grounding review: {grounding_summary}."


def _effective_artifact_review(
    claim_review: ClaimValidationArtifactReview | None,
    grounding_review: GroundingReviewResult | None,
) -> ClaimValidationArtifactReview | None:
    grounding_findings = _grounding_review_findings(grounding_review)
    if claim_review is None and not grounding_findings:
        return None
    if claim_review is not None and not grounding_findings:
        return claim_review

    return ClaimValidationArtifactReview(
        summary=_merge_review_summary(claim_review, grounding_review),
        supported_findings=(
            list(claim_review.supported_findings) if claim_review is not None else []
        ),
        unsupported_findings=_merge_unsupported_findings(
            claim_review.unsupported_findings if claim_review is not None else (),
            grounding_findings,
        ),
        advisory_notes=(list(claim_review.advisory_notes) if claim_review is not None else []),
    )


def _display_claim_validation_result(result: AnalysisRunResult) -> ClaimValidationResult | None:
    claim_validation = result.claim_validation
    cover_letter_review = _effective_artifact_review(
        claim_validation.cover_letter_review if claim_validation is not None else None,
        result.cover_letter_grounding_review,
    )
    cv_rewrite_review = _effective_artifact_review(
        claim_validation.cv_rewrite_review if claim_validation is not None else None,
        result.cv_rewrite_grounding_review,
    )
    interview_prep_review = (
        claim_validation.interview_prep_review if claim_validation is not None else None
    )
    if cover_letter_review is None and cv_rewrite_review is None and interview_prep_review is None:
        return None

    validation_summary = (
        claim_validation.validation_summary
        if claim_validation is not None
        else "Trust Check findings were generated from the latest reviews."
    )
    return ClaimValidationResult(
        cover_letter_review=cover_letter_review,
        cv_rewrite_review=cv_rewrite_review,
        interview_prep_review=interview_prep_review,
        validation_summary=validation_summary,
    )


def render_result_overview(result: AnalysisRunResult, flow_label: str) -> None:
    """Render the executive summary for the current run."""

    from ai_cv_assistant.ui.render.primitives import render_section_intro

    with st.container(key="cc-overview-intro"):
        render_section_intro(
            "Review Summary",
            eyebrow="This Review",
            subtitle="Decision first, detail below.",
        )

    with st.container(key=OVERVIEW_SHELL_KEY):
        with st.container(key=OVERVIEW_MAIN_KEY):
            st.markdown(
                (
                    '<section class="cc-overview-main">'
                    '<div class="cc-overview-main__eyebrow">Bottom line</div>'
                    f'<h3 class="cc-overview-main__title">{html.escape(_build_overview_verdict_label(result))}</h3>'
                    "</section>"
                ),
                unsafe_allow_html=True,
            )
            render_metric_row(_build_overview_metrics(result))
            st.markdown(
                "\n".join(f"- {point}" for point in _build_overview_points(result, flow_label))
            )


def render_result_brief(
    result: AnalysisRunResult,
    flow_label: str,
    *,
    extension_slots: Iterable[ReviewWorkspaceExtensionSlot] = (),
    section_action_renderers: Mapping[str, Callable[[], None]] = {},
) -> None:
    """Render the stacked guided review for the current run."""

    sections = _build_brief_sections(result, flow_label, extension_slots=extension_slots)
    from ai_cv_assistant.ui.render.primitives import render_section_intro

    render_section_intro(
        flow_label,
        eyebrow="In Order",
        subtitle="Evidence first, then fit, wording, prep, reuse.",
    )

    for index, section in enumerate(sections, start=1):
        render_brief_section_header(section, index=index)
        section_label = getattr(section, "label", None)
        if isinstance(section_label, str):
            action_renderer = section_action_renderers.get(section_label)
        else:
            action_renderer = None
        if action_renderer is not None:
            action_renderer()
        section.renderer()
        if index < len(sections):
            render_brief_divider()


def render_profile_section(
    profile: CandidateProfile | None,
    parsed_document: object | None = None,
    job_description: object | None = None,
    match_result: MatchAnalysisResult | None = None,
) -> None:
    """Render the extracted candidate profile as an editorial section."""

    if profile is None:
        st.info("No profile was returned.")
        return

    present_details = _profile_contact_details(profile)
    _render_profile_hero(
        profile,
        present_details,
        parsed_document=parsed_document,
        job_description=job_description,
    )

    if match_result is not None and match_result.key_fit_points:
        render_guidance_list(
            "Key Fit Points",
            match_result.key_fit_points,
            tone="support",
            class_name="cc-guidance--fit-points",
        )

    _render_profile_signal_block(profile)
    _render_profile_evidence_block(profile)


def _profile_contact_details(profile: CandidateProfile) -> list[str]:
    """Return the profile contact details that are present for display."""

    details = [
        profile.email,
        profile.phone,
        profile.location,
        str(profile.linkedin_url) if profile.linkedin_url else None,
        str(profile.portfolio_url) if profile.portfolio_url else None,
    ]
    return [detail for detail in details if detail]


def _render_profile_hero(
    profile: CandidateProfile,
    present_details: Sequence[str],
    *,
    parsed_document: object | None,
    job_description: object | None,
) -> None:
    """Render the profile summary and contact hero layout."""

    with st.container(key="profile-hero-grid"):
        summary_col, contact_col = st.columns((1.45, 0.85), gap="large", vertical_alignment="top")
        with summary_col:
            st.markdown(f"### {profile.full_name or 'Candidate'}")
            st.caption(profile.headline or "Parsed from your CV.")
            if profile.summary:
                render_rich_copy(profile.summary)
            if parsed_document is not None and job_description is None:
                render_inline_note(
                    "This section is pulled directly from your uploaded CV.",
                    tone="accent",
                )
        with contact_col:
            if present_details:
                with st.container(key="profile-contact-shell"):
                    render_contact_card("Contact", list(present_details))


def _render_profile_signal_block(profile: CandidateProfile) -> None:
    """Render skills, languages, and certifications for the profile."""

    with st.container(key="profile-signals-grid"):
        render_subsection_heading("Core Signals")
        render_text_label("Skills shown")
        render_tag_list(profile.skills, tone="good")
        if profile.languages:
            render_text_label("Languages")
            render_tag_list(profile.languages, tone="muted")
        if profile.certifications:
            render_text_label("Certifications")
            render_tag_list(profile.certifications, tone="muted")


def _render_profile_evidence_block(profile: CandidateProfile) -> None:
    """Render the experience, education, and project evidence blocks."""

    with st.container(key="cc-profile-evidence"):
        render_experience(profile.experience)
        render_education(profile.education)
        render_projects(profile.projects)


def render_ats_section(ats_audit: ATSAuditResult | None) -> None:
    """Render ATS audit outputs as a screening-readiness section."""

    if ats_audit is None:
        st.info("No ATS check ran.")
        return

    render_rich_copy(_first_sentence(ats_audit.summary))

    directional_note = ats_directional_note(ats_audit)
    if directional_note:
        render_inline_note(
            directional_note,
            tone=ats_tone(ats_audit.overall_ats_score),
        )

    render_metric_row(
        (
            ("Overall", ats_audit.overall_ats_score),
            ("Keyword Coverage", ats_audit.keyword_coverage_score),
            ("Parseability", ats_audit.parseability_score),
            ("Experience Specificity", ats_audit.experience_specificity_score),
            ("Format Risk", ats_audit.format_risk_score),
        )
    )

    with st.expander(
        f"Screening Signals ({len(ats_audit.strengths) + len(ats_audit.missing_keywords)})",
        expanded=False,
    ):
        strengths_col, gaps_col = st.columns((0.95, 1.05), gap="large")
        with strengths_col:
            render_guidance_list("Real Strengths", ats_audit.strengths, tone="support")
        with gaps_col:
            render_guidance_tags("Missing Signals", ats_audit.missing_keywords, tone="warn")

    if ats_audit.issues:
        with st.expander(f"Problems ({len(ats_audit.issues)})", expanded=False):
            render_subsection_heading("Problems", align="center")
            for issue in _sort_ats_issues(ats_audit.issues):
                render_issue_card(
                    issue.title,
                    issue.explanation,
                    meta=issue.severity.title(),
                    tone=severity_tone(issue.severity),
                )

    if ats_audit.rewrite_targets:
        with st.expander(f"Sections To Fix ({len(ats_audit.rewrite_targets)})", expanded=False):
            render_subsection_heading("Sections To Fix", align="center")
            for target in ats_audit.rewrite_targets:
                render_match_card(
                    target.section,
                    None,
                    badge=None,
                    tone="accent",
                    extra_html=(
                        _advice_pair_markup("Issue", target.current_problem)
                        + _advice_pair_markup("Fix", target.suggested_fix)
                    ),
                )


def severity_tone(severity: str) -> str:
    """Map severity level to visual tone."""
    severity_lower = severity.lower()
    if severity_lower in ("critical", "high"):
        return "critical"
    if severity_lower == "medium":
        return "marginal"
    return "fair"


def _advice_pair_markup(label: str, text: str) -> str:
    tone_class = "cc-advice-pair--fix"
    if label.strip().casefold() == "issue":
        tone_class = "cc-advice-pair--issue"
    return (
        f'<div class="cc-advice-pair {tone_class}">'
        f'<div class="cc-advice-pair__label">{label}</div>'
        f'<p class="cc-advice-pair__text">{text}</p>'
        "</div>"
    )


def render_match_section(match_result: MatchAnalysisResult | None) -> None:
    """Render fit analysis details as a role-alignment section."""

    if match_result is None:
        st.info("No fit check ran.")
        return

    render_rich_copy(_first_sentence(match_result.fit_summary))

    directional_note = match_directional_note(match_result)
    if directional_note:
        render_inline_note(
            directional_note,
            tone=match_tone(match_result.overall_match_score),
        )

    render_metric_row(
        (
            ("Overall Fit", match_result.overall_match_score),
            ("Matched", len(match_result.matched_requirements)),
            ("Partial", len(match_result.partial_matches)),
            ("Missing Skills", len(match_result.missing_skills)),
        )
    )

    with st.expander(
        f"Fit Signals ({len(match_result.missing_skills) + len(match_result.strongest_cv_evidence)})",
        expanded=False,
    ):
        gap_col, evidence_col = st.columns((0.9, 1.1), gap="large")
        with gap_col:
            render_guidance_tags(
                "Missing Skills",
                match_result.missing_skills,
                tone="warn",
                empty_message="No missing skills identified.",
            )
        with evidence_col:
            render_guidance_list(
                "Best Evidence",
                match_result.strongest_cv_evidence,
                tone="support",
            )
    with st.expander(f"Clear Matches ({len(match_result.matched_requirements)})", expanded=False):
        render_requirement_group(
            "Clear Matches",
            _sort_requirement_matches(match_result.matched_requirements),
            empty_message="No clear matches found.",
            tone="good",
        )
    with st.expander(f"Partial Matches ({len(match_result.partial_matches)})", expanded=False):
        render_requirement_group(
            "Partial Matches",
            _sort_requirement_matches(match_result.partial_matches),
            empty_message="No partial matches found.",
            tone="accent",
        )


def _render_rewrite_section_items(
    items: Sequence[RewritePlanItem],
    section_index: int,
    *,
    unsupported_findings: Sequence[ClaimValidationFinding],
    trust_check_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None,
) -> tuple[list[_RewriteGuidanceEntry], list[_RewriteGuidanceEntry]]:
    advisory_details: list[_RewriteGuidanceEntry] = []
    conditional_details: list[_RewriteGuidanceEntry] = []
    for item_index, item in enumerate(items):
        if item.kind == "rewrite" and item.rewrite is not None:
            _render_rewrite_item_header(item.title, item.priority)
            render_rewrite_example(
                item.rewrite,
                container_key=f"cc-rewrite-pair-{section_index}-{item_index}",
                unsupported_findings=unsupported_findings,
                finding_anchor_resolver=trust_check_anchor_resolver,
            )
            continue

        guidance_entry = _guidance_entry_from_item(item)
        if guidance_entry is None:
            continue

        if item.kind == "conditional":
            conditional_details.append(guidance_entry)
        else:
            advisory_details.append(guidance_entry)

    return advisory_details, conditional_details


def _render_rewrite_item_header(title: str | None, priority: str | None) -> None:
    """Render the optional title and priority chip for a rewrite item."""

    if title is None and priority is None:
        return
    rewrite_item_title = title.strip() if title is not None else None
    rewrite_item_priority = priority.strip() if priority is not None else None
    priority_html = ""
    if rewrite_item_priority:
        priority_slug = _normalize_priority_slug(rewrite_item_priority)
        priority_html = (
            '<span class="cc-rewrite-priority-chip '
            f'cc-rewrite-priority-chip--{priority_slug}">'
            f"Priority: {html.escape(rewrite_item_priority)}"
            "</span>"
        )
    title_html = (
        f'<div class="cc-rewrite-item-title">{html.escape(rewrite_item_title)}</div>'
        if rewrite_item_title
        else ""
    )
    st.markdown(
        f'<div class="cc-rewrite-item-row">{title_html}{priority_html}</div>',
        unsafe_allow_html=True,
    )


def _guidance_entry_from_item(item: RewritePlanItem) -> _RewriteGuidanceEntry | None:
    """Return a guidance entry when a rewrite-plan item carries guidance text."""

    if item.guidance is None:
        return None
    return _RewriteGuidanceEntry(
        title=item.title,
        guidance=item.guidance,
        priority=item.priority,
    )


def render_rewrite_section(
    rewrite_result: CVRewriteResult | None,
    *,
    unsupported_findings: Sequence[ClaimValidationFinding] | None = None,
    trust_check_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None = None,
    artifact_anchor_id: str | None = None,
) -> None:
    """Render CV rewrite suggestions as an editorial action section."""

    if rewrite_result is None:
        st.info("No CV edits were generated.")
        return

    normalized_findings = tuple(unsupported_findings or ())

    if artifact_anchor_id is not None:
        st.markdown(f'<div id="{html.escape(artifact_anchor_id)}"></div>', unsafe_allow_html=True)

    render_rich_copy(_first_sentence(rewrite_result.overview))

    render_inline_note(
        rewrite_directional_note(rewrite_result),
        tone="accent",
    )
    if normalized_findings:
        render_inline_note(
            "Unsupported rewrite text stays visible in red. Review the Trust Check before reusing it.",
            tone="warn",
        )

    for section_index, section in enumerate(rewrite_result.sections):
        _render_rewrite_result_section(
            section,
            section_index,
            unsupported_findings=normalized_findings,
            trust_check_anchor_resolver=trust_check_anchor_resolver,
        )


def _render_rewrite_result_section(
    section: RewritePlanSection,
    section_index: int,
    *,
    unsupported_findings: Sequence[ClaimValidationFinding],
    trust_check_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None,
) -> None:
    """Render one rewrite result section and its guidance blocks."""

    with st.container(key=f"cc-rewrite-section-{section_index}"):
        st.markdown(
            (
                '<section class="cc-rewrite-section">'
                f'<h3 class="cc-rewrite-section__title">{html.escape(section.title)}</h3>'
                "</section>"
            ),
            unsafe_allow_html=True,
        )
        if section.purpose is not None:
            render_rich_copy(section.purpose, muted=True)

        advisory_details, conditional_details = _render_rewrite_section_items(
            section.items,
            section_index,
            unsupported_findings=unsupported_findings,
            trust_check_anchor_resolver=trust_check_anchor_resolver,
        )
        _render_rewrite_guidance_sections(
            advisory_details,
            conditional_details,
            unsupported_findings=unsupported_findings,
            trust_check_anchor_resolver=trust_check_anchor_resolver,
        )


def _render_rewrite_guidance_sections(
    advisory_details: Sequence[_RewriteGuidanceEntry],
    conditional_details: Sequence[_RewriteGuidanceEntry],
    *,
    unsupported_findings: Sequence[ClaimValidationFinding],
    trust_check_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None,
) -> None:
    """Render the advisory and conditional guidance blocks for a rewrite section."""

    if advisory_details:
        _render_rewrite_guidance_block(
            "Guidance",
            advisory_details,
            tone="advice",
            unsupported_findings=unsupported_findings,
            trust_check_anchor_resolver=trust_check_anchor_resolver,
        )
    if conditional_details:
        _render_rewrite_guidance_block(
            "Conditional Guidance",
            conditional_details,
            tone="warn",
            unsupported_findings=unsupported_findings,
            trust_check_anchor_resolver=trust_check_anchor_resolver,
        )


@dataclass(slots=True, frozen=True)
class _RewriteGuidanceEntry:
    title: str | None
    guidance: str
    priority: str | None


def _render_rewrite_guidance_block(
    title: str,
    entries: Sequence[_RewriteGuidanceEntry],
    *,
    tone: str,
    unsupported_findings: Sequence[ClaimValidationFinding],
    trust_check_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None,
) -> None:
    safe_tone = "warn" if tone == "warn" else "advice"
    list_modifier_class = " cc-rewrite-guidance-list--single" if len(entries) == 1 else ""
    item_markup: list[str] = []
    for entry in entries:
        entry_title = entry.title.strip() if entry.title is not None else ""
        entry_priority = entry.priority.strip() if entry.priority is not None else ""

        title_html = (
            f'<p class="cc-rewrite-guidance-item__title">{html.escape(entry_title)}</p>'
            if entry_title
            else ""
        )
        priority_html = ""
        if entry_priority:
            priority_slug = _normalize_priority_slug(entry_priority)
            priority_html = (
                '<span class="cc-rewrite-priority-chip '
                f'cc-rewrite-priority-chip--{priority_slug}">'
                f"Priority: {html.escape(entry_priority)}"
                "</span>"
            )

        head_html = (
            f'<div class="cc-rewrite-guidance-item__head">{title_html}{priority_html}</div>'
            if title_html or priority_html
            else ""
        )

        item_markup.append(
            '<article class="cc-rewrite-guidance-item">'
            f"{head_html}"
            f'<p class="cc-rewrite-guidance-item__body">{highlight_unsupported_text(entry.guidance, unsupported_findings, finding_anchor_resolver=trust_check_anchor_resolver)}</p>'
            "</article>"
        )

    st.markdown(
        (
            f'<section class="cc-guidance cc-guidance--{safe_tone} cc-guidance--rewrite">'
            '<div class="cc-guidance__header">'
            f'<h3 class="cc-guidance__title">{html.escape(title)}</h3>'
            "</div>"
            f'<div class="cc-rewrite-guidance-list{list_modifier_class}">'
            f"{''.join(item_markup)}"
            "</div>"
            "</section>"
        ),
        unsafe_allow_html=True,
    )


def _normalize_priority_slug(priority: str) -> str:
    normalized_priority = priority.strip().lower()
    if normalized_priority in {"high", "medium", "low"}:
        return normalized_priority
    return "neutral"


def render_cover_letter_section(
    cover_letter_result: CoverLetterResult | None,
    session_id: str,
    *,
    unsupported_findings: Sequence[ClaimValidationFinding] | None = None,
    trust_check_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None = None,
    artifact_anchor_id: str | None = None,
) -> None:
    """Render cover letter variants as polished document cards."""

    if cover_letter_result is None:
        st.info("No cover letters were generated.")
        return

    if artifact_anchor_id is not None:
        st.markdown(f'<div id="{html.escape(artifact_anchor_id)}"></div>', unsafe_allow_html=True)

    directional_note = cover_letter_directional_note(cover_letter_result)
    if directional_note:
        render_inline_note(directional_note, tone="support")
    if unsupported_findings:
        render_inline_note(
            "Unsupported letter text stays visible in red. Review the Trust Check before using it.",
            tone="warn",
        )

    if not cover_letter_result.letters:
        st.info("No cover letter drafts returned.")
        return

    from ai_cv_assistant.ui.render.primitives import COVER_LETTER_WRAPPER_KEY

    for index, letter in enumerate(cover_letter_result.letters):
        with st.container(key=f"{COVER_LETTER_WRAPPER_KEY}-{index}"):
            tone_name = tone_label(letter.tone)
            tone_css_class = f"cc-letter-header__chip--{letter.tone}"
            st.markdown(
                f'<div class="cc-letter-header">'
                f'<span class="cc-letter-header__chip {tone_css_class}">{tone_name}</span>'
                "</div>",
                unsafe_allow_html=True,
            )
            with st.expander(f"Open {tone_name.lower()} draft", expanded=False):
                render_letter_document(
                    letter.content,
                    unsupported_findings=unsupported_findings or (),
                    finding_anchor_resolver=trust_check_anchor_resolver,
                )


def render_claim_validation_section(
    validation_result: ClaimValidationResult | None,
    *,
    analysis_result: AnalysisRunResult | None = None,
    evidence_resolver: EvidenceResolver | None = None,
) -> None:
    """Render claim validation findings as a trust and reuse section."""

    if validation_result is None:
        st.info("No Trust Check findings were returned.")
        return

    review_filter = st.radio(
        "Trust Check view",
        options=("All findings", "Needs proof only", "Supported only"),
        horizontal=True,
        key=(
            f"trust-check-filter-{analysis_result.session.session_id}"
            if analysis_result is not None
            else "trust-check-filter"
        ),
    )

    render_metric_row(
        (
            ("Supported Lines", len(validation_result.supported_findings)),
            ("Unsupported Lines", len(validation_result.unsupported_findings)),
        )
    )

    resolver = evidence_resolver or DeterministicEvidenceResolver()
    review_rendered = False
    for artifact_key, label, review in _iter_claim_validation_reviews(validation_result):
        visible_supported, visible_unsupported = _filter_review_findings(review, review_filter)
        if review_filter != "All findings" and not visible_supported and not visible_unsupported:
            continue
        evidence_lookup = (
            {
                finding_anchor_id(artifact_key, finding): resolver.resolve(
                    finding,
                    artifact_key=artifact_key,
                    analysis_result=analysis_result,
                )
                for finding in [*visible_supported, *visible_unsupported]
            }
            if analysis_result is not None
            else None
        )
        render_claim_validation_artifact_review(
            label,
            review,
            artifact_key=artifact_key,
            supported_findings=visible_supported,
            unsupported_findings=visible_unsupported,
            evidence_lookup=evidence_lookup,
            generated_text_anchor_id=artifact_section_anchor_id(artifact_key),
            source_text_anchor_id=SOURCE_TEXT_PANEL_ANCHOR_ID,
            show_unresolved_evidence=analysis_result is not None,
        )
        review_rendered = True

    if not review_rendered:
        st.caption("No Trust Check findings match this filter.")


def _iter_claim_validation_reviews(
    validation_result: ClaimValidationResult,
) -> list[tuple[str, str, ClaimValidationArtifactReview]]:
    reviews: list[tuple[str, str, ClaimValidationArtifactReview]] = []
    if validation_result.cover_letter_review is not None:
        reviews.append(("cover_letter", "Cover letter", validation_result.cover_letter_review))
    if validation_result.cv_rewrite_review is not None:
        reviews.append(("cv_rewrite", "CV rewrite", validation_result.cv_rewrite_review))
    if validation_result.interview_prep_review is not None:
        reviews.append(
            ("interview_prep", "Interview prep", validation_result.interview_prep_review)
        )
    return reviews


def _filter_review_findings(
    review: ClaimValidationArtifactReview,
    review_filter: str,
) -> tuple[list[ClaimValidationFinding], list[ClaimValidationFinding]]:
    if review_filter == "Needs proof only":
        return ([], list(review.unsupported_findings))
    if review_filter == "Supported only":
        return (list(review.supported_findings), [])
    return (list(review.supported_findings), list(review.unsupported_findings))


def render_interview_section(
    interview_result: InterviewPrepResult | None,
    *,
    unsupported_findings: Sequence[ClaimValidationFinding] | None = None,
    trust_check_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None = None,
    artifact_anchor_id: str | None = None,
) -> None:
    """Render interview-prep outputs as a coaching section."""

    if interview_result is None:
        st.info("No interview prep was generated.")
        return

    if artifact_anchor_id is not None:
        st.markdown(f'<div id="{html.escape(artifact_anchor_id)}"></div>', unsafe_allow_html=True)

    render_rich_copy(_first_sentence(interview_result.prep_summary))

    render_metric_row(
        (
            ("Questions", len(interview_result.questions)),
            ("Risk Areas", len(interview_result.weak_areas)),
            ("STAR Examples", len(interview_result.star_hints)),
        )
    )

    with st.expander(f"Risk Areas ({len(interview_result.weak_areas)})", expanded=False):
        render_guidance_tags(
            "Risk Areas",
            interview_result.weak_areas,
            tone="warn",
            align="center",
        )
    normalized_findings = tuple(unsupported_findings or ())
    if normalized_findings:
        render_inline_note(
            "Unsupported interview-prep text stays visible in red. Review the Trust Check before reusing it.",
            tone="warn",
        )

    with st.expander(
        f"Likely Interview Questions ({len(interview_result.questions)})", expanded=False
    ):
        _render_interview_questions(
            interview_result,
            unsupported_findings=normalized_findings,
            trust_check_anchor_resolver=trust_check_anchor_resolver,
        )
    with st.expander(f"STAR Examples ({len(interview_result.star_hints)})", expanded=False):
        _render_interview_star_hints(
            interview_result,
            unsupported_findings=normalized_findings,
            trust_check_anchor_resolver=trust_check_anchor_resolver,
        )


def _render_interview_questions(
    interview_result: InterviewPrepResult,
    *,
    unsupported_findings: Sequence[ClaimValidationFinding],
    trust_check_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None,
) -> None:
    """Render grouped interview questions and rationales."""

    if not interview_result.questions:
        return
    grouped_questions = _group_interview_questions(interview_result)
    for _category_index, (category, questions) in enumerate(grouped_questions.items()):
        with st.expander(f"{category} ({len(questions)})", expanded=False):
            st.markdown(
                f'<h4 class="cc-question-category">{category}</h4>',
                unsafe_allow_html=True,
            )
            for question in questions:
                st.markdown(
                    (
                        f'<section class="cc-question">'
                        f'<p class="cc-question__text">{highlight_unsupported_text(question.question, unsupported_findings, finding_anchor_resolver=trust_check_anchor_resolver)}</p>'
                        f'<p class="cc-question__rationale">{highlight_unsupported_text(question.rationale or "", unsupported_findings, finding_anchor_resolver=trust_check_anchor_resolver)}</p>'
                        f"</section>"
                    ),
                    unsafe_allow_html=True,
                )


def _render_interview_star_hints(
    interview_result: InterviewPrepResult,
    *,
    unsupported_findings: Sequence[ClaimValidationFinding],
    trust_check_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None,
) -> None:
    """Render STAR examples and their expandable details."""

    if not interview_result.star_hints:
        return
    st.markdown('<div class="cc-star-grid">', unsafe_allow_html=True)
    for index, star_hint in enumerate(interview_result.star_hints, start=1):
        st.markdown(
            f'<div class="cc-star-card" data-expanded="false">'
            f'<div class="cc-star-card__header">'
            f'<span class="cc-star-card__badge">STAR {index}</span>'
            f'<span class="cc-star-card__topic">{star_hint.topic}</span>'
            f"</div>"
            "</div>",
            unsafe_allow_html=True,
        )
        with st.container(key=f"star-hint-expander-{index}"):
            with st.expander(f"Open example {index}", expanded=False):
                _render_interview_star_hint_fields(
                    star_hint,
                    unsupported_findings=unsupported_findings,
                    trust_check_anchor_resolver=trust_check_anchor_resolver,
                )
    st.markdown("</div>", unsafe_allow_html=True)


def _render_interview_star_hint_fields(
    star_hint: StarHint,
    *,
    unsupported_findings: Sequence[ClaimValidationFinding],
    trust_check_anchor_resolver: Callable[[ClaimValidationFinding], str | None] | None,
) -> None:
    """Render non-empty STAR fields inside an interview example expander."""

    star_fields = (
        ("Situation", star_hint.situation),
        ("Task", star_hint.task),
        ("Action", star_hint.action),
        ("Result", star_hint.result),
    )
    for label, value in star_fields:
        if not value:
            continue
        st.markdown(
            f"<p><strong>{label}</strong></p>"
            f"<p>{highlight_unsupported_text(value, unsupported_findings, finding_anchor_resolver=trust_check_anchor_resolver)}</p>",
            unsafe_allow_html=True,
        )


def render_artifacts_section(result: AnalysisRunResult, flow_label: str) -> None:
    """Render previews and downloads for the artifacts in the current run."""

    from ai_cv_assistant.ui.export import BundleArtifact, ExportBundleMetadata, build_export_bundle

    with st.container(key=ARTIFACTS_REGION_KEY):
        display_claim_validation = _display_claim_validation_result(result)
        packet = _build_result_packet(result, flow_label, display_claim_validation)
        packet_json = json.dumps(packet, indent=2, ensure_ascii=True)
        review_json_file_name = f"career-copilot-review-{result.session.session_id[:8]}.json"
        artifacts = list(_structured_artifacts(packet))
        human_export_groups = _build_human_export_groups(
            result,
            flow_label,
            display_claim_validation=display_claim_validation,
        )
        human_exports: tuple[ExportDownload, ...] = tuple(
            download for group in human_export_groups for download in group.downloads
        )
        bundle_bytes = build_export_bundle(
            human_exports=human_exports,
            json_exports=(
                BundleArtifact(
                    path=review_json_file_name,
                    data=packet_json.encode("utf-8"),
                ),
                *[
                    BundleArtifact(
                        path=file_name,
                        data=json.dumps(payload, indent=2, ensure_ascii=True).encode("utf-8"),
                    )
                    for _, payload, file_name in artifacts
                ],
            ),
            metadata=ExportBundleMetadata(
                flow_label=flow_label,
                session_id=result.session.session_id,
                root_json_file_name=review_json_file_name,
            ),
        )
        with st.container(key="cc-export-review-download"):
            st.caption("Finish here: share the brief or download the raw review data.")
            st.download_button(
                label="Download share packet (.zip)",
                data=bundle_bytes,
                file_name=f"export-packet-{result.session.session_id[:8]}.zip",
                mime="application/zip",
                use_container_width=True,
                type="primary",
            )
            st.caption(
                "The zip bundles shareable documents, Trust Check context, and reference JSON."
            )
            st.download_button(
                label="Download review data (.json)",
                data=packet_json,
                file_name=review_json_file_name,
                mime="application/json",
                use_container_width=True,
                type="secondary",
            )

        with st.container():
            col1, col2, col3 = st.columns(3, gap="small")
            with col1:
                render_subsection_heading("Shareable documents")
                st.caption(
                    "Human-facing files you can edit, print, send, or reuse in an application."
                )
                _render_human_exports_panel(human_export_groups)
                with col2:
                    with st.expander("Reference JSON", expanded=False):
                        with st.container(key=ARTIFACT_EXPORTS_PANEL_KEY):
                            render_subsection_heading("Reference JSON")
                            st.caption(
                                "Machine-readable exports for testing, inspection, or downstream tooling."
                            )
                            if not artifacts:
                                st.caption("No JSON exports available.")
                            for label, payload, file_name in artifacts:
                                render_json_artifact(
                                    label,
                                    payload,
                                    file_name,
                                    serialized_json=json.dumps(
                                        payload, indent=2, ensure_ascii=True
                                    ),
                                )
                with col3:
                    with st.expander("Source evidence", expanded=False):
                        with st.container(key=ARTIFACT_SOURCES_PANEL_KEY):
                            render_subsection_heading("Source evidence")
                            st.markdown(
                                f'<div id="{SOURCE_TEXT_PANEL_ANCHOR_ID}"></div>',
                                unsafe_allow_html=True,
                            )
                            st.caption(
                                "Parsed source evidence used to generate this review. Nothing here is rewritten."
                            )
                            has_preview = False
                            if result.parsed_document is not None:
                                has_preview = True
                                with st.expander(":material/description: CV text", expanded=False):
                                    render_source_preview(
                                        result.parsed_document.raw_text,
                                        key=f"parsed-preview-{result.session.session_id}",
                                    )
                            if result.job_description is not None:
                                has_preview = True
                                with st.expander(":material/work: Job description", expanded=False):
                                    render_source_preview(
                                        result.job_description.raw_text,
                                        key=f"job-preview-{result.session.session_id}",
                                    )
                            if not has_preview:
                                st.caption("No source text available.")


def _build_human_export_groups(
    result: AnalysisRunResult,
    flow_label: str,
    *,
    display_claim_validation: ClaimValidationResult | None,
) -> list[HumanExportGroup]:
    """Build grouped human-facing export downloads for the current review."""

    from ai_cv_assistant.ui.export import build_export_downloads, export_file_stem
    from ai_cv_assistant.ui.export.serializers import (
        CoverLetterExportPayload,
        CVRewriteExportPayload,
        InterviewPrepExportPayload,
        ReviewBriefExportPayload,
    )

    session_prefix = result.session.session_id[:8]
    groups: list[HumanExportGroup] = []

    groups.append(
        HumanExportGroup(
            label="Review Brief",
            description="Best single document to share the review.",
            warning_note=_review_brief_warning_note(result, display_claim_validation),
            downloads=build_export_downloads(
                "review_brief",
                ReviewBriefExportPayload(
                    result=result,
                    flow_label=flow_label,
                    display_claim_validation=display_claim_validation,
                ),
                file_stem=f"{export_file_stem('review_brief')}-{session_prefix}",
            ),
        )
    )

    if result.cv_rewrite is not None:
        groups.append(
            HumanExportGroup(
                label="Rewrite Plan",
                description="Editable rewrite guidance with grounded before-and-after examples.",
                warning_note=_artifact_warning_note(
                    display_claim_validation.cv_rewrite_review
                    if display_claim_validation is not None
                    else None
                ),
                downloads=build_export_downloads(
                    "cv_rewrite",
                    CVRewriteExportPayload(
                        rewrite=result.cv_rewrite,
                        review=display_claim_validation.cv_rewrite_review
                        if display_claim_validation is not None
                        else None,
                    ),
                    file_stem=f"{export_file_stem('cv_rewrite')}-{session_prefix}",
                ),
            ),
        )

    if result.cover_letter is not None:
        groups.append(
            HumanExportGroup(
                label="Cover Letters",
                description="Tone-specific drafts ready to edit.",
                warning_note=_artifact_warning_note(
                    display_claim_validation.cover_letter_review
                    if display_claim_validation is not None
                    else None
                ),
                downloads=build_export_downloads(
                    "cover_letter",
                    CoverLetterExportPayload(
                        cover_letters=result.cover_letter,
                        review=display_claim_validation.cover_letter_review
                        if display_claim_validation is not None
                        else None,
                    ),
                    file_stem=f"{export_file_stem('cover_letter')}-{session_prefix}",
                ),
            ),
        )

    if result.interview_prep is not None:
        groups.append(
            HumanExportGroup(
                label="Interview Prep",
                description="Questions, STAR hints, and weak-area prompts.",
                warning_note=_artifact_warning_note(
                    display_claim_validation.interview_prep_review
                    if display_claim_validation is not None
                    else None
                ),
                downloads=build_export_downloads(
                    "interview_prep",
                    InterviewPrepExportPayload(
                        interview_prep=result.interview_prep,
                        review=display_claim_validation.interview_prep_review
                        if display_claim_validation is not None
                        else None,
                    ),
                    file_stem=f"{export_file_stem('interview_prep')}-{session_prefix}",
                ),
            ),
        )

    if display_claim_validation is not None:
        groups.append(
            HumanExportGroup(
                label="Trust Check",
                description="Evidence warnings and unsupported-claim findings.",
                warning_note=_trust_check_warning_note(display_claim_validation),
                downloads=build_export_downloads(
                    "trust_check",
                    display_claim_validation,
                    file_stem=f"{export_file_stem('trust_check')}-{session_prefix}",
                ),
            )
        )

    return groups


def _build_overview_points(result: AnalysisRunResult, flow_label: str) -> list[str]:
    points: list[str] = []
    if result.ats_audit is not None:
        points.append(
            f"ATS {result.ats_audit.overall_ats_score} · {ats_verdict(result.ats_audit.overall_ats_score)}:"
            " fix the screening gaps before reuse."
        )
    if result.match_analysis is not None:
        points.append(
            f"Fit {result.match_analysis.overall_match_score} · {match_verdict(result.match_analysis.overall_match_score)}:"
            " keep the role-fit details open for the exact gaps."
        )
    if result.warnings:
        warning_label = "warning" if len(result.warnings) == 1 else "warnings"
        points.append(
            f"{len(result.warnings)} {warning_label}: keep Trust Check open before reusing wording."
        )
    if not points:
        return [f"Your {flow_label} is complete."]
    return points[:3]


def _first_sentence(text: str) -> str:
    stripped = text.strip()
    if not stripped:
        return ""
    first_sentence, separator, _ = stripped.partition(". ")
    sentence = first_sentence if separator else stripped
    return sentence.rstrip(".") + "."


def _build_overview_verdict_label(result: AnalysisRunResult) -> str:
    """Return a concise bottom-line verdict for the overview header."""

    ats_score = result.ats_audit.overall_ats_score if result.ats_audit is not None else None
    fit_score = (
        result.match_analysis.overall_match_score if result.match_analysis is not None else None
    )

    if result.warnings:
        return "Proceed with caution"

    strong_ats = ats_score is not None and ats_score >= 80
    strong_fit = fit_score is not None and fit_score >= 75
    if strong_ats and strong_fit:
        return "Ready to reuse"

    acceptable_ats = ats_score is not None and ats_score >= 70
    acceptable_fit = fit_score is not None and fit_score >= 70
    if acceptable_ats or acceptable_fit:
        return "Polish before reuse"

    return "Revise before reuse"


def _render_human_exports_panel(
    groups: Sequence[HumanExportGroup],
) -> None:
    """Render prepared human-facing export downloads."""

    from ai_cv_assistant.ui.export.rendering import render_export_downloads

    for index, group in enumerate(groups, start=1):
        warning_suffix = " (warnings)" if group.warning_note is not None else ""
        st.markdown(f"**{group.label}{warning_suffix}**")
        st.caption(group.description)
        if group.warning_note is not None:
            st.caption(group.warning_note)
        render_export_downloads(group.downloads, key_prefix=f"human-export-{index}")
        if index != len(groups):
            st.markdown("")


def _artifact_warning_note(review: ClaimValidationArtifactReview | None) -> str | None:
    """Return a short user-facing note when an export still has warnings."""

    if review is None or not review.unsupported_findings:
        return None
    return "Contains lines that still need proof. Check Trust Check before you reuse it."


def _review_brief_warning_note(
    result: AnalysisRunResult,
    display_claim_validation: ClaimValidationResult | None,
) -> str | None:
    """Return a warning note for the aggregate review brief export."""

    artifact_reviews = []
    if display_claim_validation is not None:
        artifact_reviews.extend(
            [
                display_claim_validation.cv_rewrite_review,
                display_claim_validation.cover_letter_review,
                display_claim_validation.interview_prep_review,
            ]
        )
    if any(review is not None and review.unsupported_findings for review in artifact_reviews):
        return "Includes warning-bearing content. Use Trust Check before reusing the generated wording."
    if result.warnings:
        return "Includes review warnings. Read the summary and Trust Check before you reuse the outputs."
    return None


def _trust_check_warning_note(display_claim_validation: ClaimValidationResult) -> str | None:
    """Return a note when the Trust Check export includes unsupported findings."""

    reviews = (
        display_claim_validation.cover_letter_review,
        display_claim_validation.cv_rewrite_review,
        display_claim_validation.interview_prep_review,
    )
    if any(review is not None and review.unsupported_findings for review in reviews):
        return "Use this before reusing any generated text that still has unsupported findings."
    return None


def _build_brief_sections(
    result: AnalysisRunResult,
    flow_label: str,
    *,
    extension_slots: Iterable[ReviewWorkspaceExtensionSlot] = (),
) -> list[BriefSectionConfig]:
    display_claim_validation = _display_claim_validation_result(result)
    sections = [
        section
        for section in (
            _profile_brief_section(result),
            _ats_brief_section(result),
            _match_brief_section(result),
            _rewrite_brief_section(result, display_claim_validation),
            _cover_letter_brief_section(result, display_claim_validation),
            _interview_brief_section(result, display_claim_validation),
            _trust_check_brief_section(result, display_claim_validation),
        )
        if section is not None
    ]
    sections.extend(
        _extension_brief_sections(
            result,
            flow_label,
            extension_slots=extension_slots,
        )
    )
    sections.append(_artifacts_brief_section(result, flow_label))
    return sections


def _extension_brief_sections(
    result: AnalysisRunResult,
    flow_label: str,
    *,
    extension_slots: Iterable[ReviewWorkspaceExtensionSlot],
) -> list[BriefSectionConfig]:
    context = ReviewWorkspaceExtensionContext(result=result, flow_label=flow_label)
    return [
        BriefSectionConfig(
            label=_extension_slot_label(slot.name),
            eyebrow="Extension",
            summary=None,
            verdict=None,
            verdict_tone="accent",
            renderer=lambda slot=slot: slot.renderer(context),
        )
        for slot in iter_review_workspace_slots(extension_slots)
    ]


def _extension_slot_label(name: str) -> str:
    return name.replace("-", " ").replace("_", " ").title()


def _profile_brief_section(result: AnalysisRunResult) -> BriefSectionConfig | None:
    """Return the Candidate Profile brief section when profile data is available."""

    if result.candidate_profile is None:
        return None
    return BriefSectionConfig(
        label="Candidate Profile",
        eyebrow="CV Baseline",
        summary="What the system found in your CV.",
        verdict="Source-backed",
        verdict_tone="good",
        renderer=lambda: render_profile_section(
            result.candidate_profile,
            result.parsed_document,
            result.job_description,
            result.match_analysis,
        ),
    )


def _ats_brief_section(result: AnalysisRunResult) -> BriefSectionConfig | None:
    """Return the ATS brief section when an audit result is available."""

    if result.ats_audit is None:
        return None
    return BriefSectionConfig(
        label="ATS Audit",
        eyebrow="ATS Check",
        summary="Where screening signals are strong, where they are weak, and what still gets in the way.",
        verdict=ats_verdict(result.ats_audit.overall_ats_score),
        verdict_tone=ats_tone(result.ats_audit.overall_ats_score),
        renderer=lambda: render_ats_section(result.ats_audit),
    )


def _match_brief_section(result: AnalysisRunResult) -> BriefSectionConfig | None:
    """Return the role-fit brief section when match analysis is available."""

    if result.match_analysis is None:
        return None
    return BriefSectionConfig(
        label="Role Fit",
        eyebrow="Fit",
        summary="Where the CV matches the role, where the proof is thin, and what still blocks a stronger fit.",
        verdict=match_verdict(result.match_analysis.overall_match_score),
        verdict_tone=match_tone(result.match_analysis.overall_match_score),
        renderer=lambda: render_match_section(result.match_analysis),
    )


def _artifact_unsupported_findings(
    display_claim_validation: ClaimValidationResult | None,
    artifact_key: str,
) -> Sequence[ClaimValidationFinding] | None:
    """Return unsupported findings for the requested artifact review when present."""

    if display_claim_validation is None:
        return None
    review_lookup = {
        "cv_rewrite": display_claim_validation.cv_rewrite_review,
        "cover_letter": display_claim_validation.cover_letter_review,
        "interview_prep": display_claim_validation.interview_prep_review,
    }
    review = review_lookup[artifact_key]
    return review.unsupported_findings if review is not None else None


def _rewrite_brief_section(
    result: AnalysisRunResult,
    display_claim_validation: ClaimValidationResult | None,
) -> BriefSectionConfig | None:
    """Return the rewrite brief section when rewrite output is available."""

    if result.cv_rewrite is None:
        return None
    return BriefSectionConfig(
        label="Rewrite Plan",
        eyebrow="Edits",
        summary=None,
        verdict=None,
        verdict_tone="accent",
        renderer=lambda: render_rewrite_section(
            result.cv_rewrite,
            unsupported_findings=_artifact_unsupported_findings(
                display_claim_validation,
                "cv_rewrite",
            ),
            trust_check_anchor_resolver=lambda finding: finding_anchor_id("cv_rewrite", finding),
            artifact_anchor_id=artifact_section_anchor_id("cv_rewrite"),
        ),
    )


def _cover_letter_brief_section(
    result: AnalysisRunResult,
    display_claim_validation: ClaimValidationResult | None,
) -> BriefSectionConfig | None:
    """Return the cover-letter brief section when letters are available."""

    if result.cover_letter is None:
        return None
    return BriefSectionConfig(
        label="Cover Letters",
        eyebrow="Letters",
        summary=None,
        verdict=None,
        verdict_tone="good",
        renderer=lambda: render_cover_letter_section(
            result.cover_letter,
            result.session.session_id,
            unsupported_findings=_artifact_unsupported_findings(
                display_claim_validation,
                "cover_letter",
            ),
            trust_check_anchor_resolver=lambda finding: finding_anchor_id("cover_letter", finding),
            artifact_anchor_id=artifact_section_anchor_id("cover_letter"),
        ),
    )


def _interview_brief_section(
    result: AnalysisRunResult,
    display_claim_validation: ClaimValidationResult | None,
) -> BriefSectionConfig | None:
    """Return the interview brief section when interview prep is available."""

    if result.interview_prep is None:
        return None
    return BriefSectionConfig(
        label="Interview Prep",
        eyebrow="Interview",
        summary=None,
        verdict=None,
        verdict_tone="accent",
        renderer=lambda: render_interview_section(
            result.interview_prep,
            unsupported_findings=_artifact_unsupported_findings(
                display_claim_validation,
                "interview_prep",
            ),
            trust_check_anchor_resolver=lambda finding: finding_anchor_id(
                "interview_prep", finding
            ),
            artifact_anchor_id=artifact_section_anchor_id("interview_prep"),
        ),
    )


def _trust_check_brief_section(
    result: AnalysisRunResult,
    display_claim_validation: ClaimValidationResult | None,
) -> BriefSectionConfig | None:
    """Return the trust-check brief section when validation results are available."""

    if display_claim_validation is None:
        return None
    total_unsupported = len(display_claim_validation.unsupported_findings)
    return BriefSectionConfig(
        label="Trust Check",
        eyebrow="Trust Check",
        summary="What you can reuse, what is unsupported, and what needs rewriting.",
        verdict=claim_verdict(total_unsupported),
        verdict_tone=claim_tone(total_unsupported),
        renderer=lambda: render_claim_validation_section(
            display_claim_validation,
            analysis_result=result,
        ),
    )


def _artifacts_brief_section(
    result: AnalysisRunResult,
    flow_label: str,
) -> BriefSectionConfig:
    """Return the artifacts brief section."""

    return BriefSectionConfig(
        label="Share and Archive",
        eyebrow="Export handoff",
        summary="Shareable documents, reference JSON, and source evidence.",
        verdict=None,
        verdict_tone="accent",
        renderer=lambda: render_artifacts_section(result, flow_label),
    )


def _build_result_summary(result: AnalysisRunResult, flow_label: str) -> str:
    parts: list[str] = []
    if result.ats_audit is not None:
        parts.append(result.ats_audit.summary)
    if result.match_analysis is not None:
        parts.append(result.match_analysis.fit_summary)
    if parts:
        return "\n\n".join(parts)
    return f"Your {flow_label} is complete."


def _build_overview_metrics(result: AnalysisRunResult) -> list[tuple[str, int | str]]:
    metrics: list[tuple[str, int | str]] = []

    if result.ats_audit is not None:
        metrics.append(("ATS", result.ats_audit.overall_ats_score))

    if result.match_analysis is not None:
        metrics.append(("Role Fit", result.match_analysis.overall_match_score))

    return metrics[:2]


def _derive_priority_actions(result: AnalysisRunResult) -> tuple[list[str], int]:
    return _derive_priority_actions_impl(result)


def _normalize_action_label(raw_action: str) -> str:
    return _normalize_action_label_impl(raw_action)


def _build_result_packet(
    result: AnalysisRunResult,
    flow_label: str,
    display_claim_validation: ClaimValidationResult | None = None,
) -> dict[str, object]:
    if display_claim_validation is None:
        display_claim_validation = _display_claim_validation_result(result)
    packet: dict[str, object] = {
        "flow": flow_label,
        "warnings": list(result.warnings),
        "session": result.session.model_dump(mode="json"),
    }
    payloads = {
        "parsed_document": result.parsed_document,
        "job_description": result.job_description,
        "candidate_profile": result.candidate_profile,
        "ats_audit": result.ats_audit,
        "match_analysis": result.match_analysis,
        "cv_rewrite": result.cv_rewrite,
        "cv_rewrite_grounding_review": result.cv_rewrite_grounding_review,
        "cover_letter": result.cover_letter,
        "cover_letter_grounding_review": result.cover_letter_grounding_review,
        "claim_validation": display_claim_validation,
        "interview_prep": result.interview_prep,
    }
    for key, model in payloads.items():
        if model is not None:
            packet[key] = _serialize_model_payload(model)
    return packet


def _serialize_model_payload(model: object) -> object:
    from pydantic import BaseModel

    if isinstance(model, BaseModel):
        return model.model_dump(mode="json")
    return model


def _structured_artifacts(packet: dict[str, object]) -> list[tuple[str, object, str]]:
    artifacts: list[tuple[str, str, str]] = [
        ("Candidate Profile JSON", "candidate_profile", "candidate-profile.json"),
        ("ATS Audit JSON", "ats_audit", "ats-audit.json"),
        ("Match Analysis JSON", "match_analysis", "match-analysis.json"),
        ("CV Rewrite JSON", "cv_rewrite", "cv-rewrite.json"),
        (
            "CV Rewrite Grounding Review JSON",
            "cv_rewrite_grounding_review",
            "cv-rewrite-grounding-review.json",
        ),
        ("Cover Letters JSON", "cover_letter", "cover-letters.json"),
        (
            "Cover Letter Grounding Review JSON",
            "cover_letter_grounding_review",
            "cover-letter-grounding-review.json",
        ),
        ("Trust Check JSON", "claim_validation", "trust-check.json"),
        ("Interview Prep JSON", "interview_prep", "interview-prep.json"),
    ]
    return [
        (label, packet[field], file_name)
        for label, field, file_name in artifacts
        if packet.get(field) is not None
    ]


def _group_interview_questions(
    interview_result: InterviewPrepResult,
) -> dict[str, list[InterviewQuestion]]:
    category_order = [
        "Experience",
        "Technical",
        "Behavioral",
        "Skill Gap",
        "General",
    ]
    grouped: dict[str, list[InterviewQuestion]] = {label: [] for label in category_order}
    for question in interview_result.questions:
        label = question.category.replace("_", " ").title()
        grouped.setdefault(label, []).append(question)
    return {label: grouped[label] for label in category_order if grouped.get(label)}


def _sort_requirement_matches(
    requirements: Sequence[RequirementMatch],
) -> list[RequirementMatch]:
    """Sort requirement matches from strongest to weakest score."""

    return sorted(requirements, key=lambda requirement: requirement.match_score, reverse=True)


def _sort_ats_issues(issues: Sequence[ATSIssue]) -> list[ATSIssue]:
    """Sort ATS issues from highest to lowest severity."""

    severity_order = {"high": 2, "medium": 1, "low": 0}
    return sorted(
        issues, key=lambda issue: severity_order.get(issue.severity.lower(), -1), reverse=True
    )


__all__ = [
    "render_result_overview",
    "render_result_brief",
    "render_profile_section",
    "render_ats_section",
    "render_match_section",
    "render_rewrite_section",
    "render_cover_letter_section",
    "render_claim_validation_section",
    "render_interview_section",
    "render_artifacts_section",
]
