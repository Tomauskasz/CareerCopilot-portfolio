"""Score thresholds, verdict functions, and tone mappings for CareerCopilot UI.

This module provides the canonical source for all score-related thresholds and
verdict logic in the UI layer. It implements an 8-level score system and
a 9-level claim validation system for more nuanced visual feedback.

Score Levels (8 levels):
    - Exceptional: 95-100 (Gold gradient)
    - Excellent: 90-94 (Bright green)
    - Strong: 80-89 (Green)
    - Good: 70-79 (Light green)
    - Fair: 60-69 (Teal)
    - Marginal: 50-59 (Amber)
    - Poor: 40-49 (Orange)
    - Critical: <40 (Red)

Claim Levels (9 levels):
    - All Clear: 0 claims
    - Minor: 1 claim
    - Light Review: 2 claims
    - Review: 3-4 claims
    - Concerns: 5-6 claims
    - Significant: 7-8 claims
    - Critical: 9-10 claims
    - Block: 11+ claims
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal

from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationResult,
    CoverLetterResult,
    CoverLetterTone,
)
from ai_cv_assistant.schemas.matching import MatchAnalysisResult
from ai_cv_assistant.schemas.rewrite import CVRewriteResult

# =============================================================================
# SCORE THRESHOLD CONSTANTS
# =============================================================================

SCORE_EXCEPTIONAL = 95
SCORE_EXCELLENT = 90
SCORE_STRONG = 80
SCORE_GOOD = 70
SCORE_FAIR = 60
SCORE_MARGINAL = 50
SCORE_POOR = 40

# =============================================================================
# CLAIM THRESHOLD CONSTANTS
# =============================================================================

CLAIM_ALL_CLEAR = 0
CLAIM_MINOR = 1
CLAIM_LIGHT_REVIEW = 2
CLAIM_REVIEW_MIN = 3
CLAIM_REVIEW_MAX = 4
CLAIM_CONCERNS_MIN = 5
CLAIM_CONCERNS_MAX = 6
CLAIM_SIGNIFICANT_MIN = 7
CLAIM_SIGNIFICANT_MAX = 8
CLAIM_CRITICAL_MIN = 9
CLAIM_CRITICAL_MAX = 10
CLAIM_BLOCK = 11


# =============================================================================
# ATS SCORE FUNCTIONS
# =============================================================================

ATSDirectionalScenario = Literal[
    "exceptional_balanced",
    "exceptional_keyword_polish",
    "exceptional_format_watch",
    "excellent_balanced",
    "excellent_keyword_polish",
    "excellent_format_watch",
    "strong_balanced",
    "strong_keyword_gap",
    "strong_format_friction",
    "strong_specificity_gap",
    "good_keyword_gap",
    "good_format_friction",
    "good_specificity_gap",
    "good_mixed_friction",
    "fair_keyword_gap",
    "fair_format_friction",
    "fair_specificity_gap",
    "fair_multi_friction",
    "marginal_rebuild",
    "poor_structural",
]

ATSDirectionalFocus = Literal[
    "balanced",
    "keyword",
    "format",
    "specificity",
    "mixed",
]

ATSIssuePressure = Literal["light", "medium", "high"]

ATS_DIRECTIONAL_NOTES: dict[ATSDirectionalScenario, str] = {
    "exceptional_balanced": (
        "This CV is screening-ready. Structure, language, and evidence are all strong."
    ),
    "exceptional_keyword_polish": (
        "This CV is near top-tier. Keyword coverage is the main thing still holding it back."
    ),
    "exceptional_format_watch": (
        "This CV is strong, but formatting still creates avoidable screening risk."
    ),
    "excellent_balanced": (
        "This CV is strong and shortlist-worthy. The core screening signals are in place."
    ),
    "excellent_keyword_polish": (
        "This CV is strong, but the role language is not tight enough for a top-tier read."
    ),
    "excellent_format_watch": (
        "This CV is strong, but formatting friction still keeps it out of the top band."
    ),
    "strong_balanced": ("This CV is credible, but not standout. It has enough signal to compete."),
    "strong_keyword_gap": ("This CV is credible, but still too generic for a tighter shortlist."),
    "strong_format_friction": ("This CV has real substance, but formatting still gets in its way."),
    "strong_specificity_gap": (
        "This CV has usable substance, but the experience bullets are too vague to stand out."
    ),
    "good_keyword_gap": ("This CV is average. The role language is too weak for a stronger read."),
    "good_format_friction": (
        "This CV is average. Formatting problems still create avoidable screening risk."
    ),
    "good_specificity_gap": ("This CV is average. The experience is too vague to read as strong."),
    "good_mixed_friction": ("This CV is average. Several basic screening signals are still weak."),
    "fair_keyword_gap": (
        "This CV is below bar for competitive screening. The role language is too thin."
    ),
    "fair_format_friction": (
        "This CV is below bar for competitive screening. Parseability and layout are still problems."
    ),
    "fair_specificity_gap": (
        "This CV is below bar for competitive screening. The experience lacks concrete proof."
    ),
    "fair_multi_friction": ("This CV is below bar. Too many screening basics are still weak."),
    "marginal_rebuild": (
        "This CV is weak. It needs a serious rewrite before it is worth sending again."
    ),
    "poor_structural": (
        "This CV is not competitive in its current form. The structure and screening signals are too weak."
    ),
}


def resolve_score_tier(score: int) -> str:
    """Resolve a numerical score to its canonical tier name."""
    if score >= SCORE_EXCEPTIONAL:
        return "exceptional"
    if score >= SCORE_EXCELLENT:
        return "excellent"
    if score >= SCORE_STRONG:
        return "strong"
    if score >= SCORE_GOOD:
        return "good"
    if score >= SCORE_FAIR:
        return "fair"
    if score >= SCORE_MARGINAL:
        return "marginal"
    if score >= SCORE_POOR:
        return "poor"
    return "critical"


def ats_tone(score: int) -> str:
    """Get visual tone for an ATS score.

    Args:
        score: ATS score from 0-100.

    Returns:
        Tone string for CSS class (e.g., 'exceptional', 'good', 'critical').
    """
    return resolve_score_tier(score)


def ats_verdict(score: int) -> str:
    """Get verdict text for an ATS score.

    Args:
        score: ATS score from 0-100.

    Returns:
        Human-readable verdict (e.g., 'Top-tier', 'Below Bar').
    """
    mapping = {
        "exceptional": "Top-tier",
        "excellent": "Shortlist-worthy",
        "strong": "Strong",
        "good": "Average",
        "fair": "Below Bar",
        "marginal": "Weak",
        "poor": "Major Gaps",
        "critical": "Not Competitive",
    }
    return mapping[resolve_score_tier(score)]


def ats_directional_note(audit: ATSAuditResult) -> str:
    """Get directional guidance for an ATS audit.

    Args:
        audit: The ATS audit result.

    Returns:
        Guidance text for the user.
    """
    return ATS_DIRECTIONAL_NOTES[_ats_directional_scenario(audit)]


def _ats_exceptional_scenario(
    focus: ATSDirectionalFocus, issue_pressure: ATSIssuePressure
) -> ATSDirectionalScenario:
    if focus == "keyword":
        return "exceptional_keyword_polish"
    if focus in {"format", "mixed"} or issue_pressure != "light":
        return "exceptional_format_watch"
    return "exceptional_balanced"


def _ats_excellent_scenario(
    focus: ATSDirectionalFocus, issue_pressure: ATSIssuePressure
) -> ATSDirectionalScenario:
    if focus == "keyword":
        return "excellent_keyword_polish"
    if focus in {"format", "mixed"} or issue_pressure == "high":
        return "excellent_format_watch"
    return "excellent_balanced"


def _ats_strong_scenario(
    focus: ATSDirectionalFocus, issue_pressure: ATSIssuePressure
) -> ATSDirectionalScenario:
    if focus == "keyword":
        return "strong_keyword_gap"
    if focus == "format" or issue_pressure == "high":
        return "strong_format_friction"
    if focus == "specificity":
        return "strong_specificity_gap"
    return "strong_balanced"


def _ats_good_scenario(
    focus: ATSDirectionalFocus, issue_pressure: ATSIssuePressure
) -> ATSDirectionalScenario:
    if focus == "keyword":
        return "good_keyword_gap"
    if focus == "format":
        return "good_format_friction"
    if focus == "specificity":
        return "good_specificity_gap"
    return "good_mixed_friction"


def _ats_fair_scenario(
    focus: ATSDirectionalFocus, issue_pressure: ATSIssuePressure
) -> ATSDirectionalScenario:
    if focus == "keyword" and issue_pressure == "light":
        return "fair_keyword_gap"
    if focus == "format" and issue_pressure != "high":
        return "fair_format_friction"
    if focus == "specificity" and issue_pressure == "light":
        return "fair_specificity_gap"
    return "fair_multi_friction"


ATS_DIRECTIONAL_SCENARIO_RULES: tuple[
    tuple[int, Callable[[ATSDirectionalFocus, ATSIssuePressure], ATSDirectionalScenario]],
    ...,
] = (
    (SCORE_EXCEPTIONAL, _ats_exceptional_scenario),
    (SCORE_EXCELLENT, _ats_excellent_scenario),
    (SCORE_STRONG, _ats_strong_scenario),
    (SCORE_GOOD, _ats_good_scenario),
    (SCORE_FAIR, _ats_fair_scenario),
)


def _ats_directional_scenario(audit: ATSAuditResult) -> ATSDirectionalScenario:
    score = audit.overall_ats_score
    issue_pressure = _ats_issue_pressure(audit)
    focus = _ats_directional_focus(audit, issue_pressure=issue_pressure)
    for minimum_score, resolver in ATS_DIRECTIONAL_SCENARIO_RULES:
        if score >= minimum_score:
            return resolver(focus, issue_pressure)
    if score >= SCORE_MARGINAL:
        return "marginal_rebuild"
    return "poor_structural"


def _ats_directional_focus(
    audit: ATSAuditResult, *, issue_pressure: ATSIssuePressure
) -> ATSDirectionalFocus:
    signals = {
        "keyword": _ats_keyword_signal(audit),
        "format": _ats_format_signal(audit),
        "specificity": _ats_specificity_signal(audit),
    }
    ordered = sorted(signals.items(), key=lambda item: item[1], reverse=True)
    top_focus, top_signal = ordered[0]
    second_signal = ordered[1][1]

    if top_signal < 12 and issue_pressure == "light":
        return "balanced"

    if issue_pressure == "high" and top_signal >= 18 and second_signal >= 15:
        return "mixed"

    if top_signal >= 16 and second_signal >= top_signal - 3:
        return "mixed"

    return top_focus  # type: ignore[return-value]


def _ats_issue_pressure(audit: ATSAuditResult) -> ATSIssuePressure:
    high_issues, medium_issues, low_issues, missing_keyword_count = _ats_issue_counts(audit)

    if _is_high_issue_pressure(audit, high_issues=high_issues, medium_issues=medium_issues):
        return "high"
    if _is_medium_issue_pressure(
        high_issues=high_issues,
        medium_issues=medium_issues,
        low_issues=low_issues,
        missing_keyword_count=missing_keyword_count,
    ):
        return "medium"
    return "light"


def _ats_issue_counts(audit: ATSAuditResult) -> tuple[int, int, int, int]:
    """Return counts for high, medium, low issues and missing keywords."""

    return (
        sum(1 for issue in audit.issues if issue.severity == "high"),
        sum(1 for issue in audit.issues if issue.severity == "medium"),
        sum(1 for issue in audit.issues if issue.severity == "low"),
        len(audit.missing_keywords),
    )


def _is_high_issue_pressure(
    audit: ATSAuditResult,
    *,
    high_issues: int,
    medium_issues: int,
) -> bool:
    """Return whether ATS issues are severe enough for high pressure."""

    return (high_issues >= 2 or (high_issues >= 1 and medium_issues >= 2)) or (
        len(audit.issues) >= 5 and medium_issues >= 2
    )


def _is_medium_issue_pressure(
    *,
    high_issues: int,
    medium_issues: int,
    low_issues: int,
    missing_keyword_count: int,
) -> bool:
    """Return whether ATS issues are severe enough for medium pressure."""

    return (high_issues >= 1 or medium_issues >= 3) or (
        medium_issues >= 1 or low_issues >= 4 or missing_keyword_count >= 8
    )


def _ats_keyword_signal(audit: ATSAuditResult) -> int:
    return max(0, 82 - audit.keyword_coverage_score) + min(len(audit.missing_keywords), 6) * 3


def _ats_format_signal(audit: ATSAuditResult) -> int:
    parseability_deficit = max(0, 82 - audit.parseability_score)
    format_risk = max(0, audit.format_risk_score - 28)
    return parseability_deficit + format_risk


def _ats_specificity_signal(audit: ATSAuditResult) -> int:
    return max(0, 80 - audit.experience_specificity_score)


# =============================================================================
# MATCH SCORE FUNCTIONS
# =============================================================================


def match_tone(score: int) -> str:
    """Get visual tone for a match score.

    Args:
        score: Match score from 0-100.

    Returns:
        Tone string for CSS class (e.g., 'exceptional', 'good', 'critical').
    """
    return resolve_score_tier(score)


def match_verdict(score: int) -> str:
    """Get verdict text for a match score.

    Args:
        score: Match score from 0-100.

    Returns:
        Human-readable verdict (e.g., 'Top-tier Fit', 'Weak Fit').
    """
    mapping = {
        "exceptional": "Top-tier Fit",
        "excellent": "Strong Fit",
        "strong": "Strong Fit",
        "good": "Average Fit",
        "fair": "Below Bar",
        "marginal": "Weak Fit",
        "poor": "Weak Match",
        "critical": "Not Competitive",
    }
    return mapping[resolve_score_tier(score)]


MatchDirectionalScenario = Literal[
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
]

MatchDirectionalFocus = Literal["balanced", "direct", "partial", "missing", "anchored"]

MATCH_DIRECTIONAL_NOTES: dict[MatchDirectionalScenario, str] = {
    "exceptional_balanced": ("This is a top-tier fit. Direct evidence is strong across the role."),
    "exceptional_direct": (
        "This is a top-tier fit. The CV already proves most of what the role needs."
    ),
    "exceptional_partial": (
        "The score is high, but too much of the case still depends on partial overlap rather than direct proof."
    ),
    "exceptional_missing": (
        "The score is high, but missing skills still stop this from reading as a clean top-tier fit."
    ),
    "excellent_balanced": ("This is a strong fit. The CV has direct evidence in the right places."),
    "excellent_direct": ("This is a strong fit. Direct evidence is doing the work."),
    "excellent_partial": (
        "This is a decent fit, but too much of the case still depends on partial overlap."
    ),
    "excellent_missing": ("This is a strong fit on paper, but the missing skills still matter."),
    "strong_balanced": ("This is a credible fit, but not a standout one."),
    "strong_direct": ("This is a credible fit. Direct evidence is carrying the case."),
    "strong_partial": ("This fit is being carried more by adjacent overlap than by direct proof."),
    "strong_missing": ("There is real overlap here, but missing skills still hold the fit back."),
    "good_balanced": (
        "This fit is average. There is some overlap, but it is not strong enough to stand out."
    ),
    "good_partial": ("This is a stretch fit. Too much of the case depends on partial overlap."),
    "good_missing": ("This is a stretch fit. Missing skills are doing most of the damage."),
    "fair_anchored": (
        "This fit is below bar. The case depends on a few thin signals rather than broad evidence."
    ),
    "fair_partial": ("There is some overlap, but it is mostly indirect."),
    "fair_missing": ("A few anchors exist, but the missing skills still outweigh the fit case."),
    "marginal_reposition": (
        "This fit is weak. Reposition around adjacent strengths or target a different role."
    ),
    "poor_reposition": (
        "This role fit is not competitive right now. The CV needs a different positioning angle or a different target role."
    ),
}


def match_directional_note(result: MatchAnalysisResult) -> str:
    """Get directional guidance for match analysis.

    Args:
        result: The match analysis result.

    Returns:
        Guidance text for the user.
    """
    return MATCH_DIRECTIONAL_NOTES[_match_directional_scenario(result)]


def _match_directional_scenario(result: MatchAnalysisResult) -> MatchDirectionalScenario:
    focus = _match_directional_focus(result)
    band = _match_score_band(result.overall_match_score)
    if band == "marginal":
        return "marginal_reposition"
    if band == "poor":
        return "poor_reposition"
    return _match_directional_band_scenario(band, focus)


def _match_score_band(score: int) -> str:
    """Return the directional score band used for match-note selection."""

    if score >= SCORE_EXCEPTIONAL:
        return "exceptional"
    if score >= SCORE_EXCELLENT:
        return "excellent"
    if score >= SCORE_STRONG:
        return "strong"
    if score >= SCORE_GOOD:
        return "good"
    if score >= SCORE_FAIR:
        return "fair"
    if score >= SCORE_MARGINAL:
        return "marginal"
    return "poor"


def _match_directional_band_scenario(
    band: str,
    focus: MatchDirectionalFocus,
) -> MatchDirectionalScenario:
    """Return the scenario for non-reposition match score bands."""

    scenario_map: dict[str, dict[MatchDirectionalFocus, MatchDirectionalScenario]] = {
        "exceptional": {
            "missing": "exceptional_missing",
            "partial": "exceptional_partial",
            "direct": "exceptional_direct",
            "balanced": "exceptional_balanced",
            "anchored": "exceptional_balanced",
        },
        "excellent": {
            "missing": "excellent_missing",
            "partial": "excellent_partial",
            "direct": "excellent_direct",
            "balanced": "excellent_balanced",
            "anchored": "excellent_balanced",
        },
        "strong": {
            "missing": "strong_missing",
            "partial": "strong_partial",
            "direct": "strong_direct",
            "balanced": "strong_balanced",
            "anchored": "strong_balanced",
        },
        "good": {
            "missing": "good_missing",
            "partial": "good_partial",
            "direct": "good_balanced",
            "balanced": "good_balanced",
            "anchored": "good_balanced",
        },
        "fair": {
            "missing": "fair_missing",
            "partial": "fair_partial",
            "direct": "fair_anchored",
            "balanced": "fair_anchored",
            "anchored": "fair_anchored",
        },
    }
    return scenario_map[band][focus]


def _match_directional_focus(result: MatchAnalysisResult) -> MatchDirectionalFocus:
    matched_count = len(result.matched_requirements)
    partial_count = len(result.partial_matches)
    missing_count = len(result.missing_skills)
    evidence_count = len(result.strongest_cv_evidence)
    fit_count = matched_count + partial_count

    if missing_count >= 3:
        return "missing"
    if fit_count <= 1 and evidence_count <= 1:
        return "anchored"
    if matched_count >= partial_count + 2 and evidence_count >= 2:
        return "direct"
    if partial_count >= matched_count + 2:
        return "partial"
    if fit_count <= 2 and evidence_count <= 1:
        return "anchored"
    return "balanced"


# =============================================================================
# CLAIM VALIDATION FUNCTIONS
# =============================================================================


def claim_count(validation_result: ClaimValidationResult) -> int:
    """Get the total count of unsupported claims.

    Args:
        validation_result: The claim validation result.

    Returns:
        Total number of unsupported findings across all artifacts.
    """
    return len(validation_result.unsupported_findings)


# Ordered from lowest to highest threshold; first match wins.
_CLAIM_TIERS: list[tuple[int, str, str]] = [
    (CLAIM_ALL_CLEAR, "all-clear", "Clear"),
    (CLAIM_MINOR, "minor", "1 item to check"),
    (CLAIM_LIGHT_REVIEW, "light-review", "2 items to check"),
    (CLAIM_REVIEW_MAX, "review", "{count} items to check"),
    (CLAIM_CONCERNS_MAX, "concerns", "{count} credibility issues"),
    (CLAIM_SIGNIFICANT_MAX, "significant", "{count} major credibility issues"),
    (CLAIM_CRITICAL_MAX, "critical", "{count} critical credibility issues"),
]


def _resolve_claim_tier(count: int) -> tuple[str, str]:
    """Return (tone, verdict_template) for the given unsupported-claim count."""
    for threshold, tone, verdict_template in _CLAIM_TIERS:
        if count <= threshold:
            return tone, verdict_template
    return "block", "{count}+ blocking credibility issues"


def claim_tone(count: int) -> str:
    """Get visual tone for a claim count.

    Args:
        count: Number of unsupported claims.

    Returns:
        Tone string for CSS class (e.g., 'all-clear', 'review', 'critical').
    """
    tone, _ = _resolve_claim_tier(count)
    return tone


def claim_verdict(count: int) -> str:
    """Get verdict text for a claim count.

    Args:
        count: Number of unsupported claims.

    Returns:
        Human-readable verdict (e.g., 'Clear', 'major credibility issues').
    """
    _, template = _resolve_claim_tier(count)
    return template.format(count=count)


def claim_directional_note(validation_result: ClaimValidationResult) -> str:
    """Get directional guidance for claim validation.

    Args:
        validation_result: The claim validation result.

    Returns:
        Guidance text for the user.
    """
    return CLAIM_DIRECTIONAL_NOTES[_claim_directional_scenario(validation_result)]


ClaimDirectionalScenario = Literal[
    "clear_pass",
    "isolated_issue",
    "mixed_issue",
    "unsupported_few",
    "unsupported_broad",
    "unsupported_heavy",
]

CLAIM_DIRECTIONAL_NOTES: dict[ClaimDirectionalScenario, str] = {
    "clear_pass": "No unsupported claims found.",
    "isolated_issue": ("One claim still needs evidence before you use it."),
    "mixed_issue": ("A few claims still need evidence before you use them."),
    "unsupported_few": "Check these claims before you use them.",
    "unsupported_broad": "Several claims are unsupported. Fix them before reuse.",
    "unsupported_heavy": "Too many unsupported claims. Rewrite before reuse.",
}


def _claim_directional_scenario(
    validation_result: ClaimValidationResult,
) -> ClaimDirectionalScenario:
    supported_count = len(validation_result.supported_findings)
    unsupported_count = len(validation_result.unsupported_findings)
    reviews = tuple(validation_result.iter_reviews())
    unsupported_artifact_count = sum(bool(review.unsupported_findings) for _, review in reviews)

    if unsupported_count == 0:
        return "clear_pass"

    if unsupported_count == 1:
        if supported_count > 0:
            return "isolated_issue"
        return "unsupported_few"

    if unsupported_count >= 6:
        return "unsupported_heavy"

    if unsupported_artifact_count >= 2 or unsupported_count >= 4:
        if supported_count > 0:
            return "mixed_issue"
        return "unsupported_broad"

    if supported_count > 0:
        return "mixed_issue"

    return "unsupported_few"


CoverLetterDirectionalScenario = Literal[
    "single",
    "dual",
    "triple",
]

COVER_LETTER_DIRECTIONAL_NOTES: dict[CoverLetterDirectionalScenario, str] = {
    "single": "You have one usable draft. Compare it against the job description, then send.",
    "dual": "You have two usable drafts. Read both, pick the one that fits the tone of the role.",
    "triple": "You have three usable drafts. Pick the strongest angle and send only one.",
}


def cover_letter_directional_note(cover_letter_result: CoverLetterResult) -> str:
    """Get directional guidance for generated cover letters."""

    return COVER_LETTER_DIRECTIONAL_NOTES[_cover_letter_directional_scenario(cover_letter_result)]


def _cover_letter_directional_scenario(
    cover_letter_result: CoverLetterResult,
) -> CoverLetterDirectionalScenario:
    letter_count = len(cover_letter_result.letters)

    if letter_count <= 1:
        return "single"
    if letter_count == 2:
        return "dual"
    return "triple"


RewriteDirectionalScenario = Literal[
    "focused",
    "balanced",
    "broad",
    "conditional_heavy",
]

REWRITE_DIRECTIONAL_NOTES: dict[RewriteDirectionalScenario, str] = {
    "focused": "The rewrite plan is focused. Start with the highest-impact edits first.",
    "balanced": "The rewrite plan spans multiple fixes. Keep wording and evidence boundaries consistent.",
    "broad": "The rewrite plan is broad. Tackle one section at a time and keep style consistent.",
    "conditional_heavy": (
        "The rewrite plan includes many conditional notes. Confirm evidence before turning suggestions into assertive CV wording."
    ),
}


def rewrite_directional_note(rewrite_result: CVRewriteResult) -> str:
    """Get directional guidance for the CV rewrite plan."""

    note = REWRITE_DIRECTIONAL_NOTES[_rewrite_directional_scenario(rewrite_result)]
    _, _, _, conditional_items = _rewrite_plan_counts(rewrite_result)
    if conditional_items > 0:
        note += " Keep conditional suggestions clearly marked as conditional."
    return note


def _rewrite_directional_scenario(rewrite_result: CVRewriteResult) -> RewriteDirectionalScenario:
    section_count, rewrite_items, advisory_items, conditional_items = _rewrite_plan_counts(
        rewrite_result
    )
    total_guidance = advisory_items + conditional_items

    if conditional_items >= 2 and conditional_items > advisory_items:
        return "conditional_heavy"
    if section_count >= 3 or rewrite_items >= 4 or total_guidance >= 6:
        return "broad"
    if section_count == 1 and rewrite_items <= 1 and total_guidance <= 2:
        return "focused"
    return "balanced"


def _rewrite_plan_counts(rewrite_result: CVRewriteResult) -> tuple[int, int, int, int]:
    section_count = len(rewrite_result.sections)
    rewrite_items = 0
    advisory_items = 0
    conditional_items = 0
    for section in rewrite_result.sections:
        for item in section.items:
            if item.kind == "rewrite":
                rewrite_items += 1
            elif item.kind == "conditional":
                conditional_items += 1
            else:
                advisory_items += 1
    return section_count, rewrite_items, advisory_items, conditional_items


# =============================================================================
# SEVERITY TONE FUNCTION
# =============================================================================


def severity_tone(severity: str) -> str:
    """Map severity level to visual tone.

    Args:
        severity: Severity string ('low', 'medium', 'high', 'critical').

    Returns:
        Tone string for CSS class.
    """
    severity_lower = severity.lower()
    if severity_lower in ("critical", "high"):
        return "critical"
    if severity_lower == "medium":
        return "marginal"
    return "fair"


# =============================================================================
# TONE LABEL FUNCTION
# =============================================================================

TONE_LABELS: dict[CoverLetterTone, str] = {
    "formal": "Formal",
    "concise": "Short",
    "tech_focused": "Technical",
}


def tone_label(tone: CoverLetterTone) -> str:
    """Return a user-facing label for a cover letter tone.

    Args:
        tone: The cover letter tone.

    Returns:
        Human-readable label (e.g., 'Formal', 'Concise').
    """
    return TONE_LABELS[tone]


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================


def score_tone(score: int) -> str:
    """Get visual tone for a generic score (0-100).

    This is a convenience function that returns the tone for a score,
    treating it as both an ATS and match score.

    Args:
        score: Score from 0-100.

    Returns:
        Tone string for CSS class.
    """
    return ats_tone(score)


__all__ = [
    # Constants
    "SCORE_EXCEPTIONAL",
    "SCORE_EXCELLENT",
    "SCORE_STRONG",
    "SCORE_GOOD",
    "SCORE_FAIR",
    "SCORE_MARGINAL",
    "SCORE_POOR",
    "CLAIM_ALL_CLEAR",
    "CLAIM_MINOR",
    "CLAIM_LIGHT_REVIEW",
    "CLAIM_REVIEW_MIN",
    "CLAIM_REVIEW_MAX",
    "CLAIM_CONCERNS_MIN",
    "CLAIM_CONCERNS_MAX",
    "CLAIM_SIGNIFICANT_MIN",
    "CLAIM_SIGNIFICANT_MAX",
    "CLAIM_CRITICAL_MIN",
    "CLAIM_CRITICAL_MAX",
    "CLAIM_BLOCK",
    # ATS functions
    "ats_tone",
    "ats_verdict",
    "ats_directional_note",
    # Match functions
    "match_tone",
    "match_verdict",
    "match_directional_note",
    # Claim functions
    "claim_count",
    "claim_tone",
    "claim_verdict",
    "claim_directional_note",
    "cover_letter_directional_note",
    "rewrite_directional_note",
    # Other functions
    "severity_tone",
    "tone_label",
    "score_tone",
    # Constants
    "TONE_LABELS",
]
