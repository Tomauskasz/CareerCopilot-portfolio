from __future__ import annotations

import json
from io import BytesIO
from typing import Any, cast
from zipfile import ZipFile

import pytest
from tests.support.ui_result_support import build_analysis_result

from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
)
from ai_cv_assistant.schemas.grounding import GroundingIssue, GroundingReviewResult
from ai_cv_assistant.schemas.keyword_planner import KeywordPlacementPlanResult
from ai_cv_assistant.schemas.run_diff import AnalysisDiffResult
from ai_cv_assistant.schemas.tailored_cv import TailoredCVDraftPackage, TailoredCVDraftResult
from ai_cv_assistant.ui.export import (
    CoverLetterExportPayload,
    ExportBundleMetadata,
    ExportFormat,
    ReviewBriefExportPayload,
    build_export_downloads,
)
from ai_cv_assistant.ui.export import registry as export_registry
from ai_cv_assistant.ui.export import serializers as export_serializers
from ai_cv_assistant.ui.export.bundles import BundleArtifact, build_export_bundle

export_registry_any = cast(Any, export_registry)
export_serializers_any = cast(Any, export_serializers)


def _build_tailored_package() -> TailoredCVDraftPackage:
    return TailoredCVDraftPackage(
        draft=TailoredCVDraftResult.model_validate(
            {
                "overview": "Tailored draft overview.",
                "headline": "Data Analyst | SQL | Python",
                "sections": [
                    {
                        "kind": "summary",
                        "title": "Professional Summary",
                        "blocks": [{"kind": "paragraph", "content": "Grounded summary."}],
                    }
                ],
            }
        ),
        grounding_review=GroundingReviewResult(
            verdict="warn",
            summary="Keep one line conservative.",
            issues=[
                GroundingIssue(
                    field="headline",
                    offending_text="Data Analyst | SQL | Python",
                    category="unsupported_claim",
                    severity="low",
                    reason="Keep the headline tighter.",
                )
            ],
        ),
        claim_review=ClaimValidationArtifactReview(
            summary="One line should be softened.",
            unsupported_findings=[
                ClaimValidationFinding(
                    location="headline",
                    observed_text="Data Analyst | SQL | Python",
                    reason="Keep the headline tighter.",
                )
            ],
        ),
    )


def test_build_export_downloads_for_review_brief_include_expected_formats() -> None:
    result = build_analysis_result()

    downloads = build_export_downloads(
        "review_brief",
        ReviewBriefExportPayload(
            result=result,
            flow_label="Full Review",
            display_claim_validation=result.claim_validation,
        ),
        file_stem="career-copilot-review-session-123",
    )

    by_format = {download.format: download for download in downloads}

    assert tuple(by_format) == (
        ExportFormat.MARKDOWN,
        ExportFormat.DOCX,
        ExportFormat.PDF,
        ExportFormat.JSON,
    )
    assert "CareerCopilot Full Review" in by_format[ExportFormat.MARKDOWN].data.decode("utf-8")
    assert by_format[ExportFormat.DOCX].data[:2] == b"PK"
    assert by_format[ExportFormat.PDF].data.startswith(b"%PDF")
    assert by_format[ExportFormat.JSON].data.startswith(b"{")


def test_build_export_downloads_for_cover_letters_include_txt() -> None:
    result = build_analysis_result()
    assert result.cover_letter is not None

    downloads = build_export_downloads(
        "cover_letter",
        CoverLetterExportPayload(
            cover_letters=result.cover_letter,
            review=result.claim_validation.cover_letter_review if result.claim_validation else None,
        ),
        file_stem="cover-letters-session-123",
    )

    by_format = {download.format: download for download in downloads}

    assert ExportFormat.TXT in by_format
    assert "Formal Cover Letter" in by_format[ExportFormat.TXT].data.decode("utf-8")


def test_build_export_downloads_for_tailored_cv_include_markdown_docx_and_pdf() -> None:
    downloads = build_export_downloads(
        "tailored_cv_draft",
        _build_tailored_package(),
        file_stem="tailored-cv-draft",
    )

    by_format = {download.format: download for download in downloads}

    assert "Tailored CV Draft" in by_format[ExportFormat.MARKDOWN].data.decode("utf-8")
    assert by_format[ExportFormat.DOCX].data[:2] == b"PK"
    assert by_format[ExportFormat.PDF].data.startswith(b"%PDF")


def test_build_export_downloads_for_keyword_plan_include_human_formats() -> None:
    plan = KeywordPlacementPlanResult.model_validate(
        {
            "overview": "Use evidence-first keyword placement.",
            "items": [
                {
                    "keyword": "ETL",
                    "importance": "high",
                    "coverage_status": "missing_supportable",
                    "why_it_matters": "Role-relevant keyword.",
                    "recommended_sections": [{"section": "Experience"}],
                    "suggested_direction": "Anchor ETL wording to existing workflow evidence.",
                }
            ],
        }
    )

    downloads = build_export_downloads(
        "keyword_placement_plan",
        plan,
        file_stem="keyword-placement-plan",
    )

    assert {download.format for download in downloads} == {
        ExportFormat.MARKDOWN,
        ExportFormat.DOCX,
        ExportFormat.PDF,
        ExportFormat.JSON,
    }


def test_render_export_downloads_uses_four_columns_for_four_formats(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from contextlib import nullcontext

    from ai_cv_assistant.ui.export.models import ExportDownload
    from ai_cv_assistant.ui.export.rendering import render_export_downloads

    column_specs: list[int] = []
    labels: list[str] = []
    injected_scripts: list[str] = []

    monkeypatch.setattr(
        "ai_cv_assistant.ui.export.rendering.st.columns",
        lambda spec, **kwargs: (
            column_specs.append(spec) or tuple(nullcontext() for _ in range(spec))
        ),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.export.rendering.st.download_button",
        lambda *args, **kwargs: labels.append(str(kwargs.get("label") or args[0])),
    )
    monkeypatch.setattr(
        "ai_cv_assistant.ui.export.rendering.component_html",
        lambda markup, **kwargs: injected_scripts.append(str(markup)),
    )

    render_export_downloads(
        (
            ExportDownload(ExportFormat.MARKDOWN, "Markdown", "a.md", "text/markdown", b"1"),
            ExportDownload(
                ExportFormat.DOCX,
                "DOCX",
                "a.docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                b"2",
            ),
            ExportDownload(ExportFormat.PDF, "PDF", "a.pdf", "application/pdf", b"3"),
            ExportDownload(ExportFormat.JSON, "JSON", "a.json", "application/json", b"4"),
        ),
        key_prefix="export",
    )

    assert column_specs == [4]
    assert labels == ["Markdown", "DOCX", "PDF", "JSON"]
    assert any("setInterval" in script for script in injected_scripts)
    assert any("Markdown" in script and ".md" in script for script in injected_scripts)


def test_build_export_downloads_for_run_diff_include_summary_text() -> None:
    diff = AnalysisDiffResult.model_validate(
        {
            "base_run_id": "run-001",
            "compare_run_id": "run-002",
            "summary": "The rerun improved fit coverage.",
            "material_change": True,
        }
    )

    downloads = build_export_downloads(
        "run_diff",
        diff,
        file_stem="run-diff-run-001-to-run-002",
    )

    markdown = next(
        download.data.decode("utf-8")
        for download in downloads
        if download.format == ExportFormat.MARKDOWN
    )
    assert "The rerun improved fit coverage." in markdown


def test_build_export_bundle_includes_human_and_json_exports() -> None:
    result = build_analysis_result()
    review_downloads = build_export_downloads(
        "review_brief",
        ReviewBriefExportPayload(
            result=result,
            flow_label="Full Review",
            display_claim_validation=result.claim_validation,
        ),
        file_stem="career-copilot-review-session-123",
    )

    bundle = build_export_bundle(
        human_exports=review_downloads,
        json_exports=(
            BundleArtifact(
                path="career-copilot-review-session-123.json",
                data=b'{"flow": "Full Review"}',
            ),
        ),
        metadata=ExportBundleMetadata(
            flow_label="Full Review",
            session_id="session-123",
            root_json_file_name="career-copilot-review-session-123.json",
        ),
    )

    with ZipFile(BytesIO(bundle)) as archive:
        names = sorted(archive.namelist())
        manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
        readme = archive.read("README.txt").decode("utf-8")

    assert "README.txt" in names
    assert "manifest.json" in names
    assert "documents/career-copilot-review-session-123.docx" in names
    assert "documents/career-copilot-review-session-123.md" in names
    assert "documents/career-copilot-review-session-123.pdf" in names
    assert "json/career-copilot-review-session-123.json" in names
    assert manifest["entries"]
    assert any(
        entry["path"] == "documents/career-copilot-review-session-123.md"
        for entry in manifest["entries"]
    )
    assert "This packet contains the reusable documents from your review" in readme
    assert "Main review data file" in readme


def test_build_export_downloads_uses_registered_default_file_stem() -> None:
    result = build_analysis_result()

    downloads = build_export_downloads(
        "review_brief",
        ReviewBriefExportPayload(
            result=result,
            flow_label="Full Review",
            display_claim_validation=result.claim_validation,
        ),
        file_stem=export_serializers_any.default_export_file_stem("review_brief"),
    )

    assert {download.file_name for download in downloads} == {
        "career-copilot-review.md",
        "career-copilot-review.docx",
        "career-copilot-review.pdf",
        "career-copilot-review.json",
    }


def test_export_file_stem_prefers_explicit_override() -> None:
    assert (
        export_registry_any.export_file_stem("cover_letter", file_stem="custom-cover-letters")
        == "custom-cover-letters"
    )


def test_register_export_definition_publishes_new_serializer() -> None:
    original_definition = export_serializers_any.get_export_definition("run_diff")
    custom_definition = export_serializers_any.ArtifactExportDefinition(
        serializer=original_definition.serializer,
        default_formats=original_definition.default_formats,
        default_file_stem="custom-run-diff",
    )

    export_serializers_any.register_export_definition("run_diff", custom_definition)
    try:
        assert export_serializers_any.get_export_definition("run_diff") == custom_definition
        assert export_serializers_any.default_export_file_stem("run_diff") == "custom-run-diff"
    finally:
        export_serializers_any.register_export_definition("run_diff", original_definition)
