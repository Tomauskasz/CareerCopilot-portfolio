"""CSS custom properties (theme tokens) for CareerCopilot UI."""

THEME_CSS_VARIABLES = """
:root {
    --cc-body-font:
        "Aptos", "Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", sans-serif;
    --cc-display-font:
        "Iowan Old Style", "Palatino Linotype", "Book Antiqua", Georgia, serif;
    --cc-text-caption: 0.75rem;
    --cc-text-meta: 0.875rem;
    --cc-text-body: 1rem;
    --cc-text-label: 0.75rem;
    --cc-text-subtle: 0.8125rem;
    --cc-text-body-lg: 1.0625rem;
    --cc-text-lead: 1.1875rem;
    --cc-text-subtitle: 1.375rem;
    --cc-text-title: 1.625rem;
    --cc-text-heading: 2rem;
    --cc-text-display: 3.15rem;
    --cc-leading-tight: 1.05;
    --cc-leading-snug: 1.2;
    --cc-leading-body: 1.65;
    --cc-leading-loose: 1.72;
    --cc-tracking-tight: -0.045em;
    --cc-tracking-heading: -0.032em;
    --cc-tracking-label: 0.08em;
    --cc-weight-regular: 400;
    --cc-weight-medium: 500;
    --cc-weight-semibold: 600;
    --cc-weight-bold: 700;
    --cc-measure-body: 66ch;
    --cc-measure-compact: 58ch;
    --cc-measure-card: 62ch;
    --cc-measure-meta: 44ch;
    --cc-space-2xs: clamp(0.3rem, 0.28rem + 0.08vw, 0.42rem);
    --cc-space-xs: clamp(0.5rem, 0.45rem + 0.14vw, 0.68rem);
    --cc-space-sm: clamp(0.8rem, 0.72rem + 0.28vw, 1.1rem);
    --cc-space-md: clamp(1.15rem, 1.05rem + 0.42vw, 1.45rem);
    --cc-space-lg: clamp(1.6rem, 1.4rem + 0.72vw, 2.15rem);
    --cc-space-xl: clamp(2.1rem, 1.85rem + 0.95vw, 2.9rem);
    --cc-space-2xl: clamp(2.9rem, 2.45rem + 1.4vw, 3.85rem);
    --cc-space-3xl: clamp(3.9rem, 3.3rem + 2vw, 5.4rem);
    --cc-space-section: clamp(3.6rem, 3.05rem + 1.7vw, 5.4rem);
    --cc-shell-gap: calc(var(--cc-space-xl) + var(--cc-space-xs));
    --cc-shell-gap-tight: calc(var(--cc-space-lg) + var(--cc-space-xs));
    --cc-shell-padding: calc(var(--cc-space-md) + var(--cc-space-2xs));
    --cc-shell-padding-compact: var(--cc-space-md);
    --cc-bg: #f8f1e7;
    --cc-bg-soft: #efe3d5;
    --cc-bg-highlight: #fdf7ef;
    --cc-surface: #fbf4eb;
    --cc-card-surface: #fffdfa;
    --cc-surface-muted: #ede3d7;
    --cc-surface-warm: #f4eadf;
    --cc-border: #d8c8b7;
    --cc-border-strong: #bda38d;
    --cc-text: #2a241c;
    --cc-muted: #625a4d;
    --cc-accent: #495745;
    --cc-accent-soft: color-mix(in srgb, var(--cc-accent) 18%, var(--cc-surface));
    --cc-secondary: #6a537d;
    --cc-secondary-soft: color-mix(in srgb, var(--cc-secondary) 19%, var(--cc-surface));
    --cc-secondary-text: #4b3e57;
    --cc-success: #315b45;
    --cc-success-soft: color-mix(in srgb, var(--cc-success) 21%, var(--cc-surface));
    --cc-warning: #966126;
    --cc-warning-soft: color-mix(in srgb, var(--cc-warning) 22%, var(--cc-surface));
    --cc-danger: #8d4d5a;
    --cc-danger-soft: color-mix(in srgb, var(--cc-danger) 21%, var(--cc-surface));
    --cc-info: #4a6874;
    --cc-info-soft: color-mix(in srgb, var(--cc-info) 20%, var(--cc-surface));
    --cc-info-text: #39515a;
    --cc-accent-strong: #394237;
    --cc-accent-lift: #5d6a58;
    --cc-before-soft: #fcf8f3;
    --cc-after-soft: #eef6f1;
    --cc-on-accent: #faf6f0;
    --cc-on-surface: #f8f1e8;
    --cc-disabled-bg: #e7dbce;
    --cc-disabled-text: #7a7066;
    --cc-line-soft: color-mix(in srgb, var(--cc-text) 8%, transparent);
    --cc-line-accent: color-mix(in srgb, var(--cc-accent) 20%, transparent);
    --cc-line-accent-strong: color-mix(in srgb, var(--cc-accent-strong) 34%, transparent);
    --cc-line-secondary: color-mix(in srgb, var(--cc-secondary) 24%, transparent);
    --cc-line-success: color-mix(in srgb, var(--cc-success) 24%, transparent);
    --cc-line-info: color-mix(in srgb, var(--cc-info) 22%, transparent);
    --cc-line-warning: color-mix(in srgb, var(--cc-warning) 24%, transparent);
    --cc-line-danger: color-mix(in srgb, var(--cc-danger) 24%, transparent);
    --cc-shell-surface: color-mix(in srgb, var(--cc-card-surface) 84%, var(--cc-bg-highlight));
    --cc-shell-surface-muted: color-mix(in srgb, var(--cc-surface-muted) 88%, var(--cc-card-surface));
    --cc-shell-surface-warm: color-mix(in srgb, var(--cc-warning-soft) 64%, var(--cc-shell-surface-muted));
    --cc-shell-surface-accent: color-mix(in srgb, var(--cc-accent-soft) 68%, var(--cc-shell-surface));
    --cc-shell-surface-secondary: color-mix(in srgb, var(--cc-secondary-soft) 68%, var(--cc-shell-surface));
    --cc-shell-surface-info: color-mix(in srgb, var(--cc-info-soft) 70%, var(--cc-shell-surface));
    --cc-shell-surface-success: color-mix(in srgb, var(--cc-success-soft) 72%, var(--cc-shell-surface));
    --cc-shell-surface-warning: color-mix(in srgb, var(--cc-warning-soft) 74%, var(--cc-shell-surface));
    --cc-shell-surface-danger: color-mix(in srgb, var(--cc-danger-soft) 74%, var(--cc-shell-surface));
    --cc-shell-border: var(--cc-line-soft);
    --cc-shell-border-strong: color-mix(in srgb, var(--cc-border-strong) 72%, var(--cc-border));
    --cc-control-surface: color-mix(in srgb, var(--cc-secondary-soft) 46%, var(--cc-card-surface));
    --cc-control-surface-strong: color-mix(in srgb, var(--cc-accent-soft) 42%, var(--cc-card-surface));
    --cc-control-border: color-mix(in srgb, var(--cc-accent) 20%, transparent);
    --cc-control-pill-border: color-mix(in srgb, var(--cc-text) 8%, transparent);
    --cc-control-pill-hover-surface: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-secondary-soft) 56%, white) 0%,
        color-mix(in srgb, var(--cc-accent-soft) 28%, var(--cc-card-surface)) 100%
    );
    --cc-control-pill-hover-border: color-mix(in srgb, var(--cc-secondary) 26%, var(--cc-border));
    --cc-control-pill-selected-surface: linear-gradient(
        135deg,
        color-mix(in srgb, var(--cc-warning) 36%, var(--cc-accent-strong)) 0%,
        color-mix(in srgb, var(--cc-warning) 18%, var(--cc-secondary)) 100%
    );
    --cc-control-pill-selected-border: color-mix(in srgb, var(--cc-warning) 26%, var(--cc-accent-strong));
    --cc-control-hover-surface: linear-gradient(
        180deg,
        color-mix(in srgb, white 72%, var(--cc-secondary-soft)) 0%,
        color-mix(in srgb, var(--cc-card-surface) 68%, var(--cc-secondary-soft)) 100%
    );
    --cc-control-hover-border: color-mix(in srgb, var(--cc-accent-strong) 46%, var(--cc-border));
    --cc-control-hover-shadow:
        0 12px 24px -18px color-mix(in srgb, var(--cc-accent-strong) 30%, transparent),
        0 2px 8px -6px color-mix(in srgb, var(--cc-warning) 18%, transparent);
    --cc-result-card-surface: color-mix(in srgb, var(--cc-card-surface) 78%, var(--cc-shell-surface-secondary));
    --cc-result-card-surface-soft: color-mix(in srgb, var(--cc-card-surface) 80%, var(--cc-shell-surface-accent));
    --cc-result-card-surface-good: color-mix(in srgb, var(--cc-card-surface) 74%, var(--cc-shell-surface-success));
    --cc-result-card-surface-warn: color-mix(in srgb, var(--cc-card-surface) 74%, var(--cc-shell-surface-warning));
    --cc-result-card-surface-risk: color-mix(in srgb, var(--cc-card-surface) 72%, var(--cc-shell-surface-danger));
    --cc-guidance-surface-advice: color-mix(in srgb, var(--cc-secondary-soft) 56%, var(--cc-card-surface));
    --cc-guidance-surface-support: color-mix(in srgb, var(--cc-success-soft) 62%, var(--cc-card-surface));
    --cc-guidance-surface-warn: color-mix(in srgb, var(--cc-danger-soft) 56%, var(--cc-warning-soft));
    --cc-guidance-border-advice: color-mix(in srgb, var(--cc-secondary) 24%, var(--cc-border));
    --cc-guidance-border-support: color-mix(in srgb, var(--cc-success) 28%, var(--cc-border));
    --cc-guidance-border-warn: color-mix(in srgb, var(--cc-danger) 28%, var(--cc-warning));
    --cc-guidance-surface-rewrite: color-mix(in srgb, var(--cc-shell-surface-accent) 72%, var(--cc-card-surface));
    --cc-guidance-surface-rewrite-item: color-mix(in srgb, white 76%, var(--cc-shell-surface-secondary));
    --cc-guidance-surface-rewrite-warn: color-mix(in srgb, var(--cc-secondary-soft) 76%, var(--cc-warning-soft));
    --cc-guidance-surface-rewrite-warn-item: color-mix(in srgb, white 80%, var(--cc-secondary-soft));
    --cc-contact-card-surface: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-card-surface) 86%, var(--cc-success-soft)) 0%,
        color-mix(in srgb, var(--cc-card-surface) 84%, var(--cc-shell-surface-secondary)) 100%
    );
    --cc-alert-surface: color-mix(in srgb, var(--cc-shell-surface-secondary) 66%, var(--cc-card-surface));
    --cc-alert-border: color-mix(in srgb, var(--cc-secondary) 22%, var(--cc-border));
    --cc-alert-icon: color-mix(in srgb, var(--cc-secondary-text) 84%, var(--cc-accent-strong));
    --cc-uploader-surface: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-shell-surface-secondary) 72%, white) 0%,
        color-mix(in srgb, var(--cc-shell-surface-accent) 66%, var(--cc-card-surface)) 100%
    );
    --cc-uploader-border: color-mix(in srgb, var(--cc-secondary) 26%, var(--cc-border-strong));
    --cc-uploader-hover-surface: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-shell-surface-warning) 68%, white) 0%,
        color-mix(in srgb, var(--cc-shell-surface-secondary) 72%, var(--cc-card-surface)) 100%
    );
    --cc-uploader-hover-border: color-mix(in srgb, var(--cc-warning) 28%, var(--cc-border-strong));
    --cc-artifact-source-surface: color-mix(in srgb, var(--cc-shell-surface-secondary) 48%, var(--cc-card-surface));
    --cc-artifact-preview-surface: color-mix(in srgb, var(--cc-shell-surface-accent) 40%, var(--cc-surface-muted));
    --cc-profile-evidence-summary-surface: color-mix(in srgb, var(--cc-shell-surface-info) 54%, var(--cc-card-surface));
    --cc-profile-evidence-summary-border: color-mix(in srgb, var(--cc-info) 18%, var(--cc-border));
    --cc-feedback-surface-hint: color-mix(in srgb, var(--cc-shell-surface-secondary) 42%, var(--cc-card-surface));
    --cc-feedback-surface-success: color-mix(in srgb, var(--cc-shell-surface-success) 48%, var(--cc-card-surface));
    --cc-feedback-surface-error: color-mix(in srgb, var(--cc-danger-soft) 34%, var(--cc-card-surface));
    --cc-feedback-border-hint: color-mix(in srgb, var(--cc-secondary) 18%, var(--cc-border));
    --cc-feedback-border-success: color-mix(in srgb, var(--cc-success) 20%, var(--cc-border));
    --cc-feedback-border-error: color-mix(in srgb, var(--cc-danger) 20%, var(--cc-border));
    --cc-priority-surface: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-shell-surface-warning) 78%, white) 0%,
        color-mix(in srgb, var(--cc-shell-surface-secondary) 54%, var(--cc-card-surface)) 100%
    );
    --cc-question-surface: color-mix(in srgb, var(--cc-shell-surface-secondary) 54%, var(--cc-card-surface));
    --cc-star-surface: color-mix(in srgb, var(--cc-shell-surface-info) 54%, var(--cc-card-surface));
    --cc-match-surface: color-mix(in srgb, var(--cc-shell-surface-accent) 54%, var(--cc-card-surface));
    --cc-match-surface-good: color-mix(in srgb, var(--cc-shell-surface-success) 58%, var(--cc-card-surface));
    --cc-match-surface-warn: color-mix(in srgb, var(--cc-shell-surface-warning) 58%, var(--cc-card-surface));
    --cc-match-surface-danger: color-mix(in srgb, var(--cc-shell-surface-danger) 54%, var(--cc-card-surface));
    --cc-subsection-heading-rule: linear-gradient(
        90deg,
        color-mix(in srgb, var(--cc-secondary) 82%, var(--cc-accent)) 0%,
        color-mix(in srgb, var(--cc-accent) 58%, var(--cc-info)) 100%
    );
    --cc-result-card-border: color-mix(in srgb, var(--cc-text) 6%, transparent);
    --cc-result-card-border-strong: color-mix(in srgb, var(--cc-text) 14%, transparent);
    --cc-result-card-padding: var(--cc-space-md);
    --cc-result-card-shadow: var(--cc-shadow-card);
    --cc-launch-surface: linear-gradient(
        145deg,
        color-mix(in srgb, var(--cc-card-surface) 74%, var(--cc-warning-soft)) 0%,
        color-mix(in srgb, var(--cc-card-surface) 68%, var(--cc-accent-soft)) 52%,
        color-mix(in srgb, var(--cc-card-surface) 74%, var(--cc-secondary-soft)) 100%
    );
    --cc-launch-surface-ready: linear-gradient(
        145deg,
        color-mix(in srgb, var(--cc-card-surface) 74%, var(--cc-success-soft)) 0%,
        color-mix(in srgb, var(--cc-card-surface) 72%, var(--cc-accent-soft)) 58%,
        color-mix(in srgb, var(--cc-card-surface) 80%, var(--cc-secondary-soft)) 100%
    );
    --cc-launch-surface-pending: linear-gradient(
        145deg,
        color-mix(in srgb, var(--cc-card-surface) 72%, var(--cc-warning-soft)) 0%,
        color-mix(in srgb, var(--cc-card-surface) 78%, var(--cc-secondary-soft)) 100%
    );
    --cc-launch-border: color-mix(in srgb, var(--cc-accent) 18%, var(--cc-border));
    --cc-launch-shadow: 0 18px 42px rgba(42, 36, 28, 0.1);
    --cc-progress-track-surface: color-mix(in srgb, var(--cc-accent-soft) 18%, var(--cc-surface));
    --cc-progress-track-line: color-mix(in srgb, var(--cc-accent) 16%, transparent);
    --cc-progress-surface-running: linear-gradient(
        135deg,
        color-mix(in srgb, var(--cc-shell-surface-info) 86%, white) 0%,
        color-mix(in srgb, var(--cc-shell-surface-accent) 72%, var(--cc-surface)) 100%
    );
    --cc-progress-surface-complete: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-shell-surface-success) 88%, white) 0%,
        var(--cc-surface) 100%
    );
    --cc-progress-surface-error: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-danger-soft) 72%, white) 0%,
        var(--cc-surface) 100%
    );
    --cc-progress-fill: linear-gradient(
        90deg,
        color-mix(in srgb, var(--cc-accent) 88%, var(--cc-accent-strong)) 0%,
        color-mix(in srgb, var(--cc-secondary) 48%, var(--cc-accent)) 55%,
        color-mix(in srgb, var(--cc-warning) 34%, var(--cc-secondary)) 100%
    );
    --cc-progress-fill-complete: linear-gradient(
        90deg,
        color-mix(in srgb, var(--cc-success) 82%, var(--cc-accent)) 0%,
        color-mix(in srgb, var(--cc-info) 22%, var(--cc-success)) 100%
    );
    --cc-progress-fill-error: linear-gradient(
        90deg,
        color-mix(in srgb, var(--cc-danger) 82%, var(--cc-warning)) 0%,
        color-mix(in srgb, var(--cc-danger) 94%, var(--cc-accent-strong)) 100%
    );
    --cc-progress-sheen: linear-gradient(
        90deg,
        transparent 0%,
        color-mix(in srgb, white 72%, transparent) 48%,
        transparent 100%
    );
    --cc-exceptional: var(--cc-accent-strong);
    --cc-exceptional-soft: color-mix(in srgb, var(--cc-warning) 20%, var(--cc-surface));
    --cc-exceptional-gradient: linear-gradient(135deg, color-mix(in srgb, var(--cc-warning-soft) 88%, var(--cc-card-surface)) 0%, color-mix(in srgb, var(--cc-warning-soft) 54%, white) 100%);
    --cc-exceptional-text: var(--cc-accent-strong);
    --cc-exceptional-border: color-mix(in srgb, var(--cc-warning) 34%, var(--cc-border));
    --cc-poor: color-mix(in srgb, var(--cc-danger) 82%, var(--cc-warning));
    --cc-poor-soft: color-mix(in srgb, var(--cc-danger-soft) 72%, var(--cc-warning-soft));
    --cc-concerns: color-mix(in srgb, var(--cc-warning) 78%, var(--cc-danger));
    --cc-concerns-soft: color-mix(in srgb, var(--cc-warning-soft) 68%, var(--cc-danger-soft));
    --cc-block: color-mix(in srgb, var(--cc-danger) 92%, black);
    --cc-block-soft: color-mix(in srgb, var(--cc-danger-soft) 82%, var(--cc-card-surface));
    --cc-radius-sm: 14px;
    --cc-radius-md: 16px;
    --cc-radius-lg: 18px;
    --cc-radius-xl: 20px;
    --cc-radius-2xl: 24px;
    --cc-radius-pill: 999px;
    --cc-shell-radius: var(--cc-radius-lg);
    --cc-ease-out: cubic-bezier(0.22, 1, 0.36, 1);
    --cc-ease-bounce: cubic-bezier(0.34, 1.56, 0.64, 1);
    --cc-duration-fast: 160ms;
    --cc-duration-enter: 320ms;
    --cc-duration-slow: 480ms;
    --cc-shadow-sm: 0 2px 8px rgba(42, 36, 28, 0.06);
    --cc-shadow-md: 0 8px 24px rgba(42, 36, 28, 0.09);
    --cc-shadow-lg: 0 16px 48px rgba(42, 36, 28, 0.12);
    --cc-shadow-xl: 0 28px 60px rgba(42, 36, 28, 0.16);
    --cc-shadow-panel: 0 12px 32px rgba(42, 36, 28, 0.08);
    --cc-shadow-elevated: 0 20px 50px rgba(42, 36, 28, 0.14);
    --cc-shadow-card: 0 10px 28px rgba(42, 36, 28, 0.07), 0 2px 8px rgba(42, 36, 28, 0.04);
    --cc-shadow-card-hover: 0 18px 40px rgba(42, 36, 28, 0.12), 0 4px 12px rgba(42, 36, 28, 0.06);
    --cc-shell-shadow: var(--cc-shadow-sm);
    --cc-disabled-opacity: 0.25;
    --cc-premium-hover-surface: linear-gradient(
        180deg,
        rgba(255, 255, 255, 0.92) 0%,
        color-mix(in srgb, var(--cc-surface-muted) 88%, white) 100%
    );
    --cc-premium-hover-border: color-mix(in srgb, var(--cc-accent-strong) 42%, var(--cc-border-strong));
    --cc-premium-hover-shadow: 0 10px 24px -14px color-mix(in srgb, var(--cc-accent-strong) 32%, transparent);
    --cc-expander-surface: color-mix(in srgb, var(--cc-shell-surface-secondary) 36%, var(--cc-card-surface));
    --cc-expander-hover-surface: color-mix(in srgb, var(--cc-shell-surface-accent) 52%, var(--cc-card-surface));
    --cc-export-surface: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-shell-surface-secondary) 56%, white) 0%,
        color-mix(in srgb, var(--cc-shell-surface-accent) 48%, var(--cc-card-surface)) 100%
    );
}
"""
