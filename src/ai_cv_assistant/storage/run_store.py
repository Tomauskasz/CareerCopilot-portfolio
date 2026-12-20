"""SQLite-backed run index persistence for workspace browsing."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from ai_cv_assistant.config import AppSettings
from ai_cv_assistant.schemas.workspace import RunManifest, RunSummary
from ai_cv_assistant.storage.errors import RunNotFoundError, RunStoreError


class RunStore:
    """Persist and list compact run metadata for workspace history."""

    SQLITE_BUSY_TIMEOUT_MS = 5000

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

    def upsert_run(self, manifest: RunManifest, *, manifest_path: str) -> None:
        """Persist one run summary row derived from a validated run manifest."""

        try:
            metrics_json = json.dumps(manifest.latest_result_metrics, sort_keys=True)
            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO runs (
                        session_id,
                        run_id,
                        flow_key,
                        status,
                        started_at,
                        completed_at,
                        warning_count,
                        latest_result_metrics_json,
                        error_message,
                        manifest_path
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(session_id, run_id) DO UPDATE SET
                        flow_key = excluded.flow_key,
                        status = excluded.status,
                        started_at = excluded.started_at,
                        completed_at = excluded.completed_at,
                        warning_count = excluded.warning_count,
                        latest_result_metrics_json = excluded.latest_result_metrics_json,
                        error_message = excluded.error_message,
                        manifest_path = excluded.manifest_path
                    """,
                    (
                        manifest.session_id,
                        manifest.run_id,
                        manifest.flow_key,
                        manifest.status,
                        manifest.started_at.isoformat(),
                        manifest.completed_at.isoformat()
                        if manifest.completed_at is not None
                        else None,
                        manifest.warning_count,
                        metrics_json,
                        manifest.error_message,
                        manifest_path,
                    ),
                )
        except sqlite3.Error as exc:  # pragma: no cover - defensive wrapper around sqlite
            raise RunStoreError("Failed to persist run metadata to SQLite.") from exc

    def list_session_runs(self, session_id: str) -> list[RunSummary]:
        """List run summaries for one session with newest runs first."""

        try:
            with self._connect() as connection:
                rows = connection.execute(
                    """
                    SELECT
                        session_id,
                        run_id,
                        flow_key,
                        status,
                        started_at,
                        completed_at,
                        warning_count,
                        latest_result_metrics_json,
                        error_message
                    FROM runs
                    WHERE session_id = ?
                    ORDER BY COALESCE(completed_at, started_at) DESC, started_at DESC, run_id DESC
                    """,
                    (session_id,),
                ).fetchall()
        except sqlite3.Error as exc:  # pragma: no cover - defensive wrapper around sqlite
            raise RunStoreError("Failed to read run metadata from SQLite.") from exc
        return [self._summary_from_row(row) for row in rows]

    def get_run(self, session_id: str, run_id: str) -> RunSummary:
        """Load one run summary from the SQLite run index."""

        try:
            with self._connect() as connection:
                row = connection.execute(
                    """
                    SELECT
                        session_id,
                        run_id,
                        flow_key,
                        status,
                        started_at,
                        completed_at,
                        warning_count,
                        latest_result_metrics_json,
                        error_message
                    FROM runs
                    WHERE session_id = ? AND run_id = ?
                    """,
                    (session_id, run_id),
                ).fetchone()
        except sqlite3.Error as exc:  # pragma: no cover - defensive wrapper around sqlite
            raise RunStoreError("Failed to read run metadata from SQLite.") from exc

        if row is None:
            raise RunNotFoundError(f"Run '{run_id}' for session '{session_id}' was not found.")
        return self._summary_from_row(row)

    def _initialize_database(self) -> None:
        try:
            with self._connect() as connection:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS runs (
                        session_id TEXT NOT NULL,
                        run_id TEXT NOT NULL,
                        flow_key TEXT NOT NULL,
                        status TEXT NOT NULL,
                        started_at TEXT NOT NULL,
                        completed_at TEXT,
                        warning_count INTEGER NOT NULL,
                        latest_result_metrics_json TEXT NOT NULL,
                        error_message TEXT,
                        manifest_path TEXT NOT NULL,
                        PRIMARY KEY (session_id, run_id)
                    )
                    """
                )
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_runs_session_started_at ON runs (session_id, started_at DESC)"
                )
        except sqlite3.Error as exc:  # pragma: no cover - defensive wrapper around sqlite
            raise RunStoreError("Failed to initialize the run metadata database.") from exc

    @staticmethod
    def _summary_from_row(row: sqlite3.Row | tuple[object, ...]) -> RunSummary:
        metrics_json = row[7]
        if not isinstance(metrics_json, str):
            raise RunStoreError("Stored run metrics are malformed.")
        try:
            metrics = json.loads(metrics_json)
        except json.JSONDecodeError as exc:
            raise RunStoreError("Stored run metrics could not be decoded.") from exc
        if not isinstance(metrics, dict):
            raise RunStoreError("Stored run metrics are malformed.")
        try:
            return RunSummary.model_validate(
                {
                    "session_id": row[0],
                    "run_id": row[1],
                    "flow_key": row[2],
                    "status": row[3],
                    "started_at": row[4],
                    "completed_at": row[5],
                    "warning_count": row[6],
                    "latest_result_metrics": metrics,
                    "error_message": row[8],
                }
            )
        except Exception as exc:  # pragma: no cover - validation wrapper
            raise RunStoreError("Stored run metadata failed validation.") from exc

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._db_path, timeout=self.SQLITE_BUSY_TIMEOUT_MS / 1000)
        connection.execute(f"PRAGMA busy_timeout = {self.SQLITE_BUSY_TIMEOUT_MS}")
        connection.execute("PRAGMA journal_mode=WAL")
        return connection


__all__ = ["RunStore"]
