"""Responsive breakpoints CSS for CareerCopilot UI."""

RESPONSIVE_CSS = """
@media (max-width: 1024px) {
    :root {
        --cc-text-display: 2.2rem;
        --cc-text-heading: 1.5rem;
        --cc-text-title: 1.3rem;
    }

    .block-container {
        padding-top: var(--cc-space-lg);
        padding-bottom: var(--cc-space-xl);
    }

    .cc-shell {
        padding: var(--cc-space-lg) var(--cc-space-md) var(--cc-space-md);
    }

    .cc-shell__content,
    .cc-section-intro,
    .cc-brief-section__summary,
    .cc-setup-panel__body,
    .cc-setup-main,
    .cc-setup-main__body,
    .cc-overview-main__body,
    .cc-overview-rail__body {
        max-width: none;
    }

    .cc-brief-section__header,
    .cc-match-card__header {
        flex-direction: column;
    }

    .cc-finding-dossier {
        grid-template-columns: 1fr;
    }

    .cc-finding-dossier__pane {
        min-width: 0;
    }

    .st-key-cc-setup-shell .stHorizontalBlock,
    .st-key-cc-overview-shell .stHorizontalBlock {
        flex-wrap: wrap;
        gap: var(--cc-space-sm);
    }

    .st-key-cc-setup-shell .stHorizontalBlock > .stColumn,
    .st-key-cc-overview-shell .stHorizontalBlock > .stColumn {
        flex: 1 1 18rem !important;
        width: calc(50% - (var(--cc-space-sm) / 2)) !important;
    }

    .st-key-cc-overview-main .cc-metric-grid {
        grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr));
    }

    .cc-action-band__deliverables {
        gap: var(--cc-space-2xs);
    }

    .cc-run-progress__topline {
        gap: var(--cc-space-xs);
    }

    .st-key-cc-artifacts-region > [data-testid="stHorizontalBlock"] {
        grid-template-columns: 1fr;
    }

    [class*="st-key-cc-rewrite-pair-"] .stHorizontalBlock {
        flex-wrap: wrap;
        gap: var(--cc-space-sm);
    }

    [class*="st-key-cc-rewrite-pair-"] .stHorizontalBlock > .stColumn {
        flex: 1 1 100% !important;
        width: 100% !important;
    }

    .st-key-profile-hero-grid [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap;
    }

    .st-key-profile-hero-grid [data-testid="column"]:first-child,
    .st-key-profile-hero-grid [data-testid="column"]:last-child {
        flex: 1 1 100% !important;
        max-width: none;
        width: 100% !important;
    }

    .st-key-profile-contact-shell {
        margin-left: 0;
        max-width: none;
    }
}

@media (max-width: 768px) {
    :root {
        --cc-text-display: 1.75rem;
        --cc-text-heading: 1.375rem;
        --cc-text-title: 1.2rem;
        --cc-text-lead: 1.0625rem;
    }

    .cc-header-offset {
        height: var(--cc-space-xs);
    }

    .cc-shell {
        padding: var(--cc-space-sm);
    }

    .cc-shell__title {
        font-size: var(--cc-text-display);
    }

    .cc-shell::before {
        height: 10rem;
        right: -6rem;
        top: -6rem;
        width: 10rem;
    }

    .cc-chip-row {
        gap: var(--cc-space-2xs);
    }

    .cc-section-intro__title,
    .cc-overview-main__title {
        font-size: var(--cc-text-heading);
    }

    .st-key-cc-overview-main .cc-rich-copy__paragraph,
    .st-key-cc-overview-main .cc-rich-copy__paragraph--lead {
        font-size: 1rem;
        line-height: 1.72;
    }

    .cc-setup-main__title {
        max-width: 100%;
    }

    .cc-metric {
        min-height: auto;
    }

    .cc-metric__value {
        font-size: clamp(2rem, 1.8rem + 0.6vw, 2.5rem);
    }

    .st-key-cc-setup-shell .stHorizontalBlock,
    .st-key-cc-overview-shell .stHorizontalBlock {
        gap: var(--cc-space-md);
    }

    .st-key-cc-setup-shell .stHorizontalBlock > .stColumn,
    .st-key-cc-overview-shell .stHorizontalBlock > .stColumn {
        flex: 1 1 100% !important;
        width: 100% !important;
    }

    .cc-finding-dossier {
        gap: var(--cc-space-xs);
        padding: var(--cc-space-xs);
    }

    .cc-rewrite-section {
        padding-top: var(--cc-space-md);
    }

    .cc-rewrite-section__title {
        font-size: clamp(1.12rem, 1.06rem + 0.22vw, 1.28rem);
    }

    .cc-rewrite-item-row,
    .cc-rewrite-guidance-item__head {
        align-items: flex-start;
        flex-direction: column;
        gap: var(--cc-space-2xs);
    }

    .stButton > button {
        min-height: 3.1rem;
        width: 100%;
    }

    .stDownloadButton > button {
        min-height: 3.1rem;
        width: 100%;
    }

    .st-key-cc-export-review-download .stDownloadButton > button {
        min-height: 3.1rem;
        width: 100%;
    }

    .st-key-cc-action-band,
    .st-key-cc-action-band-narrow {
        padding: var(--cc-space-md) var(--cc-space-sm);
    }

    .cc-action-band__signal-row,
    .cc-action-band__deliverables,
    .cc-run-progress__topline {
        justify-content: center;
    }

    .cc-run-progress__topline {
        flex-direction: column;
        align-items: flex-start;
    }

    .cc-run-progress__state-chip {
        align-self: flex-start;
    }

    .cc-action-band__title {
        font-size: clamp(1.42rem, 1.24rem + 0.7vw, 1.82rem);
    }

    .st-key-flow-selector-stack .stRadio [role="radiogroup"],
    .st-key-role-input-stack .stRadio [role="radiogroup"] {
        display: grid;
        grid-template-columns: 1fr;
    }

    .st-key-role-input-stack .stRadio [role="radiogroup"] {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .st-key-flow-selector-stack .stRadio [role="radiogroup"] label,
    .st-key-role-input-stack .stRadio [role="radiogroup"] label {
        width: 100%;
    }

    .block-container {
        padding-top: var(--cc-space-md);
        padding-bottom: var(--cc-space-xl);
    }
}
"""
