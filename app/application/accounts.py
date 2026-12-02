import json
import re
import secrets
import sqlite3
import time
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from app.core.errors import AccessError
from app.core.security import hasher, password_matches, token_hash, username_key
from app.integrations.storage.database import Database


@dataclass(frozen=True)
class Actor:
    id: str
    username: str
    platform_role: str
    csrf_token: str = ""


class Accounts:
    def __init__(self, database: Database, session_hours: int = 24) -> None:
        self.db = database
        self.session_hours = session_hours

    @staticmethod
    def audit(
        db: sqlite3.Connection,
        actor: str | None,
        company: str | None,
        action: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        db.execute(
            "INSERT INTO audit_events(actor_id,company_id,action,details,created_at) "
            "VALUES (?,?,?,?,?)",
            (
                actor,
                company,
                action,
                json.dumps(details or {}, ensure_ascii=False),
                time.time(),
            ),
        )

    def throttle(self, ip: str, name: str) -> None:
        now = time.time()
        with self.db.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            for bucket, limit in (
                (f"ip:{ip}", 100),
                (f"account:{username_key(name)}", 20),
            ):
                row = db.execute(
                    "SELECT * FROM auth_attempts WHERE bucket=?", (bucket,)
                ).fetchone()
                if row and row["resets_at"] > now and row["failures"] >= limit:
                    raise AccessError(
                        429, "Слишком много попыток. Повторите через 15 минут."
                    )
            for bucket in (f"ip:{ip}", f"account:{username_key(name)}"):
                db.execute(
                    (
                        "INSERT INTO auth_attempts VALUES (?,1,?) ON "
                        "CONFLICT(bucket) DO "
                        "UPDATE SET failures=CASE WHEN resets_at>? THEN "
                        "failures+1 ELSE 1 "
                        "END, resets_at=CASE WHEN resets_at>? THEN resets_at ELSE "
                        "excluded.resets_at END"
                    ),
                    (bucket, now + 900, now, now),
                )

    @staticmethod
    def validate_credentials(username: str, password: str) -> None:
        key = username_key(username)
        if not re.fullmatch(r"[a-z0-9_.-]{3,40}", key):
            raise AccessError(
                422, "Логин: 3–40 латинских букв, цифры, точка, дефис или _."
            )
        if not 8 <= len(password) <= 128:
            raise AccessError(422, "Пароль должен содержать от 8 до 128 символов.")

    def create_admin(self, username: str, password: str) -> str:
        self.validate_credentials(username, password)
        recovery = secrets.token_urlsafe(32)
        with self.db.connect() as db:
            try:
                db.execute(
                    "INSERT INTO users VALUES (?,?,?,?,?,'admin',1,?)",
                    (
                        str(uuid4()),
                        username.strip(),
                        username_key(username),
                        hasher.hash(password),
                        token_hash(recovery),
                        time.time(),
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise AccessError(409, "Такой логин уже существует.") from exc
        return recovery

    def actor(self, token: str | None) -> Actor:
        if not token:
            raise AccessError(401, "Войдите в аккаунт.")
        with self.db.connect() as db:
            row = db.execute(
                """SELECT u.*,s.csrf_token FROM sessions s
                JOIN users u ON u.id=s.user_id WHERE s.token_hash=?
                AND s.expires_at>? AND u.active=1""",
                (token_hash(token), time.time()),
            ).fetchone()
        if row is None:
            raise AccessError(401, "Сессия истекла. Войдите снова.")
        return Actor(
            row["id"], row["username"], row["platform_role"], row["csrf_token"]
        )

    def login(self, username: str, password: str) -> str:
        with self.db.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM users WHERE username_key=?", (username_key(username),)
            ).fetchone()
            if (
                not password_matches(row["password_hash"] if row else None, password)
                or not row
                or not row["active"]
            ):
                raise AccessError(401, "Неверное имя пользователя или пароль.")
            token = secrets.token_urlsafe(32)
            db.execute("DELETE FROM sessions WHERE expires_at<?", (time.time(),))
            db.execute(
                "INSERT INTO sessions VALUES (?,?,?,?)",
                (
                    token_hash(token),
                    row["id"],
                    secrets.token_urlsafe(32),
                    time.time() + self.session_hours * 3600,
                ),
            )
            self.audit(db, row["id"], None, "login")
        return token

    def logout(self, token: str) -> None:
        with self.db.connect() as db:
            db.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash(token),))

    def register(self, username: str, password: str) -> str:
        self.validate_credentials(username, password)
        encoded = hasher.hash(password)
        recovery = secrets.token_urlsafe(32)
        user_id = str(uuid4())
        with self.db.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute(
                    "INSERT INTO users VALUES (?,?,?,?,?,'user',1,?)",
                    (
                        user_id,
                        username.strip(),
                        username_key(username),
                        encoded,
                        token_hash(recovery),
                        time.time(),
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise AccessError(409, "Такой логин уже занят.") from exc
            self.audit(db, user_id, None, "registered")
        return recovery

    def recover(self, username: str, code: str, password: str) -> str:
        self.validate_credentials(username, password)
        encoded = hasher.hash(password)
        replacement = secrets.token_urlsafe(32)
        with self.db.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                (
                    "SELECT * FROM users WHERE username_key=? AND recovery_hash=? AND "
                    "active=1"
                ),
                (username_key(username), token_hash(code)),
            ).fetchone()
            if not row:
                raise AccessError(400, "Неверные данные восстановления.")
            db.execute(
                "UPDATE users SET password_hash=?,recovery_hash=? WHERE id=?",
                (encoded, token_hash(replacement), row["id"]),
            )
            db.execute("DELETE FROM sessions WHERE user_id=?", (row["id"],))
            self.audit(db, row["id"], None, "password_recovered")
        return replacement

    def require_active(self, actor: Actor) -> None:
        with self.db.connect() as db:
            if not db.execute(
                "SELECT 1 FROM users WHERE id=? AND active=1", (actor.id,)
            ).fetchone():
                raise AccessError(401, "Аккаунт недоступен. Войдите снова.")

    def topic(self, actor: Actor, topic_id: str) -> dict[str, Any]:
        self.require_active(actor)
        with self.db.connect() as db:
            row = db.execute(
                "SELECT * FROM topics WHERE id=? AND active=1", (topic_id,)
            ).fetchone()
        if row is None:
            raise AccessError(404, "Тема не найдена.")
        return dict(row)

    def workspace(self, actor: Actor) -> dict[str, Any]:
        self.require_active(actor)
        with self.db.connect() as db:
            topics = [
                dict(row)
                for row in db.execute(
                    "SELECT id,title FROM topics WHERE active=1 ORDER BY title"
                )
            ]
        return {
            "user": {
                "id": actor.id,
                "username": actor.username,
                "platform_role": actor.platform_role,
            },
            "csrf_token": actor.csrf_token,
            "topics": topics,
        }

    @staticmethod
    def admin(actor: Actor) -> None:
        if actor.platform_role != "admin":
            raise AccessError(403, "Нужен администратор Pollmee.")

    def admin_data(self, actor: Actor) -> dict[str, Any]:
        self.admin(actor)
        with self.db.connect() as db:
            return {
                "users": [
                    dict(row)
                    for row in db.execute(
                        "SELECT id,username,platform_role,active FROM users "
                        "ORDER BY username"
                    )
                ]
            }
