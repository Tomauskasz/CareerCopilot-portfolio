from ai_cv_assistant.schemas.run_diff import (
    ArtifactDiffSummary,
    FindingDelta,
    ListDelta,
    MetricDelta,
)
from ai_cv_assistant.ui.export import ExportFormat, build_export_downloads
from ai_cv_assistant.ui.render.run_diff_section import (
    artifact_change_badge,
    changed_artifact_deltas,
    format_finding_delta,
    format_list_delta,
    format_metric_delta,
)


def test_format_metric_delta_renders_changed_and_unchanged_values() -> None:
    changed = MetricDelta(
        label="ats score",
        base_value=78,
        compare_value=84,
        delta=6,
        direction="improved",
    )
    unchanged = MetricDelta(
        label="fit score",
        base_value=74,
        compare_value=74,
        delta=0,
        direction="unchanged",
    )

    assert format_metric_delta(changed) == "Ats Score: 78 -> 84 (+6, improved)"
    assert format_metric_delta(unchanged) == "Fit Score: unchanged at 74"


def test_format_metric_delta_handles_missing_values() -> None:
    unavailable = MetricDelta(label="ats score", direction="unchanged")

    assert format_metric_delta(unavailable) == "Ats Score: unavailable"


def test_format_list_and_finding_deltas_render_explicit_unchanged_text() -> None:
    list_delta = ListDelta(label="Match missing skills", added=[], removed=[])
    finding_delta = FindingDelta(label="CV rewrite grounding", added=[], removed=[])

    assert format_list_delta(list_delta) == "Match missing skills: unchanged"
    assert format_finding_delta(finding_delta) == "CV rewrite grounding: unchanged"


def test_artifact_helpers_filter_and_label_changes() -> None:
    unchanged = ArtifactDiffSummary(
        artifact_key="ats_audit",
        summary="ATS audit is unchanged across both runs.",
        change_level="none",
    )
    changed = ArtifactDiffSummary(
        artifact_key="cv_rewrite",
        summary="CV rewrite changed with changed sections: overview.",
        changed_sections=["overview"],
        change_level="moderate",
    )

    assert artifact_change_badge(changed) == "Changed"
    assert changed_artifact_deltas([unchanged, changed]) == [changed]


def test_export_run_diff_markdown_includes_section_summaries() -> None:
    from ai_cv_assistant.schemas.run_diff import AnalysisDiffResult

    diff = AnalysisDiffResult(
        base_run_id="run-1",
        compare_run_id="run-2",
        summary="Run run-2 differs from run run-1 across metrics (ats score).",
        material_change=True,
        metric_deltas=[
            MetricDelta(
                label="ats score",
                base_value=78,
                compare_value=84,
                delta=6,
                direction="improved",
            )
        ],
        list_deltas=[ListDelta(label="Match missing skills", added=["ETL"], removed=[])],
        artifact_deltas=[
            ArtifactDiffSummary(
                artifact_key="cv_rewrite",
                summary="CV rewrite changed with changed sections: overview.",
                changed_sections=["overview"],
                change_level="moderate",
            )
        ],
        trust_check_deltas=[
            FindingDelta(
                label="CV rewrite grounding",
                added=["sections[0]: Led ETL platform ownership"],
                removed=[],
            )
        ],
    )

    downloads = build_export_downloads(
        "run_diff",
        diff,
        file_stem="run-diff-run-1-to-run-2",
        formats=(ExportFormat.MARKDOWN,),
    )
    markdown = downloads[0].data.decode("utf-8")

    assert "# Run Diff" in markdown
    assert "## Metrics" in markdown
    assert "Ats Score: 78 -> 84 (+6, improved)" in markdown
    assert "## Trust Check" in markdown
