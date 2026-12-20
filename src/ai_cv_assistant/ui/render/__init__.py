"""Render subpackage for CareerCopilot UI."""

from ai_cv_assistant.ui.render.cards import (
    render_claim_validation_artifact_review,
    render_claim_validation_finding,
    render_issue_card,
    render_letter_document,
    render_match_card,
    render_rewrite_example,
)
from ai_cv_assistant.ui.render.data import (
    render_education,
    render_experience,
    render_projects,
    render_requirement_group,
)
from ai_cv_assistant.ui.render.keyword_placement_section import render_keyword_placement_section
from ai_cv_assistant.ui.render.primitives import (
    BriefSectionConfig,
    MetricValue,
    inject_styles,
    render_brief_divider,
    render_brief_section_header,
    render_detail_list,
    render_inline_note,
    render_metric_row,
    render_rich_copy,
    render_section_intro,
    render_subsection_heading,
    render_tag_list,
    render_text_label,
    render_workspace_header,
)
from ai_cv_assistant.ui.render.run_diff_section import render_run_diff_section
from ai_cv_assistant.ui.render.sections import (
    render_artifacts_section,
    render_ats_section,
    render_claim_validation_section,
    render_cover_letter_section,
    render_interview_section,
    render_match_section,
    render_profile_section,
    render_result_brief,
    render_result_overview,
    render_rewrite_section,
)
from ai_cv_assistant.ui.render.slots import (
    ReviewWorkspaceExtensionContext,
    ReviewWorkspaceExtensionRenderer,
    ReviewWorkspaceExtensionSlot,
    iter_review_workspace_slots,
    register_review_workspace_slot,
)
from ai_cv_assistant.ui.render.story_bank_section import render_story_bank_section
from ai_cv_assistant.ui.render.tailored_cv_section import render_tailored_cv_section

__all__ = [
    # Primitives
    "BriefSectionConfig",
    "MetricValue",
    "inject_styles",
    "render_brief_divider",
    "render_brief_section_header",
    "render_detail_list",
    "render_inline_note",
    "render_metric_row",
    "render_rich_copy",
    "render_subsection_heading",
    "render_section_intro",
    "render_tag_list",
    "render_text_label",
    "render_workspace_header",
    # Extension slots
    "ReviewWorkspaceExtensionContext",
    "ReviewWorkspaceExtensionRenderer",
    "ReviewWorkspaceExtensionSlot",
    "iter_review_workspace_slots",
    "register_review_workspace_slot",
    # Sections
    "render_ats_section",
    "render_claim_validation_section",
    "render_cover_letter_section",
    "render_interview_section",
    "render_keyword_placement_section",
    "render_match_section",
    "render_profile_section",
    "render_rewrite_section",
    "render_result_brief",
    "render_result_overview",
    "render_run_diff_section",
    "render_story_bank_section",
    "render_tailored_cv_section",
    "render_artifacts_section",
    # Cards
    "render_claim_validation_finding",
    "render_claim_validation_artifact_review",
    "render_issue_card",
    "render_letter_document",
    "render_match_card",
    "render_rewrite_example",
    # Data
    "render_education",
    "render_experience",
    "render_projects",
    "render_requirement_group",
]
