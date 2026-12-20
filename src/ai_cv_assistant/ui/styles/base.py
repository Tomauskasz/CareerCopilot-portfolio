"""Base selectors and layout CSS for CareerCopilot UI."""


def streamlit_key_selector(key: str) -> str:
    """Return the stable Streamlit class selector for a keyed container."""
    return f".st-key-{key}"


SETUP_SHELL_KEY = "cc-setup-shell"
SETUP_LEAD_KEY = "cc-setup-lead"
SETUP_MAIN_KEY = "cc-setup-main"
SETUP_MAIN_NARROW_KEY = "cc-setup-main-narrow"
SETUP_RAIL_KEY = "cc-setup-rail"
ACTION_BAND_KEY = "cc-action-band"
ACTION_BAND_NARROW_KEY = "cc-action-band-narrow"
ACTION_BAND_INNER_KEY = "cc-action-band-inner"
COVER_LETTER_RERUN_ACTION_KEY = "rerun-cover-action"
OVERVIEW_SHELL_KEY = "cc-overview-shell"
OVERVIEW_MAIN_KEY = "cc-overview-main"
OVERVIEW_RAIL_KEY = "cc-overview-rail"
WARNING_REGION_KEY = "cc-warning-region"
ARTIFACTS_REGION_KEY = "cc-artifacts-region"
ARTIFACT_EXPORTS_PANEL_KEY = "cc-artifact-exports-panel"
ARTIFACT_SOURCES_PANEL_KEY = "cc-artifact-sources-panel"
COVER_LETTER_WRAPPER_KEY = "cc-letter-wrapper"

SETUP_EDITORIAL_REGION_KEYS = (
    SETUP_SHELL_KEY,
    SETUP_LEAD_KEY,
    SETUP_MAIN_KEY,
    SETUP_MAIN_NARROW_KEY,
    SETUP_RAIL_KEY,
    ACTION_BAND_KEY,
    ACTION_BAND_NARROW_KEY,
)
RESULT_EDITORIAL_REGION_KEYS = (
    OVERVIEW_SHELL_KEY,
    OVERVIEW_MAIN_KEY,
    OVERVIEW_RAIL_KEY,
    WARNING_REGION_KEY,
    ARTIFACTS_REGION_KEY,
    ARTIFACT_EXPORTS_PANEL_KEY,
    ARTIFACT_SOURCES_PANEL_KEY,
)


def _build_selectors() -> dict[str, str]:
    """Build all selector strings used in CSS generation."""
    return {
        "setup_shell": streamlit_key_selector(SETUP_SHELL_KEY),
        "setup_lead": streamlit_key_selector(SETUP_LEAD_KEY),
        "setup_main": streamlit_key_selector(SETUP_MAIN_KEY),
        "setup_main_narrow": streamlit_key_selector(SETUP_MAIN_NARROW_KEY),
        "setup_rail": streamlit_key_selector(SETUP_RAIL_KEY),
        "action_band": streamlit_key_selector(ACTION_BAND_KEY),
        "action_band_narrow": streamlit_key_selector(ACTION_BAND_NARROW_KEY),
        "action_band_inner": streamlit_key_selector(ACTION_BAND_INNER_KEY),
        "cover_letter_rerun_action": streamlit_key_selector(COVER_LETTER_RERUN_ACTION_KEY),
        "overview_shell": streamlit_key_selector(OVERVIEW_SHELL_KEY),
        "overview_main": streamlit_key_selector(OVERVIEW_MAIN_KEY),
        "overview_rail": streamlit_key_selector(OVERVIEW_RAIL_KEY),
        "warning_region": streamlit_key_selector(WARNING_REGION_KEY),
        "artifacts_region": streamlit_key_selector(ARTIFACTS_REGION_KEY),
        "artifact_exports_panel": streamlit_key_selector(ARTIFACT_EXPORTS_PANEL_KEY),
        "artifact_sources_panel": streamlit_key_selector(ARTIFACT_SOURCES_PANEL_KEY),
    }


SELECTORS = _build_selectors()


BASE_CSS = """
.stApp {
    background:
        radial-gradient(
            ellipse 140% 80% at 8% -5%,
            color-mix(in srgb, var(--cc-secondary) 16%, transparent),
            transparent 45%
        ),
        radial-gradient(
            ellipse 120% 70% at 92% 8%,
            color-mix(in srgb, var(--cc-warning) 18%, transparent),
            transparent 40%
        ),
        radial-gradient(
            ellipse 90% 50% at 50% 102%,
            color-mix(in srgb, var(--cc-info) 10%, transparent),
            transparent 46%
        ),
        radial-gradient(
            ellipse 95% 55% at 92% 58%,
            color-mix(in srgb, var(--cc-danger) 7%, transparent),
            transparent 50%
        ),
        linear-gradient(
            180deg,
            var(--cc-bg-highlight) 0%,
            var(--cc-bg) 40%,
            var(--cc-bg-soft) 100%
        );
    background-attachment: fixed;
    color: var(--cc-text);
    font-family: var(--cc-body-font);
    font-kerning: normal;
    text-rendering: optimizeLegibility;
}

.stApp button,
.stApp input,
.stApp select,
.stApp textarea,
.stApp [data-baseweb="select"] * {
    font-family: var(--cc-body-font);
}

.block-container :where(p, li, label, h1, h2, h3, span, div, pre) {
    overflow-wrap: anywhere;
    word-break: break-word;
}

.block-container :where(p, li, label, h1, h2, h3, span, div, pre, textarea) {
    text-align: start;
    unicode-bidi: plaintext;
}

.block-container {
    font-kerning: normal;
    max-width: min(1120px, 100%);
    padding-left: clamp(1.1rem, 2.2vw, 1.75rem);
    padding-right: clamp(1.1rem, 2.2vw, 1.75rem);
    padding-top: var(--cc-space-2xl);
    padding-bottom: var(--cc-space-3xl);
}

.block-container h1,
.block-container h2,
.block-container h3 {
    color: var(--cc-text);
    font-family: var(--cc-display-font);
    font-weight: var(--cc-weight-bold);
    letter-spacing: var(--cc-tracking-heading);
}

.block-container h2 {
    font-size: var(--cc-text-heading);
    line-height: var(--cc-leading-tight);
}

.block-container h3 {
    font-size: var(--cc-text-title);
    line-height: var(--cc-leading-snug);
    margin-top: 0;
    margin-bottom: 0;
    margin-left: 0;
    margin-right: 0;
}

.stHorizontalBlock > .stColumn {
    min-width: 0;
}

.block-container p,
.block-container li,
.block-container label {
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
}

.stSidebar {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-surface-muted) 82%, var(--cc-secondary-soft)) 0%,
        color-mix(in srgb, var(--cc-bg-soft) 88%, var(--cc-info-soft)) 100%
    );
}

.stSidebar > div {
    padding: var(--cc-space-md);
}

[data-testid="stSidebarContent"] {
    background: transparent;
}

/* Hide Streamlit header anchor links */
.stMarkdown h1 a,
.stMarkdown h2 a,
.stMarkdown h3 a,
.stMarkdown h4 a,
.stMarkdown h5 a,
.stMarkdown h6 a,
a.header-anchor,
a.st-anchor {
    display: none !important;
}
"""


__all__ = [
    "ACTION_BAND_INNER_KEY",
    "ACTION_BAND_KEY",
    "ACTION_BAND_NARROW_KEY",
    "COVER_LETTER_RERUN_ACTION_KEY",
    "ARTIFACT_EXPORTS_PANEL_KEY",
    "ARTIFACTS_REGION_KEY",
    "ARTIFACT_SOURCES_PANEL_KEY",
    "BASE_CSS",
    "COVER_LETTER_WRAPPER_KEY",
    "OVERVIEW_MAIN_KEY",
    "OVERVIEW_RAIL_KEY",
    "OVERVIEW_SHELL_KEY",
    "RESULT_EDITORIAL_REGION_KEYS",
    "SELECTORS",
    "SETUP_EDITORIAL_REGION_KEYS",
    "SETUP_LEAD_KEY",
    "SETUP_MAIN_KEY",
    "SETUP_MAIN_NARROW_KEY",
    "SETUP_RAIL_KEY",
    "SETUP_SHELL_KEY",
    "WARNING_REGION_KEY",
    "streamlit_key_selector",
]
