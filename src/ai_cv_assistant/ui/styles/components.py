"""Component CSS for CareerCopilot UI (buttons, inputs, alerts, metrics, expanders)."""

COMPONENTS_CSS = """
.cc-brief-section {
    display: grid;
    gap: 0;
    margin-bottom: 0;
}

.cc-setup-shell-lock-state {
    display: none;
}

.cc-tone-selector-lock-state {
    display: none;
}

.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) {
    position: relative;
}

.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state)::after {
    content: "";
    position: absolute;
    inset: 0;
    z-index: 20;
}

.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .st-key-cc-setup-lead,
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .st-key-cc-action-band,
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .cc-setup-panel,
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .st-key-flow-selector-stack .stRadio,
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .st-key-role-input-stack .stRadio,
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .st-key-tone-selector-stack [data-testid="stPopoverButton"] > button,
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .st-key-tone-selector-popover [data-testid="stPopoverButton"] > button,
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .st-key-cv-upload-stack label[data-testid="stWidgetLabel"],
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .st-key-role-input-stack label[data-testid="stWidgetLabel"],
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .st-key-tone-selector-stack label[data-testid="stWidgetLabel"],
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .st-key-flow-selector-stack label[data-testid="stWidgetLabel"],
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .st-key-role-input-stack .cc-role-input-feedback {
    opacity: var(--cc-disabled-opacity) !important;
    transition: opacity var(--cc-duration-fast) var(--cc-ease-out);
}

.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .st-key-cc-setup-main .st-key-run-review,
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .st-key-cc-setup-main-narrow .st-key-run-review {
    display: none !important;
}

.st-key-tone-selector-stack:has(.cc-tone-selector-lock-state) [data-testid="stPopoverButton"],
.st-key-tone-selector-stack:has(.cc-tone-selector-lock-state) [data-testid="stPopoverButton"] > button {
    opacity: var(--cc-disabled-opacity) !important;
}

.cc-overview-main,
.cc-overview-rail {
    display: grid;
    gap: var(--cc-space-2xs);
}

.cc-overview-rail {
    align-content: start;
}

.cc-overview-main__eyebrow,
.cc-overview-rail__eyebrow {
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.1em;
    text-transform: none;
}

.cc-overview-main__eyebrow {
    color: var(--cc-accent);
}

.cc-overview-rail__eyebrow {
    color: var(--cc-secondary-text);
    margin: 0;
}

.cc-overview-main__title,
.cc-overview-rail__title {
    color: var(--cc-text);
    font-family: var(--cc-display-font);
    letter-spacing: var(--cc-tracking-heading);
    line-height: var(--cc-leading-tight);
    margin: 0 !important;
}

.cc-overview-main__title {
    font-size: clamp(2rem, 1.82rem + 0.36vw, 2.36rem);
    line-height: 1.02;
}

.cc-overview-rail__title {
    font-size: clamp(1.45rem, 1.34rem + 0.2vw, 1.68rem);
    line-height: 1.08;
}

.cc-overview-main__body,
.cc-overview-rail__body {
    color: var(--cc-muted);
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
    margin: 0;
}

.cc-overview-main__body {
    color: color-mix(in srgb, var(--cc-text) 90%, var(--cc-accent-strong));
    max-width: none;
    text-align: justify;
    text-justify: inter-word;
}

.st-key-cc-overview-main .cc-rich-copy {
    display: grid;
    gap: calc(var(--cc-space-lg) + var(--cc-space-xs));
}

.st-key-cc-overview-main .cc-rich-copy p {
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong));
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
    text-align: left;
    text-justify: auto;
}

.st-key-cc-overview-main .cc-metric-grid {
    gap: var(--cc-space-sm);
    grid-template-columns: repeat(2, minmax(0, 1fr));
}

.st-key-cc-overview-main .cc-metric {
    background: color-mix(in srgb, white 74%, var(--cc-bg-highlight));
    border-color: color-mix(in srgb, var(--cc-accent) 16%, var(--cc-line-soft));
    min-height: auto;
    padding: var(--cc-space-xs) var(--cc-space-sm) var(--cc-space-sm);
}

.st-key-cc-overview-main .cc-metric__label {
    color: color-mix(in srgb, var(--cc-accent) 62%, var(--cc-secondary-text));
}

.st-key-cc-overview-main .cc-metric__value {
    font-size: clamp(1.5rem, 1.32rem + 0.22vw, 1.75rem);
    line-height: 1.05;
}

.st-key-cc-overview-main [data-testid="stMarkdownContainer"] ul,
.st-key-cc-overview-main [data-testid="stMarkdownContainer"] li,
.st-key-cc-overview-main [data-testid="stMarkdownContainer"] li p {
    text-align: left !important;
    text-justify: auto !important;
}

.st-key-cc-overview-main [data-testid="stMarkdownContainer"] ul {
    margin-top: var(--cc-space-xs);
}

.cc-overview-rail__body {
    color: color-mix(in srgb, var(--cc-muted) 86%, var(--cc-text));
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
    max-width: var(--cc-measure-compact);
    text-align: justify;
    text-justify: inter-word;
}

.st-key-cc-overview-rail .cc-overview-rail__body,
.st-key-cc-overview-rail .cc-overview-rail__body p {
    text-align: left !important;
    text-justify: auto !important;
}

.cc-overview-rail .cc-list {
    gap: var(--cc-space-xs);
}

.cc-overview-actions {
    display: grid;
    gap: var(--cc-space-xs);
    margin-bottom: var(--cc-space-sm);
}

.cc-overview-actions__item {
    position: relative;
}

.cc-sidebar-row-title,
.cc-sidebar-run-title {
    color: var(--cc-text);
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    line-height: 1.15;
    margin: 0;
}

.cc-overview-rail .cc-list li {
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong));
    display: block;
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
    text-align: justify;
    text-justify: inter-word;
    width: 100%;
}

.st-key-cc-overview-rail .cc-list li,
.st-key-cc-overview-rail .cc-list li p,
.st-key-cc-overview-rail [data-testid="stMarkdownContainer"] li,
.st-key-cc-overview-rail [data-testid="stMarkdownContainer"] li p {
    margin: 0;
    text-align: left !important;
    text-justify: auto !important;
}

.cc-overview-rail .cc-list li::before {
    color: color-mix(in srgb, var(--cc-secondary) 54%, var(--cc-muted));
}

.cc-metric-grid {
    display: grid;
    gap: var(--cc-space-md);
    grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr));
    margin-bottom: var(--cc-space-sm);
}

.cc-metric {
    background: color-mix(in srgb, var(--cc-surface) 90%, var(--cc-bg-highlight));
    border: 1px solid var(--cc-line-soft);
    border-radius: var(--cc-radius-lg);
    box-shadow: none;
    display: grid;
    gap: var(--cc-space-xs);
    grid-template-rows: auto auto;
    min-height: 6rem;
    overflow: hidden;
    place-content: start;
    padding: var(--cc-space-sm) var(--cc-space-md);
    position: relative;
}

.cc-metric__label {
    color: var(--cc-secondary-text);
    display: block;
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.12em;
    line-height: 1.2;
    margin-bottom: 0;
    max-width: 16ch;
    text-wrap: balance;
    text-transform: uppercase;
}

.cc-metric__value {
    align-self: start;
    font-family: var(--cc-display-font);
    font-size: clamp(1.55rem, 1.42rem + 0.4vw, 1.9rem);
    font-variant-numeric: tabular-nums;
    font-weight: var(--cc-weight-bold);
    letter-spacing: var(--cc-tracking-tight);
    line-height: 0.95;
    margin: 0;
    max-width: 12ch;
    text-wrap: balance;
    color: var(--cc-text);
}

.stButton > button,
.stDownloadButton > button {
    border: 1px solid var(--cc-line-accent);
    border-radius: var(--cc-radius-md);
    font-size: var(--cc-text-body);
    font-weight: var(--cc-weight-semibold);
    letter-spacing: 0.01em;
    min-height: 3.1rem;
    white-space: normal;
    transition:
        box-shadow var(--cc-duration-fast) var(--cc-ease-out),
        border-color var(--cc-duration-fast) var(--cc-ease-out),
        background-color var(--cc-duration-fast) var(--cc-ease-out),
        transform var(--cc-duration-fast) var(--cc-ease-out);
}

.stButton > button[kind="primary"] {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-accent) 90%, var(--cc-accent-lift)) 0%,
        var(--cc-accent-strong) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-accent-strong) 78%, black);
    border-radius: var(--cc-radius-md);
    box-shadow: var(--cc-shadow-sm);
    color: var(--cc-on-accent);
    min-height: 3.4rem;
    font-size: 1rem;
    font-weight: 700;
    letter-spacing: 0.01em;
}

.stButton > button[kind="primary"]:hover:not(:disabled) {
    transform: translateY(-1px);
    box-shadow: var(--cc-shadow-md);
    filter: saturate(1.04) brightness(1.02);
}

.stButton > button[kind="primary"]:active:not(:disabled) {
    transform: none;
    box-shadow: var(--cc-shadow-sm);
}

.stButton > button[kind="secondary"] {
    background: var(--cc-control-surface);
    border: 1px solid var(--cc-control-border);
    border-radius: var(--cc-radius-sm);
    box-shadow: 0 1px 0 color-mix(in srgb, white 70%, transparent) inset;
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong));
    font-size: var(--cc-text-body);
    font-weight: var(--cc-weight-regular);
    line-height: 1.6;
    min-height: 40px;
    padding: 4px 12px;
}

.stButton > button:hover:not(:disabled):not([kind="primary"]),
.stButton > button[kind="secondary"]:hover:not(:disabled),
.stDownloadButton > button:hover:not(:disabled) {
    background: var(--cc-premium-hover-surface);
    border-color: var(--cc-premium-hover-border);
    box-shadow: var(--cc-premium-hover-shadow);
}

.st-key-cc-export-review-download .stDownloadButton > button {
    background: var(--cc-export-surface);
    border: 1px solid var(--cc-control-border);
    border-radius: var(--cc-radius-sm);
    box-shadow: 0 1px 0 color-mix(in srgb, white 70%, transparent) inset;
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong));
    font-size: var(--cc-text-body);
    font-weight: var(--cc-weight-regular);
    line-height: 1.6;
    min-height: 40px;
    padding: 4px 12px;
}

.st-key-cc-export-review-download .stDownloadButton > button:hover:not(:disabled) {
    background: var(--cc-premium-hover-surface);
    border-color: var(--cc-premium-hover-border);
    box-shadow: var(--cc-premium-hover-shadow);
}

.st-key-tone-selector-stack button[data-testid="stBaseButton-secondary"]:hover:not(:disabled),
.st-key-tone-selector-popover button[data-testid="stBaseButton-secondary"]:hover:not(:disabled),
.st-key-tone-selector-popover button[data-testid="stPopoverButton"]:hover,
.st-key-tone-selector-stack [data-testid="stPopoverButton"]:hover,
[data-testid="stPopoverButton"]:hover,
.st-key-tone-selector-stack button[data-testid="stBaseButton-secondaryFormSubmit"]:hover:not(:disabled) {
    background: var(--cc-premium-hover-surface) !important;
    border-color: var(--cc-premium-hover-border) !important;
    box-shadow: var(--cc-premium-hover-shadow) !important;
}

.stFileUploader button[data-testid="stBaseButton-secondary"]:hover:not(:disabled) {
    background: var(--cc-premium-hover-surface) !important;
    border-color: var(--cc-premium-hover-border) !important;
    box-shadow: var(--cc-premium-hover-shadow) !important;
}

.stButton > button:disabled {
    opacity: var(--cc-disabled-opacity);
}

.stApp :where(a, button, input, textarea, [data-baseweb="select"] > div):focus-visible {
    outline: 2px solid color-mix(in srgb, var(--cc-accent) 70%, white);
    outline-offset: 2px;
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label:focus-within,
.st-key-role-input-stack .stRadio [role="radiogroup"] label:focus-within {
    border-color: var(--cc-line-accent-strong);
    box-shadow: 0 0 0 3px color-mix(in srgb, var(--cc-accent) 12%, transparent);
}

/* Unselected Radio labels hover (target the full pill) */
.st-key-flow-selector-stack div[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:not(:checked)):hover,
.st-key-role-input-stack div[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:not(:checked)):hover {
    background: var(--cc-premium-hover-surface) !important;
    border-color: var(--cc-premium-hover-border) !important;
    box-shadow: var(--cc-premium-hover-shadow) !important;
}

/* Bolder Radio Indicators (Luxury hover prominence for unselected only) */
div[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:not(:checked)):hover div:first-child > div {
    background: linear-gradient(
        135deg,
        color-mix(in srgb, var(--cc-warning) 42%, var(--cc-accent-strong)) 0%,
        color-mix(in srgb, var(--cc-warning) 24%, white) 100%
    ) !important;
    box-shadow: 0 4px 12px color-mix(in srgb, var(--cc-warning) 10%, transparent) !important;
    transform: scale(1.08);
    transition: transform var(--cc-duration-fast) var(--cc-ease-out), background var(--cc-duration-fast) var(--cc-ease-out);
}

div[data-testid="stRadio"] label[data-baseweb="radio"]:has(input:not(:checked)):hover div:first-child {
    border-color: var(--cc-premium-hover-border) !important;
    background: var(--cc-premium-hover-surface) !important;
    transition:
        background-color var(--cc-duration-fast) var(--cc-ease-out),
        border-color var(--cc-duration-fast) var(--cc-ease-out),
        box-shadow var(--cc-duration-fast) var(--cc-ease-out),
        transform var(--cc-duration-fast) var(--cc-ease-out);
}

.stApp :where(input, textarea, [data-baseweb="select"] > div):focus,
.stApp :where(input, textarea, [data-baseweb="select"] > div):focus-within {
    border-color: var(--cc-line-accent-strong);
    box-shadow: 0 0 0 4px color-mix(in srgb, var(--cc-accent) 14%, transparent);
}

.stAlert,
.stStatusWidget {
    border-radius: var(--cc-radius-lg);
    box-shadow: none;
    overflow: hidden;
}

.stAlert {
    background: var(--cc-alert-surface);
    border: 1px solid var(--cc-alert-border);
    position: relative;
}

.stAlert::before {
    background: linear-gradient(180deg, color-mix(in srgb, var(--cc-secondary) 80%, var(--cc-accent)) 0%, var(--cc-secondary) 100%);
    content: "";
    inset: 0 auto 0 0;
    position: absolute;
    width: 0.28rem;
}

.stAlert p,
.stStatusWidget p {
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
}

.stAlert svg,
.stStatusWidget svg {
    color: var(--cc-alert-icon);
    margin-top: 0.1rem;
}

.stStatusWidget {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-info-soft) 72%, var(--cc-surface)) 0%,
        var(--cc-surface) 100%
    );
    border: 1px solid var(--cc-line-info);
    margin-bottom: var(--cc-space-lg);
}

[data-testid="stHeader"] .stStatusWidget {
    margin-bottom: 0;
}

.cc-run-progress {
    position: relative;
    overflow: hidden;
    padding: var(--cc-space-md);
    border: 1px solid var(--cc-progress-track-line);
    border-radius: var(--cc-radius-xl);
    background: color-mix(in srgb, var(--cc-card-surface) 76%, var(--cc-shell-surface-accent));
    box-shadow: var(--cc-result-card-shadow);
}

.cc-run-progress::before {
    content: "";
    position: absolute;
    inset: 0 auto auto 0;
    height: 3px;
    width: 100%;
    background: var(--cc-progress-fill);
    opacity: 0.75;
}

.cc-run-progress__topline {
    align-items: center;
    display: flex;
    gap: var(--cc-space-sm);
    justify-content: space-between;
    margin-bottom: var(--cc-space-sm);
}

.cc-run-progress__eyebrow {
    align-items: center;
    color: var(--cc-text);
    display: inline-flex;
    flex: 1 1 auto;
    font-size: 0.96rem;
    font-weight: var(--cc-weight-semibold);
    gap: 0.5rem;
    letter-spacing: 0.01em;
    margin-bottom: 0;
    min-width: 0;
    text-transform: none;
}

.cc-run-progress__eyebrow > span {
    min-width: 0;
    overflow-wrap: anywhere;
}

.cc-run-progress__state-chip {
    background: color-mix(in srgb, var(--cc-card-surface) 62%, var(--cc-shell-surface-secondary));
    border: 1px solid var(--cc-line-secondary);
    border-radius: var(--cc-radius-pill);
    color: var(--cc-secondary-text);
    display: inline-flex;
    align-items: center;
    gap: 0.42rem;
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.12em;
    line-height: 1;
    position: relative;
    padding: 0.45rem 0.7rem;
    flex: 0 0 auto;
    text-transform: uppercase;
}

.cc-run-progress__state-chip::before {
    content: "";
    width: 0.44rem;
    height: 0.44rem;
    border-radius: 50%;
    background: currentColor;
    opacity: 0;
    transform: scale(0.9);
    box-shadow: none;
}

.cc-run-progress.is-running {
    border-color: color-mix(in srgb, var(--cc-accent) 28%, var(--cc-line-soft));
    background: var(--cc-progress-surface-running);
}

.cc-run-progress.is-running .cc-run-progress__state-chip {
    background: color-mix(in srgb, var(--cc-card-surface) 56%, var(--cc-shell-surface-secondary));
    border-color: color-mix(in srgb, var(--cc-secondary) 38%, var(--cc-border));
    box-shadow:
        0 0 0 1px color-mix(in srgb, white 34%, transparent),
        0 8px 18px -14px color-mix(in srgb, var(--cc-secondary) 24%, transparent);
    color: color-mix(in srgb, var(--cc-secondary-text) 74%, var(--cc-accent-strong));
}

.cc-run-progress.is-running .cc-run-progress__state-chip::before {
    opacity: 1;
    background: color-mix(in srgb, var(--cc-secondary) 82%, var(--cc-accent));
}

.cc-run-progress.is-complete {
    border-color: color-mix(in srgb, var(--cc-success) 42%, var(--cc-line-soft));
    background: var(--cc-progress-surface-complete);
}

.cc-run-progress.is-complete .cc-run-progress__state-chip {
    background: color-mix(in srgb, var(--cc-card-surface) 58%, var(--cc-shell-surface-success));
    border-color: var(--cc-line-success);
    color: var(--cc-success);
}

.cc-run-progress.is-error {
    border-color: color-mix(in srgb, var(--cc-danger) 40%, var(--cc-line-soft));
    background: var(--cc-progress-surface-error);
}

.cc-run-progress.is-error .cc-run-progress__state-chip {
    background: color-mix(in srgb, var(--cc-card-surface) 64%, var(--cc-danger-soft));
    border-color: var(--cc-line-danger);
    color: var(--cc-danger);
}

.cc-run-progress-bar {
    --cc-progress-pill-min: 2.35rem;
    margin-top: 0;
    margin-bottom: 0;
    background: transparent;
    display: block;
}

.cc-run-progress {
    margin-bottom: 0.75rem;
}

.cc-run-progress-bar__track {
    position: relative;
    overflow: hidden;
    isolation: isolate;
    border-radius: 999px;
    height: 1.8rem;
    background: color-mix(in srgb, var(--cc-card-surface) 84%, var(--cc-surface-muted));
    border: 1px solid color-mix(in srgb, var(--cc-border) 54%, transparent);
    box-shadow: inset 0 1px 0 color-mix(in srgb, white 45%, transparent);
}

.cc-run-progress-bar__value {
    color: color-mix(in srgb, white 88%, var(--cc-card-surface));
    font-size: 0.98rem;
    font-weight: var(--cc-weight-bold);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    line-height: 1;
    position: relative;
    z-index: 1;
}

.cc-run-progress-bar__fill {
    position: relative;
    overflow: hidden;
    isolation: isolate;
    height: 100%;
    border-radius: inherit;
    background: var(--cc-progress-fill);
    background-clip: padding-box;
    box-shadow: inset 0 1px 0 color-mix(in srgb, white 28%, transparent);
    transition:
        width 520ms cubic-bezier(0.22, 1, 0.36, 1),
        box-shadow 220ms var(--cc-ease-out);
    will-change: width;
    display: flex;
    align-items: center;
    justify-content: center;
}

.cc-run-progress-bar__fill::before {
    content: "";
    position: absolute;
    top: -24%;
    bottom: -24%;
    left: 0;
    width: 34%;
    min-width: 3.1rem;
    border-radius: inherit;
    background: linear-gradient(
        104deg,
        transparent 0%,
        color-mix(in srgb, white 10%, transparent) 18%,
        color-mix(in srgb, white 78%, var(--cc-warning-soft)) 48%,
        color-mix(in srgb, white 18%, transparent) 74%,
        transparent 100%
    );
    opacity: 0;
    pointer-events: none;
    transform: translate3d(-170%, 0, 0) skewX(-18deg);
}

.cc-run-progress-bar__flare {
    position: absolute;
    right: 0.5rem;
    top: 50%;
    width: 0.9rem;
    height: 0.9rem;
    border-radius: 999px;
    background: radial-gradient(circle, color-mix(in srgb, white 82%, var(--cc-warning-soft)) 0%, transparent 72%);
    opacity: 0.82;
    transform: translateY(-50%);
    z-index: 1;
}

.cc-run-progress-bar__fill::after {
    content: "";
    position: absolute;
    inset: 0;
    border-radius: inherit;
    background:
        radial-gradient(
            78% 132% at 100% 50%,
            color-mix(in srgb, white 22%, var(--cc-warning-soft)) 0%,
            color-mix(in srgb, var(--cc-warning-soft) 34%, transparent) 38%,
            transparent 74%
        ),
        linear-gradient(
            90deg,
            transparent 0%,
            transparent 72%,
            color-mix(in srgb, white 14%, transparent) 88%,
            color-mix(in srgb, white 24%, transparent) 100%
        );
    opacity: 0;
    pointer-events: none;
    transform-origin: 100% 50%;
}

.cc-run-progress-bar.is-running .cc-run-progress-bar__track {
    box-shadow: none;
}

.cc-run-progress-bar.is-running .cc-run-progress-bar__fill {
    box-shadow:
        inset 0 1px 0 color-mix(in srgb, white 34%, transparent),
        inset 0 -1px 0 color-mix(in srgb, var(--cc-accent-strong) 16%, transparent);
}

.cc-run-progress-bar.is-complete .cc-run-progress-bar__fill {
    background: var(--cc-progress-fill-complete);
}

.cc-run-progress-bar.is-complete .cc-run-progress-bar__value {
    color: color-mix(in srgb, white 92%, var(--cc-card-surface));
}

.cc-run-progress-bar.is-error .cc-run-progress-bar__fill {
    background: var(--cc-progress-fill-error);
}

.cc-run-progress-bar.is-error .cc-run-progress-bar__value {
    color: color-mix(in srgb, white 92%, var(--cc-card-surface));
}

.cc-run-progress-bar.is-complete .cc-run-progress-bar__fill,
.cc-run-progress-bar.is-error .cc-run-progress-bar__fill {
    animation: none;
}

.cc-run-progress-bar.is-complete .cc-run-progress-bar__fill::after,
.cc-run-progress-bar.is-error .cc-run-progress-bar__fill::after {
    animation: none;
    opacity: 0;
}

.cc-run-progress-bar.is-error .cc-run-progress-bar__fill::before {
    animation: none;
    opacity: 0;
}

.stStatusWidget summary p {
    color: var(--cc-text);
    font-size: var(--cc-text-body);
    font-weight: var(--cc-weight-semibold);
    letter-spacing: 0.01em;
}

.stExpander {
    background: var(--cc-expander-surface);
    border: 1px solid var(--cc-control-border);
    border-radius: var(--cc-radius-sm);
    box-shadow: none;
    margin-bottom: 0;
    color: var(--cc-text);
    font-size: var(--cc-text-body);
    font-weight: var(--cc-weight-regular);
    line-height: 1.6;
    transition:
        background-color var(--cc-duration-fast) var(--cc-ease-out),
        border-color var(--cc-duration-fast) var(--cc-ease-out),
        box-shadow var(--cc-duration-fast) var(--cc-ease-out),
        transform var(--cc-duration-fast) var(--cc-ease-out);
}

[class*="st-key-star-hint-expander-"] .stExpander > details > summary,
.st-key-cc-artifacts-region .stExpander > details > summary,
.st-key-cc-profile-evidence .stExpander > details > summary,
.stExpander:has(.st-key-cc-setup-shell) > details > summary {
    align-items: center;
    display: inline-flex !important;
    justify-content: center;
    min-height: 40px;
    padding: 4px 12px;
    text-align: center;
    width: 100%;
}

[class*="st-key-star-hint-expander-"] .stExpander > details > summary > span,
.st-key-cc-artifacts-region .stExpander > details > summary > span,
.st-key-cc-profile-evidence .stExpander > details > summary > span,
.stExpander:has(.st-key-cc-setup-shell) > details > summary > span {
    align-items: center;
    display: inline-flex !important;
    gap: 0.5rem;
    justify-content: center;
    width: 100%;
}

[class*="st-key-star-hint-expander-"] .stExpander summary,
.st-key-cc-artifacts-region .stExpander summary,
.st-key-cc-profile-evidence .stExpander summary,
.stExpander:has(.st-key-cc-setup-shell) summary {
    min-height: 40px;
}

[class*="st-key-star-hint-expander-"] .stExpander [data-testid="stExpanderDetails"] {
    padding-top: var(--cc-space-xs);
}

.stExpander summary p {
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong));
    font-size: var(--cc-text-body);
    font-weight: var(--cc-weight-regular);
    letter-spacing: 0.01em;
    line-height: 1.6;
}

.stExpander > details > summary:hover {
    background: var(--cc-expander-hover-surface) !important;
    border-color: var(--cc-premium-hover-border) !important;
    box-shadow: var(--cc-premium-hover-shadow) !important;
}

.stExpander [data-testid="stExpanderDetails"] {
    padding-top: var(--cc-space-sm);
}

.stExpander [data-testid="stMarkdownContainer"] p,
.stExpander [data-testid="stMarkdownContainer"] li {
    max-width: var(--cc-measure-card);
}

@media (prefers-reduced-motion: reduce) {
    *,
    *::before,
    *::after {
        animation: none !important;
        scroll-behavior: auto !important;
        transition: none !important;
    }

    .stButton > button:hover,
    .stDownloadButton > button:hover,
    .st-key-cc-export-review-download .stDownloadButton > button:hover {
        transform: none;
    }
}

.stFileUploader [data-testid="stFileUploaderDropzone"] {
    background: var(--cc-uploader-surface);
    border: 1px dashed var(--cc-uploader-border);
    border-radius: var(--cc-radius-md);
    box-shadow: inset 0 1px 0 color-mix(in srgb, white 68%, transparent);
    padding: var(--cc-space-md);
    transition:
        background-color var(--cc-duration-fast) var(--cc-ease-out),
        border-color var(--cc-duration-fast) var(--cc-ease-out),
        box-shadow var(--cc-duration-fast) var(--cc-ease-out),
        transform var(--cc-duration-fast) var(--cc-ease-out);
}

.stFileUploader [data-testid="stFileUploaderDropzone"]:hover {
    background: var(--cc-uploader-hover-surface);
    border-color: var(--cc-uploader-hover-border);
    box-shadow: 0 10px 22px -18px color-mix(in srgb, var(--cc-warning) 34%, transparent);
    transform: translateY(-1px);
}

.st-key-role-input-stack .stTextArea [data-baseweb="textarea"] {
    background: var(--cc-uploader-surface);
}

.st-key-role-input-stack .stTextArea [data-baseweb="base-input"] {
    background: transparent;
}

.st-key-role-input-stack .stTextArea textarea {
    background: transparent;
}

.st-key-role-input-stack .stTextArea textarea:disabled {
}

.st-key-role-input-stack .stTextArea:has(textarea:disabled) {
    opacity: var(--cc-disabled-opacity);
}

.st-key-cv-upload-stack .stFileUploader:has([data-testid="stFileUploaderDropzone"][aria-disabled="true"]),
.st-key-role-input-stack .stFileUploader:has([data-testid="stFileUploaderDropzone"][aria-disabled="true"]) {
    opacity: var(--cc-disabled-opacity);
}

.st-key-role-input-stack .stFileUploader:has([data-testid="stFileUploaderDropzone"][aria-disabled="true"]) {
    opacity: var(--cc-disabled-opacity);
}

.stFileUploader [data-testid="stFileUploaderDropzone"][aria-disabled="true"] [data-testid="stBaseButton-secondary"]:hover,
.stFileUploader [data-testid="stFileUploaderDropzone"][aria-disabled="true"] [data-testid="stBaseButton-secondary"]:hover:not(:disabled),
.stFileUploader [data-testid="stBaseButton-secondary"]:disabled:hover {
    background: inherit !important;
    background-image: inherit !important;
    border-color: inherit !important;
    box-shadow: none !important;
    color: inherit !important;
    transform: none !important;
}

.st-key-cv-upload-stack,
.st-key-role-input-stack,
.st-key-tone-selector-stack,
.st-key-flow-selector-stack {
    width: 100%;
}

.st-key-cv-upload-stack > [data-testid="stElementContainer"],
.st-key-role-input-stack > [data-testid="stElementContainer"],
.st-key-tone-selector-stack > [data-testid="stElementContainer"],
.st-key-flow-selector-stack > [data-testid="stElementContainer"] {
    width: 100%;
}

.st-key-flow-selector-stack .stCaption,
.st-key-cv-upload-stack .stCaption,
.st-key-role-input-stack .stCaption,
.st-key-tone-selector-stack .stCaption {
    margin-top: 0;
}

.st-key-flow-selector-stack .stElementContainer,
.st-key-flow-selector-stack .stRadio {
    width: fit-content;
}

.st-key-profile-hero-grid [data-testid="stHorizontalBlock"] {
    align-items: start;
    gap: var(--cc-space-md);
    justify-content: space-between;
    max-width: none;
    width: 100%;
}

.st-key-profile-hero-grid [data-testid="column"] {
    align-self: start;
    flex: 0 1 auto !important;
}

.st-key-profile-hero-grid [data-testid="column"]:first-child {
    flex: 1 1 0 !important;
    max-width: none;
    min-width: 0;
}

.st-key-profile-hero-grid [data-testid="column"]:last-child {
    flex: 0 0 21.5rem !important;
    max-width: 21.5rem;
    width: 21.5rem !important;
}

.st-key-profile-contact-shell {
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    align-self: start;
    margin-left: auto;
    margin-top: -3.1rem;
    max-width: 21.5rem;
    width: 100%;
}

.st-key-flow-selector-stack label[data-testid="stWidgetLabel"] p,
.st-key-role-input-stack label[data-testid="stWidgetLabel"] p,
.st-key-tone-selector-stack label[data-testid="stWidgetLabel"] p,
.st-key-cv-upload-stack label[data-testid="stWidgetLabel"] p {
    color: var(--cc-secondary-text);
    font-size: 0.76rem;
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.14em;
    text-transform: uppercase;
}

.stFileUploader .stFileUploaderFile,
.stFileUploader [data-testid="stFileUploaderFile"] {
    align-items: center;
    background: linear-gradient(
        135deg,
        color-mix(in srgb, var(--cc-card-surface) 72%, var(--cc-warning-soft)) 0%,
        color-mix(in srgb, var(--cc-card-surface) 78%, var(--cc-secondary-soft)) 100%
    ) !important;
    border: 1px solid color-mix(in srgb, var(--cc-warning) 24%, var(--cc-border)) !important;
    border-radius: var(--cc-radius-md) !important;
    box-shadow: var(--cc-shadow-sm) !important;
    padding: var(--cc-space-sm) var(--cc-space-md) !important;
}

.stFileUploader .stFileUploaderFile svg,
.stFileUploader [data-testid="stFileUploaderFile"] svg {
    color: color-mix(in srgb, var(--cc-warning) 72%, var(--cc-accent));
}

.stFileUploader .stFileUploaderFileName {
    color: var(--cc-text);
    font-weight: var(--cc-weight-semibold);
}

.stFileUploader .stFileUploaderFile small,
.stFileUploader [data-testid="stFileUploaderFile"] small {
    color: var(--cc-secondary-text);
}

.stFileUploader [data-testid="stFileUploaderDeleteBtn"] button {
    border-radius: var(--cc-radius-pill);
    color: var(--cc-text);
    transition:
        background-color var(--cc-duration-fast) var(--cc-ease-out),
        color var(--cc-duration-fast) var(--cc-ease-out);
}

.stFileUploader [data-testid="stFileUploaderDeleteBtn"] button:hover {
    background: color-mix(in srgb, var(--cc-danger-soft) 68%, var(--cc-card-surface));
    border-color: color-mix(in srgb, var(--cc-danger) 32%, var(--cc-border));
    box-shadow: 0 10px 20px -18px color-mix(in srgb, var(--cc-danger) 32%, transparent);
    color: var(--cc-danger);
}

div[data-testid="stWidgetLabel"] p {
    color: var(--cc-text);
    font-size: var(--cc-text-meta);
    font-weight: var(--cc-weight-semibold);
    letter-spacing: 0.01em;
    line-height: 1.45;
}

.stCaption {
    color: var(--cc-muted);
    font-size: var(--cc-text-meta);
    line-height: 1.55;
}

.st-key-flow-selector-stack .stRadio {
    margin-bottom: 0;
    margin-top: var(--cc-space-xs);
}

.st-key-role-input-stack .stRadio {
    margin-bottom: 0;
    margin-top: 0;
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"],
.st-key-role-input-stack .stRadio [role="radiogroup"] {
    margin-bottom: 0;
    align-items: center;
    background: var(--cc-control-surface);
    border: 1px solid var(--cc-control-border);
    border-radius: calc(var(--cc-radius-xl) + 2px);
    display: flex;
    flex-wrap: wrap;
    gap: calc(var(--cc-space-2xs) + 0.02rem);
    padding: 0.28rem;
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] {
    display: inline-flex;
    width: fit-content;
}

.st-key-role-input-stack .stRadio [role="radiogroup"] {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label,
.st-key-role-input-stack .stRadio [role="radiogroup"] label {
    align-items: center;
    backdrop-filter: none;
    background: var(--cc-card-surface);
    border: 1px solid var(--cc-control-pill-border);
    border-radius: var(--cc-radius-pill);
    box-shadow: 0 1px 0 color-mix(in srgb, white 70%, transparent) inset;
    min-height: 2.35rem;
    padding: 0.2rem 0.82rem;
    transition:
        background-color var(--cc-duration-fast) var(--cc-ease-out),
        border-color var(--cc-duration-fast) var(--cc-ease-out),
        box-shadow var(--cc-duration-fast) var(--cc-ease-out),
        transform var(--cc-duration-fast) var(--cc-ease-out);
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label > div:last-child,
.st-key-role-input-stack .stRadio [role="radiogroup"] label > div:last-child {
    display: flex;
    justify-content: center;
    width: 100%;
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label {
    min-width: 0;
}

.st-key-role-input-stack .stRadio [role="radiogroup"] label {
    justify-content: center;
    width: 100%;
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label:hover,
.st-key-role-input-stack .stRadio [role="radiogroup"] label:hover {
    background: var(--cc-control-pill-hover-surface) !important;
    background-image: var(--cc-control-pill-hover-surface) !important;
    border-color: var(--cc-control-pill-hover-border) !important;
    box-shadow: none !important;
    transform: translateY(-1px);
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label:hover > div:last-child p,
.st-key-role-input-stack .stRadio [role="radiogroup"] label:hover > div:last-child p {
    color: color-mix(in srgb, var(--cc-text) 90%, var(--cc-accent-strong));
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label:has(input:checked),
.st-key-role-input-stack .stRadio [role="radiogroup"] label:has(input:checked) {
    background: var(--cc-control-pill-selected-surface);
    border-color: var(--cc-control-pill-selected-border);
    box-shadow: 0 10px 22px color-mix(in srgb, var(--cc-warning) 10%, transparent);
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label:has(input:checked):hover,
.st-key-role-input-stack .stRadio [role="radiogroup"] label:has(input:checked):hover {
    background: var(--cc-control-pill-selected-surface) !important;
    background-image: var(--cc-control-pill-selected-surface) !important;
    border-color: var(--cc-control-pill-selected-border) !important;
    box-shadow: 0 10px 22px color-mix(in srgb, var(--cc-warning) 10%, transparent) !important;
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label input,
.st-key-role-input-stack .stRadio [role="radiogroup"] label input {
    accent-color: color-mix(in srgb, var(--cc-warning) 24%, var(--cc-secondary));
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label:has(input:checked) > div:first-child,
.st-key-role-input-stack .stRadio [role="radiogroup"] label:has(input:checked) > div:first-child {
    background: color-mix(in srgb, white 70%, var(--cc-warning-soft)) !important;
    border-color: color-mix(in srgb, var(--cc-warning) 18%, var(--cc-secondary)) !important;
    box-shadow:
        inset 0 1px 0 color-mix(in srgb, white 76%, transparent),
        0 2px 8px color-mix(in srgb, var(--cc-warning) 7%, transparent) !important;
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label:has(input:checked) > div:first-child > div,
.st-key-role-input-stack .stRadio [role="radiogroup"] label:has(input:checked) > div:first-child > div {
    background: color-mix(in srgb, var(--cc-warning) 26%, var(--cc-secondary)) !important;
    border-color: color-mix(in srgb, var(--cc-warning) 20%, var(--cc-secondary)) !important;
    color: color-mix(in srgb, var(--cc-warning) 26%, var(--cc-secondary)) !important;
    box-shadow: inset 0 1px 0 color-mix(in srgb, white 34%, transparent) !important;
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label > div:last-child p,
.st-key-role-input-stack .stRadio [role="radiogroup"] label > div:last-child p {
    color: var(--cc-text);
    font-size: 0.98rem;
    font-weight: var(--cc-weight-semibold);
    letter-spacing: -0.01em;
    text-align: center;
}

.st-key-role-input-stack .stRadio [role="radiogroup"] label > div:last-child p {
    font-size: 0.92rem;
    text-wrap: nowrap;
    white-space: nowrap;
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label:has(input:checked) > div:last-child p,
.st-key-role-input-stack .stRadio [role="radiogroup"] label:has(input:checked) > div:last-child p {
    color: var(--cc-on-accent);
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label:has(input:checked) svg,
.st-key-role-input-stack .stRadio [role="radiogroup"] label:has(input:checked) svg {
    color: color-mix(in srgb, white 76%, var(--cc-warning-soft));
}

.st-key-flow-selector-stack .stRadio [role="radiogroup"] label:has(input:checked) svg circle,
.st-key-flow-selector-stack .stRadio [role="radiogroup"] label:has(input:checked) svg path,
.st-key-role-input-stack .stRadio [role="radiogroup"] label:has(input:checked) svg circle,
.st-key-role-input-stack .stRadio [role="radiogroup"] label:has(input:checked) svg path {
    fill: color-mix(in srgb, var(--cc-warning) 22%, var(--cc-secondary)) !important;
    stroke: color-mix(in srgb, var(--cc-warning) 22%, var(--cc-secondary)) !important;
}

.stVerticalBlock.st-key-role-input-stack {
    gap: 0;
}

.st-key-role-input-stack .stElementContainer,
.st-key-role-input-stack .stRadio,
.st-key-tone-selector-stack,
.st-key-tone-selector-popover {
    width: 100%;
}

.st-key-role-input-stack .stRadio label[data-testid="stWidgetLabel"] {
    justify-content: space-between;
    width: 100%;
}

.st-key-role-input-stack .stRadio label[data-testid="stWidgetLabel"] > span:last-child {
    display: flex;
    flex: 1 1 auto;
    justify-content: flex-end;
}

.st-key-role-input-stack .stRadio {
    margin-bottom: 0;
}

.st-key-role-input-stack .stTextArea,
.st-key-role-input-stack .stFileUploader,
.st-key-role-input-stack .stCaption,
.st-key-tone-selector-stack .stCaption {
    margin-top: 0;
}

.st-key-role-input-stack .stTextArea {
    margin-top: var(--cc-space-xs);
}

.st-key-cv-upload-stack .stFileUploader,
.st-key-role-input-stack .stFileUploader {
    margin-top: 0;
}

.st-key-cv-upload-stack [data-testid="stCaptionContainer"],
.st-key-role-input-stack [data-testid="stCaptionContainer"],
.st-key-tone-selector-stack [data-testid="stCaptionContainer"],
.st-key-flow-selector-stack [data-testid="stCaptionContainer"] {
    margin-top: 0.2rem !important;
}

.st-key-cv-upload-stack [data-testid="stCaptionContainer"] p,
.st-key-role-input-stack [data-testid="stCaptionContainer"] p,
.st-key-tone-selector-stack [data-testid="stCaptionContainer"] p,
.st-key-flow-selector-stack [data-testid="stCaptionContainer"] p {
    margin: 0;
    max-width: none;
    text-align: center;
}

.st-key-role-input-stack [data-testid="stCaptionContainer"] p,
.st-key-tone-selector-stack [data-testid="stCaptionContainer"] p,
.st-key-flow-selector-stack [data-testid="stCaptionContainer"] p {
    color: color-mix(in srgb, var(--cc-text) 64%, var(--cc-accent-strong));
    font-size: 0.95rem;
    font-weight: 400;
    letter-spacing: 0;
    line-height: 1.5;
    text-wrap: balance;
}

.st-key-tone-selector-stack [data-testid="stCaptionContainer"] p {
    color: color-mix(in srgb, var(--cc-accent-strong) 72%, var(--cc-text));
    font-size: 0.96rem;
    font-weight: 600;
    text-align: center;
}

.st-key-tone-selector-stack [data-testid="stPopover"]:has([aria-expanded="true"]) + [data-testid="stElementContainer"] [data-testid="stCaptionContainer"] {
    margin-top: 16.5rem !important;
}

.st-key-flow-selector-stack [data-testid="stCaptionContainer"] p {
    color: color-mix(in srgb, var(--cc-text) 88%, var(--cc-accent-strong));
    font-size: 1.04rem;
    font-weight: 600;
    letter-spacing: -0.015em;
    line-height: 1.4;
}

.st-key-role-input-stack .stElementContainer.st-key-job-description-upload {
    margin-top: 0 !important;
}

.st-key-job-description-paste-panel {
    gap: 0;
}

.st-key-job-description-paste-form [data-testid="stForm"] {
    border: 0;
    padding: 0;
}

.st-key-job-description-apply-button,
.st-key-job-description-apply-button > div,
.st-key-job-description-apply-button button {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    min-height: 0 !important;
    opacity: 0 !important;
    overflow: hidden !important;
    padding: 0 !important;
    pointer-events: none !important;
}

.st-key-job-description-paste-panel [data-testid="InputInstructions"] {
    display: none;
}

.st-key-role-input-stack [data-testid="stMarkdownContainer"]:has(.cc-role-input-feedback) {
    margin: 0.42rem 0 !important;
}

.st-key-role-input-stack .cc-role-input-feedback {
    margin: 0;
}

.st-key-role-input-stack .cc-role-input-feedback__message {
    align-items: center;
    background: transparent;
    border: 0;
    border-radius: 0;
    box-shadow: none;
    display: none;
    font-size: 0.9rem;
    font-weight: 500;
    line-height: 1.4;
    margin: 0;
    max-width: none;
    min-width: 0;
    padding: 0;
    text-align: center;
}

.st-key-role-input-stack .cc-role-input-feedback__message--visible {
    display: flex;
}

.st-key-role-input-stack .cc-role-input-feedback__message::before {
    border-radius: 999px;
    content: "";
    display: inline-block;
    height: 0.48rem;
    margin-right: 0.58rem;
    transform: translateY(-0.02rem);
    vertical-align: middle;
    width: 0.48rem;
}

.st-key-role-input-stack .cc-role-input-feedback__message[hidden] {
    display: none !important;
}

.st-key-role-input-stack .cc-role-input-feedback__message--hint {
    align-items: center;
    color: color-mix(in srgb, var(--cc-muted) 72%, var(--cc-secondary-text));
    font-size: 0.86rem;
    font-weight: 400;
    gap: 0.58rem;
    justify-content: center;
    overflow: hidden;
    padding: 0;
    text-align: center;
    white-space: nowrap;
}

.st-key-role-input-stack .cc-role-input-feedback__message--hint::before {
    content: none;
}

.st-key-role-input-stack .cc-role-input-feedback__hint-badge,
.st-key-role-input-stack .cc-role-input-feedback__hint-text {
    position: relative;
    z-index: 1;
}

.st-key-role-input-stack .cc-role-input-feedback__hint-badge {
    align-items: center;
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 76%, var(--cc-shell-surface-secondary)) 0%,
        color-mix(in srgb, var(--cc-shell-surface-secondary) 88%, var(--cc-card-surface)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 20%, var(--cc-border));
    border-radius: 999px;
    box-shadow: inset 0 1px 0 color-mix(in srgb, white 70%, transparent);
    display: inline-flex;
    flex: 0 0 auto;
    gap: 0.24rem;
    padding: 0.12rem 0.28rem;
}

.st-key-role-input-stack .cc-role-input-feedback__hint-key {
    background: color-mix(in srgb, white 76%, var(--cc-card-surface));
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 18%, var(--cc-border));
    border-radius: 0.38rem;
    box-shadow: inset 0 -1px 0 color-mix(in srgb, var(--cc-secondary-soft) 42%, transparent);
    color: color-mix(in srgb, var(--cc-accent-strong) 72%, var(--cc-text));
    display: inline-flex;
    font-size: 0.67rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    line-height: 1;
    padding: 0.18rem 0.3rem 0.16rem;
    text-transform: uppercase;
}

.st-key-role-input-stack .cc-role-input-feedback__hint-plus {
    color: color-mix(in srgb, var(--cc-secondary) 60%, var(--cc-accent-strong));
    font-size: 0.72rem;
    font-weight: 700;
    line-height: 1;
}

.st-key-role-input-stack .cc-role-input-feedback__hint-text {
    color: color-mix(in srgb, var(--cc-muted) 76%, var(--cc-secondary-text));
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.st-key-role-input-stack .cc-role-input-feedback__message--success {
    align-items: center;
    color: color-mix(in srgb, var(--cc-success) 82%, var(--cc-accent-strong));
    font-size: 0.86rem;
    font-weight: 500;
    gap: 0.62rem;
    justify-content: center;
    overflow: hidden;
    padding: 0;
    position: relative;
    text-align: center;
    white-space: nowrap;
}

.st-key-role-input-stack .cc-role-input-feedback__message--success::before {
    content: none;
}

.st-key-role-input-stack .cc-role-input-feedback__message--success::after {
    content: none;
}

.st-key-role-input-stack .cc-role-input-feedback__success-badge,
.st-key-role-input-stack .cc-role-input-feedback__content {
    position: relative;
    z-index: 1;
}

.st-key-role-input-stack .cc-role-input-feedback__success-badge {
    align-items: center;
    background: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-shell-surface-success) 92%, white) 0%,
        color-mix(in srgb, var(--cc-success-soft) 76%, var(--cc-card-surface)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-success) 28%, var(--cc-border));
    border-radius: 999px;
    box-shadow: inset 0 1px 0 color-mix(in srgb, white 72%, transparent);
    display: inline-flex;
    flex: 0 0 auto;
    height: 1.5rem;
    justify-content: center;
    transform-origin: center center;
    width: 1.5rem;
}

.st-key-role-input-stack .cc-role-input-feedback__success-badge svg {
    display: block;
    height: 0.84rem;
    overflow: visible;
    width: 0.84rem;
}

.st-key-role-input-stack .cc-role-input-feedback__success-badge path {
    fill: none;
    stroke: color-mix(in srgb, var(--cc-success) 82%, var(--cc-accent-strong));
    stroke-linecap: round;
    stroke-linejoin: round;
    stroke-width: 1.9;
}

.st-key-role-input-stack .cc-role-input-feedback__content {
    align-items: baseline;
    display: inline-flex;
    flex: 0 1 auto;
    gap: 0.52rem;
    justify-content: center;
    min-width: 0;
    overflow: hidden;
}

.st-key-role-input-stack .cc-role-input-feedback__eyebrow {
    color: color-mix(in srgb, var(--cc-success) 78%, var(--cc-accent-strong));
    flex: 0 0 auto;
    font-size: 0.69rem;
    font-weight: 700;
    letter-spacing: 0.18em;
    line-height: 1;
    text-transform: uppercase;
}

.st-key-role-input-stack .cc-role-input-feedback__text {
    color: color-mix(in srgb, var(--cc-success) 84%, var(--cc-accent-strong));
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

.st-key-role-input-stack .cc-role-input-feedback__message--error {
    color: color-mix(in srgb, var(--cc-danger) 82%, var(--cc-accent-strong));
    font-size: 0.86rem;
    font-weight: 500;
    justify-content: center;
    padding: 0;
    text-align: center;
}

.st-key-role-input-stack .cc-role-input-feedback__message--error::before {
    background: color-mix(in srgb, var(--cc-danger) 88%, var(--cc-warning));
}

.st-key-role-input-stack .cc-role-input-feedback__count {
    color: color-mix(in srgb, var(--cc-muted) 72%, var(--cc-secondary-text));
    font-size: 0.76rem;
    font-weight: 400;
    letter-spacing: 0.01em;
    line-height: 1.35;
    margin: 0.12rem 0 0;
    text-align: end;
}

.st-key-role-input-stack .cc-role-input-feedback__count[data-at-limit="true"] {
    color: color-mix(in srgb, var(--cc-warning) 76%, var(--cc-accent-strong));
}

.st-key-tone-selector-stack button[data-testid="stPopoverButton"],
.st-key-tone-selector-popover button[data-testid="stPopoverButton"] {
    width: 100%;
}

.st-key-tone-selector-stack button[data-testid="stPopoverButton"],
.st-key-tone-selector-popover button[data-testid="stPopoverButton"] {
    align-items: center;
    background: var(--cc-uploader-surface) !important;
    background-image: var(--cc-uploader-surface) !important;
    border: 1px solid color-mix(in srgb, var(--cc-accent-strong) 16%, var(--cc-control-border));
    border-radius: var(--cc-radius-md);
    color: var(--cc-text);
    font-size: 0.98rem;
    font-weight: var(--cc-weight-semibold);
    justify-content: center;
    line-height: 1.35;
    min-height: 2.9rem;
    padding: 0.55rem 0.9rem;
    box-shadow: 0 14px 28px -24px color-mix(in srgb, var(--cc-accent-strong) 24%, transparent);
    text-align: center;
    width: 100%;
}

.st-key-tone-selector-stack button[data-testid="stPopoverButton"]:hover,
.st-key-tone-selector-popover button[data-testid="stPopoverButton"]:hover {
    background: var(--cc-premium-hover-surface) !important;
    background-image: var(--cc-premium-hover-surface) !important;
    border-color: var(--cc-premium-hover-border) !important;
    box-shadow: var(--cc-premium-hover-shadow) !important;
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong)) !important;
}

.stFileUploader [data-testid="stBaseButton-secondary"]:hover,
.stFileUploader [data-testid="stBaseButton-secondary"]:hover:not(:disabled) {
    background: var(--cc-control-hover-surface) !important;
    background-image: var(--cc-control-hover-surface) !important;
    border-color: var(--cc-control-hover-border) !important;
    box-shadow: var(--cc-control-hover-shadow) !important;
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong)) !important;
}

[data-testid="stPopoverBody"]:has(.st-key-tone-selector) {
    margin-top: 0.95rem;
}

[data-testid="stPopoverBody"]:has(.st-key-tone-selector) > div {
    margin: 0;
}

[data-testid="stPopoverBody"]:has(.st-key-tone-selector) [data-testid="stVerticalBlock"] {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 72%, var(--cc-secondary-soft)) 0%,
        color-mix(in srgb, var(--cc-card-surface) 68%, var(--cc-secondary-soft)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-accent-strong) 22%, var(--cc-border));
    border-radius: calc(var(--cc-radius-md) + 0.25rem);
    box-shadow:
        0 28px 54px -28px color-mix(in srgb, var(--cc-accent-strong) 28%, transparent),
        0 12px 20px -16px color-mix(in srgb, black 14%, transparent);
    padding: 1.15rem 1.1rem;
}

[data-testid="stPopoverBody"]:has(.st-key-tone-selector) [data-testid="stButtonGroup"] {
    display: flex;
    flex-direction: column;
    flex-wrap: nowrap;
    align-items: center;
    gap: var(--cc-space-xs);
    width: 100%;
}

[data-testid="stPopoverBody"]:has(.st-key-tone-selector) [data-testid="stButtonGroup"] > div {
    align-items: center;
    display: flex;
    flex-direction: column;
    flex-wrap: nowrap;
    gap: calc(var(--cc-space-xs) + 0.12rem);
    width: 100%;
}

[data-testid="stPopoverBody"]:has(.st-key-tone-selector) [data-testid="stButtonGroup"] button {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 92%, var(--cc-secondary-soft)) 0%,
        color-mix(in srgb, white 78%, var(--cc-card-surface)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-accent-strong) 38%, var(--cc-control-border));
    border-radius: var(--cc-radius-pill);
    box-shadow:
        inset 0 1px 0 color-mix(in srgb, white 96%, transparent),
        0 14px 24px -18px color-mix(in srgb, var(--cc-accent-strong) 22%, transparent);
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong));
    flex: 0 0 auto;
    justify-content: center;
    min-height: 2.3rem;
    padding-inline: 1rem;
    width: auto;
}

[data-testid="stPopoverBody"]:has(.st-key-tone-selector) [data-testid="stButtonGroup"] button:not([aria-pressed="true"]):not([data-testid="stBaseButton-pillsActive"]):hover {
    background: var(--cc-premium-hover-surface) !important;
    border-color: var(--cc-premium-hover-border) !important;
    box-shadow: var(--cc-premium-hover-shadow) !important;
    color: color-mix(in srgb, var(--cc-text) 94%, var(--cc-accent-strong)) !important;
    transform: translateY(-1px);
}

[data-baseweb="menu-item"]:hover {
    background: var(--cc-premium-hover-surface) !important;
    border-color: var(--cc-premium-hover-border) !important;
    box-shadow: var(--cc-premium-hover-shadow) !important;
    color: color-mix(in srgb, var(--cc-text) 94%, var(--cc-accent-strong)) !important;
}

[data-testid="stPopoverBody"]:has(.st-key-tone-selector) [data-testid="stButtonGroup"] button[aria-pressed="true"],
[data-testid="stPopoverBody"]:has(.st-key-tone-selector) [data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"] {
    background: linear-gradient(
        135deg,
        color-mix(in srgb, var(--cc-warning) 36%, var(--cc-accent-strong)) 0%,
        color-mix(in srgb, var(--cc-warning) 18%, var(--cc-secondary)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-warning) 26%, var(--cc-accent-strong));
    box-shadow: 0 10px 22px color-mix(in srgb, var(--cc-warning) 10%, transparent);
    color: var(--cc-on-accent);
    font-weight: 700;
}

[data-testid="stPopoverBody"]:has(.st-key-tone-selector) [data-testid="stButtonGroup"] button[aria-pressed="true"] svg,
[data-testid="stPopoverBody"]:has(.st-key-tone-selector) [data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"] svg,
[data-testid="stPopoverBody"]:has(.st-key-tone-selector) [data-testid="stButtonGroup"] button[aria-pressed="true"] path,
[data-testid="stPopoverBody"]:has(.st-key-tone-selector) [data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"] path {
    color: color-mix(in srgb, white 76%, var(--cc-warning-soft)) !important;
    fill: color-mix(in srgb, white 76%, var(--cc-warning-soft)) !important;
    stroke: color-mix(in srgb, white 76%, var(--cc-warning-soft)) !important;
}

[data-testid="stPopoverBody"]:has(.st-key-tone-selector) [data-testid="stButtonGroup"] button[aria-pressed="true"]:hover,
[data-testid="stPopoverBody"]:has(.st-key-tone-selector) [data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"]:hover {
    background: linear-gradient(
        135deg,
        color-mix(in srgb, var(--cc-warning) 36%, var(--cc-accent-strong)) 0%,
        color-mix(in srgb, var(--cc-warning) 18%, var(--cc-secondary)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-warning) 26%, var(--cc-accent-strong));
    box-shadow: 0 10px 22px color-mix(in srgb, var(--cc-warning) 10%, transparent);
    transform: translateY(-1px);
}

/* Chip and tag styles */
.cc-chip-row {
    display: flex;
    flex-wrap: wrap;
    gap: var(--cc-space-xs);
    margin: 0;
}

.cc-chip {
    background: color-mix(in srgb, var(--cc-shell-surface-accent) 72%, var(--cc-card-surface));
    border: 1px solid var(--cc-line-accent);
    border-radius: var(--cc-radius-pill);
    color: var(--cc-accent-strong);
    display: inline-flex;
    font-size: var(--cc-text-meta);
    font-weight: var(--cc-weight-semibold);
    line-height: 1.2;
    padding: 0.42rem 0.74rem;
}

.cc-chip:nth-child(1) {
    background: color-mix(in srgb, var(--cc-shell-surface-secondary) 78%, var(--cc-card-surface));
    border-color: var(--cc-line-secondary);
    color: var(--cc-secondary-text);
}

.cc-chip:nth-child(2) {
    background: color-mix(in srgb, var(--cc-shell-surface-info) 78%, var(--cc-card-surface));
    border-color: var(--cc-line-info);
    color: var(--cc-info-text);
}

.cc-tag-row {
    display: flex;
    flex-wrap: wrap;
    gap: var(--cc-space-xs);
    margin: 0 0 var(--cc-space-lg);
}

.cc-tag-row--center {
    justify-content: center;
}

.cc-tag-row--center .cc-tag {
    max-width: none;
    text-align: center;
}

.cc-tag {
    background: color-mix(in srgb, var(--cc-shell-surface-accent) 38%, var(--cc-card-surface));
    border: 1px solid color-mix(in srgb, var(--cc-line-soft) 82%, var(--cc-border));
    border-radius: var(--cc-radius-pill);
    color: var(--cc-text);
    align-items: center;
    display: inline-flex;
    font-size: var(--cc-text-meta);
    font-weight: var(--cc-weight-medium);
    line-height: 1.35;
    max-width: min(100%, var(--cc-measure-card));
    padding: 0.52rem 0.92rem;
    white-space: normal;
    box-shadow: inset 0 1px 0 color-mix(in srgb, white 74%, transparent);
}

.cc-tag--good {
    background: linear-gradient(
        135deg,
        color-mix(in srgb, var(--cc-success-soft) 72%, white) 0%,
        color-mix(in srgb, var(--cc-success-soft) 88%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-success) 34%, var(--cc-border));
    color: color-mix(in srgb, var(--cc-success) 92%, var(--cc-accent-strong));
}

.cc-tag--marginal {
    background: linear-gradient(
        135deg,
        color-mix(in srgb, var(--cc-warning-soft) 76%, white) 0%,
        color-mix(in srgb, var(--cc-warning-soft) 88%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-warning) 34%, var(--cc-border));
    color: color-mix(in srgb, var(--cc-warning) 94%, var(--cc-accent-strong));
}

.cc-tag--muted {
    background: linear-gradient(
        135deg,
        color-mix(in srgb, var(--cc-shell-surface-secondary) 76%, white) 0%,
        color-mix(in srgb, var(--cc-secondary-soft) 70%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-secondary) 22%, var(--cc-border));
    color: color-mix(in srgb, var(--cc-secondary-text) 96%, var(--cc-muted));
}

/* Detail list styles */
.cc-detail-list {
    display: grid;
    gap: var(--cc-space-sm);
    margin: 0;
}

.cc-detail-list__item {
    color: var(--cc-text);
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
    margin: 0;
    max-width: none;
}

/* Inline note styles */
.cc-inline-note {
    background: linear-gradient(
        135deg,
        color-mix(in srgb, var(--cc-shell-surface-info) 78%, white) 0%,
        color-mix(in srgb, var(--cc-shell-surface-info) 92%, var(--cc-card-surface)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-line-info) 82%, var(--cc-border));
    border-radius: var(--cc-radius-md);
    color: var(--cc-info-text);
    box-shadow: inset 0 1px 0 color-mix(in srgb, white 72%, transparent);
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
    margin-top: 0;
    margin-bottom: var(--cc-space-sm);
    max-width: none;
    padding: var(--cc-space-sm) var(--cc-space-md);
    text-align: center;
}

.cc-guidance .cc-inline-note,
.cc-guidance__list,
.cc-guidance__tags,
.cc-guidance__list li {
    text-align: start;
}

.cc-guidance--center .cc-guidance__tags,
.cc-guidance--center .cc-tag {
    text-align: center;
}

.cc-inline-note--good {
    background: linear-gradient(
        135deg,
        color-mix(in srgb, var(--cc-success-soft) 76%, white) 0%,
        color-mix(in srgb, var(--cc-success-soft) 90%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-success) 34%, var(--cc-border));
    color: color-mix(in srgb, var(--cc-success) 92%, var(--cc-accent-strong));
}

.cc-inline-note--marginal {
    background: linear-gradient(
        135deg,
        color-mix(in srgb, var(--cc-warning-soft) 78%, white) 0%,
        color-mix(in srgb, var(--cc-warning-soft) 90%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-warning) 36%, var(--cc-border));
    color: color-mix(in srgb, var(--cc-warning) 92%, var(--cc-accent-strong));
}

.cc-inline-note--critical {
    background: linear-gradient(
        135deg,
        color-mix(in srgb, var(--cc-danger-soft) 60%, white) 0%,
        color-mix(in srgb, var(--cc-danger-soft) 82%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-danger) 44%, var(--cc-warning));
    color: color-mix(in srgb, var(--cc-danger) 94%, var(--cc-accent-strong));
    box-shadow: 0 10px 24px -22px color-mix(in srgb, var(--cc-danger) 58%, transparent);
}

/* Finding card styles */
.cc-finding-stack {
    display: grid;
    gap: var(--cc-space-xs);
    grid-template-columns: minmax(0, 1fr);
    margin: 0 auto var(--cc-space-lg);
    max-width: min(100%, 70rem);
}

.cc-finding-dossier {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 84%, var(--cc-shell-surface-secondary)) 0%,
        color-mix(in srgb, var(--cc-card-surface) 88%, var(--cc-shell-surface-secondary)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 18%, var(--cc-result-card-border));
    border-radius: var(--cc-radius-xl);
    box-shadow: var(--cc-result-card-shadow);
    display: grid;
    gap: var(--cc-space-sm);
    grid-template-areas:
        "verdict rewrite"
        "evidence evidence";
    grid-template-columns: minmax(13rem, 0.82fr) minmax(18rem, 1.18fr);
    align-items: start;
    align-content: start;
    overflow: hidden;
    padding: var(--cc-space-sm);
    position: relative;
    width: 100%;
}

.cc-finding-dossier::before {
    content: "";
    inset: 0 0 auto;
    height: 0.26rem;
    position: absolute;
}

.cc-finding-dossier--good {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 84%, var(--cc-success-soft)) 0%,
        color-mix(in srgb, var(--cc-card-surface) 90%, var(--cc-shell-surface-success)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-success) 22%, var(--cc-result-card-border));
}

.cc-finding-dossier--good::before {
    background: linear-gradient(
        90deg,
        color-mix(in srgb, var(--cc-success) 84%, var(--cc-accent)) 0%,
        color-mix(in srgb, var(--cc-success) 62%, var(--cc-info)) 100%
    );
}

.cc-finding-dossier--warn {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 86%, var(--cc-danger-soft)) 0%,
        color-mix(in srgb, var(--cc-card-surface) 86%, var(--cc-danger-soft)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-danger) 22%, var(--cc-result-card-border));
}

.cc-finding-dossier--warn::before {
    background: linear-gradient(
        90deg,
        color-mix(in srgb, var(--cc-danger) 78%, var(--cc-warning)) 0%,
        color-mix(in srgb, var(--cc-danger) 88%, var(--cc-accent-strong)) 100%
    );
}

.cc-finding-dossier__pane {
    background: color-mix(in srgb, white 78%, var(--cc-shell-surface-secondary));
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 18%, var(--cc-border));
    border-radius: var(--cc-radius-lg);
    display: grid;
    gap: var(--cc-space-xs);
    align-content: start;
    min-width: 0;
    padding: var(--cc-space-xs) var(--cc-space-sm);
}

.cc-finding-dossier__pane--verdict {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 82%, var(--cc-shell-surface-accent)) 0%,
        color-mix(in srgb, var(--cc-shell-surface-accent) 78%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-secondary) 20%, var(--cc-border-strong));
    grid-area: verdict;
}

.cc-finding-dossier--good .cc-finding-dossier__pane--verdict {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 80%, var(--cc-success-soft)) 0%,
        color-mix(in srgb, var(--cc-success-soft) 78%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-success) 20%, var(--cc-border-strong));
}

.cc-finding-dossier--warn .cc-finding-dossier__pane--verdict {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 80%, var(--cc-danger-soft)) 0%,
        color-mix(in srgb, var(--cc-danger-soft) 76%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-danger) 20%, var(--cc-border-strong));
}

.cc-finding-dossier__pane--rewrite {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 82%, var(--cc-guidance-surface-rewrite-item)) 0%,
        color-mix(in srgb, var(--cc-guidance-surface-rewrite-item) 88%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-secondary) 18%, var(--cc-border-strong));
    grid-area: rewrite;
}

.cc-finding-dossier__pane--evidence {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 78%, var(--cc-shell-surface-secondary)) 0%,
        color-mix(in srgb, var(--cc-shell-surface-secondary) 88%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-secondary) 14%, var(--cc-border));
    grid-area: evidence;
    grid-column: 1 / -1;
}

.cc-finding-dossier__label,
.cc-finding-dossier__section-label,
.cc-finding-dossier__evidence-label {
    font-size: 0.78rem;
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.13em;
    line-height: 1.2;
    text-transform: uppercase;
}

.cc-finding-dossier__label {
    color: color-mix(in srgb, var(--cc-accent-strong) 86%, var(--cc-secondary-text));
}

.cc-finding-dossier--good .cc-finding-dossier__label {
    color: color-mix(in srgb, var(--cc-success) 78%, var(--cc-secondary-text));
}

.cc-finding-dossier--warn .cc-finding-dossier__label {
    color: color-mix(in srgb, var(--cc-danger) 78%, var(--cc-secondary-text));
}

.cc-finding-dossier__section-label {
    color: color-mix(in srgb, var(--cc-accent-strong) 82%, var(--cc-secondary-text));
}

.cc-finding-dossier--warn .cc-finding-dossier__section-label {
    color: color-mix(in srgb, var(--cc-danger) 70%, var(--cc-secondary-text));
}

.cc-finding-dossier__quote,
.cc-finding-dossier__reason,
.cc-finding-dossier__rewrite,
.cc-finding-dossier__evidence-reason,
.cc-finding-dossier__evidence-quote,
.cc-finding-dossier__evidence-empty {
    margin: 0;
    max-width: none;
}

.cc-finding-dossier__quote {
    color: color-mix(in srgb, var(--cc-text) 96%, var(--cc-accent-strong));
    font-size: 1.02rem;
    font-weight: var(--cc-weight-semibold);
    line-height: 1.44;
}

.cc-finding-dossier__reason {
    color: color-mix(in srgb, var(--cc-muted) 90%, var(--cc-secondary-text));
    font-size: 0.93rem;
    line-height: 1.48;
}

.cc-finding-dossier__actions {
    color: color-mix(in srgb, var(--cc-secondary-text) 90%, var(--cc-accent-strong));
    font-size: 0.86rem;
    line-height: 1.45;
    margin: 0;
}

.cc-finding-dossier__actions a {
    color: color-mix(in srgb, var(--cc-accent-strong) 84%, var(--cc-secondary));
    text-decoration-thickness: 0.08em;
    text-underline-offset: 0.14em;
}

.cc-finding-dossier__rewrite {
    color: color-mix(in srgb, var(--cc-text) 95%, var(--cc-accent-strong));
    font-size: 0.97rem;
    line-height: 1.48;
}

.cc-finding-dossier__evidence-list {
    display: grid;
    gap: var(--cc-space-2xs);
    grid-template-columns: repeat(auto-fit, minmax(13rem, 1fr));
}

.cc-finding-dossier__evidence-item {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 86%, var(--cc-shell-surface-accent)) 0%,
        color-mix(in srgb, var(--cc-shell-surface-accent) 82%, var(--cc-card-surface)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 14%, var(--cc-border));
    border-radius: var(--cc-radius-md);
    display: grid;
    gap: var(--cc-space-2xs);
    padding: 0.55rem 0.65rem;
}

.cc-finding-dossier__evidence-label {
    color: color-mix(in srgb, var(--cc-secondary-text) 90%, var(--cc-accent-strong));
}

.cc-finding-dossier__evidence-reason {
    color: color-mix(in srgb, var(--cc-muted) 88%, var(--cc-secondary-text));
    font-size: 0.84rem;
    line-height: 1.42;
}

.cc-finding-dossier__evidence-quote {
    color: color-mix(in srgb, var(--cc-text) 96%, var(--cc-accent-strong));
    font-size: 0.9rem;
    line-height: 1.42;
}

.cc-finding-dossier__evidence-empty {
    color: var(--cc-muted);
    font-size: 0.88rem;
    line-height: 1.42;
}

.cc-finding-card {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-card-surface) 94%, white) 0%,
        color-mix(in srgb, var(--cc-card-surface) 84%, var(--cc-shell-surface-secondary)) 100%
    );
    border: 1px solid var(--cc-result-card-border);
    border-radius: var(--cc-radius-xl);
    box-shadow: var(--cc-result-card-shadow);
    display: grid;
    gap: var(--cc-space-sm);
    overflow: hidden;
    padding: var(--cc-result-card-padding);
    position: relative;
    width: 100%;
}

.cc-finding-card::before {
    background: linear-gradient(
        90deg,
        color-mix(in srgb, var(--cc-secondary) 80%, var(--cc-accent)) 0%,
        color-mix(in srgb, var(--cc-accent) 64%, var(--cc-info)) 100%
    );
    content: "";
    height: 0.24rem;
    inset: 0 0 auto;
    position: absolute;
}

.cc-finding-card--good {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 82%, var(--cc-success-soft)) 0%,
        color-mix(in srgb, var(--cc-card-surface) 76%, var(--cc-shell-surface-success)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-success) 30%, var(--cc-result-card-border));
    box-shadow: 0 1.05rem 2.4rem color-mix(in srgb, var(--cc-success) 10%, transparent);
}

.cc-finding-card--good::before {
    background: linear-gradient(
        90deg,
        color-mix(in srgb, var(--cc-success) 86%, var(--cc-accent)) 0%,
        color-mix(in srgb, var(--cc-info) 42%, var(--cc-success)) 100%
    );
}

.cc-finding-card--warn {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 84%, var(--cc-danger-soft)) 0%,
        color-mix(in srgb, var(--cc-card-surface) 72%, var(--cc-danger-soft)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-danger) 30%, var(--cc-result-card-border));
    box-shadow: 0 1.1rem 2.5rem color-mix(in srgb, var(--cc-danger) 12%, transparent);
}

.cc-finding-card--warn::before {
    background: linear-gradient(
        90deg,
        color-mix(in srgb, var(--cc-danger) 72%, var(--cc-warning)) 0%,
        color-mix(in srgb, var(--cc-danger) 88%, var(--cc-accent-strong)) 100%
    );
}

.cc-finding-card--good .cc-finding-card__label {
    color: color-mix(in srgb, var(--cc-success) 74%, var(--cc-secondary-text));
}

.cc-finding-card--warn .cc-finding-card__label {
    color: color-mix(in srgb, var(--cc-danger) 78%, var(--cc-secondary-text));
}

.cc-finding-card--warn .cc-finding-card__quote {
    color: color-mix(in srgb, var(--cc-text) 86%, var(--cc-danger));
}

.cc-finding-card--warn .cc-finding-card__reason {
    color: color-mix(in srgb, var(--cc-danger) 64%, var(--cc-secondary-text));
}

.cc-finding-card--safer {
    display: flex;
    flex-direction: column;
    justify-content: center;
    min-height: 100%;
    padding-top: calc(var(--cc-result-card-padding) + 1.9rem);
}

.cc-finding-card--safer .cc-finding-card__label {
    left: var(--cc-result-card-padding);
    margin-bottom: 0;
    position: absolute;
    top: var(--cc-result-card-padding);
}

.cc-finding-card--safer .cc-finding-card__quote {
    align-self: stretch;
    margin: 0;
    text-align: justify;
}

.cc-finding-card__label {
    color: color-mix(in srgb, var(--cc-secondary-text) 92%, var(--cc-accent-strong));
    display: inline-flex;
    font-size: 0.78rem;
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.14em;
    margin-bottom: var(--cc-space-xs);
    padding: 0;
    text-transform: uppercase;
}

.cc-finding-card__quote,
.cc-finding-card__reason {
    color: var(--cc-text);
    font-size: 1.02rem;
    line-height: var(--cc-leading-body);
    margin: 0;
    max-width: none;
    text-align: justify;
}

.cc-finding-card__quote {
    color: color-mix(in srgb, var(--cc-text) 96%, var(--cc-accent-strong));
    font-weight: var(--cc-weight-semibold);
}

.cc-finding-card__reason {
    color: color-mix(in srgb, var(--cc-muted) 88%, var(--cc-secondary-text));
    font-size: 0.97rem;
}

/* Subtle text style */
.cc-subtle {
    color: var(--cc-muted);
    font-size: var(--cc-text-meta);
    line-height: 1.6;
    margin: 0;
    max-width: none;
}

/* Rich copy styles */
.cc-rich-copy {
    display: grid;
    gap: 0 !important;
}

.cc-rich-copy__paragraph {
    color: var(--cc-text);
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
    margin-bottom: var(--cc-space-sm);
    max-width: none;
    text-align: justify;
}

.cc-rich-copy__paragraph--lead {
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong));
    font-size: var(--cc-text-body-lg);
    font-weight: var(--cc-weight-regular);
    line-height: var(--cc-leading-body);
    margin-bottom: var(--cc-space-sm);
    text-wrap: pretty;
    hyphens: auto;
}

.cc-rich-copy__lead {
    color: var(--cc-text);
    font-weight: var(--cc-weight-semibold);
    text-decoration-color: color-mix(in srgb, var(--cc-accent) 28%, transparent);
    text-decoration-line: underline;
    text-decoration-skip-ink: auto;
    text-decoration-thickness: 0.09em;
    text-underline-offset: 0.14em;
}

.cc-list--muted li {
    color: var(--cc-muted);
}

.cc-rich-copy--muted .cc-rich-copy__paragraph {
    color: var(--cc-muted);
    text-align: start;
}

/* Brief divider */
.cc-brief-divider {
    border: none;
    border-top: 2px solid var(--cc-line-soft);
    margin: var(--cc-space-xl) 0 var(--cc-space-lg);
    position: relative;
}

.cc-brief-divider::before {
    content: "";
    position: absolute;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
    width: 12px;
    height: 12px;
    background: var(--cc-border-strong);
    border-radius: 50%;
}

/* Overview styles */
.cc-overview__eyebrow {
    color: var(--cc-secondary-text);
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: var(--cc-tracking-label);
    text-transform: uppercase;
}

.cc-overview__title {
    color: var(--cc-text);
    font-family: var(--cc-display-font);
    font-size: var(--cc-text-heading);
    letter-spacing: var(--cc-tracking-heading);
    line-height: var(--cc-leading-tight);
    margin: 0 !important;
}

.cc-overview__body {
    color: var(--cc-muted);
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
    margin: 0;
    max-width: none;
}
"""
