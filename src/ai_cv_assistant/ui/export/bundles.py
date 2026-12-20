"""ZIP bundle helpers for shared human-facing and debug exports."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from ai_cv_assistant.ui.export.models import ExportDownload


@dataclass(frozen=True, slots=True)
class BundleArtifact:
    """One file entry to include in an export bundle."""

    path: str
    data: bytes


@dataclass(frozen=True, slots=True)
class ExportBundleMetadata:
    """Descriptive metadata written into an export packet."""

    flow_label: str | None = None
    session_id: str | None = None
    root_json_file_name: str | None = None


def build_export_bundle(
    *,
    human_exports: Sequence[ExportDownload],
    json_exports: Sequence[BundleArtifact],
    metadata: ExportBundleMetadata | None = None,
) -> bytes:
    """Build a ZIP bundle containing human-facing and JSON export files."""

    bundle_metadata = metadata or ExportBundleMetadata()
    document_entries = [f"documents/{export.file_name}" for export in human_exports]
    json_entries = [f"json/{artifact.path}" for artifact in json_exports]
    buffer = BytesIO()
    with ZipFile(buffer, mode="w", compression=ZIP_DEFLATED) as archive:
        archive.writestr(
            "README.txt",
            _build_bundle_readme(
                metadata=bundle_metadata,
                document_entries=document_entries,
                json_entries=json_entries,
            ),
        )
        archive.writestr(
            "manifest.json",
            json.dumps(
                _build_bundle_manifest(
                    metadata=bundle_metadata,
                    document_entries=document_entries,
                    json_entries=json_entries,
                ),
                indent=2,
                ensure_ascii=True,
            ),
        )
        for export in human_exports:
            archive.writestr(f"documents/{export.file_name}", export.data)
        for artifact in json_exports:
            archive.writestr(f"json/{artifact.path}", artifact.data)
    return buffer.getvalue()


def _build_bundle_readme(
    *,
    metadata: ExportBundleMetadata,
    document_entries: Sequence[str],
    json_entries: Sequence[str],
) -> str:
    lines = [
        "CareerCopilot export packet",
        "",
        "This packet contains the reusable documents from your review plus the underlying JSON exports.",
    ]
    if metadata.flow_label:
        lines.append(f"Flow: {metadata.flow_label}")
    if metadata.session_id:
        lines.append(f"Session: {metadata.session_id}")
    if metadata.root_json_file_name:
        lines.append(f"Main review data file: json/{metadata.root_json_file_name}")
    lines.extend(
        [
            "",
            "Folders:",
            "- documents/: files meant for reading, editing, printing, or sharing.",
            "- json/: machine-readable exports for debugging, testing, or automation.",
            "",
            "Included documents:",
            *[f"- {entry}" for entry in document_entries],
            "",
            "Included JSON artifacts:",
            *[f"- {entry}" for entry in json_entries],
        ]
    )
    return "\n".join(lines).strip()


def _build_bundle_manifest(
    *,
    metadata: ExportBundleMetadata,
    document_entries: Sequence[str],
    json_entries: Sequence[str],
) -> dict[str, object]:
    return {
        "flow": metadata.flow_label,
        "session_id": metadata.session_id,
        "root_json_file": metadata.root_json_file_name,
        "entries": [
            *[{"path": path, "category": "document"} for path in document_entries],
            *[{"path": path, "category": "json"} for path in json_entries],
        ],
    }


__all__ = [
    "BundleArtifact",
    "ExportBundleMetadata",
    "build_export_bundle",
]
