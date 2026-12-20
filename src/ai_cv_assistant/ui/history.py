"""Pure helpers for workspace history/session-run browser state."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from ai_cv_assistant.schemas.session import SessionStatus
from ai_cv_assistant.schemas.workspace import RunSummary, SessionSummary
from ai_cv_assistant.ui.state import FLOW_CONFIGS, ActiveRunSelection

WORKSPACE_FLOW_LABELS = {
    "cv_rewrite_rerun": "Rewrite Rerun",
    "cover_letter_rerun": "Cover Letters Rerun",
    "interview_prep_rerun": "Interview Prep Rerun",
}


@dataclass(frozen=True, slots=True)
class SessionHistoryRow:
    """Render-ready view of one recent session option."""

    session_id: str
    title: str
    meta: str
    status: SessionStatus
    active_run_id: str | None
    is_selected: bool


@dataclass(frozen=True, slots=True)
class SessionRunRow:
    """Render-ready view of one persisted run option."""

    session_id: str
    run_id: str
    title: str
    meta: str
    metrics: tuple[str, ...]
    status: SessionStatus
    warning_badge: str | None
    error_message: str | None
    is_selected: bool


def session_summary_label(summary: SessionSummary) -> str:
    """Build a compact label for one recent session."""

    return f"{summary.session_id} · {_status_label(summary.status)}"


def run_summary_label(summary: RunSummary) -> str:
    """Build a compact label for one persisted run."""

    return f"{workspace_flow_label(summary.flow_key)} · {summary.run_id}"


def workspace_flow_label(flow_key: str) -> str:
    """Resolve a human-readable label for one persisted workspace flow."""

    if flow_key in FLOW_CONFIGS:
        return FLOW_CONFIGS[flow_key].label
    return WORKSPACE_FLOW_LABELS.get(flow_key, "Saved Review")


def build_session_history_rows(
    sessions: Iterable[SessionSummary],
    *,
    selected_session_id: str | None = None,
) -> tuple[SessionHistoryRow, ...]:
    """Convert recent session summaries into render-ready rows."""

    return tuple(
        SessionHistoryRow(
            session_id=session.session_id,
            title=session_summary_label(session),
            meta=(
                f"Updated {format_history_timestamp(session.updated_at)}"
                if session.active_run_id is None
                else (
                    f"Updated {format_history_timestamp(session.updated_at)}"
                    f" · Active run {session.active_run_id}"
                )
            ),
            status=session.status,
            active_run_id=session.active_run_id,
            is_selected=session.session_id == selected_session_id,
        )
        for session in sessions
    )


def build_session_run_rows(
    runs: Iterable[RunSummary],
    *,
    selected_run_id: str | None = None,
) -> tuple[SessionRunRow, ...]:
    """Convert persisted run summaries into render-ready rows."""

    return tuple(
        SessionRunRow(
            session_id=run.session_id,
            run_id=run.run_id,
            title=run_summary_label(run),
            meta=_run_meta_label(run),
            metrics=_run_metrics(run),
            status=run.status,
            warning_badge=None if run.warning_count == 0 else f"{run.warning_count} warnings",
            error_message=run.error_message,
            is_selected=run.run_id == selected_run_id,
        )
        for run in runs
    )


def coerce_active_run_selection(
    sessions: Iterable[SessionSummary],
    runs: Iterable[RunSummary],
    *,
    requested: ActiveRunSelection | None = None,
) -> ActiveRunSelection:
    """Resolve a valid active selection from available sessions and runs."""

    session_items = tuple(sessions)
    if not session_items:
        return ActiveRunSelection()

    session_ids = {session.session_id for session in session_items}
    requested_session_id = requested.session_id if requested is not None else None
    selected_session_id = (
        requested_session_id if requested_session_id in session_ids else session_items[0].session_id
    )

    run_items = tuple(run for run in runs if run.session_id == selected_session_id)
    if not run_items:
        return ActiveRunSelection(session_id=selected_session_id)

    run_ids = {run.run_id for run in run_items}
    requested_run_id = requested.run_id if requested is not None else None
    if requested_run_id in run_ids:
        return ActiveRunSelection(session_id=selected_session_id, run_id=requested_run_id)

    active_run_id = next(
        (
            session.active_run_id
            for session in session_items
            if session.session_id == selected_session_id and session.active_run_id in run_ids
        ),
        None,
    )
    if active_run_id is not None:
        return ActiveRunSelection(session_id=selected_session_id, run_id=active_run_id)
    return ActiveRunSelection(session_id=selected_session_id, run_id=run_items[0].run_id)


def format_history_timestamp(value: datetime) -> str:
    """Format a persisted session or run timestamp for compact UI display."""

    return value.strftime("%Y-%m-%d %H:%M")


def _run_meta_label(run: RunSummary) -> str:
    started_label = f"Started {format_history_timestamp(run.started_at)}"
    if run.completed_at is None:
        return f"{_status_label(run.status)} · {started_label}"
    return (
        f"{_status_label(run.status)} · {started_label}"
        f" · Finished {format_history_timestamp(run.completed_at)}"
    )


def _status_label(status: SessionStatus) -> str:
    return status.replace("_", " ").title()


def _run_metrics(run: RunSummary) -> tuple[str, ...]:
    ordered_keys = ("ats_score", "fit_score", "unsupported_claim_count")
    labels = {
        "ats_score": "ATS",
        "fit_score": "Fit",
        "unsupported_claim_count": "Unsupported",
    }
    metrics: list[str] = []
    for key in ordered_keys:
        if key not in run.latest_result_metrics:
            continue
        metrics.append(f"{labels[key]} {run.latest_result_metrics[key]}")
    return tuple(metrics)


__all__ = [
    "SessionHistoryRow",
    "SessionRunRow",
    "build_session_history_rows",
    "build_session_run_rows",
    "coerce_active_run_selection",
    "format_history_timestamp",
    "run_summary_label",
    "session_summary_label",
    "workspace_flow_label",
]
