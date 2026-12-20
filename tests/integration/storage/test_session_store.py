import sqlite3
from collections.abc import Mapping
from pathlib import Path

import pytest

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.session import SessionState
from ai_cv_assistant.storage.errors import (
    SessionNotFoundError,
    SessionOwnershipError,
    SessionStoreError,
)
from ai_cv_assistant.storage.session_store import SessionStore


def build_settings(tmp_path: Path) -> AppSettings:
    return AppSettings.model_validate({"DATA_DIR": str(tmp_path / "data")})


def test_create_session_persists_to_sqlite(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    store = SessionStore(settings=settings)

    created = store.create_session()
    reloaded = SessionStore(settings=settings).get_session(created.session_id)

    assert created.session_id == reloaded.session_id
    assert reloaded.status == "created"
    assert reloaded.active_run_id is None
    assert (tmp_path / "data" / "sessions.db").exists()


def test_update_session_persists_patch(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    store = SessionStore(settings=settings)
    created = store.create_session()

    updated = store.update_session(
        created.session_id,
        {
            "status": "in_progress",
            "job_description_text": "Senior data analyst role focused on experimentation.",
            "uploaded_cv_path": "data/uploads/session/resume.pdf",
        },
    )
    reloaded = SessionStore(settings=settings).get_session(created.session_id)

    assert updated.status == "in_progress"
    assert reloaded.job_description_text == "Senior data analyst role focused on experimentation."
    assert reloaded.uploaded_cv_path == "data/uploads/session/resume.pdf"
    assert updated.updated_at >= created.updated_at


def test_list_sessions_orders_by_most_recent_update(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    store = SessionStore(settings=settings)
    first = store.create_session()
    second = store.create_session()

    store.update_session(first.session_id, {"status": "completed"})
    store.update_session(second.session_id, {"status": "in_progress"})

    sessions = store.list_sessions()

    assert [session.session_id for session in sessions] == [second.session_id, first.session_id]
    assert sessions[0].status == "in_progress"
    assert sessions[1].status == "completed"


def test_get_session_rejects_stale_run_owner(tmp_path: Path) -> None:
    store = SessionStore(settings=build_settings(tmp_path))
    created = store.create_session()
    store.update_session(created.session_id, {"active_run_id": "run-123"})

    with pytest.raises(SessionOwnershipError):
        store.get_session(created.session_id, expected_active_run_id="run-999")


def test_update_session_rejects_stale_run_owner_without_mutating_state(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    store = SessionStore(settings=settings)
    created = store.create_session()
    current = store.update_session(created.session_id, {"active_run_id": "run-123"})

    with pytest.raises(SessionOwnershipError):
        store.update_session(
            created.session_id,
            {"candidate_profile_path": "candidate_profile.json"},
            expected_active_run_id="run-999",
        )

    reloaded = SessionStore(settings=settings).get_session(created.session_id)
    assert reloaded.active_run_id == "run-123"
    assert reloaded.candidate_profile_path is None
    assert reloaded.updated_at == current.updated_at


def test_update_session_allows_matching_run_owner(tmp_path: Path) -> None:
    store = SessionStore(settings=build_settings(tmp_path))
    created = store.create_session()
    store.update_session(created.session_id, {"active_run_id": "run-123"})

    updated = store.update_session(
        created.session_id,
        {"candidate_profile_path": "candidate_profile.json"},
        expected_active_run_id="run-123",
    )

    assert updated.active_run_id == "run-123"
    assert updated.candidate_profile_path == "candidate_profile.json"


def test_get_session_raises_for_missing_session(tmp_path: Path) -> None:
    store = SessionStore(settings=build_settings(tmp_path))

    with pytest.raises(SessionNotFoundError):
        store.get_session("missing-session")


def test_update_session_rejects_immutable_fields(tmp_path: Path) -> None:
    store = SessionStore(settings=build_settings(tmp_path))
    created = store.create_session()

    with pytest.raises(SessionStoreError):
        store.update_session(created.session_id, {"session_id": "another-session"})


def test_update_session_rejects_managed_fields(tmp_path: Path) -> None:
    store = SessionStore(settings=build_settings(tmp_path))
    created = store.create_session()

    with pytest.raises(SessionStoreError):
        store.update_session(created.session_id, {"updated_at": created.updated_at})


def test_session_store_initializes_sqlite_with_wal_and_busy_timeout(tmp_path: Path) -> None:
    store = SessionStore(settings=build_settings(tmp_path))

    with store._connect() as connection:  # pyright: ignore[reportPrivateUsage]
        journal_mode = connection.execute("PRAGMA journal_mode").fetchone()
        busy_timeout = connection.execute("PRAGMA busy_timeout").fetchone()

    assert journal_mode is not None
    assert str(journal_mode[0]).lower() == "wal"
    assert busy_timeout is not None
    assert busy_timeout[0] == SessionStore.SQLITE_BUSY_TIMEOUT_MS


def test_update_session_wraps_invalid_patch_validation(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    store = SessionStore(settings=settings)
    created = store.create_session()

    with pytest.raises(SessionStoreError):
        store.update_session(created.session_id, {"status": "queued"})

    reloaded = SessionStore(settings=settings).get_session(created.session_id)
    assert reloaded.status == "created"


def test_get_session_wraps_invalid_persisted_json(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    store = SessionStore(settings=settings)
    created = store.create_session()

    db_path = tmp_path / "data" / "sessions.db"
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            "UPDATE sessions SET state_json = ? WHERE session_id = ?",
            ("{not-json", created.session_id),
        )

    with pytest.raises(SessionStoreError):
        store.get_session(created.session_id)


def test_session_store_adds_active_run_id_column_for_legacy_schema(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    db_path = tmp_path / "data" / "sessions.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """
            CREATE TABLE sessions (
                session_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                state_json TEXT NOT NULL
            )
            """
        )

    store = SessionStore(settings=settings)
    created = store.create_session()

    with sqlite3.connect(db_path) as connection:
        columns = [str(row[1]) for row in connection.execute("PRAGMA table_info(sessions)")]

    assert "active_run_id" in columns
    assert store.get_session(created.session_id).active_run_id is None


def test_get_session_rejects_column_and_state_json_parity_drift(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    store = SessionStore(settings=settings)
    created = store.create_session()
    updated = store.update_session(created.session_id, {"active_run_id": "run-123"})

    db_path = tmp_path / "data" / "sessions.db"
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            "UPDATE sessions SET active_run_id = ? WHERE session_id = ?",
            ("run-999", updated.session_id),
        )

    with pytest.raises(SessionStoreError, match="do not match state_json"):
        store.get_session(updated.session_id)


def test_update_session_rejects_column_and_state_json_parity_drift(tmp_path: Path) -> None:
    settings = build_settings(tmp_path)
    store = SessionStore(settings=settings)
    created = store.create_session()
    updated = store.update_session(created.session_id, {"status": "in_progress"})

    db_path = tmp_path / "data" / "sessions.db"
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            "UPDATE sessions SET status = ? WHERE session_id = ?",
            ("completed", updated.session_id),
        )

    with pytest.raises(SessionStoreError, match="do not match state_json"):
        store.update_session(
            updated.session_id, {"candidate_profile_path": "candidate_profile.json"}
        )

    repaired = SessionStore(settings=settings)
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            "UPDATE sessions SET status = ? WHERE session_id = ?",
            ("in_progress", updated.session_id),
        )

    reloaded = repaired.get_session(updated.session_id)
    assert reloaded.status == "in_progress"
    assert reloaded.candidate_profile_path is None


def test_create_session_retries_transient_locked_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SessionStore(settings=build_settings(tmp_path))
    calls = {"count": 0}
    original_upsert = store._upsert_session  # pyright: ignore[reportPrivateUsage]

    def flaky_upsert(
        session: SessionState,
        *,
        connection: sqlite3.Connection | None = None,
    ) -> None:
        if calls["count"] == 0:
            calls["count"] += 1
            lock_error = sqlite3.OperationalError("database is locked")
            raise SessionStoreError("Failed to persist session state to SQLite.") from lock_error
        calls["count"] += 1
        original_upsert(session, connection=connection)

    monkeypatch.setattr(store, "_upsert_session", flaky_upsert)
    monkeypatch.setattr(store, "_sleep_before_retry", lambda: None)

    created = store.create_session()

    assert calls["count"] == 2
    assert store.get_session(created.session_id).session_id == created.session_id


def test_update_session_retries_transient_locked_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SessionStore(settings=build_settings(tmp_path))
    created = store.create_session()
    calls = {"count": 0}
    original_update = store._update_session_once  # pyright: ignore[reportPrivateUsage]

    def flaky_update(
        session_id: str,
        patch: Mapping[str, object],
        *,
        expected_active_run_id: str | None,
    ) -> SessionState:
        if calls["count"] == 0:
            calls["count"] += 1
            raise sqlite3.OperationalError("database is locked")
        calls["count"] += 1
        return original_update(
            session_id,
            patch,
            expected_active_run_id=expected_active_run_id,
        )

    monkeypatch.setattr(store, "_update_session_once", flaky_update)
    monkeypatch.setattr(store, "_sleep_before_retry", lambda: None)

    updated = store.update_session(created.session_id, {"status": "in_progress"})

    assert calls["count"] == 2
    assert updated.status == "in_progress"


def test_update_session_raises_typed_error_when_lock_retries_exhausted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = build_settings(tmp_path)
    store = SessionStore(settings=settings)
    created = store.create_session()

    def always_locked(
        session_id: str,
        patch: Mapping[str, object],
        *,
        expected_active_run_id: str | None,
    ) -> SessionState:
        del session_id, patch, expected_active_run_id
        raise sqlite3.OperationalError("database table is locked")

    monkeypatch.setattr(store, "_update_session_once", always_locked)
    monkeypatch.setattr(store, "_sleep_before_retry", lambda: None)

    with pytest.raises(SessionStoreError, match="Failed to persist session state to SQLite"):
        store.update_session(created.session_id, {"status": "in_progress"})

    reloaded = SessionStore(settings=settings).get_session(created.session_id)
    assert reloaded.status == "created"
