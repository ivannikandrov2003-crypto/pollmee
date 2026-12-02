import json
import secrets
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from app.application.accounts import Accounts, Actor
from app.core.errors import AccessError
from app.domain.interview import Interview
from app.integrations.storage.base import InterviewStorage


class ResearchAccess:
    def __init__(self, accounts: Accounts, storage: InterviewStorage) -> None:
        self.accounts = accounts
        self.storage = storage

    def check_owner(self, actor: Actor, interview_id: str) -> None:
        self.accounts.require_active(actor)
        with self.accounts.db.connect() as db:
            row = db.execute(
                "SELECT created_by FROM interviews WHERE id=?", (interview_id,)
            ).fetchone()
        if row is None or row["created_by"] != actor.id:
            raise AccessError(404, "Исследование не найдено.")

    async def load(self, actor: Actor, interview_id: str) -> Interview:
        self.check_owner(actor, interview_id)
        interview = await self.storage.get(interview_id)
        if interview is None:
            raise AccessError(404, "Исследование не найдено.")
        return interview

    async def list(self, actor: Actor) -> list[Interview]:
        self.accounts.require_active(actor)
        with self.accounts.db.connect() as db:
            ids = [
                row[0]
                for row in db.execute(
                    "SELECT id FROM interviews WHERE created_by=? "
                    "ORDER BY updated_at DESC",
                    (actor.id,),
                )
            ]
        result = []
        for interview_id in ids:
            try:
                result.append(await self.load(actor, interview_id))
            except AccessError as error:
                if error.status != 404:
                    raise
        return result

    @contextmanager
    def question_lease(
        self, actor: Actor, interview: Interview, timeout: int
    ) -> Iterator[None]:
        token = secrets.token_urlsafe(24)
        with self.accounts.db.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM question_leases WHERE expires_at<?", (time.time(),))
            row = db.execute(
                """SELECT u.username FROM question_leases q JOIN users u
                ON u.id=q.user_id WHERE interview_id=?""",
                (interview.id,),
            ).fetchone()
            if row:
                raise AccessError(
                    409,
                    f"В этом чате уже выполняется вопрос пользователя {row[0]}. "
                    "Дождитесь завершения.",
                )
            db.execute(
                "INSERT INTO question_leases VALUES (?,?,?,?)",
                (interview.id, token, actor.id, time.time() + timeout + 30),
            )
        try:
            yield
        finally:
            with self.accounts.db.connect() as db:
                db.execute(
                    "DELETE FROM question_leases WHERE interview_id=? AND token=?",
                    (interview.id, token),
                )


def topic_snapshot(topic: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": topic["id"],
        "title": topic["title"],
        "rules": topic["rules"],
        "profile_keys": json.loads(topic["profile_keys"]),
    }
