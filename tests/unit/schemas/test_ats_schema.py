import pytest
from pydantic import ValidationError

from ai_cv_assistant.schemas.ats import ATSAuditResult, ATSIssue, RewriteTarget


def test_ats_audit_result_validates_scores_and_nested_items() -> None:
    result = ATSAuditResult(
        section_clarity_score=82,
        keyword_coverage_score=71,
        parseability_score=88,
        experience_specificity_score=76,
        format_risk_score=22,
        overall_ats_score=78,
        strengths=["Clear work history"],
        issues=[
            ATSIssue(
                title="Missing role-specific keywords",
                severity="medium",
                explanation="The CV mentions Python but not ETL or dashboarding.",
            )
        ],
        missing_keywords=["ETL", "A/B testing"],
        rewrite_targets=[
            RewriteTarget(
                section="Summary",
                current_problem="Description is too generic",
                suggested_fix="Highlight analytics stack and business impact",
            )
        ],
        summary="The CV is reasonably clear, but needs more role-specific terminology.",
    )

    assert result.overall_ats_score == 78
    assert result.issues[0].severity == "medium"


def test_ats_audit_rejects_out_of_range_scores() -> None:
    with pytest.raises(ValidationError):
        ATSAuditResult.model_validate(
            {
                "section_clarity_score": 101,
                "keyword_coverage_score": 70,
                "parseability_score": 80,
                "experience_specificity_score": 75,
                "format_risk_score": 20,
                "overall_ats_score": 80,
                "summary": "Invalid because one score is too high.",
            }
        )


def test_ats_issue_rejects_invalid_severity() -> None:
    with pytest.raises(ValidationError):
        ATSIssue.model_validate(
            {
                "title": "Keyword gap",
                "severity": "critical",
                "explanation": "Not part of the supported severity scale.",
            }
        )


@pytest.mark.parametrize(
    "missing_field",
    [
        "section_clarity_score",
        "keyword_coverage_score",
        "parseability_score",
        "experience_specificity_score",
        "format_risk_score",
        "overall_ats_score",
    ],
)
def test_ats_audit_requires_all_score_fields(missing_field: str) -> None:
    payload = {
        "section_clarity_score": 82,
        "keyword_coverage_score": 71,
        "parseability_score": 88,
        "experience_specificity_score": 76,
        "format_risk_score": 22,
        "overall_ats_score": 78,
        "summary": "The CV is reasonably clear, but needs more role-specific terminology.",
    }
    payload.pop(missing_field)

    with pytest.raises(ValidationError):
        ATSAuditResult.model_validate(payload)


def test_ats_issue_requires_non_empty_explanation() -> None:
    with pytest.raises(ValidationError):
        ATSIssue.model_validate(
            {
                "title": "Keyword gap",
                "severity": "medium",
                "explanation": "",
            }
        )


def test_rewrite_target_requires_non_empty_strings() -> None:
    with pytest.raises(ValidationError):
        RewriteTarget.model_validate(
            {
                "section": "",
                "current_problem": "Too generic",
                "suggested_fix": "Add concrete metrics",
            }
        )


def test_ats_audit_json_schema_contains_required_scores() -> None:
    schema = ATSAuditResult.model_json_schema()

    assert "overall_ats_score" in schema["properties"]
    assert "summary" in schema["required"]
