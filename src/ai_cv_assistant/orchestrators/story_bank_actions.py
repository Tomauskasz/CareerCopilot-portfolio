"""Opt-in story-bank actions for a loaded workspace snapshot."""

from __future__ import annotations

from typing import Protocol

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators.errors import OrchestratorInputError
from ai_cv_assistant.orchestrators.feature_registry import register_snapshot_feature_artifacts
from ai_cv_assistant.schemas.story_bank import StoryBankGenerationPackage
from ai_cv_assistant.schemas.workspace import ReviewWorkspaceSnapshot, RunArtifactPointer
from ai_cv_assistant.services.story_bank_service import StoryBankService
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.run_store import RunStore


class StoryBankServiceProtocol(Protocol):
    """Generate a story bank from loaded run context."""

    def generate_story_bank(self, *args: object, **kwargs: object) -> StoryBankGenerationPackage:
        """Return a generated story-bank package."""
        ...


def generate_story_bank_for_snapshot(
    snapshot: ReviewWorkspaceSnapshot,
    *,
    service: StoryBankServiceProtocol | None = None,
    settings: AppSettings | None = None,
    artifact_store: ArtifactStore | None = None,
    run_store: RunStore | None = None,
) -> StoryBankGenerationPackage:
    """Generate and register a story-bank artifact for one loaded run."""

    if snapshot.parsed_document is None:
        raise OrchestratorInputError("Story bank generation requires a parsed CV.")
    if snapshot.candidate_profile is None:
        raise OrchestratorInputError("Story bank generation requires a candidate profile.")
    if snapshot.match_analysis is None:
        raise OrchestratorInputError("Story bank generation requires match analysis.")

    resolved_settings = settings or AppSettings()
    resolved_artifact_store = artifact_store or ArtifactStore(settings=resolved_settings)
    package = (service or StoryBankService(settings=resolved_settings)).generate_story_bank(
        snapshot.candidate_profile,
        snapshot.parsed_document,
        snapshot.match_analysis,
        interview_prep_result=snapshot.interview_prep,
        job_description=snapshot.job_description,
    )
    artifact_path = resolved_artifact_store.save_json_artifact(
        snapshot.session.session_id,
        "story_bank",
        package.story_bank,
        run_id=snapshot.run.run_id,
    )
    register_snapshot_feature_artifacts(
        snapshot,
        artifact_pointers=[RunArtifactPointer(artifact_key="story_bank", path=str(artifact_path))],
        warning_messages=package.warnings,
        settings=resolved_settings,
        artifact_store=resolved_artifact_store,
        run_store=run_store,
    )
    return package


__all__ = ["generate_story_bank_for_snapshot"]
