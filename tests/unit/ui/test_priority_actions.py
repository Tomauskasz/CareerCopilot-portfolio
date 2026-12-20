from __future__ import annotations

from dataclasses import replace
from typing import cast

from tests.support.ui_result_support import (
    build_analysis_result,
    build_multilingual_analysis_result,
)

from ai_cv_assistant.schemas.ats import ATSAuditResult, RewriteTarget
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
)
from ai_cv_assistant.schemas.interview import InterviewPrepResult, InterviewQuestion, StarHint
from ai_cv_assistant.schemas.rewrite import CVRewriteResult, RewritePlanItem, RewritePlanSection
from ai_cv_assistant.ui.priority_actions import (
    MAX_PRIORITY_ACTIONS,
    PriorityActionCandidate,
    derive_priority_actions,
    normalize_action_label,
    rank_priority_action_candidates,
)


def test_derive_priority_actions_keeps_english_wrapper_flow() -> None:
    result = build_analysis_result()

    actions, _ = derive_priority_actions(result)

    assert "Rewrite summary for role alignment" in actions
    assert "ETL" in actions


def test_derive_priority_actions_preserves_generated_cv_language_content() -> None:
    result = build_multilingual_analysis_result()

    actions, _ = derive_priority_actions(result)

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


def test_rank_priority_action_candidates_orders_by_priority_before_group_or_label() -> None:
    ranked = rank_priority_action_candidates(
        [
            PriorityActionCandidate(
                label="Low item",
                group="z-group",
                priority=4,
                source="rewrite_item",
            ),
            PriorityActionCandidate(
                label="High item",
                group="z-group-2",
                priority=1,
                source="trust_check",
            ),
            PriorityActionCandidate(
                label="Medium item",
                group="a-group",
                priority=3,
                source="missing_skill",
            ),
        ]
    )

    assert [candidate.label for candidate in ranked] == ["High item", "Medium item", "Low item"]


def test_rank_priority_action_candidates_dedupes_similar_labels_and_keeps_better_ranked_entry() -> (
    None
):
    ranked = rank_priority_action_candidates(
        [
            PriorityActionCandidate(
                label="Pipeline work",
                group="rewrite:1",
                priority=2,
                source="rewrite_item",
            ),
            PriorityActionCandidate(
                label="pipeline",
                group="skill:1",
                priority=3,
                source="missing_skill",
            ),
            PriorityActionCandidate(
                label="Reporting",
                group="skill:2",
                priority=3,
                source="missing_skill",
            ),
        ]
    )

    assert [candidate.label for candidate in ranked] == ["Pipeline work", "Reporting"]


def test_derive_priority_actions_uses_exact_priority_tokens_not_substring_matches() -> None:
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
                            guidance="Refine highlight language later.",
                            priority="highlight",
                        ),
                        RewritePlanItem(
                            kind="advisory",
                            guidance="Lead with verified experience first.",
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
        "Lead with verified experience first",
        "Refine highlight language later",
    ]
    assert overflow == 0


def test_derive_priority_actions_limits_visible_actions_and_reports_overflow() -> None:
    result = replace(
        build_analysis_result(),
        cv_rewrite=CVRewriteResult(
            overview="Focus on direct evidence.",
            sections=[
                RewritePlanSection(
                    title="Overflow ordering",
                    items=[
                        RewritePlanItem(
                            kind="advisory", guidance=f"Action {index}", priority="medium"
                        )
                        for index in range(1, MAX_PRIORITY_ACTIONS + 3)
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

    assert len(actions) == MAX_PRIORITY_ACTIONS
    assert actions == [f"Action {index}" for index in range(1, MAX_PRIORITY_ACTIONS + 1)]
    assert overflow == 2


def test_derive_priority_actions_preserves_source_precedence_across_artifacts() -> None:
    base_result = build_analysis_result()
    ats_audit = cast(ATSAuditResult, base_result.ats_audit)
    result = replace(
        base_result,
        claim_validation=ClaimValidationResult(
            validation_summary="Validation summary.",
            cv_rewrite_review=ClaimValidationArtifactReview(
                summary="Rewrite review.",
                unsupported_findings=[
                    ClaimValidationFinding(
                        location="sections[0].items[0]",
                        observed_text="Quoted claim",
                        reason="Needs proof.",
                        safer_rewrite="Use grounded wording instead.",
                    )
                ],
            ),
        ),
        ats_audit=ats_audit.model_copy(
            update={
                "rewrite_targets": [
                    RewriteTarget(
                        section="Summary",
                        current_problem="Too generic.",
                        suggested_fix="Tighten the summary around direct evidence.",
                    )
                ]
            }
        ),
        cv_rewrite=CVRewriteResult(
            overview="Focus on direct evidence.",
            sections=[
                RewritePlanSection(
                    title="Priority ordering",
                    items=[
                        RewritePlanItem(
                            kind="advisory",
                            guidance="Lead with your dashboard evidence.",
                            priority="high",
                        )
                    ],
                )
            ],
        ),
        interview_prep=InterviewPrepResult(
            questions=[InterviewQuestion(question="Question 1", category="general")],
            weak_areas=["Address ETL confidence clearly."],
            star_hints=[
                StarHint(topic="Hint 1"),
                StarHint(topic="Hint 2"),
                StarHint(topic="Hint 3"),
            ],
            prep_summary="Prep summary.",
        ),
    )

    actions, overflow = derive_priority_actions(result)

    assert actions[:5] == [
        "Use grounded wording instead",
        "Tighten the summary around direct evidence",
        "Lead with your dashboard evidence",
        "ETL",
        "Address ETL confidence clearly",
    ]
    assert overflow == 0


def test_normalize_action_label_preserves_full_text_without_ellipsis() -> None:
    action = (
        "Integrate relevant keywords naturally, for example by referencing experience with very "
        "specific robotics, AI, and automation work without exaggeration."
    )

    normalized = normalize_action_label(action)

    assert normalized == action.strip(" .;:-")
    assert "..." not in normalized
