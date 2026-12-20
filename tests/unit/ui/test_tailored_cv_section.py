from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationFinding,
)
from ai_cv_assistant.schemas.grounding import GroundingIssue, GroundingReviewResult
from ai_cv_assistant.schemas.tailored_cv import TailoredCVDraftPackage, TailoredCVDraftResult
from ai_cv_assistant.ui.export import ExportFormat, build_export_downloads
from ai_cv_assistant.ui.render.tailored_cv_section import (
    build_tailored_cv_warning_messages,
    render_tailored_cv_draft_text,
)


def build_package() -> TailoredCVDraftPackage:
    return TailoredCVDraftPackage(
        draft=TailoredCVDraftResult.model_validate(
            {
                "overview": "Tailored draft overview.",
                "headline": "Data Analyst | SQL | Python",
                "sections": [
                    {
                        "kind": "summary",
                        "title": "Professional Summary",
                        "blocks": [
                            {
                                "kind": "paragraph",
                                "content": "Built weekly KPI dashboards for leadership.",
                            }
                        ],
                    },
                    {
                        "kind": "experience",
                        "title": "Experience",
                        "blocks": [
                            {
                                "kind": "bullets",
                                "heading": "Example Corp",
                                "bullets": [
                                    "Automated SQL reporting for recurring business reviews."
                                ],
                            }
                        ],
                    },
                ],
                "usage_notes": ["Trim or reorder based on page length."],
            }
        ),
        grounding_review=GroundingReviewResult(
            verdict="warn",
            summary="One line should stay conservative.",
            issues=[
                GroundingIssue(
                    field="sections[0]",
                    offending_text="dashboards",
                    category="unsupported_claim",
                    severity="low",
                    reason="Keep scope conservative.",
                )
            ],
        ),
        claim_review=ClaimValidationArtifactReview(
            summary="One line should be softened.",
            unsupported_findings=[
                ClaimValidationFinding(
                    location="headline",
                    observed_text="SQL | Python",
                    reason="Keep the headline tighter.",
                ),
                ClaimValidationFinding(
                    location="sections[0].blocks[0].content",
                    observed_text="KPI dashboards",
                    reason="Keep the scope narrow.",
                ),
            ],
            advisory_notes=["Review before sending."],
        ),
    )


def test_build_tailored_cv_warning_messages_collects_grounding_and_claim_warnings() -> None:
    warnings = build_tailored_cv_warning_messages(build_package())

    assert warnings == [
        "One line should stay conservative.",
        "One line should be softened.",
        "Review before sending.",
    ]


def test_render_tailored_cv_draft_text_marks_unsupported_snippets() -> None:
    package = build_package()

    lines = render_tailored_cv_draft_text(
        package.draft,
        unsupported_findings=package.claim_review.unsupported_findings,
    )

    assert any("cc-unsupported-inline" in line for line in lines)
    assert any("## Professional Summary" == line for line in lines)
    assert any(line.startswith("- Automated SQL reporting") for line in lines)
    assert any(
        line.startswith("**Headline**: ") and "cc-unsupported-inline" in line for line in lines
    )


def test_export_tailored_cv_markdown_includes_review_warning_block() -> None:
    downloads = build_export_downloads(
        "tailored_cv_draft",
        build_package(),
        file_stem="tailored-cv-draft",
        formats=(ExportFormat.MARKDOWN,),
    )
    markdown = downloads[0].data.decode("utf-8")

    assert "# Tailored CV Draft" in markdown
    assert "## Warnings" in markdown
    assert "Grounding review: One line should stay conservative." in markdown
    assert "One line should be softened." in markdown
    assert "## Claim Review" in markdown
    assert "Review before sending." in markdown
    assert "## Professional Summary" in markdown
