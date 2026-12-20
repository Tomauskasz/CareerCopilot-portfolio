from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

import pytest
from streamlit.testing.v1 import AppTest
from tests.support.ui_result_support import (
    assert_has_guided_review_sections,
    assert_lacks_guided_review_sections,
    build_analysis_result,
    build_ats_only_result,
    build_cover_letter_only_result,
    build_interview_only_result,
)

from ai_cv_assistant.orchestrators import AnalysisRunResult
from ai_cv_assistant.orchestrators.errors import OrchestratorError
from ai_cv_assistant.schemas.cover_letter import (
    ClaimValidationArtifactReview,
    ClaimValidationResult,
    CoverLetterResult,
    CoverLetterVariant,
)
from ai_cv_assistant.schemas.grounding import GroundingIssue, GroundingReviewResult
from ai_cv_assistant.schemas.keyword_planner import KeywordPlacementPlanResult
from ai_cv_assistant.schemas.story_bank import StoryBankResult
from ai_cv_assistant.schemas.tailored_cv import TailoredCVDraftResult
from ai_cv_assistant.schemas.workspace import RunSummary, SessionSummary, WorkspaceFlowKey
from ai_cv_assistant.ui import streamlit_app


class LabeledControl(Protocol):
    label: str


@dataclass
class RecordingOrchestrator:
    result: AnalysisRunResult
    last_call: tuple[str, dict[str, object]] | None = None
    recent_sessions: tuple[SessionSummary, ...] = ()
    session_runs: tuple[RunSummary, ...] = ()
    reopened_result: AnalysisRunResult | None = None
    reopen_calls: list[tuple[str, str]] | None = None
    snapshots_by_run_id: dict[str, object] | None = None

    def list_sessions(self) -> tuple[SessionSummary, ...]:
        return self.recent_sessions

    def list_session_runs(self, session_id: str) -> tuple[RunSummary, ...]:
        return tuple(run for run in self.session_runs if run.session_id == session_id)

    def load_persisted_run_result(
        self,
        *,
        session_id: str,
        run_id: str,
    ) -> AnalysisRunResult:
        if self.reopen_calls is None:
            self.reopen_calls = []
        self.reopen_calls.append((session_id, run_id))
        return self.reopened_result or self.result

    def load_review_workspace_snapshot(
        self,
        *,
        session_id: str,
        run_id: str,
    ) -> object:
        del session_id
        if self.snapshots_by_run_id is None:
            raise OrchestratorError("snapshot unavailable")
        return self.snapshots_by_run_id[run_id]

    def run_full_analysis(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("full", kwargs)
        return self.result

    def run_ats_only(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("ats_only", kwargs)
        return self.result

    def run_interview_only(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("interview_only", kwargs)
        return self.result

    def run_cover_letter_only(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("cover_letter_only", kwargs)
        return self.result

    def rerun_cv_rewrite(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("cv_rewrite_rerun", kwargs)
        return self.result

    def rerun_cover_letters(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("cover_letter_rerun", kwargs)
        return self.result

    def rerun_interview_prep(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("interview_prep_rerun", kwargs)
        return self.result


@dataclass
class FailingOrchestrator:
    error_message: str
    last_call: tuple[str, dict[str, object]] | None = None

    def list_sessions(self) -> tuple[SessionSummary, ...]:
        return ()

    def list_session_runs(self, session_id: str) -> tuple[RunSummary, ...]:
        del session_id
        return ()

    def load_persisted_run_result(
        self,
        *,
        session_id: str,
        run_id: str,
    ) -> AnalysisRunResult:
        del session_id, run_id
        raise OrchestratorError(self.error_message)

    def run_full_analysis(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("full", kwargs)
        raise OrchestratorError(self.error_message)

    def run_ats_only(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("ats_only", kwargs)
        raise OrchestratorError(self.error_message)

    def run_interview_only(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("interview_only", kwargs)
        raise OrchestratorError(self.error_message)

    def run_cover_letter_only(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("cover_letter_only", kwargs)
        raise OrchestratorError(self.error_message)

    def rerun_cv_rewrite(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("cv_rewrite_rerun", kwargs)
        raise OrchestratorError(self.error_message)

    def rerun_cover_letters(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("cover_letter_rerun", kwargs)
        raise OrchestratorError(self.error_message)

    def rerun_interview_prep(self, **kwargs: object) -> AnalysisRunResult:
        self.last_call = ("interview_prep_rerun", kwargs)
        raise OrchestratorError(self.error_message)


class DummyUpload:
    def __init__(self, name: str, payload: bytes) -> None:
        self.name = name
        self._payload = payload

    def getbuffer(self) -> memoryview:
        return memoryview(self._payload)


class _FakeProgressRegion:
    def __enter__(self) -> _FakeProgressRegion:
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> bool:
        return False


def rendered_markdown(app: AppTest) -> str:
    return "\n".join(markdown.value for markdown in app.markdown)


def _find_control_by_label(controls: Sequence[Any], label: str, control_type: str) -> Any:
    for control in controls:
        if getattr(control, "label", None) == label:
            return control
    raise AssertionError(f"Expected {control_type} labeled {label!r} to be present.")


def button_by_label(app: AppTest, label: str) -> Any:
    return _find_control_by_label(list(app.button), label, "button")


def radio_by_label(app: AppTest, label: str) -> Any:
    return _find_control_by_label(list(app.radio), label, "radio")


def text_area_by_label(app: AppTest, label: str) -> Any:
    return _find_control_by_label(list(app.text_area), label, "text area")


def button_group_by_label(app: AppTest, label: str) -> Any:
    return _find_control_by_label(list(app.button_group), label, "button group")


def assert_ordered_text(markdown: str, *labels: str) -> None:
    last_index = -1
    for label in labels:
        index = markdown.find(label)
        assert index != -1, f"Expected {label!r} to appear in rendered markdown."
        assert index > last_index, f"Expected {label!r} to appear after the previous label."
        last_index = index


def assert_contains_result_labels(markdown: str, *labels: str) -> None:
    for label in labels:
        assert label in markdown


def build_session_summary(
    session_id: str,
    *,
    active_run_id: str | None = None,
) -> SessionSummary:
    now = datetime(2026, 4, 11, 15, 0, tzinfo=UTC)
    return SessionSummary(
        session_id=session_id,
        status="completed",
        created_at=now,
        updated_at=now,
        active_run_id=active_run_id,
    )


def build_run_summary(
    *,
    session_id: str,
    run_id: str,
    flow_key: WorkspaceFlowKey = "full",
    warning_count: int = 0,
) -> RunSummary:
    now = datetime(2026, 4, 11, 15, 0, tzinfo=UTC)
    return RunSummary(
        session_id=session_id,
        run_id=run_id,
        flow_key=flow_key,
        status="completed_with_warnings" if warning_count else "completed",
        started_at=now,
        completed_at=now,
        warning_count=warning_count,
        latest_result_metrics={"ats_score": 82, "fit_score": 74},
    )


def build_workspace_snapshot_with_features(*, run_id: str) -> object:
    from ai_cv_assistant.schemas.workspace import (
        ReviewWorkspaceSnapshot,
        RunArtifactPointer,
        RunManifest,
    )

    now = datetime(2026, 4, 11, 15, 0, tzinfo=UTC)
    return ReviewWorkspaceSnapshot(
        session=SessionSummary(
            session_id="session-123",
            status="completed",
            created_at=now,
            updated_at=now,
            active_run_id=run_id,
        ),
        run=RunSummary(
            session_id="session-123",
            run_id=run_id,
            flow_key="full",
            status="completed",
            started_at=now,
            completed_at=now,
            latest_result_metrics={"ats_score": 82, "fit_score": 74},
        ),
        manifest=RunManifest(
            session_id="session-123",
            run_id=run_id,
            flow_key="full",
            status="completed",
            started_at=now,
            completed_at=now,
            artifact_paths=[
                RunArtifactPointer(
                    artifact_key="tailored_cv_draft",
                    path=f"data/artifacts/session-123/{run_id}/tailored_cv_draft.json",
                ),
                RunArtifactPointer(
                    artifact_key="tailored_cv_grounding_review",
                    path=f"data/artifacts/session-123/{run_id}/tailored_cv_grounding_review.json",
                ),
                RunArtifactPointer(
                    artifact_key="tailored_cv_claim_review",
                    path=f"data/artifacts/session-123/{run_id}/tailored_cv_claim_review.json",
                ),
            ],
            latest_result_metrics={"ats_score": 82, "fit_score": 74},
        ),
        parsed_document=build_analysis_result().parsed_document,
        job_description=build_analysis_result().job_description,
        candidate_profile=build_analysis_result().candidate_profile,
        ats_audit=build_analysis_result().ats_audit,
        match_analysis=build_analysis_result().match_analysis,
        cv_rewrite=build_analysis_result().cv_rewrite,
        claim_validation=build_analysis_result().claim_validation,
        interview_prep=build_analysis_result().interview_prep,
        keyword_placement_plan=KeywordPlacementPlanResult.model_validate(
            {
                "overview": "Use evidence-first keyword placement.",
                "items": [
                    {
                        "keyword": "ETL",
                        "importance": "high",
                        "coverage_status": "missing_supportable",
                        "why_it_matters": "Role-relevant keyword.",
                        "recommended_sections": [{"section": "Experience"}],
                        "suggested_direction": "Anchor ETL wording to existing workflow evidence.",
                    }
                ],
            }
        ),
        story_bank=StoryBankResult.model_validate(
            {
                "overview": "Strongest stories center on analytics delivery.",
                "cards": [
                    {
                        "title": "Dashboard delivery",
                        "theme": "Analytics execution",
                        "summary": "Built KPI dashboards for leadership.",
                        "star": {"action": "Built weekly KPI dashboards for leadership."},
                        "best_use_cases": ["behavioral_interview"],
                        "source_evidence": [
                            {
                                "excerpt": "Built weekly KPI dashboards for leadership.",
                                "source_type": "experience",
                                "source_label": "Data Analyst at Example Corp",
                            }
                        ],
                    }
                ],
            }
        ),
        tailored_cv_draft=TailoredCVDraftResult.model_validate(
            {
                "overview": "Tailored draft overview.",
                "headline": "Data Analyst | SQL | Python",
                "sections": [
                    {
                        "kind": "summary",
                        "title": "Professional Summary",
                        "blocks": [{"kind": "paragraph", "content": "Grounded summary."}],
                    }
                ],
            }
        ),
        tailored_cv_grounding_review=GroundingReviewResult(verdict="pass", summary="Grounded."),
        tailored_cv_claim_review=ClaimValidationArtifactReview(summary="No unsupported claims."),
    )


def test_streamlit_app_disables_run_button_until_required_inputs_are_ready() -> None:
    app = AppTest.from_string("from ai_cv_assistant.ui import streamlit_app\nstreamlit_app.main()")

    app.run()

    review_type = radio_by_label(app, "Review type")
    role_input = radio_by_label(app, "Job Description Input")
    tones = button_group_by_label(app, "Draft Tones")
    run_review = button_by_label(app, "Start Review")
    role_description = text_area_by_label(app, "Job Description")

    assert review_type.label == "Review type"
    assert role_input.label == "Job Description Input"
    assert len(app.button_group) == 1
    assert tones.label == "Draft Tones"
    assert run_review.disabled is True
    assert role_description.label == "Job Description"
    markdown = rendered_markdown(app)
    assert "Start Review" in markdown
    assert markdown.index("CV") < markdown.index("Blocked")
    assert "Full Review" in markdown
    assert "Blocked" in markdown
    assert "Upload your CV." in markdown
    assert "Risk Review" not in markdown
    assert len(app.error) == 0


def test_streamlit_app_disables_run_button_while_review_is_running() -> None:
    app = AppTest.from_string("from ai_cv_assistant.ui import streamlit_app\nstreamlit_app.main()")
    app.session_state[streamlit_app.RUNNING_STATE_KEY] = True

    app.run()

    assert button_by_label(app, "Start Review").disabled is True


def test_streamlit_app_keeps_active_review_progress_visible_when_review_type_changes() -> None:
    app = AppTest.from_string("from ai_cv_assistant.ui import streamlit_app\nstreamlit_app.main()")
    app.session_state[streamlit_app.RUNNING_STATE_KEY] = True
    app.session_state[streamlit_app.RUN_PROGRESS_FLOW_STATE_KEY] = "full"
    app.session_state[streamlit_app.RUN_PROGRESS_MESSAGE_STATE_KEY] = "Checking role fit..."
    app.session_state[streamlit_app.RUN_PROGRESS_VALUE_STATE_KEY] = 56
    app.session_state[streamlit_app.RUN_PROGRESS_STATUS_STATE_KEY] = "running"

    app.run()

    initial_markdown = rendered_markdown(app)
    assert "Checking role fit..." in initial_markdown
    assert "56%" in initial_markdown
    assert button_by_label(app, "Start Review").disabled is True

    radio_by_label(app, "Review type").set_value("ats_only").run()

    updated_markdown = rendered_markdown(app)
    assert "Checking role fit..." in updated_markdown
    assert "56%" in updated_markdown
    assert button_by_label(app, "Start Review").disabled is True


def test_streamlit_app_locks_review_type_to_active_run_while_running() -> None:
    app = AppTest.from_file(str(Path(streamlit_app.__file__).resolve()))
    app.session_state[streamlit_app.RUNNING_STATE_KEY] = True
    app.session_state[streamlit_app.RUN_PROGRESS_FLOW_STATE_KEY] = "full"
    app.session_state[streamlit_app.RUN_PROGRESS_MESSAGE_STATE_KEY] = (
        "Checking screening signals..."
    )
    app.session_state[streamlit_app.RUN_PROGRESS_VALUE_STATE_KEY] = 44
    app.session_state[streamlit_app.RUN_PROGRESS_STATUS_STATE_KEY] = "running"
    app.session_state["flow-selector"] = "ats_only"

    app.run()

    review_type = radio_by_label(app, "Review type")
    assert review_type.disabled is True
    assert review_type.value == "full"


def test_streamlit_app_setup_renders_editorial_setup_flow() -> None:
    app = AppTest.from_file(str(Path(streamlit_app.__file__).resolve()))

    app.run()

    markdown = rendered_markdown(app)

    assert "Start Review" in markdown
    assert "CV" in markdown
    assert "Job" in markdown
    assert "Cover Letter Tone" in markdown
    assert "Blocked" in markdown
    assert markdown.index("CV") < markdown.index("Blocked")
    assert markdown.index("Cover Letter Tone") < markdown.index("Blocked")
    assert radio_by_label(app, "Review type").label == "Review type"
    assert button_by_label(app, "Start Review").label == "Start Review"


def test_streamlit_app_renders_stacked_brief_for_saved_result() -> None:
    app = AppTest.from_file(str(Path(streamlit_app.__file__).resolve()))
    app.session_state[streamlit_app.RESULT_STATE_KEY] = build_analysis_result()
    app.session_state[streamlit_app.FLOW_STATE_KEY] = "Full Review"

    app.run()
    markdown = rendered_markdown(app)

    assert any(expander.label == "New review" for expander in app.expander)
    assert "Your last results stay visible below." in markdown
    assert "Review Summary" in markdown
    assert_contains_result_labels(
        markdown,
        "Full Review",
    )
    assert len(app.tabs) == 0
    assert_has_guided_review_sections(
        markdown,
        "Candidate Profile",
        "ATS Audit",
        "Role Fit",
        "Rewrite Plan",
        "Cover Letters",
        "Interview Prep",
        "Trust Check",
    )
    assert "Shareable documents" in markdown
    assert "Review Brief" in markdown


def test_streamlit_app_mounts_workspace_feature_panels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = build_analysis_result()
    current_result = replace(
        result,
        session=result.session.model_copy(update={"active_run_id": "run-001"}),
    )
    recording_orchestrator = RecordingOrchestrator(
        current_result,
        session_runs=(
            build_run_summary(session_id="session-123", run_id="run-000"),
            build_run_summary(session_id="session-123", run_id="run-001"),
        ),
        snapshots_by_run_id={
            "run-000": build_workspace_snapshot_with_features(run_id="run-000"),
            "run-001": build_workspace_snapshot_with_features(run_id="run-001"),
        },
    )
    monkeypatch.setattr(
        streamlit_app,
        "_build_history_orchestrator",
        lambda settings=None: recording_orchestrator,
    )

    app = AppTest.from_string("from ai_cv_assistant.ui import streamlit_app\nstreamlit_app.main()")
    app.session_state[streamlit_app.RESULT_STATE_KEY] = current_result
    app.session_state[streamlit_app.FLOW_STATE_KEY] = "Full Review"

    app.run()
    markdown = rendered_markdown(app)

    assert_has_guided_review_sections(
        markdown,
        "Candidate Profile",
        "ATS Audit",
        "Role Fit",
        "Rewrite Plan",
        "Cover Letters",
        "Interview Prep",
        "Trust Check",
        "Keyword Planner",
        "Story Bank",
        "Tailored Draft",
        "Run Diff",
        "Share and Archive",
    )
    assert "Run Comparison" in markdown
    assert "Shareable documents" in markdown
    assert "Review Brief" in markdown


def test_streamlit_app_renders_history_browser_with_recent_sessions_and_runs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recording_orchestrator = RecordingOrchestrator(
        build_analysis_result(),
        recent_sessions=(build_session_summary("session-123", active_run_id="run-001"),),
        session_runs=(
            build_run_summary(session_id="session-123", run_id="run-001", warning_count=2),
        ),
    )
    monkeypatch.setattr(
        streamlit_app,
        "_build_history_orchestrator",
        lambda settings=None: recording_orchestrator,
    )

    app = AppTest.from_string("from ai_cv_assistant.ui import streamlit_app\nstreamlit_app.main()")

    app.run()
    markdown = rendered_markdown(app)

    assert "Saved Reviews" in markdown
    assert "session-123" in markdown
    assert "Full Review · run-001" in markdown
    assert any("ATS 82 | Fit 74 | 2 warnings" in caption.value for caption in app.caption)
    assert button_by_label(app, "Open run-001").label == "Open run-001"


def test_streamlit_app_reopens_persisted_run_without_starting_new_generation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reopened_result = build_ats_only_result()
    recording_orchestrator = RecordingOrchestrator(
        build_analysis_result(),
        recent_sessions=(build_session_summary("session-123", active_run_id="run-ats"),),
        session_runs=(
            build_run_summary(
                session_id="session-123",
                run_id="run-ats",
                flow_key="ats_only",
            ),
        ),
        reopened_result=reopened_result,
    )
    monkeypatch.setattr(
        streamlit_app,
        "_build_history_orchestrator",
        lambda settings=None: recording_orchestrator,
    )

    app = AppTest.from_string("from ai_cv_assistant.ui import streamlit_app\nstreamlit_app.main()")

    app.run()
    button_by_label(app, "Open run-ats").click().run()

    assert recording_orchestrator.last_call is None
    assert recording_orchestrator.reopen_calls == [("session-123", "run-ats")]
    assert app.session_state[streamlit_app.RESULT_STATE_KEY] == reopened_result
    assert app.session_state[streamlit_app.RESULT_SOURCE_STATE_KEY] == "history"
    assert app.session_state[streamlit_app.FLOW_STATE_KEY] == "ATS Audit"
    assert any(
        info.value == "Reopened from saved run history. This did not start a new analysis."
        for info in app.info
    )


def test_streamlit_app_renders_artifact_rerun_controls_for_open_persisted_run() -> None:
    app = AppTest.from_file(str(Path(streamlit_app.__file__).resolve()))
    result = build_analysis_result()
    app.session_state[streamlit_app.RESULT_STATE_KEY] = replace(
        result,
        session=result.session.model_copy(update={"active_run_id": "run-source"}),
    )
    app.session_state[streamlit_app.FLOW_STATE_KEY] = "Full Review"

    app.run()

    assert button_by_label(app, "Regenerate rewrite plan").label == "Regenerate rewrite plan"
    assert button_by_label(app, "Regenerate cover letters").label == "Regenerate cover letters"
    assert button_by_label(app, "Regenerate interview prep").label == "Regenerate interview prep"
    assert _find_control_by_label(list(app.multiselect), "Cover-letter tones", "multiselect")


def test_streamlit_app_only_shows_relevant_rerun_controls_for_interview_only_result() -> None:
    app = AppTest.from_file(str(Path(streamlit_app.__file__).resolve()))
    result = build_interview_only_result()
    app.session_state[streamlit_app.RESULT_STATE_KEY] = replace(
        result,
        session=result.session.model_copy(update={"active_run_id": "run-source"}),
    )
    app.session_state[streamlit_app.FLOW_STATE_KEY] = "Interview Prep"

    app.run()

    assert button_by_label(app, "Regenerate interview prep").label == "Regenerate interview prep"
    assert all(button.label != "Regenerate cover letters" for button in app.button)
    assert all(button.label != "Regenerate rewrite plan" for button in app.button)
    assert len(app.multiselect) == 0


def test_streamlit_app_runs_cover_letter_rerun_from_saved_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = build_analysis_result()
    recording_orchestrator = RecordingOrchestrator(
        result,
        session_runs=(
            build_run_summary(
                session_id="session-123",
                run_id="run-rerun",
                flow_key="cover_letter_rerun",
            ),
        ),
    )
    monkeypatch.setattr(
        streamlit_app,
        "build_orchestrator",
        lambda settings=None: recording_orchestrator,
    )
    monkeypatch.setattr(
        streamlit_app,
        "_build_history_orchestrator",
        lambda settings=None: recording_orchestrator,
    )

    app = AppTest.from_string("from ai_cv_assistant.ui import streamlit_app\nstreamlit_app.main()")
    app.session_state[streamlit_app.RESULT_STATE_KEY] = replace(
        result,
        session=result.session.model_copy(update={"active_run_id": "run-source"}),
    )
    app.session_state[streamlit_app.FLOW_STATE_KEY] = "Full Review"
    app.session_state[streamlit_app.ACTIVE_RUN_SELECTION_STATE_KEY] = (
        streamlit_app.ActiveRunSelection(session_id="session-123", run_id="run-source")
    )

    app.run()
    button_by_label(app, "Regenerate cover letters").click().run()

    assert recording_orchestrator.last_call is not None
    assert recording_orchestrator.last_call[1] == {
        "session_id": "session-123",
        "source_run_id": "run-source",
        "requested_tones": ("formal", "concise"),
    }
    assert app.session_state[streamlit_app.FLOW_STATE_KEY] == "Cover Letters Rerun"
    assert app.session_state[streamlit_app.RESULT_SOURCE_STATE_KEY] == "live"
    assert app.session_state[streamlit_app.ACTIVE_RUN_SELECTION_STATE_KEY] == (
        streamlit_app.ActiveRunSelection(session_id="session-123", run_id="run-rerun")
    )


def test_streamlit_app_handles_edge_case_content_without_crashing() -> None:
    app = AppTest.from_file(str(Path(streamlit_app.__file__).resolve()))
    result = replace(
        build_analysis_result(),
        warnings=(
            "Long warning text should still stay readable beside the review without clipping "
            "or disappearing.",
        ),
    )
    app.session_state[streamlit_app.RESULT_STATE_KEY] = result
    app.session_state[streamlit_app.FLOW_STATE_KEY] = "Full Review"

    app.run()
    markdown = rendered_markdown(app)

    assert len(app.exception) == 0
    assert len(app.error) == 0
    assert "Key Fit Points" in markdown
    assert all(
        "Long warning text should still stay readable beside the review" not in warning.value
        for warning in app.warning
    )
    assert "Cover Letters" in markdown
    assert "Trust Check" in markdown
    assert_has_guided_review_sections(markdown, "Cover Letters", "Interview Prep", "Trust Check")
    assert "Supported lines" in markdown


def test_streamlit_app_surfaces_grounding_review_findings_in_trust_check_and_highlighting() -> None:
    unsupported_text = (
        "I am eager to learn and contribute to AI-related projects and expand my knowledge "
        "in AI-assisted development."
    )
    app = AppTest.from_file(str(Path(streamlit_app.__file__).resolve()))
    result = replace(
        build_analysis_result(),
        cover_letter=CoverLetterResult(
            letters=[
                CoverLetterVariant(
                    tone="formal",
                    content=(f"Dear Hiring Team,\n\n{unsupported_text}\n\nSincerely,\nJane Doe"),
                )
            ]
        ),
        claim_validation=ClaimValidationResult(
            validation_summary="Validation summary",
            cover_letter_review=ClaimValidationArtifactReview(
                summary="Cover letter review complete.",
            ),
        ),
        cover_letter_grounding_review=GroundingReviewResult(
            verdict="revise",
            summary="Grounding review flagged unsupported AI-readiness wording",
            issues=[
                GroundingIssue(
                    field="letters[0].content",
                    offending_text=unsupported_text,
                    category="unsupported_claim",
                    severity="medium",
                    reason="The CV supports interest, not direct AI-related contribution.",
                    revision_guidance=(
                        "Restate this as future-oriented interest rather than contribution "
                        "experience."
                    ),
                )
            ],
        ),
    )
    app.session_state[streamlit_app.RESULT_STATE_KEY] = result
    app.session_state[streamlit_app.FLOW_STATE_KEY] = "Full Review"

    app.run()
    markdown = rendered_markdown(app)

    assert "Unsupported letter text stays visible in red." in markdown
    assert (
        "Grounding review: Grounding review flagged unsupported AI-readiness wording." in markdown
    )
    assert "The CV supports interest, not direct AI-related contribution." in markdown
    assert "cc-unsupported-inline" in markdown
    assert "Source evidence" in markdown
    assert "Jump to source text" in markdown


def test_streamlit_app_hides_irrelevant_sections_for_ats_only_result() -> None:
    app = AppTest.from_file(str(Path(streamlit_app.__file__).resolve()))
    app.session_state[streamlit_app.RESULT_STATE_KEY] = build_ats_only_result()
    app.session_state[streamlit_app.FLOW_STATE_KEY] = "ATS Audit"

    app.run()
    markdown = rendered_markdown(app)

    assert len(app.tabs) == 0
    assert_has_guided_review_sections(markdown, "Candidate Profile", "ATS Audit")
    assert_contains_result_labels(markdown, "Share and Archive")
    assert_lacks_guided_review_sections(markdown, "Role Fit", "Interview Prep")


def test_streamlit_app_hides_irrelevant_sections_for_interview_only_result() -> None:
    app = AppTest.from_file(str(Path(streamlit_app.__file__).resolve()))
    app.session_state[streamlit_app.RESULT_STATE_KEY] = build_interview_only_result()
    app.session_state[streamlit_app.FLOW_STATE_KEY] = "Interview Prep"

    app.run()
    markdown = rendered_markdown(app)

    assert len(app.tabs) == 0
    assert_has_guided_review_sections(markdown, "Candidate Profile", "Role Fit", "Interview Prep")
    assert_contains_result_labels(markdown, "Share and Archive")
    assert_lacks_guided_review_sections(markdown, "ATS Audit", "Cover Letters", "Trust Check")


def test_streamlit_app_hides_irrelevant_sections_for_cover_letter_only_result() -> None:
    app = AppTest.from_file(str(Path(streamlit_app.__file__).resolve()))
    app.session_state[streamlit_app.RESULT_STATE_KEY] = build_cover_letter_only_result()
    app.session_state[streamlit_app.FLOW_STATE_KEY] = "Cover Letters"

    app.run()
    markdown = rendered_markdown(app)

    assert len(app.tabs) == 0
    assert_has_guided_review_sections(
        markdown,
        "Candidate Profile",
        "Role Fit",
        "Cover Letters",
        "Trust Check",
    )
    assert_contains_result_labels(markdown, "Share and Archive")
    assert_lacks_guided_review_sections(markdown, "ATS Audit", "Rewrite Plan", "Interview Prep")


def test_streamlit_app_hides_tone_picker_outside_cover_letter_flows() -> None:
    app = AppTest.from_file(str(Path(streamlit_app.__file__).resolve()))

    app.run()
    assert button_group_by_label(app, "Draft Tones").label == "Draft Tones"

    radio_by_label(app, "Review type").set_value("cover_letter_only").run()

    assert button_group_by_label(app, "Draft Tones").label == "Draft Tones"

    radio_by_label(app, "Review type").set_value("interview_only").run()

    assert len(app.button_group) == 0


def test_streamlit_app_switches_job_description_mode_to_upload() -> None:
    app = AppTest.from_file(str(Path(streamlit_app.__file__).resolve()))

    app.run()

    assert text_area_by_label(app, "Job Description").label == "Job Description"

    radio_by_label(app, "Job Description Input").set_value("upload").run()

    assert text_area_by_label(app, "Job Description").disabled is True
    assert len(app.get("file_uploader")) >= 1


def test_streamlit_app_updates_job_description_helper_for_ats_only() -> None:
    app = AppTest.from_file(str(Path(streamlit_app.__file__).resolve()))

    app.run()
    assert (
        radio_by_label(app, "Job Description Input").help
        == "Paste the job description here, or upload it instead."
    )

    radio_by_label(app, "Review type").set_value("ats_only").run()

    assert (
        radio_by_label(app, "Job Description Input").help
        == "Optional for ATS Audit. Add it for job-specific feedback."
    )


def test_streamlit_app_blocks_full_flow_when_no_tones_selected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    should_submit = {"value": True}

    def fake_render_review_setup(
        latest_result: AnalysisRunResult | None,
    ) -> tuple[streamlit_app.SetupState, bool, object]:
        submit = should_submit["value"]
        should_submit["value"] = False
        return (
            streamlit_app.SetupState(
                flow_key="full",
                cv_uploaded=DummyUpload("resume.pdf", b"resume"),
                job_description_mode="paste",
                job_description_text="role text",
                job_description_uploaded=None,
                requested_tones=(),
            ),
            submit,
            _FakeProgressRegion(),
        )

    monkeypatch.setattr(
        streamlit_app,
        "_render_review_setup",
        fake_render_review_setup,
    )

    app = AppTest.from_string("from ai_cv_assistant.ui import streamlit_app\nstreamlit_app.main()")

    app.run()

    assert app.error[0].value == "Pick at least one cover letter tone to continue."


def test_streamlit_app_runs_full_flow_and_clears_stale_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    recording_orchestrator = RecordingOrchestrator(build_analysis_result())
    staged_cv_path = tmp_path / "staged-cv.pdf"
    cleaned_paths: list[Path] = []
    should_submit = {"value": True}

    def fake_render_review_setup(
        latest_result: AnalysisRunResult | None,
    ) -> tuple[streamlit_app.SetupState, bool, object]:
        submit = should_submit["value"]
        should_submit["value"] = False
        return (
            streamlit_app.SetupState(
                flow_key="full",
                cv_uploaded=DummyUpload("resume.pdf", b"resume"),
                job_description_mode="paste",
                job_description_text="role text",
                job_description_uploaded=None,
                requested_tones=("formal", "concise"),
            ),
            submit,
            _FakeProgressRegion(),
        )

    monkeypatch.setattr(
        streamlit_app,
        "_render_review_setup",
        fake_render_review_setup,
    )
    monkeypatch.setattr(
        streamlit_app,
        "build_orchestrator",
        lambda settings=None: recording_orchestrator,
    )

    def fake_persist(uploaded_file: DummyUpload, *, prefix: str) -> Path:
        assert prefix == "cv"
        staged_cv_path.write_bytes(uploaded_file.getbuffer())
        return staged_cv_path

    monkeypatch.setattr(streamlit_app, "persist_uploaded_file", fake_persist)
    monkeypatch.setattr(
        streamlit_app,
        "cleanup_temp_files",
        lambda paths: cleaned_paths.extend(paths),
    )

    app = AppTest.from_string("from ai_cv_assistant.ui import streamlit_app\nstreamlit_app.main()")
    app.session_state[streamlit_app.ERROR_STATE_KEY] = "Old error"
    app.session_state[streamlit_app.INPUT_ERROR_STATE_KEY] = "Old input error"

    app.run()

    assert recording_orchestrator.last_call == (
        "full",
        {
            "cv_file_path": staged_cv_path,
            "job_description_text": "role text",
            "job_description_file_path": None,
            "requested_tones": ("formal", "concise"),
        },
    )
    assert cleaned_paths == [staged_cv_path]
    assert app.session_state[streamlit_app.ERROR_STATE_KEY] is None
    assert app.session_state[streamlit_app.INPUT_ERROR_STATE_KEY] is None
    assert "Review Summary" in rendered_markdown(app)
    assert len(app.error) == 0


def test_streamlit_app_ignores_duplicate_submit_while_review_is_running(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recording_orchestrator = RecordingOrchestrator(build_analysis_result())

    monkeypatch.setattr(
        streamlit_app,
        "_render_review_setup",
        lambda latest_result: (
            streamlit_app.SetupState(
                flow_key="full",
                cv_uploaded=DummyUpload("resume.pdf", b"resume"),
                job_description_mode="paste",
                job_description_text="role text",
                job_description_uploaded=None,
                requested_tones=("formal", "concise"),
            ),
            True,
            _FakeProgressRegion(),
        ),
    )
    monkeypatch.setattr(
        streamlit_app,
        "build_orchestrator",
        lambda settings=None: recording_orchestrator,
    )

    app = AppTest.from_string("from ai_cv_assistant.ui import streamlit_app\nstreamlit_app.main()")
    app.session_state[streamlit_app.RUNNING_STATE_KEY] = True

    app.run()

    assert recording_orchestrator.last_call is None
    assert app.session_state[streamlit_app.RUNNING_STATE_KEY] is True


def test_streamlit_app_preserves_last_result_when_rerun_fails(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    staged_cv_path = tmp_path / "failed-rerun-cv.pdf"
    failing_orchestrator = FailingOrchestrator("Review service unavailable.")
    should_submit = {"value": True}

    def fake_render_review_setup(
        latest_result: AnalysisRunResult | None,
    ) -> tuple[streamlit_app.SetupState, bool, object]:
        submit = should_submit["value"]
        should_submit["value"] = False
        return (
            streamlit_app.SetupState(
                flow_key="full",
                cv_uploaded=DummyUpload("resume.pdf", b"resume"),
                job_description_mode="paste",
                job_description_text="role text",
                job_description_uploaded=None,
                requested_tones=("formal", "concise"),
            ),
            submit,
            _FakeProgressRegion(),
        )

    monkeypatch.setattr(
        streamlit_app,
        "_render_review_setup",
        fake_render_review_setup,
    )
    monkeypatch.setattr(
        streamlit_app,
        "build_orchestrator",
        lambda settings=None: failing_orchestrator,
    )
    monkeypatch.setattr(
        streamlit_app,
        "persist_uploaded_file",
        lambda uploaded_file, *, prefix: staged_cv_path,
    )
    monkeypatch.setattr(streamlit_app, "cleanup_temp_files", lambda paths: None)

    previous_result = build_analysis_result()
    app = AppTest.from_string("from ai_cv_assistant.ui import streamlit_app\nstreamlit_app.main()")
    app.session_state[streamlit_app.RESULT_STATE_KEY] = previous_result
    app.session_state[streamlit_app.FLOW_STATE_KEY] = "Full Review"

    app.run()

    assert app.session_state[streamlit_app.RESULT_STATE_KEY] == previous_result
    assert app.error[0].value == "Review service unavailable."
    assert any(
        info.value == "Your last completed review is still shown below. Fix the issue, then rerun."
        for info in app.info
    )
    markdown = rendered_markdown(app)
    assert len(app.tabs) == 0
    assert_has_guided_review_sections(
        markdown,
        "Candidate Profile",
        "ATS Audit",
        "Role Fit",
        "Rewrite Plan",
        "Cover Letters",
        "Interview Prep",
        "Trust Check",
    )
    assert_contains_result_labels(markdown, "Share and Archive")


def test_streamlit_app_runs_ats_only_without_job_description(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    recording_orchestrator = RecordingOrchestrator(build_analysis_result())
    staged_cv_path = tmp_path / "ats-only-cv.pdf"
    should_submit = {"value": True}

    def fake_render_review_setup(
        latest_result: AnalysisRunResult | None,
    ) -> tuple[streamlit_app.SetupState, bool, object]:
        submit = should_submit["value"]
        should_submit["value"] = False
        return (
            streamlit_app.SetupState(
                flow_key="ats_only",
                cv_uploaded=DummyUpload("resume.pdf", b"resume"),
                job_description_mode="paste",
                job_description_text="",
                job_description_uploaded=None,
                requested_tones=("formal", "concise"),
            ),
            submit,
            _FakeProgressRegion(),
        )

    monkeypatch.setattr(
        streamlit_app,
        "_render_review_setup",
        fake_render_review_setup,
    )
    monkeypatch.setattr(
        streamlit_app,
        "build_orchestrator",
        lambda settings=None: recording_orchestrator,
    )
    monkeypatch.setattr(
        streamlit_app,
        "persist_uploaded_file",
        lambda uploaded_file, *, prefix: staged_cv_path,
    )
    monkeypatch.setattr(streamlit_app, "cleanup_temp_files", lambda paths: None)

    app = AppTest.from_string("from ai_cv_assistant.ui import streamlit_app\nstreamlit_app.main()")

    app.run()

    assert recording_orchestrator.last_call == (
        "ats_only",
        {
            "cv_file_path": staged_cv_path,
            "job_description_text": None,
            "job_description_file_path": None,
        },
    )
    assert app.session_state[streamlit_app.ERROR_STATE_KEY] is None


def test_streamlit_app_runs_cover_letter_only_flow(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    recording_orchestrator = RecordingOrchestrator(build_cover_letter_only_result())
    staged_cv_path = tmp_path / "cover-letter-only-cv.pdf"
    should_submit = {"value": True}

    def fake_render_review_setup(
        latest_result: AnalysisRunResult | None,
    ) -> tuple[streamlit_app.SetupState, bool, object]:
        submit = should_submit["value"]
        should_submit["value"] = False
        return (
            streamlit_app.SetupState(
                flow_key="cover_letter_only",
                cv_uploaded=DummyUpload("resume.pdf", b"resume"),
                job_description_mode="paste",
                job_description_text="role text",
                job_description_uploaded=None,
                requested_tones=("formal", "concise"),
            ),
            submit,
            _FakeProgressRegion(),
        )

    monkeypatch.setattr(
        streamlit_app,
        "_render_review_setup",
        fake_render_review_setup,
    )
    monkeypatch.setattr(
        streamlit_app,
        "build_orchestrator",
        lambda settings=None: recording_orchestrator,
    )
    monkeypatch.setattr(
        streamlit_app,
        "persist_uploaded_file",
        lambda uploaded_file, *, prefix: staged_cv_path,
    )
    monkeypatch.setattr(streamlit_app, "cleanup_temp_files", lambda paths: None)

    app = AppTest.from_string("from ai_cv_assistant.ui import streamlit_app\nstreamlit_app.main()")

    app.run()

    assert recording_orchestrator.last_call == (
        "cover_letter_only",
        {
            "cv_file_path": staged_cv_path,
            "job_description_text": "role text",
            "job_description_file_path": None,
            "requested_tones": ("formal", "concise"),
        },
    )
    assert app.session_state[streamlit_app.ERROR_STATE_KEY] is None
