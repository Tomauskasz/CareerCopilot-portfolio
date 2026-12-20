"""SQLite-backed session persistence."""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import TypeVar
from uuid import uuid4

from pydantic import ValidationError

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.session import SessionState
from ai_cv_assistant.schemas.workspace import SessionSummary
from ai_cv_assistant.storage.errors import (
    SessionNotFoundError,
    SessionOwnershipError,
    SessionStoreError,
)

_T = TypeVar("_T")


class SessionStore:
    """Persist and retrieve session state in SQLite."""

    IMMUTABLE_FIELDS = frozenset({"session_id", "created_at"})
    MANAGED_FIELDS = frozenset({"updated_at"})
    SQLITE_BUSY_TIMEOUT_MS = 5000
    SQLITE_LOCK_RETRY_ATTEMPTS = 2
    SQLITE_LOCK_RETRY_DELAY_SECONDS = 0.05

    def __init__(
        self,
        settings: AppSettings | None = None,
        db_path: str | Path | None = None,
    ) -> None:
        self._settings = settings or AppSettings()
        self._db_path = (
            Path(db_path) if db_path is not None else self._settings.data_dir / "sessions.db"
        )
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_database()

    def create_session(self) -> SessionState:
        """Create and persist a new session record."""

        now = datetime.now(UTC)
        session = SessionState(
            session_id=str(uuid4()),
            status="created",
            created_at=now,
            updated_at=now,
        )
        self._run_with_transient_lock_retry(
            lambda: self._upsert_session(session),
            failure_message="Failed to persist session state to SQLite.",
        )
        return session

    def get_session(
        self,
        session_id: str,
        *,
        expected_active_run_id: str | None = None,
    ) -> SessionState:
        """Fetch a previously persisted session state."""

        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    "SELECT session_id, status, active_run_id, created_at, updated_at, state_json FROM sessions WHERE session_id = ?",
                    (session_id,),
                )
                row = cursor.fetchone()
        except sqlite3.Error as exc:  # pragma: no cover - defensive wrapper around sqlite
            raise SessionStoreError("Failed to read session from SQLite.") from exc

        if row is None:
            raise SessionNotFoundError(f"Session '{session_id}' was not found.")

        session = self._validate_stored_session_state(row[5], session_id)
        self._assert_row_matches_session(session, row)
        self._assert_session_ownership(
            session_id,
            session.active_run_id,
            expected_active_run_id=expected_active_run_id,
        )
        return session

    def update_session(
        self,
        session_id: str,
        patch: Mapping[str, object],
        *,
        expected_active_run_id: str | None = None,
    ) -> SessionState:
        """Apply a validated patch to an existing session record."""

        disallowed_fields = (set(patch) & self.IMMUTABLE_FIELDS) | (
            set(patch) & self.MANAGED_FIELDS
        )
        if disallowed_fields:
            fields = ", ".join(sorted(disallowed_fields))
            raise SessionStoreError(f"Session patches cannot update managed fields: {fields}.")

        try:
            return self._run_with_transient_lock_retry(
                lambda: self._update_session_once(
                    session_id,
                    patch,
                    expected_active_run_id=expected_active_run_id,
                ),
                failure_message="Failed to persist session state to SQLite.",
            )
        except ValidationError as exc:
            raise SessionStoreError(f"Session patch for '{session_id}' failed validation.") from exc
        except sqlite3.Error as exc:  # pragma: no cover - defensive wrapper around sqlite
            raise SessionStoreError("Failed to persist session state to SQLite.") from exc

    def list_sessions(self) -> list[SessionSummary]:
        """List persisted sessions ordered by most recent update first."""

        try:
            with self._connect() as connection:
                rows = connection.execute(
                    """
                    SELECT session_id, status, active_run_id, created_at, updated_at, state_json
                    FROM sessions
                    ORDER BY updated_at DESC, created_at DESC, session_id DESC
                    """
                ).fetchall()
        except sqlite3.Error as exc:  # pragma: no cover - defensive wrapper around sqlite
            raise SessionStoreError("Failed to read session list from SQLite.") from exc

        summaries: list[SessionSummary] = []
        for row in rows:
            session = self._validate_stored_session_state(row[5], str(row[0]))
            self._assert_row_matches_session(session, row)
            summaries.append(
                SessionSummary(
                    session_id=session.session_id,
                    status=session.status,
                    created_at=session.created_at,
                    updated_at=session.updated_at,
                    active_run_id=session.active_run_id,
                )
            )
        return summaries

    def _update_session_once(
        self,
        session_id: str,
        patch: Mapping[str, object],
        *,
        expected_active_run_id: str | None,
    ) -> SessionState:
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                "SELECT session_id, status, active_run_id, created_at, updated_at, state_json FROM sessions WHERE session_id = ?",
                (session_id,),
            )
            row = cursor.fetchone()
            if row is None:
                raise SessionNotFoundError(f"Session '{session_id}' was not found.")
            current = self._validate_stored_session_state(row[5], session_id)
            self._assert_row_matches_session(current, row)
            self._assert_session_ownership(
                session_id,
                current.active_run_id,
                expected_active_run_id=expected_active_run_id,
            )

            merged = current.model_dump(mode="python")
            merged.update(dict(patch))
            merged["updated_at"] = datetime.now(UTC)
            updated = SessionState.model_validate(merged)
            self._upsert_session(updated, connection=connection)
        return updated

    def _initialize_database(self) -> None:
        try:
            with self._connect() as connection:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS sessions (
                        session_id TEXT PRIMARY KEY,
                        status TEXT NOT NULL,
                        active_run_id TEXT,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        state_json TEXT NOT NULL
                    )
                    """
                )
                self._ensure_active_run_id_column(connection)
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_sessions_status ON sessions (status)"
                )
        except sqlite3.Error as exc:  # pragma: no cover - defensive wrapper around sqlite
            raise SessionStoreError("Failed to initialize the session database.") from exc

    def _upsert_session(
        self,
        session: SessionState,
        *,
        connection: sqlite3.Connection | None = None,
    ) -> None:
        managed_connection = connection is None
        try:
            if managed_connection:
                connection = self._connect()
            assert connection is not None
            if managed_connection:
                with connection:
                    connection.execute(
                        """
                        INSERT INTO sessions (
                            session_id,
                            status,
                            active_run_id,
                            created_at,
                            updated_at,
                            state_json
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                        ON CONFLICT(session_id) DO UPDATE SET
                            status = excluded.status,
                            active_run_id = excluded.active_run_id,
                            created_at = excluded.created_at,
                            updated_at = excluded.updated_at,
                            state_json = excluded.state_json
                        """,
                        (
                            session.session_id,
                            session.status,
                            session.active_run_id,
                            session.created_at.isoformat(),
                            session.updated_at.isoformat(),
                            session.model_dump_json(),
                        ),
                    )
            else:
                connection.execute(
                    """
                    INSERT INTO sessions (
                        session_id,
                        status,
                        active_run_id,
                        created_at,
                        updated_at,
                        state_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(session_id) DO UPDATE SET
                        status = excluded.status,
                        active_run_id = excluded.active_run_id,
                        created_at = excluded.created_at,
                        updated_at = excluded.updated_at,
                        state_json = excluded.state_json
                    """,
                    (
                        session.session_id,
                        session.status,
                        session.active_run_id,
                        session.created_at.isoformat(),
                        session.updated_at.isoformat(),
                        session.model_dump_json(),
                    ),
                )
        except sqlite3.Error as exc:  # pragma: no cover - defensive wrapper around sqlite
            raise SessionStoreError("Failed to persist session state to SQLite.") from exc

    @staticmethod
    def _ensure_active_run_id_column(connection: sqlite3.Connection) -> None:
        columns = {
            str(row[1])
            for row in connection.execute("PRAGMA table_info(sessions)").fetchall()
            if len(row) > 1
        }
        if "active_run_id" not in columns:
            connection.execute("ALTER TABLE sessions ADD COLUMN active_run_id TEXT")

    @staticmethod
    def _validate_stored_session_state(state_json: object, session_id: str) -> SessionState:
        if not isinstance(state_json, str):
            raise SessionStoreError(f"Stored session '{session_id}' is malformed.")
        try:
            return SessionState.model_validate_json(state_json)
        except ValidationError as exc:
            raise SessionStoreError(f"Stored session '{session_id}' failed validation.") from exc

    @staticmethod
    def _assert_session_ownership(
        session_id: str,
        active_run_id: str | None,
        *,
        expected_active_run_id: str | None,
    ) -> None:
        if expected_active_run_id is None:
            return
        if active_run_id != expected_active_run_id:
            raise SessionOwnershipError(
                f"Session '{session_id}' is owned by run '{active_run_id}', not '{expected_active_run_id}'."
            )

    @staticmethod
    def _assert_row_matches_session(
        session: SessionState, row: sqlite3.Row | tuple[object, ...]
    ) -> None:
        expected = (
            session.session_id,
            session.status,
            session.active_run_id,
            session.created_at.isoformat(),
            session.updated_at.isoformat(),
        )
        actual = tuple(row[:5])
        if actual != expected:
            raise SessionStoreError(
                f"Stored session '{session.session_id}' columns do not match state_json."
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._db_path, timeout=self.SQLITE_BUSY_TIMEOUT_MS / 1000)
        connection.execute(f"PRAGMA busy_timeout = {self.SQLITE_BUSY_TIMEOUT_MS}")
        connection.execute("PRAGMA journal_mode=WAL")
        return connection

    def _run_with_transient_lock_retry(
        self,
        operation: Callable[[], _T],
        *,
        failure_message: str,
    ) -> _T:
        last_error: sqlite3.Error | SessionStoreError | None = None
        for attempt in range(self.SQLITE_LOCK_RETRY_ATTEMPTS + 1):
            try:
                return operation()
            except SessionStoreError as exc:
                if not self._is_transient_lock_error(exc):
                    raise
                last_error = exc
            except sqlite3.Error as exc:
                if not self._is_transient_lock_error(exc):
                    raise SessionStoreError(failure_message) from exc
                last_error = exc

            if attempt >= self.SQLITE_LOCK_RETRY_ATTEMPTS:
                break
            self._sleep_before_retry()

        assert last_error is not None
        if isinstance(last_error, SessionStoreError):
            raise SessionStoreError(failure_message) from last_error.__cause__
        raise SessionStoreError(failure_message) from last_error

    @staticmethod
    def _is_transient_lock_error(exc: sqlite3.Error | SessionStoreError) -> bool:
        sqlite_error: sqlite3.Error | None
        if isinstance(exc, SessionStoreError):
            sqlite_error = exc.__cause__ if isinstance(exc.__cause__, sqlite3.Error) else None
        else:
            sqlite_error = exc
        if sqlite_error is None:
            return False
        normalized = str(sqlite_error).casefold()
        return any(
            marker in normalized
            for marker in (
                "database is locked",
                "database table is locked",
                "database schema is locked",
            )
        )

    def _sleep_before_retry(self) -> None:
        time.sleep(self.SQLITE_LOCK_RETRY_DELAY_SECONDS)


__all__ = ["SessionStore"]
