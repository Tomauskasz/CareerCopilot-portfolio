from __future__ import annotations

import pytest

from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch
from ai_cv_assistant.ui.scoring import _match_directional_scenario, match_directional_note


def build_requirement_match(label: str, *, matched: bool) -> RequirementMatch:
    return RequirementMatch(
        requirement=RequirementItem(requirement=label),
        match_score=84 if matched else 63,
        matched=matched,
        evidence=[f"{label} evidence"] if matched else [],
        explanation=f"{label} evidence.",
    )


def build_match_result(
    *,
    overall: int,
    matched_count: int,
    partial_count: int,
    missing_count: int,
    evidence_count: int,
) -> MatchAnalysisResult:
    return MatchAnalysisResult(
        overall_match_score=overall,
        matched_requirements=[
            build_requirement_match(f"Matched {index + 1}", matched=True)
            for index in range(matched_count)
        ],
        partial_matches=[
            build_requirement_match(f"Partial {index + 1}", matched=False)
            for index in range(partial_count)
        ],
        missing_skills=[f"Missing {index + 1}" for index in range(missing_count)],
        strongest_cv_evidence=[f"Evidence {index + 1}" for index in range(evidence_count)],
        fit_summary="Summary",
    )


@pytest.mark.parametrize(
    ("result", "expected_scenario", "expected_note"),
    [
        (
            build_match_result(
                overall=96, matched_count=3, partial_count=2, missing_count=0, evidence_count=3
            ),
            "exceptional_balanced",
            "This is a top-tier fit. Direct evidence is strong across the role.",
        ),
        (
            build_match_result(
                overall=96, matched_count=5, partial_count=1, missing_count=0, evidence_count=3
            ),
            "exceptional_direct",
            "This is a top-tier fit. The CV already proves most of what the role needs.",
        ),
        (
            build_match_result(
                overall=95, matched_count=1, partial_count=4, missing_count=0, evidence_count=2
            ),
            "exceptional_partial",
            "The score is high, but too much of the case still depends on partial overlap rather than direct proof.",
        ),
        (
            build_match_result(
                overall=95, matched_count=3, partial_count=1, missing_count=3, evidence_count=2
            ),
            "exceptional_missing",
            "The score is high, but missing skills still stop this from reading as a clean top-tier fit.",
        ),
        (
            build_match_result(
                overall=92, matched_count=3, partial_count=2, missing_count=0, evidence_count=2
            ),
            "excellent_balanced",
            "This is a strong fit. The CV has direct evidence in the right places.",
        ),
        (
            build_match_result(
                overall=91, matched_count=4, partial_count=1, missing_count=0, evidence_count=2
            ),
            "excellent_direct",
            "This is a strong fit. Direct evidence is doing the work.",
        ),
        (
            build_match_result(
                overall=90, matched_count=1, partial_count=3, missing_count=0, evidence_count=1
            ),
            "excellent_partial",
            "This is a decent fit, but too much of the case still depends on partial overlap.",
        ),
        (
            build_match_result(
                overall=90, matched_count=2, partial_count=1, missing_count=3, evidence_count=2
            ),
            "excellent_missing",
            "This is a strong fit on paper, but the missing skills still matter.",
        ),
        (
            build_match_result(
                overall=85, matched_count=2, partial_count=1, missing_count=0, evidence_count=2
            ),
            "strong_balanced",
            "This is a credible fit, but not a standout one.",
        ),
        (
            build_match_result(
                overall=84, matched_count=4, partial_count=1, missing_count=0, evidence_count=2
            ),
            "strong_direct",
            "This is a credible fit. Direct evidence is carrying the case.",
        ),
        (
            build_match_result(
                overall=83, matched_count=1, partial_count=4, missing_count=0, evidence_count=2
            ),
            "strong_partial",
            "This fit is being carried more by adjacent overlap than by direct proof.",
        ),
        (
            build_match_result(
                overall=82, matched_count=2, partial_count=1, missing_count=4, evidence_count=1
            ),
            "strong_missing",
            "There is real overlap here, but missing skills still hold the fit back.",
        ),
        (
            build_match_result(
                overall=75, matched_count=2, partial_count=1, missing_count=0, evidence_count=2
            ),
            "good_balanced",
            "This fit is average. There is some overlap, but it is not strong enough to stand out.",
        ),
        (
            build_match_result(
                overall=74, matched_count=1, partial_count=3, missing_count=0, evidence_count=1
            ),
            "good_partial",
            "This is a stretch fit. Too much of the case depends on partial overlap.",
        ),
        (
            build_match_result(
                overall=73, matched_count=1, partial_count=1, missing_count=3, evidence_count=1
            ),
            "good_missing",
            "This is a stretch fit. Missing skills are doing most of the damage.",
        ),
        (
            build_match_result(
                overall=65, matched_count=1, partial_count=0, missing_count=1, evidence_count=1
            ),
            "fair_anchored",
            "This fit is below bar. The case depends on a few thin signals rather than broad evidence.",
        ),
        (
            build_match_result(
                overall=64, matched_count=1, partial_count=3, missing_count=0, evidence_count=1
            ),
            "fair_partial",
            "There is some overlap, but it is mostly indirect.",
        ),
        (
            build_match_result(
                overall=63, matched_count=1, partial_count=1, missing_count=3, evidence_count=1
            ),
            "fair_missing",
            "A few anchors exist, but the missing skills still outweigh the fit case.",
        ),
        (
            build_match_result(
                overall=55, matched_count=1, partial_count=0, missing_count=4, evidence_count=0
            ),
            "marginal_reposition",
            "This fit is weak. Reposition around adjacent strengths or target a different role.",
        ),
        (
            build_match_result(
                overall=35, matched_count=0, partial_count=1, missing_count=5, evidence_count=0
            ),
            "poor_reposition",
            "This role fit is not competitive right now. The CV needs a different positioning angle or a different target role.",
        ),
    ],
    ids=[
        "exceptional_balanced",
        "exceptional_direct",
        "exceptional_partial",
        "exceptional_missing",
        "excellent_balanced",
        "excellent_direct",
        "excellent_partial",
        "excellent_missing",
        "strong_balanced",
        "strong_direct",
        "strong_partial",
        "strong_missing",
        "good_balanced",
        "good_partial",
        "good_missing",
        "fair_anchored",
        "fair_partial",
        "fair_missing",
        "marginal_reposition",
        "poor_reposition",
    ],
)
def test_match_directional_note_covers_curated_scenarios(
    result: MatchAnalysisResult,
    expected_scenario: str,
    expected_note: str,
) -> None:
    assert _match_directional_scenario(result) == expected_scenario
    assert match_directional_note(result) == expected_note
