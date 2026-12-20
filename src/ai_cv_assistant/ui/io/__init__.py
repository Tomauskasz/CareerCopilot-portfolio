"""I/O handling for the Streamlit UI."""

from ai_cv_assistant.ui.io.artifacts import render_json_artifact, render_source_preview
from ai_cv_assistant.ui.io.files import cleanup_temp_files, persist_uploaded_file
from ai_cv_assistant.ui.io.run_diff_exports import build_run_diff_export_payload

__all__ = [
    "build_run_diff_export_payload",
    "cleanup_temp_files",
    "persist_uploaded_file",
    "render_json_artifact",
    "render_source_preview",
]
