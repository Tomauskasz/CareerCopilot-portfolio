from __future__ import annotations

from ai_cv_assistant.schemas.ats import ATSAuditResult, ATSIssue, RewriteTarget
from ai_cv_assistant.schemas.candidate import CandidateProfile, ExperienceItem
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch
from ai_cv_assistant.services.keyword_placement_planner_service import (
    KeywordPlacementPlannerService,
)


class ResolverStub:
    def __init__(self, responses: dict[str, list[str]]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, int]] = []

    def resolve(self, text: str, *, limit: int = 3) -> list[str]:
        self.calls.append((text, limit))
        return self.responses.get(text, [])


def build_parsed_cv() -> ParsedDocument:
    return ParsedDocument(
        raw_text=(
            "Jane Doe\n"
            "Data analyst with Python experience.\n"
            "Built stakeholder dashboards used in weekly business reviews.\n"
            "Automated recurring data pipeline checks for reporting handoffs."
        ),
        markdown_text="# CV",
        document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
        parsing_notes=[],
    )


def build_candidate_profile() -> CandidateProfile:
    return CandidateProfile(
        full_name="Jane Doe",
        headline="Data Analyst",
        summary="Analyst with Python experience and dashboard reporting work.",
        skills=["Python", "Dashboards"],
        experience=[
            ExperienceItem(
                role="Data Analyst",
                company="Example Corp",
                achievements=[
                    "Built stakeholder dashboards used in weekly business reviews.",
                    "Automated recurring data pipeline checks for reporting handoffs.",
                ],
            )
        ],
    )


def build_ats_audit() -> ATSAuditResult:
    return ATSAuditResult(
        section_clarity_score=80,
        keyword_coverage_score=68,
        parseability_score=88,
        experience_specificity_score=74,
        format_risk_score=18,
        overall_ats_score=76,
        strengths=["Clear chronology"],
        issues=[
            ATSIssue(title="Role language thin", severity="medium", explanation="Missing terms")
        ],
        missing_keywords=["ETL", "A/B testing"],
        rewrite_targets=[
            RewriteTarget(
                section="Summary",
                current_problem="Role language is generic.",
                suggested_fix="Reference ETL work only if the CV already proves it.",
            )
        ],
        summary="Keyword coverage needs work.",
    )


def build_match_analysis() -> MatchAnalysisResult:
    return MatchAnalysisResult(
        overall_match_score=74,
        matched_requirements=[
            RequirementMatch(
                requirement=RequirementItem(requirement="Dashboards", importance="required"),
                match_score=90,
                matched=True,
                evidence=["Built stakeholder dashboards used in weekly business reviews."],
            )
        ],
        partial_matches=[
            RequirementMatch(
                requirement=RequirementItem(requirement="Python", importance="required"),
                match_score=58,
                matched=False,
                evidence=[],
            ),
            RequirementMatch(
                requirement=RequirementItem(requirement="ETL", importance="required"),
                match_score=51,
                matched=False,
                evidence=["Automated recurring data pipeline checks for reporting handoffs."],
            ),
        ],
        missing_skills=["A/B testing"],
        strongest_cv_evidence=["Built stakeholder dashboards used in weekly business reviews."],
        key_fit_points=["Strong reporting evidence"],
        fit_summary="Good fit with some gaps.",
    )


def test_keyword_placement_planner_classifies_keywords_conservatively() -> None:
    service = KeywordPlacementPlannerService()

    result = service.plan_keyword_placement(
        parsed_cv=build_parsed_cv(),
        candidate_profile=build_candidate_profile(),
        ats_audit=build_ats_audit(),
        match_analysis=build_match_analysis(),
    )

    items = {item.keyword: item for item in result.items}

    assert items["Dashboards"].coverage_status == "covered"
    assert items["Python"].coverage_status == "weak"
    assert items["ETL"].coverage_status == "missing_supportable"
    assert items["A/B testing"].coverage_status == "unsupported_to_add"
    assert items["ETL"].recommended_sections[0].section in {"Summary", "Experience"}
    assert items["A/B testing"].recommended_sections[0].section != "Summary"


def test_keyword_placement_planner_keeps_unsupported_keywords_advisory_only() -> None:
    service = KeywordPlacementPlannerService()

    result = service.plan_keyword_placement(
        parsed_cv=build_parsed_cv(),
        candidate_profile=build_candidate_profile(),
        ats_audit=build_ats_audit(),
        match_analysis=build_match_analysis(),
    )

    unsupported_item = next(
        item for item in result.items if item.coverage_status == "unsupported_to_add"
    )

    assert unsupported_item.keyword == "A/B testing"
    assert unsupported_item.caution_note is not None
    assert "Do not add" in unsupported_item.caution_note
    assert "Leave A/B testing out for now" in unsupported_item.suggested_direction
    assert unsupported_item.grounded_evidence == []


def test_keyword_placement_planner_uses_evidence_resolver_for_supportable_gaps() -> None:
    resolver = ResolverStub(
        {"Looker": ["Built stakeholder reporting in Looker for weekly reviews."]}
    )
    service = KeywordPlacementPlannerService(evidence_resolver=resolver)
    match_analysis = build_match_analysis().model_copy(
        update={
            "matched_requirements": [],
            "partial_matches": [
                RequirementMatch(
                    requirement=RequirementItem(requirement="Looker", importance="preferred"),
                    match_score=49,
                    matched=False,
                    evidence=[],
                )
            ],
            "missing_skills": ["Looker"],
        }
    )

    result = service.plan_keyword_placement(
        parsed_cv=build_parsed_cv(),
        candidate_profile=build_candidate_profile(),
        ats_audit=build_ats_audit().model_copy(update={"missing_keywords": ["Looker"]}),
        match_analysis=match_analysis,
    )

    looker_item = next(item for item in result.items if item.keyword == "Looker")

    assert looker_item.coverage_status == "missing_supportable"
    assert looker_item.grounded_evidence == [
        "Built stakeholder reporting in Looker for weekly reviews."
    ]
    assert resolver.calls[0] == ("Looker", 3)


def test_keyword_placement_planner_does_not_treat_embedded_substrings_as_exact_matches() -> None:
    service = KeywordPlacementPlannerService()
    parsed_cv = build_parsed_cv().model_copy(
        update={
            "raw_text": "Jane Doe\nBuilt retail reporting workflows for weekly business reviews."
        }
    )
    profile = build_candidate_profile().model_copy(
        update={
            "summary": "Analyst with retail reporting experience.",
            "experience": [],
            "skills": [],
        }
    )
    ats_audit = build_ats_audit().model_copy(update={"missing_keywords": ["AI"]})
    match_analysis = build_match_analysis().model_copy(
        update={
            "matched_requirements": [],
            "partial_matches": [],
            "missing_skills": ["AI"],
        }
    )

    result = service.plan_keyword_placement(
        parsed_cv=parsed_cv,
        candidate_profile=profile,
        ats_audit=ats_audit,
        match_analysis=match_analysis,
    )

    ai_item = next(item for item in result.items if item.keyword == "AI")

    assert ai_item.coverage_status == "unsupported_to_add"
