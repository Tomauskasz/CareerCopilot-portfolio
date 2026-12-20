"""Artifact rendering functions for JSON exports and source previews."""

from __future__ import annotations

import json

import streamlit as st
from pydantic import BaseModel

_SOURCE_PREVIEW_CHAR_LIMIT = 6000
_SOURCE_PREVIEW_LINE_LIMIT = 80

_ICON_MAP = {
    "candidate": ":material/person:",
    "ats": ":material/fact_check:",
    "match": ":material/compare:",
    "rewrite": ":material/edit:",
    "grounding": ":material/verified:",
    "cover": ":material/mail_outline:",
    "trust": ":material/security:",
    "interview": ":material/event:",
}


def _extract_icon_key(label: str) -> str:
    label_lower = label.lower()
    if "candidate" in label_lower:
        return "candidate"
    if "ats" in label_lower:
        return "ats"
    if "match" in label_lower:
        return "match"
    if "rewrite" in label_lower:
        return "rewrite"
    if "grounding" in label_lower:
        return "grounding"
    if "cover" in label_lower:
        return "cover"
    if "trust" in label_lower or "claim" in label_lower:
        return "trust"
    if "interview" in label_lower:
        return "interview"
    return "default"


def _serialize_payload(model: BaseModel | object) -> object:
    if isinstance(model, BaseModel):
        return model.model_dump(mode="json")
    return model


def render_json_artifact(
    label: str,
    model: BaseModel | object,
    file_name: str,
    *,
    serialized_json: str | None = None,
) -> None:
    """Render an expandable JSON block plus download button."""

    try:
        json_str = (
            serialized_json
            if serialized_json is not None
            else json.dumps(_serialize_payload(model), indent=2, ensure_ascii=True)
        )
    except Exception:
        st.error(f"Could not serialize {label}. The data may be malformed.")
        return

    icon_key = _extract_icon_key(label)
    icon = _ICON_MAP.get(icon_key, ":material/code:")
    expander_label = f"{icon} {label}"

    with st.expander(expander_label, expanded=False):
        st.caption("Debug export only. Use the Documents column for shareable files.")
        st.code(json_str, language="json", line_numbers=True)

        btn_col1, btn_col2 = st.columns([1, 1], gap="small")
        with btn_col1:
            st.download_button(
                label=f"Download {file_name}",
                data=json_str,
                file_name=file_name,
                mime="application/json",
                use_container_width=True,
                type="secondary",
            )
        with btn_col2:
            copy_label = "Copy to clipboard"
            if st.button(copy_label, key=f"copy-{file_name}", use_container_width=True):
                st.code(json_str, language=None)
                st.toast(f"Copied {label} to clipboard", icon=":material/check:")


def render_source_preview(content: str, *, key: str) -> None:
    """Render a preview of parsed source content."""

    if not content or not content.strip():
        st.caption(":material/info: No content available for preview.")
        return

    st.caption("Source evidence preview.")

    lines = content.splitlines()
    is_small_enough = (
        len(content) <= _SOURCE_PREVIEW_CHAR_LIMIT and len(lines) <= _SOURCE_PREVIEW_LINE_LIMIT
    )
    if is_small_enough:
        st.code(content, language=None, line_numbers=True)
        return

    show_full = st.toggle("Show full source", key=f"{key}-full-source", value=False)
    if show_full:
        st.code(content, language=None, line_numbers=True)
        return

    preview = (
        "\n".join(lines[:_SOURCE_PREVIEW_LINE_LIMIT])
        if len(lines) > _SOURCE_PREVIEW_LINE_LIMIT
        else content[:_SOURCE_PREVIEW_CHAR_LIMIT].rstrip()
    )
    st.code(preview, language=None, line_numbers=False)
    st.caption("Shortened preview shown to keep the page responsive.")


__all__ = [
    "render_json_artifact",
    "render_source_preview",
]
