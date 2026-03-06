from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from longrun.models import ProjectRecord, SessionRecord, utc_now_iso


class SQLiteStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    root_path TEXT NOT NULL,
                    task_template TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    webhook_url TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    task_template TEXT NOT NULL,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    ended_at TEXT,
                    commit_hash TEXT,
                    patch_path TEXT,
                    report_json_path TEXT,
                    report_md_path TEXT,
                    error TEXT
                );

                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS locks (
                    project_id TEXT PRIMARY KEY,
                    owner TEXT NOT NULL,
                    acquired_at TEXT NOT NULL
                );
                """
            )
            conn.commit()

    def upsert_project(self, record: ProjectRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO projects (project_id, name, root_path, task_template, provider, config_json, webhook_url, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_id) DO UPDATE SET
                    name=excluded.name,
                    root_path=excluded.root_path,
                    task_template=excluded.task_template,
                    provider=excluded.provider,
                    config_json=excluded.config_json,
                    webhook_url=excluded.webhook_url,
                    updated_at=excluded.updated_at
                """,
                (
                    record.project_id,
                    record.name,
                    record.root_path,
                    record.task_template,
                    record.provider,
                    json.dumps(record.config, ensure_ascii=False),
                    record.webhook_url,
                    record.created_at,
                    record.updated_at,
                ),
            )
            conn.commit()

    def get_project(self, project_id: str) -> ProjectRecord | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM projects WHERE project_id = ?", (project_id,)).fetchone()
            if not row:
                return None
            return self._row_to_project(row)

    def list_projects(self) -> list[ProjectRecord]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM projects ORDER BY created_at DESC").fetchall()
        return [self._row_to_project(r) for r in rows]

    def _row_to_project(self, row: sqlite3.Row) -> ProjectRecord:
        return ProjectRecord(
            project_id=row["project_id"],
            name=row["name"],
            root_path=row["root_path"],
            task_template=row["task_template"],
            provider=row["provider"],
            config=json.loads(row["config_json"] or "{}"),
            webhook_url=row["webhook_url"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create_session(self, record: SessionRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (
                    session_id, project_id, provider, task_template, status, started_at,
                    ended_at, commit_hash, patch_path, report_json_path, report_md_path, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.session_id,
                    record.project_id,
                    record.provider,
                    record.task_template,
                    record.status,
                    record.started_at,
                    record.ended_at,
                    record.commit_hash,
                    record.patch_path,
                    record.report_json_path,
                    record.report_md_path,
                    record.error,
                ),
            )
            conn.commit()

    def finalize_session(
        self,
        session_id: str,
        *,
        status: str,
        ended_at: str,
        commit_hash: str | None = None,
        patch_path: str | None = None,
        report_json_path: str | None = None,
        report_md_path: str | None = None,
        error: str | None = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE sessions
                SET status = ?, ended_at = ?, commit_hash = ?, patch_path = ?, report_json_path = ?, report_md_path = ?, error = ?
                WHERE session_id = ?
                """,
                (status, ended_at, commit_hash, patch_path, report_json_path, report_md_path, error, session_id),
            )
            conn.commit()

    def get_session(self, session_id: str) -> SessionRecord | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
        if not row:
            return None
        return SessionRecord(
            session_id=row["session_id"],
            project_id=row["project_id"],
            provider=row["provider"],
            task_template=row["task_template"],
            status=row["status"],
            started_at=row["started_at"],
            ended_at=row["ended_at"],
            commit_hash=row["commit_hash"],
            patch_path=row["patch_path"],
            report_json_path=row["report_json_path"],
            report_md_path=row["report_md_path"],
            error=row["error"],
        )

    def latest_session(self, project_id: str) -> SessionRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE project_id = ? ORDER BY started_at DESC LIMIT 1",
                (project_id,),
            ).fetchone()
        if not row:
            return None
        return self.get_session(row["session_id"])

    def add_event(self, project_id: str, session_id: str, event_type: str, payload: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO events (project_id, session_id, ts, event_type, payload_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (project_id, session_id, utc_now_iso(), event_type, json.dumps(payload, ensure_ascii=False)),
            )
            conn.commit()

    def list_events(self, session_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM events WHERE session_id = ? ORDER BY id ASC",
                (session_id,),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "project_id": r["project_id"],
                "session_id": r["session_id"],
                "ts": r["ts"],
                "event_type": r["event_type"],
                "payload": json.loads(r["payload_json"] or "{}"),
            }
            for r in rows
        ]

    def acquire_lock(self, project_id: str, owner: str) -> bool:
        with self._connect() as conn:
            try:
                conn.execute(
                    "INSERT INTO locks (project_id, owner, acquired_at) VALUES (?, ?, ?)",
                    (project_id, owner, utc_now_iso()),
                )
                conn.commit()
                return True
            except sqlite3.IntegrityError:
                return False

    def release_lock(self, project_id: str, owner: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM locks WHERE project_id = ? AND owner = ?", (project_id, owner))
            conn.commit()

    def update_webhook(self, project_id: str, webhook_url: str) -> None:
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "UPDATE projects SET webhook_url = ?, updated_at = ? WHERE project_id = ?",
                (webhook_url, now, project_id),
            )
            conn.commit()

