"""CSS extraction for CareerCopilot UI.

This package provides modular CSS organized by concern:
- constants.py: CSS custom properties (theme tokens)
- base.py: Base selectors and layout CSS
- editorial.py: Editorial layout CSS (setup, results, sidebar)
- evidence.py: Evidence block CSS (questions, cards, copy blocks)
- components.py: Component CSS (buttons, inputs, alerts, metrics)
- responsive.py: Responsive breakpoints CSS
- tones.py: 8-level tone CSS for score/claim visualization
"""

from __future__ import annotations

import json

import streamlit as st
from streamlit.components.v1 import html as component_html

from ai_cv_assistant.ui.styles.animations import ANIMATION_CSS
from ai_cv_assistant.ui.styles.base import BASE_CSS
from ai_cv_assistant.ui.styles.components import COMPONENTS_CSS
from ai_cv_assistant.ui.styles.constants import THEME_CSS_VARIABLES
from ai_cv_assistant.ui.styles.editorial import EDITORIAL_CSS
from ai_cv_assistant.ui.styles.evidence import EVIDENCE_CSS
from ai_cv_assistant.ui.styles.responsive import RESPONSIVE_CSS
from ai_cv_assistant.ui.styles.tones import TONE_CSS

CSS_BUILD = (
    THEME_CSS_VARIABLES
    + BASE_CSS
    + EDITORIAL_CSS
    + EVIDENCE_CSS
    + COMPONENTS_CSS
    + ANIMATION_CSS
    + RESPONSIVE_CSS
    + TONE_CSS
)

STYLE_CACHE_KEY = "cc_styles_injected"
STYLE_CACHE_NAME = "__careerCopilotCss"
STYLE_TAG_ID = "cc-theme-styles"


def _session_styles_injected() -> bool:
    try:
        return bool(st.session_state.get(STYLE_CACHE_KEY, False))
    except Exception:
        return False


def _mark_styles_injected() -> None:
    try:
        st.session_state[STYLE_CACHE_KEY] = True
    except Exception:
        return


def _inject_style_markup(*, css: str | None) -> str:
    style_id = json.dumps(STYLE_TAG_ID)
    cache_name = json.dumps(STYLE_CACHE_NAME)
    if css is None:
        return (
            "<script>(() => {"
            f"const styleId = {style_id};"
            f"const cacheName = {cache_name};"
            "const doc = parent.document;"
            "if (doc.getElementById(styleId)) return;"
            "const cssText = parent[cacheName];"
            "if (typeof cssText !== 'string' || !cssText) return;"
            "const style = doc.createElement('style');"
            "style.id = styleId;"
            "style.type = 'text/css';"
            "style.textContent = cssText;"
            "(doc.head || doc.documentElement).appendChild(style);"
            "})();</script>"
        )

    return (
        "<script>(() => {"
        f"const styleId = {style_id};"
        f"const cacheName = {cache_name};"
        f"const cssText = {json.dumps(css)};"
        "const doc = parent.document;"
        "parent[cacheName] = cssText;"
        "let style = doc.getElementById(styleId);"
        "if (!style) {"
        "style = doc.createElement('style');"
        "style.id = styleId;"
        "style.type = 'text/css';"
        "(doc.head || doc.documentElement).appendChild(style);"
        "}"
        "style.textContent = cssText;"
        "})();</script>"
    )


def inject_styles() -> None:
    """Apply the shared adaptive theme to the Streamlit app."""
    component_html(_inject_style_markup(css=CSS_BUILD), height=0, width=0)


__all__ = [
    "inject_styles",
    "CSS_BUILD",
]
