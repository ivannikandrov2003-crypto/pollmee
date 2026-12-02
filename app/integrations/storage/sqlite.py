import asyncio
import json
import sqlite3
from collections.abc import Sequence
from pathlib import Path

from app.core.errors import InterviewNotFoundError, InvalidInterviewStateError
from app.domain.interview import Interview, QuestionRun
from app.integrations.storage.codec import interview_from_dict, interview_to_dict
from app.integrations.storage.database import Database


class SQLiteInterviewStorage:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self._lock = asyncio.Lock()
        self._initialized = False

    async def save(self, interview: Interview) -> None:
        payload = json.dumps(
            interview_to_dict(interview),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        async with self._lock:
            await self._ensure_initialized()
            await asyncio.to_thread(self._save, interview, payload)

    async def get(self, interview_id: str) -> Interview | None:
        async with self._lock:
            await self._ensure_initialized()
            payload = await asyncio.to_thread(self._get, interview_id)
        return self._deserialize(payload) if payload is not None else None

    async def list(self) -> list[Interview]:
        async with self._lock:
            await self._ensure_initialized()
            payloads = await asyncio.to_thread(self._list)
        return [self._deserialize(payload) for payload in payloads]

    async def delete(self, interview_id: str) -> None:
        async with self._lock:
            await self._ensure_initialized()
            await asyncio.to_thread(self._delete, interview_id)

    async def append_question(self, interview_id: str, run: QuestionRun) -> None:
        async with self._lock:
            await self._ensure_initialized()
            await asyncio.to_thread(self._append_question, interview_id, run)

    def _append_question(self, interview_id: str, run: QuestionRun) -> None:
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT payload FROM interviews WHERE id = ?", (interview_id,)
            ).fetchone()
            if row is None:
                raise InterviewNotFoundError(f"Interview {interview_id} was not found")
            interview = self._deserialize(str(row[0]))
            if interview.status != "active":
                raise InvalidInterviewStateError("Interview is not active")
            interview.add_question(run)
            connection.execute(
                "UPDATE interviews SET payload = ?, updated_at = ? WHERE id = ?",
                (
                    json.dumps(interview_to_dict(interview), ensure_ascii=False),
                    interview.updated_at.isoformat(),
                    interview_id,
                ),
            )

    async def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        await asyncio.to_thread(self._initialize)
        self._initialized = True

    def _initialize(self) -> None:
        Database(self.database_path).migrate()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS interviews (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload JSON NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_interviews_updated_at
                ON interviews(updated_at DESC)
                """
            )

    def _save(self, interview: Interview, payload: str) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO interviews (
                    id, status, created_at, updated_at, payload,
                    company_id, topic_id, created_by
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    status = excluded.status,
                    created_at = excluded.created_at,
                    updated_at = excluded.updated_at,
                    payload = excluded.payload,
                    company_id = excluded.company_id,
                    topic_id = excluded.topic_id,
                    created_by = excluded.created_by
                """,
                (
                    interview.id,
                    interview.status,
                    interview.created_at.isoformat(),
                    interview.updated_at.isoformat(),
                    payload,
                    interview.company_id,
                    interview.topic_id,
                    interview.created_by,
                ),
            )

    def _get(self, interview_id: str) -> str | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload FROM interviews WHERE id = ?", (interview_id,)
            ).fetchone()
        return str(row[0]) if row is not None else None

    def _list(self) -> Sequence[str]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT payload FROM interviews ORDER BY updated_at DESC"
            ).fetchall()
        return [str(row[0]) for row in rows]

    def _delete(self, interview_id: str) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM interviews WHERE id = ?", (interview_id,))

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=15)
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    @staticmethod
    def _deserialize(payload: str) -> Interview:
        value = json.loads(payload)
        if not isinstance(value, dict):
            raise ValueError("Stored interview payload must be a JSON object")
        return interview_from_dict(value)
