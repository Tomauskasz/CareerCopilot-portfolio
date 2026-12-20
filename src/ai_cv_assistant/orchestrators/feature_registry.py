"""Helpers for registering additive feature artifacts on an existing run."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.session import SessionStatus
from ai_cv_assistant.schemas.workspace import (
    ReviewWorkspaceSnapshot,
    RunArtifactPointer,
    WorkspaceMetricValue,
)
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.run_store import RunStore


def register_snapshot_feature_artifacts(
    snapshot: ReviewWorkspaceSnapshot,
    *,
    artifact_pointers: Iterable[RunArtifactPointer],
    warning_messages: Iterable[str] = (),
    latest_result_metrics: Mapping[str, WorkspaceMetricValue] | None = None,
    settings: AppSettings | None = None,
    artifact_store: ArtifactStore | None = None,
    run_store: RunStore | None = None,
) -> ReviewWorkspaceSnapshot:
    """Persist updated manifest metadata for additive feature artifacts."""

    resolved_settings = settings or AppSettings()
    resolved_artifact_store = artifact_store or ArtifactStore(settings=resolved_settings)
    resolved_run_store = run_store or RunStore(settings=resolved_settings)
    merged_pointers = _merge_artifact_pointers(snapshot.manifest.artifact_paths, artifact_pointers)
    merged_warnings = _merge_warnings(snapshot.manifest.warnings, warning_messages)
    status = _status_with_feature_warnings(snapshot.run.status, merged_warnings)
    manifest = snapshot.manifest.model_copy(
        update={
            "status": status,
            "warning_count": len(merged_warnings),
            "warnings": merged_warnings,
            "artifact_paths": merged_pointers,
            "latest_result_metrics": {
                **snapshot.manifest.latest_result_metrics,
                **(dict(latest_result_metrics) if latest_result_metrics is not None else {}),
            },
        }
    )
    manifest_path = resolved_artifact_store.save_run_manifest(manifest)
    resolved_run_store.upsert_run(manifest, manifest_path=str(manifest_path))
    return snapshot.model_copy(
        update={
            "run": snapshot.run.model_copy(
                update={
                    "status": manifest.status,
                    "warning_count": manifest.warning_count,
                    "latest_result_metrics": manifest.latest_result_metrics,
                }
            ),
            "manifest": manifest,
        }
    )


def _merge_artifact_pointers(
    existing: Iterable[RunArtifactPointer],
    new_pointers: Iterable[RunArtifactPointer],
) -> list[RunArtifactPointer]:
    merged: dict[str, RunArtifactPointer] = {pointer.artifact_key: pointer for pointer in existing}
    for pointer in new_pointers:
        merged[pointer.artifact_key] = pointer
    return list(merged.values())


def _merge_warnings(existing: Iterable[str], new_warnings: Iterable[str]) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for warning in [*existing, *new_warnings]:
        cleaned_warning = warning.strip()
        if not cleaned_warning or cleaned_warning in seen:
            continue
        seen.add(cleaned_warning)
        merged.append(cleaned_warning)
    return merged


def _status_with_feature_warnings(
    status: SessionStatus,
    warnings: list[str],
) -> SessionStatus:
    if status != "completed" or not warnings:
        return status
    return "completed_with_warnings"


__all__ = ["register_snapshot_feature_artifacts"]
