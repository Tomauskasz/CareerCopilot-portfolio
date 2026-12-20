"""Evidence block CSS for CareerCopilot UI (questions, cards, copy blocks, letter docs)."""

EVIDENCE_CSS = (
    """
.cc-question,
.cc-match-card,
.cc-copy-block,
.cc-letter-doc {
    border-radius: var(--cc-radius-lg);
}

.cc-question,
.cc-match-card,
.cc-copy-block,
.cc-letter-doc {
    overflow: hidden;
    position: relative;
}

"""
    """
/* Cover Letter Header */
.cc-letter-header {
    align-items: center;
    display: flex;
    gap: var(--cc-space-sm);
    margin-bottom: var(--cc-space-sm);
}

.cc-letter-header__chip {
    border-radius: var(--cc-radius-pill);
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: var(--cc-tracking-label);
    padding: var(--cc-space-2xs) var(--cc-space-sm);
    text-transform: uppercase;
}

.cc-letter-header__chip--formal {
    background: var(--cc-accent-soft);
    color: var(--cc-accent-strong);
}

.cc-letter-header__chip--concise {
    background: var(--cc-secondary-soft);
    color: var(--cc-secondary-text);
}

.cc-letter-header__chip--tech_focused {
    background: var(--cc-info-soft);
    color: var(--cc-info-text);
}

.cc-letter-header__label {
    color: var(--cc-muted);
    font-size: var(--cc-text-meta);
    font-weight: var(--cc-weight-medium);
}

.cc-unsupported-inline {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 90%, transparent) 0%,
        color-mix(in srgb, var(--cc-danger-soft) 78%, white) 100%
    );
    border-bottom: 2px solid color-mix(in srgb, var(--cc-danger) 72%, var(--cc-warning));
    border-radius: 0.2rem;
    box-shadow: inset 0 -0.08rem 0 color-mix(in srgb, var(--cc-danger-soft) 74%, transparent);
    color: color-mix(in srgb, var(--cc-danger) 92%, var(--cc-accent-strong));
    font-weight: var(--cc-weight-semibold);
    padding: 0 0.14rem;
}

/* Priority Changes */
.cc-priority-changes {
    background: var(--cc-priority-surface);
    border: 1px solid color-mix(in srgb, var(--cc-warning) 20%, var(--cc-result-card-border-strong));
    border-radius: var(--cc-radius-xl);
    box-shadow: var(--cc-result-card-shadow);
    margin-bottom: var(--cc-space-md);
    overflow: hidden;
    position: relative;
}

.cc-priority-changes::before {
    background: linear-gradient(90deg, color-mix(in srgb, var(--cc-warning) 78%, var(--cc-accent)) 0%, color-mix(in srgb, var(--cc-accent) 86%, var(--cc-secondary)) 100%);
    content: "";
    height: 0.28rem;
    inset: 0 0 auto;
    position: absolute;
}

.cc-priority-changes__header {
    align-items: center;
    display: flex;
    gap: var(--cc-space-sm);
    padding: var(--cc-space-md) var(--cc-space-md) var(--cc-space-sm);
}

.cc-priority-changes__badge {
    background: color-mix(in srgb, var(--cc-warning-soft) 82%, white);
    border-radius: var(--cc-radius-pill);
    color: color-mix(in srgb, var(--cc-warning) 92%, var(--cc-accent-strong));
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: var(--cc-tracking-label);
    padding: var(--cc-space-2xs) var(--cc-space-sm);
    text-transform: uppercase;
}

.cc-priority-changes__title {
    color: var(--cc-text);
    font-family: var(--cc-display-font);
    font-size: var(--cc-text-body);
    font-weight: var(--cc-weight-semibold);
    margin: 0;
}

.cc-priority-changes__list {
    display: grid;
    gap: var(--cc-space-xs);
    margin: 0;
    padding: 0 var(--cc-space-md) var(--cc-space-md);
    padding-left: var(--cc-space-lg);
}

.cc-priority-changes__list li {
    color: var(--cc-text);
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
    margin: 0;
    max-width: none;
}

/* Question Category */
.cc-question-category {
    color: color-mix(in srgb, var(--cc-secondary-text) 92%, var(--cc-accent-strong));
    display: inline-flex;
    font-size: 0.8rem;
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.16em;
    line-height: 1;
    margin-bottom: var(--cc-space-xs);
    margin-top: var(--cc-space-md);
    padding: 0;
    text-transform: uppercase;
}

/* Guidance sections */
.cc-guidance {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 78%, var(--cc-guidance-surface-advice)) 0%,
        color-mix(in srgb, var(--cc-guidance-surface-advice) 96%, var(--cc-card-surface)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-guidance-border-advice) 88%, var(--cc-border));
    border-radius: var(--cc-radius-xl);
    box-shadow: 0 1rem 2.4rem color-mix(in srgb, var(--cc-secondary) 7%, transparent);
    display: grid;
    margin: 0 0 var(--cc-space-md);
    overflow: hidden;
    padding: var(--cc-result-card-padding);
    position: relative;
}

.cc-guidance::before {
    background: linear-gradient(180deg, color-mix(in srgb, var(--cc-secondary) 82%, var(--cc-accent)) 0%, var(--cc-secondary) 100%);
    border-radius: 999px;
    content: "";
    inset: var(--cc-space-md) auto var(--cc-space-md) 0;
    position: absolute;
    width: 0.32rem;
}

.cc-guidance--warn {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 84%, var(--cc-danger-soft)) 0%,
        color-mix(in srgb, var(--cc-guidance-surface-warn) 58%, var(--cc-danger-soft)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-danger) 26%, var(--cc-warning));
    box-shadow: 0 1rem 2.6rem color-mix(in srgb, var(--cc-danger) 12%, transparent);
}

.cc-guidance--warn::before {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-danger) 62%, var(--cc-warning)) 0%,
        color-mix(in srgb, var(--cc-danger) 88%, var(--cc-accent-strong)) 100%
    );
}

.cc-guidance--support {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 82%, var(--cc-guidance-surface-support)) 0%,
        color-mix(in srgb, var(--cc-guidance-surface-support) 92%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-success) 26%, var(--cc-border));
    box-shadow: 0 1rem 2.4rem color-mix(in srgb, var(--cc-success) 9%, transparent);
}

.cc-guidance--support::before {
    background: linear-gradient(180deg, color-mix(in srgb, var(--cc-success) 90%, var(--cc-accent)) 0%, var(--cc-success) 100%);
}

.cc-guidance--advice::before {
    background: linear-gradient(180deg, color-mix(in srgb, var(--cc-secondary) 84%, var(--cc-accent)) 0%, var(--cc-secondary) 100%);
}

.cc-guidance--center {
    justify-items: center;
    text-align: center;
}

.cc-guidance--center::before {
    height: 0.32rem;
    inset: 0 var(--cc-space-md) auto var(--cc-space-md);
    width: auto;
}

.cc-guidance--quiet {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 82%, var(--cc-shell-surface)) 0%,
        color-mix(in srgb, var(--cc-shell-surface) 94%, var(--cc-secondary-soft)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-secondary) 14%, var(--cc-border));
    gap: var(--cc-space-xs);
    margin-top: calc(var(--cc-space-xs) - var(--cc-space-2xs));
}

.cc-guidance--quiet::before {
    background: color-mix(in srgb, var(--cc-secondary) 50%, var(--cc-muted));
    opacity: 0.72;
    width: 0.22rem;
}

.cc-guidance--quiet.cc-guidance--warn {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 88%, var(--cc-danger-soft)) 0%,
        color-mix(in srgb, var(--cc-guidance-surface-warn) 34%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-danger) 22%, var(--cc-border));
}

.cc-guidance--quiet.cc-guidance--warn::before {
    background: color-mix(in srgb, var(--cc-danger) 62%, var(--cc-secondary));
}

.cc-guidance--quiet.cc-guidance--support {
    background: color-mix(in srgb, var(--cc-guidance-surface-support) 48%, var(--cc-card-surface));
    border-color: color-mix(in srgb, var(--cc-success) 20%, var(--cc-border));
}

.cc-guidance--quiet.cc-guidance--support::before {
    background: color-mix(in srgb, var(--cc-success) 76%, var(--cc-secondary));
}

.cc-guidance__header {
    display: grid;
    gap: 0.18rem;
    padding-left: var(--cc-space-sm);
}

.cc-guidance--center .cc-guidance__header {
    padding-left: 0;
}

.cc-guidance__eyebrow {
    color: var(--cc-secondary-text);
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.06em;
    line-height: 1.2;
    text-transform: none;
}

.cc-guidance--warn .cc-guidance__eyebrow {
    color: color-mix(in srgb, var(--cc-danger) 68%, var(--cc-secondary-text));
}

.cc-guidance--support .cc-guidance__eyebrow {
    color: color-mix(in srgb, var(--cc-success) 68%, var(--cc-secondary-text));
}

.cc-guidance .cc-guidance__title,
.cc-guidance h3.cc-guidance__title {
    color: var(--cc-text);
    font-family: var(--cc-body-font);
    font-size: clamp(1.02rem, 0.99rem + 0.14vw, 1.15rem);
    font-weight: var(--cc-weight-semibold);
    letter-spacing: -0.008em;
    line-height: 1.35;
    margin: 0;
}

.cc-guidance--quiet .cc-guidance__title {
    font-size: clamp(0.98rem, 0.96rem + 0.08vw, 1.05rem);
}

.cc-guidance--rewrite .cc-guidance__title,
.cc-guidance--rewrite h3.cc-guidance__title {
    font-size: clamp(1.01rem, 0.98rem + 0.12vw, 1.12rem);
}

.cc-guidance__list {
    display: grid;
    gap: var(--cc-space-xs);
    list-style: none;
    margin: 0;
    padding: 0 0 0 var(--cc-space-sm);
}

.cc-guidance__list li {
    color: var(--cc-text);
    font-size: var(--cc-text-body);
    font-weight: var(--cc-weight-medium);
    line-height: var(--cc-leading-body);
    margin: 0;
    max-width: none;
    padding-left: var(--cc-space-md);
    position: relative;
    text-align: left;
}

.cc-guidance--fit-points {
    width: 100%;
}

.cc-guidance--fit-points .cc-guidance__list li {
    text-align: justify;
}

.cc-guidance--quiet .cc-guidance__list li {
    color: color-mix(in srgb, var(--cc-text) 90%, var(--cc-muted));
    font-size: 0.975rem;
}

.cc-guidance--warn .cc-guidance__list li,
.cc-guidance--warn .cc-guidance__detail {
    color: color-mix(in srgb, var(--cc-text) 88%, var(--cc-danger));
}

.cc-guidance--support .cc-guidance__list li,
.cc-guidance--support .cc-guidance__detail {
    color: color-mix(in srgb, var(--cc-text) 90%, var(--cc-success));
}

.cc-guidance__list li::before {
    background: color-mix(in srgb, var(--cc-secondary) 84%, white);
    border-radius: 999px;
    box-shadow: 0 0 0 0.18rem color-mix(in srgb, var(--cc-secondary-soft) 64%, transparent);
    content: "";
    height: 0.5rem;
    left: 0;
    position: absolute;
    top: 0.53rem;
    width: 0.5rem;
}

.cc-guidance--warn .cc-guidance__list li::before {
    background: var(--cc-warning);
    box-shadow: 0 0 0 0.18rem color-mix(in srgb, var(--cc-warning-soft) 72%, transparent);
}

.cc-guidance--support .cc-guidance__list li::before {
    background: var(--cc-success);
    box-shadow: 0 0 0 0.18rem color-mix(in srgb, var(--cc-success-soft) 72%, transparent);
}

.cc-guidance--quiet .cc-guidance__list li::before {
    background: color-mix(in srgb, var(--cc-secondary) 58%, white);
    box-shadow: 0 0 0 0.14rem color-mix(in srgb, var(--cc-secondary-soft) 38%, transparent);
    height: 0.42rem;
    top: 0.58rem;
    width: 0.42rem;
}

.cc-guidance__tags {
    display: flex;
    flex-wrap: wrap;
    gap: var(--cc-space-xs);
    margin: 0;
    padding-left: var(--cc-space-sm);
}

.cc-guidance__details {
    display: grid;
    gap: var(--cc-space-xs);
    margin: 0;
    padding-left: var(--cc-space-sm);
}

.cc-guidance__detail {
    color: var(--cc-text);
    font-size: var(--cc-text-body);
    font-weight: var(--cc-weight-medium);
    line-height: var(--cc-leading-body);
    margin: 0;
    max-width: none;
}

.cc-contact-card {
    background: var(--cc-contact-card-surface);
    border: 1px solid color-mix(in srgb, var(--cc-success) 26%, var(--cc-border));
    border-radius: var(--cc-radius-2xl);
    box-shadow: 0 10px 24px rgba(47, 66, 56, 0.05);
    display: grid;
    gap: var(--cc-space-xs);
    overflow: hidden;
    padding: var(--cc-space-md) var(--cc-space-md) var(--cc-space-md) calc(var(--cc-space-md) + var(--cc-space-xs));
    position: relative;
    margin-bottom: var(--cc-space-md);
}

.cc-contact-card::before {
    background: linear-gradient(180deg, var(--cc-success) 0%, color-mix(in srgb, var(--cc-accent) 74%, var(--cc-success)) 100%);
    border-radius: 999px;
    content: "";
    inset: var(--cc-space-md) auto var(--cc-space-md) var(--cc-space-xs);
    position: absolute;
    width: 0.28rem;
}

.cc-contact-card__eyebrow {
    color: color-mix(in srgb, var(--cc-success) 74%, var(--cc-muted));
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: var(--cc-tracking-label);
    line-height: 1.2;
    text-transform: uppercase;
}

.cc-contact-card__title {
    color: var(--cc-text);
    font-family: var(--cc-display-font);
    font-size: clamp(1.18rem, 1.08rem + 0.2vw, 1.42rem);
    letter-spacing: var(--cc-tracking-heading);
    line-height: 1.08;
    margin: 0 0 var(--cc-space-xs) var(--cc-space-sm);
}

.cc-contact-card__body {
    display: grid;
    gap: var(--cc-space-sm);
}

.cc-contact-card__item {
    color: color-mix(in srgb, var(--cc-text) 94%, var(--cc-success));
    font-size: 0.94rem;
    font-weight: var(--cc-weight-semibold);
    line-height: 1.4;
    margin: 0;
    max-width: none;
    overflow-wrap: normal;
    word-break: normal;
}

.cc-guidance__tags--center {
    justify-content: center;
    padding-left: 0;
}

.cc-guidance .cc-tag {
    border-width: 1px;
    box-shadow: inset 0 1px 0 color-mix(in srgb, white 78%, transparent);
    font-size: 0.99rem;
    font-weight: var(--cc-weight-semibold);
    line-height: 1.4;
    padding: 0.62rem 1rem;
}

.cc-guidance--warn .cc-tag--marginal {
    background: linear-gradient(
        135deg,
        color-mix(in srgb, white 82%, var(--cc-danger-soft)) 0%,
        color-mix(in srgb, var(--cc-danger-soft) 84%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-danger) 44%, var(--cc-warning));
    color: color-mix(in srgb, var(--cc-danger) 94%, var(--cc-accent-strong));
    font-weight: var(--cc-weight-bold);
}

.cc-guidance--support .cc-tag--good {
    background: linear-gradient(
        135deg,
        color-mix(in srgb, white 82%, var(--cc-success-soft)) 0%,
        color-mix(in srgb, var(--cc-success-soft) 84%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-success) 40%, var(--cc-border));
    color: color-mix(in srgb, var(--cc-success) 92%, var(--cc-accent-strong));
}

.cc-guidance--advice .cc-tag--muted {
    background: linear-gradient(
        135deg,
        color-mix(in srgb, white 84%, var(--cc-secondary-soft)) 0%,
        color-mix(in srgb, var(--cc-secondary-soft) 82%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-secondary) 30%, var(--cc-border));
    color: color-mix(in srgb, var(--cc-secondary-text) 96%, var(--cc-muted));
}

.cc-question {
    background: var(--cc-question-surface);
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 16%, var(--cc-result-card-border));
    border-radius: var(--cc-radius-lg);
    box-shadow: var(--cc-result-card-shadow);
    display: grid;
    gap: var(--cc-space-xs);
    margin-bottom: var(--cc-space-sm);
    padding: var(--cc-space-md);
    position: relative;
}

.cc-question::before {
    background: linear-gradient(90deg, color-mix(in srgb, var(--cc-secondary) 88%, var(--cc-accent)) 0%, color-mix(in srgb, var(--cc-info) 62%, var(--cc-secondary)) 100%);
    content: "";
    height: 0.24rem;
    inset: 0 0 auto;
    position: absolute;
}

.cc-question__text {
    color: color-mix(in srgb, var(--cc-text) 96%, var(--cc-accent-strong));
    font-size: 1.04rem;
    font-weight: var(--cc-weight-semibold);
    line-height: 1.58;
    margin: 0;
    max-width: none;
}

.cc-question__rationale {
    color: color-mix(in srgb, var(--cc-muted) 88%, var(--cc-secondary-text));
    font-size: var(--cc-text-meta);
    line-height: var(--cc-leading-body);
    margin: 0;
    max-width: none;
}

/* STAR Grid */
.cc-star-grid {
    display: grid;
    gap: var(--cc-space-sm);
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 16rem), 1fr));
}

.cc-star-card {
    background: var(--cc-star-surface);
    border: 1px solid color-mix(in srgb, var(--cc-info) 16%, var(--cc-result-card-border));
    border-radius: var(--cc-radius-md);
    box-shadow: var(--cc-result-card-shadow);
    margin-bottom: var(--cc-space-xs);
    overflow: hidden;
    padding: var(--cc-space-sm) var(--cc-space-md);
    position: relative;
}

.cc-star-card::before {
    background: linear-gradient(90deg, color-mix(in srgb, var(--cc-info) 84%, var(--cc-secondary)) 0%, color-mix(in srgb, var(--cc-secondary) 72%, var(--cc-accent)) 100%);
    content: "";
    height: 0.22rem;
    inset: 0 0 auto;
    position: absolute;
}

.cc-star-card__header {
    align-items: center;
    display: flex;
    gap: var(--cc-space-xs);
}

.cc-star-card__badge {
    background: var(--cc-secondary-soft);
    border-radius: var(--cc-radius-pill);
    color: var(--cc-secondary-text);
    font-size: var(--cc-text-caption);
    font-weight: var(--cc-weight-bold);
    letter-spacing: var(--cc-tracking-label);
    padding: var(--cc-space-2xs) var(--cc-space-xs);
    text-transform: uppercase;
}

.cc-star-card__topic {
    color: color-mix(in srgb, var(--cc-text) 96%, var(--cc-info-text));
    font-size: 1.02rem;
    font-weight: var(--cc-weight-semibold);
    line-height: 1.4;
}

/* Match Card Badge (updated from score) */
.cc-match-card__badge {
    align-items: center;
    background: color-mix(in srgb, var(--cc-accent-soft) 82%, white);
    border-radius: var(--cc-radius-pill);
    color: var(--cc-accent);
    display: inline-flex;
    font-size: var(--cc-text-meta);
    font-variant-numeric: tabular-nums;
    font-weight: var(--cc-weight-bold);
    justify-content: center;
    line-height: 1;
    min-width: 5.2rem;
    min-height: 2.25rem;
    padding: 0.6rem 1.1rem;
    flex: 0 0 auto;
    margin-top: 0.2rem;
    text-align: center;
    white-space: nowrap;
}

.cc-match-card__badge--accent {
    background: color-mix(in srgb, var(--cc-accent-soft) 82%, white);
    color: var(--cc-accent);
}

.cc-match-card__badge--good {
    background: var(--cc-success-soft);
    color: var(--cc-success);
}

.cc-match-card__badge--warn {
    background: var(--cc-warning-soft);
    color: var(--cc-warning);
}

.cc-match-card__badge--danger {
    background: var(--cc-danger-soft);
    color: var(--cc-danger);
}

.cc-finding-card__value {
    color: var(--cc-text);
    font-size: var(--cc-text-body-lg);
    line-height: var(--cc-leading-snug);
}

.cc-list {
    display: grid;
    gap: var(--cc-space-2xs);
    margin: 0;
    padding-left: var(--cc-space-md);
    list-style: none;
}

.cc-list li {
    margin-bottom: 0;
    line-height: var(--cc-leading-body);
    max-width: none;
    position: relative;
}

.cc-list li::before {
    content: "•";
    color: var(--cc-accent);
    font-weight: var(--cc-weight-bold);
    position: absolute;
    left: calc(-1 * var(--cc-space-sm));
}

.cc-list li:last-child {
    margin-bottom: 0.75rem;
}

.cc-match-card {
    background: var(--cc-match-surface);
    border: 1px solid color-mix(in srgb, var(--cc-accent) 16%, var(--cc-result-card-border));
    border-radius: var(--cc-radius-xl);
    box-shadow: var(--cc-result-card-shadow);
    display: grid;
    gap: var(--cc-space-sm);
    margin: 0 auto var(--cc-space-lg);
    max-width: none;
    padding: var(--cc-result-card-padding);
    position: relative;
}

.cc-match-card::before {
    background: linear-gradient(90deg, color-mix(in srgb, var(--cc-accent) 86%, var(--cc-secondary)) 0%, color-mix(in srgb, var(--cc-secondary) 64%, var(--cc-info)) 100%);
    content: "";
    height: 0.28rem;
    inset: 0 0 auto;
    position: absolute;
}

.cc-match-card:has(.cc-match-card__badge--good) {
    background: var(--cc-match-surface-good);
    border-color: color-mix(in srgb, var(--cc-success) 18%, var(--cc-result-card-border));
}

.cc-match-card:has(.cc-match-card__badge--good)::before {
    background: linear-gradient(90deg, color-mix(in srgb, var(--cc-success) 88%, var(--cc-accent)) 0%, color-mix(in srgb, var(--cc-info) 46%, var(--cc-success)) 100%);
}

.cc-match-card:has(.cc-match-card__badge--warn) {
    background: var(--cc-match-surface-warn);
    border-color: color-mix(in srgb, var(--cc-warning) 18%, var(--cc-result-card-border));
}

.cc-match-card:has(.cc-match-card__badge--warn)::before {
    background: linear-gradient(90deg, color-mix(in srgb, var(--cc-warning) 88%, var(--cc-accent)) 0%, color-mix(in srgb, var(--cc-secondary) 42%, var(--cc-warning)) 100%);
}

.cc-match-card:has(.cc-match-card__badge--danger) {
    background: var(--cc-match-surface-danger);
    border-color: color-mix(in srgb, var(--cc-danger) 18%, var(--cc-result-card-border));
}

.cc-match-card:has(.cc-match-card__badge--danger)::before {
    background: linear-gradient(90deg, color-mix(in srgb, var(--cc-danger) 90%, var(--cc-warning)) 0%, color-mix(in srgb, var(--cc-danger) 82%, var(--cc-accent-strong)) 100%);
}

.cc-match-card__header {
    align-items: flex-start;
    display: flex;
    gap: var(--cc-space-sm);
    justify-content: space-between;
}

.cc-match-card__header > :first-child {
    min-width: 0;
    flex: 1 1 auto;
}

.cc-match-card__title {
    color: color-mix(in srgb, var(--cc-text) 96%, var(--cc-accent-strong));
    font-family: var(--cc-body-font);
    font-size: clamp(1.05rem, 1rem + 0.18vw, 1.18rem);
    font-weight: var(--cc-weight-semibold);
    line-height: 1.34;
    margin: 0;
    max-width: none;
}

.cc-match-card__meta {
    color: color-mix(in srgb, var(--cc-muted) 88%, var(--cc-secondary-text));
    font-size: 0.94rem;
    line-height: 1.5;
    margin-top: 0;
    max-width: none;
}

.cc-match-card p {
    color: color-mix(in srgb, var(--cc-text) 94%, var(--cc-accent-strong));
    font-size: 1rem;
    line-height: var(--cc-leading-body);
    margin: 0;
    max-width: none;
}

.cc-copy-block {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 84%, var(--cc-guidance-surface-rewrite-item)) 0%,
        color-mix(in srgb, var(--cc-guidance-surface-rewrite-item) 88%, var(--cc-card-surface)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 14%, var(--cc-border-strong));
    border-radius: var(--cc-radius-lg);
    box-shadow:
        inset 0 1px 0 color-mix(in srgb, white 88%, transparent),
        0 1rem 2.2rem color-mix(in srgb, var(--cc-accent-strong) 8%, transparent);
    display: grid;
    gap: var(--cc-space-sm);
    isolation: isolate;
    margin-bottom: var(--cc-space-sm);
    max-width: min(100%, 52rem);
    padding: calc(var(--cc-result-card-padding) + var(--cc-space-xs));
}

.cc-copy-block::before,
.cc-copy-block::after {
    content: "";
    pointer-events: none;
    position: absolute;
}

.cc-copy-block::before {
    height: 0.32rem;
    inset: 0 0 auto;
}

.cc-copy-block::after {
    inset: auto -8% -34% auto;
    width: 12rem;
    height: 12rem;
    border-radius: 50%;
    opacity: 0.34;
    z-index: -1;
}

.cc-copy-block--before,
.cc-copy-block--after {
    box-shadow:
        inset 0 1px 0 color-mix(in srgb, white 88%, transparent),
        0 1rem 2.2rem color-mix(in srgb, var(--cc-accent-strong) 8%, transparent);
}

.cc-copy-block--before {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-before-soft) 88%, white) 0%,
        color-mix(in srgb, var(--cc-before-soft) 66%, var(--cc-shell-surface-secondary)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-secondary) 22%, var(--cc-border-strong));
}

.cc-copy-block--before::before {
    background: linear-gradient(
        90deg,
        color-mix(in srgb, var(--cc-secondary) 72%, white) 0%,
        color-mix(in srgb, var(--cc-accent) 68%, var(--cc-secondary)) 100%
    );
}

.cc-copy-block--before::after {
    background: radial-gradient(
        circle,
        color-mix(in srgb, var(--cc-before-soft) 74%, white) 0%,
        transparent 72%
    );
}

.cc-copy-block--after {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 84%, var(--cc-after-soft)) 0%,
        color-mix(in srgb, var(--cc-after-soft) 82%, var(--cc-guidance-surface-rewrite-item)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-success) 28%, var(--cc-border-strong));
}

.cc-copy-block--after::before {
    background: linear-gradient(
        90deg,
        color-mix(in srgb, var(--cc-success) 74%, white) 0%,
        color-mix(in srgb, var(--cc-accent) 52%, var(--cc-success)) 100%
    );
}

.cc-copy-block--after::after {
    background: radial-gradient(
        circle,
        color-mix(in srgb, var(--cc-after-soft) 78%, white) 0%,
        transparent 72%
    );
}

.cc-copy-block__label {
    align-self: start;
    border-bottom: 1px solid color-mix(in srgb, var(--cc-secondary) 22%, var(--cc-border));
    color: color-mix(in srgb, var(--cc-accent-strong) 84%, var(--cc-secondary));
    display: inline-block;
    font-size: var(--cc-text-meta);
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.11em;
    margin-bottom: 0;
    padding: 0 0 0.38rem;
    text-transform: uppercase;
}

.cc-copy-block--before .cc-copy-block__label {
    border-bottom-color: color-mix(in srgb, var(--cc-secondary) 28%, var(--cc-border));
}

.cc-copy-block--after .cc-copy-block__label {
    border-bottom-color: color-mix(in srgb, var(--cc-success) 34%, var(--cc-border));
}

.cc-copy-block__body {
    color: color-mix(in srgb, var(--cc-text) 94%, var(--cc-accent-strong));
    font-size: var(--cc-text-body-lg);
    line-height: var(--cc-leading-body);
    margin: 0;
    max-width: none;
    white-space: pre-wrap;
    word-break: break-word;
    text-align: start;
    text-wrap: pretty;
}

.cc-rewrite-section {
    border-top: 1px solid color-mix(in srgb, var(--cc-border-strong) 26%, transparent);
    margin-bottom: var(--cc-space-xs);
    padding-top: var(--cc-space-lg);
}

[class*="st-key-cc-rewrite-section-"] {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 78%, var(--cc-guidance-surface-rewrite)) 0%,
        color-mix(in srgb, var(--cc-guidance-surface-rewrite) 84%, var(--cc-shell-surface-accent)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 16%, var(--cc-border-strong));
    border-radius: var(--cc-radius-xl);
    box-shadow:
        inset 0 1px 0 color-mix(in srgb, white 82%, transparent),
        0 1.15rem 2.5rem color-mix(in srgb, var(--cc-secondary) 10%, transparent);
    margin: 0 0 var(--cc-space-lg);
    padding: calc(var(--cc-space-md) + var(--cc-space-2xs));
}

[class*="st-key-cc-rewrite-section-"] .cc-rewrite-section {
    border-top: 0;
    margin-bottom: var(--cc-space-sm);
    padding-top: 0;
}

[class*="st-key-cc-rewrite-pair-"] {
    margin-bottom: var(--cc-space-xs);
}

.cc-rewrite-section__title {
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong));
    font-family: var(--cc-display-font);
    font-size: clamp(1.28rem, 1.16rem + 0.28vw, 1.5rem);
    letter-spacing: -0.018em;
    line-height: 1.08;
    margin: 0;
    text-wrap: balance;
}

.cc-rewrite-item-row {
    align-items: center;
    display: flex;
    flex-wrap: wrap;
    gap: var(--cc-space-xs);
    justify-content: space-between;
    margin: var(--cc-space-sm) 0 var(--cc-space-xs);
}

.cc-rewrite-item-title {
    color: color-mix(in srgb, var(--cc-accent-strong) 82%, var(--cc-secondary));
    font-size: var(--cc-text-body);
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.11em;
    text-transform: uppercase;
}

.cc-rewrite-priority-chip {
    align-items: center;
    backdrop-filter: blur(8px);
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 88%, var(--cc-secondary-soft)) 0%,
        color-mix(in srgb, var(--cc-secondary-soft) 82%, var(--cc-card-surface)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 28%, var(--cc-border));
    border-radius: var(--cc-radius-pill);
    color: var(--cc-secondary-text);
    display: inline-flex;
    font-size: 0.82rem;
    font-weight: var(--cc-weight-semibold);
    letter-spacing: 0.08em;
    line-height: 1;
    padding: 0.52rem 0.86rem;
    text-transform: uppercase;
}

.cc-rewrite-priority-chip--high {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 84%, var(--cc-warning-soft)) 0%,
        color-mix(in srgb, var(--cc-warning-soft) 88%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-warning) 40%, var(--cc-border));
    color: color-mix(in srgb, var(--cc-warning) 90%, var(--cc-accent-strong));
}

.cc-rewrite-priority-chip--medium {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 84%, var(--cc-secondary-soft)) 0%,
        color-mix(in srgb, var(--cc-secondary-soft) 86%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-secondary) 34%, var(--cc-border));
    color: color-mix(in srgb, var(--cc-secondary-text) 94%, var(--cc-accent-strong));
}

.cc-rewrite-priority-chip--low {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 84%, var(--cc-success-soft)) 0%,
        color-mix(in srgb, var(--cc-success-soft) 86%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-success) 34%, var(--cc-border));
    color: color-mix(in srgb, var(--cc-success) 88%, var(--cc-secondary-text));
}

.cc-guidance--rewrite {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 72%, var(--cc-guidance-surface-rewrite)) 0%,
        color-mix(in srgb, var(--cc-guidance-surface-rewrite) 88%, var(--cc-shell-surface-accent)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 18%, var(--cc-border-strong));
    border-radius: var(--cc-radius-xl);
    box-shadow:
        inset 0 1px 0 color-mix(in srgb, white 82%, transparent),
        0 1.2rem 2.8rem color-mix(in srgb, var(--cc-secondary) 12%, transparent);
    margin-bottom: var(--cc-space-sm);
    overflow: hidden;
    padding: calc(var(--cc-space-sm) + var(--cc-space-2xs));
    position: relative;
}

.cc-guidance--rewrite::before {
    background: linear-gradient(
        90deg,
        color-mix(in srgb, var(--cc-secondary) 82%, white) 0%,
        color-mix(in srgb, var(--cc-accent) 74%, var(--cc-secondary)) 45%,
        color-mix(in srgb, var(--cc-info) 46%, var(--cc-accent)) 100%
    );
    content: "";
    height: 0.34rem;
    inset: 0 0 auto;
    position: absolute;
}

.cc-guidance--rewrite.cc-guidance--warn::before {
    background: linear-gradient(
        90deg,
        color-mix(in srgb, var(--cc-secondary) 82%, white) 0%,
        color-mix(in srgb, var(--cc-secondary) 88%, var(--cc-accent)) 58%,
        color-mix(in srgb, var(--cc-warning) 88%, var(--cc-secondary)) 100%
    );
}

.cc-guidance--rewrite.cc-guidance--warn {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 74%, var(--cc-guidance-surface-rewrite-warn)) 0%,
        color-mix(in srgb, var(--cc-guidance-surface-rewrite-warn) 84%, var(--cc-shell-surface-secondary)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-warning) 24%, var(--cc-secondary));
    box-shadow:
        inset 0 1px 0 color-mix(in srgb, white 84%, transparent),
        0 1.2rem 2.8rem color-mix(in srgb, var(--cc-secondary) 14%, transparent);
}

.cc-guidance--rewrite .cc-guidance__header {
    margin-bottom: var(--cc-space-sm);
}

.cc-guidance--rewrite .cc-guidance__title,
.cc-guidance--rewrite h3.cc-guidance__title {
    color: color-mix(in srgb, var(--cc-text) 90%, var(--cc-accent-strong));
    font-family: var(--cc-display-font);
    font-size: clamp(1.12rem, 1.03rem + 0.24vw, 1.34rem);
    letter-spacing: -0.014em;
    line-height: 1.08;
}

.cc-guidance--rewrite.cc-guidance--warn .cc-guidance__title,
.cc-guidance--rewrite.cc-guidance--warn h3.cc-guidance__title {
    color: color-mix(in srgb, var(--cc-text) 88%, var(--cc-secondary-text));
}

.cc-rewrite-guidance-list {
    display: grid;
    gap: var(--cc-space-sm);
    padding-left: 0;
}

.cc-rewrite-guidance-list--single {
    gap: var(--cc-space-xs);
}

.cc-rewrite-guidance-item {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 82%, var(--cc-guidance-surface-rewrite-item)) 0%,
        color-mix(in srgb, var(--cc-guidance-surface-rewrite-item) 88%, var(--cc-card-surface)) 100%
    );
    border: 1px solid color-mix(in srgb, var(--cc-secondary) 14%, var(--cc-border-strong));
    border-radius: var(--cc-radius-lg);
    box-shadow:
        inset 0 1px 0 color-mix(in srgb, white 88%, transparent),
        0 1rem 2.2rem color-mix(in srgb, var(--cc-accent-strong) 9%, transparent);
    display: grid;
    gap: var(--cc-space-xs);
    overflow: hidden;
    padding: calc(var(--cc-space-sm) + var(--cc-space-2xs));
    position: relative;
}

.cc-rewrite-guidance-item::before {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-secondary) 76%, white) 0%,
        color-mix(in srgb, var(--cc-accent) 72%, var(--cc-secondary)) 100%
    );
    content: "";
    inset: 0 auto 0 0;
    position: absolute;
    width: 0.42rem;
}

.cc-guidance--warn .cc-rewrite-guidance-item {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, white 82%, var(--cc-guidance-surface-rewrite-warn-item)) 0%,
        color-mix(in srgb, var(--cc-guidance-surface-rewrite-warn-item) 88%, var(--cc-card-surface)) 100%
    );
    border-color: color-mix(in srgb, var(--cc-warning) 20%, var(--cc-secondary));
    box-shadow:
        inset 0 1px 0 color-mix(in srgb, white 90%, transparent),
        0 1rem 2.2rem color-mix(in srgb, var(--cc-secondary) 10%, transparent);
}

.cc-guidance--warn .cc-rewrite-guidance-item::before {
    background: linear-gradient(
        180deg,
        color-mix(in srgb, var(--cc-secondary) 72%, white) 0%,
        color-mix(in srgb, var(--cc-warning) 86%, var(--cc-secondary)) 100%
    );
}

.cc-rewrite-guidance-list--single .cc-rewrite-guidance-item {
    min-height: 100%;
}

.cc-rewrite-guidance-item__head {
    align-items: center;
    display: flex;
    flex-wrap: wrap;
    gap: var(--cc-space-xs);
    justify-content: space-between;
}

.cc-rewrite-guidance-item__title {
    color: color-mix(in srgb, var(--cc-accent-strong) 84%, var(--cc-secondary));
    font-size: 0.82rem;
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.11em;
    line-height: 1.3;
    margin: 0;
    text-transform: uppercase;
}

.cc-guidance--warn .cc-rewrite-guidance-item__title {
    color: color-mix(in srgb, var(--cc-secondary-text) 88%, var(--cc-warning));
}

.cc-rewrite-guidance-item__body {
    color: color-mix(in srgb, var(--cc-text) 94%, var(--cc-accent-strong));
    font-size: var(--cc-text-body-lg);
    line-height: var(--cc-leading-body);
    margin: 0;
    text-align: justify;
    text-justify: inter-word;
    text-wrap: pretty;
}

.cc-guidance--warn .cc-rewrite-guidance-item__body {
    color: color-mix(in srgb, var(--cc-text) 90%, var(--cc-secondary-text));
}

[class*="st-key-cc-rewrite-section-"] .cc-rich-copy p,
[class*="st-key-cc-rewrite-section-"] .cc-rich-copy--muted p,
[class*="st-key-cc-rewrite-section-"] .cc-copy-block__body,
[class*="st-key-cc-rewrite-section-"] .cc-rewrite-guidance-item__body,
[class*="st-key-cc-rewrite-section-"] .cc-rewrite-item-title,
[class*="st-key-cc-rewrite-section-"] .cc-guidance__title {
    text-align: justify;
    text-justify: inter-word;
}

.cc-letter-doc {
    background: var(--cc-result-card-surface);
    border: 1px solid var(--cc-result-card-border);
    border-radius: var(--cc-radius-xl);
    box-shadow: var(--cc-result-card-shadow);
    margin-bottom: var(--cc-space-md);
    max-width: none;
    overflow: hidden;
    padding: var(--cc-result-card-padding);
    position: relative;
}

.cc-letter-doc__content {
    color: var(--cc-text);
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-loose);
    margin: 0;
    max-width: none;
}

.cc-letter-doc__content p {
    margin-bottom: var(--cc-space-md);
    text-align: justify;
}

.cc-letter-doc__content p:last-child {
    margin-bottom: 0;
}

/* Advice Pair */
.cc-advice-pair {
    display: grid;
    gap: var(--cc-space-2xs);
    margin-top: var(--cc-space-sm);
    padding-left: var(--cc-space-sm);
    border-left: 0.18rem solid color-mix(in srgb, var(--cc-accent) 24%, var(--cc-border));
}

.cc-advice-pair--issue {
    border-left-color: color-mix(in srgb, var(--cc-secondary) 22%, var(--cc-border));
}

.cc-advice-pair--fix {
    border-left-color: color-mix(in srgb, var(--cc-accent) 36%, var(--cc-success));
}

.cc-advice-pair__label {
    color: color-mix(in srgb, var(--cc-accent-strong) 90%, var(--cc-secondary-text));
    font-size: 0.84rem;
    font-weight: var(--cc-weight-bold);
    letter-spacing: 0.1em;
    line-height: 1.2;
    text-transform: uppercase;
}

.cc-advice-pair--issue .cc-advice-pair__label {
    color: color-mix(in srgb, var(--cc-secondary-text) 84%, var(--cc-muted));
}

.cc-advice-pair--fix .cc-advice-pair__label {
    color: color-mix(in srgb, var(--cc-accent-strong) 82%, var(--cc-success));
}

.cc-advice-pair__text {
    color: color-mix(in srgb, var(--cc-text) 94%, var(--cc-secondary-text));
    font-size: var(--cc-text-body);
    line-height: var(--cc-leading-body);
    margin: 0;
    text-align: justify;
}

.cc-advice-pair--issue .cc-advice-pair__text {
    color: color-mix(in srgb, var(--cc-text) 82%, var(--cc-secondary-text));
}

.cc-advice-pair--fix .cc-advice-pair__text {
    color: color-mix(in srgb, var(--cc-text) 92%, var(--cc-accent-strong));
    font-size: var(--cc-text-body-lg);
    font-weight: var(--cc-weight-medium);
}
"""
)
