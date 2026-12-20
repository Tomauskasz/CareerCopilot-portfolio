from ai_cv_assistant.schemas.ats import ATSAuditResult, ATSIssue, RewriteTarget
from ai_cv_assistant.schemas.candidate import (
    CandidateProfile,
    EducationItem,
    ExperienceItem,
    ProjectItem,
)
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.schemas.matching import MatchAnalysisResult, RequirementItem, RequirementMatch
from ai_cv_assistant.services.prompt_payloads import (
    build_analysis_context_block,
    build_ats_audit_prompt_payload,
    build_match_analysis_prompt_payload,
    build_review_context_block,
)


def build_candidate_profile() -> CandidateProfile:
    return CandidateProfile(
        full_name="Jane Doe",
        full_name_source_excerpt="Jane Doe",
        headline="Data Analyst",
        headline_source_excerpt="Data Analyst",
        summary="Data analyst with Python and SQL experience.",
        summary_source_excerpt="Data analyst with Python and SQL experience.",
        location="Warsaw, Poland",
        location_source_excerpt="Warsaw, Poland",
        skills=["Python", "SQL"],
        skill_source_excerpts={
            "Python": "Python, SQL, Streamlit",
            "SQL": "Python, SQL, Streamlit",
        },
        certifications=["AWS CCP"],
        certification_source_excerpts={"AWS CCP": "AWS CCP"},
        languages=["English"],
        language_source_excerpts={"English": "English"},
        experience=[
            ExperienceItem(
                role="Data Analyst",
                company="Example Corp",
                start_date="2023-01",
                end_date="Present",
                achievements=["Built KPI dashboards."],
                skills=["Streamlit"],
                source_excerpt="Built KPI dashboards from source text.",
                field_source_excerpts={
                    "role": "Data Analyst | Example Corp | 2023-01 to Present",
                    "company": "Data Analyst | Example Corp | 2023-01 to Present",
                },
            )
        ],
        education=[
            EducationItem(
                institution="Example University",
                degree="BSc",
                field_of_study="Statistics",
                start_date="2019",
                end_date="2023",
                location="Vilnius",
                highlights=["Dean's list"],
                source_excerpt="BSc Statistics, Example University",
                field_source_excerpts={
                    "institution": "BSc Statistics, Example University",
                    "degree": "BSc Statistics, Example University",
                },
            )
        ],
        projects=[
            ProjectItem(
                name="Forecasting App",
                role="Builder",
                description="Detailed project prose that should stay out of summaries.",
                technologies=["Python", "Streamlit"],
                source_excerpt="Source-backed project excerpt.",
                field_source_excerpts={"name": "Source-backed project excerpt."},
                technology_source_excerpts={"Python": "Python, SQL, Streamlit"},
            )
        ],
    )


def build_parsed_document(source_name: str, raw_text: str) -> ParsedDocument:
    return ParsedDocument(
        raw_text=raw_text,
        markdown_text="# markdown that should not be serialized",
        document_metadata=DocumentMetadata(
            source_name=source_name,
            file_extension=".pdf",
            source_path="C:/secret/input.pdf",
            mime_type="application/pdf",
            file_size_bytes=123,
            page_count=2,
        ),
        parsing_notes=["parser note that should not be serialized"],
    )


def build_ats_audit_result() -> ATSAuditResult:
    return ATSAuditResult(
        section_clarity_score=82,
        keyword_coverage_score=71,
        parseability_score=88,
        experience_specificity_score=76,
        format_risk_score=22,
        overall_ats_score=78,
        strengths=["Clear work experience order"],
        issues=[ATSIssue(title="Gap", severity="low", explanation="Minor keyword gap")],
        missing_keywords=["ETL"],
        rewrite_targets=[
            RewriteTarget(
                section="Summary",
                current_problem="Too generic",
                suggested_fix="Add impact and target keywords",
            )
        ],
        summary="Solid ATS baseline with some role-specific gaps.",
    )


def build_match_analysis_result() -> MatchAnalysisResult:
    return MatchAnalysisResult(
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
                explanation="Strong overlap with reporting and analytics experience.",
            )
        ],
        partial_matches=[],
        missing_skills=["ETL"],
        strongest_cv_evidence=["Built weekly KPI dashboards for leadership."],
        fit_summary="Strong analytics fit with some ETL gaps.",
    )


def test_build_analysis_context_block_trims_summary_and_document_payloads() -> None:
    block = build_analysis_context_block(
        build_candidate_profile(),
        build_parsed_document("resume.pdf", "Jane Doe CV text"),
        build_parsed_document("job.pdf", "Need SQL and dashboarding experience."),
    )

    assert "CandidateProfile JSON (summary context only; parsed CV is authoritative):" in block
    assert '"source_name":"resume.pdf"' in block
    assert '"source_name":"job.pdf"' in block
    assert '"raw_text":"Jane Doe CV text"' in block
    assert '"raw_text":"Need SQL and dashboarding experience."' in block
    assert '"raw_source_evidence_lines":["Jane Doe CV text"]' in block
    assert '"raw_source_evidence_lines":["Need SQL and dashboarding experience."]' in block
    assert '"role":"Data Analyst"' in block
    assert '"institution":"Example University"' in block
    assert '"name":"Forecasting App"' in block
    assert "markdown_text" not in block
    assert "parsing_notes" not in block
    assert "source_path" not in block
    assert "mime_type" not in block
    assert "file_size_bytes" not in block
    assert "page_count" not in block
    assert "achievements" not in block
    assert "Detailed project prose that should stay out of summaries." not in block
    assert "source_excerpt" not in block
    assert "full_name_source_excerpt" not in block
    assert "headline_source_excerpt" not in block
    assert "summary_source_excerpt" not in block
    assert "location_source_excerpt" not in block
    assert "skill_source_excerpts" not in block
    assert "certification_source_excerpts" not in block
    assert "language_source_excerpts" not in block
    assert "field_source_excerpts" not in block
    assert "technology_source_excerpts" not in block
    assert "highlights" not in block


def test_build_analysis_context_block_uses_null_for_missing_job_description() -> None:
    block = build_analysis_context_block(
        build_candidate_profile(),
        build_parsed_document("resume.pdf", "Jane Doe CV text"),
    )

    assert "Optional parsed job description JSON:\nnull" in block


def test_build_trimmed_ats_and_match_payloads_exclude_non_prompt_fields() -> None:
    ats_payload = build_ats_audit_prompt_payload(build_ats_audit_result())
    match_payload = build_match_analysis_prompt_payload(build_match_analysis_result())

    assert ats_payload["overall_ats_score"] == 78
    assert ats_payload["summary"] == "Solid ATS baseline with some role-specific gaps."
    assert "strengths" not in ats_payload

    assert match_payload["overall_match_score"] == 74
    assert match_payload["fit_summary"] == "Strong analytics fit with some ETL gaps."
    assert "requirement" in match_payload["matched_requirements"][0]


def test_build_review_context_block_includes_trimmed_review_subsets() -> None:
    block = build_review_context_block(
        build_candidate_profile(),
        build_parsed_document("resume.pdf", "Jane Doe CV text"),
        build_parsed_document("job.pdf", "Need SQL and dashboarding experience."),
        build_ats_audit_result(),
        build_match_analysis_result(),
    )

    assert "ATSAuditResult JSON:" in block
    assert '"overall_ats_score":78' in block
    assert '"summary":"Solid ATS baseline with some role-specific gaps."' in block
    assert "strengths" not in block
    assert "MatchAnalysisResult JSON:" in block
    assert '"overall_match_score":74' in block
    assert '"fit_summary":"Strong analytics fit with some ETL gaps."' in block
    assert "raw_source_evidence_lines" not in block
