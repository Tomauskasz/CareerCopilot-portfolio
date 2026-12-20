"""Editorial layout CSS for CareerCopilot UI (setup, results, sidebar)."""

from ai_cv_assistant.ui.styles.base import SELECTORS

EDITORIAL_CSS = (
    f""".
{SELECTORS["setup_shell"]},
{SELECTORS["overview_shell"]} {{
    display: grid;
    gap: var(--cc-shell-gap);
    grid-template-columns: minmax(0, 1fr);
    width: 100%;
}}

{SELECTORS["setup_shell"]} {{
    gap: var(--cc-space-sm);
    justify-items: stretch;
}}

{SELECTORS["setup_shell"]} > [data-testid="stLayoutWrapper"] {{
    width: 100% !important;
}}

{SELECTORS["setup_lead"]},
{SELECTORS["setup_main"]},
{SELECTORS["setup_rail"]},
{SELECTORS["action_band"]},
{SELECTORS["overview_main"]},
{SELECTORS["overview_rail"]},
{SELECTORS["warning_region"]},
{SELECTORS["artifacts_region"]},
{SELECTORS["artifact_exports_panel"]},
{SELECTORS["artifact_sources_panel"]} {{
    min-width: 0;
    width: 100%;
}}

{SELECTORS["action_band"]},
{SELECTORS["action_band_narrow"]} {{
    margin-top: var(--cc-space-sm);
}}

{SELECTORS["setup_lead"]} {{
    margin-bottom: var(--cc-space-sm);
}}

{SELECTORS["setup_lead"]} [data-testid="stMarkdown"],
{SELECTORS["setup_lead"]} [data-testid="stMarkdown"] > [data-testid="stMarkdownContainer"] {{
    display: contents;
}}

{SELECTORS["setup_main"]},
{SELECTORS["setup_main_narrow"]} {{
    display: grid;
    gap: var(--cc-shell-gap-tight);
    justify-self: center;
    margin-left: auto;
    margin-right: auto;
    width: fit-content;
    min-width: 0;
}}

{SELECTORS["setup_main"]} > div,
{SELECTORS["setup_main_narrow"]} > div {{
    width: 100% !important;
}}

{SELECTORS["setup_main"]} {{
    max-width: min(72rem, 100%);
}}

{SELECTORS["setup_main_narrow"]} {{
    max-width: min(47.5rem, 100%);
}}

[data-testid="stLayoutWrapper"]:has(> {SELECTORS["setup_main_narrow"]}) {{
    width: 100% !important;
}}

{SELECTORS["setup_main"]} .stHorizontalBlock {{
    align-items: start;
    gap: var(--cc-shell-gap-tight);
    justify-content: center;
    margin-left: auto;
    margin-right: auto;
    width: 100%;
}}

{SELECTORS["setup_main"]} .stHorizontalBlock > .stColumn {{
    flex: 1 1 0 !important;
    max-width: none;
    min-width: 0;
}}

{SELECTORS["overview_main"]},
{SELECTORS["overview_rail"]} {{
    background: color-mix(in srgb, var(--cc-shell-surface) 88%, var(--cc-card-surface));
    border: 1px solid var(--cc-shell-border-strong);
    border-radius: var(--cc-shell-radius);
    box-shadow: var(--cc-shell-shadow);
    padding: var(--cc-shell-padding);
}}

{SELECTORS["overview_main"]} {{
    background:
        radial-gradient(
            circle at 100% 0%,
            color-mix(in srgb, var(--cc-warning-soft) 44%, transparent),
            transparent 34%
        ),
        radial-gradient(
            circle at 0% 100%,
            color-mix(in srgb, var(--cc-secondary-soft) 42%, transparent),
            transparent 36%
        ),
        linear-gradient(
            180deg,
            color-mix(in srgb, white 80%, var(--cc-shell-surface-accent)) 0%,
            color-mix(in srgb, var(--cc-shell-surface) 78%, var(--cc-shell-surface-secondary)) 100%
        );
    border-color: color-mix(in srgb, var(--cc-accent) 22%, var(--cc-shell-border-strong));
    box-shadow: 0 18px 42px rgba(47, 42, 36, 0.08);
    overflow: hidden;
    padding: calc(var(--cc-shell-padding) + var(--cc-space-xs)) var(--cc-shell-padding);
    position: relative;
}}

{SELECTORS["overview_main"]}::before {{
    background: linear-gradient(90deg, var(--cc-accent) 0%, color-mix(in srgb, var(--cc-secondary) 76%, var(--cc-accent)) 100%);
    border-radius: 999px;
    content: "";
    height: 0.34rem;
    inset: 0 var(--cc-space-md) auto var(--cc-space-md);
    position: absolute;
}}

{SELECTORS["overview_rail"]} {{
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 82%, var(--cc-shell-surface-secondary)) 0%,
        color-mix(in srgb, var(--cc-shell-surface-secondary) 88%, var(--cc-shell-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-secondary) 16%, var(--cc-shell-border));
    box-shadow: 0 10px 28px rgba(47, 42, 36, 0.04);
    padding: var(--cc-shell-padding-compact);
}}

{SELECTORS["overview_shell"]} .stHorizontalBlock {{
    align-items: start;
    gap: calc(var(--cc-space-lg) + var(--cc-space-sm));
    margin-top: var(--cc-space-md);
}}

{SELECTORS["overview_shell"]} .stHorizontalBlock > .stColumn {{
    min-width: 0;
}}

{SELECTORS["action_band"]},
{SELECTORS["action_band_narrow"]} {{
    background: var(--cc-launch-surface);
    border: 1px solid var(--cc-launch-border);
    border-radius: var(--cc-radius-2xl);
    display: block;
    margin-top: 0;
    overflow: hidden;
    padding: calc(var(--cc-space-lg) + var(--cc-space-xs)) var(--cc-space-lg);
    position: relative;
    text-align: center;
    width: 100%;
    animation: none;
    box-shadow: var(--cc-launch-shadow);
    isolation: isolate;
}}

{SELECTORS["action_band_narrow"]} {{
    margin-left: auto;
    margin-right: auto;
    max-width: min(47.5rem, 100%);
    width: 100%;
}}

[data-testid="stLayoutWrapper"]:has(> {SELECTORS["action_band_narrow"]}) {{
    width: 100% !important;
}}

{SELECTORS["action_band_inner"]},
.stVerticalBlock.st-key-cc-action-band-inner {{
    margin-left: auto;
    margin-right: auto;
    width: min(42rem, 100%);
}}

.cc-action-band__content {{
    display: grid;
    gap: var(--cc-space-xs);
    justify-items: center;
    margin-inline: auto;
    max-width: min(34rem, 100%);
    text-align: center;
    width: 100%;
}}

.stVerticalBlock.st-key-cc-action-band {{
    margin-top: var(--cc-space-sm);
}}

.cc-action-band {{
    background: transparent;
    display: grid;
    justify-items: center;
    position: relative;
    text-align: center;
    width: 100%;
}}

.cc-action-band__orb {{
    border-radius: 999px;
    filter: blur(0);
    pointer-events: none;
    position: absolute;
    z-index: -1;
}}

.cc-action-band__orb--primary {{
    background: radial-gradient(circle, color-mix(in srgb, var(--cc-warning-soft) 88%, white) 0%, transparent 72%);
    height: 15rem;
    right: -4rem;
    top: -6rem;
    width: 15rem;
}}

.cc-action-band__orb--secondary {{
    background: radial-gradient(circle, color-mix(in srgb, var(--cc-secondary-soft) 88%, white) 0%, transparent 72%);
    bottom: -6.5rem;
    height: 14rem;
    left: -4rem;
    width: 14rem;
}}

.cc-action-band--ready {{
    background: transparent;
}}

.cc-action-band--pending {{
    background: transparent;
}}

.cc-action-band__header {{
    display: grid;
    gap: calc(var(--cc-space-2xs) + 0.1rem);
    justify-items: center;
}}

.cc-action-band__signal-row {{
    align-items: center;
    display: flex;
    flex-wrap: wrap;
    gap: var(--cc-space-xs);
    justify-content: center;
}}

.cc-action-band__status,
.cc-action-band__flow {{
    border-radius: var(--cc-radius-pill);
    display: inline-flex;
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.14em;
    line-height: 1;
    padding: 0.55rem 0.82rem;
    text-transform: uppercase;
}}

.cc-action-band__status {{
    background: color-mix(in srgb, var(--cc-success-soft) 82%, var(--cc-card-surface));
    border: 1px solid var(--cc-line-success);
    color: var(--cc-success);
}}

.cc-action-band--pending .cc-action-band__status {{
    background: color-mix(in srgb, var(--cc-warning-soft) 84%, var(--cc-card-surface));
    border-color: var(--cc-line-warning);
    color: var(--cc-warning);
}}

.cc-action-band__flow {{
    background: color-mix(in srgb, var(--cc-secondary-soft) 82%, var(--cc-card-surface));
    border: 1px solid var(--cc-line-secondary);
    color: var(--cc-secondary-text);
}}

.cc-action-band__launchline {{
    align-items: center;
    color: var(--cc-accent);
    display: inline-flex;
    font-size: var(--cc-text-label);
    font-weight: var(--cc-weight-bold);
    gap: 0.7rem;
    letter-spacing: 0.2em;
    margin-block: 0.35rem;
    text-transform: uppercase;
}}

.cc-action-band__launchline::before,
.cc-action-band__launchline::after {{
    content: "";
    display: block;
    width: 3.1rem;
    height: 1px;
    background: linear-gradient(
        90deg,
        transparent 0%,
        color-mix(in srgb, var(--cc-accent) 36%, transparent) 52%,
        transparent 100%
    );
}}

.cc-action-band__title {{
    color: var(--cc-text);
    font-family: var(--cc-display-font);
    font-size: clamp(1.55rem, 1.38rem + 0.62vw, 2.15rem);
    font-weight: var(--cc-weight-bold);
    letter-spacing: -0.03em;
    line-height: var(--cc-leading-tight);
    margin: 0 auto;
    text-align: center;
    text-wrap: balance;
}}

.cc-action-band__body {{
    color: var(--cc-muted);
    font-size: var(--cc-text-body-lg);
    line-height: var(--cc-leading-body);
    margin: 0 auto;
    max-width: 100%;
    text-align: center;
}}

.cc-action-band--ready .cc-action-band__body {{
    color: var(--cc-accent-strong);
    font-weight: var(--cc-weight-semibold);
}}

.cc-action-band__support {{
    color: var(--cc-muted);
    display: block;
    font-size: var(--cc-text-meta);
    line-height: 1.55;
    margin: var(--cc-space-sm) auto 0;
    max-width: min(32rem, 100%);
    text-align: center;
    text-wrap: pretty;
}}

.cc-action-band__deliverables {{
    display: flex;
    flex-wrap: wrap;
    gap: var(--cc-space-xs);
    justify-content: center;
    margin-top: var(--cc-space-sm);
}}

.cc-action-band__chip {{
    background: color-mix(in srgb, var(--cc-card-surface) 62%, var(--cc-shell-surface-secondary));
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 16%, var(--cc-border));
    border-radius: var(--cc-radius-pill);
    color: color-mix(in srgb, var(--cc-accent-strong) 84%, var(--cc-secondary-text));
    display: inline-flex;
    font-size: 0.94rem;
    font-weight: var(--cc-weight-medium);
    line-height: 1.2;
    padding: 0.52rem 0.9rem;
}}

{SELECTORS["warning_region"]} {{
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 84%, var(--cc-shell-surface-danger)) 0%,
        color-mix(in srgb, var(--cc-shell-surface-danger) 86%, var(--cc-shell-surface-warning)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-danger) 30%, var(--cc-warning));
    border-radius: var(--cc-shell-radius);
    display: grid;
    gap: var(--cc-space-sm);
    padding: var(--cc-shell-padding-compact);
    box-shadow: 0 12px 32px color-mix(in srgb, var(--cc-danger) 10%, transparent);
}}

{SELECTORS["artifacts_region"]} {{
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 78%, var(--cc-shell-surface-info)) 0%,
        color-mix(in srgb, var(--cc-shell-surface-accent) 82%, var(--cc-shell-surface-info)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-info) 16%, var(--cc-shell-border-strong));
    border-radius: var(--cc-shell-radius);
    box-shadow: 0 12px 32px color-mix(in srgb, var(--cc-info) 8%, transparent);
    padding: var(--cc-shell-padding-compact);
}}

{SELECTORS["artifacts_region"]} > [data-testid="stHorizontalBlock"] {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--cc-space-md);
    width: 100%;
}}

{SELECTORS["artifact_exports_panel"]},
{SELECTORS["artifact_sources_panel"]} {{
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 78%, var(--cc-shell-surface-secondary)) 0%,
        color-mix(in srgb, var(--cc-card-surface) 74%, var(--cc-shell-surface-info)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 18%, var(--cc-result-card-border));
    border-radius: var(--cc-radius-xl);
    box-shadow: var(--cc-result-card-shadow);
    display: grid;
    gap: var(--cc-space-sm);
    height: 100%;
    padding: var(--cc-result-card-padding);
}}

{SELECTORS["artifact_exports_panel"]} [data-testid="stMarkdownContainer"],
{SELECTORS["artifact_sources_panel"]} [data-testid="stMarkdownContainer"] {{
    width: 100%;
}}

{SELECTORS["artifact_exports_panel"]} .stExpander,
{SELECTORS["artifact_sources_panel"]} .stExpander,
[class*="st-key-star-hint-expander-"] .stExpander {{
    background: transparent;
    border: 0;
    box-shadow: none;
    margin-bottom: var(--cc-space-xs);
    overflow: visible;
}}

[class*="st-key-cc-profile-evidence"] .stExpander {{
    background: transparent;
    border: 0;
    box-shadow: none;
    margin-bottom: var(--cc-space-xs);
    overflow: visible;
}}

[class*="st-key-star-hint-expander-"] .stExpander,
.stExpander:has(.st-key-cc-setup-shell) {{
    background: var(--cc-card-surface) !important;
    border: 0 !important;
    box-shadow: none !important;
    overflow: hidden;
}}

[class*="st-key-cc-profile-evidence"] .stExpander > details {{
    background: transparent;
    border: 0;
    box-shadow: none;
    padding: 0;
}}

{SELECTORS["artifacts_region"]} > [data-testid="stElementContainer"] {{
    width: 100%;
}}

{SELECTORS["artifacts_region"]} [data-testid="stCaptionContainer"] p {{
    margin: 0;
    max-width: none;
    text-align: left;
}}

{SELECTORS["artifacts_region"]} .stButton,
.st-key-cc-export-review-download .stDownloadButton {{
    margin-top: 0;
}}

.st-key-cc-export-review-download .stDownloadButton > button {{
    align-items: center;
    background: var(--cc-export-surface);
    border: 1px solid var(--cc-control-border);
    border-radius: var(--cc-radius-sm);
    box-shadow: 0 1px 0 color-mix(in srgb, white 70%, transparent) inset;
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong));
    font-size: var(--cc-text-body);
    font-weight: var(--cc-weight-regular);
    justify-content: center;
    line-height: 1.6;
    min-height: 40px;
    padding: 4px 12px;
    text-align: center;
    width: 100%;
}}

.st-key-cc-export-review-download .stDownloadButton > button:hover:not(:disabled) {{
    background: var(--cc-premium-hover-surface) !important;
    background-image: var(--cc-premium-hover-surface) !important;
    border-color: var(--cc-premium-hover-border) !important;
    box-shadow: var(--cc-premium-hover-shadow) !important;
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong)) !important;
}}

{SELECTORS["artifacts_region"]} .stExpander > details > summary,
[class*="st-key-star-hint-expander-"] .stExpander > details > summary,
.stExpander:has(.st-key-cc-setup-shell) > details > summary {{
    align-items: center;
    background: var(--cc-expander-surface);
    border: 1px solid var(--cc-control-border);
    border-radius: var(--cc-radius-sm);
    box-shadow: none;
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong));
    display: inline-flex !important;
    font-size: var(--cc-text-body);
    font-weight: var(--cc-weight-regular);
    justify-content: center;
    min-height: 40px;
    padding: 4px 12px;
    line-height: 1.6;
    text-align: center;
    width: 100%;
    transition:
        background-color var(--cc-duration-fast) var(--cc-ease-out),
        border-color var(--cc-duration-fast) var(--cc-ease-out),
        box-shadow var(--cc-duration-fast) var(--cc-ease-out),
        color var(--cc-duration-fast) var(--cc-ease-out);
}}

[class*="st-key-cc-profile-evidence"] .stExpander > details > summary {{
    align-items: center;
    background: var(--cc-profile-evidence-summary-surface);
    border: 1px solid var(--cc-profile-evidence-summary-border);
    border-radius: var(--cc-radius-sm);
    box-shadow: none;
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-info-text));
    display: inline-flex !important;
    font-size: var(--cc-text-body);
    font-weight: var(--cc-weight-regular);
    justify-content: center;
    min-height: 40px;
    padding: 4px 12px;
    line-height: 1.6;
    text-align: center;
    width: 100%;
    transition:
        background-color var(--cc-duration-fast) var(--cc-ease-out),
        border-color var(--cc-duration-fast) var(--cc-ease-out),
        box-shadow var(--cc-duration-fast) var(--cc-ease-out),
        color var(--cc-duration-fast) var(--cc-ease-out);
}}

[class*="st-key-star-hint-expander-"] .stExpander > details > summary,
.stExpander:has(.st-key-cc-setup-shell) > details > summary {{
    background: color-mix(in srgb, var(--cc-shell-surface-info) 58%, var(--cc-card-surface)) !important;
    background-image: none !important;
}}

{SELECTORS["artifacts_region"]} .stExpander > details > summary > span,
[class*="st-key-star-hint-expander-"] .stExpander > details > summary > span,
.stExpander:has(.st-key-cc-setup-shell) > details > summary > span {{
    align-items: center;
    display: inline-flex !important;
    gap: 0.5rem;
    justify-content: center;
    width: 100%;
}}

[class*="st-key-cc-profile-evidence"] .stExpander > details > summary > span {{
    align-items: center;
    display: inline-flex !important;
    gap: 0.5rem;
    justify-content: center;
    width: 100%;
}}

{SELECTORS["artifacts_region"]} .stExpander > details[open] > summary,
{SELECTORS["artifacts_region"]} .stExpander > details > summary:hover,
[class*="st-key-star-hint-expander-"] .stExpander > details[open] > summary,
[class*="st-key-star-hint-expander-"] .stExpander > details > summary:hover,
.stExpander:has(.st-key-cc-setup-shell) > details[open] > summary,
.stExpander:has(.st-key-cc-setup-shell) > details > summary:hover {{
    background: color-mix(in srgb, var(--cc-shell-surface-info) 72%, var(--cc-card-surface)) !important;
    background-image: color-mix(in srgb, var(--cc-shell-surface-info) 72%, var(--cc-card-surface)) !important;
    border-color: var(--cc-premium-hover-border) !important;
    box-shadow: var(--cc-premium-hover-shadow) !important;
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong)) !important;
}}

[class*="st-key-cc-profile-evidence"] .stExpander > details[open] > summary,
[class*="st-key-cc-profile-evidence"] .stExpander > details > summary:hover {{
    background: var(--cc-expander-hover-surface) !important;
    background-image: var(--cc-expander-hover-surface) !important;
    border-color: var(--cc-premium-hover-border) !important;
    box-shadow: var(--cc-premium-hover-shadow) !important;
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong)) !important;
}}

{SELECTORS["artifacts_region"]} .stCodeBlock,
{SELECTORS["artifacts_region"]} .stJson {{
    background: var(--cc-artifact-source-surface);
}}

{SELECTORS["artifacts_region"]} .stTextArea textarea {{
    background: var(--cc-artifact-preview-surface);
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 16%, var(--cc-line-soft));
    border-radius: var(--cc-radius-sm);
    font-family: var(--cc-body-font);
    font-size: var(--cc-text-meta);
    line-height: 1.5;
    max-width: none;
    padding: var(--cc-space-xs);
    text-align: left;
    width: 100%;
}}

{SELECTORS["artifacts_region"]} .stJson {{
    background: var(--cc-artifact-preview-surface);
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 16%, var(--cc-line-soft));
    border-radius: var(--cc-radius-sm);
    font-size: var(--cc-text-meta);
    max-width: none;
    padding: var(--cc-space-xs);
    text-align: left;
    width: 100%;
}}

{SELECTORS["artifacts_region"]} .stCodeBlock {{
    text-align: left;
    width: 100%;
}}

{SELECTORS["artifacts_region"]} h3,
{SELECTORS["artifacts_region"]} h4 {{
    text-align: left;
}}

"""
    f""".
{SELECTORS["overview_shell"]} {{
    display: grid;
    gap: var(--cc-shell-gap-tight);
    width: 100%;
}}

.st-key-cc-setup-main-narrow .stHorizontalBlock,
.st-key-cc-action-band-narrow .stHorizontalBlock {{
    min-width: 0;
    width: 100%;
}}

.st-key-cc-action-band .stMarkdown,
.st-key-cc-action-band .stCaption,
.st-key-cc-action-band .stAlert {{
    width: 100%;
}}

.st-key-cc-action-band [data-testid="stCaptionContainer"] {{
    text-align: center;
}}

.st-key-cc-action-band [data-testid="stCaptionContainer"] p {{
    margin: 0;
    text-align: center;
}}

.st-key-cc-action-band .stMarkdown {{
    background: transparent !important;
    border: 0 !important;
    box-shadow: none !important;
    margin: 0 !important;
}}

.st-key-cc-action-band .stMarkdown > div,
.st-key-cc-action-band [data-testid="stMarkdownContainer"],
.st-key-cc-action-band [data-testid="stMarkdownContainer"] > div {{
    background: transparent !important;
    border: 0 !important;
    box-shadow: none !important;
    margin: 0 !important;
    padding: 0 !important;
}}

.st-key-cc-action-band-narrow > [data-testid="stElementContainer"]:first-child {{
    padding-bottom: var(--cc-space-sm);
}}

.st-key-cc-action-band :is(.stButton, .stFormSubmitButton) {{
    margin-top: var(--cc-space-xs);
    margin-bottom: 0;
    width: 100% !important;
}}

.st-key-cc-action-band :is(.stButton, .stFormSubmitButton) > button {{
    display: block;
    margin-left: auto;
    margin-right: auto;
    max-width: 34rem;
    width: min(34rem, 100%);
}}

.st-key-cc-action-band :is(.stButton, .stFormSubmitButton) > button:is([kind="primary"], [kind="primaryFormSubmit"]) {{
    background: linear-gradient(
        145deg,
        color-mix(in srgb, var(--cc-accent) 88%, var(--cc-accent-lift)) 0%,
        color-mix(in srgb, var(--cc-secondary) 16%, var(--cc-accent-strong)) 100%
    );
    background-size: 180% 180%;
    background-position: 0% 50%;
    border: 1px solid var(--cc-line-accent-strong);
    border-radius: calc(var(--cc-radius-xl) + 2px);
    box-shadow: 0 18px 36px color-mix(in srgb, var(--cc-accent-strong) 26%, transparent);
    font-size: 1.12rem;
    font-weight: 700;
    letter-spacing: 0.015em;
    min-height: 3.8rem;
    padding: 0.76rem 1.4rem;
    position: relative;
    overflow: hidden;
    transform-origin: 50% 50%;
    will-change: transform, box-shadow, background-position, border-color;
}}

.st-key-cc-action-band :is(.stButton, .stFormSubmitButton) > button:is([kind="primary"], [kind="primaryFormSubmit"]):active:not(:disabled) {{
    box-shadow: 0 14px 28px color-mix(in srgb, var(--cc-accent-strong) 20%, transparent);
    transform: translateY(0);
}}

.st-key-cc-action-band :is(.stButton, .stFormSubmitButton) > button:is([kind="primary"], [kind="primaryFormSubmit"]):disabled {{
    color: var(--cc-on-accent) !important;
    cursor: not-allowed !important;
    opacity: var(--cc-disabled-opacity);
}}

.st-key-cc-action-band :is(.stButton, .stFormSubmitButton) > button:is([kind="primary"], [kind="primaryFormSubmit"]):disabled:hover,
.st-key-cc-action-band :is(.stButton, .stFormSubmitButton) > button:is([kind="primary"], [kind="primaryFormSubmit"]):disabled:active {{
    color: var(--cc-on-accent) !important;
    cursor: not-allowed !important;
    opacity: var(--cc-disabled-opacity);
}}

.st-key-cc-action-band :is(.stButton, .stFormSubmitButton) > button:is([kind="primary"], [kind="primaryFormSubmit"]):disabled p,
.st-key-cc-action-band :is(.stButton, .stFormSubmitButton) > button:is([kind="primary"], [kind="primaryFormSubmit"]):disabled:hover p,
.st-key-cc-action-band :is(.stButton, .stFormSubmitButton) > button:is([kind="primary"], [kind="primaryFormSubmit"]):disabled:active p {{
    color: var(--cc-on-accent) !important;
}}

.st-key-rerun-cover-action {{
    gap: 0;
    margin: 0;
    padding: 0;
}}

.st-key-rerun-cover-action > [data-testid="stElementContainer"] {{
    margin: 0;
    padding: 0;
}}

.st-key-rerun-cover-action [data-testid="stCaptionContainer"] {{
    margin: 0 !important;
    padding: 0 !important;
}}

.st-key-rerun-cover-action [data-testid="stCaptionContainer"] p {{
    margin: 0;
}}

.st-key-rerun-cover-action .stButton {{
    margin: 0;
}}

.st-key-cc-overview-rail [data-testid="stCaptionContainer"] p {{
    line-height: 1.55;
    margin: 0;
    max-width: var(--cc-measure-meta);
}}

[class*="st-key-cc-letter-wrapper"] {{
    max-width: min(100%, 54rem);
    margin: 0 auto;
}}

hr {{
    border-color: var(--cc-line-soft);
    margin: var(--cc-space-lg) 0 var(--cc-space-md);
}}

textarea {{
    line-height: 1.6;
}}

.cc-header-offset {{
    display: block;
    height: var(--cc-space-md);
}}

.cc-shell {{
    background:
        radial-gradient(
            ellipse 120% 60% at 95% -8%,
            color-mix(in srgb, var(--cc-warning) 22%, transparent),
            transparent 45%
        ),
        radial-gradient(
            ellipse 100% 50% at -5% 85%,
            color-mix(in srgb, var(--cc-secondary) 18%, transparent),
            transparent 40%
        ),
        radial-gradient(
            ellipse 80% 40% at 85% 95%,
            color-mix(in srgb, var(--cc-info) 12%, transparent),
            transparent 35%
        ),
        linear-gradient(
            180deg,
            var(--cc-bg-highlight) 0%,
            color-mix(in srgb, white 78%, var(--cc-bg-soft)) 100%
        );
    background-color: var(--cc-bg-highlight);
    background-clip: padding-box;
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 12%, var(--cc-border-strong));
    border-radius: var(--cc-radius-2xl);
    box-shadow: none;
    clip-path: inset(0 round var(--cc-radius-2xl));
    isolation: isolate;
    margin-bottom: calc(var(--cc-space-xl) * 0.2);
    overflow: hidden;
    overflow: clip;
    padding: calc(var(--cc-space-xl) + var(--cc-space-xs)) var(--cc-space-xl) var(--cc-space-lg);
    position: relative;
    animation: none;
}}

.cc-shell::before {{
    border-top-left-radius: inherit;
    border-top-right-radius: inherit;
    content: "";
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 4px;
    background: linear-gradient(90deg, var(--cc-secondary) 0%, var(--cc-accent) 50%, var(--cc-warning) 100%);
}}

.cc-shell-spacer {{
    display: block;
    height: 0;
}}

.cc-shell__content {{
    display: grid;
    gap: var(--cc-space-md);
    max-width: 46rem;
}}

.cc-shell__eyebrow {{
    color: color-mix(in srgb, var(--cc-secondary-text) 88%, var(--cc-accent));
    font-size: 0.7rem;
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.18em;
    margin-bottom: 0;
    text-transform: uppercase;
}}

.cc-shell__title {{
    color: var(--cc-text);
    font-family: var(--cc-display-font);
    font-size: var(--cc-text-display);
    font-weight: var(--cc-weight-bold);
    letter-spacing: var(--cc-tracking-tight);
    line-height: 0.94;
    margin: 0;
    max-width: none;
    text-wrap: balance;
}}

.cc-shell__subtitle {{
    color: var(--cc-muted);
    font-size: var(--cc-text-lead);
    line-height: var(--cc-leading-body);
    margin: 0;
    max-width: var(--cc-measure-body);
}}

.cc-section-intro__eyebrow {{
    color: color-mix(in srgb, var(--cc-secondary-text) 92%, var(--cc-accent-strong));
    font-family: var(--cc-body-font);
    font-size: 0.82rem;
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.1em;
    margin: 0;
    margin-top: calc(var(--cc-space-lg) + var(--cc-space-2xs));
    margin-bottom: 0;
    max-width: var(--cc-measure-body);
    text-transform: none;
}}

.cc-section-intro {{
    display: grid;
    animation: none;
}}

.cc-section-intro__title {{
    font-size: var(--cc-text-heading);
    margin: 0 !important;
    margin-bottom: 0 !important;
    max-width: var(--cc-measure-body);
}}

.cc-section-intro__subtitle {{
    color: var(--cc-muted);
    font-size: var(--cc-text-body-lg);
    line-height: var(--cc-leading-body);
    margin-bottom: var(--cc-space-md);
}}

.cc-subsection-heading {{
    display: grid;
    gap: var(--cc-space-2xs);
    margin: 0 0 var(--cc-space-sm);
    max-width: var(--cc-measure-card);
    padding-left: var(--cc-space-sm);
    position: relative;
}}

.cc-subsection-heading::before {{
    background: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-secondary) 82%, var(--cc-accent)) 0%,
        color-mix(in srgb, var(--cc-info) 74%, var(--cc-secondary)) 100%
    );
    border-radius: 999px;
    content: "";
    inset: 0.18rem auto 0.18rem 0;
    position: absolute;
    width: 0.22rem;
}}

.cc-subsection-heading--center {{
    justify-items: center;
    margin-left: auto;
    margin-right: auto;
    padding-left: 0;
    text-align: center;
}}

.cc-subsection-heading--center::before {{
    height: 0.2rem;
    inset: auto 0 0 0;
    margin: auto;
    width: min(5.25rem, 100%);
}}

.cc-subsection-heading__eyebrow {{
    color: color-mix(in srgb, var(--cc-secondary-text) 82%, var(--cc-muted));
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.09em;
    margin-bottom: calc(var(--cc-space-2xs) + 0.02rem);
    text-transform: none;
}}

.cc-subsection-heading__title {{
    color: color-mix(in srgb, var(--cc-text) 94%, var(--cc-accent-strong));
    font-family: var(--cc-display-font);
    font-size: clamp(1.18rem, 1.08rem + 0.24vw, 1.42rem);
    letter-spacing: -0.018em;
    line-height: 1.06;
    margin: 0;
    text-wrap: balance;
}}

.cc-setup-main__eyebrow {{
    color: var(--cc-accent);
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: var(--cc-tracking-label);
    margin: 0;
    text-transform: uppercase;
}}

.cc-setup-main__title {{
    color: var(--cc-text);
    font-family: var(--cc-display-font);
    font-size: clamp(1.45rem, 1.3rem + 0.4vw, 1.8rem);
    letter-spacing: var(--cc-tracking-heading);
    line-height: var(--cc-leading-tight);
    margin: 0 !important;
    margin-bottom: 0 !important;
    max-width: 70%;
    padding-top: 0 !important;
    padding-bottom: 0 !important;
    width: 100%;
}}

.cc-setup-main__body {{
    color: var(--cc-muted);
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
    margin: 0;
    max-width: var(--cc-measure-card);
}}

/* Setup panel styles */
.cc-setup-panel {{
    display: grid;
    gap: var(--cc-space-xs);
    grid-template-rows: auto auto minmax(3.5rem, auto);
    align-content: start;
    margin: 0;
}}

.cc-setup-panel__eyebrow {{
    align-items: center;
    background: color-mix(in srgb, var(--cc-accent-soft) 76%, var(--cc-card-surface));
    border: 1px solid var(--cc-line-accent);
    border-radius: var(--cc-radius-pill);
    color: var(--cc-accent-strong);
    display: inline-flex;
    justify-content: center;
    padding: 0.36rem 0.74rem;
    width: fit-content;
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.14em;
    margin: 0;
    text-transform: uppercase;
}}

.cc-setup-panel__title {{
    color: var(--cc-text);
    font-family: var(--cc-display-font);
    font-size: clamp(1.28rem, 1.12rem + 0.54vw, 1.72rem);
    font-weight: var(--cc-weight-semibold);
    letter-spacing: -0.02em;
    line-height: 1;
    margin: 0;
    max-width: none;
}}

.cc-setup-panel__body {{
    color: color-mix(in srgb, var(--cc-text) 66%, var(--cc-accent-strong));
    font-size: 0.97rem;
    font-weight: 400;
    letter-spacing: 0;
    line-height: 1.56;
    margin: 0;
    max-width: none;
}}

/* Brief section styles */
.cc-brief-section {{
    animation: none;
    opacity: 1;
    background: transparent;
    border: 0;
    border-radius: 0;
    box-shadow: none;
    padding: calc(var(--cc-space-sm) + 0.1rem) 0 var(--cc-space-xs);
    margin-bottom: 0;
}}

.cc-brief-section__eyebrow {{
    align-items: center;
    display: flex;
    flex-wrap: wrap;
    gap: var(--cc-space-xs);
    margin-bottom: calc(var(--cc-space-xs) + 0.05rem);
}}

.cc-brief-section__step {{
    background: color-mix(in srgb, var(--cc-accent-soft) 78%, var(--cc-card-surface));
    border: 1px solid color-mix(in srgb, var(--cc-accent) 18%, transparent);
    border-radius: var(--cc-radius-pill);
    box-shadow: 0 0.45rem 1.15rem color-mix(in srgb, var(--cc-accent) 10%, transparent);
    color: var(--cc-accent-strong);
    display: inline-flex;
    font-size: 0.72rem;
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.18em;
    line-height: 1;
    padding: 0.46rem 0.72rem 0.42rem;
    text-transform: uppercase;
}}

.cc-brief-section__header {{
    display: flex;
    align-items: center;
    gap: var(--cc-space-sm);
    flex-wrap: wrap;
}}

.cc-brief-section__title {{
    color: var(--cc-text);
    font-family: var(--cc-display-font);
    font-size: clamp(1.52rem, 1.34rem + 0.62vw, 2rem);
    font-weight: var(--cc-weight-bold);
    letter-spacing: -0.03em;
    line-height: var(--cc-leading-tight);
    margin: 0;
    text-wrap: balance;
}}

.cc-brief-section__verdict {{
    border-radius: var(--cc-radius-pill);
    color: var(--cc-text);
    font-size: var(--cc-text-meta);
    font-weight: var(--cc-weight-semibold);
    padding: 0.3rem 0.7rem;
    box-shadow: none;
}}

.cc-brief-section__verdict--good {{
    background: linear-gradient(135deg, var(--cc-success-soft) 0%, color-mix(in srgb, var(--cc-success-soft) 84%, white) 100%);
    color: var(--cc-success);
    border: 1px solid color-mix(in srgb, var(--cc-success) 20%, transparent);
}}

.cc-brief-section__verdict--warn {{
    background: linear-gradient(135deg, var(--cc-warning-soft) 0%, color-mix(in srgb, var(--cc-warning-soft) 84%, white) 100%);
    color: var(--cc-warning);
    border: 1px solid color-mix(in srgb, var(--cc-warning) 20%, transparent);
}}

.cc-brief-section__verdict--accent {{
    background: linear-gradient(135deg, var(--cc-accent-soft) 0%, color-mix(in srgb, var(--cc-accent-soft) 82%, white) 100%);
    color: var(--cc-accent-strong);
    border: 1px solid var(--cc-line-accent);
}}

.cc-brief-section__verdict--muted {{
    background: linear-gradient(135deg, var(--cc-secondary-soft) 0%, color-mix(in srgb, var(--cc-secondary-soft) 82%, white) 100%);
    color: var(--cc-secondary-text);
    border: 1px solid var(--cc-line-secondary);
}}

.cc-brief-section__summary {{
    color: var(--cc-muted);
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
    margin: var(--cc-space-xs) 0 0;
    max-width: var(--cc-measure-body);
}}

.cc-chip-row {{
    display: flex;
    flex-wrap: wrap;
    gap: var(--cc-space-xs);
    margin-top: var(--cc-space-sm);
}}

.cc-chip {{
    background: color-mix(in srgb, var(--cc-accent-soft) 74%, var(--cc-surface));
    border: 1px solid var(--cc-line-accent);
    border-radius: var(--cc-radius-pill);
    color: var(--cc-accent);
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-medium);
    letter-spacing: 0.01em;
    padding: var(--cc-space-2xs) var(--cc-space-sm);
}}

.stSidebar {{
    background: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-surface-muted) 82%, var(--cc-secondary-soft)) 0%,
        color-mix(in srgb, var(--cc-bg-soft) 88%, var(--cc-info-soft)) 100%
    );
    border-right: 1px solid var(--cc-border);
}}

.stSidebar .block-container {{
    padding-top: var(--cc-space-sm);
    padding-bottom: var(--cc-space-md);
}}

.stSidebar [data-testid="stElementContainer"]:has(.cc-sidebar-panel__body)
    [data-testid="stMarkdownContainer"] {{
    margin-bottom: 0;
}}

.stSidebar [data-testid="stVerticalBlockBorderWrapper"]
    > div[data-testid="stVerticalBlock"] {{
    gap: 0;
}}

.stSidebar h3 {{
    font-family: var(--cc-body-font);
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: var(--cc-tracking-label);
    margin-bottom: var(--cc-space-xs);
    text-transform: uppercase;
}}

.cc-sidebar-panel__eyebrow {{
    color: var(--cc-secondary-text);
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: var(--cc-tracking-label);
    margin-bottom: var(--cc-space-2xs);
    text-transform: uppercase;
}}

.cc-sidebar-panel__title {{
    color: var(--cc-text);
    font-family: var(--cc-display-font);
    font-size: 1.2rem;
    letter-spacing: -0.018em;
    line-height: var(--cc-leading-tight);
    margin: 0;
}}

.cc-sidebar-panel__body {{
    color: var(--cc-muted);
    font-size: var(--cc-text-meta);
    line-height: 1.6;
    max-width: var(--cc-measure-compact);
    margin: var(--cc-space-2xs) 0 0;
}}

.cc-sidebar-status {{
    background: var(--cc-feedback-surface-success);
    border: 1px solid var(--cc-feedback-border-success);
    border-radius: calc(var(--cc-radius-md) - 0.05rem);
    box-shadow: 0 8px 20px -18px color-mix(in srgb, var(--cc-success) 28%, transparent);
    color: color-mix(in srgb, var(--cc-success) 84%, var(--cc-accent-strong));
    font-size: 0.86rem;
    font-weight: 500;
    line-height: 1.4;
    margin: var(--cc-space-sm) 0 0;
    max-width: none;
    padding: 0.6rem 0.82rem;
    text-align: start;
}}

.cc-sidebar-status--warning {{
    background: color-mix(in srgb, var(--cc-warning-soft) 72%, var(--cc-card-surface));
    border-color: color-mix(in srgb, var(--cc-warning) 24%, var(--cc-border));
    color: color-mix(in srgb, var(--cc-warning) 88%, var(--cc-accent-strong));
}}

.cc-sidebar-meta {{
    display: grid;
    gap: var(--cc-space-xs);
    margin: var(--cc-space-sm) 0 var(--cc-space-sm);
}}

.cc-sidebar-meta__item {{
    background: color-mix(in srgb, var(--cc-secondary) 8%, var(--cc-surface));
    border: 1px solid var(--cc-line-secondary);
    border-radius: var(--cc-radius-sm);
    color: var(--cc-muted);
    font-size: var(--cc-text-meta);
    font-variant-numeric: tabular-nums;
    line-height: 1.5;
    padding: var(--cc-space-xs) var(--cc-space-sm);
}}

.cc-sidebar-meta__label {{
    color: var(--cc-text);
    display: block;
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: var(--cc-tracking-label);
    margin-bottom: var(--cc-space-2xs);
    text-transform: uppercase;
}}

.cc-sidebar-list {{
    margin: var(--cc-space-sm) 0 0;
    padding-left: 1rem;
}}

.cc-sidebar-list li {{
    color: var(--cc-muted);
    font-size: var(--cc-text-meta);
    line-height: 1.6;
    margin-bottom: var(--cc-space-xs);
}}

.cc-sidebar-list li:last-child {{
    margin-bottom: 0;
}}
"""
)
