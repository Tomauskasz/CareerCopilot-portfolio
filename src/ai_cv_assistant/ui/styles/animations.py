"""Advanced entrance animations and transitions for CareerCopilot UI."""

ANIMATION_CSS = """
/* ==========================================================================
   Premium Easing Curves
   Custom bezier for natural, calming motion
   ========================================================================== */

:root {
    --cc-ease-smooth: cubic-bezier(0.23, 1, 0.32, 1);
    --cc-ease-bounce: cubic-bezier(0.34, 1.56, 0.64, 1);
    --cc-ease-gentle: cubic-bezier(0.4, 0, 0.2, 1);
    --cc-ease-swift: cubic-bezier(0.55, 0, 0.1, 1);
}

@keyframes cc-orb-drift {
    0%, 100% {
        transform: translate3d(0, 0, 0) scale(1);
    }
    50% {
        transform: translate3d(0, 10px, 0) scale(1.04);
    }
}

@keyframes cc-action-band-body-glow {
    0%, 100% {
        opacity: 0.82;
        transform: scale(0.985);
    }
    50% {
        opacity: 1;
        transform: scale(1.015);
    }
}

@keyframes cc-launchline-glow {
    0%, 100% {
        letter-spacing: 0.2em;
    }
    50% {
        letter-spacing: 0.24em;
    }
}

@keyframes cc-action-band-title-glow {
    0%, 100% {
        letter-spacing: -0.02em;
    }
    50% {
        letter-spacing: 0;
    }
}

@keyframes cc-action-band-button-glow {
    0%, 100% {
        background-position: 0% 50%;
        border-color: var(--cc-line-accent-strong);
        box-shadow:
            0 18px 36px color-mix(in srgb, var(--cc-accent-strong) 26%, transparent),
            0 0 0 1px color-mix(in srgb, var(--cc-warning-soft) 0%, transparent),
            inset 0 1px 0 color-mix(in srgb, white 18%, transparent);
        transform: scale(0.985);
    }
    50% {
        background-position: 100% 50%;
        border-color: color-mix(in srgb, var(--cc-warning-soft) 52%, var(--cc-line-accent-strong));
        box-shadow:
            0 26px 48px color-mix(in srgb, var(--cc-accent-strong) 36%, transparent),
            0 0 0 1px color-mix(in srgb, var(--cc-warning-soft) 18%, transparent),
            inset 0 1px 0 color-mix(in srgb, white 34%, transparent);
        transform: scale(1.02);
    }
}

@keyframes cc-progress-chip-pulse {
    0%, 100% {
        box-shadow:
            0 0 0 0 color-mix(in srgb, var(--cc-secondary-soft) 0%, transparent),
            0 1px 0 color-mix(in srgb, white 20%, transparent) inset,
            0 8px 18px -16px color-mix(in srgb, var(--cc-secondary) 14%, transparent);
    }
    50% {
        box-shadow:
            0 0 0 6px color-mix(in srgb, var(--cc-secondary-soft) 44%, transparent),
            0 1px 0 color-mix(in srgb, white 30%, transparent) inset,
            0 12px 24px -16px color-mix(in srgb, var(--cc-secondary) 26%, transparent);
    }
}

@keyframes cc-progress-chip-dot-pulse {
    0%, 100% {
        opacity: 0.82;
        transform: scale(0.9);
        box-shadow: 0 0 0 0 color-mix(in srgb, var(--cc-secondary-soft) 0%, transparent);
    }
    50% {
        opacity: 1;
        transform: scale(1.08);
        box-shadow:
            0 0 0 5px color-mix(in srgb, var(--cc-secondary-soft) 48%, transparent),
            0 0 12px color-mix(in srgb, var(--cc-secondary) 18%, transparent);
    }
}

@keyframes cc-progress-flare {
    0%, 100% {
        opacity: 0.72;
        transform: translate(35%, -50%) scale(0.92);
    }
    50% {
        opacity: 1;
        transform: translate(35%, -50%) scale(1.08);
    }
}

@keyframes cc-progress-sheen-sweep {
    0% {
        opacity: 0;
        transform: translate3d(-170%, 0, 0) skewX(-18deg);
    }
    24% {
        opacity: 0.05;
    }
    46% {
        opacity: 0.34;
    }
    62% {
        opacity: 0.2;
    }
    100% {
        opacity: 0;
        transform: translate3d(235%, 0, 0) skewX(-18deg);
    }
}

@keyframes cc-progress-edge-breathe {
    0%, 100% {
        opacity: 0.24;
        transform: scale3d(0.88, 0.94, 1);
    }
    50% {
        opacity: 0.6;
        transform: scale3d(1.06, 1.02, 1);
    }
}

@keyframes cc-progress-finish-sweep {
    0% {
        opacity: 0;
        transform: translate3d(-175%, 0, 0) skewX(-16deg);
    }
    18% {
        opacity: 0.12;
    }
    52% {
        opacity: 0.42;
    }
    100% {
        opacity: 0;
        transform: translate3d(225%, 0, 0) skewX(-16deg);
    }
}

/* Progress Icon Animations */
.cc-progress-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 26px;
    height: 26px;
    margin-right: 8px;
    vertical-align: middle;
    font-size: 12px;
    font-weight: 600;
    flex: 0 0 auto;
}

.cc-progress-icon--pulse {
    background: radial-gradient(circle at 34% 34%, color-mix(in srgb, white 94%, var(--cc-card-surface)) 0%, color-mix(in srgb, var(--cc-accent-soft) 84%, white) 38%, color-mix(in srgb, var(--cc-secondary-soft) 62%, var(--cc-accent-soft)) 100%);
    border: 1px solid color-mix(in srgb, var(--cc-accent) 38%, transparent);
    box-shadow:
        0 0 0 2px color-mix(in srgb, var(--cc-card-surface) 88%, transparent),
        0 0 0 7px color-mix(in srgb, var(--cc-accent-soft) 28%, transparent),
        0 10px 22px color-mix(in srgb, var(--cc-accent) 20%, transparent);
    color: var(--cc-accent-strong);
    border-radius: 50%;
    animation: cc-icon-breath 2s ease-in-out infinite;
}

.cc-progress-icon--check {
    color: var(--cc-success);
    animation: cc-icon-pop 0.4s var(--cc-ease-bounce);
}

.cc-progress-icon--alert {
    background: color-mix(in srgb, var(--cc-danger-soft) 82%, var(--cc-card-surface));
    border-radius: 50%;
    color: var(--cc-danger);
}

@keyframes cc-icon-breath {
    0%, 100% {
        transform: scale(1);
        opacity: 0.8;
    }
    50% {
        transform: scale(1.15);
        opacity: 1;
    }
}

@keyframes cc-icon-pop {
    0% {
        transform: scale(0);
        opacity: 0;
    }
    60% {
        transform: scale(1.2);
    }
    100% {
        transform: scale(1);
        opacity: 1;
    }
}

/* Running state message animation */
.cc-run-progress.is-running .cc-run-progress__eyebrow {
    animation: cc-fade-in 0.3s var(--cc-ease-gentle);
}

.cc-run-progress.is-running .cc-run-progress__state-chip {
    animation: cc-progress-chip-pulse 1.95s ease-in-out infinite;
}

.cc-run-progress.is-running .cc-run-progress__state-chip::before {
    animation: cc-progress-chip-dot-pulse 1.95s ease-in-out infinite;
}

/* Complete state - success feel */
.cc-run-progress.is-complete .cc-run-progress__eyebrow {
    color: var(--cc-success);
    animation: cc-fade-in 0.4s var(--cc-ease-smooth);
}

/* Error state - gentle reminder */
.cc-run-progress.is-error .cc-run-progress__eyebrow {
    color: var(--cc-warning);
}

.cc-action-band__orb--primary {
    animation: cc-orb-drift 9s var(--cc-ease-smooth) infinite;
}

.cc-action-band__orb--secondary {
    animation: cc-orb-drift 11s var(--cc-ease-smooth) infinite reverse;
}

.st-key-cc-action-band :is(.stButton, .stFormSubmitButton) > button:is([kind="primary"], [kind="primaryFormSubmit"]):not(:disabled) {
    animation: cc-action-band-button-glow 3.8s ease-in-out infinite;
}

.cc-action-band__launchline {
    animation: cc-launchline-glow 3.8s ease-in-out infinite;
}

.cc-action-band__title {
    animation: cc-action-band-title-glow 3.8s ease-in-out infinite;
}

.cc-action-band__body {
    animation: cc-action-band-body-glow 3.8s ease-in-out infinite;
}

.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .cc-action-band__orb--primary,
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .cc-action-band__orb--secondary,
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .cc-action-band__launchline,
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .cc-action-band__title,
.st-key-cc-setup-shell:has(.cc-setup-shell-lock-state) .cc-action-band__body {
    animation: none !important;
}

.cc-run-progress-bar.is-running .cc-run-progress-bar__flare {
    animation: cc-progress-flare 1.4s var(--cc-ease-smooth) infinite;
}

.cc-run-progress-bar.is-running .cc-run-progress-bar__fill::before {
    opacity: 1;
    animation: cc-progress-sheen-sweep 2.35s var(--cc-ease-smooth) infinite;
}

.cc-run-progress-bar.is-running .cc-run-progress-bar__fill::after {
    opacity: 1;
    animation: cc-progress-edge-breathe 1.8s ease-in-out infinite;
}

.cc-run-progress-bar.is-complete .cc-run-progress-bar__flare,
.cc-run-progress-bar.is-error .cc-run-progress-bar__flare {
    animation: none;
    opacity: 0.5;
}

.cc-run-progress-bar.is-complete .cc-run-progress-bar__fill::before {
    opacity: 1;
    animation: cc-progress-finish-sweep 0.9s var(--cc-ease-smooth) 1 both;
}

.cc-run-progress-bar.is-complete .cc-run-progress-bar__fill::after,
.cc-run-progress-bar.is-error .cc-run-progress-bar__fill::before,
.cc-run-progress-bar.is-error .cc-run-progress-bar__fill::after {
    animation: none;
    opacity: 0;
}

@keyframes cc-fade-in {
    from {
        opacity: 0;
    }
    to {
        opacity: 1;
    }
}

.cc-metric-grid {
    display: grid;
    gap: var(--cc-space-md);
}

/* ==========================================================================
   Progress During Run: Alive Progress Bar
   Shimmer + pulse for engaged waiting experience
   ========================================================================== */

/* ==========================================================================
   Success State: Subtle Celebration
   Gentle pulse, not fireworks - calm achievement feeling
   ========================================================================== */

@keyframes cc-success-check {
    0% {
        stroke-dashoffset: 100;
    }
    100% {
        stroke-dashoffset: 0;
    }
}

@keyframes cc-success-fade-in {
    0% {
        opacity: 0;
        transform: scale3d(0.9, 0.9, 1);
    }
    60% {
        transform: scale3d(1.02, 1.02, 1);
    }
    100% {
        opacity: 1;
        transform: scale3d(1, 1, 1);
    }
}

@keyframes cc-role-feedback-arrive {
    0% {
        opacity: 0;
        transform: translate3d(0, 0.24rem, 0) scale3d(0.985, 0.985, 1);
    }
    100% {
        opacity: 1;
        transform: translate3d(0, 0, 0) scale3d(1, 1, 1);
    }
}

@keyframes cc-role-feedback-check-reveal {
    0% {
        opacity: 0;
        transform: scale3d(0.72, 0.72, 1);
    }
    100% {
        opacity: 1;
        transform: scale3d(1, 1, 1);
    }
}

.cc-run-progress.is-complete .cc-run-progress__eyebrow {
    animation: cc-success-fade-in 0.5s var(--cc-ease-smooth);
    color: var(--cc-success);
}

/* Success checkmark SVG animation */
.cc-success-checkmark {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 24px;
    height: 24px;
    margin-right: 8px;
    vertical-align: middle;
}

.cc-success-checkmark svg {
    width: 100%;
    height: 100%;
}

.cc-success-checkmark svg path {
    stroke-dasharray: 100;
    stroke-dashoffset: 100;
    animation: cc-success-check 0.6s var(--cc-ease-smooth) 0.2s forwards;
}

.st-key-role-input-stack .cc-role-input-feedback__message--success {
    animation: cc-role-feedback-arrive 0.34s var(--cc-ease-smooth);
}

.st-key-role-input-stack .cc-role-input-feedback__message--success .cc-role-input-feedback__success-badge svg {
    animation: cc-role-feedback-check-reveal 0.28s var(--cc-ease-smooth) 0.06s both;
    transform-origin: center center;
}

/* ==========================================================================
   Card Interactions: Satisfying Micro-Interactions
   Hover/click effects for questions, issues, STAR cards
   ========================================================================== */

.cc-question,
.cc-issue-card,
.cc-star-card,
.cc-match-card,
.cc-finding-dossier,
.cc-finding-card {
    transition:
        box-shadow var(--cc-duration-fast) var(--cc-ease-out),
        transform var(--cc-duration-fast) var(--cc-ease-out),
        border-color var(--cc-duration-fast) var(--cc-ease-out),
        background-color var(--cc-duration-fast) var(--cc-ease-out);
    transform-origin: center center;
    backface-visibility: hidden;
}

.cc-question:hover,
.cc-issue-card:hover,
.cc-star-card:hover,
.cc-match-card:hover,
.cc-finding-dossier:hover,
.cc-finding-card:hover {
    transform: translate3d(0, -3px, 0);
    box-shadow: var(--cc-shadow-card-hover);
}

.cc-question:active,
.cc-issue-card:active,
.cc-star-card:active,
.cc-match-card:active,
.cc-finding-dossier:active,
.cc-finding-card:active {
    transform: translate3d(0, -1px, 0);
    transition-duration: 80ms;
}

/* Focus states for accessibility */
/* ==========================================================================
   Button Hover States
   ========================================================================== */

.stButton > button,
.stDownloadButton > button {
    transition:
        background-color var(--cc-duration-fast) var(--cc-ease-out),
        border-color var(--cc-duration-fast) var(--cc-ease-out),
        transform var(--cc-duration-fast) var(--cc-ease-out),
        box-shadow var(--cc-duration-fast) var(--cc-ease-out);
}

.stButton > button:hover:not(:disabled),
.stButton > button[kind="secondary"]:hover:not(:disabled),
.stDownloadButton > button:hover:not(:disabled) {
    transform: translate3d(0, -2px, 0);
}

.stButton > button:active,
.stButton > button[kind="secondary"]:active,
.stDownloadButton > button:active {
    transform: translate3d(0, 0, 0);
    transition-duration: 80ms;
}

/* Primary button hover */
.stButton > button[kind="primary"],
.stDownloadButton > button[kind="secondary"],
.st-key-cc-export-review-download .stDownloadButton > button[kind="secondary"] {
    position: relative;
}

.stButton > button[kind="primary"]:hover:not(:disabled),
.stDownloadButton > button:hover:not(:disabled),
.st-key-cc-export-review-download .stDownloadButton > button[kind="secondary"]:hover:not(:disabled) {
    box-shadow:
        0 6px 16px rgba(47, 42, 36, 0.14),
        0 2px 4px rgba(47, 42, 36, 0.08);
}

/* ==========================================================================
   Focus States
   ========================================================================== */

.stButton > button:focus-visible,
.stDownloadButton > button:focus-visible,
.st-key-cc-export-review-download .stDownloadButton > button:focus-visible,
.stTextInput > div > div > input:focus,
.stTextArea > div > textarea:focus {
    outline: 2px solid var(--cc-accent);
    outline-offset: 2px;
    transition: outline-offset 80ms var(--cc-ease-out);
}

/* ==========================================================================
   Interactive Element Transitions
   ========================================================================== */

.stExpander {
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
    transition:
        background-color var(--cc-duration-fast) var(--cc-ease-out),
        border-color var(--cc-duration-fast) var(--cc-ease-out),
        box-shadow var(--cc-duration-fast) var(--cc-ease-out),
        color var(--cc-duration-fast) var(--cc-ease-out);
}

[class*="st-key-star-hint-expander-"] .stExpander > details > summary:hover,
[class*="st-key-star-hint-expander-"] .stExpander > details[open] > summary,
.st-key-cc-artifacts-region .stExpander > details > summary:hover,
.st-key-cc-artifacts-region .stExpander > details[open] > summary {
    background: var(--cc-premium-hover-surface) !important;
    background-image: var(--cc-premium-hover-surface) !important;
    border-color: var(--cc-premium-hover-border) !important;
    box-shadow: var(--cc-premium-hover-shadow) !important;
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong)) !important;
}

[class*="st-key-cc-profile-evidence"] .stExpander > details > summary:hover,
[class*="st-key-cc-profile-evidence"] .stExpander > details[open] > summary,
.stExpander:has(.st-key-cc-setup-shell) > details > summary:hover,
.stExpander:has(.st-key-cc-setup-shell) > details[open] > summary {
    background: var(--cc-premium-hover-surface) !important;
    background-image: var(--cc-premium-hover-surface) !important;
    border-color: var(--cc-premium-hover-border) !important;
    box-shadow: var(--cc-premium-hover-shadow) !important;
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong)) !important;
}

/* Tag animations */
.cc-tag {
    transition:
        background-color var(--cc-duration-fast) var(--cc-ease-out),
        transform var(--cc-duration-fast) var(--cc-ease-out);
}

.cc-tag:hover {
    transform: translate3d(0, -2px, 0);
}

/* Expander smooth open/close */
.stExpander[aria-expanded="true"] > div:first-child {
    animation: cc-fade-in 0.3s var(--cc-ease-gentle);
}

/* ==========================================================================
   Reduced Motion Support
   ========================================================================== */

@media (prefers-reduced-motion: reduce) {
    *,
    *::before,
    *::after {
        animation-duration: 0.01ms !important;
        animation-iteration-count: 1 !important;
        transition-duration: 0.01ms !important;
    }

}
"""
