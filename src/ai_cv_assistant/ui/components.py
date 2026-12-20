"""Reusable Streamlit UI helpers for the CareerCopilot review experience.

This module re-exports rendering functions from the render subpackage and
provides I/O utilities for file handling and artifact management.
"""

from __future__ import annotations

from ai_cv_assistant.ui.io.files import (
    UploadedFileProtocol,
    cleanup_temp_files,
    persist_uploaded_file,
)
from ai_cv_assistant.ui.render import (
    BriefSectionConfig,
    MetricValue,
    inject_styles,
    render_artifacts_section,
    render_ats_section,
    render_brief_divider,
    render_brief_section_header,
    render_claim_validation_section,
    render_cover_letter_section,
    render_detail_list,
    render_inline_note,
    render_interview_section,
    render_match_section,
    render_metric_row,
    render_profile_section,
    render_result_brief,
    render_result_overview,
    render_rewrite_section,
    render_rich_copy,
    render_section_intro,
    render_subsection_heading,
    render_tag_list,
    render_text_label,
    render_workspace_header,
)
from ai_cv_assistant.ui.render.primitives import (
    ACTION_BAND_INNER_KEY,
    ACTION_BAND_KEY,
    ACTION_BAND_NARROW_KEY,
    ARTIFACTS_REGION_KEY,
    BRIEF_SECTION_TITLE_CLASS,
    COVER_LETTER_RERUN_ACTION_KEY,
    COVER_LETTER_WRAPPER_KEY,
    OVERVIEW_MAIN_KEY,
    OVERVIEW_RAIL_KEY,
    OVERVIEW_SHELL_KEY,
    RESULT_EDITORIAL_REGION_KEYS,
    SETUP_EDITORIAL_REGION_KEYS,
    SETUP_LEAD_KEY,
    SETUP_MAIN_KEY,
    SETUP_MAIN_NARROW_KEY,
    SETUP_RAIL_KEY,
    SETUP_SHELL_KEY,
    WARNING_REGION_KEY,
    streamlit_key_selector,
)
from ai_cv_assistant.ui.scoring import tone_label

__all__ = [
    # I/O - Files
    "UploadedFileProtocol",
    "cleanup_temp_files",
    "persist_uploaded_file",
    # Rendering - Primitives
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
    # Rendering - Sections
    "render_ats_section",
    "render_artifacts_section",
    "render_claim_validation_section",
    "render_cover_letter_section",
    "render_interview_section",
    "render_match_section",
    "render_profile_section",
    "render_result_brief",
    "render_result_overview",
    "render_rewrite_section",
    # Key constants
    "ACTION_BAND_KEY",
    "ACTION_BAND_INNER_KEY",
    "ACTION_BAND_NARROW_KEY",
    "ARTIFACTS_REGION_KEY",
    "BRIEF_SECTION_TITLE_CLASS",
    "COVER_LETTER_RERUN_ACTION_KEY",
    "COVER_LETTER_WRAPPER_KEY",
    "OVERVIEW_MAIN_KEY",
    "OVERVIEW_RAIL_KEY",
    "OVERVIEW_SHELL_KEY",
    "RESULT_EDITORIAL_REGION_KEYS",
    "SETUP_EDITORIAL_REGION_KEYS",
    "SETUP_LEAD_KEY",
    "SETUP_MAIN_KEY",
    "SETUP_MAIN_NARROW_KEY",
    "SETUP_RAIL_KEY",
    "SETUP_SHELL_KEY",
    "WARNING_REGION_KEY",
    "streamlit_key_selector",
    # Scoring
    "tone_label",
]
