from __future__ import annotations

from typing import Literal

import pytest

from ai_cv_assistant.schemas.ats import ATSAuditResult, ATSIssue
from ai_cv_assistant.ui.scoring import _ats_directional_scenario, ats_directional_note


def build_ats_audit(
    *,
    overall: int,
    keyword: int = 82,
    parseability: int = 82,
    specificity: int = 80,
    format_risk: int = 28,
    issues: list[ATSIssue] | None = None,
    missing_keywords: list[str] | None = None,
) -> ATSAuditResult:
    return ATSAuditResult(
        section_clarity_score=84,
        keyword_coverage_score=keyword,
        parseability_score=parseability,
        experience_specificity_score=specificity,
        format_risk_score=format_risk,
        overall_ats_score=overall,
        strengths=["Clear structure"],
        issues=issues or [],
        missing_keywords=missing_keywords or [],
        rewrite_targets=[],
        summary="Summary",
    )


def build_issue(severity: Literal["low", "medium", "high"]) -> ATSIssue:
    return ATSIssue(title=f"{severity.title()} issue", severity=severity, explanation="Explain")


@pytest.mark.parametrize(
    ("audit", "expected_scenario", "expected_note"),
    [
        (
            build_ats_audit(
                overall=96, keyword=95, parseability=94, specificity=92, format_risk=20
            ),
            "exceptional_balanced",
            "This CV is screening-ready. Structure, language, and evidence are all strong.",
        ),
        (
            build_ats_audit(
                overall=96,
                keyword=78,
                parseability=94,
                specificity=92,
                format_risk=20,
                missing_keywords=["SQL", "ETL", "Tableau"],
            ),
            "exceptional_keyword_polish",
            "This CV is near top-tier. Keyword coverage is the main thing still holding it back.",
        ),
        (
            build_ats_audit(
                overall=95, keyword=93, parseability=78, specificity=91, format_risk=40
            ),
            "exceptional_format_watch",
            "This CV is strong, but formatting still creates avoidable screening risk.",
        ),
        (
            build_ats_audit(
                overall=93, keyword=88, parseability=90, specificity=87, format_risk=24
            ),
            "excellent_balanced",
            "This CV is strong and shortlist-worthy. The core screening signals are in place.",
        ),
        (
            build_ats_audit(
                overall=91,
                keyword=76,
                parseability=90,
                specificity=87,
                format_risk=24,
                missing_keywords=["Python", "Automation", "APIs"],
            ),
            "excellent_keyword_polish",
            "This CV is strong, but the role language is not tight enough for a top-tier read.",
        ),
        (
            build_ats_audit(
                overall=90, keyword=88, parseability=79, specificity=86, format_risk=42
            ),
            "excellent_format_watch",
            "This CV is strong, but formatting friction still keeps it out of the top band.",
        ),
        (
            build_ats_audit(
                overall=85, keyword=84, parseability=86, specificity=84, format_risk=26
            ),
            "strong_balanced",
            "This CV is credible, but not standout. It has enough signal to compete.",
        ),
        (
            build_ats_audit(
                overall=84,
                keyword=70,
                parseability=86,
                specificity=82,
                format_risk=26,
                missing_keywords=["SQL", "ETL", "Dashboards", "Power BI"],
            ),
            "strong_keyword_gap",
            "This CV is credible, but still too generic for a tighter shortlist.",
        ),
        (
            build_ats_audit(
                overall=84, keyword=82, parseability=70, specificity=82, format_risk=45
            ),
            "strong_format_friction",
            "This CV has real substance, but formatting still gets in its way.",
        ),
        (
            build_ats_audit(
                overall=83, keyword=82, parseability=84, specificity=58, format_risk=26
            ),
            "strong_specificity_gap",
            "This CV has usable substance, but the experience bullets are too vague to stand out.",
        ),
        (
            build_ats_audit(
                overall=75,
                keyword=68,
                parseability=82,
                specificity=78,
                format_risk=28,
                missing_keywords=["SQL", "ETL", "Pandas", "Visualization"],
            ),
            "good_keyword_gap",
            "This CV is average. The role language is too weak for a stronger read.",
        ),
        (
            build_ats_audit(
                overall=74, keyword=82, parseability=68, specificity=78, format_risk=44
            ),
            "good_format_friction",
            "This CV is average. Formatting problems still create avoidable screening risk.",
        ),
        (
            build_ats_audit(
                overall=73, keyword=82, parseability=82, specificity=52, format_risk=28
            ),
            "good_specificity_gap",
            "This CV is average. The experience is too vague to read as strong.",
        ),
        (
            build_ats_audit(
                overall=72,
                keyword=72,
                parseability=72,
                specificity=70,
                format_risk=36,
                missing_keywords=["SQL", "ETL", "Analytics"],
            ),
            "good_mixed_friction",
            "This CV is average. Several basic screening signals are still weak.",
        ),
        (
            build_ats_audit(
                overall=65,
                keyword=66,
                parseability=82,
                specificity=80,
                format_risk=28,
                missing_keywords=["SQL", "ETL", "Stakeholders"],
            ),
            "fair_keyword_gap",
            "This CV is below bar for competitive screening. The role language is too thin.",
        ),
        (
            build_ats_audit(
                overall=64, keyword=82, parseability=65, specificity=80, format_risk=48
            ),
            "fair_format_friction",
            "This CV is below bar for competitive screening. Parseability and layout are still problems.",
        ),
        (
            build_ats_audit(
                overall=63, keyword=82, parseability=82, specificity=48, format_risk=28
            ),
            "fair_specificity_gap",
            "This CV is below bar for competitive screening. The experience lacks concrete proof.",
        ),
        (
            build_ats_audit(
                overall=62,
                keyword=68,
                parseability=71,
                specificity=68,
                format_risk=38,
                missing_keywords=["SQL", "ETL"],
                issues=[build_issue("high"), build_issue("medium")],
            ),
            "fair_multi_friction",
            "This CV is below bar. Too many screening basics are still weak.",
        ),
        (
            build_ats_audit(
                overall=55,
                keyword=60,
                parseability=63,
                specificity=58,
                format_risk=46,
                missing_keywords=["SQL", "ETL", "Stakeholders", "Automation"],
                issues=[build_issue("medium"), build_issue("medium")],
            ),
            "marginal_rebuild",
            "This CV is weak. It needs a serious rewrite before it is worth sending again.",
        ),
        (
            build_ats_audit(
                overall=35,
                keyword=44,
                parseability=40,
                specificity=45,
                format_risk=72,
                missing_keywords=["SQL", "ETL", "Stakeholders", "Automation", "Python"],
                issues=[build_issue("high"), build_issue("high"), build_issue("medium")],
            ),
            "poor_structural",
            "This CV is not competitive in its current form. The structure and screening signals are too weak.",
        ),
    ],
    ids=[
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
    ],
)
def test_ats_directional_note_covers_curated_scenarios(
    audit: ATSAuditResult,
    expected_scenario: str,
    expected_note: str,
) -> None:
    assert _ats_directional_scenario(audit) == expected_scenario
    assert ats_directional_note(audit) == expected_note
