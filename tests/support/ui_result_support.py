from __future__ import annotations

import re
from datetime import UTC, datetime

from ai_cv_assistant.orchestrators import AnalysisRunResult
from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.candidate import CandidateProfile, ExperienceItem
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
    ClaimValidationResult,
    CoverLetterResult,
    CoverLetterVariant,
)
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.interview import InterviewPrepResult, InterviewQuestion, StarHint
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch
from ai_cv_assistant.schemas.rewrite import (
    CVRewriteResult,
    RewriteExample,
    RewritePlanItem,
    RewritePlanSection,
)
from ai_cv_assistant.schemas.session import SessionState
from ai_cv_assistant.ui.components import BRIEF_SECTION_TITLE_CLASS

GUIDED_REVIEW_TITLE_PATTERN = re.compile(
    rf'<h[1-6][^>]*class="[^"]*{re.escape(BRIEF_SECTION_TITLE_CLASS)}[^"]*"[^>]*>'
    r"\s*(?P<title>[^<]+?)\s*</h[1-6]>"
)


def guided_review_titles(markdown: str) -> list[str]:
    return [match.group("title") for match in GUIDED_REVIEW_TITLE_PATTERN.finditer(markdown)]


def assert_has_guided_review_sections(markdown: str, *titles: str) -> None:
    review_titles = guided_review_titles(markdown)
    last_index = -1
    for title in titles:
        try:
            index = review_titles.index(title)
        except ValueError as error:
            raise AssertionError(
                f"Expected guided review section {title!r} to be present."
            ) from error
        assert index != -1, f"Expected guided review section {title!r} to be present."
        assert index > last_index, f"Expected {title!r} to appear after the previous section."
        last_index = index


def assert_lacks_guided_review_sections(markdown: str, *titles: str) -> None:
    review_titles = guided_review_titles(markdown)
    for title in titles:
        assert title not in review_titles


def build_analysis_result() -> AnalysisRunResult:
    now = datetime(2026, 3, 21, 16, 0, tzinfo=UTC)
    session = SessionState(
        session_id="session-123",
        status="completed",
        created_at=now,
        updated_at=now,
    )
    profile = CandidateProfile(
        full_name="Jane Doe",
        headline="Data Analyst",
        summary="Data analyst with Python and SQL experience delivering KPI dashboards.",
        skills=["Python", "SQL", "Streamlit"],
        experience=[
            ExperienceItem(
                role="Data Analyst",
                company="Example Corp",
                start_date="2023-01",
                end_date="Present",
                achievements=["Built weekly KPI dashboards for leadership."],
            )
        ],
    )
    parsed_document = ParsedDocument(
        raw_text="Jane Doe built weekly KPI dashboards for leadership.",
        markdown_text="# CV",
        document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
        parsing_notes=[],
    )
    job_description = ParsedDocument(
        raw_text="Need a data analyst with dashboard, SQL, and ETL exposure.",
        markdown_text="# JD",
        document_metadata=DocumentMetadata(
            source_name="job-description.pdf",
            file_extension=".pdf",
        ),
        parsing_notes=[],
    )
    ats_audit = ATSAuditResult(
        section_clarity_score=82,
        keyword_coverage_score=71,
        parseability_score=88,
        experience_specificity_score=76,
        format_risk_score=22,
        overall_ats_score=78,
        strengths=["Clear work experience order"],
        issues=[],
        missing_keywords=["ETL"],
        rewrite_targets=[],
        summary="Solid ATS baseline with some role-specific gaps.",
    )
    match_result = MatchAnalysisResult(
        overall_match_score=74,
        matched_requirements=[
            RequirementMatch(
                requirement=RequirementItem(
                    requirement="Build dashboards in Python and SQL",
                    category="analytics",
                    importance="required",
                ),
                match_score=86,
                matched=True,
                evidence=["Built weekly KPI dashboards for leadership."],
                explanation="Strong overlap with dashboard work.",
            )
        ],
        partial_matches=[],
        missing_skills=["ETL"],
        strongest_cv_evidence=["Built weekly KPI dashboards for leadership."],
        fit_summary="Strong analytics fit with ETL gaps.",
        key_fit_points=["Dashboard setup", "Reporting expertise"],
    )
    rewrite_result = CVRewriteResult(
        overview="Focus the rewrite on evidence-led role alignment.",
        sections=[
            RewritePlanSection(
                title="Summary Positioning",
                items=[
                    RewritePlanItem(
                        kind="rewrite",
                        title="Rewrite summary for role alignment",
                        rewrite=RewriteExample(
                            section="Summary",
                            current_text=(
                                "Data analyst with Python and SQL experience delivering KPI "
                                "dashboards."
                            ),
                            rewritten_text=(
                                "Data analyst with Python, SQL, and KPI dashboard experience "
                                "aligned to analytics roles."
                            ),
                        ),
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Add stronger dashboard outcome language.",
                    ),
                    RewritePlanItem(
                        kind="advisory",
                        guidance="Clarify missing ETL exposure honestly.",
                    ),
                ],
            )
        ],
    )
    cover_letter = CoverLetterResult(
        letters=[
            CoverLetterVariant(tone="formal", content="Formal grounded letter."),
            CoverLetterVariant(tone="concise", content="Concise grounded letter."),
        ],
    )
    claim_validation = ClaimValidationResult(
        validation_summary="Grounding review complete.",
        cover_letter_review=ClaimValidationArtifactReview(
            summary="Cover letter review complete.",
            supported_findings=[
                ClaimValidationFinding(
                    location="letters[0].content",
                    observed_text="formal letter content matches generated content",
                    reason="This fit point is grounded in the generated content.",
                )
            ],
        ),
    )
    interview_prep = InterviewPrepResult(
        questions=[
            InterviewQuestion(
                question="Tell me about a dashboard you built.",
                category="experience",
            ),
            InterviewQuestion(
                question="How do you validate SQL reporting accuracy?",
                category="technical",
            ),
            InterviewQuestion(
                question="Describe an analytics workflow you automated.",
                category="behavioral",
            ),
            InterviewQuestion(
                question="How would you address your ETL gap?",
                category="skill_gap",
            ),
            InterviewQuestion(
                question="How do you prioritize analytics requests?",
                category="general",
            ),
        ],
        weak_areas=["ETL exposure"],
        star_hints=[
            StarHint(topic="Dashboard delivery"),
            StarHint(topic="SQL reporting accuracy"),
            StarHint(topic="Leadership reporting"),
        ],
        prep_summary="Lead with dashboard and SQL evidence.",
    )
    return AnalysisRunResult(
        session=session,
        parsed_document=parsed_document,
        job_description=job_description,
        candidate_profile=profile,
        ats_audit=ats_audit,
        match_analysis=match_result,
        cv_rewrite=rewrite_result,
        cover_letter=cover_letter,
        claim_validation=claim_validation,
        interview_prep=interview_prep,
        warnings=(),
    )


def build_multilingual_analysis_result() -> AnalysisRunResult:
    result = build_analysis_result()
    return AnalysisRunResult(
        session=result.session,
        parsed_document=result.parsed_document,
        job_description=result.job_description,
        candidate_profile=result.candidate_profile,
        ats_audit=result.ats_audit.model_copy(
            update={"summary": "Tvirtas ATS pagrindas, bet dar trūksta kelių vaidmens raktažodžių."}
        )
        if result.ats_audit is not None
        else None,
        match_analysis=result.match_analysis.model_copy(
            update={
                "fit_summary": "Analitikos patirtis stipri, bet ETL patirtį verta aiškiau įvardyti.",
                "missing_skills": ["ETL procesai"],
            }
        )
        if result.match_analysis is not None
        else None,
        cv_rewrite=result.cv_rewrite.model_copy(
            update={
                "sections": [
                    RewritePlanSection(
                        title="Santraukos pozicionavimas",
                        items=[
                            RewritePlanItem(
                                kind="rewrite",
                                title=(
                                    "Perrašyk santrauką taip, kad ji aiškiau atitiktų tikslinį "
                                    "vaidmenį."
                                ),
                                rewrite=RewriteExample(
                                    section="Santrauka",
                                    current_text=(
                                        "Data analyst with Python and SQL experience delivering "
                                        "KPI dashboards."
                                    ),
                                    rewritten_text=(
                                        "Duomenų analitikė, kuri aiškiai pagrindžia KPI prietaisų "
                                        "skydelių kūrimo patirtį su Python ir SQL."
                                    ),
                                ),
                            ),
                            RewritePlanItem(
                                kind="advisory",
                                guidance="Aiškiai įvardyk ETL patirties ribas.",
                            ),
                        ],
                    )
                ]
            }
        )
        if result.cv_rewrite is not None
        else None,
        cover_letter=result.cover_letter,
        claim_validation=result.claim_validation.model_copy(
            update={"validation_summary": "Patikra baigta. Visi pagrindiniai teiginiai pagrįsti."}
        )
        if result.claim_validation is not None
        else None,
        interview_prep=result.interview_prep.model_copy(
            update={
                "prep_summary": "Pirmiausia remkis KPI ir SQL pavyzdžiais, tada aiškiai aptark ETL spragą.",
                "weak_areas": ["ETL procesų patirties gilinimas"],
            }
        )
        if result.interview_prep is not None
        else None,
        warnings=(),
    )


def build_ats_only_result() -> AnalysisRunResult:
    full_result = build_analysis_result()
    return AnalysisRunResult(
        session=full_result.session,
        parsed_document=full_result.parsed_document,
        candidate_profile=full_result.candidate_profile,
        ats_audit=full_result.ats_audit,
        warnings=(),
    )


def build_interview_only_result() -> AnalysisRunResult:
    full_result = build_analysis_result()
    return AnalysisRunResult(
        session=full_result.session,
        parsed_document=full_result.parsed_document,
        job_description=full_result.job_description,
        candidate_profile=full_result.candidate_profile,
        match_analysis=full_result.match_analysis,
        interview_prep=full_result.interview_prep,
        warnings=(),
    )


def build_cover_letter_only_result() -> AnalysisRunResult:
    full_result = build_analysis_result()
    return AnalysisRunResult(
        session=full_result.session,
        parsed_document=full_result.parsed_document,
        job_description=full_result.job_description,
        candidate_profile=full_result.candidate_profile,
        match_analysis=full_result.match_analysis,
        cover_letter=full_result.cover_letter,
        claim_validation=full_result.claim_validation,
        warnings=(),
    )


def build_overview_result() -> AnalysisRunResult:
    full_result = build_analysis_result()
    return AnalysisRunResult(
        session=full_result.session,
        ats_audit=full_result.ats_audit,
        match_analysis=full_result.match_analysis,
        warnings=(),
    )
