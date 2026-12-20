import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from ai_cv_assistant.orchestrators import AnalysisRunResult
from ai_cv_assistant.schemas.ats import RewriteTarget
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
)
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.ui.components import (
    ACTION_BAND_KEY,
    ARTIFACTS_REGION_KEY,
    OVERVIEW_MAIN_KEY,
    OVERVIEW_RAIL_KEY,
    OVERVIEW_SHELL_KEY,
    RESULT_EDITORIAL_REGION_KEYS,
    SETUP_EDITORIAL_REGION_KEYS,
    SETUP_RAIL_KEY,
    WARNING_REGION_KEY,
    cleanup_temp_files,
    inject_styles,
    persist_uploaded_file,
    render_artifacts_section,
    render_claim_validation_section,
    render_match_section,
    render_profile_section,
    render_result_overview,
    streamlit_key_selector,
    tone_label,
)
from ai_cv_assistant.ui.evidence import ResolvedEvidence
from ai_cv_assistant.ui.render.cards import (
    _split_letter_paragraphs,
    highlight_unsupported_text,
    render_claim_validation_finding,
)
from ai_cv_assistant.ui.render.primitives import render_rich_copy

CONTRACT_EDITORIAL_REGION_KEYS = (*RESULT_EDITORIAL_REGION_KEYS,)
EDITORIAL_LAYOUT_SELECTORS = tuple(
    streamlit_key_selector(key) for key in CONTRACT_EDITORIAL_REGION_KEYS
)
SETUP_EDITORIAL_LAYOUT_SELECTORS = tuple(
    streamlit_key_selector(key) for key in SETUP_EDITORIAL_REGION_KEYS
)


class FakeUploadedFile:
    def __init__(self, name: str, payload: bytes) -> None:
        self.name = name
        self._payload = payload

    def getbuffer(self) -> memoryview:
        return memoryview(self._payload)


def test_persist_uploaded_file_writes_bytes_to_temp_path() -> None:
    uploaded_file = FakeUploadedFile("resume.pdf", b"resume-bytes")

    temp_path = persist_uploaded_file(uploaded_file, prefix="cv")
    try:
        assert temp_path.exists()
        assert temp_path.suffix == ".pdf"
        assert temp_path.read_bytes() == b"resume-bytes"
        assert temp_path.name.startswith("career-copilot-cv-")
    finally:
        cleanup_temp_files([temp_path])


def test_cleanup_temp_files_removes_created_paths(tmp_path: Path) -> None:
    first = tmp_path / "first.tmp"
    second = tmp_path / "second.tmp"
    first.write_text("first", encoding="utf-8")
    second.write_text("second", encoding="utf-8")

    cleanup_temp_files([first, second])

    assert not first.exists()
    assert not second.exists()


def test_cleanup_temp_files_swallows_unlink_errors(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = tmp_path / "locked.tmp"
    path.write_text("locked", encoding="utf-8")

    def broken_unlink(self: Path, *, missing_ok: bool = False) -> None:
        raise OSError("busy")

    monkeypatch.setattr(Path, "unlink", broken_unlink)

    cleanup_temp_files([path])


def test_tone_label_returns_user_facing_copy() -> None:
    assert tone_label("tech_focused") == "Technical"


def test_split_letter_paragraphs_prefers_blank_line_separation() -> None:
    paragraphs = _split_letter_paragraphs(
        "Dear Hiring Manager,\n\nI am writing to apply for the role.\n\nSincerely,\nJane Doe"
    )

    assert paragraphs == [
        "Dear Hiring Manager,",
        "I am writing to apply for the role.",
        "Sincerely,\nJane Doe",
    ]


def test_highlight_unsupported_text_wraps_exact_observed_text() -> None:
    finding = ClaimValidationFinding(
        location="letters[0].content",
        observed_text="support cross-team experimentation",
        reason="This overstates supported collaboration scope.",
    )

    rendered = highlight_unsupported_text(
        "I am eager to support cross-team experimentation and collaboration.",
        [finding],
    )

    assert "cc-unsupported-inline" in rendered
    assert "support cross-team experimentation" in rendered


def test_render_claim_validation_section_filters_to_unsupported_findings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    validation_result = ClaimValidationResult(
        validation_summary="Validation summary",
        cover_letter_review=ClaimValidationArtifactReview(
            summary="Cover letter review",
            supported_findings=[
                ClaimValidationFinding(
                    location="letters[0].content",
                    observed_text="Grounded line",
                    reason="Supported by the CV.",
                )
            ],
            unsupported_findings=[
                ClaimValidationFinding(
                    location="letters[0].content",
                    observed_text="Ungrounded line",
                    reason="Not supported by the CV.",
                )
            ],
        ),
    )
    review_calls: list[dict[str, object]] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.radio",
        lambda *args, **kwargs: "Needs proof only",
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_metric_row",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_claim_validation_artifact_review",
        lambda label, review, **kwargs: review_calls.append({"label": label, **kwargs}),
    )

    render_claim_validation_section(validation_result)

    assert len(review_calls) == 1
    assert review_calls[0]["label"] == "Cover letter"
    assert review_calls[0]["supported_findings"] == []
    unsupported = review_calls[0]["unsupported_findings"]
    assert isinstance(unsupported, list)
    assert unsupported[0].observed_text == "Ungrounded line"


def test_split_letter_paragraphs_falls_back_to_single_line_blocks() -> None:
    paragraphs = _split_letter_paragraphs(
        "Dear Hiring Manager,\n"
        "I am writing to apply for the role.\n"
        "Thank you for your time.\n"
        "Sincerely,\n"
        "Jane Doe"
    )

    assert paragraphs == [
        "Dear Hiring Manager,",
        "I am writing to apply for the role.",
        "Thank you for your time.",
        "Sincerely,",
        "Jane Doe",
    ]


def test_render_rich_copy_wraps_the_lead_sentence(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: list[str] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.primitives.st.markdown",
        lambda markup, *args, **kwargs: captured.append(str(markup)),
    )

    render_rich_copy("First sentence. Second sentence.")

    assert captured
    assert '<p class="cc-rich-copy__paragraph cc-rich-copy__paragraph--lead">' in captured[0]
    assert '<span class="cc-rich-copy__lead">First sentence. </span>' in captured[0]
    assert "Second sentence." in captured[0]


def test_render_rich_copy_leaves_muted_copy_plain(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: list[str] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.primitives.st.markdown",
        lambda markup, *args, **kwargs: captured.append(str(markup)),
    )

    render_rich_copy("First sentence. Second sentence.", muted=True)

    assert captured
    assert '<p class="cc-rich-copy__paragraph">' in captured[0]
    assert "cc-rich-copy__lead" not in captured[0]


def test_inject_styles_includes_editorial_layout_selectors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    css = _capture_injected_styles(monkeypatch)
    for selector in SETUP_EDITORIAL_LAYOUT_SELECTORS:
        assert selector in css
    for selector in EDITORIAL_LAYOUT_SELECTORS:
        assert selector in css


def test_inject_styles_uses_keyed_setup_shell_rules_instead_of_dead_markup_selectors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    css = _capture_injected_styles(monkeypatch)
    assert ".cc-setup-shell {" not in css
    assert ".cc-setup-rail {" not in css
    assert streamlit_key_selector(SETUP_EDITORIAL_REGION_KEYS[0]) in css
    assert streamlit_key_selector(SETUP_RAIL_KEY) in css


def test_inject_styles_includes_responsive_editorial_shell_rules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    css = _capture_injected_styles(monkeypatch)
    assert f"{streamlit_key_selector(SETUP_EDITORIAL_REGION_KEYS[0])} .stHorizontalBlock" in css
    assert f"{streamlit_key_selector(OVERVIEW_SHELL_KEY)} .stHorizontalBlock" in css
    assert "flex-wrap: wrap;" in css
    assert "gap: var(--cc-space-sm);" in css
    assert "gap: var(--cc-space-md);" in css
    assert (
        f"{streamlit_key_selector(SETUP_EDITORIAL_REGION_KEYS[0])} .stHorizontalBlock > .stColumn"
        in css
    )
    assert f"{streamlit_key_selector(OVERVIEW_SHELL_KEY)} .stHorizontalBlock > .stColumn" in css
    assert (
        re.search(
            r"(?ms)^\s*\.stHorizontalBlock\s*\{[^}]*flex-direction\s*:\s*column\s*;",
            css,
        )
        is None
    )
    assert (
        re.search(
            r"(?ms)^\s*\.stHorizontalBlock\s*>\s*\.stColumn\s*\{[^}]*flex\s*:\s*1\s+1\s+100%\s*!important\s*;",
            css,
        )
        is None
    )


def test_inject_styles_gives_quiet_rails_and_stronger_action_warning_regions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    css = _capture_injected_styles(monkeypatch)
    assert streamlit_key_selector(SETUP_RAIL_KEY) in css
    assert streamlit_key_selector(OVERVIEW_RAIL_KEY) in css
    assert "var(--cc-shell-surface-accent)" in css
    assert "var(--cc-shell-surface-warning)" in css
    assert streamlit_key_selector(ACTION_BAND_KEY) in css
    assert streamlit_key_selector(WARNING_REGION_KEY) in css
    assert streamlit_key_selector(ARTIFACTS_REGION_KEY) in css
    assert "color-mix(in srgb, var(--cc-danger) 30%, var(--cc-warning));" in css


def test_inject_styles_tokenizes_control_and_expander_color_states(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    css = _capture_injected_styles(monkeypatch)

    assert "var(--cc-control-pill-hover-surface)" in css
    assert "var(--cc-control-pill-selected-surface)" in css
    assert "var(--cc-export-surface)" in css
    assert "var(--cc-expander-surface)" in css
    assert "var(--cc-expander-hover-surface)" in css
    assert "var(--cc-uploader-surface)" in css
    assert "var(--cc-uploader-hover-surface)" in css
    assert "var(--cc-alert-surface)" in css
    assert "var(--cc-priority-surface)" in css
    assert "var(--cc-question-surface)" in css
    assert "var(--cc-star-surface)" in css
    assert "var(--cc-match-surface)" in css
    assert "rgb(232, 226, 227)" not in css
    assert "rgba(86, 82, 89, 0.38)" not in css


def test_inject_styles_does_not_cap_setup_intro_copy_width(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    css = _capture_injected_styles(monkeypatch)
    assert ".cc-setup-main__title" in css
    assert ".cc-setup-main__body" in css
    assert "max-width: 20ch;" not in css
    assert "max-width: 40ch;" not in css


def test_inject_styles_accents_issue_fix_labels_and_section_leads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    css = _capture_injected_styles(monkeypatch)

    assert re.search(
        r"(?ms)\.cc-advice-pair \{(?=[^}]*gap:\s*var\(--cc-space-2xs\);)"
        r"(?=[^}]*padding-left:\s*var\(--cc-space-sm\);)"
        r"(?=[^}]*border-left:\s*0\.18rem solid)[^}]*\}",
        css,
    )
    assert re.search(
        r"(?ms)\.cc-advice-pair__label \{(?=[^}]*font-size:\s*0\.84rem;)"
        r"(?=[^}]*font-weight:\s*var\(--cc-weight-bold\);)"
        r"(?=[^}]*letter-spacing:\s*0\.1em;)[^}]*\}",
        css,
    )
    assert ".cc-advice-pair--issue {" in css
    assert ".cc-advice-pair--fix {" in css
    assert ".cc-advice-pair--issue .cc-advice-pair__label {" in css
    assert ".cc-advice-pair--fix .cc-advice-pair__label {" in css
    assert ".cc-advice-pair--issue .cc-advice-pair__text {" in css
    assert ".cc-advice-pair--fix .cc-advice-pair__text {" in css
    assert re.search(
        r"(?ms)\.cc-section-intro__subtitle \{(?=[^}]*color:\s*var\(--cc-muted\);)"
        r"(?=[^}]*font-size:\s*var\(--cc-text-body-lg\);)"
        r"(?=[^}]*line-height:\s*var\(--cc-leading-body\);)[^}]*\}",
        css,
    )
    subtitle_block = re.search(r"(?ms)\.cc-section-intro__subtitle \{([^}]*)\}", css)
    assert subtitle_block is not None
    assert "border-left:" not in subtitle_block.group(1)
    lead_block = re.search(r"(?ms)\.cc-rich-copy__paragraph--lead \{([^}]*)\}", css)
    assert lead_block is not None
    lead_css = lead_block.group(1)
    assert "color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong));" in lead_css
    assert "font-size: var(--cc-text-body-lg);" in lead_css
    assert "font-weight: var(--cc-weight-regular);" in lead_css
    assert "line-height: var(--cc-leading-body);" in lead_css
    assert "margin-bottom: var(--cc-space-sm);" in lead_css
    assert "text-wrap: pretty;" in lead_css
    assert "hyphens: auto;" in lead_css

    lead_span_block = re.search(
        r"(?ms)\.cc-rich-copy__lead \{([^}]*)\}",
        css,
    )
    assert lead_span_block is not None
    lead_span_css = lead_span_block.group(1)
    assert "color: var(--cc-text);" in lead_span_css
    assert "font-weight: var(--cc-weight-semibold);" in lead_span_css
    assert "text-decoration-line: underline;" in lead_span_css
    assert "text-decoration-thickness: 0.09em;" in lead_span_css
    assert "text-underline-offset: 0.14em;" in lead_span_css
    assert ".cc-rich-copy:not(.cc-rich-copy--muted) p:first-child" not in css
    assert ".cc-rich-copy p:last-child:not(:first-child)" not in css
    safer_block = re.search(r"(?ms)\.cc-finding-card--safer \{([^}]*)\}", css)
    assert safer_block is not None
    safer_css = safer_block.group(1)
    assert "display: flex;" in safer_css
    assert "flex-direction: column;" in safer_css
    assert "justify-content: center;" in safer_css
    assert "min-height: 100%;" in safer_css
    assert "padding-top: calc(var(--cc-result-card-padding) + 1.9rem);" in safer_css
    safer_label_block = re.search(
        r"(?ms)\.cc-finding-card--safer \.cc-finding-card__label \{([^}]*)\}",
        css,
    )
    assert safer_label_block is not None
    safer_label_css = safer_label_block.group(1)
    assert "position: absolute;" in safer_label_css
    assert "top: var(--cc-result-card-padding);" in safer_label_css
    assert "left: var(--cc-result-card-padding);" in safer_label_css
    assert "margin-bottom: 0;" in safer_label_css
    assert ".cc-finding-card__quote," in css
    assert ".cc-finding-card__reason {" in css
    assert "text-align: justify;" in css
    safer_quote_block = re.search(
        r"(?ms)\.cc-finding-card--safer \.cc-finding-card__quote \{([^}]*)\}",
        css,
    )
    assert safer_quote_block is not None
    safer_quote_css = safer_quote_block.group(1)
    assert "align-self: stretch;" in safer_quote_css
    assert "margin: 0;" in safer_quote_css
    assert "text-align: justify;" in safer_quote_css
    assert ".st-key-profile-hero-grid" in css
    assert "stHorizontalBlock" in css
    assert "align-items: start;" in css
    assert "justify-content: space-between;" in css
    assert "width: 100%;" in css
    assert "min-width: 0;" in css
    assert "width: 21.5rem !important;" in css
    assert "margin-top: -3.1rem;" in css
    assert ".cc-guidance--fit-points .cc-guidance__list li" in css


def test_inject_styles_rewrite_plan_has_dedicated_section_and_priority_tokens(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    css = _capture_injected_styles(monkeypatch)

    assert ".cc-rewrite-section__title" in css
    assert "st-key-cc-rewrite-section-" in css
    assert ".cc-rewrite-item-row" in css
    assert ".cc-rewrite-guidance-item" in css
    assert ".cc-rewrite-priority-chip--high" in css
    assert ".cc-rewrite-priority-chip--medium" in css
    assert ".cc-rewrite-priority-chip--low" in css
    assert ".cc-guidance--rewrite::before" in css
    assert ".cc-rewrite-guidance-item::before" in css
    assert ".cc-copy-block::before," in css


def test_inject_styles_rewrite_plan_uses_start_aligned_guidance_and_muted_copy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    css = _capture_injected_styles(monkeypatch)

    assert ".cc-guidance .cc-inline-note," in css
    assert "text-align: start;" in css
    assert (
        ".cc-guidance .cc-inline-note,\n.cc-guidance__list,\n.cc-guidance__tags,\n.cc-guidance__list li {\n    text-align: justify;\n}"
        not in css
    )


def test_inject_styles_gives_trust_check_surfaces_a_distinct_risk_lane(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    css = _capture_injected_styles(monkeypatch)

    assert ".cc-finding-card--warn {" in css
    assert "color-mix(in srgb, var(--cc-danger) 30%, var(--cc-result-card-border));" in css
    assert ".cc-finding-card--warn .cc-finding-card__quote {" in css
    assert "color-mix(in srgb, var(--cc-text) 86%, var(--cc-danger));" in css
    assert ".cc-guidance--warn {" in css
    assert "color-mix(in srgb, var(--cc-danger) 26%, var(--cc-warning));" in css
    assert ".cc-guidance--warn .cc-tag--marginal {" in css
    assert "color-mix(in srgb, var(--cc-danger) 44%, var(--cc-warning));" in css
    assert ".cc-unsupported-inline {" in css
    assert (
        "box-shadow: inset 0 -0.08rem 0 color-mix(in srgb, var(--cc-danger-soft) 74%, transparent);"
        in css
    )


def test_inject_styles_strengthens_global_section_surface_separation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    css = _capture_injected_styles(monkeypatch)

    assert "--cc-shell-surface-danger:" in css
    assert "--cc-result-card-surface-risk:" in css
    assert streamlit_key_selector(WARNING_REGION_KEY) in css
    assert "var(--cc-shell-surface-danger)" in css
    assert streamlit_key_selector(ARTIFACTS_REGION_KEY) in css
    assert "var(--cc-shell-surface-info)" in css


def test_inject_styles_reduces_editorial_eyebrow_overuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    css = _capture_injected_styles(monkeypatch)

    section_intro_eyebrow = re.search(r"(?ms)\.cc-section-intro__eyebrow \{([^}]*)\}", css)
    assert section_intro_eyebrow is not None
    assert "text-transform: none;" in section_intro_eyebrow.group(1)
    assert "var(--cc-warning);" not in section_intro_eyebrow.group(1)

    subsection_eyebrow = re.search(r"(?ms)\.cc-subsection-heading__eyebrow \{([^}]*)\}", css)
    assert subsection_eyebrow is not None
    assert "text-transform: none;" in subsection_eyebrow.group(1)

    guidance_eyebrow = re.search(r"(?ms)\.cc-guidance__eyebrow \{([^}]*)\}", css)
    assert guidance_eyebrow is not None
    assert "text-transform: none;" in guidance_eyebrow.group(1)

    assert ".cc-overview-main__eyebrow," in css
    assert ".cc-overview-rail__eyebrow {" in css
    assert "text-transform: none;" in css


def test_inject_styles_injects_full_css_on_every_call(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: list[str] = []
    session_state: dict[str, object] = {}

    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.session_state", session_state)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.component_html",
        lambda markup, **kwargs: captured.append(markup),
    )

    inject_styles()
    inject_styles()

    assert len(captured) == 2
    assert len(captured[0]) == len(captured[1])


def test_render_result_overview_keeps_summary_without_priority_action_markup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.support.ui_result_support import build_analysis_result

    markdown_calls: list[str] = []
    inline_notes: list[str] = []

    base_result = build_analysis_result()
    assert base_result.ats_audit is not None
    assert base_result.match_analysis is not None
    assert base_result.cv_rewrite is not None
    assert base_result.interview_prep is not None

    result = AnalysisRunResult(
        session=base_result.session,
        parsed_document=base_result.parsed_document,
        job_description=base_result.job_description,
        candidate_profile=base_result.candidate_profile,
        ats_audit=base_result.ats_audit.model_copy(
            update={
                "rewrite_targets": [
                    RewriteTarget(
                        section="ATTRIBUTES",
                        current_problem="Narrative personal quotes add little ATS value.",
                        suggested_fix=(
                            "Remove the ATTRIBUTES section or relocate personal qualities into a "
                            "brief professional summary if desired, focusing the CV content on "
                            "concrete skills and experiences."
                        ),
                    ),
                    RewriteTarget(
                        section="ABOUT",
                        current_problem="The summary is not aligned to the target role.",
                        suggested_fix=(
                            "Rewrite ABOUT (or SUMMARY) to clearly state career goals, relevant "
                            "skills, and how the candidate intends to contribute to roles like the "
                            "one described, using keywords from the job description to increase ATS "
                            "matching."
                        ),
                    ),
                ]
            }
        ),
        match_analysis=base_result.match_analysis.model_copy(
            update={
                "missing_skills": [
                    "No concrete examples of working with data to generate actionable insights",
                    "Missing demonstration of preparing presentations and materials for decision-making",
                    "Lack of explicit cross-team collaboration experience",
                    "Insufficient experience conducting business analyses and identifying automation opportunities",
                ]
            }
        ),
        cv_rewrite=base_result.cv_rewrite.model_copy(
            update={
                "sections": [
                    section.model_copy(
                        update={
                            "items": [
                                *section.items,
                                section.items[0].model_copy(
                                    update={
                                        "title": "Expand AI software engineer role description at Acme Robotics"
                                    }
                                ),
                                section.items[1].model_copy(
                                    update={
                                        "guidance": (
                                            "Reformat the SKILLS section into concise bullet points "
                                            "or categories, linking each skill group to relevant "
                                            "projects or work experience to improve keyword-context "
                                            "association."
                                        )
                                    }
                                ),
                            ]
                        }
                    )
                    for section in base_result.cv_rewrite.sections
                ]
            }
        ),
        cover_letter=base_result.cover_letter,
        claim_validation=ClaimValidationResult(
            validation_summary="Trust check found unsupported points.",
            cover_letter_review=ClaimValidationArtifactReview(
                summary="Cover letter review complete."
            ),
            cv_rewrite_review=ClaimValidationArtifactReview(
                summary="CV rewrite review complete.",
                unsupported_findings=[
                    ClaimValidationFinding(
                        location="cv_rewrite.sections[0].items[0]",
                        observed_text="Led AI adoption across different teams",
                        safer_rewrite=(
                            "State this as experimentation support rather than established "
                            "cross-team leadership"
                        ),
                        reason="The CV does not show cross-team leadership for AI adoption.",
                    )
                ],
            ),
        ),
        interview_prep=base_result.interview_prep.model_copy(
            update={
                "weak_areas": [
                    "No clear evidence of assisting with AI-driven experiments and testing",
                    "Limited proof of researching AI tools and practical applications beyond development",
                ]
            }
        ),
        warnings=(),
    )

    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.container",
        lambda *args, **kwargs: _FakeBlock(),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.columns",
        lambda spec, **kwargs: tuple(
            _FakeBlock() for _ in range(spec if isinstance(spec, int) else len(spec))
        ),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.markdown",
        lambda value, *args, **kwargs: markdown_calls.append(str(value)),
    )
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.write", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.caption", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_metric_row",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_rich_copy",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_inline_note",
        lambda message, *args, **kwargs: inline_notes.append(str(message)),
    )

    render_result_overview(result, "Full Review")

    combined = "\n".join(markdown_calls)
    assert "cc-overview-actions__item" not in combined
    assert "Polish before reuse" in combined
    assert not any("more issues" in note for note in inline_notes)


def test_render_result_overview_shows_no_overflow_note_when_actions_fit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.support.ui_result_support import build_analysis_result

    inline_notes: list[str] = []
    result = build_analysis_result()

    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.container",
        lambda *args, **kwargs: _FakeBlock(),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.columns",
        lambda *args, **kwargs: (_FakeBlock(), _FakeBlock()),
    )
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.markdown", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.write", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.caption", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_inline_note",
        lambda message, *args, **kwargs: inline_notes.append(str(message)),
    )

    render_result_overview(result, "Full Review")

    assert not any("more issues" in note for note in inline_notes)


def test_key_fit_points_render_in_candidate_profile_not_role_fit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.support.ui_result_support import build_analysis_result

    result = build_analysis_result()
    assert result.candidate_profile is not None
    assert result.match_analysis is not None

    guidance_calls: list[tuple[str, tuple[str, ...], dict[str, object]]] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_rich_copy",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_inline_note",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_subsection_heading",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_text_label",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_tag_list",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_contact_card",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_experience",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_education",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_projects",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_metric_row",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_guidance_tags",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_requirement_group",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.container",
        lambda *args, **kwargs: _FakeBlock(),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.columns",
        lambda *args, **kwargs: (_FakeBlock(), _FakeBlock()),
    )
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.markdown", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.caption", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_guidance_list",
        lambda title, items, **kwargs: guidance_calls.append((title, tuple(items), kwargs)),
    )

    render_profile_section(
        result.candidate_profile,
        result.parsed_document,
        result.job_description,
        result.match_analysis,
    )
    render_match_section(result.match_analysis)

    key_fit_calls = [call for call in guidance_calls if call[0] == "Key Fit Points"]
    assert len(key_fit_calls) == 1
    assert key_fit_calls[0][1] == tuple(result.match_analysis.key_fit_points)
    assert key_fit_calls[0][2]["tone"] == "support"
    assert key_fit_calls[0][2]["class_name"] == "cc-guidance--fit-points"


def test_render_match_section_uses_explicit_empty_state_for_missing_skills(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = MatchAnalysisResult(
        overall_match_score=63,
        matched_requirements=[],
        partial_matches=[],
        missing_skills=[],
        strongest_cv_evidence=["Evidence 1"],
        fit_summary="Summary",
    )
    guidance_calls: list[tuple[str, tuple[str, ...], dict[str, object]]] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_rich_copy",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_inline_note",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_metric_row",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_guidance_tags",
        lambda title, items, **kwargs: guidance_calls.append((title, tuple(items), kwargs)),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_guidance_list",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_requirement_group",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.container",
        lambda *args, **kwargs: _FakeBlock(),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.columns",
        lambda *args, **kwargs: (_FakeBlock(), _FakeBlock()),
    )
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.markdown", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.caption", lambda *args, **kwargs: None)

    render_match_section(result)

    missing_skills_call = next(call for call in guidance_calls if call[0] == "Missing Skills")
    assert missing_skills_call[1] == ()
    assert missing_skills_call[2]["empty_message"] == "No missing skills identified."


def test_render_claim_validation_section_renders_all_artifacts_without_advisory_toggle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    validation_result = ClaimValidationResult(
        validation_summary="Validation summary",
        cover_letter_review=ClaimValidationArtifactReview(
            summary="Cover letter review",
            advisory_notes=["Keep the opening tighter."],
        ),
        cv_rewrite_review=ClaimValidationArtifactReview(
            summary="CV rewrite review",
            advisory_notes=["Move this note into Rewrite Plan."],
        ),
        interview_prep_review=ClaimValidationArtifactReview(
            summary="Interview prep review",
            advisory_notes=["Move this note into Interview Prep."],
        ),
    )
    review_calls: list[str] = []
    summary_calls: list[str] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.radio",
        lambda *args, **kwargs: "All findings",
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_rich_copy",
        lambda value, *args, **kwargs: summary_calls.append(str(value)),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_inline_note",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_metric_row",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_claim_validation_artifact_review",
        lambda label, review, **kwargs: review_calls.append(label),
    )

    render_claim_validation_section(validation_result)

    assert summary_calls == []
    assert review_calls == ["Cover letter", "CV rewrite", "Interview prep"]


def test_render_claim_validation_finding_uses_split_dossier_panels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    finding = ClaimValidationFinding(
        location="Experience section",
        observed_text="Built a training pipeline for autonomous driving.",
        reason="The CV shows support work, not ownership of the whole pipeline.",
        safer_rewrite="Supported training pipeline development for autonomous driving.",
    )
    evidence = (
        ResolvedEvidence(
            excerpt="Contributed to BeamNG autonomous driver policy training.",
            source_type="profile_provenance",
            source_label="Project provenance",
            match_reason="Resolved from stored profile provenance.",
        ),
    )
    markup_calls: list[str] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.cards.st.markdown",
        lambda value, *args, **kwargs: markup_calls.append(str(value)),
    )

    render_claim_validation_finding(
        finding,
        tone="warn",
        finding_type="Claim",
        index=2,
        is_supported=False,
        source_evidence=evidence,
        show_unresolved_evidence=False,
        generated_text_anchor_id="generated-anchor",
        source_text_anchor_id="source-anchor",
    )

    assert len(markup_calls) == 1
    markup = markup_calls[0]
    assert "cc-finding-dossier" in markup
    assert "cc-finding-dossier__pane--verdict" in markup
    assert "cc-finding-dossier__pane--rewrite" in markup
    assert "cc-finding-dossier__pane--evidence" in markup
    assert "Rewrite guidance" in markup or "Safer option" in markup
    assert "Source evidence" in markup
    assert "BeamNG autonomous driver policy training" in markup
    assert "generated-anchor" in markup
    assert "source-anchor" in markup


class _FakeBlock:
    def __enter__(self) -> "_FakeBlock":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        return False


def _capture_injected_styles(monkeypatch: pytest.MonkeyPatch) -> str:
    captured: list[str] = []

    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.session_state", {})
    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.component_html",
        lambda markup, **kwargs: captured.append(markup),
    )

    inject_styles()

    assert captured
    return captured[0]


def test_render_result_overview_uses_keyed_editorial_regions_in_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.support.ui_result_support import build_analysis_result

    result = replace(build_analysis_result(), warnings=("Check the dates.",))
    events: list[tuple[str, str]] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.primitives.render_section_intro",
        lambda *args, **kwargs: events.append(("intro", "Executive Summary")),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.container",
        lambda *args, **kwargs: (
            events.append(("container", kwargs.get("key") or "")) or _FakeBlock()
        ),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.columns",
        lambda *args, **kwargs: (_FakeBlock(), _FakeBlock()),
    )
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.markdown", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.write", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.caption", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.warning", lambda *args, **kwargs: None)

    render_result_overview(result, "Full Review")

    assert events[0] == ("container", "cc-overview-intro")
    assert events[1] == ("intro", "Executive Summary")
    container_keys = [value for event, value in events if event == "container"]
    ordered_region_keys = [
        OVERVIEW_SHELL_KEY,
        OVERVIEW_MAIN_KEY,
    ]
    start_index = 0
    for key in ordered_region_keys:
        start_index = container_keys.index(key, start_index) + 1


def test_render_result_overview_keeps_warnings_out_of_quick_actions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.support.ui_result_support import build_analysis_result

    warning_calls: list[str] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.container",
        lambda *args, **kwargs: _FakeBlock(),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.columns",
        lambda *args, **kwargs: (_FakeBlock(), _FakeBlock()),
    )
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.markdown", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.write", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.styles.st.caption", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.styles.st.warning",
        lambda message, *args, **kwargs: warning_calls.append(str(message)),
    )

    render_result_overview(
        replace(build_analysis_result(), warnings=("Check the dates.",)),
        "Full Review",
    )

    assert warning_calls == []


def test_render_artifacts_section_uses_keyed_artifacts_region(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.support.ui_result_support import build_analysis_result

    keys: list[str] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.container",
        lambda *args, **kwargs: keys.append(kwargs.get("key") or "") or _FakeBlock(),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.columns",
        lambda spec, **kwargs: tuple(
            _FakeBlock() for _ in range(spec if isinstance(spec, int) else len(spec))
        ),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.caption", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.download_button", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.markdown", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.toggle", lambda *args, **kwargs: False
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.expander", lambda *args, **kwargs: _FakeBlock()
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.text_area", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.io.artifacts.st.download_button", lambda *args, **kwargs: None
    )
    monkeypatch.setattr("ai_cv_assistant.ui.io.artifacts.st.code", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.io.artifacts.st.button", lambda *args, **kwargs: False)
    monkeypatch.setattr("ai_cv_assistant.ui.io.artifacts.st.toast", lambda *args, **kwargs: None)

    render_artifacts_section(build_analysis_result(), "Full Review")

    assert ARTIFACTS_REGION_KEY in keys


def test_render_artifacts_section_exposes_export_packet_download(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.support.ui_result_support import build_analysis_result

    labels: list[str] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.container",
        lambda *args, **kwargs: _FakeBlock(),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.columns",
        lambda spec, **kwargs: tuple(
            _FakeBlock() for _ in range(spec if isinstance(spec, int) else len(spec))
        ),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.download_button",
        lambda *args, **kwargs: labels.append(str(kwargs.get("label") or args[0])),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.export.rendering.st.download_button",
        lambda *args, **kwargs: labels.append(str(kwargs.get("label") or args[0])),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.caption", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.markdown", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.toggle", lambda *args, **kwargs: False
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.expander", lambda *args, **kwargs: _FakeBlock()
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.st.text_area", lambda *args, **kwargs: None
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.export.rendering.st.columns",
        lambda spec, **kwargs: tuple(
            _FakeBlock() for _ in range(spec if isinstance(spec, int) else len(spec))
        ),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.io.artifacts.st.download_button",
        lambda *args, **kwargs: labels.append(str(kwargs.get("label") or args[0])),
    )
    monkeypatch.setattr("ai_cv_assistant.ui.io.artifacts.st.code", lambda *args, **kwargs: None)
    monkeypatch.setattr("ai_cv_assistant.ui.io.artifacts.st.button", lambda *args, **kwargs: False)
    monkeypatch.setattr("ai_cv_assistant.ui.io.artifacts.st.toast", lambda *args, **kwargs: None)

    render_artifacts_section(build_analysis_result(), "Full Review")

    assert "Download share packet (.zip)" in labels


def test_render_source_preview_shows_shortened_excerpt_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ai_cv_assistant.ui.io.artifacts import render_source_preview

    code_calls: list[str] = []
    caption_calls: list[str] = []

    monkeypatch.setattr("ai_cv_assistant.ui.io.artifacts.st.toggle", lambda *args, **kwargs: False)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.io.artifacts.st.code",
        lambda content, **kwargs: code_calls.append(str(content)),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.io.artifacts.st.caption",
        lambda message, **kwargs: caption_calls.append(str(message)),
    )

    content = "\n".join(f"line {index}" for index in range(120))
    render_source_preview(content, key="preview")

    assert code_calls
    assert code_calls[0] != content
    assert len(code_calls[0].splitlines()) < len(content.splitlines())
    assert any("Source evidence preview." in caption for caption in caption_calls)
    assert any("Shortened preview" in caption for caption in caption_calls)


def test_render_source_preview_can_reveal_full_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ai_cv_assistant.ui.io.artifacts import render_source_preview

    code_calls: list[str] = []

    monkeypatch.setattr("ai_cv_assistant.ui.io.artifacts.st.toggle", lambda *args, **kwargs: True)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.io.artifacts.st.code",
        lambda content, **kwargs: code_calls.append(str(content)),
    )
    monkeypatch.setattr("ai_cv_assistant.ui.io.artifacts.st.caption", lambda *args, **kwargs: None)

    content = "\n".join(f"line {index}" for index in range(120))
    render_source_preview(content, key="preview")

    assert code_calls == [content]


def test_render_json_artifact_shows_debug_only_caption(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ai_cv_assistant.ui.io.artifacts import render_json_artifact

    captions: list[str] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.io.artifacts.st.expander", lambda *args, **kwargs: _FakeBlock()
    )
    monkeypatch.setattr("ai_cv_assistant.ui.io.artifacts.st.code", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.io.artifacts.st.columns",
        lambda spec, **kwargs: tuple(
            _FakeBlock() for _ in range(spec if isinstance(spec, int) else len(spec))
        ),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.io.artifacts.st.download_button", lambda *args, **kwargs: None
    )
    monkeypatch.setattr("ai_cv_assistant.ui.io.artifacts.st.button", lambda *args, **kwargs: False)
    monkeypatch.setattr("ai_cv_assistant.ui.io.artifacts.st.toast", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        "ai_cv_assistant.ui.io.artifacts.st.caption",
        lambda message, **kwargs: captions.append(str(message)),
    )

    render_json_artifact("Review JSON", {"status": "ok"}, "review.json")

    assert "Debug export only. Use the Documents column for shareable files." in captions
