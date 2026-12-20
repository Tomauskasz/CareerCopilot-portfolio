"""Opt-in tailored CV actions for a loaded workspace snapshot."""

from __future__ import annotations

from typing import Protocol

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.orchestrators.errors import OrchestratorInputError
from ai_cv_assistant.orchestrators.feature_registry import register_snapshot_feature_artifacts
from ai_cv_assistant.schemas.document import ParsedDocument
from ai_cv_assistant.schemas.tailored_cv import TailoredCVDraftPackage
from ai_cv_assistant.schemas.workspace import ReviewWorkspaceSnapshot, RunArtifactPointer
from ai_cv_assistant.services.tailored_cv_draft_service import TailoredCVDraftService
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.run_store import RunStore


class TailoredCVDraftServiceProtocol(Protocol):
    """Generate a tailored CV draft from loaded run context."""

    def generate_tailored_cv_draft(
        self,
        candidate_profile: object,
        parsed_document: object,
        match_result: object,
        session_id: str,
        *,
        job_description: ParsedDocument | None = None,
        revision_feedback: str | None = None,
        run_id: str | None = None,
    ) -> TailoredCVDraftPackage:
        """Generate a persisted tailored CV package."""
        ...


def generate_tailored_cv_for_snapshot(
    snapshot: ReviewWorkspaceSnapshot,
    *,
    service: TailoredCVDraftServiceProtocol | None = None,
    settings: AppSettings | None = None,
    artifact_store: ArtifactStore | None = None,
    run_store: RunStore | None = None,
    revision_feedback: str | None = None,
) -> TailoredCVDraftPackage:
    """Generate a tailored CV draft from an already loaded run snapshot."""

    if snapshot.candidate_profile is None:
        raise OrchestratorInputError("Tailored CV draft generation requires a candidate profile.")
    if snapshot.parsed_document is None:
        raise OrchestratorInputError("Tailored CV draft generation requires a parsed CV.")
    if snapshot.match_analysis is None:
        raise OrchestratorInputError("Tailored CV draft generation requires match analysis.")

    resolved_settings = settings or AppSettings()
    resolved_service = service or TailoredCVDraftService(settings=resolved_settings)
    package = resolved_service.generate_tailored_cv_draft(
        snapshot.candidate_profile,
        snapshot.parsed_document,
        snapshot.match_analysis,
        snapshot.session.session_id,
        job_description=snapshot.job_description,
        revision_feedback=revision_feedback,
        run_id=snapshot.run.run_id,
    )
    if (
        package.draft_path is None
        or package.grounding_review_path is None
        or package.claim_review_path is None
    ):
        raise OrchestratorInputError(
            "Tailored CV generation did not return the persisted artifact paths."
        )
    pointers = [
        RunArtifactPointer(artifact_key="tailored_cv_draft", path=package.draft_path),
        RunArtifactPointer(
            artifact_key="tailored_cv_grounding_review",
            path=package.grounding_review_path,
        ),
        RunArtifactPointer(
            artifact_key="tailored_cv_claim_review",
            path=package.claim_review_path,
        ),
    ]
    register_snapshot_feature_artifacts(
        snapshot,
        artifact_pointers=pointers,
        warning_messages=_tailored_cv_warning_messages(package),
        settings=resolved_settings,
        artifact_store=artifact_store,
        run_store=run_store,
    )
    return package


def _tailored_cv_warning_messages(package: TailoredCVDraftPackage) -> list[str]:
    warnings: list[str] = []
    if package.grounding_review.verdict != "pass":
        warnings.append(f"Tailored CV grounding review: {package.grounding_review.summary}")
    if package.claim_review.unsupported_findings:
        warnings.append(f"Tailored CV claim review: {package.claim_review.summary}")
    warnings.extend(f"Tailored CV note: {note}" for note in package.claim_review.advisory_notes)
    return warnings


__all__ = ["generate_tailored_cv_for_snapshot"]
