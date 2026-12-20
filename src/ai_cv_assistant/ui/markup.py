"""HTML template helpers for rendering consistent markup."""

from __future__ import annotations

import html
from collections.abc import Sequence


def _sidebar_panel_markup(title: str, body: str, *, eyebrow: str | None = None) -> str:
    """Render a sidebar panel with consistent structure."""
    eyebrow_html = (
        f'<div class="cc-sidebar-panel__eyebrow">{html.escape(eyebrow)}</div>' if eyebrow else ""
    )
    return (
        f'<section class="cc-sidebar-panel">'
        f"{eyebrow_html}"
        f'<h3 class="cc-sidebar-panel__title">{html.escape(title)}</h3>'
        f'<p class="cc-sidebar-panel__body">{html.escape(body)}</p>'
        f"</section>"
    )


def _sidebar_meta_markup(items: Sequence[tuple[str, str]]) -> str:
    """Render a sidebar metadata list."""
    rows = "".join(
        f'<div class="cc-sidebar-meta__item">'
        f'<span class="cc-sidebar-meta__label">{html.escape(label)}</span>'
        f"{html.escape(value)}</div>"
        for label, value in items
    )
    return f'<div class="cc-sidebar-meta">{rows}</div>'


def _sidebar_status_markup(message: str, *, tone: str = "success") -> str:
    """Render a sidebar status pill without the global alert chrome."""
    safe_tone = tone if tone in {"success", "warning"} else "success"
    return (
        f'<div class="cc-sidebar-status cc-sidebar-status--{html.escape(safe_tone)}">'
        f"{html.escape(message)}"
        "</div>"
    )


def _sidebar_list_markup(items: Sequence[str]) -> str:
    """Render a sidebar unordered list."""
    rows = "".join(f"<li>{html.escape(item)}</li>" for item in items)
    return f'<ul class="cc-sidebar-list">{rows}</ul>'


def _setup_panel_markup(*, stage_label: str, title: str, body: str | None = None) -> str:
    """Render a setup panel markup."""
    body_html = f'<p class="cc-setup-panel__body">{html.escape(body)}</p>' if body else ""
    return (
        '<section class="cc-setup-panel">'
        f'<div class="cc-setup-panel__eyebrow">{html.escape(stage_label)}</div>'
        f'<h3 class="cc-setup-panel__title">{html.escape(title)}</h3>'
        f"{body_html}"
        "</section>"
    )


def _readiness_card_markup(flow_config: object, assessment: object) -> str:
    """Render a readiness card markup with flow and assessment context."""
    is_ready = getattr(assessment, "is_ready", False)
    state_class = "cc-action-band--ready" if is_ready else "cc-action-band--pending"
    title = "Ready" if is_ready else "Blocked"
    body = getattr(assessment, "guidance", "")
    flow_label = str(getattr(flow_config, "label", ""))
    launch_groups = {
        "Full Review": (
            "ATS + role fit",
            "Rewrites + letters",
            "Trust + interview prep",
        ),
        "ATS Audit": (
            "ATS read",
            "Keyword gaps",
            "Structure fixes",
        ),
        "Interview Prep": (
            "Role match",
            "Question set",
            "STAR coaching",
        ),
        "Cover Letters": (
            "Role match",
            "Letter drafts",
            "Trust check",
        ),
    }
    status = "Inputs complete" if is_ready else "Inputs missing"
    status_html = f'<span class="cc-action-band__status">{html.escape(status)}</span>'
    flow_html = f'<span class="cc-action-band__flow">{html.escape(flow_label)}</span>'
    deliverables_html = "".join(
        f'<span class="cc-action-band__chip">{html.escape(item)}</span>'
        for item in launch_groups.get(flow_label, ())
    )
    return (
        f'<section class="cc-action-band {state_class}">'
        '<div class="cc-action-band__orb cc-action-band__orb--primary" aria-hidden="true"></div>'
        '<div class="cc-action-band__orb cc-action-band__orb--secondary" aria-hidden="true"></div>'
        '<div class="cc-action-band__header">'
        f'<div class="cc-action-band__signal-row">{status_html}{flow_html}</div>'
        '<div class="cc-action-band__launchline">Review scope</div>'
        "</div>"
        '<div class="cc-action-band__content">'
        f'<div class="cc-action-band__title">{html.escape(title)}</div>'
        f'<div class="cc-action-band__body">{html.escape(body)}</div>'
        "</div>"
        f'<div class="cc-action-band__deliverables">{deliverables_html}</div>'
        "</section>"
    )


def _flow_role_requirement_copy(flow_config: object) -> str:
    """Get the appropriate role requirement copy based on flow."""
    role_required = getattr(flow_config, "role_context_required", False)
    if role_required:
        return "Add the job description so the review stays tied to this application."
    return "Optional here. Add it if you want ATS feedback tied to a specific role."
