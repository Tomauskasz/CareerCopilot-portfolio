"""Opt-in keyword placement actions for a loaded workspace snapshot."""

from __future__ import annotations

from typing import Protocol

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators.errors import OrchestratorInputError
from ai_cv_assistant.orchestrators.feature_registry import register_snapshot_feature_artifacts
from ai_cv_assistant.schemas.keyword_planner import KeywordPlacementPlanResult
from ai_cv_assistant.schemas.workspace import ReviewWorkspaceSnapshot, RunArtifactPointer
from ai_cv_assistant.services.keyword_placement_planner_service import (
    KeywordPlacementPlannerService,
)
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.run_store import RunStore


class KeywordPlacementPlannerServiceProtocol(Protocol):
    """Generate a keyword placement plan from loaded run context."""

    def plan_keyword_placement(self, **kwargs: object) -> KeywordPlacementPlanResult:
        """Return a generated keyword placement plan."""
        ...


def generate_keyword_placement_for_snapshot(
    snapshot: ReviewWorkspaceSnapshot,
    *,
    service: KeywordPlacementPlannerServiceProtocol | None = None,
    settings: AppSettings | None = None,
    artifact_store: ArtifactStore | None = None,
    run_store: RunStore | None = None,
) -> KeywordPlacementPlanResult:
    """Generate and register a keyword placement artifact for one loaded run."""

    if snapshot.parsed_document is None:
        raise OrchestratorInputError("Keyword placement planning requires a parsed CV.")
    if snapshot.candidate_profile is None:
        raise OrchestratorInputError("Keyword placement planning requires a candidate profile.")
    if snapshot.ats_audit is None:
        raise OrchestratorInputError("Keyword placement planning requires an ATS audit.")
    if snapshot.match_analysis is None:
        raise OrchestratorInputError("Keyword placement planning requires match analysis.")

    resolved_settings = settings or AppSettings()
    resolved_artifact_store = artifact_store or ArtifactStore(settings=resolved_settings)
    plan = (service or KeywordPlacementPlannerService()).plan_keyword_placement(
        parsed_cv=snapshot.parsed_document,
        candidate_profile=snapshot.candidate_profile,
        ats_audit=snapshot.ats_audit,
        match_analysis=snapshot.match_analysis,
        job_description=snapshot.job_description,
    )
    artifact_path = resolved_artifact_store.save_json_artifact(
        snapshot.session.session_id,
        "keyword_placement_plan",
        plan,
        run_id=snapshot.run.run_id,
    )
    register_snapshot_feature_artifacts(
        snapshot,
        artifact_pointers=[
            RunArtifactPointer(artifact_key="keyword_placement_plan", path=str(artifact_path))
        ],
        settings=resolved_settings,
        artifact_store=resolved_artifact_store,
        run_store=run_store,
    )
    return plan


__all__ = ["generate_keyword_placement_for_snapshot"]
