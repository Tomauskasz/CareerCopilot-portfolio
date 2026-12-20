"""8-level tone CSS for score and claim visualization.

This module provides CSS classes for the 8-level score system and
9-level claim validation system.

Score Levels:
    - exceptional (gold): 95-100
    - excellent (bright green): 90-94
    - strong (green): 80-89
    - good (light green): 70-79
    - fair (teal): 60-69
    - marginal (amber): 50-59
    - poor (orange): 40-49
    - critical (red): <40

Claim Levels:
    - all-clear: 0 claims
    - minor: 1 claim
    - light-review: 2 claims
    - review: 3-4 claims
    - concerns: 5-6 claims
    - significant: 7-8 claims
    - critical: 9-10 claims
    - block: 11+ claims
"""

TONE_CSS = """
/* ==========================================================================
   SCORE TONE CLASSES
   ========================================================================== */

/* Exceptional: 95-100 - warm amber highlight */
.cc-tag--exceptional,
.cc-inline-note--exceptional {
    background: var(--cc-exceptional-gradient);
    color: var(--cc-exceptional-text);
}

.cc-tag--exceptional {
    border-color: var(--cc-exceptional-border);
}

/* Excellent: 90-94 - rich green */
.cc-tag--excellent,
.cc-inline-note--excellent {
    background: var(--cc-success-soft);
    color: var(--cc-success);
}

.cc-tag--excellent {
    border-color: var(--cc-success);
}

/* Strong: 80-89 - Green (success level) */
.cc-tag--strong,
.cc-inline-note--strong {
    background: var(--cc-success-soft);
    color: var(--cc-success);
}

.cc-tag--strong {
    border-color: var(--cc-success);
}

/* Good: 70-79 - supportive green */
.cc-tag--good,
.cc-inline-note--good {
    background: var(--cc-success-soft);
    color: var(--cc-success);
}

.cc-tag--good {
    border-color: var(--cc-success);
}

/* Fair: 60-69 - muted teal */
.cc-tag--fair,
.cc-inline-note--fair {
    background: var(--cc-info-soft);
    color: var(--cc-info-text);
}

.cc-tag--fair {
    border-color: var(--cc-info);
}

/* Marginal: 50-59 - Amber (warning level) */
.cc-tag--marginal,
.cc-inline-note--marginal {
    background: var(--cc-warning-soft);
    color: var(--cc-warning);
}

.cc-tag--marginal {
    border-color: var(--cc-warning);
}

/* Poor: 40-49 - burnt amber */
.cc-tag--poor,
.cc-inline-note--poor {
    background: var(--cc-poor-soft);
    color: var(--cc-poor);
}

.cc-tag--poor {
    border-color: var(--cc-poor);
}

/* Critical: <40 - Red (danger level) */
.cc-tag--critical,
.cc-inline-note--critical {
    background: var(--cc-danger-soft);
    color: var(--cc-danger);
}

.cc-tag--critical {
    border-color: var(--cc-danger);
}

/* ==========================================================================
   CLAIM VALIDATION TONE CLASSES
   ========================================================================== */

/* All Clear: 0 claims - deep green */
.cc-tag--all-clear,
.cc-inline-note--all-clear {
    background: var(--cc-success-soft);
    color: var(--cc-success);
}

.cc-tag--all-clear {
    border-color: var(--cc-success);
}

/* Minor: 1 claim - cool sage */
.cc-tag--minor,
.cc-inline-note--minor {
    background: var(--cc-info-soft);
    color: var(--cc-info);
}

.cc-tag--minor {
    border-color: var(--cc-info);
}

/* Light Review: 2 claims - warm amber */
.cc-tag--light-review,
.cc-inline-note--light-review {
    background: var(--cc-warning-soft);
    color: var(--cc-warning);
}

.cc-tag--light-review {
    border-color: var(--cc-warning);
}

/* Review: 3-4 claims - Amber (same as marginal/warn) */
.cc-tag--review,
.cc-inline-note--review {
    background: var(--cc-warning-soft);
    color: var(--cc-warning);
}

.cc-tag--review {
    border-color: var(--cc-warning);
}

/* Concerns: 5-6 claims - amber to red */
.cc-tag--concerns,
.cc-inline-note--concerns {
    background: var(--cc-concerns-soft);
    color: var(--cc-concerns);
}

.cc-tag--concerns {
    border-color: var(--cc-concerns);
}

/* Significant: 7-8 claims - strong red */
.cc-tag--significant,
.cc-inline-note--significant {
    background: var(--cc-danger-soft);
    color: var(--cc-danger);
}

.cc-tag--significant {
    border-color: var(--cc-danger);
}

/* Block: 11+ claims - Deep red */
.cc-tag--block,
.cc-inline-note--block {
    background: var(--cc-block-soft);
    color: var(--cc-block);
}

.cc-tag--block {
    border-color: var(--cc-block);
}

/* ==========================================================================
   SEVERITY TONE CLASSES
   ========================================================================== */

/* Severity: critical/high -> critical */
.cc-tag--severity-critical,
.cc-inline-note--severity-critical {
    background: var(--cc-danger-soft);
    color: var(--cc-danger);
}

/* Severity: medium -> marginal */
.cc-tag--severity-medium,
.cc-inline-note--severity-medium {
    background: var(--cc-warning-soft);
    color: var(--cc-warning);
}

/* Severity: low -> fair */
.cc-tag--severity-low,
.cc-inline-note--severity-low {
    background: var(--cc-info-soft);
    color: var(--cc-info-text);
}
"""
