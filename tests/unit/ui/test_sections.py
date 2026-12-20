from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any, cast

import pytest
from tests.support.ui_result_support import (
    build_analysis_result,
    build_ats_only_result,
    build_cover_letter_only_result,
    build_interview_only_result,
    build_multilingual_analysis_result,
)

from ai_cv_assistant.orchestrators import AnalysisRunResult
from ai_cv_assistant.schemas.ats import ATSIssue
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
)
from ai_cv_assistant.schemas.grounding import GroundingIssue, GroundingReviewResult
from ai_cv_assistant.schemas.matching import RequirementItem, RequirementMatch
from ai_cv_assistant.schemas.rewrite import CVRewriteResult, RewritePlanItem, RewritePlanSection
from ai_cv_assistant.ui.priority_actions import derive_priority_actions
from ai_cv_assistant.ui.render import ReviewWorkspaceExtensionContext, ReviewWorkspaceExtensionSlot
from ai_cv_assistant.ui.render.sections import (
    _advice_pair_markup,
    _build_brief_sections,
    _build_human_export_groups,
    _build_result_packet,
    _build_result_summary,
    _display_claim_validation_result,
    _sort_ats_issues,
    _sort_requirement_matches,
    _structured_artifacts,
    render_result_brief,
)


def test_sort_requirement_matches_orders_by_match_score_descending() -> None:
    requirements = [
        RequirementMatch(
            requirement=RequirementItem(requirement="Low score"),
            match_score=61,
            matched=True,
        ),
        RequirementMatch(
            requirement=RequirementItem(requirement="High score"),
            match_score=88,
            matched=True,
        ),
        RequirementMatch(
            requirement=RequirementItem(requirement="Mid score"),
            match_score=74,
            matched=True,
        ),
    ]

    ordered = _sort_requirement_matches(requirements)

    assert [requirement.requirement.requirement for requirement in ordered] == [
        "High score",
        "Mid score",
        "Low score",
    ]


def test_sort_ats_issues_orders_by_severity_descending() -> None:
    issues = [
        ATSIssue(title="Low", severity="low", explanation="low issue"),
        ATSIssue(title="High", severity="high", explanation="high issue"),
        ATSIssue(title="Medium", severity="medium", explanation="medium issue"),
    ]

    ordered = _sort_ats_issues(issues)

    assert [issue.title for issue in ordered] == ["High", "Medium", "Low"]


def test_build_result_summary_keeps_english_dynamic_content_for_english_runs() -> None:
    result = build_analysis_result()

    summary = _build_result_summary(result, "Full Review")

    assert "Solid ATS baseline with some role-specific gaps." in summary
    assert "Strong analytics fit with ETL gaps." in summary
    assert "Lead with dashboard and SQL evidence." not in summary
    assert "Grounding review complete." not in summary


def test_derive_priority_actions_keeps_english_wrapper_flow() -> None:
    result = build_analysis_result()

    actions, _ = derive_priority_actions(result)

    assert "Rewrite summary for role alignment" in actions
    assert "ETL" in actions


def test_ui_helpers_preserve_generated_cv_language_content() -> None:
    result = build_multilingual_analysis_result()

    summary = _build_result_summary(result, "Full Review")
    actions, _ = derive_priority_actions(result)

    assert "Tvirtas ATS pagrindas" in summary
    assert "Analitikos patirtis stipri" in summary
    assert "Lead with dashboard and SQL evidence." not in summary
    assert "Perrašyk santrauką taip, kad ji aiškiau atitiktų tikslinį vaidmenį" in actions
    assert "ETL procesai" in actions


def test_derive_priority_actions_keeps_source_text_instead_of_repo_specific_override() -> None:
    result = replace(
        build_analysis_result(),
        cv_rewrite=CVRewriteResult(
            overview="Focus on direct evidence.",
            sections=[
                RewritePlanSection(
                    title="Custom wording",
                    items=[
                        RewritePlanItem(
                            kind="advisory",
                            guidance="Remove the attributes section and expand Acme Robotics project bullets.",
                        )
                    ],
                )
            ],
        ),
        match_analysis=None,
        ats_audit=None,
        interview_prep=None,
        claim_validation=None,
    )

    actions, overflow = derive_priority_actions(result)

    assert actions == ["Remove the attributes section and expand Acme Robotics project bullets"]
    assert overflow == 0


def test_derive_priority_actions_prefers_rewrite_priority_labels() -> None:
    result = replace(
        build_analysis_result(),
        cv_rewrite=CVRewriteResult(
            overview="Focus on direct evidence.",
            sections=[
                RewritePlanSection(
                    title="Priority ordering",
                    items=[
                        RewritePlanItem(
                            kind="advisory",
                            guidance="Clarify low-priority polish later.",
                            priority="low",
                        ),
                        RewritePlanItem(
                            kind="advisory",
                            guidance="Lead with the most relevant evidence first.",
                            priority="high",
                        ),
                    ],
                )
            ],
        ),
        match_analysis=None,
        ats_audit=None,
        interview_prep=None,
        claim_validation=None,
    )

    actions, overflow = derive_priority_actions(result)

    assert actions == [
        "Lead with the most relevant evidence first",
        "Clarify low-priority polish later",
    ]
    assert overflow == 0


def test_derive_priority_actions_dedupes_near_identical_labels_across_sources() -> None:
    result = replace(
        build_analysis_result(),
        cv_rewrite=None,
        claim_validation=None,
    )

    actions, overflow = derive_priority_actions(result)

    assert actions.count("ETL") == 1
    assert "ETL exposure" not in actions
    assert overflow == 0


def test_build_brief_sections_places_interview_prep_before_trust_check() -> None:
    result = build_analysis_result()

    sections = _build_brief_sections(result, "Full Review")
    labels = [section.label for section in sections]

    assert labels.index("Interview Prep") < labels.index("Trust Check")
    assert labels[-1] == "Share and Archive"


def test_build_brief_sections_mounts_extension_slots_before_artifacts() -> None:
    slot = ReviewWorkspaceExtensionSlot(
        name="story-bank",
        renderer=_noop_extension_renderer,
        order=10,
    )

    sections = _build_brief_sections(
        build_analysis_result(),
        "Full Review",
        extension_slots=(slot,),
    )
    labels = [section.label for section in sections]

    assert labels[-2:] == ["Story Bank", "Share and Archive"]


@pytest.mark.parametrize(
    ("flow_label", "result_builder", "expected_groups", "expected_json_files"),
    [
        (
            "Full Review",
            build_analysis_result,
            ["Review Brief", "Rewrite Plan", "Cover Letters", "Interview Prep", "Trust Check"],
            [
                "candidate-profile.json",
                "ats-audit.json",
                "match-analysis.json",
                "cv-rewrite.json",
                "cover-letters.json",
                "trust-check.json",
                "interview-prep.json",
            ],
        ),
        (
            "ATS Audit",
            build_ats_only_result,
            ["Review Brief"],
            ["candidate-profile.json", "ats-audit.json"],
        ),
        (
            "Interview Prep",
            build_interview_only_result,
            ["Review Brief", "Interview Prep"],
            ["candidate-profile.json", "match-analysis.json", "interview-prep.json"],
        ),
        (
            "Cover Letters",
            build_cover_letter_only_result,
            ["Review Brief", "Cover Letters", "Trust Check"],
            [
                "candidate-profile.json",
                "match-analysis.json",
                "cover-letters.json",
                "trust-check.json",
            ],
        ),
    ],
)
def test_export_helpers_match_artifact_availability_by_flow(
    flow_label: str,
    result_builder: Callable[[], AnalysisRunResult],
    expected_groups: list[str],
    expected_json_files: list[str],
) -> None:
    result = result_builder()
    display_claim_validation = _display_claim_validation_result(result)
    groups = cast(
        list[Any],
        _build_human_export_groups(
            result,
            flow_label,
            display_claim_validation=display_claim_validation,
        ),
    )
    packet = _build_result_packet(result, flow_label, display_claim_validation)

    assert [group.label for group in groups] == expected_groups
    assert [file_name for _, _, file_name in _structured_artifacts(packet)] == expected_json_files


def test_build_human_export_groups_marks_warning_bearing_exports() -> None:
    result = replace(
        build_analysis_result(),
        warnings=("One export still needs review.",),
        claim_validation=ClaimValidationResult(
            validation_summary="Validation summary",
            cover_letter_review=ClaimValidationArtifactReview(
                summary="Cover letter review",
                unsupported_findings=[
                    ClaimValidationFinding(
                        location="letters[0].content",
                        observed_text="Unsupported line",
                        reason="Not grounded.",
                    )
                ],
            ),
            cv_rewrite_review=ClaimValidationArtifactReview(
                summary="Rewrite review",
                unsupported_findings=[
                    ClaimValidationFinding(
                        location="sections[0].items[0]",
                        observed_text="Overstated rewrite",
                        reason="Needs proof.",
                    )
                ],
            ),
        ),
    )

    groups = cast(
        list[Any],
        _build_human_export_groups(
            result,
            "Full Review",
            display_claim_validation=_display_claim_validation_result(result),
        ),
    )
    groups_by_label = {group.label: group for group in groups}

    assert groups_by_label["Review Brief"].warning_note is not None
    assert groups_by_label["Rewrite Plan"].warning_note is not None
    assert groups_by_label["Cover Letters"].warning_note is not None
    assert groups_by_label["Trust Check"].warning_note is not None
    assert groups_by_label["Interview Prep"].warning_note is None


def test_render_result_brief_uses_active_flow_label_in_intro(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    intro_calls: list[tuple[str, str | None, str | None]] = []

    class _StubSection:
        def __init__(self) -> None:
            self.renderer = lambda: None

    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.primitives.render_section_intro",
        lambda title, *, eyebrow=None, subtitle=None: intro_calls.append(
            (title, eyebrow, subtitle)
        ),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections._build_brief_sections",
        lambda result, flow_label, **kwargs: [_StubSection()],
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_brief_section_header",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_brief_divider",
        lambda *args, **kwargs: None,
    )

    render_result_brief(build_analysis_result(), "Cover Letters")

    assert intro_calls[0][0] == "Cover Letters"


def test_render_result_brief_invokes_matching_section_action_renderer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    action_calls: list[str] = []

    class _StubSection:
        def __init__(self, label: str) -> None:
            self.label = label
            self.renderer = lambda: None

    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.primitives.render_section_intro",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections._build_brief_sections",
        lambda result, flow_label, **kwargs: [_StubSection("Rewrite Plan")],
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_brief_section_header",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.render.sections.render_brief_divider",
        lambda *args, **kwargs: None,
    )

    render_result_brief(
        build_analysis_result(),
        "Full Review",
        section_action_renderers={"Rewrite Plan": lambda: action_calls.append("rewrite")},
    )

    assert action_calls == ["rewrite"]


def test_display_claim_validation_result_merges_grounding_review_findings() -> None:
    unsupported_text = (
        "I am eager to learn and contribute to AI-related projects and expand my knowledge "
        "in AI-assisted development."
    )
    result = replace(
        build_analysis_result(),
        claim_validation=ClaimValidationResult(
            validation_summary="Validation summary",
            cover_letter_review=ClaimValidationArtifactReview(
                summary="Cover letter review complete.",
            ),
        ),
        cover_letter_grounding_review=GroundingReviewResult(
            verdict="revise",
            summary="Grounding review flagged unsupported AI-readiness wording",
            issues=[
                GroundingIssue(
                    field="letters[0].content",
                    offending_text=unsupported_text,
                    category="unsupported_claim",
                    severity="medium",
                    reason="The CV supports interest, not direct AI-related contribution.",
                    revision_guidance=(
                        "Restate this as future-oriented interest rather than contribution "
                        "experience."
                    ),
                )
            ],
        ),
    )

    display_result = _display_claim_validation_result(result)

    assert display_result is not None
    assert len(display_result.unsupported_findings) == 1
    assert display_result.cover_letter_review is not None
    assert (
        display_result.cover_letter_review.unsupported_findings[0].observed_text == unsupported_text
    )
    assert (
        display_result.cover_letter_review.unsupported_findings[0].safer_rewrite
        == "Restate this as future-oriented interest rather than contribution experience."
    )
    assert "Grounding review:" in display_result.cover_letter_review.summary


def test_build_result_packet_uses_display_claim_validation_result() -> None:
    unsupported_text = "Applying my software development skills to AI-driven tools"
    result = replace(
        build_analysis_result(),
        claim_validation=ClaimValidationResult(
            validation_summary="Validation summary",
            cover_letter_review=ClaimValidationArtifactReview(
                summary="Cover letter review complete.",
            ),
        ),
        cover_letter_grounding_review=GroundingReviewResult(
            verdict="revise",
            summary="Grounding review flagged unsupported AI wording",
            issues=[
                GroundingIssue(
                    field="letters[0].content",
                    offending_text=unsupported_text,
                    category="unsupported_claim",
                    severity="medium",
                    reason="The CV does not show direct AI tool delivery.",
                )
            ],
        ),
    )

    packet = _build_result_packet(result, "Full Review")

    assert packet["claim_validation"] is not None
    claim_validation = packet["claim_validation"]
    assert isinstance(claim_validation, dict)
    cover_review = claim_validation["cover_letter_review"]
    assert isinstance(cover_review, dict)
    unsupported_findings = cover_review["unsupported_findings"]
    assert isinstance(unsupported_findings, list)
    assert unsupported_findings[0]["observed_text"] == unsupported_text


def test_advice_pair_markup_emits_distinct_issue_and_fix_variants() -> None:
    issue_markup = _advice_pair_markup("Issue", "Problem statement")
    fix_markup = _advice_pair_markup("Fix", "Recommendation")

    assert 'class="cc-advice-pair cc-advice-pair--issue"' in issue_markup
    assert 'class="cc-advice-pair cc-advice-pair--fix"' in fix_markup


def _noop_extension_renderer(context: ReviewWorkspaceExtensionContext) -> None:
    del context
