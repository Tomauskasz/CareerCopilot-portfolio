from __future__ import annotations

from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.services.language_policy import (
    build_cv_language_instruction,
    determine_language_policy,
)


def build_document(text: str, name: str) -> ParsedDocument:
    return ParsedDocument(
        raw_text=text,
        markdown_text=text,
        document_metadata=DocumentMetadata(source_name=name, file_extension=".txt"),
        parsing_notes=[],
    )


def test_determine_language_policy_prefers_cv_language_for_cross_language_runs() -> None:
    parsed_cv = build_document(
        (
            "Experienced data analyst with Python, SQL, dashboard delivery, stakeholder reporting, "
            "and experimentation support across business teams."
        ),
        "resume.txt",
    )
    job_description = build_document(
        (
            "Ieškome duomenų analitiko, kuris kurtų KPI ataskaitas, dirbtų su SQL ir padėtų "
            "tobulinti eksperimentų analizę."
        ),
        "job.txt",
    )

    policy = determine_language_policy(parsed_cv=parsed_cv, job_description=job_description)

    assert policy.cv_language == "en"
    assert policy.job_language == "lt"
    assert policy.output_language == "en"


def test_determine_language_policy_falls_back_to_cv_language_without_job_description() -> None:
    parsed_cv = build_document(
        (
            "Duomenų analitikė, kuri kuria KPI ataskaitas, automatizuoja SQL užklausas ir teikia "
            "įžvalgas vadovybei."
        ),
        "cv.txt",
    )

    policy = determine_language_policy(parsed_cv=parsed_cv, job_description=None)

    assert policy.cv_language == "lt"
    assert policy.job_language is None
    assert policy.output_language == "lt"


def test_build_cv_language_instruction_mentions_cv_selected_output_language() -> None:
    parsed_cv = build_document(
        (
            "Experienced data analyst with Python, SQL, KPI dashboards, stakeholder reporting, "
            "and documentation of recurring business metrics."
        ),
        "resume.txt",
    )
    job_description = build_document(
        (
            "Ieškome analitiko, kuris gebėtų automatizuoti ataskaitų teikimą ir aiškiai komunikuotų "
            "su verslo komandomis."
        ),
        "job.txt",
    )

    instruction = build_cv_language_instruction(
        parsed_cv=parsed_cv,
        job_description=job_description,
    )

    assert "detected CV language: `en`" in instruction
    assert "detected job-description language: `lt`" in instruction
    assert "required output language: `en`" in instruction


def test_determine_language_policy_keeps_unknown_output_language_when_detection_is_uncertain() -> (
    None
):
    parsed_cv = build_document("Short CV text", "resume.txt")
    job_description = build_document(
        (
            "Ieškome analitiko, kuris gebėtų automatizuoti ataskaitų teikimą ir aiškiai komunikuotų "
            "su verslo komandomis."
        ),
        "job.txt",
    )

    policy = determine_language_policy(parsed_cv=parsed_cv, job_description=job_description)

    assert policy.cv_language is None
    assert policy.job_language == "lt"
    assert policy.output_language is None


def test_build_cv_language_instruction_avoids_forcing_english_when_cv_language_is_unknown() -> None:
    parsed_cv = build_document("Short CV text", "resume.txt")
    job_description = build_document(
        (
            "Ieškome analitiko, kuris gebėtų automatizuoti ataskaitų teikimą ir aiškiai komunikuotų "
            "su verslo komandomis."
        ),
        "job.txt",
    )

    instruction = build_cv_language_instruction(
        parsed_cv=parsed_cv,
        job_description=job_description,
    )

    assert "detected CV language: `unknown`" in instruction
    assert "required output language" not in instruction
    assert "preserve the language of the parsed CV text" in instruction
