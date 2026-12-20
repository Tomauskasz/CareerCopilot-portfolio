from pathlib import Path
from typing import cast

import pytest
from pydantic import BaseModel

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.session import SessionState
from ai_cv_assistant.schemas.workspace import RunArtifactPointer, RunManifest
from ai_cv_assistant.storage.artifact_store import ArtifactStore
from ai_cv_assistant.storage.errors import ArtifactNotFoundError, ArtifactStoreError


def build_settings(tmp_path: Path) -> AppSettings:
    return AppSettings.model_validate({"DATA_DIR": str(tmp_path / "data")})


class SimpleArtifact(BaseModel):
    value: int


def test_save_upload_copies_source_file(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    source = tmp_path / "resume.pdf"
    source.write_text("pdf-bytes", encoding="utf-8")

    destination = store.save_upload("session-123", source)

    assert destination.name == "resume.pdf"
    assert destination.parent == tmp_path / "data" / "uploads" / "session-123"
    assert destination.read_text(encoding="utf-8") == "pdf-bytes"


def test_save_upload_allows_custom_target_name(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    source = tmp_path / "resume.pdf"
    source.write_text("pdf-bytes", encoding="utf-8")

    destination = store.save_upload("session-123", source, target_name="candidate-cv.pdf")

    assert destination.name == "candidate-cv.pdf"


@pytest.mark.parametrize(
    "target_name",
    ["../escape", "..\\escape", "nested/file.pdf", "nested\\file.pdf", "   ", ".", ".."],
)
def test_save_upload_rejects_invalid_target_name(tmp_path: Path, target_name: str) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    source = tmp_path / "resume.pdf"
    source.write_text("pdf-bytes", encoding="utf-8")

    with pytest.raises(ArtifactStoreError):
        store.save_upload("session-123", source, target_name=target_name)


def test_save_upload_uses_run_scoped_directory_when_run_id_provided(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    source = tmp_path / "resume.pdf"
    source.write_text("pdf-bytes", encoding="utf-8")

    destination = store.save_upload("session-123", source, run_id="run-123")

    assert destination.parent == tmp_path / "data" / "uploads" / "session-123" / "run-123"


def test_save_upload_rejects_invalid_session_id(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    source = tmp_path / "resume.pdf"
    source.write_text("pdf-bytes", encoding="utf-8")

    with pytest.raises(ArtifactStoreError):
        store.save_upload("../escape", source)


@pytest.mark.parametrize("session_id", ["..\\escape", "session\\child"])
def test_save_upload_rejects_invalid_session_id_with_windows_separators(
    tmp_path: Path, session_id: str
) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    source = tmp_path / "resume.pdf"
    source.write_text("pdf-bytes", encoding="utf-8")

    with pytest.raises(ArtifactStoreError):
        store.save_upload(session_id, source)


@pytest.mark.parametrize("run_id", ["../escape", "..\\escape", "run\\child"])
def test_save_upload_rejects_invalid_run_id(tmp_path: Path, run_id: str) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    source = tmp_path / "resume.pdf"
    source.write_text("pdf-bytes", encoding="utf-8")

    with pytest.raises(ArtifactStoreError):
        store.save_upload("session-123", source, run_id=run_id)


def test_save_upload_rejects_missing_source(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))

    with pytest.raises(ArtifactStoreError):
        store.save_upload("session-123", tmp_path / "missing.pdf")


def test_save_upload_cleans_up_temp_file_on_replace_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    source = tmp_path / "resume.pdf"
    source.write_text("pdf-bytes", encoding="utf-8")
    upload_dir = tmp_path / "data" / "uploads" / "session-123"
    original_replace = Path.replace

    def failing_replace(self: Path, target: str | Path) -> Path:
        if self.suffix == ".tmp":
            raise OSError("replace failed")
        return original_replace(self, target)

    monkeypatch.setattr(Path, "replace", failing_replace)

    with pytest.raises(ArtifactStoreError):
        store.save_upload("session-123", source)

    assert not (upload_dir / "resume.pdf").exists()
    assert list(upload_dir.glob("*.tmp")) == []


def test_save_upload_replace_failure_preserves_existing_destination(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    original = tmp_path / "resume-v1.pdf"
    updated = tmp_path / "resume-v2.pdf"
    original.write_text("old-bytes", encoding="utf-8")
    updated.write_text("new-bytes", encoding="utf-8")
    destination = store.save_upload("session-123", original, target_name="resume.pdf")
    upload_dir = tmp_path / "data" / "uploads" / "session-123"
    original_replace = Path.replace

    def failing_replace(self: Path, target: str | Path) -> Path:
        if self.suffix == ".tmp" and Path(target).exists():
            raise OSError("replace failed")
        return original_replace(self, target)

    monkeypatch.setattr(Path, "replace", failing_replace)

    with pytest.raises(ArtifactStoreError):
        store.save_upload("session-123", updated, target_name="resume.pdf")

    assert destination.read_text(encoding="utf-8") == "old-bytes"
    assert list(upload_dir.glob("*.tmp")) == []


def test_save_upload_atomically_replaces_existing_destination(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    first = tmp_path / "resume-v1.pdf"
    second = tmp_path / "resume-v2.pdf"
    first.write_text("old-bytes", encoding="utf-8")
    second.write_text("new-bytes", encoding="utf-8")

    destination = store.save_upload("session-123", first, target_name="resume.pdf")
    replaced = store.save_upload("session-123", second, target_name="resume.pdf")

    assert destination == replaced
    assert replaced.read_text(encoding="utf-8") == "new-bytes"


def test_save_and_load_json_artifact_roundtrip_with_model(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    session = SessionState.model_validate(
        {
            "session_id": "session-123",
            "status": "created",
            "created_at": "2026-03-20T10:00:00Z",
            "updated_at": "2026-03-20T10:00:00Z",
        }
    )

    artifact_path = store.save_json_artifact("session-123", "session_state", session)
    loaded = store.load_json_artifact("session-123", "session_state", model=SessionState)

    assert artifact_path.name == "session_state.json"
    assert artifact_path.parent == tmp_path / "data" / "artifacts" / "session-123"
    assert loaded.session_id == "session-123"


def test_save_and_load_json_artifact_roundtrip_with_run_id(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    session = SessionState.model_validate(
        {
            "session_id": "session-123",
            "status": "created",
            "created_at": "2026-03-20T10:00:00Z",
            "updated_at": "2026-03-20T10:00:00Z",
        }
    )

    artifact_path = store.save_json_artifact(
        "session-123", "session_state", session, run_id="run-123"
    )
    loaded = store.load_json_artifact(
        "session-123",
        "session_state",
        model=SessionState,
        run_id="run-123",
    )

    assert artifact_path.parent == tmp_path / "data" / "artifacts" / "session-123" / "run-123"
    assert loaded.session_id == "session-123"


def test_save_and_load_run_manifest_roundtrip(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    manifest = RunManifest.model_validate(
        {
            "session_id": "session-123",
            "run_id": "run-123",
            "flow_key": "full",
            "status": "completed",
            "started_at": "2026-04-11T09:00:00Z",
            "completed_at": "2026-04-11T09:02:00Z",
            "artifact_paths": [
                {
                    "artifact_key": "candidate_profile",
                    "path": str(
                        tmp_path
                        / "data"
                        / "artifacts"
                        / "session-123"
                        / "run-123"
                        / "candidate_profile.json"
                    ),
                }
            ],
            "latest_result_metrics": {"fit_score": 74},
        }
    )

    path = store.save_run_manifest(manifest)
    loaded = store.load_run_manifest("session-123", "run-123")

    assert path.name == "run_manifest.json"
    assert loaded.run_id == "run-123"
    assert loaded.latest_result_metrics["fit_score"] == 74


def test_load_json_artifact_at_path_rejects_paths_outside_requested_run(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    allowed = store.save_json_artifact(
        "session-123", "candidate_profile", SimpleArtifact(value=1), run_id="run-123"
    )
    disallowed = store.save_json_artifact(
        "session-123", "ats_audit", SimpleArtifact(value=2), run_id="run-999"
    )
    pointer = RunArtifactPointer(artifact_key="candidate_profile", path=str(disallowed))

    assert allowed.exists()
    with pytest.raises(ArtifactStoreError, match="does not belong"):
        store.load_artifact_pointer("session-123", "run-123", pointer, model=SimpleArtifact)


def test_save_json_artifact_rejects_non_model_payloads(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))

    with pytest.raises(ArtifactStoreError):
        store.save_json_artifact("session-123", "raw_payload", cast(BaseModel, {"value": 1}))


def test_list_artifacts_returns_sorted_json_files(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    store.save_json_artifact("session-123", "b_result", SimpleArtifact(value=2))
    store.save_json_artifact("session-123", "a_result", SimpleArtifact(value=1))
    extra_file = tmp_path / "data" / "artifacts" / "session-123" / "notes.txt"
    extra_file.write_text("ignore me", encoding="utf-8")

    artifact_names = [artifact.name for artifact in store.list_artifacts("session-123")]

    assert artifact_names == ["a_result.json", "b_result.json"]


def test_list_artifacts_includes_run_scoped_json_files(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    store.save_json_artifact("session-123", "a_result", SimpleArtifact(value=1), run_id="run-2")
    store.save_json_artifact("session-123", "b_result", SimpleArtifact(value=2), run_id="run-1")

    artifact_names = sorted(path.name for path in store.list_artifacts("session-123"))

    assert artifact_names == ["a_result.json", "b_result.json"]


def test_load_json_artifact_raises_for_missing_file(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))

    with pytest.raises(ArtifactNotFoundError):
        store.load_json_artifact("session-123", "missing")


def test_save_json_artifact_rejects_invalid_names(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))

    with pytest.raises(ArtifactStoreError):
        store.save_json_artifact("session-123", "../escape", SimpleArtifact(value=1))


@pytest.mark.parametrize("name", ["..\\escape", "child\\artifact"])
def test_save_json_artifact_rejects_invalid_names_with_windows_separators(
    tmp_path: Path, name: str
) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))

    with pytest.raises(ArtifactStoreError):
        store.save_json_artifact("session-123", name, SimpleArtifact(value=1))


def test_save_json_artifact_rejects_invalid_session_ids(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))

    with pytest.raises(ArtifactStoreError):
        store.save_json_artifact("../escape", "artifact", SimpleArtifact(value=1))


@pytest.mark.parametrize("session_id", ["..\\escape", "session\\child"])
def test_save_json_artifact_rejects_invalid_session_ids_with_windows_separators(
    tmp_path: Path, session_id: str
) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))

    with pytest.raises(ArtifactStoreError):
        store.save_json_artifact(session_id, "artifact", SimpleArtifact(value=1))


@pytest.mark.parametrize("run_id", ["../escape", "..\\escape", "run\\child"])
def test_save_json_artifact_rejects_invalid_run_id(tmp_path: Path, run_id: str) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))

    with pytest.raises(ArtifactStoreError):
        store.save_json_artifact("session-123", "artifact", SimpleArtifact(value=1), run_id=run_id)


@pytest.mark.parametrize("run_id", ["../escape", "..\\escape", "run\\child"])
def test_load_json_artifact_rejects_invalid_run_id(tmp_path: Path, run_id: str) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))

    with pytest.raises(ArtifactStoreError):
        store.load_json_artifact("session-123", "artifact", model=SimpleArtifact, run_id=run_id)


@pytest.mark.parametrize("run_id", ["../escape", "..\\escape", "run\\child"])
def test_list_artifacts_rejects_invalid_run_id(tmp_path: Path, run_id: str) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))

    with pytest.raises(ArtifactStoreError):
        store.list_artifacts("session-123", run_id=run_id)


def test_load_json_artifact_wraps_invalid_json(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    artifact_dir = tmp_path / "data" / "artifacts" / "session-123"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    (artifact_dir / "broken.json").write_text("{not-json", encoding="utf-8")

    with pytest.raises(ArtifactStoreError):
        store.load_json_artifact("session-123", "broken")


def test_load_json_artifact_wraps_model_validation_failures(tmp_path: Path) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    artifact_dir = tmp_path / "data" / "artifacts" / "session-123"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    (artifact_dir / "broken.json").write_text('{"unexpected": 1}', encoding="utf-8")

    with pytest.raises(ArtifactStoreError):
        store.load_json_artifact("session-123", "broken", model=SessionState)


def test_save_json_artifact_cleans_up_temp_file_on_replace_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    artifact_dir = tmp_path / "data" / "artifacts" / "session-123"
    original_replace = Path.replace

    def failing_replace(self: Path, target: str | Path) -> Path:
        if self.suffix == ".tmp":
            raise OSError("replace failed")
        return original_replace(self, target)

    monkeypatch.setattr(Path, "replace", failing_replace)

    with pytest.raises(ArtifactStoreError):
        store.save_json_artifact("session-123", "broken", SimpleArtifact(value=1))

    assert not (artifact_dir / "broken.json").exists()
    assert list(artifact_dir.glob("*.tmp")) == []


def test_save_json_artifact_replace_failure_preserves_existing_destination(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = ArtifactStore(settings=build_settings(tmp_path))
    store.save_json_artifact("session-123", "result", SimpleArtifact(value=1))
    artifact_dir = tmp_path / "data" / "artifacts" / "session-123"
    original_replace = Path.replace

    def failing_replace(self: Path, target: str | Path) -> Path:
        if self.suffix == ".tmp" and Path(target).exists():
            raise OSError("replace failed")
        return original_replace(self, target)

    monkeypatch.setattr(Path, "replace", failing_replace)

    with pytest.raises(ArtifactStoreError):
        store.save_json_artifact("session-123", "result", SimpleArtifact(value=2))

    reloaded = store.load_json_artifact("session-123", "result", model=SimpleArtifact)

    assert reloaded.value == 1
    assert list(artifact_dir.glob("*.tmp")) == []
