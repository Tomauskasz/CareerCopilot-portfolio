"""Standalone rendering helpers for run-diff results."""

from __future__ import annotations

from collections.abc import Iterable

import streamlit as st

from ai_cv_assistant.schemas.run_diff import (
    AnalysisDiffResult,
    ArtifactDiffSummary,
    FindingDelta,
    ListDelta,
    MetricDelta,
)

_CHANGE_LEVEL_LABELS = {
    "none": "Unchanged",
    "cosmetic": "Cosmetic",
    "moderate": "Changed",
    "material": "Material",
}


def format_metric_delta(metric: MetricDelta) -> str:
    """Return a readable metric delta summary."""

    if metric.base_value is None or metric.compare_value is None:
        return f"{metric.label.title()}: unavailable"
    if metric.direction == "unchanged" or metric.delta is None:
        return f"{metric.label.title()}: unchanged at {metric.compare_value:.0f}"
    sign = "+" if metric.delta > 0 else ""
    return (
        f"{metric.label.title()}: {metric.base_value:.0f} -> {metric.compare_value:.0f} "
        f"({sign}{metric.delta:.0f}, {metric.direction})"
    )


def format_list_delta(delta: ListDelta) -> str:
    """Return a readable added/removed list summary."""

    if not delta.added and not delta.removed:
        return f"{delta.label}: unchanged"
    parts: list[str] = []
    if delta.added:
        parts.append("added " + ", ".join(delta.added))
    if delta.removed:
        parts.append("removed " + ", ".join(delta.removed))
    return f"{delta.label}: " + "; ".join(parts)


def format_finding_delta(delta: FindingDelta) -> str:
    """Return a readable Trust Check delta summary."""

    if not delta.added and not delta.removed:
        return f"{delta.label}: unchanged"
    parts: list[str] = []
    if delta.added:
        parts.append(f"new findings: {', '.join(delta.added)}")
    if delta.removed:
        parts.append(f"resolved findings: {', '.join(delta.removed)}")
    return f"{delta.label}: " + "; ".join(parts)


def artifact_change_badge(diff: ArtifactDiffSummary) -> str:
    """Return a short status badge label for one artifact diff."""

    return _CHANGE_LEVEL_LABELS[diff.change_level]


def changed_artifact_deltas(
    deltas: Iterable[ArtifactDiffSummary],
) -> list[ArtifactDiffSummary]:
    """Return only artifact deltas with a non-none change level."""

    return [delta for delta in deltas if delta.change_level != "none"]


def render_run_diff_section(diff: AnalysisDiffResult) -> None:
    """Render a standalone Streamlit section for a run diff."""

    st.markdown("### Run Comparison")
    st.caption(diff.summary)
    if not diff.material_change:
        st.info("No material rerun change was detected.")

    st.markdown("#### Metrics")
    for metric in diff.metric_deltas:
        st.write(format_metric_delta(metric))

    st.markdown("#### Structured Lists")
    for delta in diff.list_deltas:
        st.write(format_list_delta(delta))

    st.markdown("#### Artifacts")
    for artifact in diff.artifact_deltas:
        st.write(f"[{artifact_change_badge(artifact)}] {artifact.summary}")

    st.markdown("#### Trust Check")
    for delta in diff.trust_check_deltas:
        st.write(format_finding_delta(delta))


__all__ = [
    "artifact_change_badge",
    "changed_artifact_deltas",
    "format_finding_delta",
    "format_list_delta",
    "format_metric_delta",
    "render_run_diff_section",
]
