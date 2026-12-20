"""Shared prompt-payload serializers for backend services."""

from __future__ import annotations

import json
from typing import Any

from ai_cv_assistant.schemas.ats import ATSAuditResult
from ai_cv_assistant.schemas.candidate import CandidateProfile
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.matching import MatchAnalysisResult


def build_candidate_profile_summary_payload(
    candidate_profile: CandidateProfile,
) -> dict[str, Any]:
    """Return a summary-only CandidateProfile payload for prompt context.

    Parsed CV content remains the authoritative evidence source. This payload keeps
    low-risk summary scaffolding while excluding richer nested prose that could be
    mistaken for primary evidence.
    """

    return candidate_profile.model_dump(
        mode="json",
        include={
            "full_name": True,
            "headline": True,
            "summary": True,
            "email": True,
            "phone": True,
            "location": True,
            "linkedin_url": True,
            "portfolio_url": True,
            "skills": True,
            "certifications": True,
            "languages": True,
            "experience": {
                "__all__": {
                    "role": True,
                    "company": True,
                    "start_date": True,
                    "end_date": True,
                    "location": True,
                    "employment_type": True,
                }
            },
            "education": {
                "__all__": {
                    "institution": True,
                    "degree": True,
                    "field_of_study": True,
                    "start_date": True,
                    "end_date": True,
                    "location": True,
                }
            },
            "projects": {
                "__all__": {
                    "name": True,
                    "role": True,
                    "technologies": True,
                }
            },
        },
        exclude_none=True,
    )


def dump_candidate_profile_summary_json(candidate_profile: CandidateProfile) -> str:
    """Serialize the summary-only candidate profile payload as compact JSON."""

    return json.dumps(
        build_candidate_profile_summary_payload(candidate_profile),
        ensure_ascii=False,
        separators=(",", ":"),
    )


def build_parsed_document_prompt_payload(document: ParsedDocument) -> dict[str, Any]:
    """Return the lean parsed-document payload used in review flows."""

    return {
        "raw_text": document.raw_text,
        "document_metadata": {
            "source_name": document.document_metadata.source_name,
            "file_extension": document.document_metadata.file_extension,
        },
    }


def build_generation_parsed_document_prompt_payload(document: ParsedDocument) -> dict[str, Any]:
    """Return generation payloads with extra raw-source evidence lines."""

    payload = build_parsed_document_prompt_payload(document)
    payload["raw_source_evidence_lines"] = _raw_source_evidence_lines(document.raw_text)
    return payload


def _raw_source_evidence_lines(raw_text: str) -> list[str]:
    """Extract non-empty alphanumeric raw-text lines for prompt grounding."""

    lines: list[str] = []
    for line in raw_text.splitlines():
        normalized = line.strip()
        if normalized and any(char.isalnum() for char in normalized):
            lines.append(normalized)
    return lines


def dump_parsed_document_prompt_json(document: ParsedDocument) -> str:
    """Serialize the lean parsed-document review payload as compact JSON."""

    return json.dumps(
        build_parsed_document_prompt_payload(document),
        ensure_ascii=False,
        separators=(",", ":"),
    )


def dump_generation_parsed_document_prompt_json(document: ParsedDocument) -> str:
    """Serialize the richer generation parsed-document payload as compact JSON."""

    return json.dumps(
        build_generation_parsed_document_prompt_payload(document),
        ensure_ascii=False,
        separators=(",", ":"),
    )


def build_ats_audit_prompt_payload(result: ATSAuditResult) -> dict[str, Any]:
    """Return the trimmed ATS audit payload used in downstream prompts."""

    return result.model_dump(
        mode="json",
        include={
            "section_clarity_score",
            "keyword_coverage_score",
            "parseability_score",
            "experience_specificity_score",
            "format_risk_score",
            "overall_ats_score",
            "summary",
            "issues",
            "missing_keywords",
            "rewrite_targets",
        },
        exclude_none=True,
    )


def dump_ats_audit_prompt_json(result: ATSAuditResult) -> str:
    """Serialize the ATS audit prompt payload as compact JSON."""

    return json.dumps(
        build_ats_audit_prompt_payload(result),
        ensure_ascii=False,
        separators=(",", ":"),
    )


def build_match_analysis_prompt_payload(result: MatchAnalysisResult) -> dict[str, Any]:
    """Return the trimmed match-analysis payload used in downstream prompts."""

    return result.model_dump(
        mode="json",
        include={
            "overall_match_score",
            "matched_requirements",
            "partial_matches",
            "missing_skills",
            "strongest_cv_evidence",
            "fit_summary",
        },
        exclude_none=True,
    )


def build_generation_match_analysis_prompt_payload(
    result: MatchAnalysisResult,
) -> dict[str, Any]:
    """Return the generation-time match-analysis payload."""

    return build_match_analysis_prompt_payload(result)


def dump_match_analysis_prompt_json(result: MatchAnalysisResult) -> str:
    """Serialize the match-analysis review payload as compact JSON."""

    return json.dumps(
        build_match_analysis_prompt_payload(result),
        ensure_ascii=False,
        separators=(",", ":"),
    )


def dump_generation_match_analysis_prompt_json(
    result: MatchAnalysisResult,
) -> str:
    """Serialize the generation-time match-analysis payload as compact JSON."""

    return json.dumps(
        build_generation_match_analysis_prompt_payload(result),
        ensure_ascii=False,
        separators=(",", ":"),
    )


def build_analysis_context_payload(
    candidate_profile: CandidateProfile,
    parsed_cv: ParsedDocument,
    job_description: ParsedDocument | None = None,
) -> dict[str, Any]:
    """Assemble the common generation context payload for authoring services."""

    return {
        "candidate_profile": build_candidate_profile_summary_payload(candidate_profile),
        "parsed_cv": build_generation_parsed_document_prompt_payload(parsed_cv),
        "parsed_job_description": (
            build_generation_parsed_document_prompt_payload(job_description)
            if job_description is not None
            else None
        ),
    }


def build_analysis_context_block(
    candidate_profile: CandidateProfile,
    parsed_cv: ParsedDocument,
    job_description: ParsedDocument | None = None,
) -> str:
    """Render the common generation context payloads into a prompt block."""

    analysis_context = build_analysis_context_payload(
        candidate_profile,
        parsed_cv,
        job_description,
    )
    return (
        "CandidateProfile JSON (summary context only; parsed CV is authoritative):\n"
        f"{json.dumps(analysis_context['candidate_profile'], ensure_ascii=False, separators=(',', ':'))}\n\n"
        f"Parsed CV JSON:\n{json.dumps(analysis_context['parsed_cv'], ensure_ascii=False, separators=(',', ':'))}\n\n"
        "Optional parsed job description JSON:\n"
        f"{json.dumps(analysis_context['parsed_job_description'], ensure_ascii=False, separators=(',', ':'))}"
    )


def build_review_context_payload(
    candidate_profile: CandidateProfile,
    parsed_cv: ParsedDocument,
    job_description: ParsedDocument | None = None,
    ats_audit: ATSAuditResult | None = None,
    match_analysis: MatchAnalysisResult | None = None,
) -> dict[str, Any]:
    """Assemble the common review context payload for grounding-style checks."""

    return {
        "candidate_profile": build_candidate_profile_summary_payload(candidate_profile),
        "parsed_cv": build_parsed_document_prompt_payload(parsed_cv),
        "parsed_job_description": (
            build_parsed_document_prompt_payload(job_description)
            if job_description is not None
            else None
        ),
        "ats_audit_result": (
            build_ats_audit_prompt_payload(ats_audit) if ats_audit is not None else None
        ),
        "match_analysis_result": (
            build_match_analysis_prompt_payload(match_analysis)
            if match_analysis is not None
            else None
        ),
    }


def build_review_context_block(
    candidate_profile: CandidateProfile,
    parsed_cv: ParsedDocument,
    job_description: ParsedDocument | None = None,
    ats_audit: ATSAuditResult | None = None,
    match_analysis: MatchAnalysisResult | None = None,
) -> str:
    """Render the common review context payloads into a prompt block."""

    review_context = build_review_context_payload(
        candidate_profile,
        parsed_cv,
        job_description,
        ats_audit,
        match_analysis,
    )
    sections = [
        "CandidateProfile JSON (summary context only; parsed CV is authoritative):\n"
        f"{json.dumps(review_context['candidate_profile'], ensure_ascii=False, separators=(',', ':'))}",
        f"Parsed CV JSON:\n{json.dumps(review_context['parsed_cv'], ensure_ascii=False, separators=(',', ':'))}",
    ]
    if review_context["ats_audit_result"] is not None:
        sections.append(
            "ATSAuditResult JSON:\n"
            f"{json.dumps(review_context['ats_audit_result'], ensure_ascii=False, separators=(',', ':'))}"
        )
    if review_context["match_analysis_result"] is not None:
        sections.append(
            "MatchAnalysisResult JSON:\n"
            f"{json.dumps(review_context['match_analysis_result'], ensure_ascii=False, separators=(',', ':'))}"
        )
    sections.append(
        "Optional parsed job description JSON:\n"
        f"{json.dumps(review_context['parsed_job_description'], ensure_ascii=False, separators=(',', ':'))}"
    )
    return "\n\n".join(sections)


__all__ = [
    "build_ats_audit_prompt_payload",
    "build_analysis_context_block",
    "build_analysis_context_payload",
    "build_candidate_profile_summary_payload",
    "build_generation_parsed_document_prompt_payload",
    "build_parsed_document_prompt_payload",
    "build_match_analysis_prompt_payload",
    "build_review_context_block",
    "build_review_context_payload",
    "dump_ats_audit_prompt_json",
    "dump_generation_parsed_document_prompt_json",
    "dump_match_analysis_prompt_json",
    "dump_parsed_document_prompt_json",
    "dump_candidate_profile_summary_json",
]
