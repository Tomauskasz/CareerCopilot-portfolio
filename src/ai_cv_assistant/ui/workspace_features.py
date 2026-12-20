"""Workspace feature panels mounted through the review extension slot seam."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from typing import Protocol

import streamlit as st

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators.errors import OrchestratorError
from ai_cv_assistant.orchestrators.keyword_placement_actions import (
    generate_keyword_placement_for_snapshot,
)
from ai_cv_assistant.orchestrators.run_diff_actions import diff_review_workspace_snapshots
from ai_cv_assistant.orchestrators.story_bank_actions import generate_story_bank_for_snapshot
from ai_cv_assistant.orchestrators.tailored_cv_actions import generate_tailored_cv_for_snapshot
from ai_cv_assistant.schemas.run_diff import AnalysisDiffResult
from ai_cv_assistant.schemas.tailored_cv import TailoredCVDraftPackage
from ai_cv_assistant.schemas.workspace import ReviewWorkspaceSnapshot, RunSummary
from ai_cv_assistant.ui.export import render_export_buttons
from ai_cv_assistant.ui.history import run_summary_label
from ai_cv_assistant.ui.io.run_diff_exports import build_run_diff_export_payload
from ai_cv_assistant.ui.render import (
    ReviewWorkspaceExtensionSlot,
    render_keyword_placement_section,
    render_run_diff_section,
    render_story_bank_section,
    render_tailored_cv_section,
)
from ai_cv_assistant.ui.state import (
    ACTIVE_RUN_SELECTION_STATE_KEY,
    RESULT_SOURCE_STATE_KEY,
    RESULT_STATE_KEY,
    ActiveRunSelection,
)

logger = logging.getLogger(__name__)


class WorkspaceFeatureOrchestratorProtocol(Protocol):
    """Workspace operations needed by mounted feature panels."""

    def list_session_runs(self, session_id: str) -> tuple[RunSummary, ...]:
        """Return persisted runs for one session."""
        ...

    def load_review_workspace_snapshot(
        self,
        *,
        session_id: str,
        run_id: str,
    ) -> ReviewWorkspaceSnapshot:
        """Load one typed workspace snapshot."""
        ...

    def load_persisted_run_result(
        self,
        *,
        session_id: str,
        run_id: str,
    ) -> object:
        """Reload the current persisted run result for UI state refresh."""
        ...


def build_review_workspace_feature_slots(
    *,
    current_result: object,
    orchestrator: WorkspaceFeatureOrchestratorProtocol,
    settings: AppSettings,
) -> tuple[ReviewWorkspaceExtensionSlot, ...]:
    """Build mounted workspace feature slots for the currently open run."""

    snapshot = _load_current_snapshot(current_result=current_result, orchestrator=orchestrator)
    if snapshot is None:
        return ()

    session_runs = _load_session_runs(snapshot, orchestrator=orchestrator)
    slots: list[ReviewWorkspaceExtensionSlot] = []

    if _can_render_keyword_planner(snapshot):
        slots.append(
            ReviewWorkspaceExtensionSlot(
                name="keyword planner",
                order=10,
                renderer=lambda context: _render_keyword_planner_panel(
                    snapshot=snapshot,
                    orchestrator=orchestrator,
                    settings=settings,
                ),
            )
        )
    if _can_render_story_bank(snapshot):
        slots.append(
            ReviewWorkspaceExtensionSlot(
                name="story bank",
                order=20,
                renderer=lambda context: _render_story_bank_panel(
                    snapshot=snapshot,
                    orchestrator=orchestrator,
                    settings=settings,
                ),
            )
        )
    if _can_render_tailored_draft(snapshot):
        slots.append(
            ReviewWorkspaceExtensionSlot(
                name="tailored draft",
                order=30,
                renderer=lambda context: _render_tailored_cv_panel(
                    snapshot=snapshot,
                    orchestrator=orchestrator,
                    settings=settings,
                ),
            )
        )
    if len(session_runs) > 1:
        slots.append(
            ReviewWorkspaceExtensionSlot(
                name="run diff",
                order=40,
                renderer=lambda context: _render_run_diff_panel(
                    snapshot=snapshot,
                    session_runs=session_runs,
                    orchestrator=orchestrator,
                ),
            )
        )

    return tuple(slots)


def _load_current_snapshot(
    *,
    current_result: object,
    orchestrator: WorkspaceFeatureOrchestratorProtocol,
) -> ReviewWorkspaceSnapshot | None:
    session = getattr(current_result, "session", None)
    session_id = getattr(session, "session_id", None)
    run_id = getattr(session, "active_run_id", None)
    if not isinstance(session_id, str) or not isinstance(run_id, str) or not run_id:
        return None
    try:
        return orchestrator.load_review_workspace_snapshot(session_id=session_id, run_id=run_id)
    except OrchestratorError:
        logger.exception("Workspace snapshot could not be loaded for mounted feature panels.")
        return None


def _load_session_runs(
    snapshot: ReviewWorkspaceSnapshot,
    *,
    orchestrator: WorkspaceFeatureOrchestratorProtocol,
) -> tuple[RunSummary, ...]:
    try:
        return orchestrator.list_session_runs(snapshot.session.session_id)
    except OrchestratorError:
        logger.exception("Workspace runs could not be loaded for diff panel.")
        return ()


def _can_render_keyword_planner(snapshot: ReviewWorkspaceSnapshot) -> bool:
    return (
        snapshot.parsed_document is not None
        and snapshot.candidate_profile is not None
        and snapshot.ats_audit is not None
        and snapshot.match_analysis is not None
    )


def _can_render_story_bank(snapshot: ReviewWorkspaceSnapshot) -> bool:
    return (
        snapshot.parsed_document is not None
        and snapshot.candidate_profile is not None
        and snapshot.match_analysis is not None
    )


def _can_render_tailored_draft(snapshot: ReviewWorkspaceSnapshot) -> bool:
    return (
        snapshot.parsed_document is not None
        and snapshot.candidate_profile is not None
        and snapshot.match_analysis is not None
        and snapshot.cv_rewrite is not None
    )


def _render_keyword_planner_panel(
    *,
    snapshot: ReviewWorkspaceSnapshot,
    orchestrator: WorkspaceFeatureOrchestratorProtocol,
    settings: AppSettings,
) -> None:
    st.caption("Turn ATS and fit gaps into section-aware placement guidance.")
    if snapshot.keyword_placement_plan is None:
        if st.button(
            "Generate keyword placement plan",
            key=f"keyword-plan-generate-{snapshot.session.session_id}-{snapshot.run.run_id}",
            use_container_width=True,
        ):
            _run_snapshot_action(
                action=lambda: generate_keyword_placement_for_snapshot(
                    snapshot,
                    settings=settings,
                ),
                pending_message="Generating keyword placement guidance...",
                snapshot=snapshot,
                orchestrator=orchestrator,
            )
        return

    if st.button(
        "Regenerate keyword placement plan",
        key=f"keyword-plan-regenerate-{snapshot.session.session_id}-{snapshot.run.run_id}",
        use_container_width=True,
    ):
        _run_snapshot_action(
            action=lambda: generate_keyword_placement_for_snapshot(
                snapshot,
                settings=settings,
            ),
            pending_message="Regenerating keyword placement guidance...",
            snapshot=snapshot,
            orchestrator=orchestrator,
        )
    render_export_buttons(
        kind="keyword_placement_plan",
        payload=snapshot.keyword_placement_plan,
        file_stem="keyword-placement-plan",
        key_prefix=f"keyword-plan-export-{snapshot.session.session_id}-{snapshot.run.run_id}",
    )
    render_keyword_placement_section(snapshot.keyword_placement_plan, include_covered=False)


def _render_story_bank_panel(
    *,
    snapshot: ReviewWorkspaceSnapshot,
    orchestrator: WorkspaceFeatureOrchestratorProtocol,
    settings: AppSettings,
) -> None:
    st.caption("Build reusable grounded stories for interviews, summaries, and letters.")
    if snapshot.story_bank is None:
        if st.button(
            "Generate story bank",
            key=f"story-bank-generate-{snapshot.session.session_id}-{snapshot.run.run_id}",
            use_container_width=True,
        ):
            _run_snapshot_action(
                action=lambda: generate_story_bank_for_snapshot(
                    snapshot,
                    settings=settings,
                ),
                pending_message="Generating story bank...",
                snapshot=snapshot,
                orchestrator=orchestrator,
            )
        return

    if st.button(
        "Regenerate story bank",
        key=f"story-bank-regenerate-{snapshot.session.session_id}-{snapshot.run.run_id}",
        use_container_width=True,
    ):
        _run_snapshot_action(
            action=lambda: generate_story_bank_for_snapshot(
                snapshot,
                settings=settings,
            ),
            pending_message="Regenerating story bank...",
            snapshot=snapshot,
            orchestrator=orchestrator,
        )
    render_export_buttons(
        kind="story_bank",
        payload=snapshot.story_bank,
        file_stem="story-bank",
        key_prefix=f"story-bank-export-{snapshot.session.session_id}-{snapshot.run.run_id}",
    )
    render_story_bank_section(snapshot.story_bank)


def _render_tailored_cv_panel(
    *,
    snapshot: ReviewWorkspaceSnapshot,
    orchestrator: WorkspaceFeatureOrchestratorProtocol,
    settings: AppSettings,
) -> None:
    st.caption(
        "Generate a full tailored CV draft from the rewrite context and keep the review trail visible."
    )
    package = _tailored_cv_package(snapshot)
    if package is None:
        if st.button(
            "Generate tailored CV draft",
            key=f"tailored-cv-generate-{snapshot.session.session_id}-{snapshot.run.run_id}",
            use_container_width=True,
        ):
            _run_snapshot_action(
                action=lambda: generate_tailored_cv_for_snapshot(
                    snapshot,
                    settings=settings,
                ),
                pending_message="Generating tailored CV draft...",
                snapshot=snapshot,
                orchestrator=orchestrator,
            )
        return

    if st.button(
        "Regenerate tailored CV draft",
        key=f"tailored-cv-regenerate-{snapshot.session.session_id}-{snapshot.run.run_id}",
        use_container_width=True,
    ):
        _run_snapshot_action(
            action=lambda: generate_tailored_cv_for_snapshot(
                snapshot,
                settings=settings,
            ),
            pending_message="Regenerating tailored CV draft...",
            snapshot=snapshot,
            orchestrator=orchestrator,
        )
    render_export_buttons(
        kind="tailored_cv_draft",
        payload=package,
        file_stem="tailored-cv-draft",
        key_prefix=f"tailored-cv-export-{snapshot.session.session_id}-{snapshot.run.run_id}",
    )
    render_tailored_cv_section(package)


def _render_run_diff_panel(
    *,
    snapshot: ReviewWorkspaceSnapshot,
    session_runs: Sequence[RunSummary],
    orchestrator: WorkspaceFeatureOrchestratorProtocol,
) -> None:
    comparable_runs = [run for run in session_runs if run.run_id != snapshot.run.run_id]
    if not comparable_runs:
        st.caption("No other saved runs are available to compare against this review.")
        return

    selected_run = st.selectbox(
        "Compare against",
        options=comparable_runs,
        format_func=run_summary_label,
        key=f"run-diff-select-{snapshot.session.session_id}-{snapshot.run.run_id}",
    )
    try:
        base_snapshot = orchestrator.load_review_workspace_snapshot(
            session_id=selected_run.session_id,
            run_id=selected_run.run_id,
        )
    except OrchestratorError as exc:
        st.error(str(exc))
        return

    diff = diff_review_workspace_snapshots(base_snapshot, snapshot)
    _render_run_diff_exports(
        diff, current_run_id=snapshot.run.run_id, compare_run_id=selected_run.run_id
    )
    render_run_diff_section(diff)


def _render_run_diff_exports(
    diff: AnalysisDiffResult,
    *,
    current_run_id: str,
    compare_run_id: str,
) -> None:
    render_export_buttons(
        kind="run_diff",
        payload=diff,
        file_stem=f"run-diff-{compare_run_id}-to-{current_run_id}",
        key_prefix=f"run-diff-export-{compare_run_id}-{current_run_id}",
    )
    json_col = st.columns(1, gap="small")[0]
    with json_col:
        st.download_button(
            label="Download diff JSON",
            data=build_run_diff_export_payload(diff),
            file_name=f"run-diff-{compare_run_id}-to-{current_run_id}.json",
            mime="application/json",
            use_container_width=True,
            type="secondary",
        )


def _tailored_cv_package(snapshot: ReviewWorkspaceSnapshot) -> TailoredCVDraftPackage | None:
    if (
        snapshot.tailored_cv_draft is None
        or snapshot.tailored_cv_grounding_review is None
        or snapshot.tailored_cv_claim_review is None
    ):
        return None
    path_lookup = {
        pointer.artifact_key: pointer.path for pointer in snapshot.manifest.artifact_paths
    }
    return TailoredCVDraftPackage(
        draft=snapshot.tailored_cv_draft,
        grounding_review=snapshot.tailored_cv_grounding_review,
        claim_review=snapshot.tailored_cv_claim_review,
        draft_path=path_lookup.get("tailored_cv_draft"),
        grounding_review_path=path_lookup.get("tailored_cv_grounding_review"),
        claim_review_path=path_lookup.get("tailored_cv_claim_review"),
    )


def _refresh_open_result(
    snapshot: ReviewWorkspaceSnapshot,
    *,
    orchestrator: WorkspaceFeatureOrchestratorProtocol,
) -> None:
    refreshed_result = orchestrator.load_persisted_run_result(
        session_id=snapshot.session.session_id,
        run_id=snapshot.run.run_id,
    )
    st.session_state[RESULT_STATE_KEY] = refreshed_result
    st.session_state[ACTIVE_RUN_SELECTION_STATE_KEY] = ActiveRunSelection(
        session_id=snapshot.session.session_id,
        run_id=snapshot.run.run_id,
    )
    if RESULT_SOURCE_STATE_KEY not in st.session_state:
        st.session_state[RESULT_SOURCE_STATE_KEY] = "history"
    st.rerun()


def _run_snapshot_action(
    *,
    action: Callable[[], object],
    pending_message: str,
    snapshot: ReviewWorkspaceSnapshot,
    orchestrator: WorkspaceFeatureOrchestratorProtocol,
) -> None:
    try:
        with st.spinner(pending_message):
            action()
        _refresh_open_result(snapshot, orchestrator=orchestrator)
    except Exception as exc:
        logger.exception("Mounted workspace feature action failed.")
        st.error(str(exc))


__all__ = ["build_review_workspace_feature_slots"]
