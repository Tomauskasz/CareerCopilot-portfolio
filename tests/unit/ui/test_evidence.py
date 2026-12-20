from __future__ import annotations

from dataclasses import replace

from tests.support.ui_result_support import (
    build_analysis_result,
    build_multilingual_analysis_result,
)

from ai_cv_assistant.schemas.candidate import CandidateProfile, ExperienceItem
from ai_cv_assistant.schemas.cover_letter import ClaimValidationFinding
from ai_cv_assistant.schemas.document import DocumentMetadata, ParsedDocument
from ai_cv_assistant.ui.evidence import DeterministicEvidenceResolver, finding_anchor_id
from ai_cv_assistant.ui.render.cards import highlight_unsupported_text


def test_evidence_resolver_prefers_profile_provenance() -> None:
    result = replace(
        build_analysis_result(),
        candidate_profile=CandidateProfile(
            full_name="Jane Doe",
            summary="Data analyst with KPI dashboard delivery experience.",
            summary_source_excerpt="Built weekly KPI dashboards for leadership.",
            experience=[
                ExperienceItem(
                    role="Data Analyst",
                    company="Example Corp",
                    achievements=["Built weekly KPI dashboards for leadership."],
                    source_excerpt="Built weekly KPI dashboards for leadership.",
                )
            ],
        ),
    )
    finding = ClaimValidationFinding(
        location="rewrite.sections[0].items[0].rewrite.rewritten_text",
        observed_text="weekly KPI dashboards",
        reason="This should stay grounded in the original dashboard evidence.",
    )

    resolved = DeterministicEvidenceResolver().resolve(
        finding,
        artifact_key="cv_rewrite",
        analysis_result=result,
    )

    assert resolved
    assert resolved[0].source_type == "profile_provenance"
    assert resolved[0].excerpt == "Built weekly KPI dashboards for leadership."


def test_evidence_resolver_falls_back_to_parsed_cv_window() -> None:
    result = replace(
        build_analysis_result(),
        candidate_profile=CandidateProfile(full_name="Jane Doe"),
        parsed_document=ParsedDocument(
            raw_text=(
                "Jane Doe\n"
                "Built weekly KPI dashboards for leadership.\n"
                "Maintained recurring SQL reporting."
            ),
            markdown_text="# CV",
            document_metadata=DocumentMetadata(source_name="resume.pdf", file_extension=".pdf"),
            parsing_notes=[],
        ),
    )
    finding = ClaimValidationFinding(
        location="letters[0].content",
        observed_text="weekly KPI dashboards",
        reason="This should match the parsed CV text even without stored provenance.",
    )

    resolved = DeterministicEvidenceResolver().resolve(
        finding,
        artifact_key="cover_letter",
        analysis_result=result,
    )

    assert resolved
    assert resolved[0].source_type == "parsed_cv"
    assert "Built weekly KPI dashboards for leadership." in resolved[0].excerpt


def test_evidence_resolver_handles_multilingual_normalization_and_preserves_excerpt() -> None:
    result = replace(
        build_multilingual_analysis_result(),
        candidate_profile=CandidateProfile(
            full_name="Jane Doe",
            summary="Duomenų analitikė su KPI patirtimi.",
            summary_source_excerpt="KPI prietaisų skydelių kūrimo patirtis su Python ir SQL.",
        ),
    )
    finding = ClaimValidationFinding(
        location="rewrite.sections[0].items[0].rewrite.rewritten_text",
        observed_text="KPI PRIETAISŲ skydelių kūrimo patirtis",
        reason="This should resolve across Unicode-safe normalization.",
    )

    resolved = DeterministicEvidenceResolver().resolve(
        finding,
        artifact_key="cv_rewrite",
        analysis_result=result,
    )

    assert resolved
    assert resolved[0].excerpt == "KPI prietaisų skydelių kūrimo patirtis su Python ir SQL."


def test_highlight_unsupported_text_links_back_to_trust_check_findings() -> None:
    finding = ClaimValidationFinding(
        location="letters[0].content",
        observed_text="support cross-team experimentation",
        reason="This overstates supported collaboration scope.",
    )
    anchor_id = finding_anchor_id("cover_letter", finding)

    rendered = highlight_unsupported_text(
        "I am eager to support cross-team experimentation and collaboration.",
        [finding],
        finding_anchor_resolver=lambda current: finding_anchor_id("cover_letter", current),
    )

    assert f'href="#{anchor_id}"' in rendered
